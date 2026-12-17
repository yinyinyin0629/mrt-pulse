"""Forecast BEYOND the data (做法 A): the team's XGBoost set-up, retrained without lag1d and weather,
run recursively day by day (its own predictions become the lag7..lag28 / sun4 / wk4 / sat4 history).

Why a retrain: the frozen model (../颱風誤差改善/src/v2/walkforward.py, xgb_l1w) uses lag1d (yesterday) and
the day-ahead rain forecast; neither exists weeks after the data end (2026-10-31). Everything else
(calendar, clean same-weekday lags, day-type baselines, holiday memory, station profile, venue events)
is rebuilt here with the same definitions as ../颱風誤差改善/src/v2/dataset.py.
Typhoon flags and venue events are set to 0 in the forecast: the page adds them from the user's input.

Steps
  backtest  train <= 2026-07-31, forecast 2026-08-01 .. 10-31 recursively (same 92-day horizon), score
            against the actual counts -> error by day type and by horizon week, range quantiles
  final     train <= 2026-10-31, forecast 2026-11-01 .. 2027-01-31
Run with the team's venv (xgboost, pandas 3):  ..\\颱风誤差改善\\.venv\\Scripts\\python.exe src/v2/future_model.py
Output: data/processed/future/  (pred_backtest_<tag>.csv.gz, backtest_<tag>.json, pred_future.csv.gz, calendar_future.csv)
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

sys.path.insert(0, str(Path(__file__).parent))
import calendar_future                # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MAIN = ROOT.parent / "颱風誤差改善"
TABLE = MAIN / "data" / "processed" / "model_table_allwx.pkl"
CALDIR = ROOT / "data" / "external" / "calendar"
OUT = ROOT / "data" / "processed" / "future"
OUT.mkdir(parents=True, exist_ok=True)

HOURS = [0, 1] + list(range(5, 24))
LATE = {20, 21, 22, 23, 0, 1}
CAT = ["o", "holiday_type", "custom", "zone", "st_cluster"]
BASE = ["o", "hour", "dow", "month", "months_open", "lag7", "lag14", "lag21", "lag28", "med4", "mean4",
        "sun4", "wk4", "st_weekend_ratio", "st_am_share", "st_daily_mean"]           # lag1d left out
CAL = ["is_workday", "is_makeup_workday", "holiday_type", "holiday_block_len", "holiday_block_pos",
       "pre_long_holiday", "post_long_holiday", "typhoon_off", "typhoon_off_tpe", "typhoon_off_ntpc",
       "typhoon_day_idx", "typhoon_p1", "sea_warning", "land_warning", "nye",
       "labor_day", "weekday_off", "cny", "chuxi", "long_weekend", "zhongyuan", "vac_mismatch",
       "base_adj", "warn_gust", "sat4", "block_first", "block_last", "hol_ly_h", "hol_ly_d"]
EVENT = ["ev_concert", "ev_baseball", "ev_expo_public", "ev_expo_trade", "ev_other", "ev_fireworks", "ev_n", "ev_near"]
FEATS = BASE + CAL + EVENT
HOLIDAY_GROUPS = [("除夕", "春節"), ("小年夜", "春節"), ("春節", "春節"), ("初", "春節"), ("清明", "清明兒童"), ("兒童", "清明兒童"),
                  ("端午", "端午"), ("中秋", "中秋"), ("國慶", "國慶"), ("開國", "元旦"), ("元旦", "元旦"),
                  ("和平", "228"), ("勞動", "勞動節"), ("教師", "教師節"), ("孔子", "教師節"), ("光復", "光復節"),
                  ("行憲", "行憲"), ("掃墓", "清明兒童")]


def holiday_group(name):
    if not isinstance(name, str) or not name.strip():
        return "none"
    for k, grp in HOLIDAY_GROUPS:
        if k in name:
            return grp
    return "其他假日"


# ---------------------------------------------------------------- calendar for days after the data end
def calendar_features(c):
    """same definitions as dataset.load_calendar (no warning file: flags stay 0)"""
    c = c.sort_values("date").reset_index(drop=True)
    off = (c.is_workday == 0).values
    blen, bpos = np.zeros(len(c), int), np.zeros(len(c), int)
    i = 0
    while i < len(c):
        if off[i]:
            j = i
            while j < len(c) and off[j]:
                j += 1
            blen[i:j] = j - i
            bpos[i:j] = np.arange(1, j - i + 1)
            i = j
        else:
            i += 1
    c["holiday_block_len"], c["holiday_block_pos"] = blen, bpos
    named = c.holiday_name.fillna("").str.strip() != ""
    c["holiday_type"] = np.where(named & (c.is_workday == 0), c.holiday_name.map(holiday_group), "none")
    c["typhoon_off"] = c[["typhoon_off_tpe", "typhoon_off_ntpc"]].max(axis=1)
    c["typhoon_day_idx"] = 0
    c["typhoon_p1"] = 0
    c["typhoon_p2"] = 0
    nxt_off = np.r_[off[1:], False]
    prv_off = np.r_[False, off[:-1]]
    c["pre_long_holiday"] = ((c.is_workday == 1) & nxt_off & (np.r_[blen[1:], 0] >= 3)).astype(int)
    c["post_long_holiday"] = ((c.is_workday == 1) & prv_off & (np.r_[0, blen[:-1]] >= 3)).astype(int)
    c["custom"] = c.custom_name.fillna("").str.strip().replace("", "none")
    c["nye"] = (c.date.dt.strftime("%m-%d") == "12-31").astype(int)
    c["labor_day"] = ((c.date.dt.strftime("%m-%d") == "05-01") & (c.is_workday == 1)).astype(int)
    c["weekday_off"] = ((c.is_workday == 0) & (c.date.dt.dayofweek < 5)).astype(int)
    c["cny"] = (c.holiday_type == "春節").astype(int)
    c["chuxi"] = c.holiday_name.fillna("").str.contains("除夕").astype(int)
    c["long_weekend"] = (c.holiday_block_len >= 3).astype(int)
    c["zhongyuan"] = c.custom.str.contains("中元").astype(int)
    sv = c.set_index("date").school_vacation
    c["vac_mismatch"] = (sv - sum(sv.shift(7 * k) for k in (1, 2, 3, 4)) / 4).fillna(0).values
    c["special"] = ((c.holiday_type != "none") | (c.is_makeup_workday == 1) | (c.typhoon_off > 0)
                    | (c.nye == 1) | (c.labor_day == 1)).astype(int)
    c["block_first"] = ((c.is_workday == 0) & (c.holiday_block_pos == 1) & (c.holiday_block_len >= 3)).astype(int)
    c["block_last"] = ((c.is_workday == 0) & (c.holiday_block_len >= 3)
                       & (c.holiday_block_pos == c.holiday_block_len)).astype(int)
    return c


CAL_DAY = ["is_workday", "is_makeup_workday", "holiday_type", "holiday_block_len", "holiday_block_pos",
           "pre_long_holiday", "post_long_holiday", "typhoon_off", "typhoon_off_tpe", "typhoon_off_ntpc",
           "typhoon_day_idx", "typhoon_p1", "typhoon_p2", "sea_warning", "land_warning", "nye", "labor_day",
           "weekday_off", "cny", "chuxi", "long_weekend", "zhongyuan", "vac_mismatch", "custom", "special",
           "block_first", "block_last"]


# ---------------------------------------------------------------- recursive history features
class Panel:
    """n_clean[station, hour, day]: actual clean counts up to `cut`, then the model's own predictions"""

    def __init__(self, g, cut, days):
        self.st = sorted(g.o.astype(str).unique())
        self.si = {s: i for i, s in enumerate(self.st)}
        self.hi = {h: i for i, h in enumerate(HOURS)}
        self.days = days
        self.di = {d: i for i, d in enumerate(days)}
        self.v = np.full((len(self.st), len(HOURS), len(days)), np.nan, np.float32)
        h = g[(g.date <= cut) & g.clean]
        self.v[h.o.astype(str).map(self.si).values, h.hour.map(self.hi).values, h.date.map(self.di).values] = h.n.values

    def features(self, d, dayrow):
        """lag7..lag28, med4, mean4 (with lag35/42 fallback), sun4, wk4, sat4 for every station-hour on day d"""
        t = self.di[d]
        lag = {k: self.v[:, :, t - 7 * k] for k in range(1, 7)}
        l4 = np.stack([lag[k] for k in (1, 2, 3, 4)], -1)
        l6 = np.stack([lag[k] for k in range(1, 7)], -1)
        with np.errstate(all="ignore"):
            import warnings
            warnings.simplefilter("ignore")
            med4 = np.where(np.isnan(np.nanmedian(l4, -1)), np.nanmedian(l6, -1), np.nanmedian(l4, -1))
            mean4 = np.where(np.isnan(np.nanmean(l4, -1)), np.nanmean(l6, -1), np.nanmean(l4, -1))
        out = {"lag7": lag[1], "lag14": lag[2], "lag21": lag[3], "lag28": lag[4], "med4": med4, "mean4": mean4}
        wds = np.array([x.weekday() for x in self.days])
        late = np.array([h in LATE for h in HOURS])
        for name, mask in (("sun4", wds == 6), ("wk4", wds < 5), ("sat4", wds == 5)):
            res = np.full((len(self.st), len(HOURS)), np.nan, np.float32)
            for lateflag in (False, True):
                cut = t - (1 if lateflag else 0)                 # source strictly before D (late hours: before D-1)
                idx = np.where(mask[:cut])[0][::-1][:60]         # recent same-type days, newest first
                sub = self.v[:, late == lateflag][:, :, idx]     # [s, h, k]
                vals = np.full(sub.shape[:2], np.nan, np.float32)
                for si in range(sub.shape[0]):
                    for hj in range(sub.shape[1]):
                        x = sub[si, hj]
                        x = x[~np.isnan(x)][:4]
                        if len(x) >= 2:
                            vals[si, hj] = np.median(x)
                res[:, late == lateflag] = vals
            out[name] = res
        # base_adj (dataset.py): first weekday of a long weekend -> Saturday baseline; off-day -> Sunday;
        # make-up workday -> weekday; else med4
        first_wd = dayrow.block_first == 1 and dayrow.weekday_off == 1 and dayrow.typhoon_off == 0
        offday = dayrow.weekday_off == 1 or dayrow.typhoon_off > 0
        if first_wd:
            b = np.where(np.isnan(out["sat4"]), out["sun4"], out["sat4"])
        elif offday:
            b = out["sun4"]
        elif dayrow.is_makeup_workday == 1:
            b = out["wk4"]
        else:
            b = med4
        out["base_adj"] = np.where(np.isnan(b), med4, b)
        return out

    def put(self, d, pred, clean):
        if clean:
            self.v[:, :, self.di[d]] = pred


def hol_memory(g, d, key, cut):
    """hol_ly_h / hol_ly_d: log ratio on the latest same occasion >= 300 days earlier (dataset.add_holiday_memory)"""
    if not key:
        return None, None
    k = g._key == key
    src = g[k & (g.date <= min(d - pd.Timedelta(days=300), pd.Timestamp(cut))) & (g.typhoon_off == 0) & g.base_adj.notna()]
    if src.empty:
        return None, None
    src = src[src.date == src.date.max()]
    h = np.log((src.n + 20) / (src.base_adj + 20))
    sd = src.groupby("o", observed=True)[["n", "base_adj"]].sum()
    dd = np.log((sd.n + 100) / (sd.base_adj + 100))
    return pd.Series(h.values, index=pd.MultiIndex.from_arrays([src.o.astype(str).values, src.hour.values])), dd


def occ_key(r):
    if r.custom != "none":
        return r.custom
    if r.holiday_type != "none":
        return "H:" + r.holiday_type
    if r.nye == 1:
        return "nye"
    if r.block_first == 1:
        return "block_first"
    return ""


def train(g, cut):
    cache = OUT / f"xgb_{cut}.json"
    if cache.exists():
        m = xgb.Booster()
        m.load_model(cache)
        print(f"  model <= {cut} loaded from {cache.name}", flush=True)
        return m
    fit = g[(g.date <= cut) & (g.med4.notna() | g.mean4.notna())]
    w = fit.base_adj.fillna(fit.med4).fillna(fit.mean4).fillna(0).clip(lower=1).values
    params = dict(eta=0.05, max_depth=10, subsample=0.8, colsample_bytree=0.8, tree_method="hist",
                  max_cat_to_onehot=1, nthread=0, objective="reg:absoluteerror")
    t0 = time.time()
    m = xgb.train(params, xgb.DMatrix(fit[FEATS], fit.y.values, weight=w, enable_categorical=True), 1500)
    print(f"  trained on {len(fit):,} rows <= {cut} in {time.time() - t0:.0f}s", flush=True)
    m.save_model(cache)
    return m


def forecast(g, m, cal, cut, start, end, static, cats):
    days = pd.date_range(g.date.min(), end)
    P = Panel(g, cut, days)
    out = []
    for d in pd.date_range(start, end):
        r = cal.loc[d]
        f = P.features(d, r)
        rows = pd.DataFrame({"o": np.repeat(P.st, len(HOURS)), "hour": np.tile(HOURS, len(P.st))})
        for k, v in f.items():
            rows[k] = v.reshape(-1)
        for c in CAL_DAY:
            rows[c] = r[c]
        rows["typhoon_off"] = rows["typhoon_off_tpe"] = rows["typhoon_off_ntpc"] = 0
        rows["typhoon_day_idx"] = rows["typhoon_p1"] = rows["sea_warning"] = rows["land_warning"] = 0
        rows["warn_gust"] = 0.0
        for c in EVENT:
            rows[c] = -1 if c == "ev_near" else 0
        rows["dow"], rows["month"] = d.weekday(), d.month
        rows = rows.merge(static, on="o", how="left")
        hh, hd = hol_memory(g, d, occ_key(r), cut)
        rows["hol_ly_h"] = np.nan if hh is None else hh.reindex(pd.MultiIndex.from_arrays([rows.o, rows.hour])).values
        rows["hol_ly_d"] = np.nan if hd is None else rows.o.map(hd).values
        # stations not open yet on d (none after 2026-08-30) or without any history stay out
        rows = rows[rows.o.isin(static.o)]
        X = rows[FEATS].copy()
        for c in CAT:
            if c in X:
                X[c] = pd.Categorical(X[c].astype(str), categories=cats[c])
        p = np.clip(np.expm1(m.predict(xgb.DMatrix(X, enable_categorical=True))), 0, None)
        # cold start (walkforward.py): rows without any history use the day-type baseline
        cold = np.isnan(rows.med4.values) & np.isnan(rows.mean4.values)
        p[cold] = np.nan_to_num(rows.base_adj.values[cold])
        rows["pred"] = p
        full = np.full((len(P.st), len(HOURS)), np.nan, np.float32)
        full[rows.o.map(P.si).values, rows.hour.map(P.hi).values] = p
        P.put(d, full, clean=(r.special == 0))
        out.append(rows[["o", "hour", "pred", "base_adj", "med4", "sun4", "wk4"]].assign(date=d))
        if d.day == 1 or d == pd.Timestamp(end):
            print(f"  {d.date()} network {p.sum():,.0f}", flush=True)
    return pd.concat(out, ignore_index=True)


def wape(a, p):
    return float(np.abs(a - p).sum() / max(a.sum(), 1) * 100)


def main():
    t0 = time.time()
    g = pd.read_pickle(TABLE)
    g = g[g.hour.isin(HOURS)]
    g["o"] = g.o.astype(str)
    ev_here = (g.ev_near == 0) & (g.ev_n > 0)                      # --ev-rule all (model_table_allwx)
    g["clean"] = (g.special == 0) & ~ev_here
    g["_key"] = [occ_key(r) for r in g[["custom", "holiday_type", "nye", "block_first"]].astype(
        {"custom": str, "holiday_type": str}).itertuples()]
    cats = {c: [str(x) for x in (g[c].cat.categories if hasattr(g[c], "cat") else sorted(g[c].astype(str).unique()))]
            for c in CAT}
    for c in CAT:
        g[c] = pd.Categorical(g[c].astype(str), categories=cats[c])
    static = g.drop_duplicates("o")[["o", "st_weekend_ratio", "st_am_share", "st_daily_mean", "st_cluster", "zone"]].copy()
    static["o"] = static.o.astype(str)
    mo = g.groupby("o", observed=True).months_open.max()          # 36 for old stations; 廣慈 keeps growing
    static["months_open_last"] = static.o.map(mo)
    print(f"table loaded in {time.time() - t0:.0f}s: {len(g):,} rows", flush=True)

    # calendar for every day the forecasts touch: the table's own (through 10-31) + the future calendar
    hist_cal = g.drop_duplicates("date").set_index("date")[CAL_DAY].copy()
    hist_cal["custom"] = hist_cal.custom.astype(str)
    hist_cal["holiday_type"] = hist_cal.holiday_type.astype(str)
    fc = calendar_features(pd.concat([
        g.drop_duplicates("date")[["date", "is_workday", "holiday_name", "is_makeup_workday", "school_vacation",
                                   "custom_name", "typhoon_off_tpe", "typhoon_off_ntpc", "sea_warning", "land_warning"]]
        .query("date >= '2026-09-01'"), calendar_future.future_calendar().drop(columns="estimated")], ignore_index=True)).set_index("date")
    fut_cal = fc.loc["2026-11-01":, CAL_DAY]
    cal = pd.concat([hist_cal, fut_cal])

    def with_months(static_, d_end):
        s = static_.copy()
        s["months_open"] = np.where(s.months_open_last < 36, s.months_open_last + 3, 36).clip(max=36)
        return s.drop(columns="months_open_last")

    def backtest(tag, cut, start, end):
        """pretend the data ends at `cut`: forecast start..end recursively, actual calendar, typhoon flags and events 0"""
        m = train(g, cut)
        bt = forecast(g, m, cal, cut, start, end, with_months(static, end), cats)
        act = g[(g.date >= start) & (g.date <= end)][["o", "hour", "date", "n", "typhoon_off", "holiday_type", "special"]]
        act["o"] = act.o.astype(str)
        bt = bt.merge(act, on=["o", "hour", "date"], how="inner")
        bt["kind"] = np.where(bt.typhoon_off > 0, "typhoon", np.where(bt.holiday_type.astype(str) != "none", "holiday",
                              np.where(bt.date.dt.dayofweek >= 5, "weekend", "workday")))
        bt["week"] = ((bt.date - pd.Timestamp(start)).dt.days // 7 + 1)
        bt["month"] = ((bt.date - pd.Timestamp(start)).dt.days // 30.5 + 1).astype(int)
        res = {"cut": cut, "scored": f"{start} .. {end}", "all_station_hour": wape(bt.n, bt.pred)}
        res["by_kind"] = {k: round(wape(x.n, x.pred), 2) for k, x in bt.groupby("kind")}
        res["days_by_kind"] = bt.groupby("kind").date.nunique().to_dict()
        res["by_week"] = {int(k): round(wape(x.n, x.pred), 2) for k, x in bt.groupby("week")}
        nt = bt[bt.kind != "typhoon"]
        res["by_month_no_typhoon"] = {int(k): round(wape(x.n, x.pred), 2) for k, x in nt.groupby("month")}
        nd = bt.groupby("date")[["n", "pred"]].sum()
        res["network_day"] = wape(nd.n, nd.pred)
        sd = bt.groupby(["o", "date"])[["n", "pred"]].sum()
        res["station_day"] = wape(sd.n, sd.pred)
        try:          # the frozen 1-day-ahead model on the same rows (only 2026-01 .. 10 exist)
            rows = []
            for f in sorted((MAIN / "site" / "data").glob("hourly_2026-*.json")):
                h = json.loads(f.read_text(encoding="utf-8"))
                for dstr, v in h["days"].items():
                    if start <= dstr <= end:
                        for jj, hr in enumerate(h["hours"]):
                            for k, s_ in enumerate(h["stations"]):
                                rows.append((dstr, hr, s_, v["pred"][k][jj]))
            one = pd.DataFrame(rows, columns=["date", "hour", "o", "pred1"])
            one["date"] = pd.to_datetime(one.date)
            b2 = bt.merge(one, on=["date", "hour", "o"], how="inner")
            res["one_day_model_same_rows"] = {"days": int(b2.date.nunique()), "model_1day": wape(b2.n, b2.pred1),
                                              "recursive": wape(b2.n, b2.pred),
                                              "by_kind_1day": {k: round(wape(x.n, x.pred1), 2) for k, x in b2.groupby("kind")}}
        except Exception as e:                                     # noqa: BLE001
            res["one_day_model_same_rows"] = f"not compared: {e}"
        q = bt[(bt.kind != "typhoon") & (bt.pred >= 50)].copy()
        q["r"] = q.n / q.pred
        q["blk"] = pd.cut(q.hour.replace({0: 24, 1: 25}), [4, 9, 16, 20, 26], labels=["05-09", "10-16", "17-20", "21-01"])
        q["dk"] = np.where(q.kind == "workday", "work", "off")
        res["range_quantiles"] = {f"{dk}|{b}": [round(float(x.r.quantile(.1)), 3), round(float(x.r.quantile(.9)), 3)]
                                  for (dk, b), x in q.groupby(["dk", "blk"], observed=True)}
        bt[["date", "o", "hour", "pred", "n", "kind"]].to_csv(OUT / f"pred_backtest_{tag}.csv.gz", index=False)
        (OUT / f"backtest_{tag}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(tag, json.dumps({k: res[k] for k in ("all_station_hour", "by_kind", "by_month_no_typhoon")}, ensure_ascii=False), flush=True)

    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="bt92,bt365,final")
    ap.add_argument("--final-end", default="2027-10-31")
    a = ap.parse_args()
    runs = a.runs.split(",")
    if "bt92" in runs:
        backtest("bt92", "2026-07-31", "2026-08-01", "2026-10-31")
    if "bt365" in runs:
        backtest("bt365", "2025-10-31", "2025-11-01", "2026-10-31")
    if "final" in runs:
        m = train(g, "2026-10-31")
        fu = forecast(g, m, cal, "2026-10-31", "2026-11-01", a.final_end, with_months(static, a.final_end), cats)
        fu[["date", "o", "hour", "pred", "base_adj"]].to_csv(OUT / "pred_future.csv.gz", index=False)
        fc2 = fc.loc["2026-11-01":a.final_end].reset_index()
        est = calendar_future.future_calendar().set_index("date").estimated
        fc2["estimated"] = fc2.date.map(est).fillna(0).astype(int)
        fc2["holiday_name"] = fc2.date.map(calendar_future.future_calendar().set_index("date").holiday_name).fillna("")
        fc2.to_csv(OUT / "calendar_future.csv", index=False)
        print("future network by month", {str(k): int(v) for k, v in fu.groupby(fu.date.dt.to_period("M")).pred.sum().items()})
    print(f"done in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    sys.exit(main())
