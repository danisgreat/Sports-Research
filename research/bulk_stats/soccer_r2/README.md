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
