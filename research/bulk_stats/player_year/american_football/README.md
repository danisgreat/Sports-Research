# American football: year-by-year player tables (2021 to 2026-12-09)

Built offline from `bulk_stats/american_football_r2/data`, `bulk_stats/american_football/data` and `bulk_stats/fox_r2/data/nfl`. Nothing existing was modified.
Rebuild: `python3 -I scripts/build_af_player_year.py` (env `ONLY=fox_nfl,cfb,cfl,greycup` limits it), then `python3 -I scripts/verify_af.py` (writes `verify_af.log`, `verify_check1_*.csv`, `verify_check2_handcheck.csv`, `data/coverage_by_competition_year.csv`).

## Grain and rules
One row per player x competition x calendar year x team. Calendar year is the game date (CFB and CFL timestamps shifted to US Eastern, UTC-5, so late kickoffs stay on their local day). Players are matched only inside one source, by that source's id (Fox `player_uri`, ESPN `athlete_id`, CFL `player_id`; Grey Cup uses the printed name because the source has no id). No cross-source merge, no name matching. One output table per source.
De-duplication on the source's own key before summing (Fox game_id+team_abbr+player_uri; ESPN game_id+athlete_id+category+team_id; CFL player_id+fixture_id): 0 duplicates found. Undated rows excluded and counted (CFL 196 undated log rows). No rows after 2026-12-09. Only counting stats are summed; averages, percentages, longs, QBR, ratings, yards per carry, EPA and similar are not. No odds, price, salary or fantasy columns. `games` is the number of games with a player line.

## Tables (`data/`)
| file | rows | size | content |
|---|---|---|---|
| fox_nfl_player_year.csv.gz | 21,128 | 0.55 MB | Fox Sports NFL box scores. Competitions `NFL preseason / regular / postseason`. Passing, rushing, receiving (with targets), defence (tackles, sacks, TFL, INT, PD, TD), fumbles, field goals and extra points, punting, kick and punt returns. Fox has 1 game in 2021 (id 9400), full seasons 2022 to 2025 and 2026 to week 13. Rows by year (regular): 62, 1,914, 2,363, 2,195, 2,328, 2,203 |
| cfb_player_year.csv.gz | 74,365 | 2.4 MB | ESPN college football player box via the cfbfastR mirror (a workaround copy of ESPN; the schedule covers FBS-involved games, FCS opponents appear when they play an FBS team). Competitions `... regular season / postseason / other (all-star/bowl-week)`. Same stat families as Fox plus qb_hurries. ESPN's "Team" rows (negative athlete id) are kept as recorded. Mirror ends 2026-11-29. The ESPN `interceptions` field is read by category (passing = thrown, interceptions = made) |
| cfl_player_year.csv | 1,762 | 1.5 MB | stats.cfl.ca per-player game logs, regular season, about 100 counting stats plus `starts` and `participated`. SURVIVOR-ONLY: only the 566 players on the 2026 category lists have logs, so 2021-2025 rows are incomplete. Rows by year: 125, 173, 212, 301, 373, 578 |
| cfl_greycup_player_year.csv | 347 | 0.18 MB | Wikipedia Grey Cup individual stats, one game per year 2021-2026, stat names kept as printed per category, player identified by name only (workaround source) |
| coverage_by_competition_year.csv | 47 | small | games in the schedule source vs games with player lines, by competition and year, plus the no-data entries |

## Not tabled / NO per-player data
- NFL 2021 (Fox has one game; the JSON mirror has only play-level player rows) and the NFL JSON `nfl_play_player_stats` (1.09 million play-level rows, but the statType code dictionary is not in the source, so it cannot be aggregated honestly).
- nfldata (nflverse): schedule, standings, rosters, draft only.
- CFL preseason, playoffs and Grey Cup box scores (only Grey Cup individual stats exist), and CFL 2021-2025 players who are not on 2026 lists.
- UFL, ELF, GFL, LFA, IFAF, U SPORTS, XFL (Wikipedia season pages only); NCAA FCS-only games; college games after 2026-11-29 (conference championship week); `cfb_player_play_stats_cfbd` (play level, model values).
- Fox covers 254 of the 271 final regular-season games of the 2022 season in the JSON schedule (about 17 missing); seasons 2023-2025 match (273, 272, 273 vs 272); 2026 has 194 vs 193 (Fox lists the Hall of Fame game as regular). Fox has no 2021 postseason and no 2026 preseason. Counts in the coverage CSV are by calendar year, so January games of the previous season fall in the next year.

## Checks (`verify_af.log`)
1. Fox NFL player lines vs team TOTALS rows, 3,024 team-games, 38 stats: equal on every stat except rush_yards (4 team-games, net -5), rec_yards (15, net -182) and rec_td (3, net -3). By competition-year, all stats equal in all but 2 (2022), 3 (2023), 8 (2024), 2 (2025) and 4 (2026) regular-season team-games. Points from lines (6 x TDs + kicking points) equal the final score in about 86 percent of team-games; the rest is 2-point tries and safeties, which are not in the lines (net -12 to -205 points per competition-year).
2. ESPN college: player sums vs `cfb_team_box` over 11,084 team-games: completions 11,067 equal, attempts 11,066, pass INT 11,076, rush yards 11,026, rush attempts 11,029, fumbles lost 11,043. Passing yards differ more by design (team value is net of sacks). Points from lines equal the schedule score in 74 to 84 percent of team-games per season; the net sign flips between 2021-2023 (negative) and 2024-2026 (positive), recorded as is.
3. CFL: game logs summed per player-season equal the player pages' own season rows for 1,731 player-seasons on every counting stat tested, except games_played (40 player-seasons where the logs add 1 game). 2026 team sums of the 566 logged players equal `cfl_team_season_stats` for 9 of 9 teams on 12 of 14 stats (passes attempted 5,490 vs 5,491; field goals made 399 vs 413).
4. Output vs game-level: maximum absolute difference 0 for Fox and ESPN.
5. Hand-check, 20 random rows per table recomputed from raw rows: fox_nfl 20/20, cfb 20/20, cfl 20/20 (Grey Cup is a straight pivot of 347 printed rows and was not hand-checked).
