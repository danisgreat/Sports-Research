# Soccer: player x competition x calendar-year x team tables

Window: matches dated 2021-01-01 to 2026-12-09 (nothing later). Built offline from the already-extracted
tables in `soccer_r2/data`, `browser_r2/data`, `fox_r2/data/soccer` and round-one `soccer/data`.
Nothing outside this folder was modified. Scripts are in `scripts/`, outputs in `data/`, logs in `logs/`.

## Rules applied
- One row = one player x competition x season label x calendar year x team (a mid-year transfer gives two rows).
  `season_label` is the source's own label. Calendar year = year of the match date.
- Only per-match counted stats are summed (appearances, starts, minutes, goals, assists, shots, cards, saves, passes,
  tackles, ...). Ratios, percentages, ratings, per-90 values, xG+xA, goals_prevented, shot accuracy, tracking/physical
  metrics, odds, prices, market values, fantasy and prediction columns are NOT stored.
- Exception, flagged: FotMob `xg, xgot, npxg, xa` and StatsBomb `xg` are sums of per-match values the source prints
  (`games_with_xg` counts the matches that had a value). They are model values; drop them if unwanted.
- A blank cell means the source never recorded that stat for the player-group; 0 means recorded as zero.
  Sums use min_count=1.
- Matching is within one source only. No cross-source merging. Sources with no player id (futbol24, 11v11,
  brasileirao, openfootball, martj42, wikipedia) use the name as the key; spelling variants of one person are NOT
  merged (`n_variants_player_name` / `n_variants_team` count variants seen inside a group;
  `data/qa_checks.csv` column `possible_split_spelling_rows` is a rough estimate).
- Own-goal convention (all sources): the scorer belongs to the opposite side from the credited side, so an own goal is
  stored on the scorer's row in `own_goals` and counts toward the OTHER team's score in the goal check.
- Date conventions: fotmob = UTC date of kickoff; fox = local `date`; futbol24 = date part of its +00:00 time;
  pl_sdp = local kickoff date. A late kickoff can fall on the next UTC day (2 Brazilian Serie A matches dated 2026-01-01).
- Matches with no date are excluded and counted (`data/exclusions_by_source.csv`).
- Files over 3 MB are gz, over ~34 MB would be split in parts; all files here are under 2.7 MB.

## Tables (data/)
| table | rows | bytes | what |
|---|---|---|---|
| fotmob_player_year.csv.gz | 23,138 | 1,859,681 | 89 cols, 72 stats incl. xG family; 2025-02-22..2026-12-09 |
| fox_soccer_player_year.csv | 10,588 | 2,669,969 | line-ups + event text; no minutes |
| futbol24_player_year.csv.gz | 22,338 | 443,193 | line-ups + events; only recent matches per league-season |
| pl_sdp_player_year.csv | 5,441 | 1,390,154 | Premier League 2021-22..2026-27; no minutes or shot stats in feed |
| statsbomb_player_year.csv | 2,120 | 849,675 | StatsBomb r2: WC 2022, Euro 2020/2024, Copa America 2024, MLS 2023 (35 stat cols) |
| statsbomb_r1_player_year.csv | 1,538 | 311,017 | round-one StatsBomb: Leverkusen 2023-24 Bundesliga, PSG Ligue 1 2021-22/2022-23 matches only |
| m11_player_year.csv.gz | 10,330 | 228,956 | 11v11: Premier League, CL, Europa League, WC, Euro, Copa America (no Championship players) |
| skillcorner_player_year.csv | 369 | 69,183 | A-League 2024-25, 20 matches |
| brasileirao_player_year.csv | 2,362 | 418,289 | Serie A Brazil 2021-24, goals and cards only |
| openfootball_player_year.csv | 2,084 | 468,353 | EPL, Bundesliga, La Liga, Serie A, Ligue 1 2025-26, scorers only |
| martj42_player_year.csv | 5,268 | 1,213,147 | internationals 2021-26, scorers only (source lists scorers for only some matches) |
| wikipedia_player_year.csv | 1,874 | 296,413 | Champions League 2021-22..2026-27, play-offs, A-League finals; goals only |

Common leading columns: source, competition, season_label, calendar_year, team, (team_id), player_name, source_player_id.
Provenance trailing columns: first_match_date, last_match_date, matches_in_group, n_variants_*, source_tables,
retrieved_at_min/max (where the source has a retrieval time).

Other files: `coverage_by_competition_year.csv` (rows, distinct players, matches per source x competition x year),
`goal_check_by_competition_year.csv`, `source_summary.csv`, `exclusions_by_source.csv`, `output_files.csv`,
`competition_year_player_coverage_summary.csv`, `competitions_without_player_data.csv` (competitions present only as
team-level tables, e.g. xgabora, so no per-player rows), `verify_summary.csv`, `qa_checks.csv`,
`checks/<source>_goal_mismatches_by_match.csv` (every mismatching match), `_parts/` (per-source intermediate files).

## Goal check (player goals + opposing own goals vs team scores)
Match level / competition-year level, as recorded (no mismatch hidden):
- fotmob 6862/6863 matches, 37/38 comp-years (miss: Copa Libertadores 2025 match 4756717, awarded 0-3, no events)
- futbol24 3047/3048, 45/46 (miss: 3312719, walkover 0-3 w.o.)
- pl_sdp 2027/2040 (99.36%), 9/11 (13 matches in 2024-25 with one more goal event than the score; 10 of them have a goal event with missing period)
- statsbomb r2 204/204; statsbomb r1 92/92; skillcorner 20/20
- brasileirao 1520/1520; openfootball 1749/1751, 9/10; wikipedia 863/890 (96.97%), 20/22 (27 mismatches; 119 boxes without date excluded, 37 after cutoff)
- 11v11 2517/2770 (90.9%), 16/39 comp-years: Premier League near complete, but CL and Europa League pages list only some goals (mostly English clubs), so most of those matches mismatch; WC/Euro/Copa all equal
- fox 1867/2476 (75.4%) overall; 1832/1835 among matches that have event text (misses 891191, 631893, 647359); 641 matches (2025-26) have line-ups without event text and 65 games have no line-up rows, so event columns are blank there (`matches_with_event_text` shows coverage)
- martj42 3148/6361 overall; 3148/3148 among matches with scorers listed or 0-0

## Hand check
`scripts/verify.py` recomputes rows independently from the raw match-level tables (plain csv/dict code, not the build code).
Two samples per table: 20 random rows (seed 20261212) and 20 "busy" rows (top quartile by non-zero stat columns, seed 7).
Result: 20/20 equal in both samples for all 12 tables (logs/verify_*; data/verify_summary.csv).

## QA (`scripts/qa.py`, data/qa_checks.csv)
All tables: dates inside the window, calendar_year equals the year of first and last match date, no duplicate keys,
no banned column names, no all-blank stat rows, all files under 36 MB.

## Exclusions (data/exclusions_by_source.csv)
wikipedia 119 boxes without date, 37 after cutoff; 11v11 124 unplayed fixtures after cutoff (to 2027-01-27);
martj42 43,731 matches before 2021 (history); futbol24 2 postponed; fox 1 non-final game (912648).

## Known limitations and discrepancies
- Name-only sources can split one person across spellings; futbol24 attaches long event names to abbreviated line-up names
  by a strict ladder (437 event credits left unattached get their own rows, `match_rows_from_events_only`; 21 duplicate line-up names).
- StatsBomb round-one `shots_on_target` used ON_TARGET = {Goal, Saved, Saved To Post} while the raw outcome is spelled "Saved to Post"
  (the r2 build matches case-correctly; r1 table is shown as recorded and not re-checked against raw JSON). r1 `red_cards` includes Second Yellow.
- FotMob: keeper rows have blank goals/assists; 641 card events have no player-stats row (28,601 of 29,242 matched); coverage starts 2025-02.
- Fox lacks minutes. 11v11 `appearances` is blank for event-only names. Brazilian, openfootball, martj42, wikipedia tables are goals/cards only.
- FotMob top-scorer sections (season-to-date), xgabora, worldfootballr results, wiki results and reports tables were not used (team-level or running totals).
- Leagues with no per-player data for part of the window: La Liga and Serie A 2021-24, Bundesliga 2021-22 (other years fragments), Ligue 1 (futbol24 about 50 matches per season, PSG matches only), Championship/Eredivisie/Primeira 2021, A-League 2021-23,
  and all lower tiers / other national leagues (see competitions_without_player_data.csv).

## Rebuild (about 2 minutes; run from scripts/ with python3 -I)
    cd scripts && ./build_all.sh                     # all builds, combine.py, verify.py
    python3 -I build_fotmob.py        # fotmob_player_year
    python3 -I build_fox.py           # fox_soccer_player_year
    python3 -I build_futbol24.py      # futbol24_player_year
    python3 -I build_pl_sdp.py        # pl_sdp_player_year
    python3 -I build_statsbomb.py     # statsbomb_player_year, statsbomb_r1_player_year
    python3 -I build_11v11.py         # m11_player_year
    python3 -I build_small.py         # skillcorner, brasileirao, openfootball, martj42, wikipedia
    python3 -I combine.py             # coverage / goal-check / summary tables
    python3 -I verify.py              # hand-check samples
    python3 -I qa.py                  # QA table
