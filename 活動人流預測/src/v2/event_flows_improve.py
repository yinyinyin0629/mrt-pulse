"""Can the event-day segment forecast get better? Compares variants, each from EARLIER days only.

base     page method: same kind of day (weekday / off) + lined up on start time, mean extra   (event_flows_check "both")
median   median instead of mean (one huge event does not pull the average)
recent   weights halve every HALF days back (ridership and crowds change over the years)
series   if the same show ran in the last 10 days (same name), blend its extra with the pool: 50/50, 75/25 (series75) or only it (series100)
attend   extra per attendee x this day's attendance (types with >= 60% attendance data), else base
best     per type, the variant with the lowest error on the FIRST half of the days, scored on the SECOND half
         (so picking the winner does not peek either)
Scored like event_flows_check.py: WAPE on the segment-hours the page would list.
Output: deliverables/event_flows/improve.csv
Usage: python src/v2/event_flows_improve.py
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import event_flows as ef                      # noqa: E402
from flows_daily import FOCUS                 # noqa: E402

MIN_PAST = 3
HALF = 365
VARIANTS = ["base", "median", "recent", "series", "series75", "series100", "attend", "recent_series", "contpool", "onenum"]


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
        if len(g) < 10:
            continue
        label, stns = ef.TYPES[typ]
        fx = [fi[s] for s in stns if s in fi]
        vl = lambda d: vload[di[d]][fx].astype(np.float32).sum(0)
        g = g.sort_values("date").reset_index()
        E = np.stack([vl(d) for d in g.date])
        R = np.stack([np.median(np.stack([vl(c) for c in refs[i]]), axis=0) for i in g["index"]])
        X = E - R
        cls = np.array([ef.day_class(d, cal) for d in g.date])
        st = pd.to_datetime(g.start.fillna("").astype(str).str[:5], format="%H:%M", errors="coerce")
        sh = (st.dt.hour + st.dt.minute / 60).values
        has_start = np.isfinite(sh).sum() >= MIN_PAST
        sh = np.where(np.isfinite(sh), sh, np.nanmedian(sh)) if has_start else np.zeros(len(g))
        att = pd.to_numeric(g.attendance, errors="coerce").values
        use_att = np.isfinite(att).mean() >= 0.6
        name = g.name.fillna("").astype(str).str[:12].values
        days = g.date.values
        err = {v: [] for v in VARIANTS}; base = []
        for k in range(MIN_PAST, len(g)):
            mE, mR = E[:k].mean(0), R[:k].mean(0)
            sel = (mE - mR >= 150) & (mE >= 1.15 * mR)
            if not sel.any():
                continue
            same = np.nonzero(cls[:k] == cls[k])[0]
            pool = same if len(same) >= MIN_PAST else np.arange(k)
            Xs = np.stack([ef.shift(X[j], int(round(sh[k] - sh[j]))) for j in pool])
            age = (days[k] - days[pool]).astype("timedelta64[D]").astype(float)
            w = 0.5 ** (age / HALF); w = w / w.sum()
            f = {"base": Xs.mean(0), "median": np.median(Xs, 0), "recent": np.tensordot(w, Xs, 1)}
            prev = [j for j in range(k) if name[j] and name[j] == name[k] and 0 < (days[k] - days[j]).astype("timedelta64[D]").astype(int) <= 10]
            if prev:
                xp = ef.shift(X[prev[-1]], int(round(sh[k] - sh[prev[-1]])))
                f["series"] = 0.5 * xp + 0.5 * f["base"]
                f["recent_series"] = 0.5 * xp + 0.5 * f["recent"]
                f["series75"] = 0.75 * xp + 0.25 * f["base"]
                # one number only: how many more people than normal the previous show brought (total), used to
                # scale the usual pattern, half-way towards the usual size (what the page can ask for)
                r_ = max(0.2, xp[sel].sum() / max(f["base"][sel].sum(), 1))
                f["onenum"] = f["base"] * (0.5 + 0.5 * r_)
                f["series100"] = xp
            else:
                f["series"], f["recent_series"] = f["base"], f["recent"]
                f["series75"] = f["series100"] = f["onenum"] = f["base"]
            # contpool: a continuation day (same show the day before .. 3 days before) uses only earlier continuation
            # days of the type (no actual numbers of yesterday needed: what the offline page can do)
            cont = np.array([any(name[j] and name[j] == name[i] and 0 < (days[i] - days[j]).astype("timedelta64[D]").astype(int) <= 3
                                 for j in range(i)) for i in range(k + 1)])
            cp = np.nonzero(cont[:k] == cont[k])[0]
            if len(cp) >= MIN_PAST:
                f["contpool"] = np.stack([ef.shift(X[j], int(round(sh[k] - sh[j]))) for j in cp]).mean(0)
            else:
                f["contpool"] = f["base"]
            ja = [i for i, j in enumerate(pool) if np.isfinite(att[j]) and att[j] > 0]
            if use_att and np.isfinite(att[k]) and len(ja) >= MIN_PAST:
                f["attend"] = Xs[ja].sum(0) / att[pool][ja].sum() * att[k]
            else:
                f["attend"] = f["base"]
            for v in VARIANTS:
                err[v].append(np.abs(R[k] + f[v] - E[k])[sel].sum())
            base.append(E[k][sel].sum())
        if not base:
            continue
        base = np.array(base); h = len(base) // 2
        row = {"type": typ, "label": label, "scored_days": len(base)}
        for v in VARIANTS:
            e = np.array(err[v]); row[v] = round(100 * e.sum() / base.sum(), 1)
        # pick the winner on the first half, score it on the second half
        first = {v: np.sum(err[v][:h]) / base[:h].sum() for v in VARIANTS}
        win = min(first, key=first.get)
        row["best_variant"] = win
        row["base_2nd_half"] = round(100 * np.sum(err["base"][h:]) / base[h:].sum(), 1)
        row["best_2nd_half"] = round(100 * np.sum(err[win][h:]) / base[h:].sum(), 1)
        rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(ef.OUT / "improve.csv", index=False, encoding="utf-8")
    pd.set_option("display.width", 250)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
