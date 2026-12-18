# Tennis bulk stats: ATP and WTA tour-level singles 2021-2026 (retrieved 6 December 2026)

## Sources and audit answers (ml.source_audit before each host/path type; AUDIT_LOG.csv)
| source | host | claude_agent | script (bulk reader) | used? |
|---|---|---|---|---|
| TennisExplorer /calendar/, /<tournament>/<year>/<tour>/, /player/ | www.tennisexplorer.com | ALLOWED | ALLOWED | yes |
| Tennis Abstract /jsmatches/, /jsfrags/ (match stats) | www.tennisabstract.com | BLOCKED | BLOCKED | no |
| Tennis Abstract /current/ tournament pages | www.tennisabstract.com | ALLOWED | ALLOWED | no: they carry forecast/win-probability tables (predictions, rule 3) and the per-match stats load from the blocked /jsmatches/ path |
| ESPN Australia /tennis/scoreboard, /tennis/player, /tennis/draw | www.espn.com.au | ALLOWED | BLOCKED (robots.txt disallows `anthropic-ai` site-wide) | no: bulk download = SCRIPT reader under the repository's audit module (see soccer/american_football README) |
| ESPN Australia /tennis/scoreboard/_/date/ | www.espn.com.au | BLOCKED | BLOCKED | no |
| wtatennis.com pages | www.wtatennis.com | ALLOWED | ALLOWED | not used (data comes from api.wtatennis.com: RULES_UNKNOWN) |
| atptour.com, ultimatetennisstatistics.com, flashscore, sofascore | | refused / RULES_UNKNOWN | | no |
| Jeff Sackmann GitHub repositories | raw.githubusercontent.com | | | 404 (as briefed) |

**Odds handling (rule 3):** TennisExplorer result and player pages show bookmaker odds in table cells of class `course` / `course best-betrate`. Every page was cleaned in memory before it was stored: all
td/th/span/div/a elements whose class contains course, bet, odd or bookm, every /redirect/ bookmaker link and every script mentioning odds were removed (scripts/te_common.py). raw/ holds only the cleaned
page. RECEIPTS.csv keeps the sha256 of the original body and SANITIZED.csv the sha256 of the stored one. No odds value was parsed, printed or stored. A scan of all 1,980 stored pages finds no odds markup
(only links to tournament websites remain).

## Tables (data/)
- matches.csv: one row per main-draw singles match: tour, season, tournament, tier, surface, round, date, start time as written (the site's default display, believed to be Central European time; not converted),
  TennisExplorer match id, winner and loser (name, player id, seed/entry: number, WC, Q, LL), sets won, set scores (tiebreak points of the set loser in brackets), best of, status.
  Status: completed 29387, walkover_or_unplayed 245, incomplete_retirement_inferred 923. Retirements are **inferred** (winner listed first but did not win the required sets); TennisExplorer's results table does not say ret. or w/o explicitly.
- tournaments.csv: each tour-level event with tier, start date, surface, prize money, draw size, champion, match count.
- players.csv: 1263 players who appear in matches.csv: name, country, birth date, height, weight, plays (hand), sex, rank (current/highest at retrieval). Fill: birth date 1,209, height 725, hand 1,261 of 1,263.
- _excluded_events.csv: 5022 calendar entries left out (challengers, WTA 125, ITF, exhibitions, team events such as United Cup/Davis Cup/BJK Cup/Laver Cup, Olympics, Next Gen Finals).

Tour-level selection and **tier are inferred** from the calendar: name filter for non-tour events, minimum prize money (ATP 350,000; WTA 190,000 in the listed currency), draw >= 28 or an 8-player finals event.
Grand Slams by name; Finals by draw <= 12 and prize >= 4 million; ATP 1000 >= 4.5 million, ATP 500 >= 1.4 million; WTA 1000 >= 2 million, WTA 500 >= 600,000. Labels with "(inferred)" can be wrong near the
thresholds, mainly in 2021 when prize money was cut.

| tour | tier | events |
|---|---|---:|
| ATP | 250 (inferred) | 215 |
| ATP | 500 (inferred) | 84 |
| ATP | Grand Slam | 24 |
| ATP | Masters 1000 (inferred) | 46 |
| ATP | Tour Finals | 6 |
| WTA | Grand Slam | 24 |
| WTA | Tour Finals | 6 |
| WTA | WTA 1000 (inferred) | 53 |
| WTA | WTA 250 (inferred) | 170 |
| WTA | WTA 500 (inferred) | 77 |

## Coverage
| table | competition | season | rows | first date | last date |
|---|---|---|---:|---|---|
| matches.csv | ATP | 2021 | 2380 | 2021-01-07 | 2021-11-21 |
| matches.csv | ATP | 2022 | 2632 | 2022-01-03 | 2022-11-20 |
| matches.csv | ATP | 2023 | 2703 | 2023-01-01 | 2023-11-19 |
| matches.csv | ATP | 2024 | 2703 | 2023-12-31 | 2024-11-17 |
| matches.csv | ATP | 2025 | 2644 | 2024-12-29 | 2025-11-16 |
| matches.csv | ATP | 2026 | 2601 | 2026-01-04 | 2026-11-22 |
| matches.csv | WTA | 2021 | 2239 | 2021-01-06 | 2021-11-18 |
| matches.csv | WTA | 2022 | 2369 | 2022-01-03 | 2022-11-08 |
| matches.csv | WTA | 2023 | 2476 | 2023-01-01 | 2023-11-06 |
| matches.csv | WTA | 2024 | 2490 | 2023-12-31 | 2024-11-09 |
| matches.csv | WTA | 2025 | 2598 | 2024-12-29 | 2025-11-08 |
| matches.csv | WTA | 2026 | 2720 | 2026-01-04 | 2026-11-15 |
| tournaments.csv | ATP | 2021 | 58 |  |  |
| tournaments.csv | ATP | 2022 | 68 |  |  |
| tournaments.csv | ATP | 2023 | 65 |  |  |
| tournaments.csv | ATP | 2024 | 65 |  |  |
| tournaments.csv | ATP | 2025 | 60 |  |  |
| tournaments.csv | ATP | 2026 | 59 |  |  |
| tournaments.csv | WTA | 2021 | 48 |  |  |
| tournaments.csv | WTA | 2022 | 55 |  |  |
| tournaments.csv | WTA | 2023 | 56 |  |  |
| tournaments.csv | WTA | 2024 | 55 |  |  |
| tournaments.csv | WTA | 2025 | 56 |  |  |
| tournaments.csv | WTA | 2026 | 60 |  |  |

2026 runs to the end of the season (last match 2026-11-22 for ATP Finals); the tours have no tour-level events after that.

## Not covered and why
- Match statistics (aces, double faults, serve points, break points): no permitted source. TennisExplorer has none; Tennis Abstract's stats paths are robots-blocked; ESPN refused for the bulk reader; atptour.com refused; api.wtatennis.com RULES_UNKNOWN.
- Explicit retirement / walkover flags: inferred, see above.
- Qualifying draws, doubles, Olympics, United Cup and other team events: out of scope or excluded.
- players.csv height missing for 538 players and birth date for 54 (not shown on their pages).

## Licence / terms
TennisExplorer's /terms-of-use/ page is disallowed in its robots.txt, so it was not read. Treat the data as personal research use with attribution to tennisexplorer.com.

Total folder size: 54M.

## Extra fields (12 Dec 2026)
The saved TennisExplorer player pages (raw/tennisexplorer/players, 1,263 pages, already odds-cleaned) hold four blocks that players.csv does not carry; they are now NEW side tables written by `scripts/extract_te_player_extra.py` (about 10 s; rebuild: `cd tennis && python3 -I scripts/extract_te_player_extra.py`). Earlier files copied in `data_prev_extra_1212/`. Values as printed, no derived stats; provenance columns source_url / source_file / retrieved_at (RECEIPTS.csv) on every row. The tournament pages hold nothing beyond matches.csv / tournaments.csv (the H2H and odds-adjacent sidebar blocks are not read).
| table | rows | content |
|---|---:|---|
| te_player_year_records (.gz) | 41,397 | 'Player's record': W/L per year and surface (summary, clay, hard, indoors, grass, not set) for singles, doubles and mixed doubles; text as printed plus wins / losses integers; 'Summary' row = all years |
| te_player_titles (.gz) | 51,689 | titles: per-year counts (main / lower level), per-title rows (surface, prize text, tournament, tournament path) and Total rows, for singles, doubles, mixed |
| te_player_injuries | 11,841 | Injuries table: period, tournament, country code, reason (retired / walkover / retired with a reason), hover text (score as written) |
| te_player_season_matches (.gz) | 65,220 | 'Played matches - 2026' tabs: singles 48,377, doubles 16,455, mixed 388 rows incl. challengers/ITF events that matches.csv leaves out; date as dd.mm., surface, both sides, which side is the page player, round, score text, TennisExplorer match id |
Checks: each year's Summary cell = sum of the surface cells (34,104 rows, 0 differences); Summary row = sum of the year rows (17,586, 0 differences); title year counts = Total row (4,682, 0) and = number of listed title rows (23,668, 0); 2026 singles match rows vs W+L of the 2026 record: 989 players compared, equal for all 989 once the 301 rows with an empty score (walkovers / unplayed) are left out; latest injury date 2026-12-06; hand spot-check 20 rows 20/20. All files are under 2.8 MB.
