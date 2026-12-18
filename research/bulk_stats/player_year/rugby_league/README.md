# Rugby league: year-by-year player tables (2021 to 2026-12-09)

Built offline from `bulk_stats/rugby_league/data`. Nothing existing was modified.
Rebuild: `python3 -I scripts/build_rl_player_year.py`, then `python3 -I scripts/verify_rl.py` (writes `verify_rl.log`, `verify_check1_*.csv`, `verify_check2_handcheck.csv`).

## Grain and rules
One row per player x competition x calendar year x team. The source season label is kept in `season`; when one calendar year holds two labels they are joined with `|` (NRLW season 2021 played in 2022 shows as `2021|2022`). Players are matched only inside one source by the source's own id. No cross-source merge and no name matching (the three tables below must not be joined by name). Names that vary within a source are kept in `player_name_variants`.
De-duplication on the source's own match key before summing: NRL.com nrl_match_id+team+player_id; rugbyleagueproject match_id+team+player_id; Super League report_id+side+name. Undated rows are excluded and counted (rugbyleagueproject: 34 rows from undated match 58410, Super League 2023). Nothing after 2026-12-09. Only counting stats are summed; ratios, rates, average speeds and stint seconds are not. NRL fantasy points are never read. No odds or price columns.

## Tables (`data/`)
| file | rows | size | content |
|---|---|---|---|
| nrlcom_player_year.csv | 4,971 | 2.3 MB | NRL.com match JSON: NRL 2021-2026, NRLW 2022-2026 (seasons 2021-2026), State of Origin, Women's State of Origin. About 55 counting stats incl. minutesPlayed (source camelCase names kept), `games`, `games_with_minutes`, positions |
| rlp_player_year.csv.gz | 11,270 | 0.26 MB | rugbyleagueproject team lists: tries, goals, goal_attempts, field_goals (+2pt), sin_bins, send_offs, games, games_as_interchange, games_as_captain. Competitions: NRL, NRLW, State of Origin, Women's State of Origin, Men's Internationals, Super League. Completed matches only |
| superleague_player_year.csv | 2,986 | 1.8 MB | superleague.co.uk match-centre Opta table, Super League 2021-2026. PARTIAL: the source table lacks player rows in most matches, so these are not season totals. `games_in_lineup` vs `games_with_stats_row` show the gap. 16 duplicate rows (match 154594) dropped; 84 lineup rows without names skipped |
| coverage_by_competition_year.csv | 67 | small | source x competition x year: matches in source, matches with player rows, rows |

Rows by competition and year: NRL.com NRL 513/499/529/529/532/541, NRLW 0/202/246/247/306/303, State of Origin 48/47/53/47/45/50, Women's SoO 36/36/40/40/40/42 (2021 to 2026).

## Competitions with NO per-player data
Super League is the only English top-flight table (partial); rugbyleagueproject gives tries/goals/cards only. Championship, League 1, Challenge Cup, pre-season games; Women's internationals; NRLW 2026 finals after 2026-10-04 and the RL World Cup 2026 after 2026-11-21 (not in the extracted tables). Men's internationals have only the rugbyleagueproject tries/goals/games table.

## Checks (`verify_rl.log`)
1. NRL.com player points equal the team score in every competition-year team-match except NRL 2021, where 396 of 402 match (player points total 9,213 vs 9,071; golden point/extra time is the likely cause). All other competition-years equal in 100% of team-matches. Tries and goals against the team scoring line: 10 of 3,118 team-matches differ.
2. NRL.com player sums vs the source's own team match stats equal for most stats (0 to 7 team-matches differ per stat). Systematic differences, recorded as is: allRunMetres, postContactMetres, kickMetres and kickReturnMetres, because the source's team-level metres use a different definition.
3. rugbyleagueproject: tries x 4 + goals x 2 + field goals equals the score in 5,509 of 5,542 team-matches; the 33 exceptions are penalty tries and scoresheet gaps.
4. Super League (partial): when a side has 17 or more rows, tries equal the match header try scorers in 2024 19/24, 2025 112/124, 2026 337/346; goals equal the header goal kickers in 24/24, 124/124 and 346/346. No sides with 17+ rows in 2021-2023.
5. Output vs game-level rows: maximum absolute difference 0 for every stat.
6. Hand-check, 20 random rows per table recomputed from game-level rows: nrlcom 20/20, rlp 20/20, superleague 20/20.
