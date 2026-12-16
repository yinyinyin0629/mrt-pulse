"""Streamlined ETL Pipeline: Download -> Aggregate Monthly -> Combine -> Lightweight Storage."""
from pathlib import Path
import io
import os
import urllib.request
import tarfile
import pandas as pd

ROOT = Path("C:/Users/81063/.gemini/antigravity/scratch/mrt-pulse")
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
MONTHLY = PROCESSED / "monthly"
INDEX_URL = ("https://data.taipei/api/dataset/63f31c7e-7fc3-418b-bd82-b95158755b4d/"
             "resource/eb481f58-1238-4cff-8caa-fa7bb20cb4f4/download")

def init_dirs():
    RAW.mkdir(parents=True, exist_ok=True)
    MONTHLY.mkdir(parents=True, exist_ok=True)

def process_dataframe(df, ym):
    """Aggregate a single month's raw OD dataframe into entries and exits."""
    df.columns = ["date", "hour", "o", "dst", "n"]
    df["n"] = pd.to_numeric(df["n"], errors="coerce").fillna(0).astype(int)
    
    # 1. Station-hourly entries
    entries = df.groupby(["date", "hour", "o"], as_index=False)["n"].sum()
    entries.to_csv(MONTHLY / f"entries_{ym}.csv", index=False)
    
    # 2. Station-hourly exits
    exits = df.groupby(["date", "hour", "dst"], as_index=False)["n"].sum().rename(columns={"dst": "o"})
    exits.to_csv(MONTHLY / f"exits_{ym}.csv", index=False)
    
    print(f"[{ym}] Saved entries ({len(entries):,} rows) and exits ({len(exits):,} rows)")

def process_local_raw():
    """Process any raw CSV or tar.xz already on disk."""
    init_dirs()
    # Check tar.xz files
    for tar_path in RAW.glob("mrt_od_*.tar.xz"):
        ym = tar_path.stem.split(".")[0].replace("mrt_od_", "")
        if (MONTHLY / f"entries_{ym}.csv").exists() and (MONTHLY / f"exits_{ym}.csv").exists():
            continue
        print(f"Extracting & processing {tar_path.name}...")
        with tarfile.open(tar_path, "r:xz") as tar:
            csv_member = tar.getmembers()[0]
            f = tar.extractfile(csv_member)
            df = pd.read_csv(f, encoding="utf-8-sig")
            process_dataframe(df, ym)
            
    # Check raw csv files
    for csv_path in RAW.glob("mrt_od_*.csv"):
        ym = csv_path.stem.replace("mrt_od_", "")
        if (MONTHLY / f"entries_{ym}.csv").exists() and (MONTHLY / f"exits_{ym}.csv").exists():
            continue
        print(f"Processing raw CSV {csv_path.name}...")
        df = pd.read_csv(csv_path, encoding="utf-8-sig")
        process_dataframe(df, ym)

def combine_monthly():
    """Merge all monthly aggregated files into unified entries.csv and exits.csv."""
    entry_files = sorted(MONTHLY.glob("entries_*.csv"))
    exit_files = sorted(MONTHLY.glob("exits_*.csv"))
    if not entry_files:
        print("No monthly files found to combine.")
        return
    
    print(f"Combining {len(entry_files)} monthly entries files...")
    all_entries = pd.concat([pd.read_csv(f) for f in entry_files], ignore_index=True)
    all_entries.sort_values(["date", "hour", "o"], inplace=True)
    all_entries.to_csv(PROCESSED / "entries.csv", index=False)
    
    print(f"Combining {len(exit_files)} monthly exits files...")
    all_exits = pd.concat([pd.read_csv(f) for f in exit_files], ignore_index=True)
    all_exits.sort_values(["date", "hour", "o"], inplace=True)
    all_exits.to_csv(PROCESSED / "exits.csv", index=False)
    
    print(f"Done! entries.csv: {len(all_entries):,} rows, exits.csv: {len(all_exits):,} rows.")

if __name__ == '__main__':
    process_local_raw()
    combine_monthly()
