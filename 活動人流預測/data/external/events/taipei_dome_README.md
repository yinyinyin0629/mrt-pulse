# Taipei Dome (臺北大巨蛋) event schedule, 2024-01-01 to 2026-10-31

File: `taipei_dome.csv`. Each row is one event day at the Dome. Multi-night concerts have one row per show night.
Nearest MRT station: 國父紀念館 (BL17). Collected 2026-12-01.

Columns: `date, venue (taipei_dome), station (國父紀念館), event_type (concert/baseball/other), event_name,
start_time (HH:MM if known), est_attendance, source_url, verified (1/0), note`.

No date in the file occurs twice. Where two games were played on the same day (the 2025 WBC Qualifier), they share
one row. `est_attendance` then holds the sum of both games and `start_time` holds the first game's start time.

## Sources

1. **CPBL official schedule API** (`https://www.cpbl.com.tw/schedule/getgamedatas`, the same data as cpbl.com.tw/schedule).
   I pulled every game type for 2024, 2025 and 2026 and kept the games with `FieldAbbe == 大巨蛋`. That covers the
   regular season, preseason warm-ups, the All-Star Game, the playoff challenge (季後挑戰賽), the Taiwan Series and the
   CPBL-run international exchange games (vs Czechia in Nov 2024 and vs Lotte Giants in Feb 2025).
   `start_time` is the scheduled first pitch. `est_attendance` is the official crowd from the CPBL box score
   (`/box/getlive`) where the fetch worked (see Known gaps).
2. **Official Taipei Dome event calendar** (`https://www.taipeidome.com.tw/Web/Dome/Calendar`), read month by month in a
   browser. It only lists named events from January 2026 onward; 2024 and 2025 months are empty. Every 2026 CPBL date on
   it matched the CPBL API exactly, and it confirmed the 2026 concerts and other events.
3. **zh-Wikipedia 臺北大巨蛋**, from its sports-event, concert and ceremony tables. Concert totals come from the news
   articles cited in those tables. **en-Wikipedia** for the 2024 WBSC Premier12 and the 2026 WBC Qualifier box lines
   (date, time, venue, attendance), and **zh-Wikipedia 2026年亞洲青棒錦標賽** for which U18 games were held at the Dome.
4. **News checks** for single events: CNA, Taiwan News, NOWnews, TVBS, ETtoday, yam, Live Nation TW, the Taipei City
   Government and EBC. The URL for each row is in `source_url`.

`verified = 1`: the date is on an official schedule (CPBL, the Dome calendar, WBSC or WBC box scores) or is reported
consistently by Wikipedia plus news. `verified = 0`: the date comes from one weaker source, or the event may not have
used the arena itself.

## Coverage (rows = event days)

| year | baseball | concert | other | total |
|---|---|---|---|---|
| 2024 | 56 | 9 | 3 | 68 |
| 2025 | 83 | 21 | 3 | 107 |
| 2026 | 73 | 28 | 7 | 108 |
| total | 212 | 58 | 13 | 283 |

verified=0 rows: 6 of 283.

The CPBL rows (a subset of baseball) number 2024: 48, 2025: 75, 2026: 66.

Concert attendance is the reported total for the run divided by the number of shows, so it is approximate.
Baseball attendance is the official box-score figure or the tournament figure.

## Known gaps and caveats

- **CPBL attendance**: the CPBL box-score endpoint started redirect-looping (rate limiting) partway through.
  102 of 189 (missing by year: 2024: 0, 2025: 36, 2026: 66) CPBL rows therefore have a blank `est_attendance`. Re-running the per-game fetch later can fill them in.
- **2026 Taiwan Series game 5**: it was scheduled for 10/23 and then 10/24, and both dates are flagged not played in the
  CPBL data (GameResult=1). It was played on 10/25. Neither 10/23 nor 10/24 is in the file, though the Dome calendar
  still shows them.
- **2024-2025 non-CPBL events** come from Wikipedia and news, because the official calendar does not go back that far.
  Small private or corporate rentals (company family days, product launches, rehearsal or setup days) are likely
  missing. Many company "family days" were CPBL games, so those dates are already covered as baseball.
- **2025 World Masters Games baseball**: 5/28 (gold-medal game) is confirmed. 5/27 is from Wikipedia only (verified=0).
  Other WMG baseball days were at Tianmu or other fields.
- **Fighters 2025 series (3/1-3/2)**: the reported crowds were 27,066 and 26,879, but I could not confirm which figure
  belongs to which day, so attendance is blank.
- **2026-02-28**: the date is on the Dome calendar, but the Fighters' opponent is unconfirmed.
- **Rotary International Convention 2026** ran 6/13-17 across the Dome and Nangang. Only the 6/14 opening at the Dome is
  confirmed. The other days are left out because I had no day-level venue confirmation.
- **WBC 2026 public-viewing parties (3/5, 3/6, 3/8)**: the Dome calendar labels these "園區" (park), so they may not
  have been inside the arena. They are kept as verified=0, and 3/7 is covered by the i-dle concert row.
- **Foxconn sports carnival (2025-01-24, 2026-02-12)**: each date comes from one source summary (verified=0).
- I found no events known only to the month, so no rows were dropped for lack of an exact date.
- Out of window, not included: the 2023-12 Asian Championship, the 2026-11-12~15 Tzu Chi performance,
  F✦FOREVER on 2026-11-28/29, Stray Kids on 12/12, Kenshi Yonezu on 12/26-27, and the 2027 concerts.
- `start_time` is filled for CPBL games, the international baseball games, and the few concerts with a published start
  time. Most concerts started around 18:00-19:30, but I left those blank rather than guess.
