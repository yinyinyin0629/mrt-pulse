"""Website data for the surge-warning section: site/data/surges.json.

For 2026 (MAIN fold), every station-day that either surged (actual >= 1.3 x normal, >= 3,000 extra) or got a
warning from the model the evening before (predicted >= 1.15 x normal, >= 1,500 extra), with the reason
known in advance (venue event / folk day / holiday) and the peak hour. Plus the surge scores of the run and of
the reference run over all periods (src/v2/surge_eval.py).
Usage: python src/v2/export_surges.py --tag v3w --ref wind
"""
import argparse
import json
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import surge_eval as se                      # noqa: E402
from dataset import VENUE_STATIONS, EXT      # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
WK = "一二三四五六日"


def reasons():
    """(station, date) -> short text of what was known in advance."""
    out = {}
    for f in (EXT / "events").glob("*.csv"):
        ev = pd.read_csv(f)
        if "venue" not in ev:
            continue
        for _, r in ev.iterrows():
            st = VENUE_STATIONS.get(r.venue)
            if st is None:
                continue
            main, near = st
            for s in ((main,) if isinstance(main, str) else main) + ((near,) if isinstance(near, str) else near):
                out.setdefault((s, str(r.date)[:10]), set()).add(str(r.event_name)[:28])
    return {k: "；".join(sorted(v))[:60] for k, v in out.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="v3w")
    ap.add_argument("--ref", default="wind")
    a = ap.parse_args()
    ref = se.load(a.ref)[["o", "hour", "date", "baseline_adj"]]
    scores = {t: se.score(t, ref)[0] for t in (a.ref, a.tag)}
    p = se.load(a.tag)
    p = p[p.date >= "2026-01-01"].drop(columns="baseline_adj").merge(ref, on=["o", "hour", "date"], how="left")
    sd = se.station_days(p)
    sd = sd[sd.surge | sd.warn].copy()
    h = p.merge(sd[["o", "date"]], on=["o", "date"])
    h["ex"] = h.n - h.baseline_adj
    peak = h.loc[h.groupby(["o", "date"]).ex.idxmax(), ["o", "date", "hour"]]
    sd = sd.merge(peak, on=["o", "date"])
    cal = pd.read_csv(EXT / "calendar" / "calendar_daily.csv", parse_dates=["date"]).set_index("date")
    why = reasons()
    rows = []
    for r in sd.sort_values(["date", "o"]).itertuples():
        d = r.date.strftime("%Y-%m-%d")
        c = cal.loc[r.date] if r.date in cal.index else None
        txt = why.get((r.o, d)) or next((str(c[k]) for k in ("custom_name", "holiday_name")
                                          if c is not None and pd.notna(c[k]) and str(c[k]).strip()), "")
        rows.append({"d": d, "w": WK[r.date.weekday()], "o": r.o, "normal": round(float(r.baseline_adj)),
                     "pred": round(float(r.model)), "act": round(float(r.n)), "surge": bool(r.surge),
                     "warn": bool(r.warn), "peak": int(r.hour), "why": txt})
    out = {"tag": a.tag, "ref": a.ref, "rule": {"surge": se.SURGE, "surge_min": se.SURGE_MIN, "warn": se.WARN,
                                                 "warn_min": se.WARN_MIN},
           "scores": {k: {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items()}
                      for k, v in scores.items()},
           "days": rows}
    f = ROOT / "site" / "data" / "surges.json"
    f.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{f}: {len(rows)} station-days ({sum(r['surge'] for r in rows)} surges, {sum(r['warn'] for r in rows)} warnings)")


if __name__ == "__main__":
    main()
