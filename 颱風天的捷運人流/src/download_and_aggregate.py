"""
Full-range download & streaming aggregation pipeline.
Scope: 2024-01-01 ~ 2026-10-31  (34 months total)
Strategy:
  - Skip months already aggregated in data/processed/monthly/
  - Skip months already in data/raw/ (tar.xz or csv)
  - Download raw CSV → aggregate into monthly entries/exits → delete raw to save disk
  - Print clear progress for each month
"""
from pathlib import Path
import io
import tarfile
import time
import urllib.request

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW     = ROOT / "data" / "raw"
MONTHLY = ROOT / "data" / "processed" / "monthly"
INDEX_URL = ("https://data.taipei/api/dataset/63f31c7e-7fc3-418b-bd82-b95158755b4d/"
             "resource/eb481f58-1238-4cff-8caa-fa7bb20cb4f4/download")

# ----- Full target month list -----
TARGET_MONTHS = (
    [f"2024{m:02d}" for m in range(1, 13)] +   # 2024-01 ~ 2024-12
    [f"2025{m:02d}" for m in range(1, 13)] +   # 2025-01 ~ 2025-12
    [f"2026{m:02d}" for m in range(1, 11)]     # 2026-01 ~ 2026-10
)

def already_aggregated(ym: str) -> bool:
    return (MONTHLY / f"entries_{ym}.csv").exists() and \
           (MONTHLY / f"exits_{ym}.csv").exists()

def aggregate_df(df: pd.DataFrame, ym: str):
    df.columns = ["date", "hour", "o", "dst", "n"]
    df["n"] = pd.to_numeric(df["n"], errors="coerce").fillna(0).astype(int)
    entries = df.groupby(["date", "hour", "o"],  as_index=False)["n"].sum()
    exits   = df.groupby(["date", "hour", "dst"], as_index=False)["n"].sum().rename(columns={"dst": "o"})
    entries.to_csv(MONTHLY / f"entries_{ym}.csv", index=False)
    exits.to_csv(  MONTHLY / f"exits_{ym}.csv",   index=False)
    print(f"  → entries: {len(entries):,} rows | exits: {len(exits):,} rows", flush=True)

def try_local_raw(ym: str) -> bool:
    """Try to process a tar.xz or CSV already on disk. Returns True if succeeded."""
    tar_path = RAW / f"mrt_od_{ym}.tar.xz"
    csv_path = RAW / f"mrt_od_{ym}.csv"
    if tar_path.exists():
        print(f"[{ym}] Found local tar.xz — extracting...", flush=True)
        with tarfile.open(tar_path, "r:xz") as tar:
            m = tar.getmembers()[0]
            df = pd.read_csv(tar.extractfile(m), encoding="utf-8-sig")
        aggregate_df(df, ym)
        return True
    if csv_path.exists():
        print(f"[{ym}] Found local CSV — reading...", flush=True)
        df = pd.read_csv(csv_path, encoding="utf-8-sig")
        aggregate_df(df, ym)
        return True
    return False

def download_and_process(ym: str, url: str):
    tmp = RAW / f"mrt_od_{ym}_tmp.csv"
    t0  = time.time()
    print(f"[{ym}] Downloading from Open Data (~300 MB)...", flush=True)
    try:
        urllib.request.urlretrieve(url, tmp)
        elapsed = time.time() - t0
        size_mb = tmp.stat().st_size / 1024 / 1024
        print(f"  → {size_mb:.1f} MB in {elapsed:.0f}s ({size_mb/elapsed:.1f} MB/s)", flush=True)
        df = pd.read_csv(tmp, encoding="utf-8-sig")
        aggregate_df(df, ym)
    finally:
        if tmp.exists():
            tmp.unlink()
            print(f"  → Deleted temp raw file to save disk space.", flush=True)

def build_url_index():
    print("Fetching Open Data index...", flush=True)
    raw = urllib.request.urlopen(INDEX_URL, timeout=60).read()
    idx = pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig")
    idx.columns = ["seq", "year", "month", "url", "note"]
    idx["ym"]   = idx.year.astype(str) + idx.month.astype(int).map("{:02d}".format)
    return dict(zip(idx.ym, idx.url))

def combine_all():
    """Merge all monthly files into the unified entries.csv / exits.csv."""
    print("\n=== Combining all monthly files into unified CSVs ===", flush=True)
    PROCESSED = ROOT / "data" / "processed"
    entry_files = sorted(MONTHLY.glob("entries_*.csv"))
    exit_files  = sorted(MONTHLY.glob("exits_*.csv"))
    all_e = pd.concat([pd.read_csv(f) for f in entry_files], ignore_index=True)
    all_x = pd.concat([pd.read_csv(f) for f in exit_files],  ignore_index=True)
    all_e.sort_values(["date", "hour", "o"], inplace=True)
    all_x.sort_values(["date", "hour", "o"], inplace=True)
    all_e.to_csv(PROCESSED / "entries.csv", index=False)
    all_x.to_csv(PROCESSED / "exits.csv",   index=False)
    months = sorted(set(all_e["date"].str[:7]))
    print(f"entries.csv : {len(all_e):,} rows  |  exits.csv : {len(all_x):,} rows")
    print(f"Date range  : {all_e['date'].min()} ~ {all_e['date'].max()}  ({all_e['date'].nunique()} days)")
    print(f"Months covered ({len(months)}): {months}")
    print("=== Pipeline complete! ===", flush=True)

def main():
    RAW.mkdir(parents=True, exist_ok=True)
    MONTHLY.mkdir(parents=True, exist_ok=True)

    # Identify which months still need work
    pending = [ym for ym in TARGET_MONTHS if not already_aggregated(ym)]
    done    = [ym for ym in TARGET_MONTHS if     already_aggregated(ym)]
    print(f"Already aggregated : {len(done)} months  → {done}", flush=True)
    print(f"Need to process    : {len(pending)} months → {pending}\n", flush=True)

    if not pending:
        print("Nothing to download — all months already aggregated.")
        combine_all()
        return

    url_index = build_url_index()

    for i, ym in enumerate(pending, 1):
        print(f"\n{'='*55}", flush=True)
        print(f"[{i}/{len(pending)}] Processing {ym}...", flush=True)
        # First try to use a local raw file (avoids download)
        if try_local_raw(ym):
            continue
        # Otherwise download from open data
        url = url_index.get(ym)
        if not url:
            print(f"  ⚠ {ym}: Not published yet — skipped.", flush=True)
            continue
        download_and_process(ym, url)

    combine_all()

if __name__ == "__main__":
    main()
