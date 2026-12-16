"""Biggest surges in the ACTUAL data (not model errors), with what was known in advance.

normal = the day-type baseline of the model table (same weekday type, last 4 clean weeks; Sunday baseline on
weekday holidays, Saturday baseline on the first day of a long weekend). Typhoon day-offs, the day after and
known closures are left out; a station needs >= 2,000 entries on a normal day.
A station-day is a surge when actual >= 1.3 x normal and >= 3,000 extra entries; ranked by extra entries.
Output: results/v2/surge_top.csv (top N station-days, cause, peak hour) and surge_all.csv (every surge day).
Usage: python src/v2/surge_scan.py [--table model_table_v3.pkl] [--top 100]
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

from dataset import VENUE_STATIONS, EXT

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results" / "v2"
COLS = ["o", "hour", "date", "n", "base_adj", "typhoon_off", "typhoon_p1", "holiday_type", "custom", "nye", "block_first"]
WK = "一二三四五六日"


def venue_events():
    """(station, date) -> [(venue, type, name, start_time)] from data/external/events/*.csv"""
    out = {}
    for f in (EXT / "events").glob("*.csv"):
        ev = pd.read_csv(f)
        if "venue" not in ev:            # citywide_events.csv has its own format (see citywide())
            continue
        for r in ev.itertuples():
            st = VENUE_STATIONS.get(r.venue)
            if st is None:
                continue
            main, near = st
            for s in ((main,) if isinstance(main, str) else main) + ((near,) if isinstance(near, str) else near):
                out.setdefault((s, str(r.date)[:10]), []).append(
                    (r.venue, str(r.event_type), str(r.event_name), str(getattr(r, "start_time", "") or "")))
    return out


def citywide():
    """(station, date) -> (kind, name) from data/external/events/citywide_events.csv (verified, with sources)"""
    f = EXT / "events" / "citywide_events.csv"
    out = {}
    if f.exists():
        for r in pd.read_csv(f).itertuples():
            for s in str(r.stations).split(";"):
                out[(s, str(r.date)[:10])] = (r.kind, r.event_name)
    return out


VENUE_NAME = {"taipei_dome": "大巨蛋", "taipei_arena": "小巨蛋", "tainex": "南港展覽館", "dadaocheng": "大稻埕煙火"}
TYPE_NAME = {"concert": "演唱會", "baseball": "棒球", "sports": "運動賽事", "exhibition_public": "展覽",
             "exhibition_trade": "商展", "fireworks": "煙火", "fireworks_small": "煙火", "other": "其他活動"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", default="model_table_v3.pkl")
    ap.add_argument("--top", type=int, default=100)
    a = ap.parse_args()
    g = pd.read_pickle(ROOT / "data" / "processed" / a.table)[COLS]
    g = g[(g.typhoon_off == 0) & (g.typhoon_p1 == 0)]
    g["o"] = g.o.astype(str)
    sd = g.groupby(["o", "date"]).agg(n=("n", "sum"), normal=("base_adj", "sum"), holiday=("holiday_type", "first"),
                                      custom=("custom", "first"), nye=("nye", "first"),
                                      block_first=("block_first", "first")).reset_index()
    sd = sd[sd.normal >= 2000]
    sd["extra"] = sd.n - sd.normal
    sd["ratio"] = sd.n / sd.normal
    s = sd[(sd.ratio >= 1.3) & (sd.extra >= 3000)].copy()
    # peak hour and its ratio
    h = g.merge(s[["o", "date"]], on=["o", "date"])
    h["ex"] = h.n - h.base_adj
    pk = h.loc[h.groupby(["o", "date"]).ex.idxmax(), ["o", "date", "hour", "n", "base_adj"]]
    pk.columns = ["o", "date", "peak_hour", "peak_n", "peak_normal"]
    s = s.merge(pk, on=["o", "date"])
    # a ratio against an hour that is normally almost empty (01:00 on New Year's Eve) means nothing
    s["peak_ratio"] = np.where(s.peak_normal >= 200, s.peak_n / s.peak_normal.clip(lower=1), np.nan)
    # what was known in advance
    ev, cw = venue_events(), citywide()
    rows = []
    for r in s.itertuples():
        d = r.date.strftime("%Y-%m-%d")
        e = ev.get((r.o, d), [])
        c = cw.get((r.o, d))
        if r.nye == 1:          # New Year's Eve first, even with a concert at the Dome that night
            cause, kind = "跨年" + (f"（另有{VENUE_NAME.get(e[0][0], e[0][0])}：{e[0][2]}）" if e else ""), "跨年"
        elif c:
            kind, cause = c
        elif e:
            venue, typ, name, start = e[0]
            cause, kind = f"{VENUE_NAME.get(venue, venue)}：{name}", TYPE_NAME.get(typ, typ)
            if venue == "dadaocheng":
                kind = "煙火"
        elif str(r.custom) != "none":
            cause, kind = str(r.custom), "節慶"
        elif str(r.holiday) != "none":
            cause, kind = f"國定假日（{r.holiday}）", "國定假日"
        elif r.block_first == 1:
            cause, kind = "連假第一天", "連假"
        else:
            cause, kind = "", "未知"
        rows.append({"date": d, "weekday": WK[r.date.weekday()], "station": r.o, "actual": int(r.n),
                     "normal": int(round(r.normal)), "extra": int(round(r.extra)), "ratio": round(r.ratio, 2),
                     "peak_hour": int(r.peak_hour), "peak_ratio": (round(r.peak_ratio, 2) if r.peak_ratio == r.peak_ratio else None), "kind": kind, "cause": cause,
                     "venue_start": e[0][3] if e else ""})
    allr = pd.DataFrame(rows).sort_values("extra", ascending=False)
    allr.to_csv(RES / "surge_all.csv", index=False, encoding="utf-8-sig")
    top = allr.head(a.top).reset_index(drop=True)
    top.index += 1
    top.to_csv(RES / "surge_top.csv", index_label="rank", encoding="utf-8-sig")
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 30)
    print(f"surge station-days: {len(allr):,}  (top {a.top} saved)")
    print(top.kind.value_counts().to_string())
    print(top.to_string())


if __name__ == "__main__":
    main()
