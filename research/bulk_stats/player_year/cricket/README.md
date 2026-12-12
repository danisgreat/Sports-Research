# Cricket: player x competition x calendar year x team x match type (Cricsheet)

Source: Cricsheet only (https://cricsheet.org, Open Data Commons Attribution licence: credit Cricsheet). Built from the already-extracted tables in `cricket/data/`
(archive `all_json_20261209.zip`, sha256 in every row). Nothing is merged with any other source; players are identified by the Cricsheet registry id
(`source_player_id`), names are the Cricsheet match names. `deliveries_ball_label.csv.gz` is not read.

## Window and dates
Matches 2021-01-01 to 2026-12-09 inclusive of the data (latest match start 2026-12-08). Calendar year = year of the match `start_date`.
Multi-day matches (Tests, first-class) use the START date; 0 matches end in a later calendar year than they start. Undated matches: 0 (none excluded).
Matches dated after 2026-12-09: 0. See `data/exclusions.csv`.

## Tables (data/)
| file | rows | what |
|---|---|---|
| cricket_player_year.csv.gz | 69,683 (2.7 MB gz, 27.3 MB raw) | one row per player x competition (Cricsheet event name) x calendar year x team x match type x gender/team type |
| coverage_by_competition_year.csv | 1,257 | competition x year x match type: matches, matches/innings with ball data, player rows, players |
| checks_innings_by_competition_year.csv | | per competition-year pass counts and percentages for each innings check |
| checks_vs_player_match_tables.csv | | comparison with the existing cricket/data player_match_* tables |
| hand_check_rows.csv | 25 | the 20 random rows (+5 super-over rows) re-computed from ball-level rows |
| exclusions.csv | | undated / after-cutoff counts |
| _intermediate/ | | player-innings tallies (bat/bowl/fld), player-match table, innings sums from balls (inputs to the checks; player_match.csv.gz is a usable player x match table) |
| build_log.txt, ../verify_log.txt | | run logs |

Rows by year: 2021 8,586; 2022 10,640; 2023 10,404; 2024 13,291; 2025 13,059; 2026 13,703. 10,530 distinct player ids, 644 competition names, 13,263 matches (all have ball data).
Internationals: Test 3,187 rows, ODI 8,058, T20I 30,452, ODM (other one-day, international teams) 837; club/domestic: T20 17,716, ODM 4,746, MDM (multi-day, first-class) 4,687. Men 49,684 rows, women 19,999.

## Columns
Identity: `source`, `source_player_id`, `player_name` (most common match name), `competition` (event name as recorded; the same league can appear under two names, e.g. Vitality Blast / Vitality Blast Men, One-Day Cup / Royal London One-Day Cup),
`calendar_year`, `team`, `match_type` (recorded: Test, ODI, T20, IT20, ODM, MDM), `match_type_label` (T20 with international teams and IT20 -> T20I), `gender`, `team_type`.
Appearance: `matches` (match_players list), `matches_without_ball_data`, `first_match_date`, `last_match_date`.
Batting (summed from deliveries): `innings_batted` (batter, non-striker or dismissed batter in the innings), `runs`, `balls_faced` (not wides; no-balls count), `fours`, `sixes` (4s/6s flagged non_boundary by Cricsheet are excluded),
`dismissals` (all wicket kinds except retired hurt / retired not out), `not_outs` = innings_batted - dismissals, `ducks`, `fifties`, `hundreds`, `retired_hurt`, and dismissals by kind `out_bowled/caught/caught_and_bowled/lbw/run_out/stumped/hit_wicket/other`.
Bowling: `innings_bowled`, `balls_bowled` (legal), `runs_conceded` (bat runs + wides + no-ball runs; not byes/leg-byes/penalty), `wickets` (bowled, caught, caught and bowled, lbw, stumped, hit wicket), `wides`, `no_balls`, `maidens` (a bowler bowls a whole over, i.e. balls_per_over legal balls, conceding 0),
`dot_balls_bowled` (runs_total = 0), `fours_conceded`, `sixes_conceded`, `five_wicket_innings`.
Fielding: `catches` (incl. caught-and-bowled with no fielder named: credited to the bowler), `stumpings`, `run_outs` (each named fielder).
Super overs: super-over innings are NOT in the columns above; they are in `so_runs, so_balls_faced, so_balls_bowled, so_runs_conceded, so_wickets, so_catches, so_stumpings, so_run_outs` (132 super-over innings).
Provenance: `match_ids` (`;`-joined Cricsheet match ids, join to cricket/data/matches.csv for source_member), `archive_sha256`, `source_tables`.
No averages, strike rates, economy, odds, prices or fantasy fields. No cross-source or by-name merging (players with no registry id would be keyed by name; there are none).

## Decisions / caveats
- Team = the team listed in match_players (identical to the batting/bowling team in every player-innings row; no mismatches).
- Extras split: deliveries.csv.gz holds the extra types joined (e.g. `noballs;byes`) and one total. Single-type balls are exact; for no-ball + byes/leg-byes the no-ball part is taken as the match's usual no-ball unit (mode of that match's single-type no-ball balls, else the competition-year mode, else 1: 1 for 11,178 matches, 2 for 2,084 (County Championship-type rules), 5 for 1); penalty runs are 5. With this rule every innings reconciles (see checks).
- Substitute fielders (1,847 fielder credits flagged in delivery_flags.csv) are not credited (no player record). 445 `caught` dismissals name no fielder in the source: no catch credited.
- 13 deliveries with several wickets: fielder credit given only when exactly one fielding-type dismissal is on the ball.
- `matches` counts every player listed in match_players, including those who never batted/bowled.
- Cricsheet does not hold every match played (some associate and lower domestic matches are absent): coverage is Cricsheet's.

## Checks (verify_log.txt)
1. Innings level, 28,732 innings with balls (5 innings in innings.csv have no deliveries, 0 runs, 0 wickets): batter runs + extras = innings total 100%; ball sums = total 100%; bowlers' runs + byes + leg-byes + penalty = total 100%; legal balls 100%; wides 100%; no-balls 100%;
   bowler-credited wickets + non-bowler dismissals = innings wickets 100%; batters dismissed = innings wickets 100%; per competition-year in checks_innings_by_competition_year.csv.
   Catches credited = caught dismissals in 93.9% of innings; the gap (2,048 catches) is substitute-fielder catches and 445 caught-with-no-fielder balls (mine never exceeds caught dismissals).
2. Conservation: every summed column in the final table equals the sum of the player-innings tables (all OK); all 13,263 matches present.
3. Existing player_match_* tables (from raw JSON): batting runs/balls/fours identical (245,073 rows); sixes differ in 86 rows (those balls are flagged non_boundary: excluded here); dismissed differs in 304 rows (existing table marks retired hurt as dismissed);
   bowling legal balls, runs, wides, no-balls, dots, fours identical; wickets differ in 4 rows (timed out / handled ball credited to bowler in the existing table); maidens differ in 29 rows (split overs); fielding catches/stumpings/run-outs identical, 1,604 existing rows are substitute fielders.
4. Hand check: 20 random rows (+5 super-over rows) recomputed with an independent row-by-row Python loop over deliveries.csv.gz: 25/25 identical on all 42 numeric columns and on the match list.
5. Coverage: coverage_by_competition_year.csv; competition-years with NO per-player data: 0; PARTIAL: 0.

## Rebuild (about 1 min each; base folder = bulk_stats)
    B=<path to bulk_stats>
    python3 -I $B/player_year/cricket/scripts/build_player_year_cricket.py $B
    python3 -I $B/player_year/cricket/scripts/verify_player_year_cricket.py $B
