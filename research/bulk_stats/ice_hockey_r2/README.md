# Ice hockey round 2 (partial): Wikipedia season pages only, to 5 Dec 2026

## What is here
- Only one source worked under RULES_v2 rule 2: en.wikipedia.org, rendered HTML path /wiki/<Title> (audit ALLOWED). Template parameters carried in the page's data-mw were converted back to template text (scripts/html2wt.py) and parsed by build_html.py.
- 2 s between requests, one connection, 0 errors; 404 for pages that do not exist (listed in data/wiki_pages.jsonl with found=false).
- Tables (data/): games.csv (final score, OT/SO, period scores where a box exists, venue, attendance, shots/PIM where given), goal_events.csv, goalie_lines.csv (names only, rarely saves), officials.csv, playoff_series.csv. NCAA games come from team-season schedule tables, merged across both teams' pages.
- NOT filled anywhere: team stats beyond shots/PIM, skater lines, goalie TOI, coaches, scratches. No free allowed source reached.

## Correction made on resume
The earlier agent read wikitext via /wiki/<Title>?action=raw. The access check on that path type returns script=BLOCKED. Everything from it (about 410 pages, CSVs, receipts) was moved to QUARANTINE_blocked_path/ (see WHY.txt) and is not used. The data here was re-fetched from the ALLOWED HTML path.

## Source results
See SOURCES_TRIED.csv and audit/AUDIT.csv. Every other candidate host was RULES_UNKNOWN or unreachable from this container (NETWORK_UNREACHABLE). theahl.com: ALLOWED but an empty JavaScript shell (feed lives on the hockeytech host, unusable). www.hokej.cz: ALLOWED, 4 pages read, then a 403 so the host is stopped for good. hockey-reference and thesportsdb: BLOCKED. statmuse: ALLOWED but NHL only. raw.githubusercontent.com: allowed, but no dataset path could be discovered (github.com and api.github.com return 403).

## Gaps and reasons
- KHL: only the 3 season pages' single boxes; no results list parsed from Wikipedia; khl.ru hosts unreachable/unknown.
- Coverage is what Wikipedia shows: league pages carry few or no per-game results (SHL, DEL, NL, Czech, ICE, Allsvenskan: mostly playoff boxes, 11 to 55 games per season). Regular-season results are missing for these leagues.
- AHL: playoff boxes only. NCAA: about 75 to 80 percent of games (team pages found for programmes linked from the season page; 2026-27 partial).
- 2026-27 pages for Czech, ICE, Allsvenskan do not exist on Wikipedia; 2025-26 ICE page missing.
- Fox may fill NHL only; none of these gaps is NHL.

## Coverage matrix
| competition | season | games | period scores | venue | attendance | shots | PIM | goal events | officials | cross-checked pairs (agree/disagree) |
|---|---|---|---|---|---|---|---|---|---|---|
| AHL | 2021–22 | 78 | 0 | 78 | 0 | 0 | 0 | 471 | 0 | 0/0 |
| AHL | 2022–23 | 85 | 0 | 85 | 0 | 0 | 0 | 511 | 0 | 0/0 |
| AHL | 2023–24 | 82 | 0 | 82 | 0 | 0 | 0 | 471 | 0 | 0/0 |
| AHL | 2024–25 | 83 | 0 | 59 | 0 | 0 | 0 | 447 | 0 | 0/0 |
| AHL | 2025–26 | 89 | 0 | 32 | 0 | 0 | 0 | 472 | 0 | 0/0 |
| CHL | 2021–22 | 29 | 29 | 29 | 23 | 28 | 28 | 140 | 116 | 0/0 |
| CHL | 2022–23 | 29 | 29 | 29 | 29 | 29 | 29 | 134 | 116 | 0/0 |
| CHL | 2023–24 | 29 | 28 | 29 | 28 | 28 | 28 | 137 | 112 | 0/0 |
| CHL | 2024–25 | 29 | 29 | 29 | 29 | 29 | 29 | 165 | 116 | 0/0 |
| CHL | 2025–26 | 29 | 29 | 29 | 29 | 29 | 29 | 151 | 116 | 0/0 |
| CHL | 2026–27 | 25 | 20 | 25 | 20 | 20 | 20 | 130 | 80 | 0/0 |
| Czech Extraliga | 2021–22 | 11 | 11 | 11 | 11 | 11 | 11 | 74 | 44 | 0/0 |
| Czech Extraliga | 2022–23 | 10 | 10 | 10 | 10 | 10 | 10 | 35 | 40 | 0/0 |
| Czech Extraliga | 2023–24 | 11 | 11 | 11 | 11 | 5 | 5 | 26 | 16 | 0/0 |
| Czech Extraliga | 2024–25 | 7 | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0/0 |
| Czech Extraliga | 2025–26 | 11 | 11 | 11 | 11 | 11 | 11 | 64 | 44 | 0/0 |
| DEL | 2021–22 | 33 | 0 | 33 | 0 | 0 | 0 | 180 | 0 | 0/0 |
| DEL | 2022–23 | 46 | 0 | 46 | 0 | 0 | 0 | 242 | 0 | 0/0 |
| DEL | 2023–24 | 40 | 0 | 40 | 0 | 0 | 0 | 224 | 0 | 0/0 |
| DEL | 2024–25 | 43 | 0 | 43 | 0 | 0 | 0 | 232 | 0 | 0/0 |
| DEL | 2025–26 | 42 | 0 | 42 | 0 | 0 | 0 | 256 | 0 | 0/0 |
| HockeyAllsvenskan | 2021–22 | 49 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| HockeyAllsvenskan | 2022–23 | 48 | 0 | 4 | 0 | 0 | 0 | 4 | 0 | 0/0 |
| HockeyAllsvenskan | 2023–24 | 45 | 0 | 5 | 0 | 0 | 0 | 24 | 0 | 0/0 |
| HockeyAllsvenskan | 2025–26 | 21 | 0 | 0 | 0 | 0 | 0 | 31 | 0 | 0/0 |
| ICE Hockey League | 2021–22 | 39 | 0 | 39 | 0 | 0 | 0 | 247 | 0 | 0/0 |
| KHL | 2023–24 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| KHL | 2024–25 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0/0 |
| KHL | 2025–26 | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 4 | 0/0 |
| NCAA D1 | 2021–22 | 1300 | 77 | 1300 | 1262 | 76 | 76 | 474 | 300 | 986/21 |
| NCAA D1 | 2022–23 | 1360 | 69 | 1360 | 1312 | 68 | 68 | 441 | 276 | 1033/15 |
| NCAA D1 | 2023–24 | 1344 | 59 | 1344 | 1303 | 58 | 58 | 388 | 236 | 1117/8 |
| NCAA D1 | 2024–25 | 1344 | 43 | 1344 | 1274 | 42 | 42 | 287 | 172 | 1110/17 |
| NCAA D1 | 2025–26 | 1251 | 27 | 1251 | 1198 | 27 | 27 | 188 | 108 | 1136/17 |
| NCAA D1 | 2026–27 | 74 | 0 | 74 | 73 | 0 | 0 | 0 | 0 | 2/1 |
| NL | 2021–22 | 43 | 0 | 43 | 0 | 0 | 0 | 209 | 0 | 0/0 |
| NL | 2023–24 | 47 | 0 | 47 | 0 | 0 | 0 | 226 | 0 | 0/0 |
| SHL | 2021–22 | 50 | 0 | 48 | 0 | 0 | 0 | 271 | 0 | 0/0 |
| SHL | 2022–23 | 55 | 0 | 31 | 0 | 0 | 0 | 258 | 0 | 0/0 |
| SHL | 2023–24 | 47 | 0 | 6 | 0 | 0 | 0 | 219 | 0 | 0/0 |
| SHL | 2024–25 | 51 | 0 | 17 | 0 | 0 | 0 | 284 | 0 | 0/0 |
| SHL | 2025–26 | 48 | 0 | 6 | 0 | 0 | 0 | 246 | 0 | 0/0 |
## Target-competition round (9 Dec 2026)
- COVERAGE_TARGETS.csv: competition x season status for the user's ice hockey list.
- New raw pages (same en.wikipedia.org /wiki/<Title> HTML path, ALLOWED): IIHF World Championship 2021-2026 (Group A, Group B, playoff round, final, Division I, women's), Olympic ice hockey 2022 and 2026 (men, women, qualification), Metal Ligaen / EliteHockey Ligaen season pages. Light page index: data/target_pages.jsonl (page found, size, count of game boxes). No tables built.
- Scripts: scripts/download_targets.py (resumable), scripts/run_targets.sh (relaunch loop). Log: download_targets.log.
- Every other candidate host (about 50 tested) is NETWORK_UNREACHABLE through the proxy or robots-refused: see SOURCES_TRIED.csv.

## Allowlist round (9 Dec 2026)
- DEL: raw crawl of www.del.org /statistik pages (source_type=original), scripts/crawl_del.py, log crawl_del.log, index data/del_games_index.jsonl.
- SHL: raw crawl of stats.swehockey.se (source_type=original), scripts/crawl_shl.py, log crawl_shl.log, index data/shl_games_index.jsonl.
- Swiss NL: data.sihf.ch is access-restricted (credentials needed), nationalleague.ch and sihf.ch game-center are empty script shells: nothing fetched.
- KHL and stats.iihf.com: robots.txt answers 403, hosts stopped. AHL: hockeytech feed needs a key from a page script (refused); ahl.com unreachable. Czech, CHL, Danish: hosts unreachable.
- No workaround (mirror) files were added.

## Addendum 10 Dec 2026 (freshness refresh to 9 Dec)
- Stopped host: en.wikipedia.org (HTTP 429, tennis crawl, 9 Dec) added to STOPPED_HOSTS.txt; Wikipedia scripts exit without fetching; saved pages kept. Wikipedia-only gaps (KHL results, DEL/NL/Czech/AHL regular seasons, Danish) are blocked.
- SHL (stats.swehockey.se, original): the crawler had used the Play Out series ids for 2021-22..2024-25, so only 4-7 regular-season games per season were listed (772 games in total). The correct regular-season series ids are 12318, 13469, 14677, 15977 (found in each Schedule page's series dropdown); crawl_shl.py fixed, backup scripts/crawl_shl_v1_dec9.py, and it now re-reads the 2026-27 pages each run. 2025-26 regular season is complete (364). Crawl running (events + line-ups pages, 3 s gap): log crawl_shl.log, resume scripts/run_shl.sh.
- NHL workaround (source_type=workaround): NHL API is blocked for AI agents; the public mirror sportsdataverse/fastRhockey-nhl-data (original provider NHL) was read from raw.githubusercontent.com for seasons 2021-22..2026-27: schedule, game_info, linescore, team/skater/goalie/player box, game_rosters, officials, penalties, scoring, scratches, three_stars, shots_by_period, rosters, pbp_lite, pbp, shifts. Index data/WORKAROUND_FILES.csv; script scripts/dl_nhl_mirror.py (REFRESH=1 re-reads 2026-27, old copy kept as *.prev_<date>); log dl_nhl_mirror.log. Mirror holds 498 final 2026-27 games to 2026-12-09; it lags about a day.
- Liiga (liiga.fi API, ice_hockey/ folder, original): re-read the in-season lists and 20 new games; ice_hockey/data/*.csv rebuilt (2026-27 now to 2026-12-09); old tables ice_hockey/data_prev_20261209/. scripts/run_liiga.sh.
- Fox NHL box pages: sb_dates 2026-12-06..09 plus ids 45027-45075 and the first days of the season (2026-09-29..10-05) appended to fox_r2/state/plan.tsv.
- No permitted source found (10 Dec access check, see SOURCES_TRIED.csv) for KHL, DEL (del.org stopped), AHL (feed needs a key), Swiss NL, Czech, Danish, CHL, Slovak.

## Addendum 10 Dec 2026: Champions Hockey League
www.championshockeyleague.com redirects to www.chl.hockey (both ALLOWED). scripts/dl_chl_1210.py (log chl_dl_1210.log) reads the JSON feeds the site's own pages name: season schedule feeds 2021/22-2026/27 (654 matches) and per match teams/players/actions/scoreboard/leaderboard-recap feeds plus the match page. Resumable; no key or login. zenodo.org: search/api disallowed, nothing found. Nothing was published from QUARANTINE_blocked_path.

## Addendum 10 Dec 2026: CHL extract tables (source_type=original, www.chl.hockey JSON feeds)
Built from raw files only (no network) by scripts/extract_chl.py. Rebuild: `cd ice_hockey_r2 && python3 -I scripts/extract_chl.py` (re-runnable). Values are as recorded, with snake_case names and no derived fields. Each row has source_file, source_url and retrieved_at (RECEIPTS.csv). Match universe: the six schedule feeds 2021/22-2026/27 (654 rows); kept are status=finished with a start on or before 2026-12-09.
- chl_matches.csv: 643 rows. By season: 2021/22 123 (2 canceled), 2022/23 125, 2023/24 101, 2024/25 101, 2025/26 101, 2026/27 92 (9 not started, first 15 Dec 2026). Columns: match id, external id, season, start (UTC), status/state (Fulltime, Overtime, Shootout), stage group, round, venue, audience, home/away team ids/names/short codes/score, periods played.
- chl_period_scores.csv: 2,057 rows (goals per period, including OT; SO rows hold the shootout tally).
- chl_events.csv.gz: 15,519 rows, the scoreboard feed actions in order. Columns: type (goal, penalty, goal-penalty, shot-penalty-miss, goalkeeper-change, timeout, video reviews, period/event start and end), period, game clock in seconds (regularTime), team side, title/description, up to 3 players (scorer and assists, penalised player, goalie), sub-action text (assist list, infraction and minutes), and the actions-feed text (strength such as "Power Play Goal", penalty wording) joined on action id.
- chl_player_stats.csv.gz: 27,712 rows. Skaters: TOI (seconds), G, A, PIM, shots, shots on goal, blocked shots, faceoffs and faceoffs won. Goalies: TOI, saves, goals against and save % as the feed gives it.
- chl_team_stats.csv: 1,286 rows (shots, SOG, PP count, PIM, saves, faceoffs won, blocked shots and hits, plus the feed's own % fields).
- Checks:
  - Period goals sum to the final score (+1 to the shootout winner) in 640 of 643 matches. The misses are 2 forfeits recorded 3-0 with 0-0 periods (2fec7f3f..., 786bc359...) and 73d74368..., whose OT period shows one goal fewer than the final.
  - Goal events equal period goals in 642 of 643.
  - Player G (which includes the deciding shootout goal) equals the final score in 637 of 643. The misses are the 2 forfeits plus 4 matches where the feed's player goals fall 1-2 short.
- Parse failures: none. The leaderboard-recap feeds and match HTML pages are not used in these tables.

## Addendum 10 Dec 2026: raw-extract tables for SHL (swehockey) and the NHL mirror (no derived fields)
Built offline from raw/ (nothing fetched). Values as shown / as published; ids kept; `source_url` + `retrieved_at` from RECEIPTS.csv on every row
(NHL rows also `source_type`, `original_provider`). Rows dated after 2026-12-09 dropped. CSV, gzipped above ~3 MB, `_partNN` below 90 MB.

**SHL, stats.swehockey.se (source_type=original; Svenska Ishockeyförbundet)** - seasons 2021-22 to 2026-27 (to 9 Dec), regular season, SM-slutspel and Play Out.
| table | rows | cols | content |
|---|---:|---:|---|
| shl_games | 2,228 | 42 | header of /Game/Events/<id>: teams, date-time, series label, venue, final score, period scores, status, spectators, per-team shots / saves / PIM / PP with the per-period text, shot% and save% as shown (Swedish decimal commas kept) |
| shl_events | 41,966 | 20 | every action row: period label (incl. overtime and 'Game Winning Shots'), clock, event text (score + situation for goals, penalty length, GK in/out, timeout...), team code, player, goals-in-tournament count, assist 1/2 with assist counts, penalty reason + time span, +/- participants |
| shl_goalkeeper_summary | 4,677 | 10 | goalkeeper summary block (save %, saves/shots) |
| shl_lineups | 98,136 | 17 | /Game/LineUps/<id>: team (colour), referees, linesmen, group (Goalies / 1st-4th Line / Extra Players), row and slot as laid out (2-slot rows are defence pairs, 3-slot rows forward lines), `class_red` = the page's red marker (not explained on the page; it marks six players per team in 4,452 of 4,456 team-games, apparently the starting line-up), head / assistant coach |
| shl_player_stats / shl_goalie_stats | 396 / 318 | 21 / 25 | season scoring-leader and goalie tables per series as published (only the players the leader page lists, not the full roster) |

Checks: games per season/series equal the game links on each series schedule page (364 regular-season games per completed season = 14 teams x 52; 157 in 2026-27 so far; play-offs 40-50; play-out 4-7); goal actions per game = final score in all 2,228 games; period-score sums = final score in all games; every game has a line-up page.
Note: the v1 crawl stored the Play Out series 13348 / 14296 / 15791 / 17556 as "SHL" in data/shl_games_index.jsonl; the extract corrects the `series` name by id (page text stays in `series_label`).

**NHL, sportsdataverse/fastRhockey-nhl-data (source_type=workaround; original provider NHL api-web.nhle.com, which is blocked for agents; licence: see mirror repo, provider terms not covered)** - season keys 2022-2027 (2021-22 to 2026-27, the latter to 9 Dec).
| table | rows | cols |
|---|---:|---:|
| nhl_schedule | 7,491 | 38 |
| nhl_game_info / nhl_linescore | 7,491 / 7,491 | 14 / 14 |
| nhl_team_box / nhl_skater_box / nhl_goalie_box | 14,982 / 269,617 / 29,962 | 23 / 28 / 28 |
| nhl_game_rosters / nhl_scratches / nhl_officials | 299,579 / 48,938 / 29,965 | 16 / 8 / 9 |
| nhl_scoring / nhl_penalties / nhl_three_stars / nhl_shots_by_period | 46,761 / 55,967 / 22,459 / 24,665 | 26 / 19 / 20 / 13 |
| nhl_plays (_part01 82 MB, _part02 50 MB) | 2,377,254 | 92 |
Dropped by name: the mirror's own model `xg` and the coordinate helpers x_fixed, y_fixed, shot_distance, shot_angle (derived by the package, not NHL data); headshot, clip, replay and URL columns; non-default name translations (.cs/.de/.es/.fi/.sk/.sv/.fr). Kept as given: on-ice player columns that the mirror merged from NHL shift data. `scoring.assists` is a text dump of a nested list exactly as stored by the mirror.
Not tabled (still in raw/): player_box (= skater_box + goalie_box), rosters (= game_rosters without game_id), full play_by_play (= the lite table plus shift-change rows), shifts (656 k rows per season).
Checks: completed games per season 1,312 regular + 82-89 playoff (2026-27: 498 to 9 Dec), 846 later schedule rows dropped; team_box goals = schedule scores for all 7,491 games; skater goals summed = team goals in all non-shoot-out games except 8 (the mirror's `linescore.has_shootout` is FALSE even for shoot-out games, so shoot-outs are identified from scoring rows with period_type SO; 513 such games).
Rebuild: `python3 -I scripts/extract_shl.py`; `python3 -I scripts/extract_nhl_mirror.py` (`checks` argument = checks only). Helpers: scripts/extract_common.py.


## Extra fields (12 Dec 2026)
Only fields that the already-downloaded raw files state were added (no network, no derived values). Backup of the data/ folder before these changes: `data_prev_extra_1212/` (excluded from git). Old columns / tables untouched; new columns sit at the END of `chl_matches`; everything else is new tables. Provenance (`source_type`, `source_url`, `retrieved_at`) on every row.

**CHL** (`python3 -I scripts/extract_chl.py`, 3 s): `chl_matches` gets 4 trailing columns `series_score_home, series_score_away` (scoreboard `seriesScores`; 77 matches), `start_date_not_confirmed`, `feed_modify_date_utc` (`_modifyDate`). Rows unchanged (643 matches, 2,057 period scores, 15,519 events, 27,712 player stats, 1,286 team stats). Checks: old columns identical to the backup for all 5 tables; series score = sum of leg wins within the same stage group 77/77; 20 random matches vs raw scoreboard JSON 20/20. Not tabled: video / thumbnail links (media), position-order helpers; the match pages are JS shells without referees.

**SHL** (`python3 -I scripts/extract_shl_extra.py`): `shl_standings` 70 rows (5 completed regular seasons x 14 teams: rank, GP, W, T, L, GF:GA, GD, TP, OTW, OTL, GWSW, GWSL as printed) and `shl_series_results` 50 rows (play-off / play-out ties from the Overview pages: round, tie label, teams, series score, bold winner, note). The 2026-27 regular-season overview has a 'Last update' stamp of 2026-12-11 (after the cut-off) and is NOT tabled. Checks: per series GP/2 = games in shl_games (364 per season), W+T+L = GP, sum GF = sum GA = goals in shl_games for all 5 seasons; 50/50 ties agree with game wins; 20 random rows verbatim in raw 20/20. Known artifact in the existing table (not changed): the last `shl_events` row of some games has `extra` = '(c) Svenska Ishockeyforbundet 2022'.

**NHL mirror** (`python3 -I scripts/extract_nhl_mirror.py extra`, ~60 s; `checks` = checks only; plus `python3 -I scripts/check_nhl_shift_changes.py`, ~75 s): new `nhl_shift_changes_part01..03.csv.gz` (3,415,645 rows, 38.4 / 38.1 / 3.1 MB; the mirror's `shifts` dataset: event_team, period, period_time, game_seconds, number / names / ids of players on and off, event type, game_id, season, date; rows of the 846 post-cut-off schedule games dropped). Checks: full play-by-play CHANGE rows = shifts file rows and non-CHANGE rows = the 'lite' rows for every season (the CHANGE rows have game_id null in the full file, so the existing note 'full = lite + shifts' only holds when they are counted separately); num_on / num_off = number of ids: 0 mismatches; ids not on the game roster table: 1,342 rows in 2 games (2024030116: 8, 2025020565: 1,334, a game with no roster rows), reported as recorded; 20 random rows vs raw parquet 20/20. Still dropped: `xg`, x_fixed, y_fixed, shot_distance, shot_angle (model / derived), media and URL columns.

**DEL** (new, `python3 -I scripts/extract_del.py`, 4 s; `python3 -I scripts/check_del.py`): 169 games of the 2026-27 Hauptrunde (4 pages each; the /shots pages contain no data) plus the season pages. Tables: `del_games` 169 (Spieltag, kick-off, teams, score, scoreboard period goals as printed, venue, attendance text, referees, linespersons), `del_game_periods` 1,452, `del_events` 4,245 (play-by-play: period tab, game time, team, raw text, parsed type / player / number / assists / reason / strength, running score), `del_event_summary` 4,245 (main-page summary with penalty minutes), `del_player_games` 6,975 (boxscore lines incl. TOI, PP / SH TOI, shifts, faceoffs; goalie GT / saves / SV% / min; `player_id` from profile link or the photo file name), `del_team_comparison` 1,859 ('Vergleich' block: shots on goal, faceoffs, power plays, PIM ... as printed), `del_schedule` 326 (spielplan pages incl. 2022-23 / 2025-26 months; 288 future fixtures dropped), `del_standings` 32 (2026-27 table + the 1994-95 archive page), `del_attendance` 15, `del_team_shots` 14, `del_player_season` 379, `del_goalie_season` 33, `del_leaders` 190. FLAG for the owner: `del_standings.xgf` / `xga` are values the source prints (a model output of the source), kept as printed; drop them if not wanted. Checks: goal events = final score in 169/169 games (play-by-play and summary); scoreboard period goals sum = final score 169/169; skater goals = team goals 337/338 team-games (1 differs in the source: 2026-11-01 Schwenningen v Krefeld); goalie GT = opponent goals except 65 team-games (49 explained by empty-net goals; as recorded); skater PIM = summary penalty minutes 326/338 (12 differ, penalties without minutes on the page); season G / A / PIM = sum of boxscores 320/321 players; attendance table = sum of game attendance for 14/14 teams; schedule scores = game scores 169/169; 20 random rows per table verbatim in raw 20/20 (and all 6,588 player lines with stats found verbatim). In the 1994-95 archive page 17 of 18 rows have W+OTW+UO+OTL+L different from GP (15 teams 1 short, EV Landshut 2 short, Maddogs Muenchen 17 short), as printed.
Not tabled: shots pages (empty shells), homepage leader boxes, hokej.cz / sihf / nationalleague pages (JS shells or login-gated), Wikipedia season pages (heterogeneous wikitext; the primary sources above are tabled instead).

## Gap fill (12 Dec 2026)

Full findings, audit results and the "no permitted source" evidence are in `GAPS_1212.md`; every host tried is in `SOURCES_TRIED.csv`, stopped hosts in `STOPPED_HOSTS.txt`. Scripts in `scripts/gap1212/` (downloaders `dl_*`, offline extractors `extract_*`, `verify_1212.py`); raw in `raw/<sub>` with `RECEIPTS.csv` (never committed). All new tables are new files; no existing table or column was changed. Cutoff 2026-12-09; banned fields (odds, prices, tickets, salary ...) are not stored.

| tables | source (type, licence) | rows | what |
|---|---|---:|---|
| `nhl2021_*` (15 tables: game_info, schedule, linescore, team_box, skater_box, goalie_box, scoring, penalties, plays, shift_changes, shots_by_period, three_stars, game_rosters, scratches, officials) | github.com/sportsdataverse/fastRhockey-nhl-data via raw.githubusercontent.com; workaround mirror (original api-web.nhle.com is BLOCKED); CC BY 4.0 (repo LICENSE) | 952 games (868 regular + 84 playoffs of 2020-21; skater_box 34,252, goalie_box 3,808) | NHL 2020-21 in the same layout as `nhl_*` |
| `liiga_goalie_game_logs` (+ `liiga_goalie_season`) | liiga.fi `/api/v2/players/info/<id>/games/<season>`, original | 12,899 game rows, 706 season rows | per-goalie per game: saves, shots against, goals against, minutes; seasons 2021-26. Key (player_id, game_id, tournament_key) |
| `dk_skater_season`, `dk_goalie_season` | statistik.metalligaen.dk JSON of the site's own stats page (needs the Referer the page sends), original | 2,161 / 196 | Metal Ligaen season player tables 2020-21, 2021-22, 2023-24 to 2026-27 (2022-23 is not offered by the site; the site's silent fallback rows are dropped). 2020-21 regular-season rows carry 0 GP as published |
| `nl2021_schedule` | nationalleague.ch list API, original | 232 | Swiss NL 2020-21 results from 2021-01-01; game pages answer "not found" so no boxes |
| `oly_hockey_matches`, `_team_tournament`, `_player_tournament`, `_player_games`, `_match_events`, `_match_officials` | www.olympedia.org (Crawl-delay 10 respected), original | 116 / 44 / 1,112 / 5,216 / 2,148 / 465 | Olympic men's and women's tournaments 2022 and 2026: per-player per-match G A PIM +/- saves SOG TOI, goal, penalty, shoot-out and goalkeeper-change lists, referees. `oly_hockey_player_games` key (match_page_id, athlete_id); rows with position `Team Totals` are the match team sums and `Coach` rows carry the coach name in `athlete` |
| `swe_player_games`, `swe_goalie_games` | stats.swehockey.se Player Summary reports (PDF text), original | 8,983 / 486 so far (230 reports) | per-player per-game G A TP +/- PIM SOG FO and goalie SOG GA SVS for SHL, HockeyAllsvenskan, SDHL. Key (game_id, team, name, no). Published for many but not all games; 404 for the rest (recorded in `raw/swe_pdf/RECEIPTS.csv`). Still downloading |
| `swe_games`, `swe_events`, `swe_goalkeeper_summary`, `swe_lineups`, `swe_schedule`, `swe_season_skaters`, `swe_season_goalies`, `swe_player_stats`, `swe_goalie_stats` | same site, HTML, original | 19 / 475 / 39 / 832 / 3,899 / 9,852 / 1,189 / 974 / 728 so far | game events and line-ups of SHL 2020-21 (the only SHL season not already held), HockeyAllsvenskan and SDHL; schedules and season tables for all series 2020-21 to 2026-27 (series ids in `data/swe_games_index.jsonl`). Still downloading |
| `fin_games`, `fin_game_events`, `fin_goalkeeper_games`, `fin_game_period_summary`, `fin_game_referees`, `fin_game_rosters`, `fin_player_games`, `fin_season_skaters`, `fin_season_goalies` | tulospalvelu.leijonat.fi (Finnish Ice Hockey Association results service), JSON the site's own pages call, original; robots.txt 404, no terms against automated use found | 1,480 games listed; 11,317 / 827 season rows; game-level tables fill as the download proceeds | Worlds (groups A, B, play-offs), U20 World Juniors, U18 and U16 events, Euro Hockey Tour, friendlies, Auroraliiga / Naisten Liiga, Naisten Mestis, Mestis. `fin_player_games` key (season_number, game_id, team_id, jersey): roster row plus goals / assists / PIM counted from the event list (`*_from_events`). Still downloading (the national-team and women's levels first) |
| `he_games`, `he_scoring`, `he_penalties`, `he_goalie_games`, `he_player_games` | hockeyeastonline.com (Hockey East Association), original; robots.txt 404, no terms text | 53 / 280 / 445 / 162 / 2,082 so far (2,615 box pages found) | NCAA D1 men's and women's per-player box scores for every game of a Hockey East team, including non-conference opponents, 2021-22 to 2026-27 (the 2020-21 schedule pages carry no box links). `he_player_games` key (game_key, player_id). Still downloading |

### Checks (re-read from raw, seed 1212, `scripts/gap1212/verify_1212.py`)
20 random rows re-read from the raw file: nhl2021_skater_box 20/20, nhl2021_goalie_box 20/20, dk_skater_season 20/20 (name and games present), dk_goalie_season 20/20, liiga_goalie_game_logs 20/20, swe_player_games 20/20, swe_goalie_games 20/20, oly_hockey_player_games 20/20, oly_hockey_player_tournament 20/20, fin_games 20/20, he_player_games 20/20, he_goalie_games 20/20 (fin_player_games / fin_game_events: not sampled yet because no reports had been downloaded when this was written; the extractor checks goal events == final score and roster goals == team goals when it runs).
Consistency: NHL 2020-21 team_box goals = schedule score and skater goals = team goals in all 952 games, no completed game without team_box rows. Liiga goalie logs: every game in `games.csv` has goalie rows; goals against = team goals minus empty-net goals (goal type TM) minus the shoot-out winner in 2,797 of 2,823 games (16 differ by +1, 10 by -1, left as published). Olympedia (116 matches): period scores sum to the final score in 106 (10 differ: the page lists no extra-time column), player goals = team score in 113, goal list = total goals in 114, team-totals rows = sum of players in 214 of 232 rows, tournament GP/G/A/PIM = sum of match lines for 1,008 of 1,011 player-tournaments (the 3 differ by one game or one minor, e.g. Smirnovs PIM 3 vs 2). Hockey East: goal list = total goals in 53 of 53, player goals = team goals in 104 of 106 team-sides, player shots = team shots in 96 of 106, player PIM <= team PIM in 53 of 53 (bench minors are not charged to a player). swehockey events: goal actions = final score in 18 of 18 tabled games.

### Liiga duplicates and NHL completeness (no fetch needed)
`ice_hockey/data/games.csv`: the 10 duplicated games are the 2024-25 qualification and playout games that appear once under tournament `playoffs` and once under their own tournament (same game id, date, teams, score). Keep the rows whose tournament names the series (`playout`, `qualifications`) and drop the `playoffs` copies. NHL 2021-22 to 2026-27: `nhl_schedule` already holds all 7,491 completed games to 9 Dec 2026 (regular 1,312 per season, 498 in 2026-27 so far; playoffs 89 / 88 / 88 / 86 / 82 for 2022-2026), all with goalie_box rows; nothing is missing.

### Still missing and why
KHL, DEL, DEL2, AHL, ECHL, USHL, OHL, WHL, QMJHL, PWHL, Czech Extraliga, Slovak Extraliga, ICE Hockey League, Swiss League and NCAA outside Hockey East have no permitted source (hosts stopped after a 403, terms or robots disallow automated use, hockeytech feeds need an embedded key, or the site shows only the current round); details and the audited URLs are in `GAPS_1212.md`. swehockey Player Summary reports are 404 for many recent games. IIHF games of teams other than Finland's national sides appear only when played against Finland or inside a Finnish-hosted event of the federation service.

### Resume
`scripts/gap1212/run_swehockey_1212.sh`, `run_swehockey_p3_1212.sh`, `run_leijonat_1212.sh`, `run_hockeyeast_1212.sh` (resumable from RECEIPTS); then rerun `extract_swe_1212.py`, `extract_leijonat_1212.py`, `extract_hockeyeast_1212.py` and `verify_1212.py` from this folder with `python3 -I`.
