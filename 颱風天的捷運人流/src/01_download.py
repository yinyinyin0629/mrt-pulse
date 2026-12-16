"""Download the monthly MRT OD CSV files listed in config.MONTHS (skips files already present)."""
import io
import urllib.request

import pandas as pd

from config import INDEX_URL, MONTHS, RAW


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    raw_index = urllib.request.urlopen(INDEX_URL, timeout=60).read()
    idx = pd.read_csv(io.BytesIO(raw_index), encoding="utf-8-sig")
    idx.columns = ["seq", "year", "month", "url", "note"]
    idx["ym"] = idx.year.astype(str) + idx.month.astype(int).map("{:02d}".format)
    for ym in MONTHS:
        out = RAW / f"mrt_od_{ym}.csv"
        if out.exists():
            print(f"{ym}: already downloaded")
            continue
        row = idx[idx.ym == ym]
        if row.empty:
            print(f"{ym}: not published yet, skipped")
            continue
        print(f"{ym}: downloading (~300MB)...", flush=True)
        urllib.request.urlretrieve(row.url.iloc[0], out)
    print("done")


if __name__ == "__main__":
    main()
