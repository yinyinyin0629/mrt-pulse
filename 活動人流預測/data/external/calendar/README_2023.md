# Daily event calendar 2023 (2023-01-01 .. 2023-12-31)

Built by `src/build_calendar_2023.py`, a copy of the `src/build_calendar.py` logic restricted to 2023. `calendar_daily_2023.csv` has 365 rows, UTF-8 with BOM, and **exactly the same columns, order and coding** as `calendar_daily.csv` (the script asserts the header matches). Column definitions are in `README.md`.

The script writes only `calendar_daily_2023.csv`. It downloads the DGPA 111/112 calendars into memory without caching them, reads `raw/dgpa_113.csv` from the cache, and reads the typhoon inputs from `data/external/typhoon_history/` without changing them.

## Sources
1. 行政院人事行政總處 中華民國政府行政機關辦公日曆表 (https://data.gov.tw/dataset/14718)
   - 112年: https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202407/dd89fe8c-25f5-4035-a31e-7c14b44a74d7.csv&nfix=&name=112.csv
   - 111年 (used only for the 2022-12-31 block edge): https://www.dgpa.gov.tw/FileConversion?filename=dgpa/files/202407/cbe02c09-d3ce-4912-ace4-69b7129efa9f.csv&nfix=&name=111.csv
   - 113年 (used only for the 2024-01-01 block edge): the cached `raw/dgpa_113.csv`.
2. Typhoon day-offs: `data/external/typhoon_history/dayoff_2017_2023.csv`, built from the DGPA 歷次天然災害停止上班上課訊息 snapshots (https://www.dgpa.gov.tw/informationlist?uid=374). Cross-checked against the data.taipei 臺北市 CSV (`raw/taipei_typhoon_off.csv`). Its only 2023 rows are 8/3 (停止上班及上課) and 8/4 (照常).
3. CWA typhoon warnings: `data/external/typhoon_history/typhoons.csv`. Source: the CWA 颱風資料庫 (https://rdc28.cwa.gov.tw/TDB/).
4. `lunardate` for lunar customs. 清明 comes from the DGPA remark 民族掃墓節 (2023-04-05).
5. School vacations (K-12):
   - 111學年寒假 2023-01-20..02-12, with school opening on 2/13. Source: notices from 臺北市 schools, e.g. 明道國小 https://www.mdps.tp.edu.tw/uploads/1673853014933H80u2LMR.pdf and 明倫高中 https://www.mlsh.tp.edu.tw/uploads/16740153587418pm76vsv.pdf.
   - 112暑假 2023-07-01..08-29, with 112學年 opening on 8/30. Sources: 士林國小 https://www.slps.tp.edu.tw/uploads/1688117359395EItIZlYa.pdf and CNA https://www.cna.com.tw/news/aloc/202308280129.aspx.
   - Like the 2024–2026 ranges, these come from school and news documents, not the MOE notice itself.
6. Events:
   - 勞動節 2023-05-01: private-sector holiday only; government offices were open.
   - 跨年夜 2023-12-31.
   - There were no national elections or referendums in 2023. The 2022-11-26 local election and the 2024-01-13 general election fall outside the year.

## 補行上班 (make-up workdays): 6
All six are Saturdays: 2023-01-07, 2023-02-04, 2023-02-18, 2023-03-25, 2023-06-17 and 2023-09-23.

## Holidays (`is_holiday=1`, 20 days)
| block | dates | holiday_name | block len |
|---|---|---|---|
| 元旦 | 01-01 Sun, 01-02 Mon | 開國紀念日, 補假 | 3 (starts Sat 2022-12-31) |
| 春節 | 01-20..01-27 | 小年夜, 農曆除夕, 春節×3, 補假×2, 調整放假 | 10 (01-20..01-29) |
| 228 | 02-27 Mon, 02-28 Tue | 調整放假, 和平紀念日 | 4 |
| 兒童節/清明 | 04-03 Mon, 04-04 Tue, 04-05 Wed | 調整放假, 兒童節, 民族掃墓節 | 5 |
| 端午 | 06-22 Thu, 06-23 Fri | 端午節, 調整放假 | 4 |
| 中秋 | 09-29 Fri | 中秋節 | 3 |
| 國慶 | 10-09 Mon, 10-10 Tue | 調整放假, 國慶日 | 4 |

Year-end block: 2023-12-30 and 12-31 (weekend) continue into 2024-01-01, so `holiday_block_len` is 3 and positions are 1 and 2. This is consistent with `calendar_daily.csv`, where 2024-01-01 is len 3, pos 3.

## Typhoons
- **Citywide day-off:** 2023-08-03 (Thu), 卡努 KHANUN, TPE=1 and NTPC=1. It was announced on the evening of 8/2 (DGPA pid 11468; 8/3 confirmed by pid 11469; data.taipei agrees).
- **Verified no other 2023 TPE/NTPC closure:** all 36 archived DGPA snapshots of 2023 were checked (pids 11391..11594, 4/20..10/6). The TPE/NTPC rows say only 尚未列入警戒區, 照常 or are empty, so there was no citywide, district or school closure. data.taipei lists only 8/3 (off) and 8/4 (照常).
- **CWA warnings (sea / land days):**

| typhoon | sea warning | land warning |
|---|---|---|
| 瑪娃 | 05-29..05-31 | none |
| 杜蘇芮 | 07-24..07-28 | 07-25..07-28 |
| 卡努 | 08-01..08-04 | 08-02..08-04 |
| 蘇拉 | 08-28..08-31 | 08-29..08-30 |
| 海葵 | 09-01..09-05 | 09-02..09-05 |
| 小犬 | 10-02..10-06 | 10-03..10-06 |

## Unverified items
None: all rows have `verified=1`. Caveats:
- School vacation dates come from individual 臺北市 school notices and news, not the MOE notice. Universities are not modelled.
- NTPC has no open data for 2023, so the NTPC status rests on the DGPA snapshots alone.
- DGPA archives only days with activity. Days without an entry are assumed to have had no closure.
