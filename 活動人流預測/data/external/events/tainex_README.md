# tainex.csv: Taipei Nangang Exhibition Center (TaiNEX) event calendar

Coverage: 2024-01-01 to 2026-10-31. Venue: TaiNEX Hall 1 and Hall 2. Nearest MRT: 南港展覽館 station (BL23/BR24).
Collected on 2026-12-01.

## Schema (one row per event per calendar day)

| column | meaning |
|---|---|
| date | YYYY-MM-DD |
| venue | always `tainex` |
| station | always `南港展覽館` |
| hall | `1`, `2`, `both`, or `unknown` |
| event_type | `exhibition_public` / `exhibition_trade` / `concert` / `other` |
| event_name | name as published by the venue or organiser |
| public_day | 1 = general public can enter that day; 0 = trade/professional visitors only; blank = unknown or mixed |
| source_url | page the dates were taken from |
| verified | 1 = official venue calendar, or at least two independent sources agree; 0 = single weak source |
| note | provenance, floor, caveats |

## Sources

1. **TaiNEX official calendar** (primary, about 85% of rows): `https://www.tainex.com.tw/event/past`, including the `?hall=1` and `?hall=2` views and per-event pages `https://www.tainex.com.tw/event/{id}`. The past list covers about 2023-11 to 2026-11, and the hall filters returned no extra events. We also probed every event ID from 440 to 759 that was not on the list. All of them were either deleted or empty pages, or events from 2023 or earlier. Every official row has verified=1.
2. **News and organiser pages**, used to fill events missing from the TaiNEX list. Most are confirmed by at least two outlets, such as CNA, 工商時報 (ctee), LTN, iThome, SEMI press releases, PTS, NOWnews, organiser show reports and 4Gamers. The URL in `source_url` is one of them.

### Duplicates removed from the official list
Duplicate pages that TaiNEX published for the same show: IDs 510, 517, 516, 519, 520, 522, 571 and 540. Also removed:
- 500: an unnamed placeholder.
- 588: merged into 514, the 2026 360° Mobility Mega Shows.
- 681: merged into 676, the 2026 Automation Taipei, with hall set to `both`.

Co-located sub-shows that TaiNEX lists separately are kept as separate rows. Examples are the 8 sub-shows of Automation Taipei in August and the Food Taipei series in June. **Aggregate by `date` (count events, take the max of public_day, union the halls) before using these rows as model features.** Otherwise those series weigh much more than single shows of similar size.

### Added from outside the TaiNEX list (22 events)
- **2024:** Taipei Cycle (3/6–9; public days 3/8–9), TaiSPO (verified=0), CYBERSEC (5/14–16), HWASA fan concert (6/16), Heavy Motorcycle Show (7/26–28), TaipeiPLAS + ShoeTech (9/24–28), Energy Taiwan / Net-Zero Taiwan (10/4–6; moved 2 days later because of a typhoon), TAITRONICS + AIoT (10/23–25), Taipei Wine Show (11/15–18).
- **2025:** 台北國際動漫節 TICA (2/6–10), AMPA / 360° Mobility (4/23–26), secutech (5/7–9), &TEAM concert (6/20), SEMICON Taiwan (9/10–12), Cares Expo (9/25–27), TPCA Show (10/22–24), TAITRONICS + AIoT (10/22–24), Energy Taiwan (10/29–31), Taipei Building Show (12/11–14).
- **2026:** TICA (2/5–9), CYBERSEC (5/5–7), ANISAMA in TAIPEI concert (5/10).

## How the columns were set

- **event_type** is set by name keywords. Consumer shows are `exhibition_public`: game show, comics/anime, pets, travel (ITF), bakery, food, tea, coffee and wine, photo, outdoor, interior design, real estate, design and culture expos, beauty, assistive devices and care, motorcycles, building materials, healthcare expo and franchise. B2B shows are `exhibition_trade`. Concerts and fan meetings are `concert`. These go to `other`: skills competitions, the flower show, charity carnivals, and conferences or galas in the Hall 2 7F convention centre.
- **public_day** is a heuristic, not confirmed day by day:
  - exhibition_public: 1.
  - B2B shows with professional-only entry (Computex, SEMICON, automation, TPCA, TAITRONICS, machine tools, plastics, secutech and similar): 0. Some of these still admit students or registered visitors.
  - Ambiguous shows: blank. These include Taipei Cycle 2025/2026, TaiSPO, Smart City, Food Taipei / HORECA, BIO Asia, Agri/Fishery week, Medical Taiwan, CYBERSEC (paid conference tickets) and the aerospace and drone show.
  - Only Taipei Cycle 2024 has public days confirmed day by day.
  - Concerts are evening-only crowds. The notes give start times where known.

## Coverage counts

Rows (event-days) by year × event_type:

| year | concert | exhibition_public | exhibition_trade | other | total |
|---|---|---|---|---|---|
| 2024 | 1 | 74 | 125 | 16 | 216 |
| 2025 | 1 | 95 | 112 | 11 | 219 |
| 2026 (to 10-31) | 1 | 80 | 121 | 5 | 207 |
| total | 3 | 249 | 358 | 32 | 642 |

Distinct events by year × event_type:

| year | concert | exhibition_public | exhibition_trade | other | total |
|---|---|---|---|---|---|
| 2024 | 1 | 20 | 34 | 6 | 61 |
| 2025 | 1 | 24 | 31 | 3 | 59 |
| 2026 | 1 | 20 | 33 | 2 | 56 |

Distinct dates with at least one event: 2024: 128, 2025: 140, 2026 (Jan–Oct): 114. There are 382 in total.
verified=0 rows: 4, all of them TaiSPO 2024.

## Known gaps and caveats

- **Concerts and fan meetings are under-covered.** TaiNEX does not list them, and only 3 were confirmed from news. Hall 1 4F holds about 10–15k standing, so other K-pop or J-pop shows there may be missing. Search 南港展覽館 + artist name to add them.
- **Corporate events are missing.** These include year-end parties (尾牙 / 春酒, mostly January–February on Hall 1 4F or 3F), private corporate events, and small Hall 2 7F conferences. Only those on the official list are included.
- **The TaiNEX list has gaps.** It skipped several major shows, now filled from news (see above). Other mid-size trade shows that are missing from both the list and our searches cannot be excluded. Treat a day with no rows as "probably no major event", not "certainly empty".
- **Food Taipei series 2025** (6/25–28, Hall 1 & 2) has one row per day. Its sub-shows (Foodtech, Taipei Pack, Bio/Pharma, HORECA) are not split out, except HORECA, which TaiNEX lists separately.
- **AMPA 2025:** some reports say it extended into Hall 2. hall=1 is kept.
- **Cares Expo 2025:** the hall is unknown.
- **Excluded because they were held elsewhere:**
  - 台北國際書展 TIBE and 漫畫博覽會: both at TWTC Hall 1.
  - 台北國際動漫節 2024: TWTC. It only moved to Nangang in 2025.
  - Taipei Auto Show 2025/26: TWTC.
  - TMTS 2026: Taichung.
  - Medical Taiwan 2026: TWTC.
  - Taiwan Hardware Show 2025: Taichung.
  - 開拓動漫祭 FF: Expo Park.
- **Outside the date range:** the 2023-12-28 to 2024-01-01 auto show is cut to 2024-01-01. Events from November 2026 on (Jason Mraz on 11/2, ITF 2026, Food/Tea/Coffee 2026, wine show, winter pet show) are not included.
- No events were skipped for having only a month; every included event has exact day dates.
- **Pre-show forums are not counted:** SEMICON forums on 9/8–9/2025 and IMPACT on 10/21/2025.
