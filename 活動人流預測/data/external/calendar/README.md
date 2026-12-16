# Daily event calendar (2024-01-01 .. 2026-10-31)

Built by `src/build_calendar.py` (re-runnable; uses the cached snapshots in `raw/`, downloads any that are missing).

## Files
| file | content |
|---|---|
| `calendar_daily.csv` | one row per date (1035 rows), UTF-8 with BOM |
| `typhoon_warnings.csv` | CWA typhoon sea/land warning issue & lift times (local time, TST), 14 typhoons |
| `raw/` | source snapshots: DGPA office calendars, DGPA 停班停課 archive pages (`dgpa_nds/`), Taipei open-data CSV, CWA typhoon DB JSON/HTML (`cwa_detail/`) |

## Columns (`calendar_daily.csv`)
- `is_workday`: 1 if 是否放假 = 0 in the DGPA 辦公日曆表 (so make-up Saturdays are 1). Typhoon days do **not** change it.
- `is_holiday`: non-workday that carries a DGPA remark (national holiday, 補假, 調整放假, 小年夜...). Ordinary weekends = 0.
- `holiday_name`: DGPA remark (empty for 補行上班).
- `is_makeup_workday`: workday falling on Sat/Sun (補行上班). Only 2 in window: 2024-02-17, 2025-02-08 (2026 calendar has none).
- `holiday_block_len` / `holiday_block_pos`: run of consecutive `is_workday==0` days by office calendar (typhoon days not included); blocks touching the window edges are extended using the calendar (2023-12-30/31 by weekend rule).
- `typhoon_off_tpe` / `typhoon_off_ntpc`: 1 = citywide 停止上班上課 (or 已達停止上班及上課標準 on a Saturday), 0.5 = citywide half day (none occurred), 0 otherwise. District- or school-level partial closures stay 0 and are described in `note`.
- `typhoon_name`: active CWA-warned typhoon (any warning in effect that day) or the typhoon causing the day-off.
- `sea_warning` / `land_warning`: 1 if a CWA sea/land typhoon warning was in effect at any time that day.
- `custom_name`: lunar customs via `lunardate` (除夕, 春節初一..初五, 元宵, 端午, 七夕, 中元, 中秋, 重陽) + 清明 (date from DGPA calendar).
- `school_vacation`: K-12 (高級中等以下學校) winter/summer vacation; universities differ and are not modelled.
- `event_name`: elections/recalls, 跨年夜, 勞動節 (2024/2025 private-sector holiday only; became a government holiday in 2026 and appears as a holiday then).
- `verified` / `note`: 0 where a value relies on an approximation (see below).

## Sources
1. 行政院人事行政總處 中華民國政府行政機關辦公日曆表 — https://data.gov.tw/dataset/14718
   - 113年: https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202407/777152e9-fdd1-4a61-876c-2733e7692538.csv&nfix=&name=113.csv
   - 114年 (1141020更新, includes 2025 紀念日及節日實施條例 additions: 教師節 9/28 + 9/29 補假, 光復節 10/25 + 10/24 補假, 行憲紀念日 12/25): https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202510/b84cb88a-803c-4621-a843-d637b2775615.csv&nfix=&name=114.csv
   - 115年 (file dated 2025-06; already includes 勞動節, 教師節, 光復節, 行憲紀念日 and no 補班): https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202506/a52331bd-a189-466b-b0f0-cae3062bbf74.csv&nfix=&name=115.csv
2. 人事行政總處 歷次天然災害停止上班上課訊息 (archived nationwide snapshot per day) — https://www.dgpa.gov.tw/informationlist?uid=374 ; each entry `https://www.dgpa.gov.tw/information?uid=374&pid=<pid>`; all 162 snapshots 2024-01..2026-10 saved in `raw/dgpa_nds/` (pid noted per row).
   - Cross-check: 臺北市歷次天然災害停止上班上課訊息 https://data.gov.tw/dataset/132177 (CSV in `raw/taipei_typhoon_off.csv`) — 0 mismatches with our TPE column.
   - 新北市政府114年度天然災害停止上班上課訊息 https://data.gov.tw/dataset/125628 (only 2025 published; consistent: partial closures only on 10/22 and 11/11).
3. 中央氣象署 颱風資料庫 有發警報颱風列表 — https://rdc28.cwa.gov.tw/TDB/public/warning_typhoon_list/ (POST `get_warning_typhoon`, year=2024/2025/2026) and detail pages `https://rdc28.cwa.gov.tw/TDB/public/typhoon_detail?typhoon_id=<id>` for land-warning issue/lift times.
4. `lunardate` (Python) for lunar dates.
5. School vacations: 教育部 高級中等以下學校學年學期假期辦法 (https://edu.law.moe.gov.tw/LawContent.aspx?id=FL008424) plus news reports of each year's calendar (e.g. https://www.taiwannews.com.tw/zh/news/6141142, https://www.nownews.com/news/6506543, https://udn.com/news/story/6885/7404038, https://news.tvbs.com.tw/life/4011852).
6. Elections: 中選會 (2024-01-13 總統/立委選舉; 2025-07-26 and 2025-08-23 罷免投票, 8/23 combined with 核三公投), e.g. https://www.cna.com.tw/news/aipl/202506205004.aspx.

## Typhoon day-offs (citywide)
| date | TPE | NTPC | typhoon | DGPA pid |
|---|---|---|---|---|
| 2024-07-24 Wed | 1 | 1 | 凱米 | 11987/11988 |
| 2024-07-25 Thu | 1 | 1 | 凱米 | 11988/11989 |
| 2024-10-02 Wed | 1 | 1 | 山陀兒 | 12145/12146 |
| 2024-10-03 Thu | 1 | 1 | 山陀兒 | 12146/12147 |
| 2024-10-31 Thu | 1 | 1 | 康芮 | 12170/12171 |
| 2026-07-10 Fri | 1 | 1 | 巴威 | 13035 |
| 2026-07-11 Sat | 1 | 1 | 巴威 | 13036 (TPE 停止上班上課; NTPC 已達標準) |
| 2026-10-23 Fri | 1 | 1 | 薔琵 | 13129 |
| 2026-10-24 Sat | 1 | 1 | 薔琵 | 13130 (both 已達標準) |

No citywide closures in 2025 (丹娜絲, 楊柳, 樺加沙, 鳳凰 only partial/none). No citywide half-day closures in the window.

## Verified vs approximated
- Verified from official files: office calendar, 補班, typhoon day-offs (DGPA snapshots + Taipei open data), CWA warning times, election dates.
- Lunar customs: computed (deterministic), 清明 from DGPA remarks.
- Approximated (`verified=0`): 2024 winter vacation 2024-01-20..2024-02-15 (start date assumed; 2nd semester start 2/16 from news). Other school-vacation ranges come from news reports of MOE calendars, not the MOE notice itself; universities are not covered.
- Not available: night-before DGPA snapshot for 2026-07-10 (7/9) is not archived; the 10/22 snapshot had no TPE/NTPC line. Same-day snapshots confirm both.
- NTPC open data exists only for 2025; NTPC 2024/2026 status rests on the DGPA snapshots alone.
