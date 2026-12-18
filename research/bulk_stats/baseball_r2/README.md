# Baseball bulk stats, round 2 (MLB, Triple-A, WBC, NCAA, ABL, Liga Mexicana, winter leagues; NPB/KBO/CPBL season-level only)
Built 2026-12-10 10:55Z from raw/ (offline; `scripts/rebuild_all.sh` rebuilds every table). Seasons 2021 to 2026 and winter 2025-26 / 2026-27, data cutoff 9 Dec 2026 (owner instruction 10 Dec 2026; schedule re-fetched 2026-12-10 09:10Z for Dec 1-9).
Rules: RULES_v2.md. Every host passed `ml.source_audit` with `script` = ALLOWED or NO_RULES_FILE before use (audit/AUDIT_*.csv). No odds, lines, tips, fan votes or fantasy fields.
Nothing under /home/user/Sports-Research was written. Requests per host: {'statsapi.mlb.com': 45407, 'raw.githubusercontent.com': 473, 'en.wikipedia.org': 308, 'baseballsavant.mlb.com': 1459, 'www.fangraphs.com': 147}. Size: raw 5494 MB, data 2772 MB.

## Working sources
| host | path | what it gives |
|---|---|---|
| statsapi.mlb.com (NO_RULES_FILE) | /api/v1/schedule, /api/v1.1/game/{pk}/feed/live, /teams, /standings, /stats, /teams/stats, /teams/{id}/roster, /coaches, /transactions, /draft, /venues | results and line scores for MLB, Triple-A (IL, PCL), WBC 2023, NCAA D1 (partial), Liga Mexicana (LMB), ABL, Mexican Pacific, Venezuela, Dominican, Puerto Rico, Caribbean Series, Arizona Fall League; full game feed (box score, lineups, officials, weather, attendance, duration, play-by-play, pitch data) |
| baseballsavant.mlb.com (ALLOWED) | /statcast_search/csv (type=details, one day per request) | pitch-level Statcast for MLB 2021-2026: velocity, spin, movement, release point, exit velocity, launch angle, xBA/xwOBA/xSLG, bat speed |
| raw.githubusercontent.com (NO_RULES_FILE) | chadwickbureau/retrosheet/master/seasons/YYYY/ (GLYYYY.TXT, YYYYTEAM.EVA/EVN, TEAMYYYY.ROS, postseason .EVE, TEAMYYYY), chadwickbureau/register/master/data/people-*.csv | Retrosheet game logs, event files (play-by-play), rosters 2021-2025; Chadwick people ids |
| www.fangraphs.com (ALLOWED) | /api/leaders/major-league/data, /api/leaders/international/{kbo,npb}/data | season player/team batting, pitching, fielding with WAR (MLB); KBO and NPB season player tables (the type=1 request returns the same table as type=0, which already includes wRC+, wOBA etc.; duplicate files dropped) |
| en.wikipedia.org (ALLOWED for /wiki/) | /wiki/<season or series page> | season and playoff pages; Japan, Korean, Taiwan Series, Climax Series, LMB season pages (series and playoff tables) |

## Statcast status
| season | days_fetched | days_with_pitches | pitches |
|---|---|---|---|
| 2021 | 243 | 206 | 723172 |
| 2022 | 243 | 200 | 721984 |
| 2023 | 243 | 205 | 732562 |
| 2024 | 243 | 209 | 724767 |
| 2025 | 243 | 210 | 726773 |
| 2026 | 243 | 207 | 728343 |
Every season file passed `gzip -t` and a full read-back at write time; each is split into three part files under 60 MB (statcast_pitches_YYYY_partNN.csv.gz, header in each). Columns `home_win_exp`, `bat_win_exp`, `delta_home_win_exp` (model win probabilities) were dropped by name before storing. One day (2021-05-14) returned HTTP 502 once and was fetched on retry.

## Table counts
| table | files | rows | bytes |
|---|---|---|---|
| build_errors.csv | 1 | 0 | 34 |
| coaches_mlb.csv | 1 | 2500 | 386777 |
| coverage.csv | 1 | 186 | 9396 |
| crosscheck_statsapi_vs_retrosheet.csv | 1 | 5 | 229 |
| draft_mlb.csv.gz | 1 | 3685 | 1145971 |
| fangraphs_kbo_batting.csv | 1 | 3488 | 1591617 |
| fangraphs_kbo_pitching.csv | 1 | 1738 | 904526 |
| fangraphs_mlb_batting.csv.gz | 1 | 8856 | 9796560 |
| fangraphs_mlb_fielding.csv.gz | 1 | 13988 | 1369466 |
| fangraphs_mlb_pitching.csv.gz | 1 | 5239 | 10275697 |
| fangraphs_mlb_team_batting.csv | 1 | 180 | 1108222 |
| fangraphs_mlb_team_fielding.csv | 1 | 180 | 143353 |
| fangraphs_mlb_team_pitching.csv | 1 | 180 | 1267864 |
| fangraphs_npb_batting.csv | 1 | 4240 | 1890738 |
| fangraphs_npb_pitching.csv | 1 | 2136 | 1069463 |
| game_details.csv.gz | 1 | 43819 | 2245034 |
| games.csv.gz | 1 | 45383 | 2153569 |
| linescore_innings.csv.gz | 1 | 393754 | 2381726 |
| lineups.csv.gz | 1 | 948467 | 12783770 |
| officials.csv.gz | 1 | 165369 | 1140393 |
| pitches.csv.gz | 25 | 12708969 | 1557275414 |
| player_game_batting.csv.gz | 1 | 948587 | 25464922 |
| player_game_fielding.csv.gz | 1 | 1345859 | 21261614 |
| player_game_pitching.csv.gz | 1 | 415556 | 17225414 |
| players.csv.gz | 1 | 3031355 | 83489884 |
| plays.csv.gz | 3 | 3359745 | 144382647 |
| retrosheet_earned_runs.csv.gz | 1 | 106383 | 641579 |
| retrosheet_game_info.csv.gz | 1 | 389281 | 2160791 |
| retrosheet_gamelog.csv.gz | 1 | 12148 | 2199915 |
| retrosheet_lineups.csv.gz | 1 | 384981 | 3401613 |
| retrosheet_plays.csv.gz | 1 | 1130276 | 13378457 |
| retrosheet_rosters.csv | 1 | 8511 | 1148888 |
| retrosheet_teams.csv | 1 | 160 | 19078 |
| rosters_mlb.csv | 1 | 10006 | 1460172 |
| season_player_fielding.csv.gz | 1 | 78150 | 2454346 |
| season_player_hitting.csv.gz | 1 | 25253 | 1427748 |
| season_player_pitching.csv.gz | 1 | 25317 | 2340981 |
| season_team_fielding.csv | 1 | 360 | 81960 |
| season_team_hitting.csv | 1 | 360 | 100781 |
| season_team_pitching.csv | 1 | 360 | 138946 |
| standings.csv | 1 | 502 | 150411 |
| statcast_pitches_2021.csv.gz | 3 | 723172 | 148053423 |
| statcast_pitches_2022.csv.gz | 3 | 721984 | 148655979 |
| statcast_pitches_2023.csv.gz | 3 | 732562 | 159602030 |
| statcast_pitches_2024.csv.gz | 3 | 724767 | 168653960 |
| statcast_pitches_2025.csv.gz | 3 | 726773 | 170222117 |
| statcast_pitches_2026.csv.gz | 3 | 728343 | 165706847 |
| team_game_stats.csv.gz | 1 | 262914 | 6890184 |
| teams.csv | 1 | 3602 | 1223917 |
| transactions_mlb.csv.gz | 1 | 106199 | 4245507 |
| venues.csv | 1 | 1671 | 323939 |
| wiki_linescores.csv | 1 | 1055 | 240365 |
| wiki_pages.csv | 1 | 240 | 30158 |
| wiki_series_games.csv | 1 | 1045 | 193311 |
| wiki_tables.jsonl.gz | 1 | 1520 | 332087 |

## Coverage (competition x season x game type: games listed as played, game feeds saved with box score + lineups + plays + pitches)
`games_played_listed` counts schedule entries with status Final and not postponed or cancelled. MLB counts can exceed the scheduled number because a suspended game is listed on both days. Season label is the year the season starts (ABL 2022 = 2022-23).
| competition | season | game_type_group | games_played_listed | game_feeds_saved | first_date | last_date |
|---|---|---|---|---|---|---|
| AAA_IL | 2021 | regular | 1299 | 1299 | 2021-05-04 | 2021-10-03 |
| AAA_IL | 2022 | postseason | 2 | 2 | 2022-10-01 | 2022-10-02 |
| AAA_IL | 2022 | regular | 1507 | 1507 | 2022-04-05 | 2022-09-28 |
| AAA_IL | 2023 | postseason | 4 | 4 | 2023-09-26 | 2023-09-30 |
| AAA_IL | 2023 | regular | 1486 | 1486 | 2023-03-31 | 2023-09-24 |
| AAA_IL | 2024 | postseason | 4 | 4 | 2024-09-24 | 2024-09-28 |
| AAA_IL | 2024 | regular | 1498 | 1498 | 2024-03-29 | 2024-09-22 |
| AAA_IL | 2025 | exhibition_spring | 1 | 1 | 2025-03-24 | 2025-03-24 |
| AAA_IL | 2025 | postseason | 4 | 4 | 2025-09-23 | 2025-09-27 |
| AAA_IL | 2025 | regular | 1514 | 1514 | 2025-03-28 | 2025-09-21 |
| AAA_IL | 2026 | postseason | 4 | 4 | 2026-09-22 | 2026-09-26 |
| AAA_IL | 2026 | regular | 1518 | 1518 | 2026-03-27 | 2026-09-20 |
| AAA_PCL | 2021 | regular | 649 | 649 | 2021-05-06 | 2021-10-03 |
| AAA_PCL | 2022 | postseason | 1 | 1 | 2022-09-30 | 2022-09-30 |
| AAA_PCL | 2022 | regular | 749 | 749 | 2022-04-05 | 2022-09-28 |
| AAA_PCL | 2023 | exhibition_spring | 2 | 2 | 2023-03-27 | 2023-03-28 |
| AAA_PCL | 2023 | postseason | 2 | 2 | 2023-09-26 | 2023-09-27 |
| AAA_PCL | 2023 | regular | 749 | 749 | 2023-03-31 | 2023-09-24 |
| AAA_PCL | 2024 | exhibition_spring | 3 | 3 | 2024-03-24 | 2024-03-26 |
| AAA_PCL | 2024 | postseason | 2 | 2 | 2024-09-24 | 2024-09-25 |
| AAA_PCL | 2024 | regular | 751 | 751 | 2024-03-29 | 2024-09-22 |
| AAA_PCL | 2025 | exhibition_spring | 3 | 3 | 2025-03-23 | 2025-03-25 |
| AAA_PCL | 2025 | postseason | 2 | 2 | 2025-09-23 | 2025-09-24 |
| AAA_PCL | 2025 | regular | 725 | 725 | 2025-03-28 | 2025-09-21 |
| AAA_PCL | 2026 | exhibition_spring | 3 | 3 | 2026-03-22 | 2026-03-24 |
| AAA_PCL | 2026 | postseason | 3 | 3 | 2026-09-22 | 2026-09-24 |
| AAA_PCL | 2026 | regular | 724 | 724 | 2026-03-27 | 2026-09-20 |
| ABL | 2020 | postseason | 5 | 5 | 2021-02-09 | 2021-02-12 |
| ABL | 2020 | regular | 63 | 63 | 2021-01-02 | 2021-02-07 |
| ABL | 2022 | postseason | 9 | 9 | 2023-01-27 | 2023-02-05 |
| ABL | 2022 | regular | 155 | 155 | 2022-11-10 | 2023-01-22 |
| ABL | 2023 | postseason | 9 | 9 | 2024-01-26 | 2024-02-04 |
| ABL | 2023 | regular | 119 | 119 | 2023-11-17 | 2024-01-21 |
| ABL | 2024 | postseason | 6 | 6 | 2025-01-24 | 2025-02-01 |
| ABL | 2024 | regular | 122 | 122 | 2024-11-15 | 2025-01-19 |
| ABL | 2025 | postseason | 3 | 3 | 2026-01-23 | 2026-01-25 |
| ABL | 2025 | regular | 77 | 77 | 2025-11-13 | 2026-01-18 |
| ABL | 2026 | regular | 22 | 22 | 2026-11-19 | 2026-12-06 |
| AFL | 2021 | other_A | 1 | 1 | 2021-11-13 | 2021-11-13 |
| AFL | 2021 | postseason | 1 | 1 | 2021-11-20 | 2021-11-20 |
| AFL | 2021 | regular | 90 | 90 | 2021-10-13 | 2021-11-19 |
| AFL | 2022 | other_A | 1 | 1 | 2022-11-06 | 2022-11-06 |
| AFL | 2022 | postseason | 2 | 2 | 2022-11-11 | 2022-11-12 |
| AFL | 2022 | regular | 89 | 89 | 2022-10-03 | 2022-11-10 |
| AFL | 2023 | other_A | 1 | 1 | 2023-11-05 | 2023-11-05 |
| AFL | 2023 | postseason | 2 | 2 | 2023-11-10 | 2023-11-11 |
| AFL | 2023 | regular | 90 | 90 | 2023-10-02 | 2023-11-09 |
| AFL | 2024 | other_A | 1 | 1 | 2024-11-09 | 2024-11-09 |
| AFL | 2024 | postseason | 2 | 2 | 2024-11-15 | 2024-11-16 |
| AFL | 2024 | regular | 91 | 91 | 2024-10-07 | 2024-11-14 |
| AFL | 2025 | other_A | 1 | 1 | 2025-11-09 | 2025-11-09 |
| AFL | 2025 | postseason | 5 | 5 | 2025-11-12 | 2025-11-14 |
| AFL | 2025 | regular | 83 | 83 | 2025-10-06 | 2025-11-11 |
| AFL | 2026 | other_A | 1 | 1 | 2026-11-08 | 2026-11-08 |
| AFL | 2026 | postseason | 5 | 5 | 2026-11-12 | 2026-11-14 |
| AFL | 2026 | regular | 85 | 85 | 2026-10-03 | 2026-11-11 |
| CARIBBEAN_SERIES | 2020 | regular | 18 | 18 | 2021-01-31 | 2021-02-06 |
| CARIBBEAN_SERIES | 2021 | regular | 18 | 18 | 2022-01-28 | 2022-02-03 |
| CARIBBEAN_SERIES | 2022 | regular | 32 | 32 | 2023-02-02 | 2023-02-10 |
| CARIBBEAN_SERIES | 2023 | regular | 25 | 25 | 2024-02-01 | 2024-02-09 |
| CARIBBEAN_SERIES | 2024 | regular | 14 | 14 | 2025-01-31 | 2025-02-07 |
| CARIBBEAN_SERIES | 2025 | regular | 13 | 13 | 2026-02-01 | 2026-02-07 |
| LBPRC | 2020 | postseason | 12 | 12 | 2021-01-02 | 2021-01-24 |
| LBPRC | 2021 | other_A | 1 | 1 | 2021-12-12 | 2021-12-12 |
| LBPRC | 2021 | postseason | 16 | 16 | 2022-01-07 | 2022-01-20 |
| LBPRC | 2021 | regular | 79 | 79 | 2021-11-06 | 2022-01-03 |
| LBPRC | 2022 | other_A | 1 | 1 | 2022-12-11 | 2022-12-11 |
| LBPRC | 2022 | postseason | 20 | 20 | 2023-01-07 | 2023-01-25 |
| LBPRC | 2022 | regular | 150 | 150 | 2022-11-04 | 2023-01-04 |
| LBPRC | 2023 | other_A | 1 | 1 | 2023-12-03 | 2023-12-03 |
| LBPRC | 2023 | postseason | 20 | 20 | 2024-01-02 | 2024-01-21 |
| LBPRC | 2023 | regular | 122 | 122 | 2023-11-03 | 2023-12-29 |
| LBPRC | 2024 | other_A | 1 | 1 | 2024-12-08 | 2024-12-08 |
| LBPRC | 2024 | postseason | 19 | 19 | 2025-01-05 | 2025-01-24 |
| LBPRC | 2024 | regular | 121 | 121 | 2024-11-08 | 2025-01-04 |
| LBPRC | 2025 | other_A | 1 | 1 | 2025-11-15 | 2025-11-15 |
| LBPRC | 2025 | postseason | 19 | 19 | 2025-12-29 | 2026-01-20 |
| LBPRC | 2025 | regular | 118 | 118 | 2025-11-06 | 2025-12-28 |
| LBPRC | 2026 | other_A | 1 | 1 | 2026-12-05 | 2026-12-05 |
| LBPRC | 2026 | regular | 76 | 76 | 2026-11-04 | 2026-12-09 |
| LIDOM | 2020 | postseason | 20 | 20 | 2021-01-02 | 2021-01-18 |
| LIDOM | 2021 | postseason | 39 | 39 | 2021-12-19 | 2022-01-22 |
| LIDOM | 2021 | regular | 120 | 120 | 2021-10-27 | 2021-12-18 |
| LIDOM | 2022 | postseason | 37 | 37 | 2022-12-19 | 2023-01-18 |
| LIDOM | 2022 | regular | 150 | 150 | 2022-10-15 | 2022-12-17 |
| LIDOM | 2023 | exhibition_spring | 3 | 3 | 2023-11-10 | 2023-11-12 |
| LIDOM | 2023 | postseason | 43 | 43 | 2023-12-27 | 2024-01-27 |
| LIDOM | 2023 | regular | 149 | 149 | 2023-10-19 | 2023-12-23 |
| LIDOM | 2024 | exhibition_spring | 1 | 1 | 2024-11-10 | 2024-11-10 |
| LIDOM | 2024 | postseason | 37 | 37 | 2025-01-02 | 2025-01-27 |
| LIDOM | 2024 | regular | 148 | 148 | 2024-10-16 | 2024-12-29 |
| LIDOM | 2025 | postseason | 41 | 41 | 2025-12-27 | 2026-01-27 |
| LIDOM | 2025 | regular | 150 | 150 | 2025-10-15 | 2025-12-23 |
| LIDOM | 2026 | regular | 122 | 122 | 2026-10-16 | 2026-12-09 |
| LMB | 2021 | postseason | 74 | 74 | 2021-08-07 | 2021-09-15 |
| LMB | 2021 | regular | 583 | 583 | 2021-05-20 | 2021-08-05 |
| LMB | 2022 | other_A | 1 | 1 | 2022-06-19 | 2022-06-19 |
| LMB | 2022 | postseason | 70 | 70 | 2022-08-09 | 2022-09-19 |
| LMB | 2022 | regular | 792 | 792 | 2022-04-21 | 2022-08-07 |
| LMB | 2023 | other_A | 1 | 1 | 2023-06-18 | 2023-06-18 |
| LMB | 2023 | postseason | 76 | 76 | 2023-08-08 | 2023-09-15 |
| LMB | 2023 | regular | 794 | 794 | 2023-04-20 | 2023-08-06 |
| LMB | 2024 | exhibition_spring | 2 | 2 | 2024-03-24 | 2024-03-25 |
| LMB | 2024 | other_A | 1 | 1 | 2024-05-25 | 2024-05-25 |
| LMB | 2024 | postseason | 74 | 74 | 2024-08-03 | 2024-09-09 |
| LMB | 2024 | regular | 907 | 907 | 2024-04-11 | 2024-08-01 |
| LMB | 2025 | exhibition_spring | 2 | 2 | 2025-03-24 | 2025-03-25 |
| LMB | 2025 | other_A | 2 | 2 | 2025-06-29 | 2025-06-29 |
| LMB | 2025 | postseason | 75 | 75 | 2025-08-09 | 2025-09-14 |
| LMB | 2025 | regular | 916 | 916 | 2025-04-17 | 2025-08-07 |
| LMB | 2026 | exhibition_spring | 2 | 2 | 2026-03-23 | 2026-03-24 |
| LMB | 2026 | other_A | 1 | 1 | 2026-06-28 | 2026-06-28 |
| LMB | 2026 | postseason | 74 | 74 | 2026-08-08 | 2026-09-15 |
| LMB | 2026 | regular | 938 | 938 | 2026-04-16 | 2026-08-06 |
| LMP | 2020 | postseason | 44 | 44 | 2021-01-02 | 2021-01-30 |
| LMP | 2021 | postseason | 42 | 42 | 2021-12-25 | 2022-01-22 |
| LMP | 2021 | regular | 339 | 339 | 2021-10-05 | 2021-12-23 |
| LMP | 2022 | postseason | 44 | 44 | 2023-01-01 | 2023-01-28 |
| LMP | 2022 | regular | 340 | 340 | 2022-10-11 | 2022-12-29 |
| LMP | 2023 | postseason | 36 | 36 | 2024-01-01 | 2024-01-24 |
| LMP | 2023 | regular | 335 | 335 | 2023-10-13 | 2023-12-30 |
| LMP | 2024 | postseason | 40 | 40 | 2025-01-01 | 2025-01-28 |
| LMP | 2024 | regular | 339 | 339 | 2024-10-11 | 2024-12-30 |
| LMP | 2025 | postseason | 35 | 35 | 2026-01-01 | 2026-01-25 |
| LMP | 2025 | regular | 340 | 340 | 2025-10-15 | 2025-12-30 |
| LMP | 2026 | regular | 240 | 240 | 2026-10-13 | 2026-12-09 |
| LVBP | 2020 | postseason | 18 | 18 | 2021-01-13 | 2021-01-26 |
| LVBP | 2020 | regular | 40 | 40 | 2021-01-02 | 2021-01-10 |
| LVBP | 2021 | postseason | 47 | 47 | 2021-12-26 | 2022-01-25 |
| LVBP | 2021 | regular | 197 | 197 | 2021-10-23 | 2021-12-23 |
| LVBP | 2022 | postseason | 61 | 61 | 2022-12-29 | 2023-01-30 |
| LVBP | 2022 | regular | 222 | 222 | 2022-10-22 | 2022-12-27 |
| LVBP | 2023 | other_A | 1 | 1 | 2023-12-18 | 2023-12-18 |
| LVBP | 2023 | postseason | 47 | 47 | 2023-12-29 | 2024-01-28 |
| LVBP | 2023 | regular | 225 | 225 | 2023-10-21 | 2023-12-28 |
| LVBP | 2024 | exhibition_spring | 5 | 5 | 2024-11-08 | 2024-11-10 |
| LVBP | 2024 | other_A | 1 | 1 | 2024-12-10 | 2024-12-10 |
| LVBP | 2024 | postseason | 47 | 47 | 2024-12-23 | 2025-01-26 |
| LVBP | 2024 | regular | 225 | 225 | 2024-10-11 | 2024-12-22 |
| LVBP | 2025 | postseason | 48 | 48 | 2025-12-29 | 2026-02-02 |
| LVBP | 2025 | regular | 224 | 224 | 2025-10-15 | 2025-12-27 |
| LVBP | 2026 | exhibition_spring | 2 | 2 | 2026-11-14 | 2026-11-15 |
| LVBP | 2026 | regular | 173 | 173 | 2026-10-12 | 2026-12-09 |
| MLB | 2021 | exhibition_spring | 415 | 415 | 2021-02-28 | 2021-03-30 |
| MLB | 2021 | other_A | 1 | 1 | 2021-07-13 | 2021-07-13 |
| MLB | 2021 | postseason | 37 | 37 | 2021-10-05 | 2021-11-02 |
| MLB | 2021 | regular | 2437 | 2437 | 2021-04-01 | 2021-10-03 |
| MLB | 2022 | exhibition_spring | 268 | 268 | 2022-03-17 | 2022-04-06 |
| MLB | 2022 | other_A | 1 | 1 | 2022-07-19 | 2022-07-19 |
| MLB | 2022 | postseason | 40 | 40 | 2022-10-07 | 2022-11-05 |
| MLB | 2022 | regular | 2431 | 2431 | 2022-04-07 | 2022-10-05 |
| MLB | 2023 | exhibition_spring | 459 | 459 | 2023-02-24 | 2023-03-28 |
| MLB | 2023 | other_A | 1 | 1 | 2023-07-11 | 2023-07-11 |
| MLB | 2023 | postseason | 41 | 41 | 2023-10-03 | 2023-11-01 |
| MLB | 2023 | regular | 2437 | 2437 | 2023-03-30 | 2023-10-01 |
| MLB | 2024 | exhibition_spring | 460 | 460 | 2024-02-22 | 2024-03-26 |
| MLB | 2024 | other_A | 1 | 1 | 2024-07-16 | 2024-07-16 |
| MLB | 2024 | postseason | 43 | 43 | 2024-10-01 | 2024-10-30 |
| MLB | 2024 | regular | 2432 | 2432 | 2024-03-20 | 2024-09-30 |
| MLB | 2025 | exhibition_spring | 463 | 463 | 2025-02-20 | 2025-03-25 |
| MLB | 2025 | other_A | 1 | 1 | 2025-07-15 | 2025-07-15 |
| MLB | 2025 | postseason | 47 | 47 | 2025-09-30 | 2025-11-01 |
| MLB | 2025 | regular | 2434 | 2434 | 2025-03-18 | 2025-09-28 |
| MLB | 2026 | exhibition_spring | 449 | 449 | 2026-02-20 | 2026-03-24 |
| MLB | 2026 | other_A | 1 | 1 | 2026-07-14 | 2026-07-14 |
| MLB | 2026 | postseason | 40 | 40 | 2026-09-29 | 2026-10-28 |
| MLB | 2026 | regular | 2430 | 2430 | 2026-03-25 | 2026-09-27 |
| NCAA_D1 | 2021 | regular | 40 | 40 | 2021-02-20 | 2021-05-30 |
| NCAA_D1 | 2022 | regular | 101 | 101 | 2022-02-11 | 2022-06-03 |
| NCAA_D1 | 2023 | exhibition_spring | 2 | 2 | 2023-02-24 | 2023-02-27 |
| NCAA_D1 | 2023 | other_A | 1 | 1 | 2023-07-07 | 2023-07-07 |
| NCAA_D1 | 2023 | regular | 141 | 141 | 2023-02-03 | 2023-05-28 |
| NCAA_D1 | 2024 | exhibition_spring | 2 | 2 | 2024-02-23 | 2024-02-23 |
| NCAA_D1 | 2024 | other_A | 1 | 1 | 2024-07-12 | 2024-07-12 |
| NCAA_D1 | 2024 | regular | 167 | 167 | 2024-02-02 | 2025-02-16 |
| NCAA_D1 | 2025 | exhibition_spring | 1 | 1 | 2025-02-21 | 2025-02-21 |
| NCAA_D1 | 2025 | other_A | 1 | 1 | 2025-07-11 | 2025-07-11 |
| NCAA_D1 | 2025 | regular | 177 | 177 | 2025-02-01 | 2025-05-25 |
| NCAA_D1 | 2026 | exhibition_spring | 2 | 2 | 2026-02-20 | 2026-02-20 |
| NCAA_D1 | 2026 | other_A | 1 | 1 | 2026-07-10 | 2026-07-10 |
| NCAA_D1 | 2026 | regular | 205 | 205 | 2026-02-01 | 2026-07-04 |
| WBC | 2023 | exhibition_spring | 20 | 20 | 2023-03-08 | 2023-03-09 |
| WBC | 2023 | postseason | 47 | 47 | 2023-03-08 | 2023-03-21 |
| WBC26 | 2025 | regular | 14 | 14 | 2025-02-21 | 2025-03-06 |
| WBC26 | 2026 | exhibition_spring | 30 | 30 | 2026-03-03 | 2026-03-04 |
| WBC26 | 2026 | postseason | 47 | 47 | 2026-03-05 | 2026-03-17 |

## Cross-check, MLB regular season: statsapi schedule vs Retrosheet game logs (same date and same score)
| season | retrosheet_games | statsapi_final_regular | matched_on_date_and_score | retrosheet_only | statsapi_only |
|---|---|---|---|---|---|
| 2021 | 2429 | 2437 | 2428 | 1 | 9 |
| 2022 | 2430 | 2431 | 2429 | 1 | 2 |
| 2023 | 2430 | 2437 | 2430 | 0 | 7 |
| 2024 | 2429 | 2432 | 2429 | 0 | 3 |
| 2025 | 2430 | 2434 | 2430 | 0 | 4 |
A second check: for 2025 MLB games present in both, statsapi pitch rows per game equal the Statcast row count in 1,695 of 2,477 games (the rest differ by a few pitches; statsapi carries every pitch event, Statcast omits some).

## Coverage targets (COVERAGE_TARGETS.csv, regenerated from the tables by scripts/make_coverage_targets.py)
Status per competition and season: complete = every Final game with a schedule row has a feed in the tables; partial = some; none = no game feed. Full text of gap_reason and next_action is in COVERAGE_TARGETS.csv.
| competition | season | status | games_saved |
|---|---|---|---|
| MiLB Triple-A International League | 2021 | complete | 1283 |
| MiLB Triple-A International League | 2022 | complete | 1493 |
| MiLB Triple-A International League | 2023 | complete | 1481 |
| MiLB Triple-A International League | 2024 | complete | 1489 |
| MiLB Triple-A International League | 2025 | complete | 1513 |
| MiLB Triple-A International League | 2026 | complete | 1506 |
| MiLB Triple-A Pacific Coast League | 2021 | complete | 642 |
| MiLB Triple-A Pacific Coast League | 2022 | complete | 747 |
| MiLB Triple-A Pacific Coast League | 2023 | complete | 751 |
| MiLB Triple-A Pacific Coast League | 2024 | complete | 752 |
| MiLB Triple-A Pacific Coast League | 2025 | complete | 729 |
| MiLB Triple-A Pacific Coast League | 2026 | complete | 727 |
| MLB | 2021 | complete | 2882 |
| MLB | 2022 | complete | 2739 |
| MLB | 2023 | complete | 2931 |
| MLB | 2024 | complete | 2933 |
| MLB | 2025 | complete | 2941 |
| MLB | 2026 | complete | 2919 |
| NCAA D-I baseball | 2021 | complete | 40 |
| NCAA D-I baseball | 2022 | complete | 101 |
| NCAA D-I baseball | 2023 | complete | 144 |
| NCAA D-I baseball | 2024 | complete | 170 |
| NCAA D-I baseball | 2025 | complete | 179 |
| NCAA D-I baseball | 2026 | complete | 207 |
| Liga Mexicana (LMB) | 2021 | complete | 656 |
| Liga Mexicana (LMB) | 2022 | complete | 860 |
| Liga Mexicana (LMB) | 2023 | complete | 867 |
| Liga Mexicana (LMB) | 2024 | complete | 978 |
| Liga Mexicana (LMB) | 2025 | complete | 989 |
| Liga Mexicana (LMB) | 2026 | complete | 1000 |
| Australian Baseball League | 2020-21 | complete | 68 |
| Australian Baseball League | 2021-22 | none | 0 |
| Australian Baseball League | 2022-23 | complete | 162 |
| Australian Baseball League | 2023-24 | complete | 128 |
| Australian Baseball League | 2024-25 | complete | 126 |
| Australian Baseball League | 2025-26 | complete | 80 |
| Australian Baseball League | 2026-27 (in progress) | complete | 22 |
| Arizona Fall League | 2021-22 | complete | 92 |
| Arizona Fall League | 2022-23 | complete | 92 |
| Arizona Fall League | 2023-24 | complete | 93 |
| Arizona Fall League | 2024-25 | complete | 93 |
| Arizona Fall League | 2025-26 | complete | 89 |
| Arizona Fall League | 2026-27 (in progress) | complete | 91 |
| Caribbean Series | 2020-21 | complete | 18 |
| Caribbean Series | 2021-22 | complete | 18 |
| Caribbean Series | 2022-23 | complete | 32 |
| Caribbean Series | 2023-24 | complete | 25 |
| Caribbean Series | 2024-25 | complete | 14 |
| Caribbean Series | 2025-26 | complete | 13 |
| Puerto Rico LBPRC | 2020-21 | complete | 12 |
| Puerto Rico LBPRC | 2021-22 | complete | 96 |
| Puerto Rico LBPRC | 2022-23 | complete | 171 |
| Puerto Rico LBPRC | 2023-24 | complete | 141 |
| Puerto Rico LBPRC | 2024-25 | complete | 139 |
| Puerto Rico LBPRC | 2025-26 | complete | 138 |
| Puerto Rico LBPRC | 2026-27 (in progress) | complete | 77 |
| LIDOM (Dominican) | 2020-21 | complete | 20 |
| LIDOM (Dominican) | 2021-22 | complete | 159 |
| LIDOM (Dominican) | 2022-23 | complete | 187 |
| LIDOM (Dominican) | 2023-24 | complete | 195 |
| LIDOM (Dominican) | 2024-25 | complete | 186 |
| LIDOM (Dominican) | 2025-26 | complete | 190 |
| LIDOM (Dominican) | 2026-27 (in progress) | complete | 120 |
| Mexican Pacific League (LMP) | 2020-21 | complete | 43 |
| Mexican Pacific League (LMP) | 2021-22 | complete | 381 |
| Mexican Pacific League (LMP) | 2022-23 | complete | 383 |
| Mexican Pacific League (LMP) | 2023-24 | complete | 371 |
| Mexican Pacific League (LMP) | 2024-25 | complete | 379 |
| Mexican Pacific League (LMP) | 2025-26 | complete | 375 |
| Mexican Pacific League (LMP) | 2026-27 (in progress) | complete | 240 |
| Venezuela LVBP | 2020-21 | complete | 57 |
| Venezuela LVBP | 2021-22 | complete | 244 |
| Venezuela LVBP | 2022-23 | complete | 269 |
| Venezuela LVBP | 2023-24 | complete | 272 |
| Venezuela LVBP | 2024-25 | complete | 278 |
| Venezuela LVBP | 2025-26 | complete | 272 |
| Venezuela LVBP | 2026-27 (in progress) | complete | 175 |
| World Baseball Classic | 2023 | complete | 67 |
| World Baseball Classic 2026 qualifiers | 2025 | complete | 14 |
| World Baseball Classic | 2026 | complete | 77 |
| NPB (Japan) | 2026 | none | 0 |
| NPB (Japan) | 2025 | none | 0 |
| NPB (Japan) | 2024 | none | 0 |
| NPB (Japan) | 2023 | none | 0 |
| NPB (Japan) | 2022 | none | 0 |
| NPB (Japan) | 2021 | none | 0 |
| KBO (Korea) | 2026 | none | 0 |
| KBO (Korea) | 2025 | none | 0 |
| KBO (Korea) | 2024 | none | 0 |
| KBO (Korea) | 2023 | none | 0 |
| KBO (Korea) | 2022 | none | 0 |
| KBO (Korea) | 2021 | none | 0 |
| CPBL (Taiwan) | 2026 | none | 0 |
| CPBL (Taiwan) | 2025 | none | 0 |
| CPBL (Taiwan) | 2024 | none | 0 |
| CPBL (Taiwan) | 2023 | none | 0 |
| CPBL (Taiwan) | 2022 | none | 0 |
| CPBL (Taiwan) | 2021 | none | 0 |
| WBSC Premier12 | 2024 | none | 0 |

## Competition summary and gaps
- **Feed download state (2026-12-10)**: scripts/dl_statsapi.py re-run with schedules to 2026-12-09; every Final game with a schedule row in every competition had its feed downloaded (no feed returned 404; audit/feed_gaps_summary.csv, audit/feed_gaps_missing_games.csv list the remainder). The remainder is MLB spring-training (S) and All-Star (A) games, which were added to the queue on 2026-12-10 (newest season first); feeds fetched after the last table build are in raw/ but not in data/ until `scripts/rebuild_all.sh` is re-run.
- **MLB 2021-2026**: schedule, box score, lineups, officials, weather, attendance, duration, plays, pitches for every regular-season and postseason game, Statcast pitch table, Retrosheet 2021-2025 (game logs with umpires and managers, event files), FanGraphs season tables, rosters, coaches, transactions, draft. Spring training and All-Star games: schedule for all, feeds as per COVERAGE_TARGETS.csv.
- **WBC**: 2023 (47 games plus exhibitions), 2026 qualifiers (leagueId 159, 2025) and the 2026 tournament (leagueId 160), all Final games with full feeds.
- **Triple-A (International League, Pacific Coast League) 2021-2026, Liga Mexicana (LMB) 2021-2026, ABL, Caribbean Series, Arizona Fall League, LBPRC, LIDOM, LMP, LVBP (2020-21 from 1 Jan 2021 to 2026-27 up to 9 Dec 2026)**: schedules, line scores and full game feeds, see COVERAGE_TARGETS.csv for the count per season. ABL 2021-22 was not played. 2026-27 winter seasons are still in progress.
- **NCAA D1**: statsapi lists only a subset of games (40 in 2021 up to about 200 a season); feeds saved for all listed. ncaa.com, stats.ncaa.org, d1baseball and others are unreachable from this container or RULES_UNKNOWN (SOURCES_TRIED.csv). The Wikipedia College World Series and tournament pages are stored (raw tables in wiki_tables.jsonl.gz) but the series-game parser found no score tables in them, so there is no CWS game table.
- **NPB, KBO, CPBL, WBSC Premier12: no game-level data from any permitted source (re-checked 2026-12-10).** statsapi.mlb.com schedule queries returned 0 games for sportId 31 (Central/Pacific League), 32 (KBO), CPBL (league 552), leagues 580/475 (international competition/exhibition, Nov 2024 and mid-2021) and Japan All-Star Series (420). npb.jp, koreabaseball.com, cpbl.com.tw, mykbostats.com, wbsc.org and premier12.wbsc.org fail the access check (RULES_UNKNOWN, host unreachable). raw.githubusercontent.com is ALLOWED/NO_RULES_FILE but no NPB/KBO/CPBL/Premier12 game dataset could be identified there (the repo search pages on github.com refuse scripts), so no workaround files were added. What exists: Wikipedia season pages and series game tables (wiki_series_games.csv, wiki_linescores.csv) and FanGraphs KBO/NPB season player tables. Premier12 2019 and 2024 Wikipedia pages are saved raw.
- **Hosts stopped**: en.wikipedia.org was stopped by the tennis agent on HTTP 429 (bulk_stats/STOPPED_HOSTS.txt); this baseball job made no Wikipedia request in this round (offline rebuild of the already saved pages only). foxsports.com not requested.
- **Refused**: baseball-reference.com, cbssports.com, thesportsdb.com (script BLOCKED, GPTBot disallowed). Retrosheet.org, github.com, api.github.com, espn.com, milb.com, ncaa.com and many more were RULES_UNKNOWN or unreachable. No mirrors, proxies or archives were used.
- Other gaps: Retrosheet is not published for 2026 (TEAM2026 404). statsapi `/stats` player pools are capped (about 750 hitters per MLB season) so use FanGraphs for complete season tables. Umpire/manager per game: officials from feeds; managers only in Retrosheet game logs (2021-2025). Weather and wind come only from feeds (spring, Triple-A and some games lack them). No odds, price, line or fan fields exist in the stored tables (checked column names; feed fields such as leftLine are park dimensions).
- statsapi responses carry the MLBAM copyright notice (terms at gdx.mlb.com/components/copyright.txt, not read); Retrosheet data carries its own notice (see Chadwick README, raw/). Check both before any redistribution. One short period of two simultaneous connections to statsapi.mlb.com happened during early probing (a handful of requests).
- The unofficial GitHub fork cbwinslow/baseballdatabank (Lahman) was fetched once (Batting.csv only to 2021): not used.
- Backup of the previous tables (built 2026-12-07): data_backup_20261207/. Superseded raw schedule snapshots (Dec 1-9 fetched 2026-12-09 07:47Z, before all games ended): raw_superseded/.

## Files
data/ tables (gzip above 3 MB, split into _partNN files above 85 MB), raw/ (gzip bodies, hashes in RECEIPTS.csv), SOURCES_TRIED.csv, audit/ (access checks), scripts/ (dl_*.py downloaders, resumable; build_*.py; rebuild_all.sh), table_counts.csv, coverage in data/coverage.csv.

## Addendum 10 Dec 2026: NPB / CPBL
NPB game-level box scores from npb.jp (NO_RULES_FILE): scripts/dl_npb_1210.py (log npb_dl_1210.log), monthly results pages then /scores/YYYY/MMDD/<game>/box.html, 2026 (917 games) back to 2021. CPBL (www.cpbl.com.tw): home page 200 but every inner page (/schedule, /box) returns 404 to scripted requests; not used, no workaround. zenodo.org: nothing found. Raw files are in raw/ with RECEIPTS rows; extract tables not yet rebuilt.

## Addendum 10 Dec 2026: NPB extract tables (source_type=original, npb.jp box.html, NO_RULES_FILE host)
Built from raw files only (no network) by scripts/extract_npb.py. Rebuild: `cd baseball_r2 && python3 -I scripts/extract_npb.py` (re-runnable; about 1 minute). Names are kept in Japanese exactly as printed; there is no transliteration. Team codes are npb.jp's own (from the game URL and the line-score flag class, e.g. h, l, db, g). Values are as recorded and nothing is derived. Each row has source_file, source_url and retrieved_at (RECEIPTS.csv).
- npb_games.csv.gz: 5,462 rows, one per box page linked from the monthly schedule pages (2021 908, 2022 910, 2023 912, 2024 909, 2025 906, 2026 917). This includes rained-out and cancelled games, identified by status: 試合終了 5,242; コールドゲーム 26; ノーゲーム 10; 中止 184. Columns:
  - game_key (date + URL game id), date text, competition (セ/パ公式戦, 交流戦, CS, 日本シリーズ, オールスター), matchup text and venue
  - status, start/end time, duration and attendance as printed (end time is not printed on 2021-22 pages), and the game_info text
  - home/visitor URL code, flag code, full name and short name (short names only from 2023), and R/H/E
  - line score by inning visitor_inn01-12 / home_inn01-12, as printed ("x", "1x" for walk-offs)
- npb_batting_box.csv.gz: 159,077 rows, including one チーム計 (team total) row per side. Columns: batting order, position as printed, player_id (npb.jp /bis/players id), name, AB/R/H/RBI/SB, and pa_results (each plate-appearance result as printed, labelled by inning, e.g. "1:右　飛;4:投　安").
- npb_pitching_box.csv.gz: 54,803 rows, including チーム計 rows. Columns: decision mark (○ ● H S), player_id, name, ip_whole + ip_fraction as printed (".1"/".2"), pitches, batters faced, H, HR, BB, HBP, SO, WP, BK, R, ER.
- Checks (5,278 games with box tables, 10,556 team sides):
  - Completed regular-season games (league + interleague) are 858 in every year 2021-2026, matching the 143-game schedule.
  - Batting rows sum to the team total in all sides.
  - Batting R and H equal line-score R and H in all sides.
  - Innings sum to R in all sides.
  - Pitching rows sum to the team total (excluding ER) in all sides.
  - Pitching R equals opponent R in all sides.
  - The sum of individual ER differs from team ER in 23 sides; the scoring rules allow this.
- Parse failures: none. Umpires are not on box.html, so they are not extracted. Farm (minor) league, preseason and the 2026 post-Japan-Series exhibitions are not in the schedule pages used.

## Addendum 11 Dec 2026: KBO extract tables (source_type=original, eng.koreabaseball.com, robots ALLOWED)
Built from raw files only (no network) by scripts/extract_kbo.py from raw/kbo_eng_1210/ (1,650 Scoreboard.aspx date pages, 1 Mar to 30 Nov for 2021-2026; provenance from raw/kbo_eng_1210/RECEIPTS.csv). Rebuild: `cd baseball_r2 && python3 -I scripts/extract_kbo.py` (about 5 seconds). Values as printed on the page; team names are the site's upper-case spellings (HANWHA, KIWOOM, ...); line-score cells keep "-" for innings not played; nothing is derived. Each row has source_file, source_url and retrieved_at. Dates after 2026-12-09: none present. The English site has no box scores, so there are no batting or pitching lines.
- `kbo_games.csv` (4,731 rows, 57 columns): one row per game block on each date page. Columns: game_key (YYYYMMDD_nn, nn = order on the page; doubleheaders and replays are separate rows), game_date, game_no_on_page, away_team, home_team, away/home_team_code (from the site's logo file name, e.g. HH, SS), game_state ("FINAL", or the scheduled start time for a game with no result), away_score, home_score, venue and start_time (split from the printed "DAEGU 14:00"), local_time (as printed), winning_pitcher, losing_pitcher, save_pitcher, then away_inn01-15, away_r/h/e/b, home_inn01-15, home_r/h/e/b (the page's R, H, E, B columns).
- `kbo_pitcher_decisions.csv` (11,300 rows): one row per W/L/S name printed under a game (decision W/L/S, pitcher_name as printed, game_key, date, teams). The page gives no team for the pitcher and no holds.
- Counts: 4,710 FINAL games (2021 767, 2022 793, 2023 797, 2024 784, 2025 774, 2026 795; the All-Star games, teams "Nanum"/"Dream", are included once per year) plus 21 rows that never had a result: 10 on 2022-05-22 and 2022-09-01 and 5 on 2023-04-08 (page shows a start time, no score), 1 on 2025-09-21 and 5 on 2025-09-30 (scheduled, no result). Those 21 rows have empty scores, "-" innings and H/E/B figures exactly as printed.
- Checks: row count equals the raw "scoreboard_time" blocks (4,731); dates with FINAL games per year (179, 190, 195, 190, 190, 185) match the downloader's log for 2021-2025; the page's date field equals the file's searchDate on all 1,650 pages; the sum of innings equals R and R equals the headline score for every FINAL side (9,420 of 9,420); 159 FINAL games are ties (equal scores, no W/L pitcher), 3 non-tied games have no L pitcher printed.
- Known gaps: no box scores, lineups, umpires or attendance (the English site does not print them); post-season rounds are not labelled on the pages (identify them by date and team pairs); per-team FINAL game counts therefore include post-season games.

## Extra fields (12 Dec 2026)
Fields that were in the raw files but not in the tables, added as NEW side tables only (no existing baseball table was changed or rewritten, so no backup was needed). Extraction only: values as the source states them, no derived or model values computed by us. Every row has provenance (source_url of the raw feed or page; npb also source_file / retrieved_at). Files over 3 MB are gzipped; every new file is under 40 MB (big tables are split into parts). Cutoff 9 Dec 2026 applied. No banned column (odds, price, spread, ticket, fantasy, salary, poll, prediction) exists in any new table (column names and info labels scanned).

### statsapi.mlb.com (scripts/build_statsapi_extra.py, about 11-20 min offline; one feed read per (competition, season, game_pk), 43,633 feeds, 0 errors, data/build_extra_errors.csv is header only)
- `game_extra.csv.gz` (43,633 rows, 107 columns, 1.8 MB): status reason, delay minutes, tiebreaker flag, original date, local time, resume / resumed-from dates, no-hitter and perfect-game flags (game and team), ABS challenge and video review counts (used / remaining), mound visits, venue capacity / turf / roof / fence distances / latitude / longitude / elevation / azimuth / time zone fields, team records at game time and division / league / sport / parent-org ids.
- `game_boxscore_info.csv.gz` (1,582,677 rows, 32.5 MB): long format (scope game/away/home, section, seq, kind info/team_info/note/pitching_note, label, value): the boxscore info lines (weather, wind, first pitch, attendance, umpires, T, HBP, WP, etc.), team field lists (batting / baserunning / fielding notes, e.g. 2B, HR, SB, E, DP) and pitching notes.
- `player_game_roster.csv.gz` (3,019,259 rows, 29.9 MB): one row per player in the boxscore of each game: jersey number, parent team, roster status, current batter / pitcher, bench / substitute flags, membership in batters / bench / bullpen / pitchers lists, batting_order_list_index, all positions.
- `play_extra_part01..02.csv.gz` (3,344,930 rows, 36.0 + 9.9 MB): per play (game_pk, at_bat_index): hasReview, isComplete, playEndTime, matchup splits labels, post-play men on base ids, review details.
- `play_runners_part01..02.csv.gz` (4,675,732 rows, 36.0 + 21.8 MB): one row per runner movement in a play (start / end / out base, is_out, out number, event, movement reason, responsible pitcher, earned / team_unearned, rbi, credits text "credit|pos|playerId;...").
- `play_actions_part01..02.csv.gz` (1,680,342 rows, 36.2 + 20.3 MB): the non-pitch play events (substitutions, pickoffs, stepoffs, mound visits, injuries, reviews, violations, base-running actions) with description, player, position, count and score at that moment.
- `schedule_extra.csv.gz` (45,374 rows, 0.4 MB): from the schedule JSON: series description / game number / games in series, ifNecessary, isTie, description, reschedule / resume dates, status reason, inningBreakLength, reverseHomeAwayStatus, recordSource, split squad, linescore note.
- Duplicates note: the schedule lists some games twice (186 keys, e.g. a game shown under a second date), so the existing `games.csv`, `plays*.csv` and other tables hold those games twice (games.csv 45,383 rows, 43,984 distinct keys; plays 3,359,745 rows, 3,344,930 distinct play keys). The new per-game / per-play tables carry each game once. schedule_extra mirrors the schedule listing (one row per game, date and state).
- Checks: all 43,633 game keys are in games.csv; no-hitter flag games (47) always have a team with 0 hits; play_extra rows per game == distinct plays in plays.csv 43,633 of 43,633 games; play_actions keys all in play_extra (0 missing); batting-order list players all in lineups.csv 87,266 of 87,266 side lists (87,255 lists have 9 players); boxscore "Att" == game_details.attendance 40,610 of 40,610; boxscore "T" == duration_min 43,629 of 43,629; runner rows ending on "score" per game == final runs in games.csv 43,630 of 43,632 final games (as recorded the 2 differences are LBPRC 2023 game 758944: 11 scoring moves, games.csv 9+3, while the feed linescore is 8+3 = 11; MLB 2025 game 778566, "won in tiebreaker": 12 scoring moves, games.csv 6+7); runner outs <= 6 x innings 43,626 of 43,627; schedule_extra keys all in games.csv, 5 rows with series_game_number > games_in_series as the source prints them; 20 random rows per table against the raw feed JSON: 20/20 for each of the 6 feed tables (an earlier run showed 19/20 for the boxscore info table, which was a checker artifact: info lines whose value is absent; fixed).
- Skipped (reason): seasonStats / season totals blocks and rate fields (derived rates), captivatingIndex (model score), hot/cold zone blocks (model), ball / trail colours, datacasters, GUIDs, links, media, venue phone / address, probablePitchers, and per-pitch extras (12.7 M pitch rows, size; pitch details already tabled in pitches). topPerformers is not present in the feeds.

### Retrosheet event files (scripts/build_retrosheet_extra.py, check_retrosheet_extra.py)
- `retrosheet_event_extra.csv.gz` (30,649 rows, 0.3 MB): the non-play records in the event files (com 15,025; version 12,319; radj 3,002; badj 299; padj 4) with game_id, seq_after_plays and arg1..3. Check: 20/20 against raw event files; all 30,649 game ids exist in retrosheet_game_info.

### Standings records (scripts/build_standings_extra.py)
- `standings_records.csv` (11,849 rows, 2.2 MB): the split / division / overall / league / expected record lists of the standings JSON that the flattened standings.csv left empty (record_group, type, opponent division or league, wins, losses, ties, pct as printed). FLAG: record_group expectedRecords (xWinLoss, xWinLossSeason) are model-style values printed by the source; filter them out if model values are not wanted. Check: home + away wins / losses == standings wins / losses for 502 of 502 team-seasons.

### NPB monthly schedule pages (scripts/extract_npb_extra.py, check_npb_extra.py)
- `npb_schedule_results.csv` (5,465 rows, 1.5 MB): from the 53 npb.jp schedule pages (previously unread): date, teams, scores, venue, start time, remark (cancelled / no-game flags 184 / 10), winning / losing / draw pitchers as printed, game path. Checks: 5,462 of 5,465 keys exist in npb_games (3 do not); left score == home 5,268 of 5,268; 20/20 against the raw pages; schedule winning / losing pitcher == box decision marks in 5,054 of 5,058 (4 differ in name formatting only).

### Looked at, nothing new to add
Savant CSVs (all 116 columns are tabled in every file); FanGraphs JSON (KBO / NPB type_1 files are byte-identical to type_0, other leagues return empty or error bodies, KBO qual file is a subset); NPB box pages (all fields incl. team totals are tabled); KBO English scoreboard pages (fully tabled); other statsapi reference JSON (teams, stats, transactions, draft, coaches, rosters, venues; only standings had untabled lists). Wikipedia season pages (heterogeneous wikitext) were not examined in depth.

### Rebuild
`cd baseball_r2; python3 -I scripts/build_statsapi_extra.py` (writes the 7 statsapi side tables; delete the old files first if the number of parts may shrink), `python3 -I scripts/build_retrosheet_extra.py`, `python3 -I scripts/build_standings_extra.py`, `python3 -I scripts/extract_npb_extra.py`; checks: `scripts/check_extra.py` (about 5 min), `check_retrosheet_extra.py`, `check_npb_extra.py`.

## Gap fill (12 Dec 2026)
Full notes, URL patterns, audit results and limits: GAPS_1212.md. Audit rows: SOURCES_TRIED.csv (rows dated "2026-12-12 gap fill"). Existing tables and columns are unchanged; everything below is new, with source_url, retrieved_at and source_type (original or workaround) on every row, cutoff 2026-12-09. No new stopped hosts (no 403/429/challenge anywhere).
Retrosheet attribution: "The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at www.retrosheet.org."

New tables (data/):
| table(s) | content | key columns | source_type |
|---|---|---|---|
| retrosheet_csv_batting, _pitching, _fielding, _teamstats, _gameinfo, _allplayers, _plays_YYYY | Retrosheet 2021-2026 per-game player rows, events | gid + id + team + b_seq / p_seq / (fielding seq) | original |
| npb_batter_game_parsed, npb_pa_parsed_part* | NPB first team: per batter-game and per PA counts parsed from the printed result strings (2B, 3B, HR, BB, IBB, HBP, SO, SF, SH, GIDP ...) | game_key + player_id (+ row_no, inning for the PA table) | original |
| npb_farm_games, npb_farm_batting_box, npb_farm_pitching_box, npb_farm_batter_game_parsed, npb_farm_pa_parsed | NPB farm league box scores (growing while the download runs) | game_key + player_id | original |
| npb_season_batting, _pitching, _fielding | NPB season player stats, first team and farm, 2021-2026 (full counting stats) | year + level + competition_scope + team_code + player | original |
| milb_games, milb_linescore_innings, milb_game_details, milb_officials, milb_team_game_stats, milb_player_game_batting, milb_player_game_pitching, milb_player_game_fielding, milb_lineups, milb_players, milb_plays (_partNN) | statsapi MiLB / college / international feeds (growing while the download runs; milb_games lists every scheduled game incl. cancelled and already-held leagues) | sport_id, league_id, season, game_pk, player_id, side | original |
| kbo_team_player_season_2026_*, kbo_player_gamelog_2026, kbo_player_career_by_year, kbo_player_bio, kbo_player_last5_games | KBO English site, 2026 per-game logs for 400 listed players, career by year | pcode + game_date + opp | original |
| gsa_baseball_games, _batting_box, _pitching_box, _team_box, _box_notes | CPBL 2021-26 and Premier12 2024 per-match boxes (growing while the download runs) | match_id + player_id | workaround (Global Sports Archive / Data Sports Group, terms not found) |
| big6_games, big6_batting_box, big6_pitching_box, big6_game_notes | Tokyo Big6 university league boxes 2021-2026 | game_id + player_id | original |
| ncaa_baseball_scoreboard_games | NCAA D1/D2/D3 daily scoreboard results (no players) | ncaa_game_id | original |
| cuba_sn_player_season_batting, _pitching, cuba_sn_standings | Serie Nacional season totals (no per-game data) | series + team_slug + jugador | workaround (fan site) |
| statcast_extra_pitches_ST_YYYY / _ASG_YYYY | Savant pitch rows for Spring Training and All-Star games | game_pk + at_bat_number + pitch_number | original |
| statsapi_duplicate_game_audit_1212 | audit of the duplicated game keys | competition + season + game_pk | n/a |

Per-game player rows (for the player_year rebuild): retrosheet_csv_batting/pitching/fielding, npb_batter_game_parsed, npb_farm_batting_box/pitching_box, milb_player_game_batting/pitching/fielding, gsa_baseball_batting_box/pitching_box, big6_batting_box/pitching_box, kbo_player_gamelog_2026. Season-only tables: npb_season_*, kbo_team_player_season_2026_*, kbo_player_career_by_year, cuba_sn_*.
Downloaders (detached, resumable; logs *_dl_1212.log; all started by scripts/run_*_1212.sh; restart them all with scripts/resume_all_1212.sh): milb (about 54,600 games, 30+ h), npb_farm, gsa, ncaa. Offline extractors (rerun after downloads): scripts/extract_*_1212.py; checks: scripts/verify_retro_1212.py, verify_misc_1212.py, verify_milb_1212.py.
