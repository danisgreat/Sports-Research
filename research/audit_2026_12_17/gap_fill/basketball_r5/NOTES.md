# basketball_r5 — fifth pass, 17 Dec 2026

Scopes: Basketball/Algeria Super Division, Basketball/China NBL, Basketball/El Salvador LMB (2011-2026, 48 scope-years).
Before this pass all 48 were open (rounds 1-4 found nothing: not on Flashscore or ESPN).

Result: **2,961 dated rows** in `~/sports_private_data/audit_20261217/gap_fill/basketball_r5/matches.csv`;
**33 scope-years now hold dated games**, 7 scope-years closed as not held / no game in window, 8 still open (`still_open.csv`).

## Files

| file | what |
|---|---|
| `capture.py` | cached fetcher (`capture.py <source_id> <url>...`, plus `cba`, `radioalgerie`, `genius` crawls); every response cached in `raw/<source_id>/`, receipts in `raw/receipts.csv` |
| `render.js` | headless render used once on latinbasket to check whether the encoded text is decoded by the page (it is not: it is font-encoded) — no rows come from it |
| `news_extract.py` | turns cached press articles into `news_rows_<source>.csv` (private). Holds the hand-checked date annotations, one line per article, with the exact phrase used |
| `normalize.py` | raw cache + news rows -> `matches.csv`, `undated.csv`, `excluded.csv` (private). Run `python3 -I news_extract.py && python3 -I normalize.py` |
| `checks.py` | duplicate/window/score checks, `crosscheck.csv`, `conflicts.csv`, `coverage.csv` |
| `make_sources.py` | `sources.csv` |

## Sources

| source_id | type | what it gives |
|---|---|---|
| `cba_datahub` | original | Chinese Basketball Association site, JSON the NBL pages load (`/datahub/cbamatch/games/matchschedules?competitionId=58...`). Every NBL game of seasons 2020 to 2026-27 with date, home/away and final score. Plain unsigned GETs. |
| `genius_fabb` | original | Algerian federation (FABB) results hosted by Genius Sports, plain HTML. Only competitions 2025-26 and 2026-27 exist there. The headless browser gets a CloudFront 403 there, so it was not used; plain requests answer 200. |
| `wikipedia_en` | secondary | Algerian season pages 2011-12 to 2014-15, 2017-18, 2023-24 to 2026-27 (others 404). Results matrices give `score day Mon round`; the year is taken from the season (Aug-Dec = first year). Older pages also have day lists and game boxes. |
| `wikipedia_zh` | secondary | `<year>年全国男子篮球联赛` pages for 2011-2016; game tables with dates for 2011-2014 only. |
| `radioalgerie` | secondary | Radio Algérienne/APS matchday reports, Dec 2021 to Jun 2024 and Jun 2026 (74 articles from the Super Division tag). |
| `algerie360` | secondary | APS reports on algerie360.com (WordPress public JSON), selected 2015-2019 matchdays. |
| `china_news` | secondary | Sina and Sohu round recaps (Sohu account 461606 is the NBL's own), 2016-2019. |
| `elsalvador_news` | secondary | lapagina.com.sv / elsalvador.com (WordPress JSON) / diario.elmundo.sv single-game reports, 2021-2026. |

Not used: **latinbasket.com** (El Salvador LMB). Its schedule page shows the scores in clear text, but dates and team names are
deliberately encoded (class `enc`, a substitution font). The page's script does not decode them either. The box scores need a
subscription. I treated this as a technical barrier: nothing was decoded, and the dates in the box-score link names were not used to
get round the encoding. If the owner decides that reading those link names is acceptable, a full LMB history (2015-2026) is there.
afrobasket/asia-basket are the same platform. web.archive.org reset the connection (not used). Sofascore, sportscore, aiscore,
scoreaxis and proballers answered 403 (stopped). Baidu Baike answered 403.

## Rules applied to the rows

- Dates: datahub and Genius give the local date. Wikipedia matrix dates are day+month with the year from the season.
  Where a page prints a year that contradicts its season (the 2012-13 and 2013-14 pages print "2017"), the season year is used only
  if the printed weekday confirms it (e.g. "Fri, 29 March 2017" -> 2013-03-29, a Friday). Otherwise the row goes to `undated.csv`.
  Eight 2017-18 play-off games whose printed weekday does not fit the printed date ("Fri, 24 May 2018" was a Thursday) are undated.
- Press rows: only games whose playing day is stated ("disputée mardi dernier", "ce samedi", "anoche" in a morning edition,
  "北京时间6月10日消息…展开首轮角逐") are kept. The date is that weekday counted back from the printed publication date. The phrase used is
  in `source_ref`. Rows from articles that only say "ce week-end" are not kept, with one exception: the first round of 2021-22
  (3-4 Dec 2021), where the official day-by-day programme published two days earlier gives the day. This is a scheduled day, and it says so in `source_ref`.
- Home side: from the list order of federation results ("A - B 78 - 56"), or "à domicile/chez lui/local/主场/en casa", or a named home venue.
  For two Salvadoran games and two 2015 Algerian games the home side comes from the home-first score order ("se impuso por 61-64 a Lobos").
  Neutral-venue tournament games (Tournoi des As 2022 and 2023, 2016 and 2019 finals at neutral halls) have `neutral=1`, in the order of the programme or report.
- Left out (`excluded.csv`): 34 forfeits awarded 20-0, 13 unfinished or scheduled NBL games, 57 games of the 2011 NBL season (ended before the window),
  and 11 NBL rows outside the window. Five press rows whose list and text disagree (or whose score is not a played score) are left out (in `conflicts.csv`).
- `endpoint` = `FINAL_INCL_OT` everywhere (all sources give the final including overtime).

## How complete each filled year is

| scope | year | rows | assessment |
|---|---|---|---|
| Algeria | 2013 | 25 | partial: 2012-13 play-offs, play-down and final (Mar-May). Group-phase games are undated on the page. Oct-Dec 2013 is missing. |
| Algeria | 2014 | 29 | partial: 2013-14 play-offs and final (Feb-May). Group phase undated. |
| Algeria | 2015 | 13 | partial: 2014-15 final (3) and 10 games from Oct-Dec 2015 |
| Algeria | 2016 | 5 | partial |
| Algeria | 2017 | 87 | Oct-Dec part of the 2017-18 season. Looks complete for those months. |
| Algeria | 2018 | 178 | Jan-May 2018 (regular season, play-offs, play-down, final). Close to complete, less 8 undated games. Oct-Dec 2018 is missing. |
| Algeria | 2019 | 18 | partial (two matchdays, a rescheduled game, the final, one Nov 2019 game) |
| Algeria | 2021 | 7 | partial: 1st round (3-4 Dec 2021) only |
| Algeria | 2022 | 76 | partial, about half: Mar-Jun 2022 play-offs and Tournoi des As, Oct-Dec 2022 |
| Algeria | 2023 | 72 | partial: Jan-Jun from press (20), Oct-Dec from Wikipedia (52, looks complete) |
| Algeria | 2024 | 252 | complete (2023-24 regular season 240 less forfeits, play-offs, play-down, finals; Oct-Dec 2024) |
| Algeria | 2025 | 284 + 111 | complete in Wikipedia; Genius has Sep-Dec 2025 |
| Algeria | 2026 | 173 + 177 | complete to 15 Dec in both |
| China NBL | 2012 | 163 | complete (A group 90 + play-offs 18 + B group) |
| China NBL | 2013 | 108 | complete A group (90 + 18). The qualification tournament is a matrix without dates (not used). |
| China NBL | 2014 | 116 | complete (90 + 18 + qualification 8) |
| China NBL | 2016, 2017, 2019 | 1, 7, 1 | single games or rounds from press |
| China NBL | 2018 | 29 | four rounds and final game 1 from the NBL's own Sohu recaps |
| China NBL | 2020-2026 | 110/198/12/221/150/117/213 | complete per the official datahub, less forfeits (Haikou Sea Horse withdrew in 2023) |
| El Salvador LMB | 2021-2026 | 1/1/2/2/1/1 | token coverage: single press-reported games with explicit day and home side |

Calendar notes: the NBL was a summer league until 2024. The 2020 and 2022 seasons were played in winter (Oct 2020-Jan 2021,
Dec 2022-Feb 2023, COVID). From 2025-26 the league plays Oct/Nov-Apr. The two repository games that prompted these scopes are in the data:
NBL 2026-12-15 合肥狂风 95-90 重庆苏科雄狮 (Hefei v the relocated Yannan Suke) and Algeria 2026-10-16 USM Blida 75-55 CSC Djasr Kasentina (in both Wikipedia and Genius).

## Cross-checks

- **Algeria, Genius (official) v en.wikipedia, 2025-26 and 2026-27:** 283 games paired by mapped team names. 279 agree on score and
  date (within 1 day), which is 98.6%. 4 agree on score but differ by 2-3 days in date (`conflicts.csv`, not settled; one of them is the 29 March / 1 April
  2026 play-off qualifier). One more agrees on score where Wikipedia prints no day. 4 Genius games are missing from the Wikipedia matrix. The team-name mapping
  (16 clubs, full Arabic-transliterated names v short names) was derived from the pairs, and no pair mapped two ways.
- **Algeria, Radio Algérie v Wikipedia 2023-24 and 2026:** 5 of 5 agree (date, teams, score). **algerie360 v Wikipedia 2017-18:** 1 of 1 agrees (GSP 56-60 WOB, 6 Feb 2018).
- There are no earlier-pass rows for these scopes in `combined.csv`, so there is no comparison with earlier passes.
- **Single-source scope-years:** Algeria 2013, 2014, 2017, 2018, 2024 (Wikipedia only); 2015, 2016, 2019 (algerie360, plus Wikipedia for the 2015 final);
  2021, 2022 (Radio Algérie only); 2023 (Radio Algérie + Wikipedia, different months). All China NBL years (zh.wikipedia 2012-14; press 2016-19; datahub 2020-26).
  All El Salvador years.

## Checks

1. No duplicate (scope, date, home, away, source_id). 2. All dates 2011-12-16..2026-12-15. 3. All scores numeric, non-negative (forfeits removed).
4. Completeness: see table above.
5. Spot checks against my own knowledge, all consistent: GS Pétroliers won the 2018-19 Algerian final over NB Staouéli (102-68 here). CRB Dar Beida won its
   first title in 2016 (65-53 first-leg win here). NB Staouéli won the 2021-22 Tournoi des As. USM Alger won in 2023. WO Boufarik beat TRA Draria in the 2024 final.
   Shaanxi Xinda won the NBL in 2017 and 2018 (2018 final game 1 115-80 here). Hong Kong Bulls won NBL titles in 2024, 2025 and 2025-26 (zh.wikipedia: 3 titles; datahub finals agree).
   Metapán won the LMB Apertura 2026 (85-60 deciding game here). I found no mismatch, but these checks are coarse.

## Suspicious / for the owner

- Wikipedia's Algerian pages are inconsistent: wrong years on old pages, an impossible weekday in 2017-18, and a 2-3 day date drift against Genius in 4 of 283 games. Treat Wikipedia-only Algerian dates as ±3 days at worst.
- Radio Algérie result lists disagree with their own text in 4 places (left out). Odd but consistent scores are kept as printed (NA Hussein Dey 25-50 NB Staouéli, CR Béni Saf 30-63 USM Alger).
- The El Salvador press calls the May 2023 tournament "Apertura 2023", while en.wikipedia calls Santa Tecla's 3-0 over Cojute "2023 Clausura". Dates are unaffected.
- Press-based China 2018 rounds 14/16/17 use the recap's dateline ("…7月11日消息…结束第14轮角逐") as the game day. NBL rounds were single-evening rounds, but this is an assumption, stated in `source_ref`.
