"""Exit-time correction (plan B): the OD hour is the hour the trip EXITS (team convention, see
ty_mrt_pt methods/day_ahead_forecast/README.md), not the hour it enters as flows_daily.py assumed.

A trip exiting at a uniform time in hour h passed a segment of its route r minutes earlier, where r = the riding
time still left after that segment (2 min per segment, 5 min per line change, 2 min to walk out). So a share
min(r / 60, 1) of that segment's traversal belongs to hour h-1 (service order 05 .. 23, 00, 01).

Exact (needs the OD):      load'[h] = V[h] @ (R - P) + V[h+1] @ P            P = R * min(r/60, 1)
Approximate (plan B, needs only the old daily loads):
                           load'[h, e] = (1 - a[h, e]) * load[h, e] + a[h+1, e] * load[h+1, e]
                           a[k, h, e] = share of segment e's hour-h load that belongs to the hour before, learnt
                           from the raw OD on hand (kind of day k = work / off), for the whole network and per
                           FOCUS station (vload: trips to or from that station)

Usage:
  python src/v2/exit_time_shift.py validate    learn a on 2024/09-10, test on 2026/08-10 against the exact result
  python src/v2/exit_time_shift.py apply       learn a on all 5 months, write data/processed/flows_exit/*.npz
"""
import io
import sys
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import build_flows as bf                       # noqa: E402
from flows_daily import FOCUS                  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT.parent / "颱風誤差改善" / "data" / "raw"
FLOWS = ROOT / "data" / "processed" / "flows"
OUT = ROOT / "data" / "processed" / "flows_exit"
HOURS = bf.HOURS                               # 0, 1, 5..23
SERV = [HOURS.index(h) for h in list(range(5, 24)) + [0, 1]]     # array index of each service-order hour
NEXT = {SERV[i]: SERV[i + 1] for i in range(len(SERV) - 1)}      # array index -> index of the following hour
HOP, TRANSFER, EGRESS = 2.0, 5.0, 2.0
S, E, E2 = bf.S, bf.E, 2 * bf.E
FI = [bf.six[s] for s in FOCUS]


def remaining_share():
    """P[pair, directed segment] = R * min(remaining minutes / 60, 1)"""
    P = np.zeros((S * S, E2), dtype=np.float32)
    for i, a in enumerate(bf.stations):
        for b, path in bf.routes_from(a).items():
            if not path:
                continue
            lines = [bf.segs[s]["line"] for s, _ in path]
            rem, out = EGRESS, []
            for k in range(len(path) - 1, -1, -1):        # walk back from the destination
                s, d = path[k]
                out.append((s if d == 1 else E + s, rem))
                rem += HOP + (TRANSFER if k > 0 and lines[k - 1] != lines[k] else 0.0)
            for col, r in out:
                P[i * S + bf.six[b], col] = min(r / 60.0, 1.0)
    return P


def read_od(ym):
    with tarfile.open(RAW / f"mrt_od_{ym}.tar.xz") as t:
        m = next(x for x in t.getmembers() if x.name.endswith(".csv"))
        od = pd.read_csv(io.BytesIO(t.extractfile(m).read()), dtype={"時段": "int8", "人次": "int32"})
    od.columns = ["date", "hour", "o", "d", "n"]
    od["o"], od["d"] = od.o.replace(bf.ALIAS), od.d.replace(bf.ALIAS)
    od = od[od.o.isin(bf.six) & od.d.isin(bf.six) & (od.o != od.d) & od.hour.isin(HOURS) & (od.n > 0)]
    od["date"] = pd.to_datetime(od.date).dt.strftime("%Y-%m-%d")
    hi = {h: k for k, h in enumerate(HOURS)}
    days = {}
    for date, x in od.groupby("date"):
        V = np.zeros((len(HOURS), S * S), dtype=np.float32)
        np.add.at(V, (x.hour.map(hi).values, (x.o.map(bf.six) * S + x.d.map(bf.six)).values), x.n.values)
        days[date] = V
    return days


def kind_of():
    c = pd.concat([pd.read_csv(ROOT / "data" / "external" / "calendar" / f, parse_dates=["date"])
                   for f in ("calendar_daily_2023.csv", "calendar_daily.csv")]).drop_duplicates("date", keep="last")
    return dict(zip(c.date.dt.strftime("%Y-%m-%d"), np.where(c.is_workday == 1, "work", "off")))


def per_day(V, R, P):
    """old (entry-hour) and exact exit-hour loads for the network and every focus station"""
    old, moved = V @ R, V @ P                              # [H, 2E]
    M = V.reshape(len(HOURS), S, S)
    vold = np.zeros((len(FI), len(HOURS), E2), np.float32); vmov = np.zeros_like(vold)
    for j, f in enumerate(FI):
        Rin, Rout, Pin, Pout = R[np.arange(S) * S + f], R[f * S + np.arange(S)], P[np.arange(S) * S + f], P[f * S + np.arange(S)]
        vold[j] = M[:, :, f] @ Rin + M[:, f, :] @ Rout
        vmov[j] = M[:, :, f] @ Pin + M[:, f, :] @ Pout
    return old, moved, vold, vmov


def exact(old, moved):
    """moved[h] (the part of hour h's trips that ran in the hour before) goes to the previous service hour"""
    new = old - moved
    for i in range(1, len(SERV)):
        new[..., SERV[i - 1], :] += moved[..., SERV[i], :]
    new[..., SERV[0], :] += moved[..., SERV[0], :]        # before 05: keep in 05
    return new


def approx(old, a):
    """old [.., H, 2E], a [.., H, 2E] -> exit-corrected loads without the OD"""
    mv = old * a
    return exact(old, mv)


def learn(months, R, P, kinds):
    num = {k: [np.zeros((len(HOURS), E2)), np.zeros((len(FI), len(HOURS), E2))] for k in ("work", "off")}
    den = {k: [np.zeros((len(HOURS), E2)), np.zeros((len(FI), len(HOURS), E2))] for k in ("work", "off")}
    for ym in months:
        for d, V in read_od(ym).items():
            k = kinds.get(d, "work")
            old, mv, vold, vmov = per_day(V, R, P)
            num[k][0] += mv; den[k][0] += old; num[k][1] += vmov; den[k][1] += vold
        print(f"  learnt from {ym}", flush=True)
    return {k: (num[k][0] / np.maximum(den[k][0], 1), num[k][1] / np.maximum(den[k][1], 1)) for k in num}


def wape(a, b):
    return float(np.abs(a - b).sum() / max(b.sum(), 1) * 100)


def validate():
    R, P, kinds = bf.R, remaining_share(), kind_of()
    A = learn(["202409", "202410"], R, P, kinds)
    res = {"net_old": [0, 0], "net_apx": [0, 0], "v_old": [0, 0], "v_apx": [0, 0]}
    peak_moves = []
    for ym in ["202608", "202609", "202610"]:
        for d, V in read_od(ym).items():
            k = kinds.get(d, "work")
            old, mv, vold, vmov = per_day(V, R, P)
            ex, vex = exact(old, mv), exact(vold, vmov)
            apx, vapx = approx(old, A[k][0]), approx(vold, A[k][1])
            for key, a_, b_ in (("net_old", old, ex), ("net_apx", apx, ex), ("v_old", vold, vex), ("v_apx", vapx, vex)):
                res[key][0] += np.abs(a_ - b_).sum(); res[key][1] += b_.sum()
            # where is the busiest hour of the Dome stations' own traffic (國父紀念館 + 市政府)?
            dome = [FOCUS.index("國父紀念館"), FOCUS.index("市政府")]
            prof = lambda x: x[dome].sum(0).max(axis=1)
            po, pe, pa = prof(vold), prof(vex), prof(vapx)
            peak_moves.append((d, HOURS[int(po.argmax())], HOURS[int(pe.argmax())], HOURS[int(pa.argmax())],
                               float(po.max()), float(pe.max()), float(pa.max())))
        print(f"  tested {ym}", flush=True)
    out = {k: round(v[0] / v[1] * 100, 2) for k, v in res.items()}
    print("WAPE against the exact exit-hour loads (segment x hour):")
    print(f"  network:  keep entry-hour loads {out['net_old']}%   plan B {out['net_apx']}%")
    print(f"  per venue station (vload): keep {out['v_old']}%   plan B {out['v_apx']}%")
    pm = pd.DataFrame(peak_moves, columns=["date", "peak_old", "peak_exact", "peak_B", "max_old", "max_exact", "max_B"])
    pm.to_csv(ROOT / "results" / "v2" / "exit_shift_dome_peaks.csv", index=False)
    print("Dome stations' busiest segment-hour (2026/08-10):")
    print("  peak hour moved (old -> exact):", (pm.peak_old != pm.peak_exact).sum(), "of", len(pm), "days;",
          "plan B finds the exact peak hour on", (pm.peak_B == pm.peak_exact).sum(), "days")
    print("  busiest hour size: exact / old =", round((pm.max_exact / pm.max_old).mean(), 3),
          " plan B / exact =", round((pm.max_B / pm.max_exact).mean(), 3))
    pd.Series(out).to_csv(ROOT / "results" / "v2" / "exit_shift_validation.csv", header=["wape_pct"], encoding="utf-8-sig")


def apply():
    R, P, kinds = bf.R, remaining_share(), kind_of()
    A = learn(["202409", "202410", "202608", "202609", "202610"], R, P, kinds)
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / "shift_factors.npz", **{f"{k}_net": v[0] for k, v in A.items()}, **{f"{k}_venue": v[1] for k, v in A.items()})
    for f in sorted(FLOWS.glob("flows_*.npz")):
        z = np.load(f)
        dates = z["dates"]
        load, vload = z["load"].astype(np.float32), z["vload"].astype(np.float32)
        for i, d in enumerate(dates):
            k = kinds.get(str(d), "work")
            load[i] = approx(load[i], A[k][0])
            vload[i] = approx(vload[i], A[k][1])
        np.savez_compressed(OUT / f.name, dates=dates, load=load.round().astype(np.uint32), focus=z["focus"],
                            vload=np.clip(vload.round(), 0, 65535).astype(np.uint16))
        print(f"  {f.name}", flush=True)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    {"validate": validate, "apply": apply}[sys.argv[1]]()
