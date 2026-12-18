# Basketball: player x competition x calendar year x team tables (built 12 Dec 2026)

Year-by-year individual player statistics summed from the game-level player box scores already extracted in
`bulk_stats/basketball_r2/data` and `bulk_stats/fox_r2/data/nba`. Offline only, nothing fetched. Calendar years 2021 to
9 Dec 2026 (nothing dated after 2026-12-09). No existing table was modified. Round 1 (`bulk_stats/basketball`) was not used.

Folder: `data/` (tables), `scripts/`, `verify/` (check outputs), `logs/` (build logs, per-game index used for coverage).

## Tables (one per source; sources are never merged and players are never matched across sources)

| table | source (type) | competitions | calendar years | rows | file |
|---|---|---|---|---|---|
| gleague_player_year | stats.gleague.nba.com (original) | NBA G League (Regular Season, Playoffs, Showcase) | 2021-2026 | 7,973 | .csv 2.6 MB |
| acb_player_year | live.acb.com (original) | Liga Endesa, Copa del Rey, Supercopa, ACB competition_id 10 and 134 (names not given by the source) | 2024-2026 | 2,777 | .csv 0.9 MB |
| esake_player_year | www.esake.gr (original) | Greek Basket League (regular season, playoffs) | 2021-2026 | 2,465 | .csv 0.9 MB |
| nbl_player_year | www.fancrew.com.au (original_allowed, NBL stats) | Australia NBL | 2021-2026 | 1,718 | .csv 0.6 MB |
| espn_nba_player_year | ESPN via sportsdataverse/hoopR-nba-data (workaround, CC BY 4.0) | NBA (regular season, postseason, play-in) | 2021-2026 | 7,424 | .csv 2.4 MB |
| espn_wnba_player_year | ESPN via sportsdataverse/wehoop-wnba-data (workaround) | WNBA | 2021-2026 | 1,894 | .csv 0.6 MB |
| espn_mbb_player_year | ESPN via sportsdataverse/hoopR-mbb-data (workaround) | NCAA Division I men | 2021-2026 | 107,712 | .csv.gz 3.7 MB |
| ncaa_mbb_player_year | stats.ncaa.org via sportsdataverse/ncaa-mbb-hoops-data (workaround) | NCAA men (all teams in the source) | 2021-2026 | 75,621 | .csv.gz 3.2 MB |
| fox_nba_player_year | www.foxsports.com box pages (original) | NBA | 2025-2026 only | 2,928 | .csv 1.0 MB |
| coverage_by_competition_year | all of the above plus the no-player sources | | | 275 | .csv 73 KB |

Files over 3 MB are gzipped; every file is far below 36 MB (the writer splits `_partNN.csv.gz` above 30 MB; none needed).
The same competition can appear in two tables (NBA: ESPN and Fox; NCAA men: ESPN and stats.ncaa.org). They are separate sources and were not reconciled or merged.

## Row definition
One row per player x competition x stage x calendar year x team. A player traded mid-year has two rows. Choices that go beyond the written spec:
* **Stage is part of the key.** `competition` is the competition (e.g. NBA) and `stage` the source's own split (G League: Regular Season / Playoffs / Showcase; ESAKE: regular season / playoffs; ESPN: regular season / postseason / play-in; Fox: its game_type values regular, postseason, play-in, in-season-tournament-group, in-season-tournament-knockout, exhibition; NBL: from the round label, "Round n" = Regular season, Play-in, Finals series; ACB and NCAA stats.ncaa.org: no stage in the source, blank). Regular season and playoffs are not added together. To collapse: group by every column except `stage` and sum the count columns.
* NBL 2026-27 games (83) have no round label in the source; they are classed "Regular season" (the season-to-date is before any finals series). Fox "regular" also contains pre-season games against non-NBA clubs in Oct 2025 (e.g. MEL, HAP, SEM, GUA abbreviations); recorded as is.
* **A row spans seasons inside one calendar year** (e.g. Jan-Jun 2022 and Oct-Dec 2022 for the same team). `season_labels` lists every source season label found (";"-separated, as recorded; ESPN labels are the season end year, so 2021 = 2020-21). `first_game_date`/`last_game_date` show the range.
* Rows with `games_played` = 0 exist (listed on the box score but did not play, or an empty box); filter on `games_played` > 0 if unwanted.
* Date basis: the source's game date. ACB has only a UTC start time: the UTC date is used (0 of the games change date in Europe/Madrid). NCAA dates are MM/DD/YYYY (US order) and are parsed as such. Games with no date: 0 in every player table (wiki sources have 115 + 238 undated games, see coverage). Games after 2026-12-09: 0 present in any table. Games before 2021-01-01 are dropped and counted in `logs/build_*.log` (ESPN NBA 1,855 rows / 67 games, ESPN MBB 43,198 / 1,367, NCAA 29,297 / 1,366, Fox 1,525 / 73).

## Columns
Provenance: `source`, `source_type`, `original_provider`, `mirror_repo`, `licence` (workaround sources), `source_tables` (files read). Identity: `competition`, `stage`, `calendar_year`, `season_labels`, `team_id`, `team_name` (name on the last game of the row), `player_id` (source id; ";"-joined if several in the row), `player_name` (as recorded on the last game), `player_id_basis`, `player_key` (NCAA only), `first_game_date`, `last_game_date`.
Counts: `games_listed` (box rows), `games_played`, `games_started` (where the source marks starters), `minutes_total`, `seconds_total` (MM:SS sources), `minutes_missing_games`, then the counting stats the source records: `points`, `fgm`/`fga` (or `fg2m`/`fg2a` where the source gives 2-pointers), `fg3m`/`fg3a`, `ftm`/`fta`, `oreb`, `dreb`, `reb`, `ast`, `stl`, `blk`, `tov`, `pf`, plus per source `blocks_received`, `dunks`, `fouls_drawn` (ACB), `blocks_against`, `fouls_f`, `fouls_m` (ESAKE). A column is absent when the source does not record it (no value is derived: ACB/ESAKE have 2P and 3P, not FG; NCAA has no total rebounds; Fox/NCAA/ESAKE no plus/minus).
* `games_played` = box rows with minutes > 0 or any counting stat > 0 (DNP rows have blanks or zeros). `games_started` = starter flag on a played row.
* **Minutes**: MM:SS strings are summed in seconds then divided by 60 (G League "34.000000:12" and "37:04" = MM[.000000]:SS; ACB "MM:SS"; ESAKE "hh:mm:ss"); `seconds_total` is the exact sum. NBL, NCAA, ESPN and Fox give whole or decimal minutes and are summed as given. `minutes_total` is rounded to 2 decimals. `minutes_missing_games` counts played games with blank/unparseable minutes (G League "0:0-26" for one player; 270 ESPN NBA rows are DNP-like with blank minutes and 0 stats and are not counted as played).
* **Plus/minus** (`plus_minus_total`, `plus_minus_games`): the source's per-game plus/minus count summed over played games (G League, ACB, NBL, ESPN NBA and WNBA). It is a points difference, not per 100 possessions. Not summed/absent where not recorded.
* Never summed (excluded): all percentages and ratios, ACB `rating`, ESAKE `rank`, NBL `efficiency`/`game_score`, ESPN `sc_*` and NCAA `o_poss`, `ts_pct`, `efg_pct`, rim/mid/transition/half/assisted splits (mirror-computed from play-by-play, not box lines). No odds, price, salary, fantasy, betting or prediction column exists in any table (FANTASY_PTS was already dropped at extraction).

## Player identity per source (within one source only)
* G League, ACB, ESAKE, ESPN (all three), Fox: the source's player id. ACB `team_id` is the club id (stable across editions; the match-level ids are in `team_ids_recorded`). Fox `team_id` is the team abbreviation, `player_id` the Fox athlete uri.
* NBL: no id in the source; player = name string within team.
* NCAA stats.ncaa.org: the id is per team-season and blank in 7.6% of rows, so identity = team + upper-cased name without trailing dots (`player_key`); `player_id` lists the ids seen. Placeholder rows "UNKNOWN.TEAM" (15 rows, 40 points in the extract) and 9 rows with a blank name are not in the table (they are in the points check). Two spellings of one id and season are merged to the most frequent. Different people with the same name on one team would be merged (not detectable).
* ESPN: 33 NBA and 44 MBB box rows have no athlete id (blank rows, no points); skipped and counted.

## Special inputs / problems
* **NCAA 2025-26 (season label 2026)** is missing from `sdv_ncaa_mbb_player_box_*.csv.gz` (extraction gap: the file was saved under `raw/probe3`). This table reads that saved raw parquet (127,465 rows, `basketball_r2/raw/probe3/nbastats_player_box_parquet_ncaa_mbb_player_box_2026.parquet.gz`, RECEIPTS row for ncaa_mbb_player_box_2026) and the matching raw 2026 schedule for the checks. The extract tables themselves were not changed. The basketball_r2 README should get the same note.
* ACB: no game pages before Feb 2024 on live.acb.com, so 2021-2023 and most of 2024 have no ACB rows; competition 134 box scores are incomplete.
* G League: 2026-27 regular season missing at fetch time (Showcase only). Game 2052600174 (9 Dec 2026) records 113 to 142 minutes for 10 players (kept as recorded, `verify/minutes_anomalies_gleague.csv`). Games 2052600175/6 have an empty box (no rows).
* Fox NBA covers only 2025-26 and 2026-27 (plus 73 games of 2016-17 outside the window). Fox page terms of use were not read (fox_r2 README: needs a go-ahead before any commit).
* ESAKE `fouls_f` / `fouls_m` keep the site's labels (earned / defensive fouls, so drawn / committed); a side's `fouls_f` equals the opponent's `fouls_m` in 1,270 of 1,750 team-games (`verify/esake_fouls_pairing.log`), so they are not forced into `pf`.
* ESPN NBA 2021: 6 play-in games (18-19 May 2021) have all-zero player rows and no team box (as in the extract).
* Output size note: provenance columns repeat on every row (compresses well); drop them if not needed.

## Checks (all in `verify/`; recorded as found, nothing corrected)
1. **Player points vs team totals** (`points_vs_team_totals_by_competition_year.csv`, per source/competition/stage/year; `team_totals_<source>.log`; mismatch rows `points_mismatches_<source>.csv.gz`). Game-level player rows per team-game vs ref1 (the source's team box total) and ref2 (game table score):
   G League 7,964/7,964 vs team box, 7,926/7,964 vs line score (38 team-games in 24 games differ; the "80" figure in the brief did not reproduce); ACB 2,141/2,141 vs box total, 2,108/2,141 vs header (33, 19 games, all competition 134); ESAKE 1,750/1,750 and 1,748/1,750; NBL 1,751/1,754 and 1,748/1,754; ESPN NBA 16,105/16,112 vs team box (12 team-games without a team box) and 16,105/16,124 vs schedule; ESPN WNBA 3,288/3,288 both; ESPN MBB 71,906/71,986 and 71,926/72,008; NCAA 71,996/71,998 vs team box and 71,154/71,998 vs schedule (844 differ, schedule scores disagree with both box sources); Fox 3,425/3,436 vs header (includes Oct 2025 international pre-season games with partial boxes).
2. **Hand check** (`handcheck_<source>.csv`): 20 random output rows per source (seed 20261212) rebuilt from the game-level rows by separate pure-Python code, every column compared: 20/20 for all nine tables. Also **conservation** (`conservation_<source>.csv`): the total of every count column in the table equals the total over the game-level rows, all columns equal for all nine.
3. **Coverage** `data/coverage_by_competition_year.csv`: per table x competition x calendar year: games in the source's game table vs games with player rows, rows, players, teams, points, points-check ratios, games after cutoff / undated excluded. Rows for competitions with no per-player data are listed with `player_data` = NONE.

## No per-player data in any source (listed in the coverage table, no player table)
B.League (bleague.jp: scores only, box scores not in saved HTML), FIBA events (scores, venues), Wikipedia boxes (top scorer/rebounder text only: EuroLeague, EuroCup, FIBA competitions, BCL, CBA, French, Italian, Spanish, Turkish, Greek leagues, others), Wikipedia results grids (no game date, so not assignable to a year). EuroLeague/EuroCup, BSL, KBL, French/Italian/German leagues: no box scores were obtained (see basketball_r2 README).

## Rebuild (offline, about 6 minutes)
`bash scripts/run_all.sh` (runs, in separate processes per source, `build_player_year.py`, `check_team_totals.py`, `check_esake_fouls.py`, `build_coverage.py`, `verify_player_year.py`). Single table: `python3 -I scripts/build_player_year.py <gleague|acb|esake|nbl|espn_nba|espn_wnba|espn_mbb|ncaa_mbb|fox_nba>`; its checks: `python3 -I scripts/check_team_totals.py <source>`, `python3 -I scripts/verify_player_year.py <source>`; then `python3 -I scripts/build_coverage.py`. Run `check_team_totals.py` one source at a time (all nine in one process ran out of memory once).
