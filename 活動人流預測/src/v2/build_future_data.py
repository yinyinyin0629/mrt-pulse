"""Data for the 「未來預測」 page (deliverables/future/未來預測.html); the old dispatch page is not touched.

A (model): data/processed/future/pred_future.csv.gz (src/v2/future_model.py) routed onto the 260 directed segments with
  the routing table and exit-time shift of forecast_segments.py (work / off table by the day's calendar).
B (simplified formula, src/v2/future_formula.py): baselines as of the data end (2026-10-31), ratio tables learned from
  every earlier holiday / typhoon / warning day, per station-hour and segment-hour.
Calendar for the page: 2026-11-01 .. 2027-12-31 (2027 estimated, calendar_future.py).
Accuracy: data/processed/future/backtest_bt92.json, backtest_bt365.json, future_eval.json.
Output: data/processed/future/page_data.json (read by src/v2/build_future.py)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import build_flows as bf                       # noqa: E402
import exit_time_shift as xs                   # noqa: E402
import forecast_segments as fs                 # noqa: E402
import future_formula as ff                    # noqa: E402
import future_bias as fb                       # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FUT = ROOT / "data" / "processed" / "future"
DLV = ROOT / "deliverables" / "event_flows"
ORDER = list(range(5, 24)) + [0, 1]            # page hour order (service day)
HI = [bf.HOURS.index(h) for h in ORDER]        # bf.HOURS = 0, 1, 5..23
S, E2 = bf.S, 2 * bf.E
CUT = "2026-11-01"                             # the data end is 2026-10-31
MODEL_END = "2027-10-31"                       # one year of model forecasts (= future_eval.MODEL_DAYS)


def enc(a, div=1):
    return " ".join(str(int(round(v / div))) for v in np.asarray(a)[HI].reshape(-1))


def encr(a):
    return " ".join(str(int(round(v * 1000))) for v in np.nan_to_num(np.asarray(a)[HI], nan=1.0).reshape(-1))


def main():
    kind_of, clean = fs.calendar()
    D = ff.day_table()
    stp, sgp = ff.station_panel(), ff.segment_panel()
    Fst, Fsg = ff.Formula(stp, clean, D), ff.Formula(sgp, clean, D)
    bst, rst, nocc = Fst.tables(CUT, 30)
    bsg, rsg, _ = Fsg.tables(CUT, 100)
    print("ratio tables:", nocc, flush=True)

    # ---- page calendar 2026-11-01 .. 2027-12-31
    cal = D.loc["2026-11-01":"2027-12-31"]
    calrows = [[d, int(r.off), r.key, ("" if not isinstance(r.holiday_name, str) else r.holiday_name.strip()),
                ff.label(r.key) if r.key else "", int(r.estimated)] for d, r in cal.iterrows()]

    # ---- A: model forecast routed onto segments
    A = None
    if (FUT / "pred_future.csv.gz").exists():
        p = pd.read_csv(FUT / "pred_future.csv.gz", parse_dates=["date"])
        p["o"] = p.o.astype(str).replace(bf.ALIAS)
        p = p[p.o.isin(bf.six)].groupby(["date", "hour", "o"], as_index=False).pred.sum()
        p = p[p.date <= MODEL_END]
        G, Gp = fs.routing_table(kind_of)
        hi = {h: i for i, h in enumerate(bf.HOURS)}
        A = {"dates": [], "st": [], "sg": []}
        for d, g in p.groupby("date"):
            pr = np.zeros((len(bf.HOURS), S))
            pr[g.hour.map(hi).values, g.o.map(bf.six).values] = g.pred.values
            dr = D.loc[d.strftime("%Y-%m-%d")]
            pr *= fb.factor(d, CUT, dr.key, bool(dr.off))            # weekend level fix (17be)
            ki = fs.KINDS.index("off" if D.loc[d.strftime("%Y-%m-%d")].off else "work")
            L = xs.exact(np.einsum("hs,hse->he", pr, G[ki]), np.einsum("hs,hse->he", pr, Gp[ki]))
            A["dates"].append(d.strftime("%Y-%m-%d"))
            A["st"].append(enc(pr))
            A["sg"].append(enc(L, 10))
        print(f"A: {len(A['dates'])} days routed ({A['dates'][0]} .. {A['dates'][-1]})", flush=True)

    rd = lambda f: json.loads((FUT / f).read_text(encoding="utf-8")) if (FUT / f).exists() else None
    seg = pd.read_csv(DLV / "segments.csv", encoding="utf-8-sig").sort_values("seg")
    sl, coords = {}, {}
    for r in seg.itertuples():
        for s in (r._2, r.to):
            sl.setdefault(s, [])
            if r.line not in sl[s]:
                sl[s].append(r.line)
        coords[r._2] = (r.fx, r.fy)
        coords[r.to] = (r.tx, r.ty)
    keys = sorted(k for k in rst if k.startswith("h:"))
    # ---- time-of-year factor for the formula baseline (17bd), per date and per baseline kind it may use:
    # its own weekday, "6" (Sunday: day off / typhoon day-off), "wk" (Mon-Fri: a working weekend day)
    sea = {}
    for d in pd.date_range(CUT, "2028-12-31").strftime("%Y-%m-%d"):
        wd = pd.Timestamp(d).dayofweek
        e = {}
        for k, W in ((str(wd), {wd}), ("6", {6}), ("wk", {0, 1, 2, 3, 4})):
            if k in e:
                continue
            f = Fst.season(d, W, CUT)
            if f is not None:
                e[k] = encr(f)
        if e:
            sea[d] = e
    print(f"season factors: {len(sea)} dates", flush=True)
    data = {
        "meta": {"data_end": "2026-10-31", "order": ORDER, "stations": bf.stations,
                 "station_lines": [sl.get(s, []) for s in bf.stations],
                 "station_xy": [coords.get(s, (None, None)) for s in bf.stations],
                 "bt92": rd("backtest_bt92.json"), "bt365": rd("backtest_bt365.json"), "future_eval": rd("future_eval.json"),
                 "occurrences": nocc, "key_labels": {k[2:]: ff.label(k[2:]) for k in keys}},
        "cal": calrows,
        "A": A,
        "B": {"st": {k: enc(v) for k, v in bst.items()}, "sg": {k: enc(v, 10) for k, v in bsg.items()},
              # typhoon / warning: median, p10, p90; holiday keys: median only (their range comes from the backtest)
              "ty_st": [encr(x) for x in rst["typhoon"]], "ty_sg": [encr(x) for x in rsg["typhoon"]],
              "wn_st": [encr(x) for x in rst["warn"]], "wn_sg": [encr(x) for x in rsg["warn"]],
              "hol_st": {k[2:]: encr(rst[k][0]) for k in keys}, "hol_sg": {k[2:]: encr(rsg[k][0]) for k in keys if k in rsg},
              "sea": sea,
              # 跨年: the extra crowd over the baseline then (added, not multiplied, 17be)
              "nye_st": enc(rst["add:nye"]) if "add:nye" in rst else None,
              "nye_sg": enc(rsg["add:nye"], 10) if "add:nye" in rsg else None},
    }
    (FUT / "page_data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"page_data.json written ({(FUT / 'page_data.json').stat().st_size / 1e6:.1f} MB)", flush=True)


if __name__ == "__main__":
    main()
