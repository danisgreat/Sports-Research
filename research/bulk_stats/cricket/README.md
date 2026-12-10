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
