"""Surge evaluation: can the model warn, the evening before, that a station will be far busier than normal?

Overall WAPE hardly moves when event days improve (surge station-days are ~0.5% of rows), so this scores
the days that matter for crowd planning separately.

  normal    = the day-type baseline (baseline_adj) of the FIRST tag, summed over the station-day
  surge day = actual >= 1.3 x normal and >= 3,000 extra entries (typhoon day-offs and the day after excluded)
  warning   = predicted >= 1.15 x normal and >= 1,500 extra (the model says "busier than usual")

Reported per run tag, over all walk-forward periods (2024-07 .. 2026-10):
  recall      share of surge days that got a warning
  precision   share of warnings that were surge days, or at least +15% days (a "near" hit)
  size        predicted extra / actual extra on surge days (1.0 = the size of the surge was right)
  surge WAPE  station-hour WAPE on surge days only
Usage: python src/v2/surge_eval.py wind events   (tags of results/v2/wf_<tag>_*.pkl)
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

RES = Path(__file__).resolve().parents[2] / "results" / "v2"
FOLDS = ["F1", "F2", "F3", "MAIN"]
SURGE, SURGE_MIN = 1.30, 3000
WARN, WARN_MIN = 1.15, 1500


def load(tag):
    p = pd.concat([pd.read_pickle(RES / f"wf_{tag}_{f}.pkl") for f in FOLDS])
    p["o"] = p.o.astype(str)
    return p[~((p.typhoon_off > 0) | (p.typhoon_p1 == 1))]


def station_days(p):
    sd = p.groupby(["o", "date"])[["n", "model", "baseline_adj"]].sum().reset_index()
    sd["surge"] = (sd.n >= SURGE * sd.baseline_adj) & (sd.n - sd.baseline_adj >= SURGE_MIN)
    sd["near"] = sd.n >= WARN * sd.baseline_adj
    sd["warn"] = (sd.model >= WARN * sd.baseline_adj) & (sd.model - sd.baseline_adj >= WARN_MIN)
    return sd


def score(tag, ref=None):
    p = load(tag)
    if ref is not None:   # one fixed "normal" for every run, so all runs are scored on the same surge days
        p = p.drop(columns="baseline_adj").merge(ref, on=["o", "hour", "date"], how="left")
    sd = station_days(p)
    s = sd[sd.surge]
    w = sd[sd.warn]
    key = pd.MultiIndex.from_frame(p[["o", "date"]])
    on = key.isin(pd.MultiIndex.from_frame(s[["o", "date"]]))
    hp = p[on]
    return {
        "surge days": int(len(s)),
        "recall": float(s.warn.mean()),
        "warnings": int(len(w)),
        "precision": float(w.surge.mean()) if len(w) else np.nan,
        "precision (+15%)": float(w.near.mean()) if len(w) else np.nan,
        "size": float((s.model - s.baseline_adj).sum() / (s.n - s.baseline_adj).sum()),
        "surge WAPE": float(np.abs(hp.n - hp.model).sum() / hp.n.sum() * 100),
        "all WAPE": float(np.abs(p.n - p.model).sum() / p.n.sum() * 100),
    }, sd


if __name__ == "__main__":
    tags = sys.argv[1:] or ["wind"]
    out, sds = {}, {}
    ref = load(tags[0])[["o", "hour", "date", "baseline_adj"]]   # "normal" = the first tag's day-type baseline
    for t in tags:
        out[t], sds[t] = score(t, ref)
    df = pd.DataFrame(out).T
    pd.set_option("display.width", 200)
    print(df.round(3).to_string())
    # which stations carry the surges, and how each run did there
    s = sds[tags[0]]
    s = s[s.surge]
    top = s.groupby("o").size().sort_values(ascending=False).head(15).index
    rows = {}
    for t in tags:
        x = sds[t]
        x = x[x.surge & x.o.isin(top)]
        rows[t] = x.groupby("o").apply(lambda z: f"{z.warn.mean():.0%} / {(z.model - z.baseline_adj).sum() / (z.n - z.baseline_adj).sum():.2f}")
    print("\nrecall / size at the stations with the most surge days:")
    print(pd.DataFrame(rows).loc[top].assign(days=s.groupby("o").size().loc[top]).to_string())
    (RES / f"surge_eval_{'_'.join(tags)}.json").write_text(df.to_json(force_ascii=False, indent=1), encoding="utf-8")
