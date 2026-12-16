"""Download raw hourly OD months (data.taipei open-data index) to data/raw/mrt_od_YYYYMM.csv, for
src/v2/build_flows.py. Each month is ~300 MB (git-ignored); delete after building the flow files.
Usage: python src/v2/download_raw_od.py 202512 202601 ... 202607"""
import sys
import time
import urllib.request

from download_months import url_index, RAW


def main(months):
    RAW.mkdir(parents=True, exist_ok=True)
    urls = url_index()
    for ym in months:
        dst = RAW / f"mrt_od_{ym}.csv"
        if dst.exists() or (RAW / f"mrt_od_{ym}.tar.xz").exists():
            print(f"[{ym}] already present", flush=True); continue
        if ym not in urls:
            print(f"[{ym}] not in the open-data index", flush=True); continue
        t0, tmp = time.time(), RAW / f"mrt_od_{ym}.part"
        for attempt in range(3):
            try:
                urllib.request.urlretrieve(urls[ym], tmp); break
            except Exception as ex:                     # transient network errors
                print(f"[{ym}] retry {attempt + 1}: {ex}", flush=True); time.sleep(10)
        tmp.rename(dst)
        print(f"[{ym}] {dst.stat().st_size // 2**20} MB in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
