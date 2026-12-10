# basketball_r2 (6 Dec 2026)
data/nbl_games.csv, nbl_team_box.csv, nbl_player_box.csv: fancrew (800 games; 2021-22 148, 22-23 154, 23-24 154, 24-25 159, 25-26 179, 26-27 5).
data/wiki_games.csv (3399 games with quarters/arena/attendance/officials where Wikipedia has boxes) and wiki_grid_results.csv (9380 final scores).
Cross-check NBL fancrew vs Wikipedia: 398 of 399 matched. See SOURCES_TRIED.csv. Box scores for the European leagues: no permitted source (gap).
Gaps: team/player box for all non-NBL leagues; quarter scores for most non-EL/ACB games; coaches everywhere; officials/attendance outside Wikipedia boxes; NBL 2026-27 from fancrew only 5 games (Wikipedia has 81).

## Addendum 9 Dec 2026 (target-competition pass; owner: original source first, workaround where refused)
Every receipt is labelled in SOURCE_INDEX.csv (source_type = original_allowed | reference_allowed | workaround | probe; original provider, mirror repo, branch/retrieval date, licence). SOURCES_TRIED.csv records the original-source refusals (audit 9 Dec 2026) and the workaround rows. COVERAGE_TARGETS.csv = per competition/season status. sdv_game_counts.csv = plain counts of saved games per file (no derived stats).

Workaround files (source_type=workaround), all in raw/sdv/ (gz parquet as published; no odds/fantasy columns present; sanitiser by name left everything intact):
- sportsdataverse/hoopR-nba-data (ESPN): NBA 2020-21 to 2026-27 schedules, team_box, player_box, pbp, shots, officials, game_rosters, rosters, standings, season stats.
- sportsdataverse/wehoop-wnba-data (ESPN): WNBA 2021-2026, same datasets.
- sportsdataverse/hoopR-mbb-data (ESPN): NCAA D-I men 2020-21 to 2026-27, same datasets.
- sportsdataverse/hoopR-nba-stats-data (NBA Stats): schedules and lineups 2021-2027 (raw/sdv/nbastats).
- sportsdataverse/ncaa-mbb-hoops-data (stats.ncaa.org): schedule, team_box, player_box, pbp, shots, lineups, rosters 2021-2027 (raw/sdv/ncaa_mbb; schedule 2026 and player_box 2026 sit under raw/probe3 because a probe fetched them first, RECEIPTS paths are authoritative). Mirror-computed columns exist in team_box (ortg, drtg, netrtg, o_poss, d_poss): saved as published by the mirror, not computed here.
Licence: CC BY 4.0 (LICENSE.md of each repo, saved in raw/probe3). The raw host exposes no commit id; ref = branch main, retrieved 2026-12-09. Data runs to 2026-12-07.
Not fetched: nba/betting_lines (odds), possessions/matchup_stints (derived; one possessions probe file sits in raw/probe3, unused), GitHub release assets (github.com RULES_UNKNOWN: injuries, depth charts).
Wikipedia raw pages added (wiki_pages.tsv, raw/wikipedia/): Greek Basket League, B.League, KBL, G League, NBA seasons, WNBA seasons/playoffs/Finals/Cup, NCAA tournament and season pages, FIBA Olympics/World Cup/EuroBasket/AmeriCup/AfroBasket and qualifier pages. Not parsed (no derived tables in this pass).
Refresh commands: see run_sdv.sh / run_sdv2.sh in scripts (resumable via RECEIPTS; use refetch for 2026-27 files).

## Addendum 2 (9 Dec 2026, after owner allowlisted original hosts)
Re-audit: www.bleague.jp and www.fiba.basketball are ALLOWED (original sources, now downloading); basketball.eurobasket.com ALLOWED but box pages live on www.eurobasket.com (RULES_UNKNOWN, not allowlisted) and subscription-gated. euroleague.net: HTTP 429 on robots -> stopped (STOPPED_HOSTS.txt). acb.com and bsl.org.tr: URLError even after allowlist (retried once). kbl.or.kr: no robots rules (HTML shell) = RULES_UNKNOWN. nba.com, wnba.com, basketball-reference.com, asia-basket.com: BLOCKED for AI agents by robots.
Running (detached, resumable): scripts/run_bleague.sh (log bleague_crawl.log, index bleague_index.tsv; raw/bleague/schedule/*) and scripts/run_fiba.sh (log fiba_crawl.log; raw/fiba/events, raw/fiba/history). Raw HTML only. B.League box scores and FIBA box scores are NOT in the page HTML (loaded from unaudited feeds), so only results/scores/venues come from these originals.

## Addendum 10 Dec 2026 (freshness refresh to 9 Dec; owner: data cutoff 9 Dec 2026)
- Stopped host: en.wikipedia.org (HTTP 429 in the tennis crawl, 9 Dec) is on the shared STOPPED_HOSTS list; added to STOPPED_HOSTS.txt here. The wiki_crawl*.py scripts must not run; saved Wikipedia pages are kept; Wikipedia-only gaps are recorded as blocked.
- Mirror refresh (source_type=workaround, sportsdataverse, CC BY 4.0): all 2026-27 files re-read (scripts/refresh_current2.py, log refresh_20261210.log; ETag had changed). NBA completed games 342 to 2026-12-08; NCAA D-I men 2069 (ESPN) / 2072 (stats.ncaa.org) to 2026-12-08. The mirror lags about one day: 9 Dec games are not in it (NBA 9 Dec games: Fox crawl). Previous copies: raw/sdv_prev_20261209/. WNBA 2026 and 2025-26 NBA/NCAA are final (last games 2026-10-29, 2026-06-13, 2026-04-06).
- NBL 2026-27: nbl.com.au sitemap now lists 165 men matches (it listed few on 6 Dec); fancrew pages for 84 slugs fetched; data/nbl_games.csv, nbl_team_box.csv, nbl_player_box.csv regenerated (877 games; 2026-27: 83 with box scores, last 2026-12-09). Older tables in data_prev_20261209/. scripts/nbl_refresh_1210.py.
- B.League (www.bleague.jp, original): Dec month and day pages 5-9 Dec re-read; index bleague_index.tsv has 2026-27: B1 253, B2 293, B3 36 listed games (to 2026-12-07 / 12-09 / 12-06). FIBA (www.fiba.basketball, original): all 69 event /games pages re-read (raw/fiba/events; old copies raw/fiba/events_prev_20261209). scripts/refresh_bleague_fiba.py.
- Still no permitted source: EuroLeague/EuroCup (euroleague.net stopped), ACB, BSL, Greek, KBL, G League box scores; see SOURCES_TRIED.csv. Fox Sports NBA box pages: crawl in fox_r2 (plan_priority_bbhfb_dec9.tsv); Fox pages for ids beyond 9 Dec are pre-game pages and are not results.
- COVERAGE_TARGETS.csv regenerated by B/coverage_targets_bhf.py from the files.

## Addendum 10 Dec 2026 (gap fill on newly reachable hosts; raw only, no derived tables yet)
- NBA G League: stats.gleague.nba.com (league's own stats host, robots ALLOWED per full URL). scripts/dl_gleague_1210.py (log gleague_dl_1210.log): leaguegamelog team+player lines 2021-22 to 2026-27 (Regular Season, Playoffs, Showcase), then boxscoretraditionalv2 + boxscoresummaryv2 per game, newest first. 2026-27 regular season returned 0 rows at fetch time (only Showcase games, 176). SeasonType "PlayIn" returns the same rows as "Showcase" (parameter ignored); deduplicate by GAME_ID. gleague.nba.com pages are client-rendered shells; cdn.nba.com is RULES_UNKNOWN (refused).
- Liga ACB: live.acb.com game pages by numeric id (robots ALLOWED), scripts/dl_acb_1210.py (log acb_dl_1210.log). Found ids 105375+ (2026-27, from 26 Sep 2026) and around 104500 (2025-26). 2021-22 to 2024-25 ids are not on the new site (gap). acb.com calendar is a shell for the current edition only.
- Not usable: stats.ncaa.org (403), euroleague.net (refused), cdn.nba.com. zenodo.org: /api and /search disallowed, no dataset found.

## Addendum 10 Dec 2026: extract tables for G League and Liga ACB (source_type=original)
Built from the raw files only (no network) by scripts/extract_gleague.py and scripts/extract_acb.py. Rebuild: `cd basketball_r2 && python3 -I scripts/extract_gleague.py && python3 -I scripts/extract_acb.py` (re-runnable; each run rewrites its tables). Values are as the source records them, with columns renamed to snake_case. No derived fields are added. Every row carries source_file (raw/ name), source_url and retrieved_at (from RECEIPTS.csv).

**NBA G League** (stats.gleague.nba.com JSON: leaguegamelog, boxscoretraditionalv2, boxscoresummaryv2), games 2021-22 to 2026-27, cutoff 2026-12-09:
- gleague_games.csv: 3,984 rows, one per GAME_ID. By season: 2021-22 676, 2022-23 763, 2023-24 789, 2024-25 789, 2025-26 791, 2026-27 176 (Showcase only; the Regular Season log was empty at fetch time). Columns: season and season_type (from the game log; PlayIn returns the same rows as Showcase, so it is deduplicated and flagged also_listed_under_playin), game date, gamecode, status, home and visitor team ids/abbreviations/names/points (from the line score), attendance, game_time (duration), and TV.
- gleague_team_box.csv.gz: 7,964 rows. These are the boxscoretraditionalv2 TeamStats columns, plus OtherStats from the summary (points in the paint, 2nd-chance points, fast-break points, largest lead, lead changes, times tied, team turnovers, team rebounds, points off turnovers) and matchup/WL from the game log.
- gleague_player_box.csv.gz: 91,420 rows. These are the boxscoretraditionalv2 PlayerStats columns: MIN as recorded (e.g. "18.000000:29"), shooting, rebounds, ast, stl, blk, to, pf, pts and plus_minus. DNP rows keep their COMMENT.
- gleague_line_scores.csv: 7,968 rows (quarters, OT1-OT10, PTS, W-L at the time).
- gleague_officials.csv: 12,016 rows.
- gleague_inactives.csv: 13,106 rows.
- Dropped column: FANTASY_PTS (present in the player game log). No other odds, price, ticket or fantasy columns were found.
- Checks:
  - Games per season and type equal the unique GAME_IDs in the team game logs.
  - The sum of player points equals team points in 7,964 of 7,964 team rows.
  - Line-score periods sum to PTS in all rows.
  - Box-score team PTS equals the line score / game log in 7,926 of 7,964 rows. The 24 games that disagree (21 in 2021-22, 14 in 2022-23, 1 in 2023-24) are source inconsistencies: the box score disagrees with the line score and log, and the values are kept as recorded.
  - Players with minutes equal the player game-log rows in 3,982 of 3,984 games.
- Gaps: games 2052600175 and 2052600176 (9 Dec 2026) have an empty traditional box score in the saved file. Their game, line-score and officials rows exist, but they have no team or player box rows.

**Liga ACB / live.acb.com** (server-rendered game pages; the match header and box score are JSON inside the page's Next.js flight payload, which is decoded as data). There were 1,433 pages saved: 134 were "Partido no encontrado", 1 was a duplicate of a match id, and 223 were not final (NOT_STARTED / UNSCHEDULED, all after the cutoff). Two competition-134 games stayed at STARTED and are excluded.
- acb_games.csv: 1,072 rows. Columns: match_id, competition_id, edition_id, season (July-June from the start date), start_utc, status, home and away team ids/club ids/names/abbreviations/scores, quarter and OT scores, arena, attendance, referees and head coaches.
- acb_player_box.csv.gz: 25,472 rows, the full-game (period 0) box. Columns: play_time, is_starter, shirt number, points, FT/2P/3P made and attempted, off/def/total rebounds, assists, steals, turnovers, blocks, received_blocks, dunks, personal fouls, fouls drawn, plus_minus, and rating (the site's "Val" figure as printed on the page, not computed here).
- acb_team_box.csv: 4,284 rows, a "team" row (team rebounds etc.) and a "total" row per side.
- Games by season and competition_id:
  - 1 = Liga Endesa: 2023-24 20 (playoffs only, from 15 May 2024), 2024-25 325, 2025-26 327, 2026-27 95 (to 9 Dec 2026).
  - 2 = Copa del Rey: 7 per season, 2023-24 to 2025-26.
  - 3 = Supercopa: 3 per season, 2024-25 to 2026-27.
  - 10: 18 / 44 / 18 / 26.
  - 134: 97 (2025-26), 72 (2026-27).
  - The page does not name competitions 10 and 134; the teams suggest youth/development competitions.
- Checks:
  - The sum of player points plus team points equals the box total in 2,142 of 2,142 sides.
  - The box total equals the header score in 2,108 of 2,142. All 34 misses are in competition 134, whose box scores are incomplete on the site.
  - Quarter sums equal the score in 2,137 of 2,142.
- Parse failures: x-105284 (no box score in the page) and x-105303 (no full-game period). Both are in competition 134 and both are excluded from the player box.
- Known gaps: ACB 2021-22 and 2022-23 are not on live.acb.com. 2023-24 has only Copa del Rey week and the Liga playoffs. The downward id scan stopped at 103971 after 25 misses. There is no schedule feed, so Liga 2026-27 completeness cannot be cross-checked; 95 games through 9 Dec equals about 10.5 rounds of 9.

## Addendum 10 Dec 2026: raw-extract tables from the sportsdataverse mirrors (raw/sdv; no derived fields)
Built offline from raw/sdv (nothing fetched). source_type=workaround on every row with `original_provider`, `mirror_repo`, `licence` (SOURCE_INDEX.csv),
`source_url`, `retrieved_at` (RECEIPTS.csv). Season = season end year (2021-2027; 2027 = 2026-27 to 9 Dec). Values as published; ids kept.
Dropped by name: odds / prediction-like columns (e.g. pbp `pregame_home_prob`, `pregame_spread`-type names) and display-only columns (logo, colour, headshot / href).
Rows dated after 2026-12-09 (future schedule rows) dropped. CSV, gzipped above ~3 MB, `_partNN` below 90 MB. 404 stub files (rosters 2021-2024, some NBA standings) skipped.

| league (provider, mirror) | tables (rows) |
|---|---|
| NBA (ESPN, hoopR-nba-data, CC BY 4.0) | sdv_nba_schedules 8,184; team_box 16,246; player_box 213,691; game_rosters 213,691; officials 24,428; standings 2,730; team_season_stats 9,660; player_season_stats 172,974; rosters 1,603 (2025+); plays 3,835,226 (_part01/_part02, 39 core columns) |
| WNBA (ESPN, wehoop-wnba-data) | sdv_wnba_schedules 1,647; team_box 3,288; player_box 37,391; game_rosters 37,391; officials 4,988; standings 1,748; team_season_stats 3,420; player_season_stats 47,935; rosters 568; plays 643,094 |
| Men's college (ESPN, hoopR-mbb-data) | sdv_mbb_schedules 37,473; team_box 74,722; player_box 1,191,055; game_rosters 1,191,237; officials 108,427; standings 210,910; team_season_stats 231,656; player_season_stats 2,857,084 (long format: stat name / value); rosters 38,189 |
| NBA Stats (stats.nba.com, hoopR-nba-stats-data) | sdv_nbastats_schedules 7,213; sdv_nbastats_lineups 303,460 (season lineup aggregates and ranks exactly as NBA Stats publishes them, 198 columns) |
| NCAA (stats.ncaa.org, ncaa-mbb-hoops-data) | sdv_ncaa_mbb_schedule 31,068; team_box 74,730; player_box 632,415; rosters 65,719 |
Play tables keep the ESPN play fields (ids, sequence, period, clock, wallclock, type, text, team, scoring / shooting flags, score value, running score, up to three athletes, raw coordinates, home / away team ids); the package's lag/lead/seconds-remaining helper columns are omitted.
Not tabled (still in raw/sdv, reasons: size and duplication): mbb play-by-play (13.2 M rows) and ncaa_mbb play-by-play (17.9 M rows), shots for all leagues (the shot plays with coordinates are already in the NBA / WNBA play tables), ncaa_mbb lineups (stints built by the package, not a source table).
Checks: team_box score = schedule score for every completed game (NBA 8,123, WNBA 1,644, MBB 37,360; 0 differ); games with team boxes vs completed schedule games per season match except NBA 2021 (1,166 of 1,172) and a few MBB games per season (2-11); player points summed = team score for all WNBA team-games, all but 8 NBA and 83 MBB team-games (source box rows).
Rebuild: `python3 -I scripts/extract_sdv.py` (optional table names as arguments rebuild only those). Helpers: scripts/extract_common.py.
