"""Baseline (median of same hour in the past 4 weeks) vs LightGBM, with weekly rolling-origin evaluation.

For each week between EVAL_START and EVAL_END, LightGBM is retrained on data strictly before that week
and predicts the week, so every reported prediction is out-of-sample.
"""
import json

import lightgbm as lgb
import numpy as np
import pandas as pd

from config import (ABNORMAL_DAYS, EVAL_END, EVAL_START, HOLIDAYS, LGBM_PARAMS, LGBM_ROUNDS,
                    PROCESSED, RESULTS, TYPHOON_DAYS_OFF)

FEATURES = ["station", "hour", "dow", "holiday", "typhoon_off", "after_typhoon", "pre_holiday",
            "lag7", "lag14", "lag21", "lag28", "med4", "mean4"]


def build_features():
    e = pd.read_csv(PROCESSED / "entries.csv", parse_dates=["date"])
    stations = sorted(e.o.unique())
    have = set(e.date.unique())
    cal = pd.date_range(e.date.min(), e.date.max(), freq="D")
    # Full station x hour x calendar grid so that shift(k) means "k days earlier"; missing months stay NaN
    g = pd.MultiIndex.from_product([stations, sorted(e.hour.unique()), cal],
                                   names=["o", "hour", "date"]).to_frame(index=False)
    g = g.merge(e, on=["o", "hour", "date"], how="left")
    g.loc[~g.date.isin(have), "n"] = np.nan
    g = g.sort_values(["o", "hour", "date"])
    by = g.groupby(["o", "hour"]).n
    for k in (7, 14, 21, 28):
        g[f"lag{k}"] = by.shift(k)
    lags = g[["lag7", "lag14", "lag21", "lag28"]]
    g["med4"], g["mean4"] = lags.median(axis=1), lags.mean(axis=1)
    g = g[g.date.isin(have)].copy()

    hol, typ = pd.to_datetime(HOLIDAYS), pd.to_datetime(TYPHOON_DAYS_OFF)
    g["dow"] = g.date.dt.day_of_week
    g["holiday"] = g.date.isin(hol).astype(int)
    g["typhoon_off"] = g.date.isin(typ).astype(int)
    g["after_typhoon"] = g.date.isin(typ + pd.Timedelta(days=1)).astype(int)
    g["pre_holiday"] = g.date.isin(hol - pd.Timedelta(days=1)).astype(int)
    g["station"] = pd.Categorical(g.o, categories=stations)
    g["y"] = np.log1p(g.n)
    return g


def rolling_lgbm(g):
    preds, imp = [], None
    for ws in pd.date_range(EVAL_START, EVAL_END, freq="7D"):
        we = ws + pd.Timedelta(days=7)
        tr = g[(g.date < ws) & g.lag7.notna()]
        te = g[(g.date >= ws) & (g.date < we) & (g.date <= EVAL_END)]
        model = lgb.train(LGBM_PARAMS, lgb.Dataset(tr[FEATURES], tr.y, categorical_feature=["station"]),
                          num_boost_round=LGBM_ROUNDS)
        preds.append(te[["o", "hour", "date", "n", "med4"]].assign(
            lgbm=np.expm1(model.predict(te[FEATURES])).clip(0)))
        imp = pd.Series(model.feature_importance("gain"), index=FEATURES)
        print(f"week {ws.date()}: train {len(tr):,} rows, test {len(te):,} rows", flush=True)
    return pd.concat(preds), (imp / imp.sum()).sort_values(ascending=False)


def mape(actual, pred):
    return float(np.mean(np.abs(actual - pred) / actual) * 100)


def metrics(p):
    abn = pd.to_datetime(ABNORMAL_DAYS)
    hol = pd.to_datetime(HOLIDAYS)
    sets = {"normal_all": ~p.date.isin(abn),
            "normal_oct": (p.date >= "2026-10-01") & ~p.date.isin(abn),
            "holiday": p.date.isin(hol)}
    out = {}
    for name, mask in sets.items():
        q = p[mask]
        d = q.groupby("date")[["n", "med4", "lgbm"]].sum()
        s = q[q.n >= 50]                       # station-hours with at least 50 entries
        out[name] = {"base_day": round(mape(d.n, d.med4), 2), "lgbm_day": round(mape(d.n, d.lgbm), 2),
                     "base_sh": round(mape(s.n, s.med4), 1), "lgbm_sh": round(mape(s.n, s.lgbm), 1)}
    return out


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    g = build_features()
    p, imp = rolling_lgbm(g)
    p.to_csv(PROCESSED / "predictions.csv", index=False)
    m = metrics(p)
    json.dump(m, open(RESULTS / "metrics.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(imp.round(4).to_dict(), open(RESULTS / "feature_importance.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    daily = p.groupby("date")[["n", "med4", "lgbm"]].sum().round().astype(int)
    daily.to_csv(RESULTS / "daily_network.csv")
    print(json.dumps(m, indent=2))
    print(daily.loc["2026-10-21":"2026-10-27"].to_string())


if __name__ == "__main__":
    main()
