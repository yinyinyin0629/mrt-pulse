"""How far off is the event page when used as a forecast?

For each event day, in time order, "forecast" its segment loads the way a dispatcher would use the page:
  forecast = its own normal (median of its reference days) + mean extra of all EARLIER days of the same type
and compare with what happened. Scored only on segment-hours that matter (the type's segment-hours with
>= 150 extra per hour on average, as on the page), against two baselines:
  normal only  = no event effect (what you plan with if you ignore the event)
Metrics per type: WAPE of the segment-hour load, and error of the EXTRA passengers (|forecast extra - actual extra|
/ actual extra, summed). Needs >= 3 earlier days of the type to forecast.
Output: deliverables/event_flows/check.csv
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import event_flows as ef                      # noqa: E402
from flows_daily import FOCUS                 # noqa: E402

MIN_PAST = 3


def main():
    dates, load, focus, vload = ef.load_flows()
    di = {d: i for i, d in enumerate(dates)}
    cal = ef.calendar()
    df, ev = ef.instances(cal)
    df = df[df.date.isin(di)].reset_index(drop=True)
    refs = ef.references(df, ev, cal, set(dates))
    ok = [len(x) >= 2 for x in refs]
    df, refs = df[ok].reset_index(drop=True), [x for x, k in zip(refs, ok) if k]
    sh = pd.read_csv(ef.OUT / "segment_hour.csv")
    HI = {h: k for k, h in enumerate(ef.HOURS)}
    fi = {s: i for i, s in enumerate(FOCUS)}
    rows = []
    for typ, g in df.groupby("type"):
        label, stns = ef.TYPES[typ]
        fx = [fi[s] for s in stns if s in fi]
        cells = sh[sh.type == typ]
        if cells.empty:
            continue
        hh, ss = cells.hour.map(HI).values, cells.seg.values
        vl = lambda d: vload[di[d]][fx].astype(np.float32).sum(0)[hh, ss]
        g = g.sort_values("date")
        E = np.stack([vl(d) for d in g.date])                                                   # [n, cells]
        R = np.stack([np.median(np.stack([vl(c) for c in refs[i]]), axis=0) for i in g.index])
        X = E - R
        err_f, err_n, ex_err, ex_tot, base, n = 0.0, 0.0, 0.0, 0.0, 0.0, 0
        for k in range(MIN_PAST, len(g)):
            fc = R[k] + X[:k].mean(0)
            err_f += np.abs(fc - E[k]).sum()
            err_n += np.abs(R[k] - E[k]).sum()
            base += E[k].sum()
            ex_err += np.abs(X[:k].mean(0) - X[k]).sum()
            ex_tot += np.abs(X[k]).sum()
            n += 1
        if n == 0:
            rows.append({"type": typ, "label": label, "days": len(g), "scored_days": 0})
            continue
        rows.append({"type": typ, "label": label, "days": len(g), "scored_days": n, "cells": len(cells),
                     "wape_forecast": round(100 * err_f / base, 1), "wape_normal_only": round(100 * err_n / base, 1),
                     "extra_error": round(100 * ex_err / ex_tot, 1)})
    out = pd.DataFrame(rows)
    out.to_csv(ef.OUT / "check.csv", index=False, encoding="utf-8")
    pd.set_option("display.width", 200)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
