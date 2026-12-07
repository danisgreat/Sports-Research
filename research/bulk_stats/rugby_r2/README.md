# Rugby round 2 (retrieved 6 December 2026; resumed after two container restarts)

Sources: RugbyPass (ALLOWED) season lists + match centres -> data/ (games, team_game_stats, player_game_stats,
scoring_events; line-ups, referee, HT, scoring events, team and player stats). rugbyleagueproject.org (ALLOWED) ->
league/data/ (games, team_game_stats, player_game_stats, scoresheet_events, coaches; team lists, scorers, referee,
crowd, venue). Wikipedia (ALLOWED) -> wiki/data/union_coaches.csv (club head coaches / directors of rugby by season).
All other candidates refused or unreachable: see SOURCES_TRIED.csv. Rugby Championship 2021-25 is in round one; 2026
southern tests were the Nations Championship (round one).

## Union games (RugbyPass), data/games.csv: 3,565 games
| competition | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|---:|---:|
| Champions Cup | 71 | 63 | 63 | 63 | 63 | 12 |
| Challenge Cup | 45 | 51 | 51 | 51 | 51 | 9 |
| Pro D2 | 245 | 245 | 245 | 245 | 245 | 104 |
| Japan League One | - | 100 | 100 | 114 | 114 | - |
| Major League Rugby | 99 | 109 | 101 | 103 | 95 | 33 |
| Currie Cup | 36 | 40 | 55 | 40 | 27 | 23 |
| NPC | 69 | 77 | 77 | 77 | 77 | 77 |
(Season code year = start year of the season label; 2026 = 2026 or 2026/27 as listed, to 5 December.)
Tables: 136,619 player rows, 7,130 team rows, 145,514 scoring events.

## League (RLP), league/data/games.csv: 3,329 games
Championship 159/194/194/187/161/253, Queensland Cup 142/142/159/159/159/159, NSW Cup 110/138/162/162/162/160,
Challenge Cup 27/62/80/63/68/67 (2021..2026). 108,340 player rows, 6,658 team rows, 32,230 scoresheet events, 6,120 coach rows.

## Gaps
- Super League and international player stats (runs, metres, tackles): superleague.co.uk, rugby-league.com, others
  RULES_UNKNOWN/unreachable. RLP gives line-ups and scoring only; team stats limited to penalties/scrums where listed.
- Japan League One 2021 (Top League) and 2026 not on RugbyPass list; coaches only where Wikipedia has a coach column
  (not Top 14, Pro D2, Currie Cup, NPC, Super Rugby 2021-25).
- Pro D2 / Currie Cup / NPC team stats depth varies by game (see has_team_stats in games.csv).
