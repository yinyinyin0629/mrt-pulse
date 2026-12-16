"""Build a daily event calendar (2024-01-01 .. 2026-10-31) for the MRT ridership model.

Outputs (data/external/calendar/):
  calendar_daily.csv, typhoon_warnings.csv
Raw source snapshots are cached in data/external/calendar/raw/ (downloaded if missing).

Sources (see data/external/calendar/README.md for full URLs):
  - DGPA 中華民國政府行政機關辦公日曆表 113/114(1141020 update)/115 CSV
  - DGPA 歷次天然災害停止上班上課訊息 archived snapshots (raw/dgpa_nds/*.html)
  - 臺北市歷次天然災害停止上班上課訊息 (data.taipei CSV) for cross-check
  - CWA Typhoon Database (rdc28.cwa.gov.tw/TDB) warning issue/lift times
  - lunardate for lunar festivals
"""
from __future__ import annotations

import json
import os
import re
from datetime import date, timedelta

import pandas as pd
import requests
from lunardate import LunarDate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "external", "calendar")
RAW = os.path.join(OUT, "raw")
START, END = date(2024, 1, 1), date(2026, 10, 31)
UA = {"User-Agent": "Mozilla/5.0"}

DGPA_CAL = {
    "dgpa_113.csv": "https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202407/777152e9-fdd1-4a61-876c-2733e7692538.csv&nfix=&name=113.csv",
    "dgpa_114_1141020.csv": "https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202510/b84cb88a-803c-4621-a843-d637b2775615.csv&nfix=&name=114.csv",
    "dgpa_115.csv": "https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202506/a52331bd-a189-466b-b0f0-cae3062bbf74.csv&nfix=&name=115.csv",
}
TPE_OFF_CSV = ("taipei_typhoon_off.csv",
               "https://data.taipei/api/dataset/83b013c2-35f3-4470-98d7-03dd68a372cb/resource/7a0b00b7-988e-4a45-9f4b-c1f910fea57c/download")
CWA_LIST = "https://rdc28.cwa.gov.tw/TDB/public/warning_typhoon_list/get_warning_typhoon"
CWA_DETAIL = "https://rdc28.cwa.gov.tw/TDB/public/typhoon_detail?typhoon_id={}"


def fetch(name: str, url: str) -> bytes:
    path = os.path.join(RAW, name)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        r = requests.get(url, headers=UA, timeout=60)
        r.raise_for_status()
        with open(path, "wb") as f:
            f.write(r.content)
    with open(path, "rb") as f:
        return f.read()


def decode(b: bytes) -> str:
    for enc in ("utf-8-sig", "cp950"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    raise ValueError("unknown encoding")


# ---------------------------------------------------------------- 1. office calendar
def load_office_calendar() -> pd.DataFrame:
    frames = []
    for name, url in DGPA_CAL.items():
        txt = decode(fetch(name, url))
        rows = [l.split(",") for l in txt.splitlines()[1:] if l.strip()]
        df = pd.DataFrame([r[:4] + [""] * (4 - len(r[:4])) for r in rows],
                          columns=["d", "wk", "off", "remark"])
        df["src"] = name
        frames.append(df)
    df = pd.concat(frames)
    df["date"] = pd.to_datetime(df["d"].str.strip(), format="%Y%m%d").dt.date
    df["off"] = df["off"].str.strip().astype(int)
    df["remark"] = df["remark"].fillna("").str.strip()
    return df.set_index("date")


# ---------------------------------------------------------------- 2. typhoon / heavy-rain day-offs
# Citywide status per DGPA archived 停班停課 snapshots (raw/dgpa_nds/<pid>_0.html), cross-checked
# against the data.taipei 臺北市歷次天然災害停止上班上課訊息 CSV. 1 = full day, 0.5 = half day.
# "已達停止上班及上課標準" is issued for non-workdays (Sat) and is recorded as 1.
TYPHOON_OFF = {
    # date: (tpe, ntpc, name, source pid(s), note)
    date(2024, 7, 24): (1, 1, "凱米", "dgpa pid 11987/11988; data.taipei", ""),
    date(2024, 7, 25): (1, 1, "凱米", "dgpa pid 11988/11989; data.taipei", ""),
    date(2024, 10, 2): (1, 1, "山陀兒", "dgpa pid 12145/12146; data.taipei", ""),
    date(2024, 10, 3): (1, 1, "山陀兒", "dgpa pid 12146/12147; data.taipei", ""),
    date(2024, 10, 31): (1, 1, "康芮", "dgpa pid 12170/12171; data.taipei", ""),
    date(2026, 7, 10): (1, 1, "巴威", "dgpa pid 13035; data.taipei", "night-before (7/9) snapshot not archived; same-day snapshot confirms"),
    date(2026, 7, 11): (1, 1, "巴威", "dgpa pid 13035/13036; data.taipei",
                        "Saturday (non-workday). TPE: 停止上班上課; NTPC: 已達停止上班及上課標準"),
    date(2026, 10, 23): (1, 1, "薔琵", "dgpa pid 13129; data.taipei", "night-before (10/22) snapshot lists no TPE/NTPC row"),
    date(2026, 10, 24): (1, 1, "薔琵", "dgpa pid 13130; data.taipei",
                         "Saturday (non-workday). TPE & NTPC: 已達停止上班及上課標準"),
}
# Partial (district / individual school) closures only -> typhoon_off stays 0, documented in note.
PARTIAL_OFF = {
    date(2024, 1, 23): "TPE partial: 湖田實驗國小停班停課; 陽明山國小停課 (cause not stated in snapshot) per DGPA pid 11780",
    date(2024, 1, 24): "TPE partial: 陽明山國小停課 per DGPA pid 11781",
    date(2024, 4, 3): "0403花蓮地震: TPE citywide normal; a few schools 停課 (data.taipei)",
    date(2024, 10, 4): "NTPC partial: 瑞芳區停班停課, 崁腳國小停課 (山陀兒) per DGPA pid 12148",
    date(2024, 10, 5): "NTPC partial: 萬里/金山/石門/三芝 已達停班停課標準 (Sat) per DGPA pid 12149",
    date(2024, 10, 25): "1023豪雨: TPE partial (湖田里, 陽明山國小等) per DGPA pid 12164",
    date(2024, 11, 1): "康芮: TPE partial (立人國際小學部); NTPC partial (烏來區, 平溪4校) per DGPA pid 12173",
    date(2025, 7, 6): "丹娜絲: TPE & NTPC 未達停班停課標準 (Sun) per DGPA pid 12593",
    date(2025, 8, 13): "楊柳: NTPC partial (瑞芳區鼻頭國小 12:00起) per DGPA pid 12646",
    date(2025, 10, 21): "1020豪雨: TPE partial (山區5校); NTPC partial (烏來全區中小學, 屈尺/直潭國小) per DGPA pid 12714",
    date(2025, 10, 22): "1020豪雨: TPE partial (山區學校) per DGPA pid 12716; NTPC dataset lists 新店/烏來 schools",
    date(2025, 10, 23): "1020豪雨: TPE partial (陽明山國小) per DGPA pid 12717",
    date(2025, 11, 11): "鳳凰: TPE partial (士林/北投山區12里); NTPC partial (瑞芳/石碇/坪林/平溪/雙溪/貢寮/烏來) per DGPA pid 12740",
    date(2026, 7, 12): "巴威: TPE 照常; NTPC 未達標準 (Sun) per DGPA pid 13037",
}


def cross_check_taipei():
    txt = decode(fetch(*TPE_OFF_CSV))
    msgs = []
    for line in txt.splitlines()[1:]:
        p = line.split(",")
        if len(p) < 5 or not p[0].strip().isdigit():
            continue
        try:
            d = date(int(p[0]) + 1911, int(p[1]), int(p[2]))
        except ValueError:
            continue
        if not (START <= d <= END):
            continue
        status = ",".join(p[4:])
        full = ("停止上班及上課" in status and "照常" not in status and "未達" not in status) or "已達停止上班及上課標準" in status
        ours = TYPHOON_OFF.get(d, (0,))[0]
        if full != bool(ours):
            msgs.append(f"MISMATCH {d}: taipei csv={status!r} ours={ours}")
    return msgs


# ---------------------------------------------------------------- 3. CWA typhoon warnings
def load_cwa_warnings() -> pd.DataFrame:
    path = os.path.join(RAW, "cwa_warning_typhoon_list.json")
    if not os.path.exists(path):
        s = requests.Session(); s.headers.update(UA)
        rows = []
        for y in (2024, 2025, 2026):
            r = s.post(CWA_LIST, data={"year": y}, timeout=60, headers={"X-Requested-With": "XMLHttpRequest"})
            rows += json.loads(r.content.decode("utf-8-sig"))
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
    lst = json.load(open(path, encoding="utf-8"))
    recs = []
    for t in lst:
        h = decode(fetch(os.path.join("cwa_detail", t["id"] + ".html"), CWA_DETAIL.format(t["id"])))
        cells = re.findall(r"<td>\s*((?:(?:海上|陸上) \d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?:<br>)?\s*)+)</td>", h)
        times = {}
        for kind, cell in zip(("issue", "lift"), cells[:2]):
            for lab, ts in re.findall(r"(海上|陸上) (\d{4}-\d\d-\d\d \d\d:\d\d)", cell):
                times[("sea" if lab == "海上" else "land") + "_" + kind] = ts
        recs.append({
            "typhoon_name": t["cht_name"],
            "sea_issue": times.get("sea_issue", t["sea_start_datetime"][:16]),
            "sea_lift": times.get("sea_lift", t["sea_end_datetime"][:16]),
            "land_issue": times.get("land_issue", ""),
            "land_lift": times.get("land_lift", ""),
            "typhoon_id": t["id"],
            "eng_name": t["eng_name"],
        })
    return pd.DataFrame(recs).sort_values("sea_issue").reset_index(drop=True)


# ---------------------------------------------------------------- 4. lunar customs
def lunar_customs() -> dict:
    out = {}
    for ly in range(2023, 2027):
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
    # 清明 (solar term) dates taken from DGPA office calendar remarks
    out.setdefault(date(2024, 4, 4), []).append("清明")
    out.setdefault(date(2025, 4, 4), []).append("清明")
    out.setdefault(date(2026, 4, 5), []).append("清明")
    return out


# ---------------------------------------------------------------- 5. school vacations (K-12, MOE)
# (start, end, verified, note)
SCHOOL_VAC = [
    (date(2024, 1, 20), date(2024, 2, 15), 0, "112學年寒假: start approx (1/20 Sat), 2nd semester opened 2/16 per news/school notices"),
    (date(2024, 7, 1), date(2024, 8, 29), 1, "113暑假: 113學年 opened 2024-08-30"),
    (date(2025, 1, 21), date(2025, 2, 10), 1, "113學年寒假 1/21-2/10"),
    (date(2025, 7, 1), date(2025, 8, 31), 1, "114暑假: 114學年 opened 2025-09-01"),
    (date(2026, 1, 24), date(2026, 2, 22), 1, "114學年寒假 1/24-2/22 (1/21-23 補課)"),
    (date(2026, 7, 1), date(2026, 8, 30), 1, "115暑假: 115學年 opened 2026-08-31"),
]

# ---------------------------------------------------------------- 6. other events
EVENTS = {
    date(2024, 1, 13): ("第16任總統副總統及第11屆立法委員選舉", 1),
    date(2025, 7, 26): ("第一波立委罷免投票 (726大罷免)", 1),
    date(2025, 8, 23): ("第二波立委罷免投票+全國性公投 (核三)", 1),
    date(2024, 12, 31): ("跨年夜", 1),
    date(2025, 12, 31): ("跨年夜", 1),
    date(2024, 5, 1): ("勞動節 (勞工放假; 公務機關照常上班)", 1),
    date(2025, 5, 1): ("勞動節 (勞工放假; 公務機關照常上班)", 1),
}


def main():
    os.makedirs(OUT, exist_ok=True)
    cal = load_office_calendar()
    warn = load_cwa_warnings()
    customs = lunar_customs()

    days = pd.date_range(START, END, freq="D").date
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

    # consecutive non-workday blocks (by office calendar; data range edges are extended using DGPA data)
    off = (df["is_workday"] == 0).to_numpy()
    blen = [0] * len(df); bpos = [0] * len(df)
    i = 0
    while i < len(df):
        if off[i]:
            j = i
            while j + 1 < len(df) and off[j + 1]:
                j += 1
            # extend across the range edges using the office calendar
            # (dates outside the loaded calendars, e.g. 2023-12-30/31, fall back to weekend rule)
            def is_off(k):
                return cal.loc[k, "off"] != 0 if k in cal.index else k.weekday() >= 5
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
    df["is_makeup_workday"] = df["is_makeup_workday"].astype(int)

    df.to_csv(os.path.join(OUT, "calendar_daily.csv"), index=False, encoding="utf-8-sig")
    warn.to_csv(os.path.join(OUT, "typhoon_warnings.csv"), index=False, encoding="utf-8-sig")

    for m in cross_check_taipei():
        print(m)
    print("rows", len(df), "makeup", int(df.is_makeup_workday.sum()),
          "holidays", int(df.is_holiday.sum()), "typhoon_off_tpe days", int((df.typhoon_off_tpe > 0).sum()),
          "unverified", int((df.verified == 0).sum()))


if __name__ == "__main__":
    main()
