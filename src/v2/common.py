"""Shared feature lists and evaluation for v2 models."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / "data" / "processed" / "model_table.pkl"
OUT = ROOT / "results" / "v2"
OUT.mkdir(parents=True, exist_ok=True)

CAT = ["o", "holiday_type", "custom", "zone", "st_cluster"]
BASE = ["o", "hour", "dow", "month", "months_open",
        "lag7", "lag14", "lag21", "lag28", "med4", "mean4", "lag1d", "sun4", "wk4",
        "st_weekend_ratio", "st_am_share", "st_daily_mean"]
# v1 calendar set (first full run) vs v2 set (after the EDA: day-type baselines, labour day,
# vacation mismatch, 中元, warning x gust; typhoon_p2 and raw school_vacation dropped)
CAL_V1 = ["is_workday", "is_makeup_workday", "holiday_type", "holiday_block_len", "holiday_block_pos",
          "pre_long_holiday", "post_long_holiday", "typhoon_off", "typhoon_off_tpe", "typhoon_off_ntpc",
          "typhoon_day_idx", "typhoon_p1", "typhoon_p2", "sea_warning", "land_warning",
          "custom", "school_vacation", "nye"]
CAL = ["is_workday", "is_makeup_workday", "holiday_type", "holiday_block_len", "holiday_block_pos",
       "pre_long_holiday", "post_long_holiday", "typhoon_off", "typhoon_off_tpe", "typhoon_off_ntpc",
       "typhoon_day_idx", "typhoon_p1", "sea_warning", "land_warning", "nye",
       "labor_day", "weekday_off", "cny", "chuxi", "long_weekend", "zhongyuan", "vac_mismatch",
       "base_adj", "warn_gust",
       # surge scan 2026-12: long-weekend start (Saturday baseline) and per-station same-occasion memory
       "sat4", "block_first", "block_last", "hol_ly_h", "hol_ly_d"]
# EDA v2: daily rain beats hourly; temperature and ordinary-day gusts show no effect
WX = ["zone", "fc_precip_mm", "fc_precip_prev1h", "fc_precip_day", "fc_wet_hours_day", "fc_precip_max_hour"]
WX_OBS = ["obs_precip_mm", "obs_temp", "obs_precip_day"]
# daily-only rain (EDA: daily forecast carries 1.6-2.5x the signal of hourly; hourly features added noise)
WX_LITE = ["fc_precip_day", "fc_wet_hours_day"]


def load(groups=("base", "cal", "wx"), table=None):
    g = pd.read_pickle(table or TABLE)
    for c in CAT:
        if c in g:
            g[c] = g[c].astype("category")
    cols = {"base": BASE, "cal": CAL, "calv1": CAL_V1, "wx": WX, "wxlite": WX_LITE, "obs": WX_OBS,
            "cluster": ["st_cluster"],
            "event": ["ev_concert", "ev_baseball", "ev_expo_public", "ev_expo_trade", "ev_other", "ev_fireworks", "ev_n", "ev_near"]}
    feats = [c for grp in groups for c in cols[grp] if c in g.columns]
    return g, feats


def day_type(df):
    t = np.full(len(df), "normal", dtype=object)
    if "holiday_type" in df:
        t[(df.holiday_type.astype(str) != "none").values] = "holiday"
        t[(df.is_makeup_workday == 1).values] = "makeup_workday"
        # review fix: a holiday that happens to follow a typhoon stays a holiday (e.g. 2026-10-25/26 光復節)
        t[(((df.typhoon_p1 == 1) | (df.typhoon_p2 == 1)) & (df.holiday_type.astype(str) == "none")).values] = "typhoon_after"
        t[(df.typhoon_off > 0).values] = "typhoon_off"
    if "nye" in df:
        t[(df.nye == 1).values] = "nye"
    return t


def wape(a, p):
    a, p = np.asarray(a, float), np.asarray(p, float)
    return float(np.abs(a - p).sum() / max(a.sum(), 1) * 100)


def evaluate(df, pred_cols):
    """df has n, date, o, hour, plus one column per model; returns nested metrics."""
    df = df.copy()
    df["day_type"] = day_type(df)
    res = {}
    for m in pred_cols:
        r = {"station_hour_wape": wape(df.n, df[m])}
        sd = df.groupby(["o", "date"], observed=True)[["n", m]].sum()
        r["station_day_wape"] = wape(sd.n, sd[m])
        nd = df.groupby("date")[["n", m]].sum()
        r["network_day_wape"] = wape(nd.n, nd[m])
        r["by_day_type"] = {k: round(wape(x.n, x[m]), 2) for k, x in df.groupby("day_type")}
        r["days_by_type"] = df.groupby("day_type").date.nunique().to_dict()
        if "st_weekend_ratio" in df:
            st = pd.cut(df.st_weekend_ratio, [0, 0.6, 0.95, 9], labels=["commute", "mixed", "leisure"])
            r["by_station_type"] = {str(k): round(wape(x.n, x[m]), 2) for k, x in df.groupby(st, observed=True)}
        res[m] = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}
    return res


def save(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
