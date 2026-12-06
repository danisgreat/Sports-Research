# Soccer bulk stats: EPL, Bundesliga, La Liga, Serie A, Ligue 1, Champions League, A-League Men; 2021-22 to 2026-27 to date (retrieved 6 December 2026)

## Sources and audit answers (ml.source_audit before each host/path type; AUDIT_LOG.csv)
| source | host | claude_agent | script (bulk reader) | used? |
|---|---|---|---|---|
| openfootball Football.TXT: england, deutschland, espana, italy, champions-league (public domain) | raw.githubusercontent.com | NO_RULES_FILE | NO_RULES_FILE | yes: results, half-time, goal scorers |
| openfootball/football.json fr.1 (Ligue 1), au.1 (A-League) (public domain) | raw.githubusercontent.com | NO_RULES_FILE | NO_RULES_FILE | yes: the Ligue 1 .txt files could not be found by name (openfootball/europe/france/<season>/... tried with 12 names: 404) |
| StatsBomb Open Data (free for research; credit "StatsBomb" when publishing) | raw.githubusercontent.com | NO_RULES_FILE | NO_RULES_FILE | yes: the only in-scope seasons it has |
| ESPN Australia /football/match, /football/team/squad, /football/scoreboard | www.espn.com.au | ALLOWED | BLOCKED | **no** (see below) |
| ESPN Australia /football/lineups, /football/matchstats, /football/fixtures/.../date/, /scoreboard/_/league/.../date/ | www.espn.com.au | BLOCKED | BLOCKED | no |
| openfootball.github.io page indexes | openfootball.github.io | RULES_UNKNOWN | RULES_UNKNOWN | no |
| site.api.espn.com, premierleague.com, ligue1.com, uefa.com, aleagues.com.au, keepup.com.au, kicker.de, bbc.com, flashscore, sofascore | | RULES_UNKNOWN | RULES_UNKNOWN | no |
| skysports.com | | ALLOWED | BLOCKED | no |
| fbref, football-data.co.uk, understat, transfermarkt, fotmob, worldfootball | | refused (owner list) | | no |

**Why no ESPN detail:** ESPN's robots.txt disallows the `anthropic-ai` token for the whole site (and GPTBot, ChatGPT-User). Claude-User is not named, so single person-initiated page reads show ALLOWED, but this job
is a scripted bulk download of ~10,000 match pages. The repository's audit module treats every bulk download as the SCRIPT reader (all eight agent tokens must be permitted: ml/source_audit.py, ml/bulk_history.py),
and for that reader ESPN is BLOCKED. Lineups and matchstats paths are blocked even for Claude-User. ESPN was not used.

## Tables (data/)
- games.csv: one row per fixture to 2026-12-05: round, date, kickoff as written in the source, home/away team names exactly as written, FT, HT, 90-minute score, extra time flag, penalties, status
  (played / no_result_in_source / canceled). game_id = <code>-<season>-<date>-<home slug>-vs-<away slug> (openfootball has no ids). Kick-off times are given as written: the files mix local and UTC times between seasons, so no UTC conversion was made.
- goals.csv: goal scorers, minute, added time, penalty, own goal, from the openfootball scorer lines (only present in the 2025-26 files of EPL, Bundesliga, La Liga, Serie A). Goal counts per side match the final score for all 1,356 games that have scorers.
- statsbomb_games.csv, team_game_stats.csv (goals, possession share by event time, shots, shots on target, corners, fouls, yellow/red cards, saves, offsides), player_game_stats.csv (lineup: started, position, minutes on/off, goals, penalty goals, assists, shots, on target, passes, fouls, saves, own goals, cards) and coaches_statsbomb.csv (managers per match):
  StatsBomb open data, which in scope only has Bundesliga 2023-24 (Leverkusen's 34 matches), Ligue 1 2022-23 and 2021-22 (PSG matches).
- _results_files.csv: every results file tried and its HTTP status.

## Coverage
| table | competition | season | rows | first date | last date |
|---|---|---|---:|---|---|
| games.csv | AUS-AL | 2024-25 | 176 | 2024-10-18 | 2025-05-31 |
| games.csv | ENG-PL | 2021-22 | 380 | 2021-08-13 | 2022-05-22 |
| games.csv | ENG-PL | 2022-23 | 380 | 2022-08-05 | 2023-05-28 |
| games.csv | ENG-PL | 2023-24 | 380 | 2023-08-11 | 2024-05-19 |
| games.csv | ENG-PL | 2024-25 | 380 | 2024-08-16 | 2025-05-25 |
| games.csv | ENG-PL | 2025-26 | 380 | 2025-08-15 | 2026-05-24 |
| games.csv | ENG-PL | 2026-27 | 140 | 2026-08-21 | 2026-12-05 |
| games.csv | ESP-LL | 2021-22 | 380 | 2021-08-13 | 2022-05-22 |
| games.csv | ESP-LL | 2022-23 | 380 | 2022-08-12 | 2023-06-04 |
| games.csv | ESP-LL | 2023-24 | 380 | 2023-08-11 | 2024-05-26 |
| games.csv | ESP-LL | 2024-25 | 380 | 2024-08-15 | 2025-05-25 |
| games.csv | ESP-LL | 2025-26 | 380 | 2025-08-15 | 2026-05-24 |
| games.csv | ESP-LL | 2026-27 | 140 | 2026-08-15 | 2026-11-29 |
| games.csv | FRA-L1 | 2021-22 | 380 | 2021-08-06 | 2022-05-21 |
| games.csv | FRA-L1 | 2022-23 | 380 | 2022-08-05 | 2023-06-03 |
| games.csv | FRA-L1 | 2023-24 | 306 | 2023-08-11 | 2024-05-19 |
| games.csv | FRA-L1 | 2024-25 | 306 | 2024-08-16 | 2025-05-17 |
| games.csv | FRA-L1 | 2025-26 | 306 | 2025-08-15 | 2026-05-17 |
| games.csv | FRA-L1 | 2026-27 | 117 | 2026-08-21 | 2026-12-05 |
| games.csv | GER-BL | 2021-22 | 306 | 2021-08-13 | 2022-05-14 |
| games.csv | GER-BL | 2022-23 | 306 | 2022-08-05 | 2023-05-27 |
| games.csv | GER-BL | 2023-24 | 306 | 2023-08-18 | 2024-05-18 |
| games.csv | GER-BL | 2024-25 | 306 | 2024-08-23 | 2025-05-17 |
| games.csv | GER-BL | 2025-26 | 306 | 2025-08-22 | 2026-05-16 |
| games.csv | GER-BL | 2026-27 | 108 | 2026-08-28 | 2026-12-05 |
| games.csv | ITA-SA | 2021-22 | 380 | 2021-08-21 | 2022-05-22 |
| games.csv | ITA-SA | 2022-23 | 380 | 2022-08-13 | 2023-06-04 |
| games.csv | ITA-SA | 2023-24 | 380 | 2023-08-19 | 2024-06-02 |
| games.csv | ITA-SA | 2024-25 | 380 | 2024-08-17 | 2025-05-25 |
| games.csv | ITA-SA | 2025-26 | 380 | 2025-08-23 | 2026-05-24 |
| games.csv | ITA-SA | 2026-27 | 130 | 2026-08-22 | 2026-11-29 |
| games.csv | UEFA-CL | 2021-22 | 125 | 2021-09-14 | 2022-05-28 |
| games.csv | UEFA-CL | 2022-23 | 125 | 2022-09-06 | 2023-06-10 |
| games.csv | UEFA-CL | 2023-24 | 125 | 2023-09-19 | 2024-06-01 |
| games.csv | UEFA-CL | 2024-25 | 189 | 2024-09-17 | 2025-05-31 |
| games.csv | UEFA-CL | 2025-26 | 189 | 2025-09-16 | 2026-05-30 |
| goals.csv | ENG-PL | 2025-26 | 1045 |  |  |
| goals.csv | ESP-LL | 2025-26 | 1024 |  |  |
| goals.csv | GER-BL | 2025-26 | 990 |  |  |
| goals.csv | ITA-SA | 2025-26 | 922 |  |  |
| statsbomb_games.csv | FRA-L1 | 2021-22 | 26 | 2021-08-29 | 2022-05-21 |
| statsbomb_games.csv | FRA-L1 | 2022-23 | 32 | 2022-08-06 | 2023-06-03 |
| statsbomb_games.csv | GER-BL | 2023-24 | 34 | 2023-08-19 | 2024-05-18 |
| team_game_stats.csv | FRA-L1 | 2021-22 | 52 | 2021-08-29 | 2022-05-21 |
| team_game_stats.csv | FRA-L1 | 2022-23 | 64 | 2022-08-06 | 2023-06-03 |
| team_game_stats.csv | GER-BL | 2023-24 | 68 | 2023-08-19 | 2024-05-18 |
| player_game_stats.csv | FRA-L1 | 2021-22 | 1037 | 2021-08-29 | 2022-05-21 |
| player_game_stats.csv | FRA-L1 | 2022-23 | 1267 | 2022-08-06 | 2023-06-03 |
| player_game_stats.csv | GER-BL | 2023-24 | 1353 | 2023-08-19 | 2024-05-18 |
| coaches_statsbomb.csv | FRA-L1 | 2021-22 | 52 |  |  |
| coaches_statsbomb.csv | FRA-L1 | 2022-23 | 64 |  |  |
| coaches_statsbomb.csv | GER-BL | 2023-24 | 68 |  |  |

Season status breakdown (current season and anything not 'played'):
| competition | season | status | rows |
|---|---|---|---:|
| AUS-AL | 2024-25 | no_result_in_source | 7 |
| ENG-PL | 2026-27 | no_result_in_source | 80 |
| ENG-PL | 2026-27 | played | 60 |
| ESP-LL | 2026-27 | no_result_in_source | 71 |
| ESP-LL | 2026-27 | played | 69 |
| FRA-L1 | 2025-26 | canceled | 1 |
| FRA-L1 | 2026-27 | no_result_in_source | 72 |
| FRA-L1 | 2026-27 | played | 45 |
| GER-BL | 2026-27 | no_result_in_source | 72 |
| GER-BL | 2026-27 | played | 36 |
| ITA-SA | 2026-27 | no_result_in_source | 80 |
| ITA-SA | 2026-27 | played | 50 |

## Not covered and why
- 2026-27 results after about 20 Sep - 12 Oct 2026: the openfootball files (and football.json) have not been updated past then; fixtures to 2026-12-05 are kept with status no_result_in_source. No other permitted source.
- Champions League 2026-27: no openfootball file (cl.txt 404; football.json has no CL file).
- A-League Men: only 2024-25 exists (football.json au.1); 2021-22, 2022-23, 2023-24, 2025-26, 2026-27 return 404 and the openfootball/world A-League .txt paths could not be found by name. 7 rows from 2024-25 are finals placeholders without result.
- Ligue 1 2025-26: one match with status canceled in the source.
- Team match stats, lineups, player game stats, squads, managers for all other matches (about 10,000): ESPN refused for the bulk reader (above); no other permitted free source. Goal scorers only for 2025-26 of four leagues.
- Squads per season: no permitted source.

## Licence / terms
openfootball: public domain (README "dedicated to the public domain"). StatsBomb open data: free for research; when you publish anything from it, credit StatsBomb and use their logo (README; LICENSE.pdf in raw/).

Total folder size: 34M.
