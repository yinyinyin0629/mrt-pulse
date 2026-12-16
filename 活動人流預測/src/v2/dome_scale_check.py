"""Taipei Dome: can the size of each event make the segment forecast better than the flat average?

Every Dome event day, in time order, is forecast from EARLIER Dome days of the same type (>= 3 needed):
  flat        normal + mean extra of earlier days                         (what the page does now)
  start       same, but only earlier days with the same start (day game < 17:00 / evening)  [falls back to flat]
  attend      start pattern per attendee x this day's attendance (est_attendance in the event file)
              [falls back to start when attendance is missing]
  model       start pattern per predicted extra entry x the main model's predicted extra entries at
              國父紀念館 + 市政府 that day (walk-forward predictions, 2024-07 .. 2026-10 only)
  oracle      start pattern per actual extra entry x the ACTUAL extra entries that day (upper bound: perfect size)
Scored on the type's segment-hours listed on the page (segment_hour.csv), all versions on the same days.
Output: deliverables/event_flows/dome_check.csv
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import event_flows as ef                      # noqa: E402
from flows_daily import FOCUS                 # noqa: E402

ROOT = ef.ROOT
MIN_PAST = 3
VENUE = ["國父紀念館", "市政府"]


def attendance():
    e = pd.concat([pd.read_csv(ef.EXT / "events" / f) for f in ("taipei_dome.csv", "taipei_dome_2023.csv")])
    e["date"] = pd.to_datetime(e.date)
    e["est_attendance"] = pd.to_numeric(e.est_attendance, errors="coerce")
    return e.groupby("date").est_attendance.max()


def entries_extra():
    """actual and predicted extra entries (vs the day-type baseline) at the venue stations, per date"""
    g = pd.read_csv(ROOT / "data" / "processed" / "station_entries.csv.gz", usecols=["o", "date", "n", "base_adj"], parse_dates=["date"])
    g = g[g.o.astype(str).isin(VENUE)]
    act = g.groupby("date").apply(lambda x: (x.n - x.base_adj).sum())
    pr = pd.concat([pd.read_pickle(ROOT / "results" / "v2" / f"wf_v3w_{f}.pkl") for f in ("F1", "F2", "F3", "MAIN")])
    pr = pr[pr.o.astype(str).isin(VENUE)]
    pred = pr.groupby("date").apply(lambda x: (x.model - x.baseline_adj).sum())
    return act, pred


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
    att = attendance()
    act, pred = entries_extra()
    out = []
    for typ in ("dome_baseball_night", "dome_baseball_day", "dome_concert"):
        g = df[df.type == typ].sort_values("date")
        fx = [fi[s] for s in VENUE]
        cells = sh[sh.type == typ]
        hh, ss = cells.hour.map(HI).values, cells.seg.values
        vl = lambda d: vload[di[d]][fx].astype(np.float32).sum(0)[hh, ss]
        E = np.stack([vl(d) for d in g.date])
        R = np.stack([np.median(np.stack([vl(c) for c in refs[i]]), axis=0) for i in g.index])
        X = E - R
        st = g.start.fillna("").astype(str).str[:2]
        day = (pd.to_numeric(st, errors="coerce") < 17).values        # missing start time = evening
        A = g.date.map(att).values.astype(float)
        ACT = g.date.map(act).values.astype(float)
        PR = g.date.map(pred).values.astype(float)
        err = {k: 0.0 for k in ("flat", "start", "attend", "model", "oracle", "normal")}
        err_m = {k: 0.0 for k in ("flat", "start", "model", "oracle")}
        base = base_m = 0.0
        n = n_att = n_m = 0
        for k in range(MIN_PAST, len(g)):
            same = [j for j in range(k) if day[j] == day[k]]
            pool = same if len(same) >= MIN_PAST else list(range(k))

            def scaled(size):            # pattern per unit of size, from earlier days in the pool with that size
                js = [j for j in pool if size[j] == size[j] and size[j] > 0]
                if len(js) < MIN_PAST or not (size[k] == size[k] and size[k] > 0):
                    return None
                return X[js].sum(0) / size[js].sum() * size[k]
            f = {"normal": R[k], "flat": R[k] + X[:k].mean(0), "start": R[k] + X[pool].mean(0)}
            sa = scaled(A)
            f["attend"] = R[k] + (sa if sa is not None else X[pool].mean(0))
            so = scaled(np.clip(ACT, 1, None))
            f["oracle"] = R[k] + (so if so is not None else X[pool].mean(0))
            for key in err:
                if key == "model":
                    continue
                err[key] += np.abs(f[key] - E[k]).sum()
            base += E[k].sum(); n += 1; n_att += sa is not None
            sm = scaled(np.clip(PR, 1, None))
            if sm is not None and PR[k] == PR[k]:
                fm = R[k] + sm
                for key, v in (("flat", f["flat"]), ("start", f["start"]), ("model", fm), ("oracle", f["oracle"])):
                    err_m[key] += np.abs(v - E[k]).sum()
                base_m += E[k].sum(); n_m += 1
        row = {"type": typ, "scored_days": n, "days_with_attendance": n_att}
        row.update({f"wape_{k}": round(100 * v / base, 1) for k, v in err.items() if k != "model"})
        row["model_days"] = n_m
        if n_m:
            row.update({f"model_period_{k}": round(100 * v / base_m, 1) for k, v in err_m.items()})
        out.append(row)
    o = pd.DataFrame(out)
    o.to_csv(ef.OUT / "dome_check.csv", index=False, encoding="utf-8")
    print(o.T.to_string())


if __name__ == "__main__":
    main()
