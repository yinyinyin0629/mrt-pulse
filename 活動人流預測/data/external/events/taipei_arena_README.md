# Taipei Arena (臺北小巨蛋) event calendar, 2024-01-01 to 2026-10-31

File: `taipei_arena.csv` (UTF-8 with BOM). One row per event per date. A multi-night run has one row per night. A day with several sessions (matinee + evening, or sports sessions) is still one row: `start_time` holds the earliest session and `note` lists every session.
Nearest MRT station: 台北小巨蛋 (Songshan-Xindian line, G16).

## Columns
| column | meaning |
|---|---|
| date | YYYY-MM-DD (the event day; load-in and rehearsal days are not included) |
| venue | always `taipei_arena` |
| station | always `台北小巨蛋` |
| event_type | `concert` / `sports` / `other` |
| event_name | official programme title from arena.taipei |
| start_time | HH:MM, the earliest show or session start that day, from the official programme page (blank if not published) |
| est_attendance | Filled only where a source gives a number. Only 3 rows have one: the official dancesport pages give a projected audience figure. |
| source_url | official arena.taipei programme page |
| verified | 1 = date taken from the venue operator's own programme archive. All rows are 1. |
| note | sub-type (ice show, award ceremony, non-public, etc.), sessions, make-up shows |

## Sources
1. **Official archive (primary, all rows):** 臺北小巨蛋 › 展演活動資訊 › 節目資訊 › 歷年節目查詢. The list is at
   https://www.arena.taipei/News.aspx?n=4A7BFF61FA074F0F&sms=F9A95D3F5A5C2C68 and has 866 programmes back to the 2000s.
   Each title starts with the official date list. Each detail page (`News_Content.aspx?...`) has a `活動日期/時間` block with per-date start times, doors and expected end times. Dates come from the titles. Start times come from the detail pages. Several detail pages have year typos (2025 written where 2026 is meant, and similar), so times were matched by month/day only.
2. Cross-checks: Chinese Wikipedia 臺北小巨蛋, plus news listings (TVBS, Tatler Asia 2024 concert list) for 2024 concerts such as 陳曉東, 麋先生, (G)I-DLE and 王心凌. They contained nothing that the official archive lacked. A news search on Fubon Braves home games showed only the April 2026 P.League+ games at the arena, which the archive already lists. The Braves' regular home court is 和平籃球館.

## Coverage
Rows (event-days) by year × event_type:

| year | concert | sports | other | total |
|---|---|---|---|---|
| 2024 | 58 | 19 | 9 | 86 |
| 2025 | 86 | 25 | 13 | 124 |
| 2026 (to 10-31) | 59 | 21 | 8 | 88 |
| **total** | 203 | 65 | 30 | **298** |

Distinct programmes, by start year: 2024: 47, 2025: 49, 2026: 49 (145 in total).

Classification:
- **sports:** UBA/HBL basketball finals, P.League+ (Braves, 2026-04-11/12), BWF Taipei Open badminton, the ISU World Junior Figure Skating Championships 2024, dancesport (舞王, CTC, 國標舞亞巡賽), the tai chi world cup, indoor tug-of-war worlds 2026, World Masters Games 2025 (judo and dancesport) and 拳上 boxing.
- **other:** ice shows (Disney on Ice, the US ice circus), circus, Feet of Flames, the Golden Melody and hito award ceremonies, stand-up comedy, Fo Guang Shan ceremonies, a mass meditation, the national school-games opening, school anniversaries and a corporate party. The last three are flagged non-public in `note`.
- **concert:** everything else, including symphonic or anime concerts, 紅白藝能大賞 and KKBOX 風雲榜.

## Cancelled or postponed dates (excluded from the CSV)
- 2024-06-07, 06-08, 06-09: 張學友 60+ (cancelled)
- 2024-10-31: 劉德華. Postponed by typhoon to a 12:00 make-up show on 2024-11-02, which is included and noted.
- 2025-08-08 and 2025-08-09: 江蕙. Postponed by typhoon to 2025-08-17 and 2025-08-24 at 18:00, which are included.
- 2026-07-11: 2026 KOREA HOT TAIPEI (cancelled, typhoon)
- 2026-10-24: MUSIC EXPO LIVE 2026, day 1 (cancelled, typhoon day off). 10-25 went ahead.

These dates can be useful as "announced but cancelled" negatives, and they coincide with typhoon days.

## Known gaps / caveats
- **Attendance:** no reliable per-event figures were found. Arena capacity is about 10,000–15,000 depending on configuration (concerts with an end stage usually seat about 10–12k). Award ceremonies, the dancesport events, school events and the day sessions of multi-day sports draw much less.
- **World Masters Games 2025 (05-19 to 05-24, 05-27 to 05-29):** the official page gives no session times (it points to the WMG site), so `start_time` is blank on those 9 rows.
- **Non-public or private hires:** the archive lists some (英業達 party, school anniversaries). Other private corporate or graduation events may be missing.
- **Excluded by design:** load-in, set-up and rehearsal days, and the ice rink (冰上樂園) public skating sessions.
- **Same-day multiple events:** none were found in the range (no duplicate dates).
- **Month-only events:** none were dropped. Every archive entry in range has explicit dates.
- The archive is the operator's own list, so coverage of public ticketed main-arena events is believed to be complete. No independent per-date cross-check was done beyond the spot checks listed above.
