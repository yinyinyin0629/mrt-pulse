"""Aggregate raw hourly OD files into station-hour entries and daily OD totals."""
import pandas as pd

from config import DEMO_MONTHS, MONTHS, PROCESSED, RAW


def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    entries, exits, od = [], []
    for ym in MONTHS:
        print(f"{ym}: reading", flush=True)
        d = pd.read_csv(RAW / f"mrt_od_{ym}.csv", encoding="utf-8-sig")
        d.columns = ["date", "hour", "o", "dst", "n"]          # 日期,時段,進站,出站,人次
        entries.append(d.groupby(["date", "hour", "o"], as_index=False).n.sum())
        if ym in DEMO_MONTHS:
            exits.append(d.groupby(["date", "hour", "dst"], as_index=False).n.sum().rename(columns={"dst": "o"}))
            od.append(d.groupby(["date", "o", "dst"], as_index=False).n.sum())
    e = pd.concat(entries)
    e.to_csv(PROCESSED / "entries.csv", index=False)
    pd.concat(exits).to_csv(PROCESSED / "exits.csv", index=False)
    pd.concat(od).to_csv(PROCESSED / "od_daily.csv", index=False)
    daily = e.groupby("date").n.sum()
    print(f"entries: {len(e):,} rows, {e.o.nunique()} stations, {e.date.nunique()} days")
    print("lowest days:\n" + daily.nsmallest(6).to_string())


if __name__ == "__main__":
    main()
