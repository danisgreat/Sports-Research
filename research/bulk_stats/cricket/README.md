# Cricket: every Cricsheet match from 1 January 2021 to 8 December 2026

Source: [Cricsheet](https://cricsheet.org) (access check ALLOWED; free, no login; data under the Open Data Commons Attribution
Licence, so credit Cricsheet when publishing). Downloaded 6 December 2026 and refreshed 9 and 10 December 2026 (the 10 Dec download is byte-identical to the 9 Dec archive, so Cricsheet has nothing newer; tables rebuilt from `raw/refresh_20261209/all_json_20261209.zip`): `all_json.zip` (every match ball by ball, 150.7 MB), `register/people.csv` and `register/names.csv`. Hashes are in RECEIPTS.csv. `build.py` rebuilds every table
from the archive.

13,263 matches from 2021 on (Tests 251, ODIs 1,119, T20s/T20Is 9,459, first-class domestic 1,195, one-day domestic 1,239):
internationals (men's and women's) and the main domestic leagues: County Championship, Vitality Blast, IPL, Syed Mushtaq
Ali, One-Day Cup, BBL, WBBL, PSL, BPL, The Hundred, CPL, Super Smash, Sheffield Shield, ILT20, SA20, Marsh Cup and others.
The latest match is dated 8 December 2026. `python3 build.py <zip> <register dir>` rebuilds the tables. Coverage by competition and season: COVERAGE_TARGETS.csv. en.wikipedia.org is a stopped host (coordinator, 10 Dec 2026): saved Wikipedia pages in wiki_check/ are kept, no new requests.

| table | rows | what |
|---|---|---|
| data/matches.csv | 13,263 | date, format, competition, stage, venue (+id), teams, toss, result, margin, method (DLS), player of the match |
| data/innings.csv | 28,690 | runs, wickets, legal balls, overs, extras by kind, declared, super over, target |
| data/player_match_batting.csv | 244,649 | position, runs, balls, 4s, 6s, how out, bowler, fielders |
| data/player_match_bowling.csv | 170,755 | balls, overs, runs, wickets, wides, no-balls, dots, boundaries conceded, maidens |
| data/player_match_fielding.csv | 105,825 | catches, stumpings, run-outs |
| data/match_players.csv | 292,599 | each team's XI with Cricsheet person id |
| data/officials.csv | 51,440 | umpires, TV umpire, match referee, reserve umpire |
| data/deliveries.csv.gz | ball by ball | batter, bowler, non-striker, runs, extras, wicket, fielders |
| data/people.csv | 19,033 | Cricsheet person register with cross-references (ESPNcricinfo, CricketArchive, Cricbuzz ids, etc.) |
| data/people_name_variants.csv | 7,559 | alternative names per person |

Checks: in every innings, batting runs plus extras equal the total, and bowlers' runs conceded equal the total less byes,
leg-byes and penalties (100%). Against the repository's own `research/bulk_history/cricket/v24.15/INNINGS.csv` (16,897
shared innings), runs and legal balls agree in 100% and wickets in 99.96% (7 innings, where retirements are counted
differently).

Not covered: coaching staff (Cricsheet does not record them; no free permitted source found); player biographical detail
beyond the register (dates of birth, batting/bowling style: the register links to ESPNcricinfo ids, but espncricinfo was not
checked here); matches Cricsheet does not hold (some associate and lower domestic matches).


## Extra fields (12 Dec 2026)
Walked every JSON file in `raw/refresh_20261209/all_json_20261209.zip` (13,263 matches from 2021, 28,737 innings, 5,833,365 deliveries; full key-path census, not a sample) and added the fields the archive states that earlier builds did not table. Extraction only: values as recorded, nothing computed. Existing columns and tables are unchanged (checked cell by cell against `data_prev_extra_1212/`, which holds the pre-change copy of every table and the old build.py). Raw folders: `raw/all_json.zip` (6 Dec), `raw/refresh_20261209/` (used by the build) and `raw/refresh_20261210/` (HTML only) are all on disk. Cutoff: latest match date in the data is 2026-12-08.

New columns at the end of existing tables
- `matches.csv` (13,263 rows): `match_type_number` (Cricsheet running number of the match within its type), `event_group` (County Championship group), `toss_uncontested`, `supersubs_json` (BBL super-sub per team), `missing_data_json` (the archive's own "missing" notes, e.g. umpires, player_of_match, powerplays), `all_dates` (every playing date, `;`-joined; start/end dates were already there), `data_version`, `data_created`, `data_revision` (the file's `meta` block).
- `innings.csv` (28,737 rows): `penalty_runs_pre`, `penalty_runs_post` (penalty runs awarded before/after the innings; they are NOT part of the ball-by-ball `runs`, which keeps its earlier meaning), and `source_member`, `archive_sha256` (provenance, as in matches.csv).

New tables (every row carries `source_member` + `archive_sha256`; key = match_id, innings, over, ball where relevant, same keys as deliveries.csv.gz)
| table | rows | what |
|---|---|---|
| data/innings_powerplays.csv.gz | 30,126 | stated powerplays per innings: type (mandatory / batting), from and to over.ball as recorded |
| data/innings_absent_hurt.csv | 183 | players listed as absent hurt in an innings |
| data/innings_miscounted_overs.csv | 285 | overs the archive flags as miscounted (balls as recorded, umpire) |
| data/delivery_reviews.csv | 11,459 | DRS reviews: reviewing team, umpire, batter, type (wicket or blank), decision (struck down 8,364 / upheld 3,095), umpire's call |
| data/delivery_replacements.csv | 2,121 | replacements on a ball: match-level (impact player, concussion, injury substitute, super-sub, covid, call-up, ...) and role-level (batter/bowler replaced, incl. bowlers excluded for no-ball / short-pitch rules) with in/out players and ids |
| data/delivery_flags.csv | 2,470 | balls with `non_boundary` (4 runs that were not a boundary; 623) and balls where a wicket's fielder is a substitute (names, 2,310 fielder entries) |
| data/deliveries_ball_label.csv.gz | 5,833,365 | the archive's own `actual_delivery` label (over.ball) for every ball; 24.4 MB (redundant with the over/ball rule, kept because the archive states it) |

Skipped (and why): `info.registry.people`/`venues` (already used for ids); `deliveries[].over` (3,068 copies of the enclosing over number, identical in all cases); one-off key `wickets[].playeer_out` (a typo'd duplicate of `player_out` with a foreign id block, 1 delivery); `info.players` (already in match_players). No odds, prices, fantasy or poll keys exist in the archive (checked every key path).

Checks (cricket/scripts/verify_extra_1212.py, log `cricket/data_verify_extra_1212.log`)
- Every new table equals an independent re-read of the archive: IDENTICAL for all six sparse tables; ball-label table: all 5,833,365 keys and labels equal the archive (sequence hash) and the keys equal deliveries.csv.gz row for row.
- matches.csv / innings.csv new columns: 0 mismatches against the archive in all 13,263 / 28,737 rows. `all_dates` first/last equal start_date/end_date in every row; every supersub team is one of the match teams.
- Stated `actual_delivery` equals over + legal-ball number (+1 for wides/no-balls) in all 5,833,365 balls. Every review's batter is the striker or non-striker on that ball (0 exceptions). No powerplay has `to` before `from`.
- 20 random records per table re-read from the raw JSON and compared: 20/20 for each of the 9 tables/blocks.
- Reported as recorded: the 17 innings with `penalty_runs` have 0 penalty extras in the ball-by-ball (so innings.runs excludes them).

Rebuild: `cd cricket && python3 -I build.py raw/refresh_20261209/all_json_20261209.zip raw/refresh_20261209` (about 3.5 min); verify: `python3 -I scripts/verify_extra_1212.py raw/refresh_20261209/all_json_20261209.zip` (about 2 min). deliveries.csv.gz is 32.6 MB (under the 40 MB cap).

## Gap fill (12 Dec 2026)
Details: `GAPS_1212.md`. New files only, nothing existing changed.
- `data_gap_1212/delta_20261212/data/*`: matches.csv-compatible tables for the 9 Cricsheet matches (dated <= 2026-12-09) that appeared in the 12 Dec 2026 archive and are not in `data/` (match ids 1552539-41, 1557466, 1561108-09, 1564608, 1564828, 1565449). 11 newer matches (10-11 Dec) are excluded by the cutoff. Player-level per-match rows: `player_match_batting/bowling/fielding.csv`, `match_players.csv` (keys match_id, innings, team, player_id). Verified: 22 innings totals, bowler runs, 20/20 random batting rows against raw JSON.
- `data_gap_1212/cricsheet_stated_coverage.csv`, `cricsheet_missing_matches.csv` (matches Cricsheet knows it lacks: 598 in 2021..2026-12-09, of them 471 Syed Mushtaq Ali Trophy), `cricsheet_withheld_by_year.csv` (388 Afghanistan matches withheld by Cricsheet), `cricsheet_register_people_20261212.csv`, `cricsheet_register_names_20261212.csv`.
- Not available from any permitted source: Ranji / Vijay Hazare / Duleep / other domestic scorecards, birthdate and batting style (cricketarchive, cricbuzz BLOCKED; espncricinfo RULES_UNKNOWN; cricmetric challenge page, host stopped).
