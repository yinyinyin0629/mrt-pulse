"""Walk-forward (expanding window) evaluation with a FROZEN config:
XGBoost, log1p target, absolute error, rows weighted by baseline volume, eta 0.05, 1500 rounds,
features base + calendar + daily rain + venue events.

Folds (train = everything up to the cut, test = next window):
  F1  train <= 2024-06-30  ->  2024-07 .. 2024-12   (凱米/山陀兒/康芮, baseball season)
  F2  train <= 2024-12-31  ->  2025-01 .. 2025-06
  F3  train <= 2025-06-30  ->  2025-07 .. 2025-12
  MAIN train <= 2025-12-31 ->  2026-01 .. 2026-10   (reported as 2026H1 and 2026H2 too)
Usage: python src/v2/walkforward.py --table model_table_rare.pkl --tag rare --folds F1,F2,F3[,MAIN]
"""
import argparse
import json
import numpy as np
import pandas as pd

import train_tabular as tt
from common import load, evaluate, save, OUT, ROOT

FOLDS = {"F1": ("2024-06-30", "2024-07-01", "2024-12-31"), "F2": ("2024-12-31", "2025-01-01", "2025-06-30"),
         "F3": ("2025-06-30", "2025-07-01", "2025-12-31"), "MAIN": ("2025-12-31", "2026-01-01", "2026-10-31")}

ap = argparse.ArgumentParser()
ap.add_argument("--table", default="model_table.pkl")
ap.add_argument("--tag", default="wf")
ap.add_argument("--folds", default="F1,F2,F3")
a = ap.parse_args()

tt.XGB_EXTRA.update({"eta": 0.05})
tt.XGB_ROUNDS = 1500
g, feats = load(("base", "cal", "wxlite", "event"), table=ROOT / "data" / "processed" / a.table)
# review fix: fit only on rows with some history, but SCORE every row (rows without history are the hard
# venue/new-station rows; the model handles missing lags, the baselines fall back to lag1d / 0)
has_hist = g.med4.notna() | g.mean4.notna()
print(f"table {a.table}: {g.date.min().date()} .. {g.date.max().date()}, features {len(feats)}", flush=True)

keep = ["o", "hour", "date", "n", "holiday_type", "is_makeup_workday", "typhoon_off", "typhoon_p1", "typhoon_p2",
        "nye", "st_weekend_ratio"]
res = {}
for f in a.folds.split(","):
    cut, lo, hi = FOLDS[f]
    fit, sc = g[(g.date <= cut) & has_hist], g[(g.date >= lo) & (g.date <= hi)]
    print(f"== {f}: fit {len(fit):,} rows (from {fit.date.min().date()}), score {lo}..{hi} {len(sc):,} rows", flush=True)
    out = sc[[c for c in keep if c in sc]].copy()
    out["baseline"] = tt.base_pred(sc)                  # B0: clean 4-week median
    out["baseline_adj"] = tt.base_pred(sc, adj=True)    # B0adj: day-type-matched baseline (stronger reference)
    out["model"], imp = tt.fit_predict("xgb_l1w", fit, sc, feats)
    # cold-start rule: rows with no 4-6-week or older same-weekday history (a brand-new station's first weeks)
    # were never in the fit set; the model extrapolates badly there (廣慈/奉天宮 opening week ~20x too high),
    # so the day-type baseline (which falls back to yesterday's count) is used instead
    cold = ~has_hist.loc[sc.index]
    out.loc[cold.values, "model"] = out.loc[cold.values, "baseline_adj"]
    print(f"  cold-start rows -> baseline_adj: {int(cold.sum()):,}", flush=True)
    out.to_pickle(OUT / f"wf_{a.tag}_{f}.pkl")
    if f == "MAIN":
        imp.to_csv(OUT / f"wf_{a.tag}_importance.csv")
    cols = ["baseline", "baseline_adj", "model"]
    res[f] = evaluate(out, cols)
    if f == "MAIN":
        for half, (l2, h2) in {"2026H1": ("2026-01-01", "2026-06-30"), "2026H2": ("2026-07-01", "2026-10-31")}.items():
            o2 = out[(out.date >= l2) & (out.date <= h2)]
            res[half] = evaluate(o2, cols)
    for k in [f] + (["2026H1", "2026H2"] if f == "MAIN" else []):
        r = res[k]
        print(f"  {k}: baseline {r['baseline']['station_hour_wape']}  baseline_adj {r['baseline_adj']['station_hour_wape']}"
              f"  model {r['model']['station_hour_wape']}  network-day {r['model']['network_day_wape']}"
              f"  {r['model']['by_day_type']}", flush=True)
save(f"walkforward_{a.tag}.json", res)
