"""Main-model forecast per day (2026/1-10) for the event page's "查某一天" section.

Reads the forecast site's days.json (../颱風誤差改善/site/data/days.json: the main model's forecast made the
night before, the actual count and the usual level, network-wide, per day and hour) and writes
deliverables/event_flows/model_days.csv, one row per day. Hourly columns are space-separated, in service order
05, 06, ..., 23, 00, 01 (00 and 01 belong to the same service day); an empty value = no data.
Usage: python src/v2/model_days.py
"""
import csv
import json

import typhoon_override
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT.parent / "颱風誤差改善" / "site" / "data" / "days.json"
OUT = ROOT / "deliverables" / "event_flows" / "model_days.csv"
ORDER = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 0, 1]   # days.json hours: 0, 1, 5..23


def hours(a):
    return " ".join("" if a is None or a[j] < 0 else str(int(a[j])) for j in ORDER) if a else ""


def override(days):
    """typhoon days: replace pred / h_pred by the teammate's new typhoon model (see typhoon_override.py)"""
    newp = typhoon_override.new_pred()
    old = {}
    for f in sorted(SRC.parent.glob("hourly_2026-*.json")):
        h = json.loads(f.read_text(encoding="utf-8"))
        for d, v in h["days"].items():
            if d in newp:
                old[d] = (h["hours"], h["stations"], v["pred"])
    for x in days:
        if x["d"] not in newp:
            continue
        hrs, sts, pr = old[x["d"]]
        diff = [sum(newp[x["d"]].get((hr, s), pr[k][j]) - pr[k][j] for k, s in enumerate(sts)) for j, hr in enumerate(hrs)]
        x["h_pred"] = [round(a + b) for a, b in zip(x["h_pred"], diff)]
        x["pred"] = round(x["pred"] + sum(diff))
        print(f"  {x['d']}: pred -> {x['pred']:,} (actual {x['act']:,})")


def usual(days):
    """平常 = median of the 4 previous clean same weekdays (no typhoon, the 2 days after, day-off holiday, make-up
    day, 12/31), network entries per hour; the same rule as the segments' usual in forecast_segments.py"""
    import sys
    import pandas as pd
    sys.path.insert(0, str(Path(__file__).parent))
    from forecast_segments import calendar
    _, clean = calendar()
    e = pd.read_csv(ROOT / "data" / "processed" / "station_entries.csv.gz", usecols=["date", "hour", "n"])
    H = e.groupby(["date", "hour"]).n.sum().unstack().reindex(columns=[5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19,
                                                                      20, 21, 22, 23, 0, 1]).fillna(0)
    alld = sorted(H.index)
    for x in days:
        wd = pd.Timestamp(x["d"]).weekday()
        if x["type"] == "typhoon" or (x["type"] == "holiday" and wd < 5):
            wd = 6                               # Sunday timetable -> compare with Sundays (as forecast_segments.py)
        prev = [d for d in alld if d < x["d"] and d in clean and pd.Timestamp(d).weekday() == wd][-4:]
        if len(prev) < 4:
            continue
        x["base"] = int(round(H.loc[prev].sum(axis=1).median()))
        x["h_base_svc"] = [int(round(v)) for v in H.loc[prev].median(axis=0)]


def main():
    days = json.loads(SRC.read_text(encoding="utf-8"))
    for x in days:                           # no separate "day after a typhoon" class (same as forecast_segments.py)
        if x.get("type") == "after":
            x["type"], x["label"] = "normal", ""
    override(days)
    usual(days)
    cols = ["date", "dow", "day_type", "label", "custom", "rain", "events", "act", "pred", "base", "h_act", "h_pred", "h_base"]
    with OUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for d in days:
            ev = "｜".join(f"{e['venue']}：{'、'.join(e['names'])}" for e in d["events"])
            w.writerow([d["d"], d["dow"], d["type"], d["label"], d["custom"], "" if d["rain"] is None else d["rain"], ev,
                        d["act"], d["pred"], d["base"], hours(d.get("h_act")), hours(d.get("h_pred")),
                        " ".join(map(str, d["h_base_svc"])) if "h_base_svc" in d else hours(d.get("h_base"))])
    print(f"{OUT.relative_to(ROOT)}: {len(days)} days, {days[0]['d']} – {days[-1]['d']}")


if __name__ == "__main__":
    main()
