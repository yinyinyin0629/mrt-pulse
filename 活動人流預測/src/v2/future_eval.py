"""「假裝未來」accuracy of the 未來預測 page: pretend the data ends at `cut`, forecast the following days with the
page's methods, score against the actual station x hour entries (WAPE).

Two runs:  bt92  cut 2026-07-31 -> 2026-08-01 .. 10-31 (the model range of the page is about this long)
           bt365 cut 2025-10-31 -> 2025-11-01 .. 2026-10-31 (a full year: every holiday once, 春節 included)
Methods:   model          src/v2/future_model.py (retrained without lag1d / weather, recursive)
           formula_plain  baseline only (Sunday baseline on off-days, no holiday learning)
           formula        baseline x the ratio learned from earlier occurrences of the same holiday / typhoon
           (both formula rows: baseline x the time-of-year factor of earlier years, Formula.season, 17bd)
           page           what the page shows: model for the first year, typhoon day-offs -> formula
All get the venue-station event extra (timeline.csv, plain type average incl. later events: slight look-ahead).
Output: data/processed/future/future_eval.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import build_flows as bf                       # noqa: E402
import forecast_segments as fs                 # noqa: E402
import future_formula as ff                    # noqa: E402
import future_bias as fb                       # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FUT = ROOT / "data" / "processed" / "future"
DLV = ROOT / "deliverables" / "event_flows"
VENUE_TYPES = {"dome_concert", "dome_baseball_day", "dome_baseball_night", "arena_concert", "tainex_public",
               "tainex_trade", "fireworks_big", "fireworks_small", "pride", "nuit", "park_fest"}
RUNS = {"bt92": ("2026-08-01", "2026-10-31"), "bt365": ("2025-11-01", "2026-10-31")}
METHODS = ("page", "model", "formula", "formula_plain")
MODEL_DAYS = 366      # model for the whole first year (2026-11-01 .. 2027-10-31 on the page): without typhoon days it beats
                      # the formula in 9 of 12 months of the full-year test and is steadier (17ax)


def wape(a, p):
    a, p = np.asarray(a, float), np.asarray(p, float)
    return round(float(np.abs(a - p).sum() / max(a.sum(), 1) * 100), 2)


def main():
    _, clean = fs.calendar()
    D = ff.day_table()
    stp = ff.station_panel()
    F = ff.Formula(stp, clean, D)
    inst = pd.read_csv(DLV / "instances.csv")
    inst = inst[inst.type.isin(VENUE_TYPES)]
    ev_types = inst.groupby("date").type.apply(list).to_dict()
    tl = pd.read_csv(DLV / "timeline.csv")
    tl = tl[tl.kind == "station"]
    hi = {h: i for i, h in enumerate(bf.HOURS)}

    def ev_extra(d, off):
        x = np.zeros((len(bf.HOURS), bf.S), np.float32)
        for t in ev_types.get(d, []):
            r = tl[(tl.type == t) & (tl.cls == ("off" if off else "work"))]
            if r.empty:
                r = tl[(tl.type == t) & (tl.cls == "all")]
            for q in r.itertuples():
                s = str(q.name).replace("（進站）", "")
                s = bf.ALIAS.get(s, s)
                if s in bf.six and q.hour in hi:
                    x[hi[q.hour], bf.six[s]] += max(0.0, float(q.extra))
        return x

    out = {"unit": "station x hour WAPE (%)", "runs": {}}
    for tag, (start, end) in RUNS.items():
        f = FUT / f"pred_backtest_{tag}.csv.gz"
        if not f.exists():
            continue
        cut = start
        bases, rat, nocc = F.tables(cut, 30)
        a = pd.read_csv(f, parse_dates=["date"])
        a["o"] = a.o.astype(str).replace(bf.ALIAS)
        a = a[a.o.isin(bf.six)].groupby(["date", "hour", "o"], as_index=False).pred.sum()
        A = {}
        for d, g in a.groupby("date"):
            x = np.zeros((len(bf.HOURS), bf.S), np.float32)
            x[g.hour.map(hi).values, g.o.map(bf.six).values] = g.pred.values
            A[d.strftime("%Y-%m-%d")] = x
        rows = []
        for i, d in enumerate(pd.date_range(start, end).strftime("%Y-%m-%d")):
            if d not in stp or d not in A:
                continue
            r = D.loc[d]
            off, ty = bool(r.off), "off" if r.ty else "none"
            hn = r.holiday_name if isinstance(r.holiday_name, str) else ""
            typ = "typhoon" if r.ty else ("holiday" if (r.off and hn.strip() != "") or r.key in ff.CNY or r.key == "小年夜" else
                                          ("event" if d in ev_types else "ordinary"))
            ev = ev_extra(d, off) if not r.ty else 0
            # time-of-year factor on the baseline (17bd); typhoon day-offs use the Sunday baseline
            sf = F.season(d, {6} if r.ty else ff.base_days(d, off), cut)
            fh, _, _ = ff.Formula.predict(bases, rat, d, off, r.key, ty, sf=sf)
            fp, _, _ = ff.Formula.predict(bases, rat, d, off, "", ty, use_holiday=False, sf=sf)
            # weekend level fix (17be), learned on the other pretend period only (bt2024; it ends before both cuts)
            m = A[d] * fb.factor(d, start, r.key, off, fb.BT2024) + ev
            rows.append({"d": d, "day": i + 1, "type": typ, "key": r.key, "act": stp[d], "model": m,
                         "formula": fh + ev, "formula_plain": fp + ev,
                         # the page: model for the first MODEL_DAYS days after the data end, the formula after that
                         # and the formula on typhoon day-offs
                         "page": (fh + ev) if (r.ty or i + 1 > MODEL_DAYS) else m})

        def score(sel):
            act = np.stack([x["act"] for x in sel])
            return {k: wape(act, np.stack([x[k] for x in sel])) for k in METHODS} | {"days": len(sel)}

        res = {"cut": f"pretend the data ends {pd.Timestamp(start) - pd.Timedelta(days=1):%Y-%m-%d}", "scored": f"{start} .. {end}",
               "by_horizon": {}, "by_type": {}, "by_holiday": {}, "learned_occurrences": nocc}
        spans = [("week1", 1, 7), ("month1", 1, 31), ("month2_3", 32, 92), ("month4_6", 93, 183), ("month7_12", 184, 366), ("all", 1, 366)]
        for name, lo, hi_ in spans:
            sel = [x for x in rows if lo <= x["day"] <= hi_]
            if sel:
                res["by_horizon"][name] = score(sel)
        res["by_month"] = {}
        for mth in range(1, 13):
            sel = [x for x in rows if (mth - 1) * 30.5 < x["day"] <= mth * 30.5 and x["type"] != "typhoon"]
            if sel:
                res["by_month"][mth] = score(sel)
        for t in ("ordinary", "event", "holiday", "typhoon"):
            sel = [x for x in rows if x["type"] == t]
            if sel:
                res["by_type"][t] = score(sel) | {"dates": [x["d"] for x in sel] if len(sel) <= 12 else None}
        for k in sorted({x["key"] for x in rows if x["key"]}):
            sel = [x for x in rows if x["key"] == k and x["type"] != "typhoon"]
            if sel:
                res["by_holiday"][ff.label(k)] = score(sel) | {"dates": [x["d"] for x in sel]}
        ev = [x for x in rows if x["type"] == "event"]
        nd = np.array([[x["act"].sum(), x["page"].sum()] for x in rows])
        res["network_day_page"] = wape(nd[:, 0], nd[:, 1])
        # ranges of the formula: actual / formula, 10-90 %, per kind of day x hour block (non-typhoon)
        q = {}
        blk = lambda h: "05-09" if 5 <= h <= 9 else "10-16" if 10 <= h <= 16 else "17-20" if 17 <= h <= 20 else "21-01"
        for dk in ("work", "off", "holiday"):
            for b in ("05-09", "10-16", "17-20", "21-01"):
                hs = [i for i, h in enumerate(bf.HOURS) if blk(h) == b]
                sel = [x for x in rows if x["type"] != "typhoon" and
                       ((dk == "holiday" and x["type"] == "holiday") or
                        (dk != "holiday" and x["type"] != "holiday" and (D.loc[x["d"]].off == (dk == "off"))))]
                rr = np.concatenate([(x["act"][hs] / np.maximum(x["formula"][hs], 1))[x["formula"][hs] >= 50] for x in sel]) if sel else np.array([1.0])
                q[f"{dk}|{b}"] = [round(float(np.quantile(rr, .1)), 3), round(float(np.quantile(rr, .9)), 3)]
        res["formula_range_quantiles"] = q
        out["runs"][tag] = res
        print(tag, json.dumps({k: res[k] for k in ("by_horizon", "by_type")}, ensure_ascii=False), flush=True)
        print(tag, "holidays", json.dumps({k: (v["model"], v["formula"], v["formula_plain"]) for k, v in res["by_holiday"].items()}, ensure_ascii=False), flush=True)
    (FUT / "future_eval.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
