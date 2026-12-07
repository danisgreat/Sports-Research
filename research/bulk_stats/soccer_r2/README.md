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
