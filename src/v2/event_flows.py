"""Which track segments get busier on event days, by event type — for planning extra trains.

Only trips that start or end at the type's venue stations are counted (flows_daily.py vload), so another event
elsewhere on the same day does not leak in. Every event day ("instance") is compared with its own normal: the median of the last 4 clean days of the same
kind before it (same weekday; on a weekday holiday the last 4 Sundays), within 10 weeks, with no event at the
venue, no holiday, typhoon or New Year's Eve. Types pool all their instances:
  normal / event  = mean passengers per hour on a segment and direction, over the instances (normal = their refs)
  ratio           = event / normal;  extra = event - normal
  share_up        = share of instances where that segment-hour was at least 20% above its own normal
Input: data/processed/flows/flows_YYYYMM.npz (flows_daily.py), event files in data/external/events/, calendars.
Output (deliverables/event_flows/): event_types.csv, instances.csv, segment_hour.csv, venue_od.csv, segments.csv
Usage: python src/v2/event_flows.py
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import build_flows as bf                       # noqa: E402
from flows_daily import FOCUS, WINDOWS, HOURS  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "data" / "external"
OUT = ROOT / "deliverables" / "event_flows"
OUT.mkdir(parents=True, exist_ok=True)
WK = "一二三四五六日"
LINE_NAME = {"R": "淡水信義線", "G": "松山新店線", "O": "中和新蘆線", "BL": "板南線", "BR": "文湖線", "Y": "環狀線"}

# type -> (label, venue stations whose trips are traced, venue key in the event files or None)
TYPES = {
    "dome_concert": ("大巨蛋｜演唱會", ["國父紀念館", "市政府"]),
    "dome_baseball_night": ("大巨蛋｜棒球（晚場，17 點後開打）", ["國父紀念館", "市政府"]),
    "dome_baseball_day": ("大巨蛋｜棒球（日場，17 點前開打）", ["國父紀念館", "市政府"]),
    "arena_concert": ("小巨蛋｜演唱會", ["台北小巨蛋", "南京復興"]),
    "tainex_public": ("南港展覽館｜民眾展覽", ["南港展覽館", "南港"]),
    "tainex_trade": ("南港展覽館｜商展", ["南港展覽館", "南港"]),
    "fireworks_big": ("大稻埕煙火｜大型場", ["北門", "大橋頭", "台北橋"]),
    "fireworks_small": ("大稻埕煙火｜平日短場", ["北門", "大橋頭", "台北橋"]),
    "nye": ("跨年（12/31）", ["市政府", "台北101/世貿", "象山", "台北車站", "淡水"]),
    "cny1": ("春節初一", ["龍山寺", "行天宮", "淡水", "動物園", "西門"]),
    "lantern2023": ("2023 台灣燈會", ["國父紀念館", "市政府", "台北101/世貿"]),
    "nuit": ("台北白晝之夜", ["圓山", "大安森林公園", "劍潭"]),
    "park_fest": ("花博音樂祭", ["圓山", "劍潭"]),
}


def load_flows():
    """daily arrays by SERVICE day: hours 00 and 01 of a date belong to the night before (05:00 -> 01:59),
    so the after-midnight crowd of a concert or New Year's Eve counts for that event day.
    A monthly file can also hold the first hours of the next month (12/31 night): same dates are summed."""
    files = sorted((ROOT / "data" / "processed" / "flows").glob("flows_*.npz"))
    dates, load, focus, vload = [], [], [], []
    for f in files:
        z = np.load(f)
        dates += list(z["dates"]); load.append(z["load"]); focus.append(z["focus"]); vload.append(z["vload"])
    dates = pd.to_datetime(dates)
    load, focus = np.concatenate(load).astype(np.float32), np.concatenate(focus).astype(np.float32)
    vload = np.concatenate(vload)                      # uint16, ~0.3 GB for 46 months
    u, inv = np.unique(dates, return_inverse=True)
    if len(u) < len(dates):
        L, F, V = (np.zeros((len(u),) + a.shape[1:], np.float32) for a in (load, focus, vload))
        np.add.at(L, inv, load); np.add.at(F, inv, focus); np.add.at(V, inv, vload)
        load, focus, vload = L, F, V
    dates = pd.DatetimeIndex(u)
    night = [HOURS.index(0), HOURS.index(1)]
    nxt = np.searchsorted(dates, dates + pd.Timedelta(days=1))
    has = (nxt < len(dates)) & (dates[np.minimum(nxt, len(dates) - 1)] == dates + pd.Timedelta(days=1))
    # load is [day, hour, seg], vload is [day, station, hour, seg]: move the after-midnight hours on the hour axis
    load[:, night] = np.where(has[:, None, None], load[np.minimum(nxt, len(dates) - 1)][:, night], 0)
    vload[:, :, night] = np.where(has[:, None, None, None], vload[np.minimum(nxt, len(dates) - 1)][:, :, night], 0)
    # focus keeps calendar dates (its 22-01 window: 22-23 h of the day + 00-01 h of the same date)
    return dates, load, focus, vload


def calendar():
    c = pd.concat([pd.read_csv(EXT / "calendar" / f, parse_dates=["date"])
                   for f in ("calendar_daily_2023.csv", "calendar_daily.csv")]).drop_duplicates("date", keep="last")
    c = c.set_index("date").sort_index()
    named = c.holiday_name.fillna("").str.strip() != ""
    off = c.typhoon_off_tpe.fillna(0).astype(float).gt(0) | c.typhoon_off_ntpc.fillna(0).astype(float).gt(0)
    after = off.shift(1, fill_value=False) | off.shift(2, fill_value=False)
    c["special"] = ((named & (c.is_workday == 0)) | (c.is_makeup_workday == 1) | off | after
                    | (c.index.strftime("%m-%d") == "12-31") | (c.index.strftime("%m-%d") == "05-01")
                    | c.custom_name.fillna("").str.contains("春節|除夕"))
    c["weekday_off"] = (c.is_workday == 0) & (c.index.weekday < 5)
    c["typhoon"] = off
    return c


def instances(cal):
    rows = []
    ev = []
    for f in (EXT / "events").glob("*.csv"):
        e = pd.read_csv(f)
        if "venue" in e:
            ev.append(e)
    ev = pd.concat(ev)
    ev["date"] = pd.to_datetime(ev.date)
    ev["est_attendance"] = pd.to_numeric(ev.get("est_attendance"), errors="coerce")
    pub = pd.to_numeric(ev.get("public_day"), errors="coerce")
    t = ev.event_type.fillna("other")
    rule = [("dome_concert", (ev.venue == "taipei_dome") & (t == "concert")),
            ("dome_baseball", (ev.venue == "taipei_dome") & (t == "baseball")),
            ("arena_concert", (ev.venue == "taipei_arena") & (t == "concert")),
            ("tainex_public", (ev.venue == "tainex") & t.str.startswith("exhibition") & (pub.fillna(1) == 1)),
            ("tainex_trade", (ev.venue == "tainex") & t.str.startswith("exhibition") & (pub == 0)),
            ("fireworks_big", (ev.venue == "dadaocheng") & (t == "fireworks")),
            ("fireworks_small", (ev.venue == "dadaocheng") & (t == "fireworks_small"))]
    for typ, m in rule:
        x = ev[m].groupby("date").agg(name=("event_name", "first"),
                                      start=("start_time", lambda s: s.dropna().astype(str).iloc[0] if s.notna().any() else ""),
                                      attendance=("est_attendance", "max"))
        for d, r in x.iterrows():
            ty = typ
            if typ == "dome_baseball":     # day games empty out in the afternoon, evening games at 21-23 h
                hr = pd.to_numeric(str(r.start)[:2], errors="coerce")
                ty = "dome_baseball_day" if hr == hr and hr < 17 else "dome_baseball_night"
            rows.append({"type": ty, "date": d, "name": r["name"], "start": r.start, "attendance": r.attendance})
    # a public expo day wins over a trade day of the same venue and date
    df = pd.DataFrame(rows)
    pubd = set(df.date[df.type == "tainex_public"])
    df = df[~((df.type == "tainex_trade") & df.date.isin(pubd))]
    cw = pd.read_csv(EXT / "events" / "citywide_events.csv", parse_dates=["date"])
    kmap = {"燈會": "lantern2023", "白晝之夜": "nuit", "音樂祭": "park_fest"}
    extra = [{"type": kmap[r.kind], "date": r.date, "name": r.event_name, "start": ""} for r in cw.itertuples() if r.kind in kmap]
    extra += [{"type": "nye", "date": d, "name": "跨年", "start": ""} for d in cal.index[cal.index.strftime("%m-%d") == "12-31"]]
    extra += [{"type": "cny1", "date": d, "name": "春節初一", "start": ""}
              for d in cal.index[cal.custom_name.fillna("") == "春節初一"]]
    df = pd.concat([df, pd.DataFrame(extra)], ignore_index=True)
    # venue events on New Year's Eve / 春節 / typhoon days are dominated by those days: drop them
    big = set(df.date[df.type.isin(["nye", "cny1"])])
    df = df[~(df.type.isin(["dome_concert", "dome_baseball_day", "dome_baseball_night", "arena_concert", "tainex_public", "tainex_trade"])
              & df.date.isin(big))]
    df = df[~df.date.map(cal.typhoon).fillna(False).astype(bool)]
    return df.sort_values(["type", "date"]).reset_index(drop=True), ev


def references(df, ev, cal, have):
    """for every instance, up to 4 earlier clean days of the same kind (same weekday; Sundays for weekday holidays)"""
    ev_days = {}
    st_of_venue = {"taipei_dome": "dome", "taipei_arena": "arena", "tainex": "tainex", "dadaocheng": "fw"}
    for v, g in ev.groupby("venue"):
        ev_days[st_of_venue.get(v, v)] = set(g.date)
    venue_of = {"dome_concert": "dome", "dome_baseball_day": "dome", "dome_baseball_night": "dome", "arena_concert": "arena", "tainex_public": "tainex",
                "tainex_trade": "tainex", "fireworks_big": "fw", "fireworks_small": "fw", "lantern2023": "dome"}
    cw_days = set(pd.read_csv(EXT / "events" / "citywide_events.csv", parse_dates=["date"]).date)
    clean = cal.index[~cal.special & cal.index.isin(have)]
    refs = []
    for r in df.itertuples():
        d = r.date
        wd = 6 if bool(cal.weekday_off.get(d, False)) else d.weekday()
        busy = ev_days.get(venue_of.get(r.type, ""), set()) | cw_days | set(df.date[df.type == r.type])
        cand = [c for c in clean if c < d and (d - c).days <= 70 and c.weekday() == wd and c not in busy]
        refs.append(cand[-4:])
    return refs


def main():
    dates, load, focus, vload = load_flows()
    di = {d: i for i, d in enumerate(dates)}
    cal = calendar()
    df, ev = instances(cal)
    df = df[df.date.isin(di)].reset_index(drop=True)
    refs = references(df, ev, cal, set(dates))
    ok = [len(x) >= 2 for x in refs]
    df, refs = df[ok].reset_index(drop=True), [x for x, k in zip(refs, ok) if k]
    print(f"{len(df)} event days with >= 2 reference days; {len(set(dates))} days of flows")
    E = len(bf.segs)
    seg_rows = []
    for k, g in enumerate(bf.segs):
        a, b = g["a"], g["b"]
        for dirn, (x, y) in enumerate(((a, b), (b, a))):
            seg_rows.append({"seg": k + dirn * E, "from": x, "to": y, "line": LINE_NAME.get(g["line"], g["line"]),
                             "color": g["color"]})
    segs = pd.DataFrame(seg_rows).sort_values("seg").reset_index(drop=True)   # row number = segment id
    co = bf.coords
    segs["fx"], segs["fy"] = [co[s][1] for s in segs["from"]], [co[s][0] for s in segs["from"]]
    segs["tx"], segs["ty"] = [co[s][1] for s in segs["to"]], [co[s][0] for s in segs["to"]]
    segs.to_csv(OUT / "segments.csv", index=False, encoding="utf-8")

    fi = {s: i for i, s in enumerate(FOCUS)}
    inst_rows, seg_out, od_out, type_rows = [], [], [], []
    for typ, g in df.groupby("type"):
        label, stns = TYPES[typ]
        fx = [fi[s] for s in stns if s in fi]
        vl = lambda d: vload[di[d]][fx].astype(np.float32).sum(0)                           # venue trips only [H, 2E]
        ev_load = np.stack([vl(d) for d in g.date])                                          # [n, H, 2E]
        rf_load = np.stack([np.median(np.stack([vl(c) for c in rs]), axis=0) for rs in (refs[i] for i in g.index)])
        mE, mR = ev_load.mean(0), rf_load.mean(0)
        up = (ev_load >= 1.2 * rf_load + 50).mean(0)
        for h, hr in enumerate(HOURS):
            for s in range(2 * E):
                ex = mE[h, s] - mR[h, s]
                if ex >= 150 and mE[h, s] >= 1.15 * mR[h, s]:
                    seg_out.append({"type": typ, "hour": hr, "seg": s, "normal": round(float(mR[h, s])),
                                    "event": round(float(mE[h, s])), "extra": round(float(ex)),
                                    "ratio": round(float(mE[h, s] / max(mR[h, s], 1)), 2),
                                    "share_up": round(float(up[h, s]), 2)})
        # trips to / from the venue stations, by the other end
        ev_f = np.stack([focus[di[d]][fx] for d in g.date]).mean(0)                          # [st, io, win, S]
        rf_f = np.stack([np.median(np.stack([focus[di[c]][fx] for c in refs[i]]), axis=0) for i in g.index]).mean(0)
        for j, st in enumerate([s for s in stns if s in fi]):
            for io, iolab in enumerate(("到站（出站）", "離站（進站）")):
                for w, wlab in enumerate(WINDOWS):
                    e_, r_ = ev_f[j, io, w], rf_f[j, io, w]
                    order = np.argsort(e_ - r_)[::-1][:12]
                    for o in order:
                        if e_[o] - r_[o] < 30:
                            continue
                        od_out.append({"type": typ, "station": st, "direction": iolab, "window": wlab,
                                       "other": bf.stations[o], "normal": round(float(r_[o])), "event": round(float(e_[o])),
                                       "extra": round(float(e_[o] - r_[o])), "ratio": round(float(e_[o] / max(r_[o], 1)), 2)})
        tot_e = np.array([load[di[d]].sum() for d in g.date])
        tot_r = np.array([np.median([load[di[c]].sum() for c in refs[i]]) for i in g.index])
        for k, i in enumerate(g.index):
            r = df.loc[i]
            inst_rows.append({"type": typ, "date": r.date.strftime("%Y-%m-%d"), "weekday": WK[r.date.weekday()],
                              "name": r["name"], "start": r.start, "refs": " ".join(c.strftime("%m/%d") for c in refs[i]),
                              "attendance": (int(r.attendance) if r.attendance == r.attendance else None),
                              "network_ratio": round(float(tot_e[k] / tot_r[k]), 3)})
        peak = np.unravel_index(np.argmax(mE - mR), mE.shape)
        type_rows.append({"type": typ, "label": label, "stations": "、".join(stns), "days": len(g),
                          "first": g.date.min().strftime("%Y-%m-%d"), "last": g.date.max().strftime("%Y-%m-%d"),
                          "peak_hour": HOURS[peak[0]], "peak_from": segs.loc[peak[1], "from"],
                          "peak_to": segs.loc[peak[1], "to"], "peak_extra": round(float((mE - mR)[peak])),
                          "venue_trips_ratio": round(float(ev_load.sum() / rf_load.sum()), 2),
                          # mean reported attendance (page: extra people scale with the attendance a user expects)
                          "avg_attendance": (round(float(att.mean())) if (att := pd.to_numeric(g.attendance, errors="coerce").dropna()).size >= 3 else None),
                          "attendance_days": int(pd.to_numeric(g.attendance, errors="coerce").notna().sum())})
        print(f"  {label:16s} {len(g):3d} days; biggest: {HOURS[peak[0]]:02d}h {segs.loc[peak[1], 'from']}→"
              f"{segs.loc[peak[1], 'to']} +{(mE - mR)[peak]:.0f}/h")
    pd.DataFrame(type_rows).to_csv(OUT / "event_types.csv", index=False, encoding="utf-8")
    pd.DataFrame(inst_rows).to_csv(OUT / "instances.csv", index=False, encoding="utf-8")
    sh = pd.DataFrame(seg_out).merge(segs[["seg", "from", "to", "line", "color"]], on="seg")
    sh.to_csv(OUT / "segment_hour.csv", index=False, encoding="utf-8")
    pd.DataFrame(od_out).to_csv(OUT / "venue_od.csv", index=False, encoding="utf-8")
    print(f"segment-hour rows {len(sh):,}; venue OD rows {len(od_out):,}")


if __name__ == "__main__":
    main()
