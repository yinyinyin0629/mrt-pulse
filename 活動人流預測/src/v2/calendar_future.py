"""Calendar for the days after the data end (2026-11-01 .. 2027-12-31), in the columns of calendar_daily.csv.

2026-11 .. 12: the DGPA office calendar 115 (data/external/calendar/raw/dgpa_115.csv, official, already on disk).
2027 (ESTIMATED, the DGPA 116 calendar is not on disk and nothing is downloaded): the holidays of the
紀念日及節日實施條例 as applied in 2026 —
  fixed dates 1/1, 2/28, 4/4 兒童節, 5/1, 9/28, 10/10, 10/25, 12/25; 清明 4/5 (2027); lunar 小年夜 .. 初三,
  端午, 中秋 (2027 dates below, from the lunar calendar);
  a holiday on Saturday is made up on the Friday before, on Sunday on the next working day (2026: 2/28 Sat -> 2/27,
  4/4 Sat -> 4/3, 4/5 Sun -> 4/6, 10/10 Sat -> 10/9, 10/25 Sun -> 10/26); 小年夜 .. 初三 days on a weekend are made
  up after 初三 (2026: 小年夜 on Sunday -> 2/20).
School vacation (K-12) 2027 estimated: winter 1/23 .. 2/14, summer 7/1 .. 8/29 (2023-2026 pattern).
Lunar customs (元宵, 七夕, 中元, 中秋, 重陽 ...) for 2027 are written out below.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "external" / "calendar" / "raw" / "dgpa_115.csv"

LUNAR_2027 = {   # Gregorian dates of the 2027 lunar days (農曆 丁未年)
    "2027-02-05": "除夕", "2027-02-06": "春節初一", "2027-02-07": "春節初二",
    "2027-02-08": "春節初三", "2027-02-09": "春節初四", "2027-02-10": "春節初五", "2027-02-20": "元宵",
    "2027-06-09": "端午", "2027-08-08": "七夕", "2027-08-16": "中元", "2027-09-15": "中秋", "2027-10-08": "重陽",
    "2027-04-05": "清明",
}
# 2026-11/12 lunar customs (from the same source as calendar_daily.csv: none between 11/1 and 12/31 except 冬至, not used)
LUNAR_2026_END = {}


def year_2027():
    days = pd.date_range("2027-01-01", "2027-12-31")
    off, name = {}, {}
    def hol(d, n):
        off[d] = True
        name[d] = n
    fixed = {"01-01": "開國紀念日", "02-28": "和平紀念日", "04-04": "兒童節", "04-05": "清明節", "05-01": "勞動節",
             "09-28": "孔子誕辰紀念日/教師節", "10-10": "國慶日", "10-25": "臺灣光復暨金門古寧頭大捷紀念日",
             "12-25": "行憲紀念日", "06-09": "端午節", "09-15": "中秋節"}
    for md, n in fixed.items():
        hol(pd.Timestamp(f"2027-{md}"), n)
    cny = {"2027-02-04": "小年夜", "2027-02-05": "農曆除夕", "2027-02-06": "春節", "2027-02-07": "春節", "2027-02-08": "春節"}
    for d, n in cny.items():
        hol(pd.Timestamp(d), n)
    is_we = lambda d: d.weekday() >= 5
    work = lambda d: not is_we(d) and not off.get(d, False)
    # make-up days: CNY weekend days -> working days right after 初三
    cny_we = [pd.Timestamp(d) for d in cny if is_we(pd.Timestamp(d))]
    d = pd.Timestamp("2027-02-09")
    for _ in cny_we:
        while not work(d):
            d += pd.Timedelta(days=1)
        hol(d, "補假")
    # other holidays: Saturday -> Friday before, Sunday -> next working day
    for md in fixed:
        h = pd.Timestamp(f"2027-{md}")
        if h.weekday() == 5:
            f = h - pd.Timedelta(days=1)
            if work(f):
                hol(f, "補假")
        elif h.weekday() == 6:
            n = h + pd.Timedelta(days=1)
            while not work(n):
                n += pd.Timedelta(days=1)
            hol(n, "補假")
    rows = []
    for d in days:
        o = off.get(d, False) or is_we(d)
        rows.append({"date": d, "is_workday": int(not o), "holiday_name": name.get(d, ""),
                     "custom_name": LUNAR_2027.get(d.strftime("%Y-%m-%d"), ""),
                     "school_vacation": int(pd.Timestamp("2027-01-23") <= d <= pd.Timestamp("2027-02-14")
                                            or pd.Timestamp("2027-07-01") <= d <= pd.Timestamp("2027-08-29")),
                     "estimated": 1})
    return pd.DataFrame(rows)


def end_2026():
    d = pd.read_csv(RAW, encoding="utf-8-sig", dtype=str)
    d.columns = ["d", "wd", "off", "remark"]
    d["date"] = pd.to_datetime(d.d, format="%Y%m%d")
    d = d[(d.date >= "2026-11-01") & (d.date <= "2026-12-31")]
    return pd.DataFrame({"date": d.date.values, "is_workday": (d.off != "2").astype(int).values,
                         "holiday_name": d.remark.fillna("").values, "custom_name": "",
                         "school_vacation": 0, "estimated": 0})


def future_calendar():
    """2026-11-01 .. 2027-12-31 in calendar_daily.csv columns (+ estimated flag); no typhoon, no warning"""
    c = pd.concat([end_2026(), year_2027()], ignore_index=True)
    c["is_makeup_workday"] = ((c.is_workday == 1) & (c.date.dt.dayofweek >= 5)).astype(int)
    for col in ("typhoon_off_tpe", "typhoon_off_ntpc", "sea_warning", "land_warning"):
        c[col] = 0
    return c


if __name__ == "__main__":
    c = future_calendar()
    x = c[(c.is_workday == 0) & (c.date.dt.dayofweek < 5) | (c.holiday_name != "")]
    print(x[["date", "holiday_name", "is_workday", "custom_name", "estimated"]].to_string(index=False))
