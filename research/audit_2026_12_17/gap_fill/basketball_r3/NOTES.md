# Basketball gap-fill, third pass (Wikipedia wikitext), 17 December 2026

Nothing was committed. The four earlier folders (`basketball/`, `basketball_r2/`, repository and private) were read
only. Raw pages, `matches.csv`, `undated.csv`, receipts and logs are in
`~/sports_private_data/audit_20261217/gap_fill/basketball_r3/` (not in Git).

## Result

- 3,551 dated rows in 140 scope-years. 135 of those scope-years were still open after pass 2 (3,445 rows). The other
  5 add games that an earlier pass lacked in a year it had only partly filled (106 rows, marked
  `complements_earlier_pass` in `source_ref`): EuroLeague Women 2026 (48), its qualifiers 2026 (2), Lithuania LKL
  2026 play-offs (22), NBA Preseason 2020 (23), WNBL 2020 finals (11, including the Grand Final the first pass lacked).
- After all three passes 218 of the 522 missing basketball scope-years have dated rows; 304 are open
  (`still_open.csv`). 110 of the 304 are years in which the competition was not held or had no game inside the
  window; 194 are real gaps.
- **Most filled scope-years are partial.** Wikipedia's domestic-league season pages give the regular season as a
  results grid without dates and box only the play-offs. Only the national-team tournaments and qualifiers are complete.
- 10,871 grid results without dates are in the private `undated.csv` (not in `matches.csv`).

## Access

| Host | What happened |
|---|---|
| `en.wikipedia.org` | robots.txt disallows `/w/` and `/api/`; only `/wiki/<title>?action=raw` was requested. One request at a time, 3 seconds apart, User-Agent `sports-research-gapfill/1.0`. 728 requests: 561 pages, 167 answered 404 (guessed titles that do not exist; cached so they are not asked again). **No 429.** |
| `site.api.espn.com` | Not used (robots.txt answers 403). |
| `api-live.euroleague.net` | Not used: EuroLeague and EuroCup were filled in pass 2 and no open scope is on that host. |

One source: `wikipedia_raw`, English Wikipedia article wikitext, CC BY-SA 4.0 (reuse needs attribution and
share-alike), `source_type=secondary`. `sources.csv` lists every page with its hash.

## How a row is admitted

A row is written only from a game box (`{{basketballbox}}`) that states a date, both teams and both scores.
Brackets, series tables and results grids are never turned into dated rows. Rules that matter:

- **Year not printed in the box** (796 written rows come from boxes or logs that print day and month only). The year is taken from the same page, in
  this order: the page's stated duration in its infobox (400 rows, the range is quoted in `source_ref`); the single
  year in a play-off page title such as "2012 ACB Playoffs" (99 rows, all May-June games); the season in the title
  (34 rows: September-December is the first year, January-July the second; not used for 2019-20 or 2020-21). NBA
  pre-season logs (263 rows) use the first year of the season title, as pass 2 did. These rows carry
  `year_from_...` in `source_ref`. If none of the rules gives exactly one year the box is dropped.
- A box whose printed date falls outside its page's season is dropped. This caught five boxes on "2019 ACB Playoffs"
  that print 2018 for 2019 games.
- Sections for pre-season, exhibitions, all-star games, cups and European competitions are skipped.
- Scopes are strict. European World Cup **pre**-qualifiers (126 games) are not a GAPS scope and are held in the
  private `held_out_of_scope.csv`. Champions League "play-off qualifiers" are not qualifying rounds and are skipped.
- NBA pre-season: a game is written only when both teams' season pages list it with the same date and score and
  exactly one marks it as away. 281 confirmed; 33 on one page only, 1 with no clear home side and 18 against
  non-NBA clubs are in the private `nba_preseason_unconfirmed.csv`; 4 with different scores are in `conflicts.csv`.
- `home` is the first-listed team. For tournaments at one host (Women's World Cup, Asian Games, Asia Cup
  pre-qualifier groups, PBA, 2020 BBL tournament, final fours) that is not a home side; `neutral` is left blank
  because the box does not say.
- Country codes in the boxes (`{{bk|ANG}}`) are turned into names with `fiba_codes.csv`.
- `endpoint` is `FINAL_INCL_OT` except three rows: DR Congo 20-0 Kenya (2022-07-01, `TECHNICAL_RESULT_SUSPECTED`),
  Ludwigsburg 71-71 Ulm (2020-06-21, first leg of a two-leg tie) and Philippines 53-89 Australia (2018-07-02,
  abandoned in the third quarter, score as the page gives it).

## How complete each filled scope looks

| Scope | Years with rows (rows) | Verdict |
|---|---|---|
| FIBA Women's World Cup | 2014 (40), 2018 (40), 2022 (38) | Complete: all games of each edition. |
| FIBA World Cup European Qualifiers | 2017-2019 (32, 112, 24), 2021-2023 (28, 104, 24), 2025-2026 (32, 112) | 2019 cycle complete (168 of 168). 2023 cycle: 156 boxes with scores; games of teams removed in 2022 have no score and are not written. 2027 cycle: complete to 30 November 2026 as far as the page goes. |
| FIBA World Cup Asian Qualifiers | 2017-2019 (16, 56, 12), 2021-2023 (10, 55, 12), 2025-2026 (16, 56) | 2019 cycle complete (84). 2023 cycle 77; one forfeit box (Iran 20-0 Australia) has no date and is dropped. 2027 cycle to November 2026. |
| FIBA World Cup African Qualifiers | 2021-2023 (9, 51, 18), 2025-2026 (12, 54) | 2023 cycle 78 of 84 boxes (6 without a score). 2027 cycle to August 2026. |
| FIBA Asia Cup Pre-Qualifiers | 2018 (65), 2022 (19), 2023 (18), 2026 (50) | All dated boxes of the three cycle pages; expected totals not known to me. |
| Asian Games Men | 2014 (44), 2023 (40), 2026 (26) | All boxes on each page; not checked against a second source. |
| NBA Preseason | 2021 (52), 2022 (60), 2023 (60), 2024 (68); 2020 +23 | Partial: only games confirmed by two pages. 2020 now has 40 of about 49 with pass 2. |
| Germany Bundesliga | 2013-2026, 22-35 a year (393) | Partial: play-offs only (a season has about 306 regular-season games). 2020 is the whole June final tournament. |
| Liga ACB | 2012-2019, 21-36 a year (213) | Partial: play-offs plus the finalists' regular-season meetings. |
| LBA Serie A | 2014-2019 (34, 7, 33, 33, 34, 39) | Partial: play-offs only; 2015 finals only. |
| Greek Basket League | 2012 (25), 2015 (3), 2016 (25), 2017 (24) | Partial: play-offs only. |
| ABA League | 2012-2014, 2016-2019, 2021-2024 (3-17 a year, 79) | Partial: final four or play-offs only. |
| EuroLeague Women | 2012-2023 (2-16 a year), 2024 (75), 2025 (94); 2026 +48 | 2012-2023 final stages only. The 2024-25 and 2025-26 regular seasons are boxed on their pages; not counted against FIBA. |
| EuroLeague Women Qualifiers | 2023 (6), 2024 (6), 2025 (10); 2026 +2 | All boxes of each qualification-round page. |
| Lithuania LKL | 2013, 2014, 2017, 2018, 2021-2025; 2026 +22 (199) | Partial: play-offs only. |
| Israel Super League | 2012 (4), 2013 (1), 2014 (2), 2015 (2) | Partial: final four / final only. |
| Mexico LNBP | 2017 (31) | Partial: the 2017 play-offs only. |
| PBA Governors' Cup | 2012-2020, 2022-2024, 2026 (5-34 a year, 252) | Partial: play-offs and finals; elimination rounds are grids without dates. |
| WNBL | 2012-2019 and 2022 (4-9 a year), 2023 (54), 2024 (93), 2025 (80), 2026 (10); 2020 +11 | Finals only before 2023; from November 2023 the season pages box every round. 2026 is the early-2026 finals only. |

## Cross-checks

Wikipedia is the only reachable source for these scopes, so most rows rest on it alone.

| Check | Compared | Agree | Disagree |
|---|---|---|---|
| EuroLeague Women 2026 against the first pass (`francaises_europe`, a scrape of fiba.basketball) | 40 | 38 | 2 |
| EuroLeague Women Qualifiers 2026 against the first pass | 6 | 6 | 0 |
| Dated regular-season boxes against the results grid of the same season (same site, another table): Liga ACB | 21 | 21 | 0 |
| Same: LBA Serie A | 16 | 15 | 1 |
| Parser check against pass 2's reading of the same Wikipedia pages: African Qualifiers 2019 cycle 84 of 84, ABA 2015 13 of 13, NBA Preseason 2020 17 of 17 | 114 | 114 | 0 |

Only the first two lines compare independent sources (46 games). The last line shows only that the wikitext
parser reads the pages as pass 2's HTML parser did.

`conflicts.csv` (9 rows, none settled, none of the Wikipedia rows involved is written):
- EuroLeague Women, 25 November 2026: the first pass has Zaragoza v Athinaikos 91-82 and Kibirkstis v Basket Landes
  85-68; Wikipedia has the two scores the other way round. One of the two sources has them swapped.
- LBA finals game 1, 3 June 2016: 84-80 on one box, 87-80 on two others.
- LBA, Venezia v Cremona, 6 January 2019: box 79-67, grid 78-67.
- NBA pre-season: four games where the two team pages differ (2020-12-13 Portland v Sacramento, 2021-10-04
  Charlotte v Oklahoma City, 2021-10-15 Cleveland v Indiana, 2024-10-10 Dallas v Utah).

## Checks run (`checks.py`)

1. No duplicate (scope, date, home, away, source_id); no pair twice on one day in either order.
2. All dates inside 2011-12-16 to 2026-12-15; only years listed as missing in GAPS.csv are written.
3. All scores whole and non-negative; one tie and one 20-0 (both explained above). 13 rows have a side under 40 and
   22 a margin over 60; all are national-team mismatches (for example South Korea 69-145 United States, 2022-09-26)
   or one low-scoring women's game, read by hand.
4. Completeness: table above.
5. Spot checks from memory, all matching: Women's World Cup finals 2014 (United States 77-64 Spain), 2018 (73-56
   Australia); ACB finals 2012 game 5 (Barcelona 73-69 Real Madrid) and 2015 game 3 (Real Madrid 90-85 at Barcelona);
   BBL 2013 (Bamberg 91-88 Oldenburg), 2014 (Bayern 75-62 at Alba), 2020 (Alba 75-74 Ludwigsburg); LBA 2014 game 7
   (Milano 74-67 Siena) and 2019 game 7 (Venezia 87-61 Sassari); Greek final 2012 game 5 (Olympiacos 82-76
   Panathinaikos); EuroLeague Women finals 2012 (Ros Casares 65-52 Rivas) and 2024 (Fenerbahce 106-73 Villeneuve
   d'Ascq); Asian Games finals 2014 (South Korea 79-77 Iran) and 2023 (Philippines 70-60 Jordan); PBA 2016 (Ginebra
   91-88 Meralco) and 2018 (Magnolia 102-86 Alaska); WNBL Grand Finals 2020 (Southside 99-82 Townsville) and 2024
   game 3 (Southside 115-81 Perth); LKL 2013 final (Zalgiris 4-0); Philippines 53-89 Australia, 2018-07-02; NBA
   pre-season Golden State 96-87 Washington (2022-09-30) and Minnesota 111-99 Dallas (2023-10-05).
   Not checkable from memory: most qualifier group games, Asia Cup pre-qualifiers, 2026 rows, LNBP, ABA play-offs.

## Things to know before using the rows

- A mistyped year on a Wikipedia page cannot be detected unless it falls outside the page's season. The ACB case
  shows it happens.
- Japan B.LEAGUE Premier / ONE: the cached "B.League" page says B1 is *renamed* B.League Premier from 2026-27. B1
  results for 2016-2026 were not mapped to that scope and Wikipedia has no dated B1 boxes anyway. If the owner
  wants B1 counted as the same competition, 2016-2025 become real gaps instead of not-held years.
- FIBA Asia Cup Pre-Qualifiers "not held" years rest on the three cycle pages, not on FIBA.
- Never fetched because no Wikipedia season pages with results are known: Algeria Super Division, Czech women's
  1. liga, El Salvador LMB, Finland I Divisioona A, women's friendlies. They stay open as before.
- `python3 -I normalize.py`, then `make_reports.py`, then `checks.py` rebuild everything from the cache; two runs
  give the same `matches.csv`.
