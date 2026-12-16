"""Daily segment loads and venue OD, for every day 2023-01 .. 2026-10 (input to event_flows.py).

For each month: download the raw OD file (~300 MB, deleted afterwards), route every OD trip along the shortest
path (build_flows.py: 1 per hop, +3 per line change) and keep, per day:
  load[hour, directed segment]          passengers on each track segment and direction, by the hour they entered
  focus[station, in/out, window, other] trips arriving at (exiting) / leaving from (entering) each FOCUS station,
                                        by the other end of the trip, summed over 4 time windows
  vload[station, hour, directed segment] segment loads of ONLY the trips that start or end at that FOCUS station:
                                        the venue's own traffic, not mixed with other events on the same day
Output: data/processed/flows/flows_YYYYMM.npz (not in git; ~2 MB a month)
Usage: python src/v2/flows_daily.py 202301 ... 202610     (months already done are skipped)
"""
import os
import sys
import time
import urllib.request
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import build_flows as bf                 # noqa: E402  (routing matrix R, stations, segments)
from download_months import url_index    # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DST = ROOT / "data" / "processed" / "flows"
RAW = ROOT / "data" / "raw"
HOURS = bf.HOURS                          # [0, 1, 5..23]
HI = {h: k for k, h in enumerate(HOURS)}
# venue and event stations whose trips are kept by origin / destination
FOCUS = ["國父紀念館", "市政府", "台北小巨蛋", "南京復興", "南港展覽館", "南港", "北門", "大橋頭", "台北橋",
         "圓山", "劍潭", "大安森林公園", "淡水", "台北101/世貿", "象山", "信義安和", "龍山寺", "行天宮", "西門",
         "台北車站", "動物園", "中正紀念堂"]
WINDOWS = {"05-13": [5, 6, 7, 8, 9, 10, 11, 12, 13], "14-18": [14, 15, 16, 17, 18], "19-21": [19, 20, 21],
           "22-01": [22, 23, 0, 1]}
WIN = np.full(len(HOURS), -1)
for w, hs in enumerate(WINDOWS.values()):
    for h in hs:
        WIN[HI[h]] = w


def month(ym, urls):
    out = DST / f"flows_{ym}.npz"
    if out.exists():
        print(f"[{ym}] done already", flush=True)
        return
    S, six = bf.S, bf.six
    fidx = [six[s] for s in FOCUS]
    tar = RAW / f"mrt_od_{ym}.tar.xz"
    tmp = RAW / f"mrt_od_{ym}_flows_tmp{os.getpid()}.csv"     # per process: several workers can run at once
    t0 = time.time()
    if tar.exists():
        src = tar
    else:
        for attempt in range(3):
            try:
                urllib.request.urlretrieve(urls[ym], tmp)
                break
            except Exception as ex:
                print(f"[{ym}] retry {attempt + 1}: {ex}", flush=True)
                time.sleep(10)
        src = tmp
    try:
        if src == tar:
            reader = [bf.read_month(ym)]
        else:
            reader = pd.read_csv(tmp, encoding="utf-8-sig", chunksize=2_000_000, dtype={1: "int16", 4: "int32"})
        V = {}
        unknown = set()
        for od in reader:
            od.columns = ["date", "hour", "o", "d", "n"]
            od["o"], od["d"] = od.o.replace(bf.ALIAS), od.d.replace(bf.ALIAS)
            unknown |= (set(od.o) | set(od.d)) - set(six)
            od = od[od.o.isin(six) & od.d.isin(six) & (od.o != od.d) & od.hour.isin(HOURS) & (od.n > 0)]
            od["date"] = pd.to_datetime(od.date).dt.strftime("%Y-%m-%d")
            for date, x in od.groupby("date"):
                m = V.setdefault(date, np.zeros((len(HOURS), S * S), dtype=np.float32))
                np.add.at(m, (x.hour.map(HI).values, (x.o.map(six) * S + x.d.map(six)).values), x.n.values)
        dates = sorted(V)
        load = np.zeros((len(dates), len(HOURS), 2 * bf.E), dtype=np.float32)
        focus = np.zeros((len(dates), len(FOCUS), 2, len(WINDOWS), S), dtype=np.float32)
        vload = np.zeros((len(dates), len(FOCUS), len(HOURS), 2 * bf.E), dtype=np.float32)
        R_in = [bf.R[np.arange(S) * S + f] for f in fidx]      # routes o -> f, one row per origin
        R_out = [bf.R[f * S + np.arange(S)] for f in fidx]     # routes f -> d, one row per destination
        for i, d in enumerate(dates):
            m = V[d]
            load[i] = m @ bf.R
            M = m.reshape(len(HOURS), S, S)              # [hour, origin, destination]
            for w in range(len(WINDOWS)):
                mw = M[WIN == w].sum(axis=0)
                focus[i, :, 0, w, :] = mw[:, fidx].T       # arriving at focus station, by origin
                focus[i, :, 1, w, :] = mw[fidx, :]         # leaving from focus station, by destination
            for j, f in enumerate(fidx):
                vload[i, j] = M[:, :, f] @ R_in[j] + M[:, f, :] @ R_out[j]
        DST.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(out, dates=np.array(dates), load=load.round().astype(np.uint32),
                            focus=focus.round().astype(np.uint32),
                            vload=np.clip(vload.round(), 0, 65535).astype(np.uint16))
        print(f"[{ym}] {len(dates)} days in {time.time() - t0:.0f}s" + (f"; unknown stations {unknown}" if unknown else ""),
              flush=True)
    finally:
        if tmp.exists():
            tmp.unlink()


if __name__ == "__main__":
    urls = url_index()
    for ym in sys.argv[1:]:
        month(ym, urls)
