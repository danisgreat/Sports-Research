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
