# 2023 venue event calendars (2023-01-01 to 2023-12-31)

Back-fill of the three venue calendars for 2023. Collected 2026-12-01. Files (UTF-8 with BOM):

| file | venue | nearest MRT |
|---|---|---|
| `taipei_arena_2023.csv` | 臺北小巨蛋 Taipei Arena | 台北小巨蛋 (G16) |
| `tainex_2023.csv` | 南港展覽館 TaiNEX Hall 1 & 2 | 南港展覽館 (BL23/BR24) |
| `taipei_dome_2023.csv` | 臺北大巨蛋 Taipei Dome | 國父紀念館 (BL17) |

Columns and coding are the same as in the 2024–2026 files. See `taipei_arena_README.md`, `tainex_README.md` and `taipei_dome_README.md` for the column definitions. To get 2023-01..2026-10, append each 2023 file to its matching main file.

## Counts

Rows are event-days. "Events" is the number of distinct programmes or exhibitions.

| venue | event_type | rows | events |
|---|---|---|---|
| taipei_arena | concert | 63 | 34 |
| taipei_arena | sports | 10 | 6 |
| taipei_arena | other | 25 | 10 |
| **taipei_arena total** | | **98** | **50** |
| tainex | exhibition_trade | 115 | 32 |
| tainex | exhibition_public | 92 | 24 |
| tainex | concert | 11 | 8 |
| tainex | other | 10 | 3 |
| **tainex total** | | **228** (143 distinct dates) | **67** |
| taipei_dome | baseball | 8 | 2 (test game + Asian Championship) |
| taipei_dome | other | 1 | 1 |
| **taipei_dome total** | | **9** | **3** |

verified=0 rows: arena 0, TaiNEX 1 (Super Ani-Party, 11/12), dome 0.

## Sources

### Taipei Arena
- **Official archive (all rows):** 歷年節目查詢, https://www.arena.taipei/News.aspx?n=4A7BFF61FA074F0F&sms=F9A95D3F5A5C2C68. This is the same source as the 2024+ file. Dates come from the programme titles. Start times come from each `News_Content.aspx` detail page, matched by month and day only. Several detail pages have year typos: 魏如萱 05/14, 魚丁糸 02/19 and OneRepublic 03/05 are printed as 2022. Every programme's title date list matched its detail-page session list exactly.
- 蔡依林 Ugly Beauty (2022-12-31 to 2023-01-08) keeps only its 2023 dates: 1/1, 1/2, 1/6, 1/7 and 1/8.
- Classification follows the 2024+ rules.
  - **sports:** UBA and HBL basketball finals, the tai chi world cup, the CTC and Asian-tour dancesport events, and 拳上 boxing.
  - **other:** 極限震撼 (Fuerza Bruta), two circuses, Disney on Ice, Feet of Flames, the Golden Melody and hito award ceremonies, 曾博恩 stand-up comedy, the Tzu Chi 無量義 performance and the 國民體育日 sports performance show.
  - **concert:** everything else, including 紅白藝能大賞 and the 母娘 religious-festival concert.
- **Cancelled or postponed:** none were found in 2023. The archive lists none, and a news search found no 2023 typhoon cancellations at the arena; typhoons Doksuri (7/26–28) and Haikui (9/3) fell on days with no event.
- The 2023 Taipei Open badminton (6/20–25) was held at Tianmu Arena, not at Taipei Arena, so it is not included.

### TaiNEX
- **Official per-event pages (most rows):** `https://www.tainex.com.tw/event/{id}`. The `/event/past` list starts at about 2023-11, so I probed IDs 250–779 directly and kept the pages with 2023 dates: 57 events, IDs 367–460 plus 562.
  - IDs 556–577 are a second, shorter set of pages that repeat the 3xx/4xx events, sometimes with a different hall. These duplicates were dropped, and the hall and dates from the fuller 3xx/4xx page were kept.
  - Exception: 562, 台灣國際房地產博覽會 (6/29–7/2, Hall 1), has no other page, so it was added.
  - Date conflict: page 574 gives Agritech as 11/2–11/4, while page 398 gives 11/1–11/3. 11/1–11/3 was kept because MOA, NCHU and JETRO all give those dates.
- **Added from news and organisers (not on the TaiNEX pages):**
  - 2023 台北國際動漫節 TICA: 1/27–31, Hall 1. It was held at Nangang in 2023; it was at TWTC in 2024.
  - ACE 動漫創作展: 11/11–12, Hall 2.
  - Concerts:
    - TXT: 4/4–5
    - ATEEZ: 7/8
    - 超犀利趴 12: 7/22–23
    - Lauv: 8/31
    - ONE OK ROCK: 9/16–17
    - Post Malone: 9/20
    - Super Ani-Party (ACE): 11/12, verified=0
    - JOJI: 11/24

  Each of these, except Super Ani-Party, is backed by at least two sources, such as MeMeOn's 2023 overseas-artist list, Klook, UDN, ETtoday, Mirror Media, NOWnews, yam and 4Gamers.
- **event_type and public_day** use the same keyword heuristic as `tainex_README.md`. Co-located sub-shows stay as separate rows, for example the Aug 23–26 automation series (3 rows per day) and the Oct 25–27 TPCA / OPTO / TAITRONICS shows. **Aggregate by date before using these rows as model features.**
- **Halls:** where a concert source names no hall, the row has `hall=unknown` (ONE OK ROCK, Post Malone).

### Taipei Dome
- 2023-11-18: the public test game, 亞錦賽中華隊 vs U23 培訓隊, starting at 13:00 with free entry and about 13,000 spectators. Reported by CNA, PTS and TVBS.
- 2023-12-02: the opening ceremony with 王貞治's first pitch and a VIP tour. It was invitation-only, so it is coded `other` and flagged as non-public in `note`.
- 2023-12-03 to 12-10: the 2023 Asian Baseball Championship. All 13 games were at the Dome; there were no games on 12/7. Per-game times and crowds come from en-Wikipedia, which cites WBSC box scores. The 12/3 crowd of 16,647 is also reported by CNA. When a day had two games, `est_attendance` is their sum and `start_time` is the first pitch.
- No concerts were held at the Dome in 2023. The first was Jay Chou on 2024-12-05.

## Gaps and caveats
- **Arena:** private hires and corporate events that the archive does not list may be missing. Ice-rink sessions and load-in or rehearsal days are excluded by design.
- **TaiNEX:**
  - Concerts and fan meetings come only from news. Smaller K-pop or J-pop fan meetings in Hall 1 4F or Hall 2 may be missing.
  - Corporate year-end parties (尾牙 and 春酒, mostly in January–February) and small Hall 2 7F conferences are not covered.
  - No 2023 全國技能競賽 at Nangang was found. TaipeiPLAS is held in even years, so there was no 2023 edition.
  - The TaiNEX list may have other gaps. A day with no row means "probably no major event", not "certainly empty".
- **public_day** is a heuristic and was not confirmed day by day. It is blank for Taipei Cycle 2023, TaiSPO, Smart City, BIO Asia, Food Taipei / HORECA, Medical Taiwan, Agritech, the Agri/Fishery week, CYBERSEC, the aerospace show and Meet Taipei.
- **Dome:**
  - The closed-door test game is excluded. Reports give its date as 11/9 or 11/14.
  - Nothing is known to have been held at the Dome before 11/18. Construction and acceptance testing ran through most of 2023.
- **Month-only events:** none were dropped. Every included event has exact dates.
- **Cut at the year boundary:** the 2024台北新車暨新能源車特展 ran 2023-12-28 to 2024-01-01. Only its 2023 days (12/28–31) are in this file; the main `tainex.csv` already has 2024-01-01.
