"""Build the daily event calendar for 2023-01-01 .. 2023-12-31 (companion to src/build_calendar.py).

Output: data/external/calendar/calendar_daily_2023.csv (same columns/order/coding as calendar_daily.csv).
Logic is copied from src/build_calendar.py so 2023 is coded identically. This script writes nothing
else: the DGPA 111/112 office calendars are fetched into memory (not cached), the 113 calendar is read
from the existing cache, and typhoon inputs come from data/external/typhoon_history/ (read only).

Sources: see data/external/calendar/README_2023.md.
"""
from __future__ import annotations

import os
from datetime import date, timedelta

import pandas as pd
import requests
from lunardate import LunarDate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "external", "calendar")
RAW = os.path.join(OUT, "raw")
TH = os.path.join(ROOT, "data", "external", "typhoon_history")
START, END = date(2023, 1, 1), date(2023, 12, 31)
UA = {"User-Agent": "Mozilla/5.0"}

# DGPA 中華民國政府行政機關辦公日曆表 (data.gov.tw dataset 14718)
DGPA_CAL_REMOTE = {
    "dgpa_111.csv": "https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202407/cbe02c09-d3ce-4912-ace4-69b7129efa9f.csv&nfix=&name=111.csv",
    "dgpa_112.csv": "https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202407/dd89fe8c-25f5-4035-a31e-7c14b44a74d7.csv&nfix=&name=112.csv",
}
DGPA_CAL_CACHED = ["dgpa_113.csv"]  # already in data/external/calendar/raw/


def decode(b: bytes) -> str:
    for enc in ("utf-8-sig", "cp950"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    raise ValueError("unknown encoding")


def parse_cal(txt: str, name: str) -> pd.DataFrame:
    rows = [l.split(",") for l in txt.splitlines()[1:] if l.strip()]
    df = pd.DataFrame([r[:4] + [""] * (4 - len(r[:4])) for r in rows], columns=["d", "wk", "off", "remark"])
    df["src"] = name
    return df


def load_office_calendar() -> pd.DataFrame:
    frames = []
    for name, url in DGPA_CAL_REMOTE.items():
        r = requests.get(url, headers=UA, timeout=60)
        r.raise_for_status()
        frames.append(parse_cal(decode(r.content), name))
    for name in DGPA_CAL_CACHED:
        with open(os.path.join(RAW, name), "rb") as f:
            frames.append(parse_cal(decode(f.read()), name))
    df = pd.concat(frames)
    df["date"] = pd.to_datetime(df["d"].str.strip(), format="%Y%m%d").dt.date
    df["off"] = df["off"].str.strip().astype(int)
    df["remark"] = df["remark"].fillna("").str.strip()
    return df.drop_duplicates("date", keep="last").set_index("date")


# ---------------------------------------------------------------- typhoon day-offs (2023)
# From data/external/typhoon_history/dayoff_2017_2023.csv (DGPA pid 11468/11469; data.taipei agrees).
# All 36 archived DGPA snapshots of 2023 (raw/dgpa_snapshots_2017_2023.csv) checked: no other
# citywide or partial TPE/NTPC closure.
TYPHOON_OFF = {
    date(2023, 8, 3): (1, 1, "卡努", "dgpa pid 11468/11469; data.taipei",
                       "announced 8/2 evening (DGPA 8/2 20:25 snapshot: 明天停止上班、停止上課)"),
}
PARTIAL_OFF = {
    date(2023, 8, 4): "卡努: TPE & NTPC 照常上班上課 per DGPA pid 11472",
}


def load_warnings() -> pd.DataFrame:
    t = pd.read_csv(os.path.join(TH, "typhoons.csv"), encoding="utf-8-sig", dtype=str).fillna("")
    t = t[t["year"].isin(["2022", "2023", "2024"])]
    return t[["typhoon_name", "sea_issue", "sea_lift", "land_issue", "land_lift"]].sort_values("sea_issue")


def lunar_customs(cal: pd.DataFrame) -> dict:
    out = {}
    for ly in (2022, 2023):
        def put(m, d, name):
            try:
                s = LunarDate(ly, m, d).to_solar_date()
            except ValueError:
                return
            out.setdefault(s, []).append(name)
        ny = LunarDate(ly + 1, 1, 1).to_solar_date()
        out.setdefault(ny - timedelta(days=1), []).append("除夕")
        for i, n in enumerate(["初一", "初二", "初三", "初四", "初五"]):
            put(1, i + 1, f"春節{n}")
        put(1, 15, "元宵")
        put(5, 5, "端午")
        put(7, 7, "七夕")
        put(7, 15, "中元")
        put(8, 15, "中秋")
        put(9, 9, "重陽")
    # 清明 from the DGPA remark (民族掃墓節)
    for d, r in cal["remark"].items():
        if START <= d <= END and ("民族掃墓節" in r or "清明" in r):
            out.setdefault(d, []).append("清明")
    return out


# K-12 vacations (start, end, verified, note)
SCHOOL_VAC = [
    (date(2023, 1, 20), date(2023, 2, 12), 1, "111學年寒假 1/20-2/12; 2nd semester opened 2/13 (school notices)"),
    (date(2023, 7, 1), date(2023, 8, 29), 1, "112暑假: 112學年 opened 2023-08-30"),
]

EVENTS = {
    date(2023, 5, 1): ("勞動節 (勞工放假; 公務機關照常上班)", 1),
    date(2023, 12, 31): ("跨年夜", 1),
}


def main():
    cal = load_office_calendar()
    warn = load_warnings()
    customs = lunar_customs(cal)

    days = pd.date_range(START, END, freq="D").date
    missing = [d for d in days if d not in cal.index]
    assert not missing, f"office calendar missing {missing[:5]}"
    rows = []
    for d in days:
        c = cal.loc[d]
        remark = c["remark"]
        is_workday = int(c["off"] == 0)
        is_makeup = int(is_workday and d.weekday() >= 5)
        is_holiday = int((not is_workday) and remark != "")
        notes, verified = [], 1
        tpe = ntpc = 0
        tname = ""
        if d in TYPHOON_OFF:
            tpe, ntpc, tname, src, n = TYPHOON_OFF[d]
            notes.append(f"typhoon off src: {src}" + (f"; {n}" if n else ""))
        if d in PARTIAL_OFF:
            notes.append(PARTIAL_OFF[d])
        sea = land = 0
        ds, de = pd.Timestamp(d), pd.Timestamp(d) + pd.Timedelta(days=1)
        for _, w in warn.iterrows():
            if pd.Timestamp(w.sea_issue) < de and pd.Timestamp(w.sea_lift) >= ds:
                sea = 1
                tname = tname or w.typhoon_name
            if w.land_issue and pd.Timestamp(w.land_issue) < de and pd.Timestamp(w.land_lift) >= ds:
                land = 1
        sv = 0
        for s, e, v, n in SCHOOL_VAC:
            if s <= d <= e:
                sv = 1
                if not v:
                    verified = 0
                    notes.append(n)
        ev, evv = EVENTS.get(d, ("", 1))
        if not evv:
            verified = 0
        rows.append({
            "date": d.isoformat(), "weekday": d.weekday(), "is_workday": is_workday,
            "is_holiday": is_holiday, "holiday_name": remark if remark != "補行上班" else "",
            "is_makeup_workday": is_makeup, "typhoon_off_tpe": tpe, "typhoon_off_ntpc": ntpc,
            "typhoon_name": tname, "sea_warning": sea, "land_warning": land,
            "custom_name": "/".join(customs.get(d, [])), "school_vacation": sv,
            "event_name": ev, "verified": verified, "note": " | ".join(notes),
        })
    df = pd.DataFrame(rows)

    # consecutive non-workday blocks, extended across 2022-12-31 / 2024-01-01 using the DGPA calendars
    def is_off(k):
        return cal.loc[k, "off"] != 0
    off = (df["is_workday"] == 0).to_numpy()
    blen = [0] * len(df); bpos = [0] * len(df)
    i = 0
    while i < len(df):
        if off[i]:
            j = i
            while j + 1 < len(df) and off[j + 1]:
                j += 1
            pre = 0
            k = START - timedelta(days=1)
            while i == 0 and is_off(k):
                pre += 1; k -= timedelta(days=1)
            post = 0
            k = END + timedelta(days=1)
            while j == len(df) - 1 and is_off(k):
                post += 1; k += timedelta(days=1)
            for t in range(i, j + 1):
                blen[t] = (j - i + 1) + pre + post
                bpos[t] = t - i + 1 + pre
            i = j + 1
        else:
            i += 1
    df.insert(6, "holiday_block_len", blen)
    df.insert(7, "holiday_block_pos", bpos)

    ref_cols = pd.read_csv(os.path.join(OUT, "calendar_daily.csv"), nrows=0, encoding="utf-8-sig").columns.tolist()
    assert df.columns.tolist() == ref_cols, (df.columns.tolist(), ref_cols)
    df.to_csv(os.path.join(OUT, "calendar_daily_2023.csv"), index=False, encoding="utf-8-sig")

    print("rows", len(df), "makeup", int(df.is_makeup_workday.sum()),
          "holidays", int(df.is_holiday.sum()), "typhoon_off_tpe days", int((df.typhoon_off_tpe > 0).sum()),
          "unverified", int((df.verified == 0).sum()))
    print(df[df.is_makeup_workday == 1][["date", "weekday"]].to_string(index=False))
    print(df[df.is_holiday == 1][["date", "weekday", "holiday_name", "holiday_block_len", "holiday_block_pos"]].to_string(index=False))
    print(df[(df.sea_warning == 1) | (df.typhoon_off_tpe > 0)][["date", "typhoon_name", "sea_warning", "land_warning", "typhoon_off_tpe"]].to_string(index=False))
    print(df[df.custom_name != ""][["date", "custom_name"]].to_string(index=False))
    print(df.head(3).to_string(index=False)); print(df.tail(3).to_string(index=False))


if __name__ == "__main__":
    main()
