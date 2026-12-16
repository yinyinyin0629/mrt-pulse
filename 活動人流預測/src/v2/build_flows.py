"""Hourly passenger loads on every track segment (both directions) for the website's flow animation.

Every OD pair is routed along the shortest path on the track graph (1 per hop, +3 per line change), so each
hour's load on a segment = sum of all OD trips whose route uses it. Trips are counted in the hour they enter.
Input: data/raw/mrt_od_YYYYMM.csv or .tar.xz (columns 日期, 時段, 進站, 出站, 人次).
Output: site/data/flow_edges.json (segments + station coords) and site/data/flow_YYYY-MM.json
        {days: {date: {"load": [[per segment] per hour], "top": [[[o, d, n] x5] per hour]}}}
Usage: python src/v2/build_flows.py 202608 202609 202610
"""
from pathlib import Path
import heapq
import io
import json
import sys
import tarfile
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "site" / "data"
HOURS = [0, 1] + list(range(5, 24))          # same order as hourly_*.json (0/1 = after midnight)
ALIAS = {"BL板橋": "板橋", "Y板橋": "板橋", "大橋頭站": "大橋頭", "O景安": "景安", "O頭前庄": "頭前庄", "G大坪林": "大坪林"}
TRANSFER = 3.0

geo = json.load(open(ROOT / "data" / "geo" / "osm_metro_lines.json", encoding="utf-8"))
coords = dict(geo["coords"])
coords.setdefault("廣慈/奉天宮", [25.0300, 121.5860])
lines = [dict(l) for l in geo["lines"]]
lines.append({"line": "R", "color": "#e3002c", "stations": ["象山", "廣慈/奉天宮"]})   # 2026-08-30 extension

# physical segments (undirected) and the line-aware graph for routing
seg_ix, segs = {}, []
adj = {}                      # node (station, line) -> [(node, w, seg or None)]
for l in lines:
    lid = l["line"] + l["color"]
    st = l["stations"]
    for a, b in zip(st, st[1:]):
        key = tuple(sorted((a, b)))
        if key not in seg_ix:
            seg_ix[key] = len(segs)
            segs.append({"a": key[0], "b": key[1], "color": l["color"], "line": l["line"]})
        s = seg_ix[key]
        adj.setdefault((a, lid), []).append(((b, lid), 1.0, s))
        adj.setdefault((b, lid), []).append(((a, lid), 1.0, s))
nodes_at = {}
for n in adj:
    nodes_at.setdefault(n[0], []).append(n)
for stn, ns in nodes_at.items():
    for u in ns:
        for v in ns:
            if u != v:
                adj[u].append((v, TRANSFER, None))
stations = sorted(nodes_at)
S, E = len(stations), len(segs)


def routes_from(src):
    """Dijkstra from every line-node of src; returns {dst_station: [(seg, +1 if a->b else -1), ...]}"""
    dist, prev = {}, {}
    pq = [(0.0, n) for n in nodes_at[src]]
    for _, n in pq:
        dist[n] = 0.0
    heapq.heapify(pq)
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, w, s in adj[u]:
            if d + w < dist.get(v, 1e18):
                dist[v], prev[v] = d + w, (u, s)
                heapq.heappush(pq, (d + w, v))
    out = {}
    for dst in stations:
        if dst == src:
            continue
        end = min(nodes_at[dst], key=lambda n: dist.get(n, 1e18))
        path, n = [], end
        while n in prev:
            u, s = prev[n]
            if s is not None:
                path.append((s, 1 if segs[s]["a"] == u[0] else -1))
            n = u
        out[dst] = path[::-1]
    return out


# routing matrix: OD pair (i*S+j) x directed segment (2*E: forward a->b, then backward b->a)
R = np.zeros((S * S, 2 * E), dtype=np.float32)
six = {s: i for i, s in enumerate(stations)}
for i, a in enumerate(stations):
    for b, path in routes_from(a).items():
        for s, d in path:
            R[i * S + six[b], s if d == 1 else E + s] = 1.0
print(f"{S} stations, {E} segments, mean route length {R.sum() / (S * S - S):.1f} segments")


def read_month(ym):
    csv = ROOT / "data" / "raw" / f"mrt_od_{ym}.csv"
    if csv.exists():
        return pd.read_csv(csv, dtype={"時段": "int8", "人次": "int32"})
    with tarfile.open(ROOT / "data" / "raw" / f"mrt_od_{ym}.tar.xz") as t:
        m = next(x for x in t.getmembers() if x.name.endswith(".csv"))
        return pd.read_csv(io.BytesIO(t.extractfile(m).read()), dtype={"時段": "int8", "人次": "int32"})


def main(months):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "flow_edges.json").write_text(json.dumps({
        "stations": stations, "xy": [[coords[s][1], coords[s][0]] for s in stations],
        "segs": [[six[g["a"]], six[g["b"]], g["color"]] for g in segs]}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")

    for ym in months:
        od = read_month(ym)
        od.columns = ["date", "hour", "o", "d", "n"]
        od["o"], od["d"] = od.o.replace(ALIAS), od.d.replace(ALIAS)
        unknown = (set(od.o) | set(od.d)) - set(six)
        if unknown:
            print("  unknown stations dropped:", unknown)
        od = od[od.o.isin(six) & od.d.isin(six) & (od.o != od.d) & od.hour.isin(HOURS) & (od.n > 0)]
        od["pair"] = od.o.map(six) * S + od.d.map(six)
        out = {"days": {}}
        for date, x in od.groupby("date"):
            V = np.zeros((len(HOURS), S * S), dtype=np.float32)
            hi = x.hour.map({h: k for k, h in enumerate(HOURS)}).values
            np.add.at(V, (hi, x.pair.values), x.n.values)
            load = (V @ R).round().astype(int)
            top = []
            for k in range(len(HOURS)):
                idx = np.argsort(V[k])[::-1][:5]
                top.append([[int(p // S), int(p % S), int(V[k, p])] for p in idx if V[k, p] > 0])
            out["days"][pd.Timestamp(date).strftime("%Y-%m-%d")] = {"load": load.tolist(), "top": top}
        f = OUT / f"flow_{ym[:4]}-{ym[4:]}.json"
        f.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
        print(f"  {ym}: {len(out['days'])} days -> {f.name} {f.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main(sys.argv[1:])
