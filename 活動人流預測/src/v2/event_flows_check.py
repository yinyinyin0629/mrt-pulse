"""How far off is the event page when used as a forecast?

For each event day, in time order, "forecast" its segment loads the way a dispatcher would use the page, from
EARLIER days of the same type only (>= 3 needed), and compare with what happened:
  forecast       its own normal (median of its reference days) + mean extra of the earlier days    (page, "全部")
  daycls         same, but only earlier days of the same kind of day (weekday / weekend or holiday),
                 falling back to all earlier days when there are fewer than 3                         (page, 平日／假日)
  start          earlier days' extra shifted by the difference in start time (whole hours, service order)
                 before averaging; days without a start time use the type's usual start
  both           daycls pool + start shift (what the page does when start time and kind of day are given)
  normal only    no event effect (what you plan with if you ignore the event)
Scored on the segment-hours the page would list, picked from the earlier days only (>= 150 extra per hour and
>= 1.15 x normal on average), so the test does not peek at later events.
range_hit: share of those segment-hours whose actual extra fell inside the page's range (25th-75th percentile of the
earlier days; about 50% if the range is honest).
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
shift = ef.shift


def main():
    dates, load, focus, vload = ef.load_flows()
    di = {d: i for i, d in enumerate(dates)}
    cal = ef.calendar()
    df, ev = ef.instances(cal)
    df = df[df.date.isin(di)].reset_index(drop=True)
    refs = ef.references(df, ev, cal, set(dates))
    ok = [len(x) >= 2 for x in refs]
    df, refs = df[ok].reset_index(drop=True), [x for x, k in zip(refs, ok) if k]
    fi = {s: i for i, s in enumerate(FOCUS)}
    rows = []
    for typ, g in df.groupby("type"):
        label, stns = ef.TYPES[typ]
        fx = [fi[s] for s in stns if s in fi]
        vl = lambda d: vload[di[d]][fx].astype(np.float32).sum(0)                              # [H, 2E]
        g = g.sort_values("date")
        E = np.stack([vl(d) for d in g.date])                                                   # [n, H, 2E]
        R = np.stack([np.median(np.stack([vl(c) for c in refs[i]]), axis=0) for i in g.index])
        X = E - R
        cls = np.array([ef.day_class(d, cal) for d in g.date])
        st = pd.to_datetime(g.start.fillna("").astype(str).str[:5], format="%H:%M", errors="coerce")
        sh = (st.dt.hour + st.dt.minute / 60).values
        has_start = np.isfinite(sh).sum() >= MIN_PAST
        if has_start:
            sh = np.where(np.isfinite(sh), sh, np.nanmedian(sh))
        err = {k: 0.0 for k in ("forecast", "daycls", "start", "both", "normal_only")}
        ex_err = ex_tot = base = 0.0
        n = ncell = hit = 0
        for k in range(MIN_PAST, len(g)):
            mE, mR = E[:k].mean(0), R[:k].mean(0)
            sel = (mE - mR >= 150) & (mE >= 1.15 * mR)
            if not sel.any():
                continue
            same = np.nonzero(cls[:k] == cls[k])[0]
            pool = same if len(same) >= MIN_PAST else np.arange(k)
            fc = {"forecast": R[k] + X[:k].mean(0), "daycls": R[k] + X[pool].mean(0), "normal_only": R[k]}
            fc["start"] = (R[k] + np.mean([shift(X[j], int(round(sh[k] - sh[j]))) for j in range(k)], axis=0)
                           if has_start else fc["forecast"])
            fc["both"] = (R[k] + np.mean([shift(X[j], int(round(sh[k] - sh[j]))) for j in pool], axis=0)
                          if has_start else fc["daycls"])
            for key, f in fc.items():
                err[key] += np.abs(f - E[k])[sel].sum()
            base += E[k][sel].sum()
            ex_err += np.abs(X[:k].mean(0) - X[k])[sel].sum()
            ex_tot += np.abs(X[k])[sel].sum()
            Xp = np.stack([shift(X[j], int(round(sh[k] - sh[j]))) for j in pool]) if has_start else X[pool]
            lo, hi = np.percentile(Xp, 25, axis=0), np.percentile(Xp, 75, axis=0)
            hit += int(((X[k] >= lo) & (X[k] <= hi))[sel].sum())
            n += 1; ncell += int(sel.sum())
        if n == 0:
            rows.append({"type": typ, "label": label, "days": len(g), "scored_days": 0})
            continue
        row = {"type": typ, "label": label, "days": len(g), "scored_days": n, "cells": round(ncell / n)}
        row.update({f"wape_{k}": round(100 * v / base, 1) for k, v in err.items()})
        if not has_start:
            row["wape_start"] = row["wape_both"] = None
        row["extra_error"] = round(100 * ex_err / ex_tot, 1)
        row["range_hit"] = round(100 * hit / ncell, 1)
        rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(ef.OUT / "check.csv", index=False, encoding="utf-8")
    pd.set_option("display.width", 220)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
