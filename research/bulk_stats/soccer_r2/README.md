# soccer_r2 (6 Dec 2026)
Round-two soccer gap fill. Sources and refusals: SOURCES_TRIED.csv, AUDIT_LOG.csv, STOPPED_HOSTS.txt. Receipts: RECEIPTS.csv. Scripts in scripts/ (resumable; crawl_11v11.py stopped early, rerun to continue).
## Results (openfootball Football.TXT, Wikipedia for A-League 2025-26+, Ligue 1 2026-27 after Sept)
data/games_openfootball_r2.csv, goals_openfootball_r2.csv (Ligue 1 2025-26 goals), wiki_results.csv (cross-check and newer results), wiki_footballbox_*.csv, wiki_managers*.csv, managers_by_game_derived.csv.
Eredivisie, Primeira, Brasileirao, Championship 2021 to 2026-27 to date; A-League 2021-22 to 2024-25 (openfootball), 2025-26 and 2026-27 from Wikipedia only.
## Detail
- Brasileirao 2021-24: managers, formations, team stats, goals, cards (brasileirao_*.csv).
- A-League 2024-25: 20 matches line-ups (skillcorner_*.csv).
- 11v11 www.11v11.com (script ALLOWED), final: 6,046 match pages fetched, all HTTP 200, 118 MB folder. Parsed to m11_matches.csv (6,046), m11_lineups.csv (63,225 rows), m11_subs.csv (16,776), m11_goals.csv (6,310), m11_cards.csv (8,685).
  Gives score, referee, venue, attendance, managers; line-ups (starters and bench with position), substitutions, goals with minute, cards. No xG, shots or possession. Championship pages carry no line-ups, subs or cards in the page (only score, referee, venue, managers); Premier League and CL carry them (CL line-up rows are fewer: some matches list only part of the squad).
  Cross-check against openfootball/round one on shared played games: see table. Team map: data/_team_map_11v11.csv (433 rows, 1 unverified left blank).
  Failures: none refused or stopped. 49 URLs with non-ASCII slugs first failed with UnicodeEncodeError; fetchlib now percent-encodes the path and they were fetched on the rerun. Parser fixed for clubs without a link in the header (empty team names before).

| comp | season | matches listed | played (score) | line-up rows | shared with openfootball | scores agree |
|---|---|---|---|---|---|---|
| ENG-CH | 2021-22 | 557 | 557 | 0 | 557 | 556 |
| ENG-CH | 2022-23 | 557 | 557 | 0 | 557 | 556 |
| ENG-CH | 2023-24 | 557 | 557 | 0 | 557 | 557 |
| ENG-CH | 2024-25 | 556 | 556 | 0 | 556 | 556 |
| ENG-CH | 2025-26 | 557 | 557 | 0 | 557 | 556 |
| ENG-CH | 2026-27 | 287 | 226 | 0 | 95 | 95 |
| ENG-PL | 2021-22 | 380 | 380 | 10982 | 380 | 380 |
| ENG-PL | 2022-23 | 380 | 380 | 11005 | 380 | 380 |
| ENG-PL | 2023-24 | 380 | 380 | 11000 | 380 | 380 |
| ENG-PL | 2024-25 | 380 | 380 | 11008 | 380 | 380 |
| ENG-PL | 2025-26 | 380 | 380 | 11010 | 380 | 380 |
| ENG-PL | 2026-27 | 179 | 136 | 3944 | 59 | 59 |
| UEFA-CL | 2021-22 | 125 | 125 | 729 | 123 | 123 |
| UEFA-CL | 2022-23 | 125 | 125 | 762 | 125 | 125 |
| UEFA-CL | 2023-24 | 125 | 125 | 513 | 125 | 122 |
| UEFA-CL | 2024-25 | 189 | 189 | 748 | 189 | 187 |
| UEFA-CL | 2025-26 | 189 | 189 | 1121 | 189 | 188 |
| UEFA-CL | 2026-27 | 143 | 89 | 403 | - | - |

Unlinked played matches: UEFA-CL 2026-27 (89, round one has no 2026-27 CL results; use wiki_cl_matches.csv) and 2 in CL 2021-22.
## Gaps
- No permitted source for Ligue 1, Eredivisie, Primeira Liga, Brasileirao 2025+, A-League match stats or line-ups; no xG/shots for the Big Five or CL (stat sites refused or unreachable).
- Championship line-ups not available on 11v11.
- Fox (foxsports.com) not requested; it would cover EPL, Bundesliga, La Liga, Serie A, CL line-ups and stats.

## Target-competition round (9 Dec 2026)
COVERAGE_TARGETS.csv = audit of the user's list (UCL, EPL, La Liga, Serie A, Bundesliga, Ligue 1, WC/Euro/Copa, Championship, Brasileirao + Libertadores, Eredivisie, Primeira, MLS, Europa League). Regenerate with `python3 -I scripts/coverage_targets.py` (counts only).
New raw downloaded (no derived tables built), each with an index data/targets_index_<source>.csv (competition, season, kind, url, status, raw_path), RECEIPTS.csv, AUDIT_LOG.csv:
- tgt_github.py: openfootball WC 2022/2026, Euro 2020/2024, Copa America 2021/2024, Europa League 2021-22..2024-25; martj42/international_results (results, goalscorers, shootouts); StatsBomb open data (matches, line-ups, events, then 360) for WC 2022, Euro 2020, Euro 2024, Copa America 2024, MLS 2023 (6 matches).
- tgt_11v11.py: Europa League 2021-22..2026-27, World Cup 2022/2026, Euro 2020/2024, Copa America 2021/2024 match pages.
- tgt_wiki.py (done): Wikipedia pages for WC, Euro, Copa America, Europa League, MLS, Copa Libertadores.
- tgt_rsssf.py (done): www.rsssf.org tournament pages.
Run/resume: `cd soccer_r2; nohup scripts/run_targets.sh <tgt_github|tgt_11v11|tgt_wiki|tgt_rsssf> &` (relaunch loop, resumable via RECEIPTS, stops on 403/429). Logs in logs/.
Gaps: no permitted per-match feed for MLS, Copa Libertadores, Ligue 1, Eredivisie, Primeira Liga detail; see SOURCES_TRIED.csv.

## Workaround files (source_type=workaround, owner amendment 2026-12-09)
Only used where the original provider is refused or unreachable. Index: data/targets_index_workaround.csv (source_type, original_provider, mirror_repo, licence_note, url, status, raw_path, retrieved_at). Commit hashes cannot be read (api.github.com and github.com are refused); retrieval time is the version marker.
- xgabora/Club-Football-Match-Data (MIT), original football-data.co.uk: raw/mirror/xgabora_Club-Football-Match-Data_main_data_Matches.csv.gz. Whitelist of 23 raw columns (division, date, time, teams, FT/HT score, shots, shots on target, fouls, corners, cards); odds, Elo and derived columns were dropped by name before storage (SANITIZED.csv). Ends 2026-09-03; USA and BRA end 2024.
- JaseZiv/worldfootballR_data (FBref data, archived, no licence file): raw/mirror/*_match_results.rds for FRA NED POR USA BRA ENG ESP ITA GER plus all_competitions.csv. Stale: ends 2022-10 to 2023-06 (checked by reading the max Date; needs R/pyreadr). No 2025-26 xG is available from any permitted source.
Scripts: scripts/tgt_mirror.py and tgt_mirror2.py (resumable, 2 s spacing).

## Freshness round, 10 Dec 2026 (data cutoff 2026-12-09)
- 11v11 refresh (scripts/refresh_11v11.py, relaunch loop run_refresh_11v11.sh, log logs/refresh_11v11.log): current-season lists re-fetched (dated raw copy `*_20261210`), 51 match pages (re)fetched. m11_* tables re-parsed (parse_11v11.py now skips Europa League/WC/Euro/Copa pages, which stay raw). Last dated result: EPL 2026-12-06, Championship and Champions League 2026-12-09. 11v11 lists lag a day or two.
- Mutable-source refresh (scripts/refresh_mutable.py, log logs/refresh_mutable.log, per-URL result data/refresh_log_20261210.csv): openfootball big-four 2026-27 files changed; Ligue 1, Eredivisie, Primeira, Championship, Brasileirao openfootball files unchanged (they stop about 2026-09-20); martj42/international_results unchanged; workaround mirror xgabora/Club-Football-Match-Data re-fetched, identical to 9 Dec copy (still ends 2026-09-03, so Sept-Dec 2026 team stats are NOT available from any permitted mirror); football-data.co.uk itself now answers BLOCKED to the access check.
- Wikipedia: about 40 current-season pages were re-fetched on 10 Dec before the coordinator stopped en.wikipedia.org (host-level stop after HTTP 429 in the tennis crawl). From now on no request goes to that host (fetchlib.py BLOCKED_HOSTS, STOPPED_HOSTS.txt). Saved pages stay and were re-parsed (wiki_results, wiki_cl_matches). Gaps that need Wikipedia (dated Sept-Dec 2026 results for Ligue 1, Eredivisie, Primeira, Brasileirao) are blocked (host stopped).
- Fox (fox_r2, `python3 scripts/crawl.py state/plan.tsv`, log fox_r2/state/crawl.log): sb_dates tasks appended for premier-league, bundesliga, la-liga, serie-a (2026-12-06..09 and 2025-08-01..2026-06-01), champions-league, europa-league, eredivisie, mls (2026 and 2025, then back to 2022-23). Fox has no Ligue 1, Primeira Liga or Championship scoreboard slug. Fox shares one connection lock with other sports, so it is slow; check COVERAGE_TARGETS.csv (rerun `python3 -I scripts/coverage_targets_v2.py`, counts are computed from the files) for progress.
- COVERAGE_TARGETS.csv is now produced by scripts/coverage_targets_v2.py: games_saved is the largest played-result count among the listed sources, with each source's count and last dated result in the `source` column.
- Resume: bulk_stats/resume_all.sh lines `fox_soccer_plan` and `soccer_refresh`.

## Premier League match-centre extract tables (10 Dec 2026)
Source: Premier League match-centre feed, sdp-prem-prod.premier-league-prod.pulselive.com/api (keyless; source_type=original). Raw: raw/official/premierleague/sdp/<season id>/ (mwNN.json.gz match lists; <matchId>_{stats,lineups,events}.json.gz). Built by `python3 -I scripts/extract_pl_sdp.py` (reads disk only, re-runnable). Files named pl_sdp_probe* are ignored (option `--use-probe-lists` uses the 2026 mw14/mw15 lists that RECEIPTS maps to probe files; it fills kickoff/score for the 9 matches noted below).
Every row carries source_file, source_url, retrieved_at (from RECEIPTS.csv). Values as the feed gives them; the only computed field is kickoff_utc (kickoff minus the stated BST/GMT offset).
| table | rows | columns |
|---|---|---|
| data/pl_sdp_matches.csv | 2,033 (2021-22 380, 2022-23 380, 2023-24 380, 2024-25 379, 2025-26 375, 2026-27 139) | match_id, season_id, season, competition_id, competition, matchweek, period, result_type, kickoff, kickoff_timezone, kickoff_utc, clock, home/away_team_id, _name, _short_name, home/away_score, home/away_half_time_score, home/away_red_cards, ground, attendance, in_match_list, has_stats, has_lineups, has_events |
| data/pl_sdp_team_stats.csv.gz | 652,368 (long form; 281 stat names incl. expectedGoals, expectedAssists, possessionPercentage, totalScoringAtt; 109-281 per team-match) | match_id, season, team_id, side, stat_name, value |
| data/pl_sdp_lineups.csv.gz | 81,249 (11 starters per team in all 4,066 team-matches) | match_id, season, team_id, side, formation, player_id, first_name, last_name, known_name, role (starter/sub), lineup_row, lineup_slot (position in the formation grid as given, row 1 = goalkeeper), sub_list_order |
| data/pl_sdp_events.csv.gz | 30,021 (5,943 goals, 8,398 cards, 15,680 subs) | match_id, season, side, team_id, team_name, event_type, list_order, period, minute, timestamp, goal_type, card_type, player_id, player_name, assist_player_id, assist_player_name, player_on_id/_name, player_off_id/_name, other_fields_json |
Gaps and checks:
- Match counts equal the FullTime entries of the saved match lists for every season (2021-2025); every match has stats, line-ups and events files.
- 2024-25 has 379 of 380: Wolverhampton Wanderers v Aston Villa is in no saved list. The matchweek-24 list holds 10 matches (it also carries the rescheduled Everton v Liverpool) and returns a `_next` page cursor that the downloader did not follow (lists are paged at 10).
- 2025-26 has 375 of 380: Bournemouth v Leeds United, Burnley v Manchester City, Wolverhampton Wanderers v Arsenal, Brighton and Hove Albion v Chelsea, West Ham United v Arsenal are in no saved list (these teams are absent from the matchweek 31, 34 and 36 lists). The matchweek 26, 33 and 36 lists each return a `_next` cursor that was not followed, so these fixtures sit on unfetched second pages.
- 2026-27: mw14.json.gz and mw15.json.gz are absent (those list URLs were saved only as raw/official/pl_sdp_probe_mw14/15.json.gz). So 9 played matches (2645326-2645334) have stats/line-ups/events but in_match_list=0, with no matchweek, kickoff, score or attendance (team ids and names come from the events file). Match 2645325 exists only as probe files and is not in the tables.
- The feed carries no referee, shirt numbers, named positions or captain. 24 squad players appear in neither the starting grid nor the sub list (role empty). Attendance missing for 29 matches (incl. the 9 above). goals events have assist_player_id, which is empty where none was given. fastestPlayer is stored as stat_name `fastestPlayer.playerId`.

## Addendum 10 Dec 2026: raw-extract tables for StatsBomb, the .rds / CSV mirrors and martj42 (no derived fields)
Built offline from raw/ (nothing fetched). Values as recorded; ids kept; `source_type`, provider, licence, `source_file` / `source_url`, `retrieved_at`
(RECEIPTS.csv) on every row. Rows dated after 2026-12-09 dropped. CSV, gzipped above ~3 MB. Premier League SDP tables are built by a separate script and are not covered here.

| table | rows | cols | source | source_type |
|---|---:|---:|---|---|
| statsbomb_matches | 204 | 43 | StatsBomb open-data via raw.githubusercontent.com: FIFA World Cup 2022 (64), Euro 2020 (51), Euro 2024 (51), Copa America 2024 (32), MLS 2023 (6); StatsBomb Public Data User Agreement (attribution) | original |
| statsbomb_lineups | 12,777 | 23 | one row per player per position spell (from/to clock and period, start/end reason); cards as recorded JSON text; unused substitutes have one row with empty position | original |
| statsbomb_events | 737,335 | 28 | core event columns only: id, index, match, period, timestamp, minute, second, type, possession (+team), play pattern, team, player, position, location x/y, end_location (JSON text), duration, under_pressure, outcome (from the event's own sub-object; empty = none recorded, e.g. completed pass), `shot_statsbomb_xg` as given. Pass/carry/duel detail and 360 freeze frames (raw/statsbomb/three-sixty, 165 MB) not tabled | original |
| worldfootballr_match_results | 132,022 | 27 | FBref match results as committed by JaseZiv/worldfootballR_data (.rds read with pyreadr from a temp copy): ENG ESP GER ITA NED POR BRA USA, all tiers in the files; Home_xG / Away_xG as given by FBref; stale, ends 2022-10 to 2023-06; no licence file in the repo | workaround |
| xgabora_matches | 238,858 | 29 | football-data.co.uk results and match stats via xgabora/Club-Football-Match-Data (MIT): 23 whitelisted raw columns (odds / Elo removed at download); ends 2026-09-03 | workaround |
| martj42_results / _goalscorers / _shootouts / _former_names | 50,093 / 47,914 / 734 / 36 | 15 / 15 / 11 / 10 | martj42/international_results (CC0), copies re-read 10 Dec (raw/refresh/*_20261210) | original (maintainer's own compiled dataset, fetched from the GitHub raw host) |

Not parsed: the other 36 files in raw/mirror are 404 bodies (cups / understat .rds paths, footballcsv cache, alternative xgabora names, LICENSE copies) and hold no data.
Checks: every StatsBomb match has events and line-ups; goals counted from events (shots with outcome Goal + 'Own Goal For', shoot-out excluded) equal the published score in all 204 matches; martj42 scorer counts equal the result in all but 7 of the 15,540 matches that list scorers (source lists not every scorer); martj42 results per year 2021-2026: 1115 / 969 / 1065 / 1231 / 1001 / 980.
Rebuild: `python3 -I scripts/extract_statsbomb.py`; `python3 -I scripts/extract_soccer_mirrors.py` (needs pyreadr, installed 10 Dec with pip). Helpers: scripts/extract_common.py.

## FotMob raw-extract tables (11 Dec 2026)
Source: www.fotmob.com server-rendered pages (source_type=original; robots allow pages): league match-list pages `/leagues/<id>/matches/<slug>?season=<s>` and `/match/<id>` (the pageProps JSON of each page). Raw: raw/fotmob_1210/ (downloader scripts/dl_fotmob_1210.py, log fotmob_dl_1210.log, RECEIPTS.csv). Built by `cd soccer_r2 && python3 -I scripts/extract_fotmob.py` (reads disk only, about 3 minutes, re-runnable). **The download was still running (Copa Libertadores 2025 and the end of the run still to come), so the tables reflect the files on disk at the time of the run (11 Dec 2026 04:38 UTC); rerun the command to rebuild after the download finishes.** Files that are unreadable or truncated are skipped and counted (none at this run).
Values as recorded; no derived columns. `league`/`season` come from the list page that names the match id (FotMob names, e.g. season 2025/2026 or 2026); `match_league_id` is the id on the match page (sub-competitions such as MLS 10000002). Every row carries source, source_type, source_file, source_url, retrieved_at (RECEIPTS). Odds, bookmaker, betting, fantasy, poll, prediction, insight and market-value fields are not tabled (whitelist read; stat keys/titles and all page key names checked against the banned list; page keys hit: marketValue, totalStarterMarketValue in the line-ups, and "Price" which is the surname of a player used as a key in header.events, not a price). Matches dated after 2026-12-09 are dropped (none present at this run).
| table | rows | content |
|---|---:|---|
| data/fotmob_matches.csv.gz | 6,761 | one row per match: league, season, ids, teams, kickoff_utc, status (FT / AET / Pen / AW), score, penalties, aggregate string, red cards, half timestamps as recorded, round, formations, line-up ratings, venue, referee, attendance, player of the match, weather (as recorded), has_* flags, list page used |
| data/fotmob_team_stats.csv.gz | 1,761,906 | long form: match, period (All, FirstHalf, SecondHalf, extra-time halves), side, team_id, group, stat key/title, value, total (denominator of "x of y" stats), format; includes xG, xG open play / set play / non-penalty, xGOT, shots, possession, big chances, passes, duels, cards |
| data/fotmob_player_stats.csv.gz | 287,647 | one row per player per match, wide: one column per FotMob stat key (value, plus `_total` for "x of y" stats): minutes_played, goals, assists, expected_goals, expected_assists, xg_and_xa, shots, passes, tackles, interceptions, duels, keeper stats, FotMob rating (`rating_title`), physical metrics where the match has tracking. Column dictionary: data/_fotmob_player_stat_columns.csv |
| data/fotmob_lineups.csv.gz | 314,166 | per person per match: role starter / sub / unavailable (injury type, expected return) / coach, formation, shirt number, position_id and usual_playing_position_id (numeric as given), grid layout x/y, captain flag, rating, substitution events as JSON |
| data/fotmob_events.csv.gz | 111,296 | Goal (assist, own goal, score after, shot xG link), Card, Substitution (player in / out), MissedPenalty, VAR with minute and added minute; penalty-shoot-out kicks flagged (list_name penaltyShootoutEvents) |
| data/fotmob_shots.csv.gz | 178,354 | extra: the shot map, one row per shot with expected_goals, expected_goals_on_target, x/y, situation, shot type, period |
Not tabled: momentum, heat/attacking zones, pass networks, live-ticker text, pre/post-match editorial text, season-to-date top scorers/players, team form lists, per-player rankings, commentary and half/added-time marker events.
Checks (run of 11 Dec 04:38 UTC; per league and season in data/_fotmob_coverage_by_league_season.csv, all checks in data/_fotmob_checks.csv, failures in data/_fotmob_check_mismatches.csv):
- Listed on the 27 list pages 8,731 matches; 6,867 finished on or before the cutoff (the downloader target); 6,761 match pages found and parsed; 106 not fetched yet (Copa Libertadores 2025: 103 still to come; Championship 2025/26: 3 listed finished but no page saved). Every other league and season is complete against its list.
- Match ids are unique (6,761 distinct); every fetched page is on a list page.
- Score equals the sum of goal events (shoot-out excluded) in all 6,759 matches that have events. 2 matches have no events: Nantes v Toulouse 0-0 (Ligue 1 2025/26, consistent) and match 5261460 (Copa Libertadores 2026, awarded win 0-3, no events and no stats; the only score mismatch).
- Player goals equal the team score in 6,185 of 6,760 matches; adding own goals recorded for the opposing team gives equality in all 6,760.
- All 13,522 team line-ups have 11 starters.
- Matches without stats: 1 (the awarded Copa Libertadores match above); all other leagues, including MLS, Copa Libertadores 2026, Liga Portugal, Eredivisie and the World Cup, have xG-level coverage (team stats, player stats, line-ups, shot map).
