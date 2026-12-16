"""Typhoon module: predict station x hour ridership on full-day typhoon day-offs as
    n_hat = sun4 * exp(r_hat),   r = log1p(n) - log1p(sun4)
where sun4 = median of the same station-hour on the last 4 Sundays before the day (no other typhoon days).
Trained on historical events (2017-2019, 2023 from data/processed/monthly_hist + 2024 from entries.csv).

Evaluation
  - leave-one-typhoon-out over the 7 pre-2026 events
  - one final run on the 2026 test typhoons (巴威, 薔琵), compared with the main XGBoost and XGB+LSTM.
Half-day closures and 2018-07-11 (only New Taipei closed) are excluded: stations carry no city label.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import lightgbm as lgb

ROOT = Path(__file__).resolve().parents[2]
PROC, EXT, RES = ROOT / "data" / "processed", ROOT / "data" / "external", ROOT / "results" / "v2"
HOURS = [0, 1] + list(range(5, 24))
NAME_FIX = {"板橋": "BL板橋"}                         # pre-split station name in older OD files

EVENTS = {   # full-day TPE+NTPC day-offs: typhoon -> dates
    "尼莎": ["2017-07-30"], "利奇馬": ["2019-08-09"], "米塔": ["2019-09-30"], "卡努": ["2023-08-03"],
    "凱米": ["2024-07-24", "2024-07-25"], "山陀兒": ["2024-10-02", "2024-10-03"], "康芮": ["2024-10-31"],
    "巴威": ["2026-07-10", "2026-07-11"], "薔琵": ["2026-10-23", "2026-10-24"]}
TEST = ["巴威", "薔琵"]
ALL_OFF = {d for ds in EVENTS.values() for d in ds} | {"2017-07-29", "2018-07-10", "2018-07-11"}


def load_entries():
    hist = [pd.read_csv(f) for f in sorted((PROC / "monthly_hist").glob("entries_*.csv"))]
    main = pd.read_csv(PROC / "entries.csv")
    e = pd.concat(hist + [main], ignore_index=True)
    e["o"] = e.o.replace(NAME_FIX)
    e["date"] = pd.to_datetime(e.date)
    return e[e.hour.isin(HOURS)].groupby(["o", "hour", "date"], as_index=False).n.sum()


def rows_for(e, day):
    d = pd.Timestamp(day)
    sundays = [d - pd.Timedelta(days=k) for k in range(1, 50) if (d - pd.Timedelta(days=k)).weekday() == 6
               and (d - pd.Timedelta(days=k)).strftime("%Y-%m-%d") not in ALL_OFF][:4]
    hist = e[e.date.isin(sundays)]
    sun = hist.pivot_table(index=["o", "hour"], columns="date", values="n").reindex(columns=sundays)
    sun4 = sun.median(axis=1)[sun.notna().sum(axis=1) >= 2].rename("sun4")
    act = e[e.date == d].set_index(["o", "hour"]).n
    r = pd.concat([act, sun4], axis=1, join="inner").reset_index()
    r["date"] = d
    return r[(r.sun4 >= 20)]                           # skip near-empty station-hours


def main():
    e = load_entries()
    ty = pd.read_csv(EXT / "typhoon_history" / "typhoons.csv").set_index("typhoon_name")
    tab = pd.read_pickle(PROC / "model_table.pkl")
    prof = tab[tab.split == "train"].groupby(tab.o.astype(str))[["st_weekend_ratio", "st_am_share", "st_daily_mean"]].first()

    rows = []
    for name, days in EVENTS.items():
        t = ty.loc[name]
        land = pd.Timestamp(t.land_issue) if isinstance(t.land_issue, str) else pd.NaT
        for i, day in enumerate(days):
            r = rows_for(e, day)
            r["typhoon"], r["day_idx"], r["weekend"] = name, i + 1, int(pd.Timestamp(day).weekday() >= 5)
            r["min_pressure"], r["max_wind"] = t.min_pressure_hpa, t.max_wind_ms
            r["landfall"] = int(t.landfall_taiwan) if pd.notna(t.landfall_taiwan) else 0
            r["path"] = str(t.path_class)
            r["warn_lead_h"] = (pd.Timestamp(day) - land).total_seconds() / 3600 if pd.notna(land) else np.nan
            rows.append(r)
    d = pd.concat(rows, ignore_index=True)
    d = d.merge(prof, left_on="o", right_index=True, how="inner")   # stations with a 2024-25 profile
    d["r"] = np.log1p(d.n) - np.log1p(d.sun4)
    d["path"] = d.path.astype("category")
    d["hgrp"] = pd.cut(d.hour, [-1, 6, 9, 16, 19, 23], labels=False)
    d["stype"] = pd.cut(d.st_weekend_ratio, [0, 0.6, 0.95, 9], labels=False)
    print("rows per event:", d.groupby("typhoon").size().to_dict(), flush=True)

    base_f = ["hour", "weekend", "day_idx", "st_weekend_ratio", "st_am_share", "st_daily_mean"]
    int_f = base_f + ["min_pressure", "max_wind", "landfall", "path", "warn_lead_h"]
    params = dict(objective="regression_l1", learning_rate=0.05, num_leaves=15, min_data_in_leaf=200,
                  feature_fraction=0.9, bagging_fraction=0.8, bagging_freq=1, verbose=-1, seed=0)

    def predict(fit, sc):
        out = {}
        rule = fit.groupby(["stype", "hgrp"]).r.median()
        out["rule"] = sc.sun4 * np.exp(rule.reindex(pd.MultiIndex.from_frame(sc[["stype", "hgrp"]])).fillna(fit.r.median()).values)
        w = np.log1p(fit.sun4)                                  # weight big station-hours more (WAPE)
        for nm, f in [("gbm", base_f), ("gbm_int", int_f)]:
            m = lgb.train(params, lgb.Dataset(fit[f], fit.r, weight=w), num_boost_round=300)
            out[nm] = sc.sun4 * np.exp(m.predict(sc[f]))
        return out

    wape = lambda a, p: float(np.abs(a - p).sum() / a.sum() * 100)
    pre = d[~d.typhoon.isin(TEST)]
    loto = {}
    for name in pre.typhoon.unique():
        fit, sc = pre[pre.typhoon != name], pre[pre.typhoon == name]
        p = predict(fit, sc)
        loto[name] = {k: round(wape(sc.n, v), 1) for k, v in p.items()}
        loto[name]["actual/sun4"] = round(float(sc.n.sum() / sc.sun4.sum()), 2)
        print(name, loto[name], flush=True)
    allp = {k: [] for k in ("rule", "gbm", "gbm_int")}; alln = []
    for name in pre.typhoon.unique():
        fit, sc = pre[pre.typhoon != name], pre[pre.typhoon == name]
        p = predict(fit, sc)
        for k in allp:
            allp[k].append(p[k].values)
        alln.append(sc.n.values)
    pooled = {k: round(wape(np.concatenate(alln), np.concatenate(v)), 2) for k, v in allp.items()}
    print("LOTO pooled:", pooled, flush=True)

    # final: fit on all pre-2026 events, score 2026 test typhoons; compare with main models on the same rows
    sc = d[d.typhoon.isin(TEST)].copy()
    p = predict(pre, sc)
    for k, v in p.items():
        sc[k] = v.values
    key = ["o", "hour", "date"]
    x = pd.read_pickle(RES / "test_preds_final2.pkl")[key + ["xgb_l1w"]]
    l = pd.read_pickle(RES / "test_preds_lstm.pkl")[key + ["lstm"]]
    for z in (x, l):
        z["o"] = z.o.astype(str)
    sc = sc.merge(x, on=key, how="left").merge(l, on=key, how="left")
    sc["ens_xgb_lstm"] = (sc.xgb_l1w + sc.lstm) / 2
    cols = ["rule", "gbm", "gbm_int", "xgb_l1w", "ens_xgb_lstm"]
    sc = sc.dropna(subset=cols)
    test = {"all": {c: round(wape(sc.n, sc[c]), 1) for c in cols}}
    for dd, s in sc.groupby("date"):
        test[str(dd.date())] = {c: round(wape(s.n, s[c]), 1) for c in cols}
        test[str(dd.date())]["pred/actual_gbm_int"] = round(float(s.gbm_int.sum() / s.n.sum()), 2)
    print("TEST:", json.dumps(test, ensure_ascii=False, indent=1), flush=True)
    sc.to_pickle(RES / "typhoon_module_test_preds.pkl")
    (RES / "typhoon_module.json").write_text(json.dumps({"loto": loto, "loto_pooled": pooled, "test": test},
                                                        ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
