# Typhoon history (day-offs 2017–2019 & 2023; CWA attributes 2017–2019 & 2023–2026)

Built by `src/build_typhoon_history.py` (re-runnable; uses cached files in `raw/`, downloads only what is missing). Same sources/approach as `data/external/calendar/` (`src/build_calendar.py`). All CSVs UTF-8 with BOM.

## Files
| file | content |
|---|---|
| `dayoff_2017_2023.csv` | 7 dates with a citywide typhoon 停止上班上課 in 臺北市 and/or 新北市 (2017-01..2019-12, 2023-01..2023-12) |
| `typhoons.csv` | all 31 CWA-warned typhoons of 2017, 2018, 2019, 2023, 2024, 2025, 2026 |
| `raw/dgpa_index.json` | full DGPA archive index (503 entries, 2001–2026; pid + title) |
| `raw/dgpa_nds/<pid>.html`, `<pid>_<k>.html` | DGPA entry pages + attached nationwide snapshot (nds.html) for all 96 archived days of 2017–2019, 2023 |
| `raw/dgpa_snapshots_2017_2023.csv` | extracted 臺北市 / 新北市 cell text of every snapshot (audit trail) |
| `raw/cwa_warning_typhoon_list.json`, `raw/cwa_detail/<id>.html` | CWA 颱風資料庫 list + detail pages |

## Day-offs found (citywide only)
| date | TPE | NTPC | part | typhoon | announced |
|---|---|---|---|---|---|
| 2017-07-29 Sat | 0.5 | 0.5 | evening | 尼莎 NESAT | unknown (same day) |
| 2017-07-30 Sun | 1 | 1 | | 尼莎 NESAT (海棠 also warned) | prev_evening (secondary source) |
| 2018-07-10 Tue | 0.5 | 0.5 | afternoon (from 16:00) | 瑪莉亞 MARIA | unknown (probably same morning) |
| 2018-07-11 Wed | 0 | 1 | | 瑪莉亞 MARIA | prev_evening (NTPC 7/10 21:00, CNA) |
| 2019-08-09 Fri | 1 | 1 | | 利奇馬 LEKIMA | prev_evening (DGPA 8/8 snapshot) |
| 2019-09-30 Mon | 1 | 1 | | 米塔 MITAG | unknown (no 9/29 snapshot archived) |
| 2023-08-03 Thu | 1 | 1 | | 卡努 KHANUN | prev_evening (DGPA 8/2 snapshot) |

Coding as in `calendar/`: 1 = citywide full day (incl. 已達停止上班及上課標準 on a weekend), 0.5 = citywide part day, school/district closures = 0. Weekend rows (2017-07-29/30) are non-workdays; their ridership effect differs from a workday closure.

Checked and confirmed **no** citywide TPE/NTPC closure: 海棠 7/31/2017, 天鴿 8/22/2017, 泰利/谷超 2017, 山竹 2018, 丹娜絲 2019 (7/18 照常), 白鹿 2019 (未達), 瑪娃, 杜蘇芮 (尚未列入警戒區), 蘇拉, 海葵 (9/2–9/3 尚未列入警戒區), 小犬 2023. 2017-06-02 heavy rain (non-typhoon): NTPC partial districts only.

## Sources
1. 行政院人事行政總處 歷次天然災害停止上班上課訊息 — https://www.dgpa.gov.tw/informationlist?uid=374 ; entry `https://www.dgpa.gov.tw/information?uid=374&pid=<pid>` (one end-of-day nationwide snapshot per archived day, with 更新時間). pids per row in `source_url`.
2. Cross-check: 臺北市歷次天然災害停止上班上課訊息 (data.taipei, `data/external/calendar/raw/taipei_typhoon_off.csv`) — 0 mismatches with `off_tpe` for 2017–2019, 2023.
3. Announcement timing (news, only where DGPA snapshots don't show it): CNA https://www.cna.com.tw/news/firstnews/201807100400.aspx (NTPC 7/10/2018 21:00); TVBS https://news.tvbs.com.tw/life/952181 (TPE to decide 7/10 afternoon off before 10:00); techbang https://www.techbang.com/posts/52852 (7/30/2017 suspension in 7/29-midnight update); TVBS https://news.tvbs.com.tw/life/953266 (MRT surge 16:00–17:00 on 7/10/2018).
4. 中央氣象署 颱風資料庫 — list `https://rdc28.cwa.gov.tw/TDB/public/warning_typhoon_list/` (POST get_warning_typhoon, year) and `https://rdc28.cwa.gov.tw/TDB/public/typhoon_detail?typhoon_id=<id>`.

## typhoons.csv columns
- `sea_issue/sea_lift/land_issue/land_lift`: CWA detail page (local time). Empty land_* = sea warning only.
- `intensity_class`, `max_wind_ms` (近中心最大風速, m/s), `min_pressure_hpa`: CWA summary values; per the CWA page note 「資料範圍取自警報發布至警報解除」 they are maxima/minima **during the warning period** (a proxy for "near Taiwan"), i.e. post-event best-track values, not the forecast available the day before. Forecast-time values are not archived here.
- `path_class`: CWA 侵臺路徑分類 (1–9 or 特殊); empty when CWA gives none (not classified as 侵臺: all sea-only warnings plus 天鴿, 丹娜絲 2019, 蘇拉, 天兔). 卡努 2023 = 特殊.
- `landfall_taiwan`: 1 if 登陸地段 names a place; 0 if 無登陸 or no land warning; 0 with `verified=0` when the land-warned typhoon shows `---` (天鴿, 杜蘇芮, 卡努, 蘇拉, 天兔, 樺加沙, 巴威, 薔琵) — CWA does not say 無登陸 explicitly there.
- `had_tpe_dayoff`: 1 for 尼莎 (weekend only), 瑪莉亞 (half day), 利奇馬, 米塔, 卡努, 凱米, 山陀兒, 康芮, 巴威, 薔琵 (2024–2026 from `calendar/README.md`).

## Gaps / unverified
- Announcement time unknown for 2017-07-29 (evening closure announced same day), 2018-07-10 (16:00 closure; same-morning per rule/plan but exact time not found), 2019-09-30 (DGPA archive has no 9/29 snapshot; news only says joint 北北基 decision).
- 2017-07-30 `prev_evening` rests on a secondary source (techbang) plus the DGPA 7/29 18:31 snapshot not yet listing it.
- Landfall for the 8 `---` typhoons above (verified=0).
- DGPA archives only days with activity; days without an entry are assumed to have no closure (consistent with data.taipei for TPE). No NTPC open data exists for these years, so NTPC rests on DGPA snapshots alone.
- 2020–2022 intentionally skipped.
