# AFL (Australian rules football) round 2 (started 9 December 2026)

New sport, nothing before this folder. Raw pages only (gzip in raw/, hashes in RECEIPTS.csv); no derived tables.

## Working sources (script audit ALLOWED / NO_RULES_FILE)
- afltables.com (NO_RULES_FILE): AFL season page (every game, quarter scores, venue, crowd), season player-stats and crowds
  pages, and every game page (quarter scores, field umpires, scoring progression, full player lines: KI MK HB DI GL BH HO TK
  RB IF CL CG FF FA BR CP UP CM MI 1% BO GA %P, both teams). Seasons 2026 down to 2021. Script scripts/crawl_afltables.py,
  launcher run_afltables.sh, log afltables.log, index data/afltables_games_index.csv.
- en.wikipedia.org (/wiki/ pages only; /w/api.php is BLOCKED): season articles for AFL, AFLW (incl. 2022 season 7), VFL, VFLW,
  SANFL, WAFL, WAFLW, QAFL (2023-26), NTFL (2020-21 to 2025-26), Tasmanian State League 2021, SANFLW 2021, plus general
  articles (Talent League, AFL International Cup, etc.). Script scripts/crawl_wikipedia.py, index data/wikipedia_pages_index.csv
  (every title tried with its HTTP status).

## Workaround files (source_type=workaround; owner rule: original first, mirrors only to fill gaps, never bypass a block)
- github.com/akareen/AFL-Data-Analysis via raw.githubusercontent.com (branch main; commit sha not retrievable because
  api.github.com is RULES_UNKNOWN; retrieved 2026-12-09; licence MIT, Copyright 2023 Adam Kareen). Original provider:
  afltables.com. Saved: LICENSE, README.md, data/matches/matches_2021..2025.csv (quarter scores, venue, crowd; 2025 file is
  partial, 2026 file does not exist). Listed in data/workaround_index.csv (source_type column). AFL Tables itself is reachable,
  so these are a cross-check and fallback, not the primary data. The mirror's odds files were never requested.
- No GitHub or other mirror was found for AFLW, VFL, VFLW, SANFL, WAFL, Talent League etc.; footywire (the original for AFLW
  match stats) is challenge-blocked and is not bypassed. fitzRoy has no data files. Other mirror repos cannot be searched
  (api.github.com and github.com are RULES_UNKNOWN), so none were guessed.

## Not usable (see SOURCES_TRIED.csv, STOPPED_HOSTS.txt)
- footywire.com: Cloudflare Turnstile challenge (503) on match list and match statistics: stopped, not worked around.
- afl.com.au pages carry no match data (loaded from RULES_UNKNOWN API hosts); aflapi/api.afl.com.au, Squiggle, VFL, SANFL,
  WAFL, Talent League, QAFL/NTFL, AFL International Cup sites: RULES_UNKNOWN. espn.com.au: BLOCKED.
- akareen/AFL-Data-Analysis (GitHub): same upstream as AFL Tables and ships odds files; not used.

## Gaps
- AFLW, VFL, VFLW, SANFL, WAFL, WAFLW, QAFL, state leagues: season articles only (results/ladders/finals as Wikipedia
  publishes them); no per-game player/team stats from any permitted source.
- Coates Talent League, Talent League Girls, SANFLW 2022-26, TSL 2022+, AFL International Cup editions: no Wikipedia season
  pages found (404 on title variants) and the official sites are RULES_UNKNOWN: no permitted source.

## Coverage
See COVERAGE_TARGETS.csv (regenerate with `python3 -I scripts/coverage_targets.py`, counts files saved only).
Resume downloads: `cd <this folder> && nohup ./run_afltables.sh >/dev/null 2>&1 &` (idempotent; skips saved URLs).

## 10 December 2026 addendum (verification, post-season, stops)
- **AFL Tables crawl verified complete.** The 9 Dec COVERAGE_TARGETS.csv ("2025: 39 of 216 saved, downloader still running") was written while the crawl was still running and was stale. Actual files: 1,280 game pages in raw/ (2026: 218, 2025: 216, 2024: 216, 2023: 216, 2022: 207, 2021: 207) = exactly the games listed on each season page, all HTTP 200, none missing. Last game saved: the 2026 Grand Final, Fremantle v Brisbane Lions, 26 Sep 2026, M.C.G. (Brisbane Lions won by 7 pts). The downloader was NOT restarted (nothing missing).
- **Post-season added** (scripts/crawl_afltables_extras.py, log afltables_extras.log): Brownlow Medal index, final tally, round-by-round (2021-2026; 2026 winner Nick Daicos, 47 votes, per the saved page) plus season all-player stats pages (stats/<y>a.html) and team game-by-game pages (stats/<y>t.html). AFL Tables carries no draft or other award pages.
- **Draft / AFLW fixtures on afl.com.au**: pages pass the audit (ALLOWED) but their data comes from api.afl.com.au / aflapi.afl.com.au (RULES_UNKNOWN). Rendered once in headless Chromium with every non-www.afl.com.au request aborted (browser_r2/scripts/render_afl_com_au.js, output raw_browser/): only navigation and news headlines, no draft order, no AFLW fixtures. Nothing stored as data; none from a permitted source.
- **en.wikipedia.org is a HARD STOP** (HTTP 429 in the tennis crawl, 9 Dec): run_wikipedia.sh and scripts/crawl_wikipedia.py now exit immediately. The 55 Wikipedia season/general pages saved on 9 Dec are kept; no new Wikipedia fetches. footywire.com stays stopped (only its robots.txt was read by the audit helper).
- No permitted non-Wikipedia source for AFLW 2026, VFL/VFLW, SANFL/SANFLW, WAFL/WAFLW, QAFL, NTFL, TSL, Coates Talent League / Talent League Girls, AFL International Cup: all official hosts RULES_UNKNOWN (re-audited 10 Dec). Only the 9 Dec Wikipedia season articles exist for them (see COVERAGE_TARGETS.csv).
- COVERAGE_TARGETS.csv regenerated 10 Dec from the actual files (`python3 -I scripts/coverage_targets.py`; previous version kept as scripts/coverage_targets_v1_9dec.py).

## 10 December 2026, gap-fill with the newly reachable official hosts (container network opened)
- **aflapi.afl.com.au /afl/v2 (robots NO_RULES_FILE, no token; source_type=original)**: `scripts/fetch_aflapi.py`, log `aflapi.log`, raw + RECEIPTS in `official_1210/`. Competitions, comp seasons and every match (round, teams, goals/behinds/total, venue with timezone, UTC start, status) for AFL, AFL preseason, **AFLW 2021-2026 (2026: 117 games to 2026-11-27)**, **VFL 2021-2026**, **VFLW 2021-2026**, **SANFL 2022-2026** (no 2021 season in the feed), **WAFL 2021-2025** (the 2026 season exists but lists 0 matches), Talent League boys/girls 2021-2026 (renames NAB League -> Coates -> Talent League), U18 national championships 2024-26, AFL Origin / Indigenous All Stars. The feed has no quarter scores and no player stats (those come from api.afl.com.au, 403 refused, untouched).
- **Squiggle public API (api.squiggle.com.au, ALLOWED)**: `scripts/fetch_squiggle.py`, 18 requests (q=games, q=standings, q=teams for 2021-2026, 2.5 s apart). q=tips/ladder/power/sources (model predictions) never requested. Game counts equal AFL Tables exactly for every season (207, 207, 216, 216, 216, 218; all complete, last game 2026-09-26). Squiggle's terms want a contact email in the User-Agent; none was sent because this job carries no project mailbox (a descriptive generic agent only). Supply one before any larger Squiggle use.
- **WAFL (www.wafl.com.au, ALLOWED)**: 2026 League per-game pages `/match/league-<home>-v-<away>-<round>-2026` (Nuxt payload with per-player Champion Data stats; slug pattern verified; 96 games built from the 2026 fixtures-and-results page), plus `/fixtures-and-results`, `/stats/players`, `/stats/clubs`. `scripts/fetch_wafl.py`, log `wafl.log`. Earlier years have no stable URL (year selector is client-side; `?season=<uuid>` did not change the page, not tried further). WAFLW and other grades not requested.
- vfl.com.au and sanfl.com.au pages are shells without fixture or stat tables in the HTML (VFL/SANFL results come from aflapi instead). api.afl.com.au 403, footywire, en.wikipedia.org stay stopped; zenodo.org robots BLOCKED_FOR_AI, not fetched.
- COVERAGE_TARGETS.csv regenerated with `python3 -I scripts/coverage_targets.py` (now counts the official feeds). Still without permitted per-game data: SANFLW, WAFLW, QAFL/NTFL/TSL, and player/team match stats for AFLW, VFL, VFLW, SANFL, Talent League.

## Official-extras extract tables (10 Dec 2026)
data/ had no tables for these sources before this step (only afltables/wikipedia/workaround indexes). Built by `python3 -I scripts/extract_afl_official.py` from official_1210/raw + RECEIPTS.csv (reads disk only, re-runnable). Every row has source_url, source_file, retrieved_at. Values as given; field names with odds/price/ticket/fantasy/predict/tip/streaming/travel/k2k are dropped by name (aflapi metadata ticket_link, travel_link, k2k_link, sold_out, free_entry). No Squiggle tips, predictions, ladder projections or power rankings exist in raw or tables.
| table | rows | source (source_type) | columns |
|---|---|---|---|
| data/aflapi_matches.csv.gz | 6,046 unique matches (100 duplicate rows from an overlapping AFLW 2026 page dropped; identical) | aflapi.afl.com.au /afl/v2 (original) | match_id, provider_id, competition_id/_name, comp_season_* (id, provider_id, name, short_name, current_round_number), round_* (id, provider_id, name, abbreviation, number, utc_start/end_time, bye_team_names), utc_start_time, status, home/away_team_* (id, provider_id, name, abbreviation, nickname, team_type, club_*), home/away_goals, _behinds, _super_goals, _total_score, venue_* (id, provider_id, name, abbreviation, location, state, timezone, land_owner), metadata_finals_match_label, metadata_prematch_label |
| data/wafl2026_matches.csv | 96 | www.wafl.com.au 2026 League match pages (original) | match_id (uuid), slug, match, start_datetime, season/competition/round/home/away/venue id, name, slug, league_id, home/away_1..4_goals and _behinds (cumulative per quarter as given), home/away_4_total, attendees, completed, bye, live, live_manual, provider |
| data/wafl2026_player_stats.csv | 4,416 (23 per side) | same | match_id, slug, round_name, side, team_name, row_order, stat_row_id, player_id, first, last, number, player_first/_last/_slug/_number, kicks, handballs, disposals, marks, hitouts, tackles, inside_50s, shepherds, spoils, smothers, 50m_penalties, frees_for, frees_against, goals, behinds, contested_possessions, uncontested_possessions, contested_marks, uncontested_marks, clearances, best, reported |
| data/wafl2026_team_totals.csv | 192 | same | match_id, slug, round_name, side, team_name, kicks, handballs, marks, tackles, hitouts, frees_for, frees_against, inside_50s, shepherds, spoils, smothers, 50m_penalties, goals, behinds, disposals |
| data/squiggle_games.csv | 1,280 (2021 207, 2022 207, 2023-25 216, 2026 218) | api.squiggle.com.au q=games | query_year + Squiggle fields as given (id, round, roundname, date, localtime, tz, unixtime, hteam/ateam(+id), hgoals, hbehinds, hscore, agoals, abehinds, ascore, winner, winnerteamid, venue, is_final, is_grand_final, complete, timestr, updated, year) |
| data/squiggle_standings.csv | 108 | api.squiggle.com.au q=standings | query_year, id, name, rank, played, wins, losses, draws, pts, for, against, percentage, goals_for/against, behinds_for/against |
| data/squiggle_teams.csv | 108 | api.squiggle.com.au q=teams | query_year, id, name, abbrev, logo, debut, retirement |
Checks and gaps:
- aflapi rows per comp season equal each page's numEntries for all 66 comp-season pages (65 with matches; WAFL 2026 lists 0) and the counts in aflapi.log. Status: 5,937 CONCLUDED, 41 CANCELLED, 30 SCHEDULED, 21 PLACEHOLDER, 17 POSTPONED (mostly 2021 VFL and NAB League, COVID). The 96 2021 WAFL matches are CONCLUDED but carry no score. No SANFL 2021 and no WAFL 2026 matches in the feed.
- WAFL: all 96 games on the 2026 fixtures page saved and parsed, all completed. The page's quarter behinds (e.g. home_4_behinds) can exceed the team-total behinds (rushed behinds are not credited to players); both kept as given. form, head2head, averages, past_matches, live_statistics were empty on every page and are not written.
- Squiggle vs aflapi AFL Premiership: per-season counts equal (207, 207, 216, 216, 216, 218). 1,275 of 1,280 games match on UTC start and both totals. 4 have equal scores but different start times (2024 R24 Richmond v Gold Coast, Hawthorn v North Melbourne, Brisbane v Essendon; 2025 R23 Fremantle v Brisbane). 1 score differs: 2026 R24 Essendon v Port Adelaide, Squiggle Port Adelaide 16.8 (104), aflapi 16.9 (105).

## Extra fields (12 Dec 2026)
Raw-only fields found in the saved files and added as NEW tables (existing tables untouched; copy of the earlier data/ files in `data_prev_extra_1212/`). Extraction only: values as printed by the source, no derived stats. Script: `scripts/extract_afltables.py` (about 25-45 s; `--games-only` skips the season pages). Rebuild: `cd afl_r2 && python3 -I scripts/extract_afltables.py`.
Source: AFL Tables (afltables.com) game pages 2021-2026 (1,280 games) and season pages (season, all-players totals, team pages, Brownlow, crowds), read from `raw/afltables.com_afl_*` with source_url / source_file / retrieved_at taken from RECEIPTS.csv on every row.

| table | rows | content |
|---|---:|---|
| afltables_games | 1,280 | one row per game: date, round, venue, attendance (blank for 37 games where the page prints none), final and per-quarter cumulative goals/behinds/totals, quarter margins text, umpires text, rushed behinds, biggest lead text, game time, previous/next game code |
| afltables_team_quarters | 10,240 | team x quarter cumulative goals, behinds, score |
| afltables_umpires | 3,840 | game umpires as listed |
| afltables_player_stats (.gz) | 58,880 | 23 match statistics per player-game (KI MK HB DI GL BH HO TK RB IF CL CG FF FA BR CP UP CM MI 1% BO GA, %P, sub on/off flag from the arrows) |
| afltables_team_totals | 7,379 | Totals / Opposition / Rushed rows of each game page (301 team-games have no Rushed row, as printed) |
| afltables_player_details (.gz) | 58,880 | player page text: age, career games, team games, career goals (text, "←" kept as printed) |
| afltables_scoring_progression (.gz) | 59,013 | every scoring event with running score |
| afltables_season_games | 1,280 | season page game list (round, date, teams, scores, venue, crowd) |
| afltables_crowds, afltables_crowds_other_tables | 108 / 557 | crowd tables |
| afltables_brownlow, afltables_brownlow_rbr_votes | 1,175 / 3,672 | Brownlow totals and round-by-round votes |
| afltables_season_player_totals (.gz) | 8,032 | team-page and all-player tables (table_kind column: team_players_totals / all_players_totals / all_players_averages) |
| afltables_season_team_totals | 228 | team totals by season |
| afltables_team_game_stats | 2,560 | for/against game-by-game team statistics (the two page tables per team merged by game code) |
Skipped (not stats / banned): aflapi ticket_link, travel_link, k2k_link, sold_out, free_entry; Squiggle tips and any prediction field; round bye lists are already in the text columns of aflapi.
Checks (all printed or re-run in the scratch checks): player stat sums = Totals row for all 22 columns over 2,560 team-games (behinds: players + rushed = Totals = final), Opposition = other team's Totals (2,560, 0 differences), goals x 6 + behinds = total, scoring progression ends at the final score (1,280/1,280) and at each quarter score (7,680, 0 differences), team_game_stats 'for' = player sums (2,560), season page vs game pages (1,280, 0 differences), Brownlow total = sum of round votes (1,175), season player totals = sum of game pages for GM, kicks, marks, handballs, disposals, goals, behinds, tackles, clearances (4,016, 0 differences), crowd totals = sum of per-game attendance (108). Cross-source: 1,279 of 1,280 games agree with Squiggle on date and both totals; the exception is 2026 R24 Essendon v Port Adelaide (AFL Tables 95-105 = aflapi 105; Squiggle has Port 104, kept as recorded). Hand spot-check of 20 random rows per table against the raw HTML: player_stats 20/20, games 20/20, player_details 20/20, scoring_progression 19/20 (the miss was a checker bug, row verified by hand).
All files are under 2.2 MB.

## Gap fill (12 Dec 2026)
See `GAPS_1212.md`. New: `data/wafl2026_grades_matches.csv` (450 matches), `data/wafl2026_grades_player_stats.csv.gz` (18,221 player rows: Colts, Reserves, Rogers Cup, WAFLW, PSA, League, Talent, Futures; key match_id + player_id), `data/wafl2026_grades_team_totals.csv` (896). Built by `scripts/dl_wafl_grades_1212.py` (launcher `run_wafl_grades_1212.sh`) and `scripts/extract_wafl_grades_1212.py`; verified by `scripts/verify_wafl_grades_1212.py` (player sums equal team totals 812/812 where a total exists). No permitted source for AFLW, VFL/VFLW, SANFL, Talent League, preseason games or earlier WAFL years (see SOURCES_TRIED.csv).
