# Tennis: year-by-year player tables (2021 to 2026-12-09)

Built offline from the already-extracted tables in `bulk_stats/tennis_r2/data` and `bulk_stats/tennis/data`.
Nothing existing was modified. Rebuild: `python3 -I scripts/build_tennis_player_year.py` (env `ONLY=tml,wta_api` limits the sources), then `python3 -I scripts/verify_tennis.py` (writes `verify_tennis.log`, `verify_check*.csv`, `data/coverage_by_competition_year.csv`).

## Grain and rules
- Tennis has no team. One row per player x competition x calendar year x surface (`*_player_year_surface`); the `*_player_year_allsurf` twin collapses surface to "All".
- Competition keeps tour level and event type, so singles, doubles and mixed are separate competitions (e.g. `WTA 500 singles main`, `WTA 500 doubles main`, `ATP Masters 1000 singles`). WTA qualifying is separate from main draw.
- Calendar year is the match date. TML only has the tournament start date, so a match is dated by its tournament start (a tournament that starts 29 Dec and finishes in January stays in the start year). WTA API uses the UTC date of the match time stamp.
- One output table per source. Players are matched only inside one source, by the source's own id (TML id, WTA numeric id, slam feed id, TennisExplorer slug). The Match Charting Project has names only. There is no cross-source merge by name.
- De-duplication on the source's own match key before summing (TML tourney_id+match_num+winner_id+loser_id; WTA tournament_group_id+tournament_year+event_id+match_id; MCP match id). Rows with no date are excluded and counted; nothing after 2026-12-09 is kept.
- Counted as played unless the source marks a walkover; walkovers are in `walkover_wins/losses`, retirements in `retirement_wins/losses` (and still count as played). A set counts only when completed (>=6 games with a 2-game lead, 7-5, 7-6, or a match tiebreak 1-0/10-x). Games are every game in the score, including an unfinished set.
- Serve and return counts are summed only over matches where the source recorded them. `matches_with_stats` says how many; the stat columns are blank (not 0) when none were recorded.
- Never summed: ratios, percentages, rankings, speeds, ages, model values. No odds, price, prize-money or betting columns exist.
- Every row keeps `source_name` and `provenance`.

## Tables (rows surface / allsurf), files in `data/`
| source | rows | what it is | stats |
|---|---|---|---|
| tml | 8,995 / 5,655 | ATP tour-level singles (Grand Slam, Masters 1000, 500, 250, Finals, Davis Cup, Olympics, other), TML database, 2021 to 2026-01-21 | serve stats, minutes |
| wta_api | 27,191 / 18,784 | WTA official API: tour-level singles, doubles, mixed, main and qualifying, WTA 125/250/500/1000/Finals; Grand Slams only 2025-26 | serve and return stats, from set 0 (whole match). Doubles stats are the team's, credited to both partners. Break points faced/saved are derived from the opposing side |
| mcp | 3,918 / 2,519 | Match Charting Project (volunteer charted matches), 2021 on, men and women | charted stats only; no win/loss (column `matches_charted`) |
| slams2026 | 1,763 / 1,763 | US Open, Wimbledon, Roland-Garros 2026 official feeds, all singles events incl. junior, qualifying, exhibition | serve/return/net/winners/errors (IBM feed); RG sets computed from set scores |
| slams2026_dayfeed | 2,562 / 2,562 | US Open and Wimbledon 2026 day feeds, incl. doubles and mixed | results only |
| te_round1 | 18,579 / 9,427 | TennisExplorer ATP/WTA tour-level singles (first-round table) | results only |
| te_lower | 43,798 / 43,798 | TennisExplorer Challenger, WTA 125, ITF, Davis Cup, Billie Jean King Cup, United Cup, ATP Cup, other; surface "unknown" | results only |

Files over 3 MB are gzipped (`.csv.gz`); the largest file is 2.4 MB.
`coverage_by_competition_year.csv` (358 rows): source x competition x year with players, player-matches and player-matches with serve stats, and 7 rows (`source = none`) naming what has no per-player table.

## Sources with NO per-match stats (results/counts only)
te_round1, te_lower, slams2026_dayfeed (match, set and game counts only). MCP has stats but no result.

## Gaps (no per-player stats in any extracted source)
- ATP tour-level serve stats after 2026-01-21 (except MCP charted matches and the three 2026 slam feeds).
- ATP/WTA Grand Slam stats 2021-2024 (WTA API lists the slams from 2025 only; slam sites unreachable).
- ITF men/women match stats; ATP Challenger and WTA 125 stats on the ATP side; Davis Cup, BJK Cup and United Cup serve stats.
- Doubles: only the WTA API (tour-level) and the 2026 slam day feed carry doubles; none for ATP doubles, Challenger or ITF.
- Exclusions recorded in `data/_build_info.json`: MCP 12,820 pre-2021 rows, 24 undated and 4 duplicate rows; te_lower 62 undated and 33 dated after 2026-12-09 (the latest is 2026-12-12); slams2026 1 undated; WTA API 8 matches not in a final state.

## Checks (all in `verify_tennis.log`)
1. Symmetry: per competition-year, matches/sets/games won equal those lost across players. 339 of 339 source-competition-years pass (0 failures).
2. TML: raw w_/l_ column totals equal output totals every year (aces, double faults, serve points, break points faced, minutes, matches).
3. WTA API: per-set rows (1..n) do not always sum to the whole-match row (set 0): 54 to 255 of 66,098 match-sides differ per stat (recorded, output uses the whole-match values). Field `acesss` differs from `aces` and is dropped. Walkover code 6/7: 405/405 result strings agree; retirement code 4/5: 907 of 910 agree.
4. Slams 2026 IBM feeds: serve points of one player equal the opponent's return points for 1,424/1,424 matches, and serve points won plus opponent return points won equal serve points for 1,424/1,424.
5. TennisExplorer: parsed sets equal source set counts in 29,383 of 29,387 completed matches; te_round1 played/2 equals non-walkover source rows (30,310).
6. MCP: Total row equals the sum of the per-set rows for 24,736 to 24,744 of 24,776 player-matches per stat.
7. Hand-check, 20 random rows per output table recomputed from raw match rows with an independent csv-module script: 140/140 pass (`verify_check2_handcheck.csv`).
