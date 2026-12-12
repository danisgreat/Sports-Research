# AFL: year-by-year player tables (2021 to 2026-12-09)

Built offline from `bulk_stats/afl_r2/data`. Nothing existing was modified.
Rebuild: `python3 -I scripts/build_afl_player_year.py`, then `python3 -I scripts/verify_afl.py` (writes `verify_afl.log`, `verify_check1_*.csv`, `verify_check2_handcheck.csv`).

## Grain and rules
One row per player x competition x calendar year x team (a mid-year move gives two rows). Calendar year comes from the game date; the source season label is kept in `season`. Players are identified only by the source's own id (`source_player_id`: the AFL Tables player URL for AFL Tables; the WAFL site player id for WAFL). No cross-source merge, no name matching. One table per source.
De-duplication on the source's own game key before summing: AFL Tables game_code+team+player_url, WAFL match_id+side+player_id (0 duplicates found in both). Undated rows: 0. After 2026-12-09: 0. The sources record a blank for a stat that did not happen, which is summed as 0 (verified against the team Totals rows). Not summed: percentage of game played, ratings, any per-game averages. Brownlow votes are the official umpire votes awarded per game, summed. No odds, price, fantasy or salary columns.

## Tables (`data/`)
| file | rows | size | competition and years |
|---|---|---|---|
| afltables_player_year.csv | 4,016 | 1.56 MB | AFL (premiership + finals), 2021 to 2026, 1,280 games; per year 674, 684, 663, 658, 668, 669 rows |
| wafl2026_player_year.csv | 397 | 0.15 MB | WAFL League 2026 only, 96 games |
| coverage_by_competition_year.csv | 66 | small | competition x year coverage |

AFL Tables columns: `games` (the unused substitute counts as a game, as in the source's own season games figure), `sub_on`, `sub_off`, `games_with_pct_played_recorded`, first/last game date, jumper numbers, and kicks, marks, handballs, disposals, goals, behinds, hit_outs, tackles, rebound_50s, inside_50s, clearances, clangers, frees_for, frees_against, brownlow_votes, contested_possessions, uncontested_possessions, contested_marks, marks_inside_50, one_percenters, bounces, goal_assists.
WAFL columns: games, kicks, handballs, disposals, marks, hitouts, tackles, inside_50s, shepherds, spoils, smothers, 50m_penalties, frees_for, frees_against, goals, behinds, contested/uncontested possessions and marks, clearances, plus `best_count` and `reported_count` (times named in the best players or reported).

## Competitions with NO per-player data
AFLW and NAB AFLW (any year), AFL preseason and AAMI AFL Origin, All Stars, VFL, VFLW, SANFL, WAFL 2021-2025 (only the 2026 WAFL League has a player table), Talent League / NAB League Boys and Girls, Under 18 national championships. The AFL API tables extracted for these are results only. Squiggle is team level only. See `data/coverage_by_competition_year.csv` for match counts by competition and year.

## Checks (`verify_afl.log`)
1. AFL Tables, per game x team: 2,560 of 2,560 team-games equal the source's Totals row on every stat except behinds. The behinds gap equals that team's `rushed_behinds` row in 2,560 of 2,560 (rushed behinds are not credited to any player). Players' goals equal the team goals in every team-game. Goals x 6 + behinds equals the final score in only 39 to 59 team-games per year, for the same rushed-behinds reason. The output summed by year differs from Totals only by behinds (-835, -891, -977, -962, -878, -935 for 2021 to 2026).
2. The output games equals the source's own season games for 4,016 of 4,016 player-seasons; season kicks, goals, tackles and disposals equal for 4,016 of 4,016.
3. WAFL 2026: 192 of 192 team-matches equal the team totals on all 15 comparable stats; goals equal the match goals in 192 of 192; goals x 6 + behinds equals the Q4 total in only 36 of 192 (rushed behinds).
4. Hand-check, 20 random rows recomputed from game-level rows: AFL Tables 20/20, WAFL 20/20.
