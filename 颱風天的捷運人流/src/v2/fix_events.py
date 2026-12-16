"""Manual corrections to the venue event files (idempotent). Logged in data/external/events/CORRECTIONS.md.

1. 五月天 #5525+2 at the Taipei Dome: the 2026-07-10 and 07-11 shows were postponed because of Typhoon 巴威
   (Taipei day-off): 07-10 -> 07-13 19:00, 07-11 -> 07-12 12:00 (07-12 became a two-show day).
   Sources: newtalk.tw/news/view/2026-07-09/1046119, news.tvbs.com.tw/entertainment/3251913, 3257001,
   nownews.com/news/6703664
"""
from pathlib import Path
import pandas as pd

F = Path(__file__).resolve().parents[2] / "data" / "external" / "events" / "taipei_dome.csv"
e = pd.read_csv(F)
name = "五月天 Mayday #5525+2 回到那一天 (重回大巨蛋版)"
src = "https://newtalk.tw/news/view/2026-07-09/1046119"
e = e[~((e.date.isin(["2026-07-10", "2026-07-11"])) & (e.event_name == name))]
add = []
if not ((e.date == "2026-07-13") & (e.event_name == name)).any():
    add.append({"date": "2026-07-13", "venue": "taipei_dome", "station": "國父紀念館", "event_type": "concert",
                "event_name": name, "start_time": "19:00", "est_attendance": 40000, "source_url": src, "verified": 1,
                "note": "postponed from 2026-07-10 (Typhoon 巴威 day-off)"})
second = name + "（7/11 延期場 12:00）"
if not ((e.date == "2026-07-12") & (e.event_name == second)).any():
    add.append({"date": "2026-07-12", "venue": "taipei_dome", "station": "國父紀念館", "event_type": "concert",
                "event_name": second, "start_time": "12:00", "est_attendance": 40000, "source_url": src, "verified": 1,
                "note": "postponed from 2026-07-11 (Typhoon 巴威 day-off); 07-12 had two shows"})
e = pd.concat([e, pd.DataFrame(add)], ignore_index=True).sort_values(["date", "event_name"])
e.to_csv(F, index=False, encoding="utf-8")
print(e[e.date.between("2026-07-08", "2026-07-14")][["date", "event_name", "start_time", "note"]].to_string(index=False))
