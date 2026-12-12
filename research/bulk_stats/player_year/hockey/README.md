# Ice hockey: player x competition x calendar-year x team tables

Window: calendar years 2021 to 2026-12-09. Built offline from `bulk_stats/ice_hockey_r2/data` (NHL mirror, CHL, SHL, DEL), `bulk_stats/ice_hockey` (Liiga) and `bulk_stats/fox_r2/data/nhl`. The `QUARANTINE_blocked_path` folder was not used. Nothing existing was modified.
One output table per source; players matched only inside one source. Skaters and goalies are separate tables.

## Row key
`competition x stage x season_label x calendar_year x team x source_player_id` (SHL has no id: team + printed name). `stage` is an addition to the brief's key (regular season / playoffs / playout / qualifications; CHL group_or_regular / knockout). Sum stages for a player-team-year total. Season label is the source's. Calendar year = game date in the source (NHL box local date, CHL UTC start date). Blank = not recorded by the source. Rates, percentages, xG, ratings never summed; no odds / salary / fantasy columns.

## Tables (data/; `.csv.gz` over 3 MB)
| table | rows | notes |
|---|---|---|
| nhl_mirror_skaters / goalies_by_year | 11,442 / 1,384 | `workaround` (sportsdataverse mirror of the NHL API) |
| fox_nhl_skaters / goalies_by_year | 3,660 / 322 | Fox box pages, 2025-26 (partial: 696 of 704 listed regular-season games) and 2026-27 |
| liiga_skaters / goalies_by_year | 6,259 / 755 | liiga.fi |
| chl_skaters / goalies_by_year | 6,678 / 731 | Champions Hockey League (chl.hockey) |
| del_skaters / goalies_by_year | 322 / 43 | del.org, only 169 Hauptrunde 2026-27 games (to 2026-12-08) |
| shl_skaters / goalies_by_year | 6,853 / 816 | swehockey: NO box score; counts of event rows plus line-up appearances (`basis`) |

Also `build_log_<source>.json`, `coverage_by_competition_year.csv` (130 rows), `check_goals_vs_scores_hockey.csv`, `check_random_rows_hockey.csv`, `verify_log_hockey.txt`.

## Flags
* Liiga games.csv has 10 duplicated game keys (2024-25 games 51139-51143, 51169-51174: playoffs vs qualifications / playout labels). De-duplicated on (season, game_id) before summing, preferring the copy whose tournament matches the series (698 duplicate player rows removed). Liiga game_id is unique only within a season.
* Liiga goalie data gap: goalie `goals_allowed` / `shots_against` are stored as 0 (not blank) where unrecorded: none at all for 2021-22 and 2022-23, 2022-23 has no goalie TOI, 2023-24 onward only part of the goalie rows. The columns `games_toi_gt0` / `games_shots_against_gt0` show how many games carry a real value. Skater corsi is 0 for 2021-22; `shots` blank for part of the rows.
* SHL: SHL goals / assists / penalties are counts of event rows; line-up appearances are counted separately (`games_in_lineup`); 249 event-only players (not on the line-up page) have `games_in_lineup=0`; "Team penalty" rows excluded; goalie goals / assists / PIM come from the events.
* Goalie goals against excludes empty-net and shootout goals, so it is often below the opponent score (never above).
* Shootout winner goals are in final scores but not in player stats (NHL, Liiga flag shootouts; other sources show the "+1 to winner" pattern).
* DEL has one skater row without a player id (keyed by name + team). CHL: 8 exact duplicate player rows removed; 2 forfeits recorded 3-0 have no player rows.
* Fox TA / GA columns are kept as labelled (`ta_as_labelled`, `ga_as_labelled`); the page does not define them.

## Leagues with NO per-player data
AHL, Czech Extraliga, HockeyAllsvenskan, ICE Hockey League, KHL, NCAA D1, NL (Swiss). The Wikipedia game list `ice_hockey_r2/data/games.csv` has scores and goal-event surnames only. In it 25 Czech and 6 NL games are undated and 5 CHL games are dated after the cutoff (counted in the coverage table, excluded).

## Checks
1. Goals vs final scores, per team-game (`check_goals_vs_scores_hockey.csv`): NHL mirror 14,461 / 14,982 exact (96.5%; 13,948 / 13,956 = 99.94% excluding 1,026 shootout games); Fox NHL 3,741 / 3,902 (95.9%, all 161 differences are the +1-to-winner pattern); Liiga 5,341 / 5,646 (94.6%; 98.7% excluding shootouts; 58 differences not explained by it); CHL 1,278 / 1,282 (99.7%); DEL 337 / 338 (99.7%); SHL 4,456 / 4,456 (100%, goals plus shootout winning shots). Output tables sum to the raw player goals in 77 / 77 competition-years. Goalie GA = opponent score: NHL 11,949 / 14,982, Liiga 2,717 / 5,646 (data gap above).
2. Hand check, 20 random rows per source from the game-level rows: 20 / 20 for NHL, Fox, Liiga, CHL, DEL, SHL.
3. Coverage table (130 rows).

## Rebuild
```
cd player_year/hockey
python3 -I scripts/build_hockey.py              # or name sources: nhl fox liiga chl del shl
python3 -I scripts/verify_hockey.py 1 2 3
```
