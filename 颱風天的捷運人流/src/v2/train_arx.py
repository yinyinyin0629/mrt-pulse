"""Classical time-series baseline (replaces SARIMAX: statsmodels' compiled modules are blocked by the
machine's application-control policy). ARX on the network daily total:

  log(total_t) = c + a1*log(total_{t-1}) + a7*log(total_{t-7}) + a14*log(total_{t-14})
                 + day-of-week dummies + known-in-advance exogenous terms + e_t

fitted by ordinary least squares on the fitting period, scored as day-ahead (one-step) forecasts.
"""
import numpy as np
import pandas as pd

from common import load, wape, day_type, save

EXOG = ["is_workday", "is_makeup_workday", "pre_long_holiday", "post_long_holiday", "typhoon_off",
        "typhoon_p1", "nye", "labor_day", "weekday_off", "cny", "chuxi", "long_weekend", "zhongyuan",
        "vac_mismatch", "warn_gust", "fc_precip_day", "fc_wet_hours_day"]


def daily(g):
    d = g.groupby("date").agg(n=("n", "sum"), **{c: (c, "max") for c in EXOG if c in g.columns})
    d["fc_precip_day"] = g.groupby(["date", "zone"], observed=True).fc_precip_day.first().groupby("date").mean()
    hol = g.groupby("date").holiday_type.first().astype(str)
    d["holiday"] = (hol != "none").astype(int)
    for k in ["春節", "清明兒童", "端午", "中秋", "國慶"]:
        d[f"hol_{k}"] = (hol == k).astype(int)
    d["day_type"] = day_type(g.groupby("date").first().reset_index())
    d["ly"] = np.log(d.n)
    for k in (1, 7, 14):
        d[f"ly_{k}"] = d.ly.shift(k)
    dow = pd.get_dummies(d.index.weekday, prefix="dow", drop_first=True).astype(float)
    dow.index = d.index
    return pd.concat([d, dow], axis=1)


def main():
    g, _ = load(("base", "cal", "wx"))
    d = daily(g).dropna(subset=["ly_14"])
    X_cols = [c for c in d.columns if c.startswith(("ly_", "dow_", "hol_")) or c in EXOG + ["holiday"]]
    X = np.c_[np.ones(len(d)), d[X_cols].astype(float).fillna(0).values]
    res = {}
    for stage, fit_end, lo, hi in [("val", "2025-12-31", "2026-01-01", "2026-06-30"),
                                   ("test", "2026-06-30", "2026-07-01", "2026-10-31")]:
        fit = np.asarray(d.index <= fit_end)
        beta, *_ = np.linalg.lstsq(X[fit], d.ly.values[fit], rcond=None)
        sc = np.asarray((d.index >= lo) & (d.index <= hi))
        p = np.exp(X[sc] @ beta)
        a, dt = d.n.values[sc], d.day_type.values[sc]
        res[stage] = {"network_day_wape": round(wape(a, p), 2),
                      "by_day_type": {k: round(wape(a[dt == k], p[dt == k]), 2) for k in pd.unique(dt)}}
        print(stage, res[stage], flush=True)
    res["coefficients_test_fit"] = dict(zip(["const"] + X_cols, np.round(beta, 3).tolist()))
    save("metrics_arx.json", res)


if __name__ == "__main__":
    main()
