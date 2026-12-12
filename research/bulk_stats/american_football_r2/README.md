# American football round 2: CFL 2021-2026, NFL rosters 2021-2026, NFL draft 2023-2026 (retrieved 6 December 2026)

NFL, NCAA FBS and UFL box scores are left to the Fox Sports downloader (foxsports.com was never requested here).

## Sources (ml.source_audit, script reader)
| source | host / path | script | gives | used |
|---|---|---|---|---|
| Wikipedia team-season articles `/wiki/<year>_<Team>_season` (9 CFL teams × 6, 32 NFL teams × 6) | en.wikipedia.org | ALLOWED | schedule tables with scores, venue, attendance, kickoff; infobox head coach; coaching staff; final/current roster | yes |
| Wikipedia `/wiki/<108th..113th>_Grey_Cup` | en.wikipedia.org | ALLOWED | line score by quarter, individual stats, officials | yes |
| Wikipedia `/wiki/<year>_NFL_draft` (2023-2026) | en.wikipedia.org | ALLOWED | all picks | yes |
| Wikipedia `/wiki/<year>_CFL_season` | en.wikipedia.org | ALLOWED | standings/awards, no game list | fetched, not parsed |
| nflverse/nfldata `draft_picks.csv` (round one) | raw.githubusercontent.com | NO_RULES_FILE | | cross-check only |

Wikipedia `/w/index.php` and `Special:Export` are BLOCKED for every agent and were never used; only rendered `/wiki/`
pages were read. cfl.ca, api.cfl.ca (key-gated anyway), echo.pims.cfl.ca, cfldb.ca, 3downnation, tsn.ca,
pro-football-reference, footballdb, spotrac, overthecap, drafthistory and others are unreachable from this container
(RULES_UNKNOWN / proxy refuses host); cbssports.com is BLOCKED. See SOURCES_TRIED.csv.
262 Wikipedia pages, 2 s apart, one connection, no 403/429. Licence: Wikipedia text CC BY-SA 4.0 (attribute).

## Tables (data/)
- `cfl_games.csv`: one row per game: season, game_id (constructed: CFL<season>-<date>-<away>-at-<home>), phase
  (preseason/regular/postseason), week, game_label (playoff round / Grey Cup), date, kickoff_local (as written), home/away
  team and score, overtime, venue, attendance, home_away_conflict (both pages say "vs." — neutral site such as the Grey
  Cup or Touchdown Atlantic/Pacific; 8 games), score_conflict (the two teams' pages disagree; 6 games, both versions
  kept in the text), home/away head coach (team-season infobox), seen_from, source_url(s).
- `cfl_team_schedules.csv`: the per-team rows behind it (record, TV, result as written).
- `cfl_coaches.csv` (season × team head coach), `cfl_coaching_staff.csv` (1,068 role–name rows: coordinators, position coaches).
- `cfl_rosters.csv`: season-end roster per team (position group, jersey, National/American/Global designation where the
  page's template gives it).
- `cfl_greycup_linescore.csv` (quarters + total), `cfl_greycup_player_stats.csv` (long form: team, category
  passing/rushing/receiving/defence/kicking..., player, stat, value), `cfl_greycup_officials.csv` (7-member crew with numbers).
- `nfl_draft_picks_2023_2026.csv`: round, pick, team, player, position, college (2023 259, 2024-2026 257 each).
- `nfl_rosters_2021_2026.csv`: 15,500 rows: season, team, roster section (Final roster; 2026 = "Current roster" at
  retrieval), group (incl. Practice squad, Reserve), position, jersey, player, rookie (italic) flag.
- `nfl_head_coaches_wiki.csv`: infobox head coach per team-season (192).

## Coverage: CFL
| season | preseason | regular | postseason | with attendance | seen on both teams' pages |
|---|---:|---:|---:|---:|---:|
| 2021 | 0 (cancelled) | 63 | 5 | 68 | 68 |
| 2022 | 9 | 81 | 5 | 95 | 95 |
| 2023 | 9 | 81 | 5 | 94 | 95 |
| 2024 | 9 | 81 | 5 | 95 | 95 |
| 2025 | 9 | 81 | 5 | 95 | 95 |
| 2026 | 9 | 81 | 5 | 95 | 95 |

Regular-season counts equal the schedule (9 teams × 18 games / 2 = 81; 2021: 14 games → 63). Cross-check: 537 of 543
games have identical scores on both teams' pages; 6 conflicts flagged (3 are a W/L swap on one page).
Metric groups filled: score (final only), venue, attendance, kickoff, head coaches (all 54 team-seasons), staff, rosters
(all 54). Grey Cup only: line score, player stats, officials.

## Coverage: NFL
| table | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|---:|---:|
| roster rows (32 teams each) | 2592 | 2556 | 2540 | 2589 | 2611 | 2612 |
| draft picks | (r1) | (r1) | 259 | 257 | 257 | 257 |
Draft cross-check with nfldata: 2023 99 of 102 names agree, 2024 252 of 257 (rest are name spellings / suffixes).

## Gaps and reasons
- CFL box scores (quarter scores, team and player stats) and game officials for all non-Grey-Cup games: no reachable
  permitted source (cfl.ca and its stats API, cfldb.ca, TSN, 3DownNation unreachable; Wikipedia has no per-game box).
  If Fox Sports carries CFL box scores, the Fox downloader could fill this.
- CFL quarter scores except the Grey Cup; overtime flag only where the page writes OT.
- NFL rosters are season-end snapshots (plus 2026 as of retrieval), not week-by-week; no player ids.
- NFL player/team box scores: left to the Fox downloader as instructed.

## Files
raw/ (262 gzip pages), RECEIPTS.csv, SOURCES_TRIED.csv, scripts/ (politefetch.py, crawl_wiki.py, wikitables.py,
parse_cfl.py, parse_greycup.py, parse_nfl.py). Size 25 MB.

## Addendum 10 Dec 2026 (freshness refresh to 9 Dec)
- Stopped host: en.wikipedia.org (HTTP 429, tennis crawl, 9 Dec) added to STOPPED_HOSTS.txt; politefetch.py now honours STOPPED_HOSTS.txt and run_targets_loop.sh / run_targets2.sh exit at once. Saved Wikipedia pages (CFL, NFL rosters/drafts, FBS/FCS, UFL, ELF, GFL, LFA, IFAF) are kept; CFL data are as of 6 Dec (the 2026 Grey Cup is included); no CFL box source exists.
- New workaround files (source_type=workaround, index WORKAROUND_FILES.csv, script scripts/dl_mirrors_1210.py, log scripts/dl_mirrors_1210.log, relaunch scripts/run_mirrors_1210.sh): nflverse/nfldata games.csv, standings.csv, teams.csv (odds/spread/moneyline/total_line columns dropped by name); sportsdataverse/nfl-raw per-game NFL JSON (nfl/raw/<season>/<game_id>.json, original provider api.nfl.com Shield game data; keys named odds/spread/ticket/fantasy dropped by name; top-level `status` is stale "SCHEDULED" but summary.phase is FINAL): drives, plays (play-by-play), scoring summaries, team and player stats, weather, attendance. Order: 2026, 2025, ... 2021, all games with a final score up to 2026-12-09 (NFL 2026 scores to week 13, Monday 2026-12-07).
- cfbfastR 2026 files re-read: mirror holds 899 FBS-slate games to 2026-11-29 only (conference championships 5-6 Dec not in it); previous copies in raw_prev_20261209/. Fox college-football scoreboard ignores week/date parameters, so past weeks cannot be enumerated.
- Fox NFL: week 13 scoreboard re-read (scores to Mon 7 Dec) and ids 11298-11312 (fox_r2/state/plan.tsv).

## Addendum 10 Dec 2026: CFL / NCAA FBS gap check
CFL: cfl.ca/games/<id> game-tracker pages (2026 ids 6582-6676 from the stats.cfl.ca SSR schedule; scripts/dl_cfl_1210.py, log cfl_dl_1210.log) hold only the recap headline score and venue; box/live stats come from a key-gated API (not used), so CFL box scores 2021-2026 are not available from cfl.ca. NCAA FBS: data.ncaa.com scoreboard JSON was last written 29 Aug 2025 and has no 2026 paths (404), so nothing after 2026-11-29 can come from it. No file here was fetched from foxsports.com.

## Addendum 10 Dec 2026: raw-extract tables from the workaround mirrors (no derived fields)
Built offline from files already in raw/ (nothing fetched). Values as recorded; source ids kept; names snake_case. Every row carries
`source_url` (and `source_file` for the NFL JSON tables) and `retrieved_at` from RECEIPTS.csv / WORKAROUND_FILES.csv. Columns whose NAME looks like odds,
spread, moneyline, total_line, betting, ticket, fantasy, prediction, probability or recommendation are dropped (the downloads had already dropped them).
Rows dated after 2026-12-09 are dropped. CSV, gzipped above ~3 MB, split into `_partNN` below 90 MB.

| table | rows | cols | source (source_type=workaround unless noted) |
|---|---:|---:|---|
| nfl_games | 1,617 | 37 | NFL api.nfl.com Shield game JSON via sportsdataverse/nfl-raw (2021-2026 REG+POST, 2026 to week 13); licence: see mirror repo, provider terms not covered |
| nfl_team_linescore | 3,234 | 18 | same JSON, `summary.homeTeam/awayTeam`: q1-q4, ot, total, timeouts (the JSON has no team box-score totals) |
| nfl_drives | 35,126 | 31 | same JSON, `driveChart.drives` |
| nfl_plays | 300,676 | 34 | same JSON, `driveChart.plays` (play-by-play; per-play stat rows counted in `n_stat_rows`) |
| nfl_play_player_stats | 1,093,169 | 15 | same JSON, `plays[].stats`: GSIS player id, name, jersey, team, statType code, yards, per play. This is the player-level record the JSON gives; it is NOT aggregated to a per-game player box (that would be derived) |
| nfl_scoring_summaries | 13,708 | 16 | same JSON, `driveChart.scoringSummaries` |
| nfldata_games / _standings / _teams | 7,469 / 800 / 800 | 42 / 20 / 22 | nflverse/nfldata games.csv, standings.csv, teams.csv (Lee Sharpe); spread_line, total_line, moneylines and odds were dropped at download. `result`/`total` are the game's points margin and points total as published |
| cfb_schedules | 5,533 | 24 | ESPN via sportsdataverse/cfbfastR-cfb-data, schedules parquet 2021-2026 (FBS-involved games; mirror ends 2026-11-29); CC BY 4.0 (mirror) |
| cfb_team_box / cfb_player_box | 11,066 / 377,821 | 25 / 60 | same mirror, team_box / player_box (ESPN; adjQBR as given) |
| cfb_linescores / cfb_drives | 44,916 / 129,484 | 9 / 24 | same mirror |
| cfb_plays (_part01, _part02) | 936,616 | 83 | same mirror, play_by_play: core columns only (ESPN play fields + the mirror's EPA, wpa, wp_before/after, home/away wp, EP_start/EP_end as given); ~520 other cfbfastR model/helper columns (4th-down and 2-pt recommendations, probabilities, xpass, cpoe, flags) omitted |
| cfb_schedules_espn_flat | 5,328 | 87 | sportsdataverse/cfbfastR-cfb-raw flat ESPN schedule CSVs 2021-2026 (49 future rows dropped) |
| cfb_player_play_stats_cfbd | 1,096,801 | 74 | sportsdataverse/cfbfastR-data player_stats CSVs (CollegeFootballData per-play player stats) |
| cfb_rosters / cfb_games_in_data_repo | 153,791 / 15,529 | 22 / 10 | sportsdataverse/cfbfastR-data rosters and game index |

Checks run (scripts print them): NFL games per season and type equal the nfldata completed-game schedule exactly (2021-2025 272 REG [2022: 271, the cancelled BUF-CIN game] + 13 POST; 2026 193 REG to 7 Dec); 0 nfldata games missing; final scores agree with nfldata for all 1,617; quarter sums = totals for all 3,234 team-games; the last scoring-summary running score differs from the final in 6 games (source summaries miss a PAT/2-pt or safety: 2021_15_TEN_PIT, 2021_16_BAL_CIN, 2021_17_ATL_BUF, 2022_12_CIN_TEN, 2023_14_BUF_KC, 2025_16_BUF_CLE) - kept as recorded. CFB: linescore period sums = schedule scores for all 11,048 team-games; team_box has 2 rows per schedule game in every season.
Known gaps: no NFL team or player box totals in the source JSON (use nfl_play_player_stats, or the Fox box scores); NFL 2026 ends at week 13; CFB mirror ends 2026-11-29 (no conference championships); cfbfastR play-level model columns not tabled.
Rebuild: `python3 -I scripts/extract_nfl_raw.py` and `python3 -I scripts/extract_cfbfastr.py` (shared helpers in scripts/extract_common.py).

## Addendum 11 Dec 2026: CFL 2026 extract tables (source_type=original, stats.cfl.ca and cfl.ca, robots ALLOWED)
Built from raw files only (no network) by `python3 -I scripts/extract_cfl_2026.py` (about 10 seconds; helper scripts/extract_common.py). Inputs: raw/cfl_stats_1210/ (566 player pages stats.cfl.ca/stats/player/<id>, 15 category list pages for 2026 and 2025, its own RECEIPTS.csv), raw/stats.cfl.ca.gz (home page, SSR schedule) and raw/cfl.ca_games_6582..6676.gz (95 game-tracker shells, RECEIPTS.csv). The pages are Nuxt SSR pages whose __NUXT_DATA__ block is parsed as JSON (never executed). Values as recorded; column names are the source field names in snake_case; source ids kept; provenance source_file, source_url, retrieved_at per row. No odds, price, spread, ticket, fantasy or prediction columns exist (checked by name). Rows dated after 2026-12-09: none.
- `cfl_players_2026.csv` (566 rows, 39 cols): one row per player page: player_id, names, position, jersey_no, height_ft/in, weight_lbs, birthdate, birthplace, nationality, college_id, draft fields, eligibility, veteran statuses, roster_counter, import_id, genius ids, headshot URLs, revision_at, list_team_ids_2026 / list_teams_2026 / list_categories_2026 (from the 2026 category list pages), season_team_abbreviations_2026 (from the player's 2026 season row) and game_log_fixtures_2026.
- `cfl_player_game_logs_2026.csv` (6,612 rows, 159 cols): one row per player x fixture in season 2026 (the page's Game Log): player_id, fixture_id, season, season_id, week, start_at, team and opponent ids/abbreviations, then one column per stat key the source uses (146 keys; a row only has the keys the CFL recorded for that game, others are empty; the source `id` is kept as stats_record_id). Definitions: `cfl_stat_definitions.csv` (133 rows: stat_key, column_name, stat_name, description, category, unit_type). `cfl_player_game_logs_before_2026.csv.gz` (19,141 rows, same layout) holds the same pages' fixtures for earlier seasons (each page lists the player's whole career back to 2009), kept because raw is not committed.
- `cfl_games_2026.csv` (95 rows, 35 cols): the 95 scheduled games (9 preseason, 81 regular season, 2 semi-finals, 3 finals incl. the Grey Cup 6676) from the home-page schedule joined to each cfl.ca shell's fixture record: game_id, phase, kind, week, start_at (UTC) and start_at_local, home/away team id, abbreviation, location and name (from the page's team branding), venue_id and venue_name, home/away score, game_status, total_periods, game_clock, post_season (JSON), genius_id, recap_headline (where the shell shows one). Headline score and venue only: the shells carry no box score (those load client-side from a key-gated API that was not used). Preseason game 6582 has no game_status, total_periods or clock in its fixture record.
- Checks: the 566 players on the list pages equal the 566 player pages (0 listed-not-paged, 0 paged-not-listed). Game-log rows per player 1 to 18 (player 167935 has no 2026 game-log row and no 2026 season row); every fixture id in the logs is one of the 95 schedule ids; the logs cover 81 games (the regular season; preseason and playoff games have no player rows). For 562 of 566 players the sum of gamesPlayed over their 2026 fixtures equals the season row's gamesPlayed; 4 differ. For 14 players the game-log team set differs from the single team on the list page (13 appear for two teams in 2026, i.e. in-season moves; 1 is the player with no game-log row), as recorded. All 95 game scores and home/away assignments agree with the Wikipedia-based data/cfl_games.csv rows for 2026 (matched on date and team pair); the 67 recap headlines agree with the fixture score in every case.
- Known gaps: the player list is the union of the six 2026 category lists that carry data (defence 482 rows, receiving 137, rushing 87, passing 32, kickoffs 15, punting 13); the other nine category pages (kicking, field-goals, returns, punt-returns, kickoff-returns, fumbles, missed-field-goal-returns, offensive-line, special-teams) have no rows in their SSR data, so a placekicker, returner or lineman with no line in those six lists is not in the 566. No per-game box scores (only the per-player game logs), no playoff or preseason player logs; team stats, standings, transactions and the player pages' season aggregates were not tabled.

## Extra fields (12 Dec 2026)
Raw-only fields added as NEW side tables (earlier files copied in `data_prev_extra_1212/`). Extraction only, values as recorded; no EPA / win-probability / model values were computed, and nothing dated after 2026-12-09 is kept. Provenance columns on every row (source_url / source_file / retrieved_at, or the workaround mirror columns).
Rebuild: `cd american_football_r2 && python3 -I scripts/extract_cfl_extra.py` (about 7 s), `python3 -I scripts/extract_nfl_extra.py` (about 30 s), `python3 -I scripts/extract_cfb_plays_extra.py` (about 45 s).

| table | rows | content |
|---|---:|---|
| cfb_plays_extra (.gz, 16.5 MB, one part) | 939,726 | ESPN per-play fields not in cfb_plays, keyed by (game_id, id, sequenceNumber): period, clock.minutes/seconds, start/end shortDownDistanceText, scoringType.displayName, pointAfterAttempt id/text/abbreviation/value, teamParticipants, priority, home/away timeout-called flags, start/end home/away team timeouts, status_type_completed, seasonType, season_type_id, home/away final score, team mascot/abbrev/alt-name |
| cfl_player_seasons | 1,972 (157 cols) | CFL player season statistics from the player pages |
| cfl_player_transactions | 8,811 | transactions (latest distributed_at 2026-12-09) |
| cfl_player_postseason_participation | 2,010 | postseason participation |
| cfl_players_2026_extra | 566 | veterancy by year, paragraphs, created_at, revision, ids |
| cfl_standings_2026 | 18 | east, west and unified standings |
| cfl_team_season_stats | 9 (287 cols) | team season statistics |
| cfl_leaders_2026 | 105 | stat leaders |
| cfl_category_lists | 1,526 | 2025 and 2026 category lists (6 categories have rows in the saved HTML; the other 9 category pages hold no rows) |
| cfl_games_2026_extra | 95 (68 cols) | pregame time, post-season fields, standing snapshots, fixture metadata |
| nfl_games_extra | 1,617 | game-summary clock, down, distance, yard line, red zone / goal-to-go flags, drive chart offset, team has_possession and timeouts, venue ids, external ids |
| nfl_game_broadcast (.gz) | 19,156 | broadcast / watch-option items per game (metadata, not statistics) |
Skipped: cfbfastR model and derived columns (EPA_*, wp_*, cp, cpoe, xpass, success and havoc flags, recommendation columns, parsed helper names; about 520 columns), homeFavorite (betting-related), ESPN drive.* columns (already in cfb_drives), CFL broadcasting/streaming lists, images and branding.
Important: the cfbfastR 2026 mirror files (pbp, schedule, team/player box, linescores, drives, espn flat schedule) were re-downloaded on 12 Dec 00:15-00:16 (not by this task); `extract_cfbfastr.py` was re-run so cfb_plays and cfb_plays_extra have the same 939,726 rows. cfb_schedules 5,551, cfb_team_box 11,102, cfb_player_box 379,279, cfb_linescores 45,062, cfb_drives 129,893 rows now; the 2021-2025 seasons are unchanged (row counts only grew through 2026). cfb_plays_part02 is now 40.3 MB. CHECK lines of the script: linescore sums = schedule scores for 11,084 team-games, 0 differences.
Checks: cfb_plays_extra keys equal cfb_plays keys exactly (no duplicates, 0 missing), period equals period.number and clock minutes/seconds equal clock.displayValue for all rows (0 differences), spot-check 20/20 against the parquet; on timeout-called plays the team's timeout count drops by 1 in 37,184 of 45,070 plays and is unchanged in 7,886 (as recorded). CFL: category list values vs player seasons 8,177 compared, 4 differ (player 184951, multi-team); leaders vs lists 74 equal, 2 differ (touchdownsKickoffsReturns), 29 not comparable; unified standings vs cfl_games_2026 regular-season results 9/9 teams equal (GP, W, L, T, PF, PA); source anomaly kept as recorded: team stat driveInsideTwentySucceededPercentage is 808 to 1,440 for all 9 teams; hand spot-check 20 per table 20/20. NFL: summary attendance/phase/venue/home id/start time vs nfl_games 0 differences, timeouts vs nfl_team_linescore 3,234 compared 0 differences, spot-check 20/20; 21 games of 2024 week 17 carry the extension message 'Watch options will become available once this game is scheduled' with status SCHEDULED (stale mirror snapshot, as recorded).

## Gap fill (12 Dec 2026)
Full table with sources, licences, checks and what is impossible: `GAPS_1212.md`. New files only (existing tables untouched); all rebuildable offline.
- NFL: `nfl_player_game_stats_from_play_stats.csv.gz` (108,113 player-game rows, 110 counters, key game_id + gsis_player_id + team_abbr), `nfl_team_game_stats_from_play_stats.csv`, `nfl_stat_type_dictionary.csv`; built by `scripts/extract_nfl_player_game_1212.py` (dictionary from nflgame statmap.py, UNLICENSE, workaround) and verified by `scripts/verify_nfl_player_game_1212.py` (98-100% equal to Fox lines).
- CFL 2021-26: `cfl_player_lists_2021_2026.csv`, `cfl_players_all.csv` (1,425), `cfl_player_game_logs_2021_2026_all.csv.gz` (40,580 rows, key player_id + fixture_id), `cfl_game_coverage_2021_2026.csv`; `scripts/dl_cfl_back_1212.py` / `dl_cfl_back2_1212.py` (launchers run_cfl_back*_1212.sh), `scripts/extract_cfl_all_1212.py`, `scripts/verify_cfl_all_1212.py`.
- UFL 2024-26 (Fox box scores, 129 games): `ufl_games`, `ufl_linescores`, `ufl_team_game_stats`, `ufl_events`, `ufl_officials`, `ufl_player_game_stats_<table>` (key game_id + player_uri); `scripts/dl_fox_ufl_1212.py`, `extract_fox_ufl_1212.py` (uses scripts/fox_*.py copies), `verify_ufl_1212.py`.
- LFA Mexico 2026: `lfa_*` (24 games, 1,475 player-game rows, key game_id + player_id); `scripts/dl_lfa_1212.py`, `extract_lfa_1212.py`, `verify_lfa_1212.py`.
- X League 2026: `xleague_games`, `xleague_scoring_plays`, `xleague_plays` (no player box); `scripts/dl_xleague_1212.py`, `extract_xleague_1212.py`, `verify_xleague_1212.py`.
- Checked, nothing to add: CFB after 29 Nov (mirror ends 6 Dec), CFB player box (5,542 of 5,551 games; the rest cancelled/postponed), NFL after Dec. No permitted source: FCS/D2/D3, GFL, ELF, U Sports, Arena, Pro Bowl, college all-star games.
