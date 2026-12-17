"""From the main model's station forecast to segment loads and train counts (the night before).

The main model (../颱風誤差改善) predicts entries per station and hour. Here every predicted entry is spread over
the track segments its trip will use, with a routing table learnt from older OD data:
  G[kind, hour, origin, directed segment] = passengers on that segment per passenger entering at origin in that hour
  kind = work (workday) / off (weekend, holiday) / typhoon (typhoon day-off; people travel elsewhere then)
built from the raw OD of 2024/09-10 (before every test day; includes 3 typhoon day-offs: 2024/10/2, 10/3, 10/31).
Predicted load on a day = sum over stations of predicted entries x G of that day's kind.

Test: every day 2026/1-10 (holidays, 4 typhoon day-offs), against the actual segment loads (flows_daily.py):
  model    = main-model entries x G           (what is known the night before)
  oracle   = actual entries x G               (only the routing table's error)
  usual    = median load of the 4 previous clean same weekdays (no holiday / typhoon; 照平常)
Trains, per line and hour (the busiest segment of the line decides, hour average, a train counts as full at 80 %):
  add N    the scheduled trains (60 / headway, line_headway.csv) are not enough: N more trains
  fewer    trains we could leave out: the busiest segment still fits and the load is under 60 % of the usual; floor =
           12 min on a typhoon day-off (Bavi announcement), else the day's headway doubled (at most 12 min).
           Base timetable: weekday on workdays; Sunday/holiday on weekends, holidays and typhoon day-offs
  keep     otherwise
The decision made from a forecast is compared with the decision the actual loads would have given.
Input: ../颱風誤差改善/data/raw/mrt_od_2024{09,10}.tar.xz, ../颱風誤差改善/site/data/hourly_2026-MM.json,
       data/processed/flows/flows_YYYYMM.npz, deliverables/event_flows/{segments,line_headway,line_capacity}.csv
Output: results/v2/segment_forecast_daily.csv, segment_forecast_summary.csv,
        deliverables/event_flows/line_plan.csv (per day, line, hour: for the page)
Usage: python src/v2/forecast_segments.py
"""
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import build_flows as bf                       # noqa: E402
import exit_time_shift as xs
import typhoon_override                   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MAIN = ROOT.parent / "颱風誤差改善"
FLOWS = ROOT / "data" / "processed" / "flows_exit"   # OD hour = exit hour (exit_time_shift.py)
DLV = ROOT / "deliverables" / "event_flows"
RES = ROOT / "results" / "v2"
RES.mkdir(parents=True, exist_ok=True)
HOURS = bf.HOURS                               # 0, 1, 5..23 (0/1 = after midnight, same service day)
S, E2 = bf.S, 2 * bf.E
KINDS = ["work", "off", "typhoon"]
TRAIN_MONTHS = ["202409", "202410"]
FULL = 0.8                                     # count a train as full at 80 % of its design load
LIGHT_SHARE = 0.6                              # "clearly light": under 60 % of the usual load
MIDDAY = np.array([h not in (0, 1, 5) for h in HOURS])   # first and last hours of service: never "thin out"
CONC = 30                                      # an event's extra crowd leaves within 30 minutes (same as the pages; 15 until 2026/12/17, 17bk)
# the densest headway each line can run (minutes) = the densest Taipei Metro has actually run (17bh):
# 板南 2 (weekday peak toward 南港展覽館), 淡水信義 3 (New Year's Eve, overlap section), 文湖 80 s (weekday peak /
# New Year's Eve); 中和新蘆 / 松山新店 / 環狀: no published figure found -> our own densest weekday headway (估計)
MAX_HW = {"板南線": 2.0, "淡水信義線": 3.0, "文湖線": 80 / 60, "中和新蘆線": 2.5, "松山新店線": 3.0, "環狀線": 5.0}
MIN_PAST = 3                                   # earlier events of a type needed before its extra is used
# the page's representative days (keep in step with efCases / efDayChips in index.html)
DETAIL_DAYS = {"2026-07-20", "2026-08-18", "2026-10-28", "2026-10-29", "2026-01-16", "2026-04-18", "2026-03-01",
               "2026-02-16", "2026-02-17", "2026-02-28", "2026-04-06", "2026-05-01", "2026-06-19", "2026-09-25",
               "2026-09-28", "2026-10-10", "2026-10-26", "2026-07-10", "2026-07-11", "2026-10-23", "2026-10-24",
               "2026-07-13", "2026-03-21",
               # event days listed on the page (efDayChips "大型活動")
               "2026-01-01", "2026-01-23", "2026-02-25", "2026-07-25", "2026-01-30", "2026-10-31"}
COMBINE = "add"                                # event days: model + event extra ("add"; "max" = max(model, usual + extra) was worse)


def calendar():
    c = pd.concat([pd.read_csv(ROOT / "data" / "external" / "calendar" / f, parse_dates=["date"])
                   for f in ("calendar_daily_2023.csv", "calendar_daily.csv")]).drop_duplicates("date", keep="last")
    c = c.set_index("date").sort_index()
    ty = c.typhoon_off_tpe.fillna(0).astype(float).gt(0) | c.typhoon_off_ntpc.fillna(0).astype(float).gt(0)
    kind = np.where(ty, "typhoon", np.where(c.is_workday == 1, "work", "off"))
    named = c.holiday_name.fillna("").str.strip() != ""
    after = ty.shift(1, fill_value=False) | ty.shift(2, fill_value=False)
    special = ty | after | (named & (c.is_workday == 0)) | (c.is_makeup_workday == 1) | (c.index.strftime("%m-%d") == "12-31")
    clean = set(c.index[~special].strftime("%Y-%m-%d"))
    return pd.Series(kind, index=c.index.strftime("%Y-%m-%d")), clean


def routing_table(kind_of):
    """G[kind, hour, origin, segment] from the OD counts of the training months"""
    C = np.zeros((len(KINDS), len(HOURS), S, S), dtype=np.float64)
    days = {k: set() for k in KINDS}
    hi = {h: i for i, h in enumerate(HOURS)}
    for ym in TRAIN_MONTHS:
        with tarfile.open(MAIN / "data" / "raw" / f"mrt_od_{ym}.tar.xz") as t:
            m = next(x for x in t.getmembers() if x.name.endswith(".csv"))
            od = pd.read_csv(io.BytesIO(t.extractfile(m).read()), dtype={"時段": "int8", "人次": "int32"})
        od.columns = ["date", "hour", "o", "d", "n"]
        od["o"], od["d"] = od.o.replace(bf.ALIAS), od.d.replace(bf.ALIAS)
        od = od[od.o.isin(bf.six) & od.d.isin(bf.six) & (od.o != od.d) & od.hour.isin(HOURS) & (od.n > 0)]
        od["date"] = pd.to_datetime(od.date).dt.strftime("%Y-%m-%d")
        od["k"] = od.date.map(kind_of).map({k: i for i, k in enumerate(KINDS)})
        od = od.dropna(subset=["k"])
        for k, g in od.groupby("k"):
            days[KINDS[int(k)]] |= set(g.date)
        np.add.at(C, (od.k.astype(int).values, od.hour.map(hi).values, od.o.map(bf.six).values, od.d.map(bf.six).values),
                  od.n.values)
        print(f"  OD {ym}: {len(od):,} rows", flush=True)
    P = C / np.maximum(C.sum(axis=3, keepdims=True), 1)
    # 廣慈/奉天宮 opened 2026-08-30, after the training months, so it has no trips of its own: borrow the destinations
    # of 象山 (its neighbour, the old terminus); 象山 -> 廣慈 trips become 廣慈 -> 象山. Paths come from bf.R as usual.
    a, b = bf.six.get("廣慈/奉天宮"), bf.six.get("象山")
    if a is not None and b is not None and C[:, :, a, :].sum() == 0:
        row = P[:, :, b, :].copy()
        row[..., [a, b]] = row[..., [b, a]]
        P[:, :, a, :] = row
        # trips TO it: split each origin's 象山 share by the two stations' entries in 2026/9 (40 % 廣慈/奉天宮;
        # only a volume ratio, the routing itself still comes from the training months)
        r = 0.40
        for o in range(S):
            if o != a:
                P[:, :, o, a] = P[:, :, o, b] * r
                P[:, :, o, b] *= 1 - r
        print("  廣慈/奉天宮: destinations borrowed from 象山, 40 % of trips to 象山 moved to it")
    G = np.zeros((len(KINDS), len(HOURS), S, E2), dtype=np.float32)
    Gp = np.zeros_like(G)                       # the part of G that ran in the hour before the exit hour
    PR = xs.remaining_share()
    for o in range(S):
        G[:, :, o, :] = P[:, :, o, :] @ bf.R[o * S:(o + 1) * S]
        Gp[:, :, o, :] = P[:, :, o, :] @ PR[o * S:(o + 1) * S]
    print("  routing days: " + ", ".join(f"{k} {len(v)}" for k, v in days.items()))
    return G, Gp


def entries():
    """main-model forecast and actual entries per day: {date: (pred[hour, S], act[hour, S])}"""
    out, newp = {}, typhoon_override.new_pred()
    for f in sorted((MAIN / "site" / "data").glob("hourly_2026-*.json")):
        h = json.loads(f.read_text(encoding="utf-8"))
        assert h["hours"] == HOURS, h["hours"]
        ix = [bf.six.get(bf.ALIAS.get(s, s)) for s in h["stations"]]
        for d, v in h["days"].items():
            if d in newp:   # teammate's new typhoon model replaces these days
                v = dict(v, pred=[[newp[d].get((hr, s), v["pred"][k][j]) for j, hr in enumerate(HOURS)]
                                  for k, s in enumerate(h["stations"])])
            pr, ac = np.zeros((len(HOURS), S)), np.zeros((len(HOURS), S))
            for k, j in enumerate(ix):
                if j is None:
                    continue
                pr[:, j] += np.maximum(np.array(v["pred"][k], dtype=float), 0)
                ac[:, j] += np.maximum(np.array(v["act"][k], dtype=float), 0)
            out[d] = (pr, ac)
    return out


def loads():
    out = {}
    for f in sorted(FLOWS.glob("flows_*.npz")):
        if f.stem[-6:] < "202510":
            continue
        z = np.load(f)
        for i, d in enumerate(z["dates"]):
            out[str(d)] = z["load"][i].astype(np.float64)
    return out


def event_layer(targets):
    """per target date: the event extra per hour and segment, forecast from EARLIER events of the same type only
    (same kind of day when >= 3, shifted by start time: event_flows_check.py "both"), and the actual extra.
    Several events on one day are summed. Returns {date: (pred[H, 2E], actual[H, 2E], [type, ...])}"""
    import event_flows as ef
    from flows_daily import FOCUS
    dates, _, _, vload = ef.load_flows()
    di = {d: i for i, d in enumerate(dates)}
    cal = ef.calendar()
    df, ev = ef.instances(cal)
    df = df[df.date.isin(di)].reset_index(drop=True)
    refs = ef.references(df, ev, cal, set(dates))
    ok = [len(x) >= 2 for x in refs]
    df, refs = df[ok].reset_index(drop=True), [x for x, k in zip(refs, ok) if k]
    fi = {s: i for i, s in enumerate(FOCUS)}
    out = {}
    for typ, g in df.groupby("type"):
        fx = [fi[s] for s in ef.TYPES[typ][1] if s in fi]
        vl = lambda d: vload[di[d]][fx].astype(np.float32).sum(0)
        g = g.sort_values("date")
        idx = list(g.index)
        X = np.stack([vl(d) - np.median(np.stack([vl(c) for c in refs[i]]), axis=0) for d, i in zip(g.date, idx)])
        cls = np.array([ef.day_class(d, cal) for d in g.date])
        st = pd.to_datetime(g.start.fillna("").astype(str).str[:5], format="%H:%M", errors="coerce")
        sh = (st.dt.hour + st.dt.minute / 60).values
        has_start = np.isfinite(sh).sum() >= MIN_PAST
        if has_start:
            sh = np.where(np.isfinite(sh), sh, np.nanmedian(sh))
        for k, d in enumerate(g.date.dt.strftime("%Y-%m-%d")):
            if d not in targets:
                continue
            if k >= MIN_PAST:
                same = np.nonzero(cls[:k] == cls[k])[0]
                pool = same if len(same) >= MIN_PAST else np.arange(k)
                xs = [ef.shift(X[j], int(round(sh[k] - sh[j]))) if has_start else X[j] for j in pool]
                xp = np.mean(xs, axis=0)
            else:
                xp = np.zeros_like(X[k])
            p0, a0, ty0 = out.get(d, (0, 0, []))
            out[d] = (p0 + xp, a0 + X[k], ty0 + [typ])
    print(f"  event layer: {len(out)} target days with events", flush=True)
    return out


def main():
    kind_of, clean = calendar()
    G, Gp = routing_table(kind_of)
    ent, L = entries(), loads()
    EV = event_layer(set(ent))
    seg = pd.read_csv(DLV / "segments.csv", encoding="utf-8-sig").sort_values("seg")
    line_of = seg.line.values
    lines = list(dict.fromkeys(line_of))
    cap = pd.read_csv(DLV / "line_capacity.csv", encoding="utf-8-sig").set_index("line").capacity.astype(float)
    hw = pd.read_csv(DLV / "line_headway_cal.csv", encoding="utf-8-sig")   # calibrate_headway.py
    days_meta = {x["d"]: x for x in json.loads((MAIN / "site" / "data" / "days.json").read_text(encoding="utf-8"))}
    for x in days_meta.values():             # no separate "day after a typhoon" class: it runs as an ordinary day
        if x.get("type") == "after":
            x["type"], x["label"] = "normal", ""
    inst = pd.read_csv(DLV / "instances.csv", encoding="utf-8-sig")
    venue_types = {"dome_concert", "dome_baseball_day", "dome_baseball_night", "arena_concert", "tainex_public",
                   "fireworks_big", "pride", "nuit"}
    ev_days = set(inst.date[inst.type.isin(venue_types)])

    def headway(line, day, h):
        s = h + 24 if h < 5 else h
        r = hw[(hw.line == line) & (hw.day == day) & (hw.hour_from <= s) & (hw.hour_to >= s)]
        return float(r.headway_min.iloc[0]) if len(r) else 5.0

    HW = {(ln, dy): np.array([headway(ln, dy, h) for h in HOURS]) for ln in lines for dy in ("work", "off")}
    names = sorted(bf.six, key=bf.six.get)
    sfrom, sto = seg["from"].map(bf.six).values, seg["to"].map(bf.six).values

    def stopped(x, k):
        """typhoon day-off: segments whose both stations have 0 entries that hour = suspended (the typhoon model's
        rule I: elevated / at-grade stations at 0 when the gust forecast is high); returns bool[H, 2E]"""
        if k != "typhoon":
            return np.zeros((len(HOURS), len(seg)), bool)
        z = x <= 0
        return z[:, sfrom] & z[:, sto] & MIDDAY[:, None]
    all_days = sorted(L)
    rows, plan, detail, base = [], [], [], []
    for d in sorted(ent):
        if d not in L:
            continue
        k = kind_of.get(d, "work")
        ki = KINDS.index(k)
        pr, ac = ent[d]
        # entries are counted in the hour the trips EXIT: move the part ridden before that hour back one hour
        Lm = xs.exact(np.einsum("hs,hse->he", pr, G[ki]), np.einsum("hs,hse->he", pr, Gp[ki]))
        Lo = xs.exact(np.einsum("hs,hse->he", ac, G[ki]), np.einsum("hs,hse->he", ac, Gp[ki]))
        wd = pd.Timestamp(d).weekday()
        # 平常 = 4 previous clean days of the same weekday; a typhoon day-off or a weekday holiday runs the Sunday
        # timetable, so its 平常 is the 4 previous clean Sundays (consistent with the timetable base)
        uwd = 6 if k == "typhoon" or (k == "off" and wd < 5) else wd
        prev = [x for x in all_days if x < d and x in clean and pd.Timestamp(x).weekday() == uwd][-4:]
        Lu = np.median([L[x] for x in prev], axis=0) if prev else None
        La = L[d]
        tot = La.sum()
        Xp, Xa, ev_types = EV.get(d, (np.zeros_like(La), np.zeros_like(La), []))
        Sp, Sa = stopped(pr, k), stopped(ac, k)
        boost = 60 / CONC - 1                          # the event extra comes within CONC minutes
        Pe = Lm + Xp if COMBINE == "add" else np.maximum(Lm, (Lu if Lu is not None else Lm) + Xp)
        for hi_, h in enumerate(HOURS):                # every day: the main model's per-segment load (tens), the base the
            base.append((d, h, " ".join(str(int(round(v / 10))) for v in Lm[hi_])))   # page adds a chosen event to
        if d in DETAIL_DAYS:                       # per-segment loads for the page's network animation
            j = lambda a: " ".join(str(int(round(v))) for v in a)
            for hi_, h in enumerate(HOURS):            # one row per day and hour, 260 directed segments each
                detail.append((d, h, j(Pe[hi_]), j(La[hi_]), j(Lu[hi_]) if Lu is not None else "",
                               j(np.maximum(Xp[hi_], 0) * boost), j(np.maximum(Xa[hi_], 0) * boost),
                               " ".join(map(str, np.flatnonzero(Sp[hi_]))), " ".join(map(str, np.flatnonzero(Sa[hi_])))))
        eff = {"model": Lm, "model_ev": Pe + np.maximum(Xp, 0) * boost,
               "usual": Lu, "act": La + np.maximum(Xa, 0) * boost}
        conc = {"model": np.zeros_like(La, bool), "model_ev": Xp > 0, "usual": np.zeros_like(La, bool), "act": Xa > 0}
        stop = {"model": Sp, "model_ev": Sp, "usual": np.zeros_like(Sp), "act": Sa}
        meta = days_meta.get(d, {})
        r = {"date": d, "kind": k, "day_type": meta.get("type", ""), "label": meta.get("label", ""),
             "event_day": d in ev_days, "actual_total": tot,
             "wape_model": np.abs(Lm - La).sum() / tot, "wape_oracle": np.abs(Lo - La).sum() / tot,
             "wape_usual": np.abs(Lu - La).sum() / tot if Lu is not None else np.nan,
             "wape_model_ev": np.abs(Pe - La).sum() / tot, "event_types": " ".join(ev_types)}
        # trains: per line and hour, the busiest segment (either direction) decides
        # typhoon day-off: the Sunday (holiday) timetable is the base, also on a weekday (decided 2026/12/15; the main
        # model also treats a typhoon day-off like a Sunday); the thinning floor below is 12 min
        sched_day = "work" if wd < 5 and k == "work" else "off"
        dec = {k: [] for k in eff}
        for ln in lines:
            m = line_of == ln
            c = cap.get(ln, 1680)
            hw0 = HW[(ln, sched_day)]
            # thinning floor: typhoon day-off 12 min (Taipei Metro's announcement for Typhoon Bavi, 2026/7);
            # other days the day's own headway doubled, at most 12 min
            hwl = np.full(len(HOURS), 12.0) if k == "typhoon" else np.minimum(hw0 * 2, 12)
            sched, light = 60 / hw0, 60 / hwl
            ref = Lu[:, m].max(axis=1) if Lu is not None else np.full(len(HOURS), np.inf)
            act, pk = {}, {}
            for key, V in eff.items():
                if V is None:
                    continue
                V = np.where(stop[key], 0, V)                            # suspended segments carry nobody
                j = V[:, m].argmax(axis=1)                               # the line's busiest segment each hour
                v = V[:, m][np.arange(len(HOURS)), j]
                cc = conc[key][:, m][np.arange(len(HOURS)), j]
                need = np.ceil(v / (c * FULL))     # trains per hour at the busiest rate (an event: its CONC-minute rate)
                # extra trains per hour, at most up to the line's densest headway (17bh); above it the rest have to queue
                top = np.maximum(60 / MAX_HW.get(ln, 2.0), sched)
                add = np.ceil(np.minimum(need, top) - sched)
                full = need > top
                wait = np.where(full, (v - top * c * FULL) * np.where(cc, CONC / 60, 1.0), 0)   # people left on the platform
                cut = np.floor(sched - np.maximum(need, np.ceil(light)))   # trains per hour we could leave out
                # typhoon day-off: no 60 % condition (decided 2026/12/15) - the capacity check and the 12-min floor
                # already keep enough trains, and the threshold only flipped hours near it (10/24)
                ok_light = (cut >= 1) & ((v <= LIGHT_SHARE * ref) | (k == "typhoon")) & MIDDAY
                a = np.where(need > sched, add, np.where(ok_light, -cut, 0))   # +N add / -N fewer / 0 keep (0 also when already at the densest)
                act[key], pk[key] = a, (v, cc, full, wait)
                dec[key].append(a)
            for i, h in enumerate(HOURS):
                plan.append({"date": d, "line": ln, "hour": h, "sched": round(float(sched[i]), 1), "light": round(float(light[i]), 1),
                             "cap": int(c), "load_pred": int(round(Pe[i, m].max())), "load_act": int(round(La[i, m].max())),
                             "load_usual": int(round(ref[i])) if Lu is not None else None,
                             "ev_pred": int(round(max(Xp[i, m].max(), 0))), "ev_act": int(round(max(Xa[i, m].max(), 0))),
                             "conc_pred": int(pk["model_ev"][1][i]), "conc_act": int(pk["act"][1][i]),
                             "act_pred": int(act["model_ev"][i]), "act_act": int(act["act"][i]),
                             "act_model_only": int(act["model"][i]),
                             "full_pred": int(pk["model_ev"][2][i]), "wait_pred": int(round(pk["model_ev"][3][i])),
                             "full_act": int(pk["act"][2][i]), "wait_act": int(round(pk["act"][3][i])),
                             "stop_pred": "、".join(dict.fromkeys(names[s] for e in np.flatnonzero(Sp[i] & m) for s in (sfrom[e], sto[e]))),
                             "stop_act": "、".join(dict.fromkeys(names[s] for e in np.flatnonzero(Sa[i] & m) for s in (sfrom[e], sto[e]))),
                             "stop_frac_pred": round(float(Sp[i][m].mean()), 2), "stop_frac_act": round(float(Sa[i][m].mean()), 2)})
        A = np.concatenate(dec["act"])
        for key in ("model", "model_ev", "usual"):
            if not dec[key]:
                continue
            P = np.concatenate(dec[key])
            r[f"agree_{key}"] = float((np.sign(P) == np.sign(A)).mean())
            r[f"miss_add_{key}"] = int(((A > 0) & (P <= 0)).sum())        # trains were needed, the forecast said no
            r[f"bad_cut_{key}"] = int(((P < 0) & (A >= 0)).sum())          # forecast said thin out, it was not light
            r[f"false_add_{key}"] = int(((P > 0) & (A <= 0)).sum())        # forecast said add, it was not needed
        r["n_add_act"], r["n_light_act"], r["n_lh"] = int((A > 0).sum()), int((A < 0).sum()), len(A)
        rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(RES / "segment_forecast_daily.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(plan).to_csv(DLV / "line_plan.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(detail, columns=["date", "hour", "pred", "act", "usual", "pred_peak", "act_peak", "stop_pred", "stop_act"]).to_csv(
        DLV / "day_segments.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(base, columns=["date", "hour", "base10"]).to_csv(DLV / "day_base.csv", index=False, encoding="utf-8-sig")

    def agg(g):
        w = g.actual_total
        out = {"days": len(g)}
        for k in ("model", "model_ev", "oracle", "usual"):
            out[f"wape_{k}"] = (g[f"wape_{k}"] * w).sum() / w.sum() * 100
        for k in ("model", "model_ev", "usual"):
            out[f"agree_{k}"] = g[f"agree_{k}"].mean() * 100
            out[f"miss_add_{k}"] = g[f"miss_add_{k}"].sum()
            out[f"bad_cut_{k}"] = g[f"bad_cut_{k}"].sum()
            out[f"false_add_{k}"] = g[f"false_add_{k}"].sum()
        out["add_needed"], out["light_ok"], out["line_hours"] = g.n_add_act.sum(), g.n_light_act.sum(), g.n_lh.sum()
        return pd.Series(out)
    grp = df.assign(group=np.where(df.day_type == "normal", np.where(df.event_day, "event", "normal"), df.day_type))
    summ = pd.concat([grp.groupby("group")[list(df.columns)].apply(agg), agg(grp).to_frame("all").T])
    summ.to_csv(RES / "segment_forecast_summary.csv", index_label="group", encoding="utf-8-sig")
    pd.set_option("display.width", 200)
    print(summ.round(2))
    print(df[df.kind == "typhoon"][["date", "label", "wape_model", "wape_oracle", "wape_usual", "agree_model", "agree_usual",
                                     "n_light_act", "n_lh"]].round(3).to_string())

if __name__ == "__main__":
    main()
