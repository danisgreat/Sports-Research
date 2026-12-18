# soccer_cups_intl_r2 — second pass (original sources), 17 December 2026

Second pass over the 27 cup / international soccer scopes. The first-pass folder `soccer_cups_intl/` was not touched.
All counts below are produced by `normalize.py` (run with `python3 -I normalize.py`); nothing was typed in by hand.

## Result
- `matches.csv` (private): 19,631 rows — 14,873 from ESPN, 4,758 from Wikipedia. No duplicates on
  (scope,date,home,away,source_id), all dates inside 2011-12-16..2026-12-15, all scores numeric.
- Gap scope-years of this group: 365. First pass had rows for 93. This pass adds rows for 142 more and also has rows
  for 84 of the 93 (independent second source). 130 remain open — see `still_open.csv`: 87 "competition not
  held that year", 10 "no match inside the window in Dec 2011", 16 Cambodia KCC Pre-Season Cup (no permitted source),
  and 17 other holes (no dated source for Dec 2011, China FA Cup 2012-2015 without a year, club friendlies 2011-2013,
  Coupang Play Series 2024-2026, Bolivia 2024).
- Rows are admitted only for the gap years listed in GAPS.csv. `scope_evidence.csv` counts what ESPN / Wikipedia hold
  for every year 2011-2026, including the years the repository already had.

## Sources
| source_id | type | what | score endpoint |
|---|---|---|---|
| `espn_site_api` | original | `site.api.espn.com/apis/site/v2/sports/soccer/<code>/scoreboard?dates=<year>&limit=1000`, 20 league codes x 16 years, plus club friendlies month by month (same events as the yearly call) | `STATUS_FULL_TIME` -> `FT_90`; `STATUS_FINAL_AET` -> `AET`; `STATUS_FINAL_PEN` -> `UNKNOWN_ET+PENS_SEPARATE` (score excludes the shoot-out, shoot-out in `source_ref`; ESPN does not say here whether extra time was played); `STATUS_FINAL_AGT` -> `FT_90` with `decided_on_aggregate` |
| `wikipedia_en` | secondary (CC BY-SA 4.0) | 140 season pages; only "football box" entries with day, month and year, two teams and a played score | `FT_90`; `AET` when the score cell says a.e.t.; `...+PENS_SEPARATE` when a shoot-out is listed (score excludes it); `AWARDED` for walkovers (4 rows) |
| `rsssf` | original | 103 season text pages (Armenia, Slovakia, Czech Republic, Israel, Denmark, Australia, China) | not admitted — see below |

Only completed ESPN events are used. Skipped: cancelled, postponed, scheduled, abandoned, suspended and 4 Coppa Italia
events that ESPN still shows as "in progress" (counts in the private `normalize_log.txt`). The odds blocks inside the ESPN
JSON are never read; no price, line or spread is in any output file.

**ESPN date is the UTC date of kick-off.** Evening matches in the Americas fall on the next calendar day compared with the
local date (603 of 1,076 Copa Libertadores pairs against openfootball are one day apart). The UTC timestamp is in `source_ref`.

**RSSSF prints day and month but no year** on each cup line ("[Mar 3]"), under a season heading. Because the year is not
explicit, all 3,543 RSSSF cup lines went to the private `undated.csv` and were used only to cross-check Wikipedia
(season + day + month + teams + score). If the owner accepts a year derived from the season heading, those lines could
fill the thin years listed under "Partial" — that decision was not taken here.

## Access record
- `en.wikipedia.org/robots.txt`: `/wiki/` article pages are allowed for generic agents; `/w/` and `/api/` are disallowed and were not used.
- `www.rsssf.org/robots.txt`: 404 (no robots file).
- `site.api.espn.com/robots.txt`: **403 "Access Denied"** (the host serves no robots file). All data requests had answered
  200 in the earlier, interrupted run of this pass; the robots answer was only recorded when this run resumed. No ESPN
  request was made after that answer. The spec lists this host as an allowed original source; whether a 403 on
  robots.txt alone should exclude it is a decision for the owner. Every ESPN row carries `source_id=espn_site_api`
  and can be dropped in one filter.
- 8 pages answered 404 (cached as `.err`): two RSSSF pages (arme2012, china2026) and six Wikipedia titles.
- User-Agent `sports-research-gapfill/1.0`, 0.6 s between requests per host, every response cached under `raw/`.

## Scope mapping decisions
- ESPN `uefa.europa` mixes qualifying rounds into the same feed up to 2019; rows whose stage slug is a qualifying or
  play-off round go to `UEFA Europa League Qualifying`, the rest to `UEFA Europa League`.
- ESPN `uefa.champions` qualifying rounds are dropped (not a scope of this group).
- ESPN `afc.champions` -> `AFC Champions League Elite`, `afc.cup` -> `AFC Champions League Two`
  (same mapping as the first pass; the competitions were renamed in 2024).
- ESPN `club.friendly` -> `Men's club friendly`. The feed includes reserve / B teams ("Barcelona B", "St. Pauli II");
  no women's team name was found. **2026 has 847 rows against 98-311 in earlier years** (451 in August 2026 alone):
  ESPN evidently widened its coverage; the rows are kept but this jump was not explained from any other source.
- China FA Cup, Wikipedia: the pages include the amateur qualifying groups; they are kept under the same scope and
  can be recognised by `stage` starting with "Qualifying rounds".
- Coupang Play Series: taken from the Wikipedia page "K League All-Star Game"; a box is admitted only when its own
  year section names the "Coupang Play Series" (2022 and 2023, one match each). The 2024-2026 sections say only
  "Coupang hosted ... friendlies", so those matches are not admitted.

## Dates: two guarded rules
- A Wikipedia box with day and month but no year is admitted only when the page's infobox states the tournament
  dates inside a single year and the box date lies inside that range. This applies to one page, 2016 Chinese FA Cup
  ("8 January–27 November 2016"), 93 rows, each marked `year_from_infobox_dates=2016` in `source_ref`.
  The 2012-2015 Chinese FA Cup pages state no date range, so their 274 boxes stay out.
- 15 Wikipedia boxes are dated after the Final on their own page (14 on "2025 Australia Cup", where the round of
  16, quarter-finals and semi-finals carry the year 2026 while the final is 4 October 2025; 1 Danish Cup
  quarter-final). They are obvious typing errors in the source; they were not corrected, they are held back in the
  private `suspect_rows.csv`.

## Cross-check of the first pass (`crosscheck.csv`; disagreements in `conflicts.csv`)
All overlapping games were compared (date within one day + both teams + score), not a sample.

| scope | first-pass source | type | compared | agree | disagree |
|---|---|---|---|---|---|
| Copa Libertadores | worldfootballr_fbref | workaround | 711 | 695 | 16 |
| Coppa Italia | worldfootballr_fbref | workaround | 720 | 716 | 4 |
| EFL Cup | worldfootballr_fbref | workaround | 966 | 964 | 2 |
| UEFA Europa League | worldfootballr_fbref | workaround | 1,536 | 1,533 | 3 |
| **workaround total** | | | **3,933** | **3,908** | **25** |
| 11 further scope/source pairs (schochastics, openfootball, engsoccerdata) | | GitHub-hosted | 10,138 | 10,072 | 66 |

`worldfootballr_fbref` is the only first-pass source labelled workaround, and all four of its scopes are covered.
Most score differences are matches that went to extra time, where one source gives the 90-minute score and the other
the score after extra time (the largest group: 28 Europa League qualifying ties). No winner was picked; first-pass rows
were not changed. First-pass rows that found no partner in ESPN ("not_paired") are counted in `crosscheck.csv`;
they are not conflicts (ESPN lacks early qualifying rounds and some AFC matches).

Wikipedia against the other sources (`crosscheck_secondary.csv`): against ESPN 58 compared, 56 agree, 2 differ (both
are Leagues Cup 2019 matches where the two sources name the opposite side as home, same score); against RSSSF
1,326 compared, 1,320 agree, 6 score differences (China 2, Denmark 2, Australia 1, Israel 1). Total conflicts written: 99.
Not cross-checked: the first-pass openfootball rows for Czech, Danish and Israeli cups (2024-25) against Wikipedia.

## Completeness by scope (rows per calendar year are in `coverage.csv`)
Looks complete (count matches the known format):
- EFL Cup 2012-2026: 89-97 per year (93 ties in a season). 2026 runs to 2026-12-15.
- Leagues Cup: 2019 7/7, 2021 7/7, 2023 77/77, 2024 77/77, 2025 62, 2026 62.
- FIFA Intercontinental Cup: 2024 5/5, 2025 5/5; **2026 partial: 4 rows to 2026-12-12**, later matches not final when captured.
- Australia Cup (round of 32 onwards = 31 matches): 2014-2019, 2023, 2024 31/31; 2021 edition 30/31 (one box has no full date);
  2022 31/31; **2025 edition 17/31** (14 rows held back, see above); 2026 31/31.
- Coppa Italia 2012-2026: 43-89 per year (ESPN only carries the early rounds in some seasons).
- UEFA Europa League qualifying 2012-2023, Conference League qualifying 2021-2023 and 2026: ESPN counts equal the
  first pass in most years (e.g. 282/282, 274/274, 276/276 for the Conference League).
- Denmark DBU Pokalen 2015-2025: 100-117 per year.
- UEFA Women's Champions League qualifying: 48-82 per year from Wikipedia, 80 for 2026 from ESPN (ESPN has only 2026).

Partial (source gives dates for only part of the competition):
- Armenian Cup 2012-2015: 1 row per year (the final) — earlier rounds are in two-leg tables without dates. 2016-2026: 13-25 per year.
- Czech MOL Cup: 2012-2015 13 per year, 2021 21, 2022-2026 7 per year (late rounds only; a full season is 100+ ties). 2016-2020: 58-155.
- Slovakia Slovnaft Cup: 2012-2015 50-66 per year; 2016-2026 5-9 per year (late rounds only).
- Israel State Cup: 1-3 rows in 2012, 2013, 2015, 2016, 2022-2026; 29-81 in 2014 and 2017-2021.
- Denmark DBU Pokalen 2012-2014: 9-15 per year; 2026: 5 (spring 2026 only; the 2026-27 page was not captured).
- China FA Cup 2020 (25) and 2022 (30): short editions; other years 62-105.
- Bolivia cup: 2023 knockout stage only (14 rows, group stage is in undated tables); 2025 134 and 2026 78 from ESPN.
- AFC Champions League Elite 2015: ESPN has 23 rows (first pass has 143). ESPN `afc.cup` has nothing before 2021.
- Coupang Play Series 2022 and 2023: 1 row each (the Team K League match); the other matches of the series are not on that page.
- Men's club friendly: whatever ESPN chose to list — not a census of friendlies.

## Spot checks (from general knowledge; all match)
ESPN: Coppa Italia final 2012-05-20 Juventus 0-2 Napoli; Coppa Italia final 2013-05-26 Lazio 1-0 Roma;
Leagues Cup final 2019 Cruz Azul 2-1 Tigres (ESPN lists Tigres as home, date 2019-09-19 UTC);
Leagues Cup final 2023 Nashville 1-1 Inter Miami, shoot-out 9-10; Intercontinental Cup final 2025-12-17
Paris Saint-Germain 1-1 Flamengo, shoot-out 2-1.
Wikipedia: FFA Cup final 2014-12-16 Adelaide United 1-0 Perth Glory; FFA Cup final 2019-10-23 Adelaide United 4-0
Melbourne City; Czech Cup final 2023-05-03 Sparta 0-2 Slavia; Danish Cup final 2023-05-18 AaB 0-1 Copenhagen;
Chinese FA Cup final 2018 Beijing Guoan v Shandong Luneng 1-1 and 2-2; Slovak Cup final 2019-05-01 Spartak Trnava 3-3
Zilina (shoot-out 4-1); Coupang Play Series 2022-07-13 Team K League 3-6 Tottenham.
Results from the second half of 2026 could not be checked from memory.

## Files
Repository: `capture.py`, `capture_urls.csv` (URL list for Wikipedia / RSSSF), `normalize.py`, `sources.csv` (one row per
downloaded file with SHA-256, plus the three robots answers), `coverage.csv`, `scope_evidence.csv`, `crosscheck.csv`,
`crosscheck_secondary.csv`, `conflicts.csv`, `still_open.csv`, this file.
Private: `raw/` (espn, wiki, rsssf, robots), `receipts.csv`, `matches.csv`, `undated.csv`, `suspect_rows.csv`,
`normalize_log.txt`, capture logs.
