"""Calibrate the headway table with ordinary days: the trains already running carry an ordinary day.

line_headway.csv has 13 reported and 47 estimated rows, in coarse hour blocks. Where a block is too sparse for
the hour (e.g. 09 h right after the morning peak), ordinary days would already "need extra trains", which is
an error of the table, not a real shortage. So, per line, kind of day (work / off) and hour:
  need  = 90th percentile, over clean days of the last 12 months (no holiday, typhoon, make-up day, event),
          of trains needed by the busiest segment of the line (hour average, train full at 80 %)
  headway_min = min(table headway, 60 / need)  ->  never sparser than what an ordinary day needs
Output: deliverables/event_flows/line_headway_cal.csv (one row per line, day and hour; same columns as
line_headway.csv plus headway_table and calibrated). line_headway.csv itself is kept unchanged.
Usage: python src/v2/calibrate_headway.py   (before forecast_segments.py and build_standalone.py)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from forecast_segments import calendar, HOURS, FULL, FLOWS, DLV   # noqa: E402


def main():
    kind_of, clean = calendar()
    inst = pd.read_csv(DLV / "instances.csv", encoding="utf-8-sig")
    clean -= set(inst.date)
    seg = pd.read_csv(DLV / "segments.csv", encoding="utf-8-sig").sort_values("seg")
    line_of = seg.line.values
    cap = pd.read_csv(DLV / "line_capacity.csv", encoding="utf-8-sig").set_index("line").capacity.astype(float)
    hw = pd.read_csv(DLV / "line_headway.csv", encoding="utf-8-sig")
    peaks = {"work": [], "off": []}
    for f in sorted(FLOWS.glob("flows_*.npz")):
        if f.stem[-6:] < "202511":
            continue
        z = np.load(f)
        for i, d in enumerate(z["dates"]):
            d = str(d)
            if d in clean:
                L = z["load"][i].astype(float)
                peaks[kind_of[d]].append({ln: L[:, line_of == ln].max(axis=1) for ln in dict.fromkeys(line_of)})
    rows = []
    for r in hw.itertuples():
        for s in range(int(r.hour_from), int(r.hour_to) + 1):
            h = s - 24 if s >= 24 else s
            if h not in HOURS:
                continue
            k = HOURS.index(h)
            v = np.array([p[r.line][k] for p in peaks[r.day]])
            need = float(np.ceil(np.percentile(v, 90) / (cap.get(r.line, 1680) * FULL))) if len(v) else 0
            table = float(r.headway_min)
            cal = min(table, 60 / need) if need > 0 else table
            cal = np.floor(cal * 2) / 2 if cal < table else table          # round down to 0.5 min
            rows.append({"line": r.line, "day": r.day, "hour_from": s, "hour_to": s, "headway_min": cal,
                         "basis": r.basis, "source": r.source, "headway_table": table, "calibrated": int(cal < table),
                         "need_p90": int(need), "clean_days": len(v)})
    out = pd.DataFrame(rows)
    out.to_csv(DLV / "line_headway_cal.csv", index=False, encoding="utf-8-sig")
    c = out[out.calibrated == 1]
    print(f"{len(out)} line-day-hours, {len(c)} calibrated ({(c.basis == '估計').sum()} of them from estimated rows); "
          f"clean days: work {len(peaks['work'])}, off {len(peaks['off'])}")
    print(c[["line", "day", "hour_from", "headway_table", "headway_min", "need_p90", "basis"]].to_string(index=False))


if __name__ == "__main__":
    main()
