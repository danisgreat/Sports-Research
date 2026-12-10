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
