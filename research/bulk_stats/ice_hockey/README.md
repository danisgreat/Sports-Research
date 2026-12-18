# Ice hockey bulk stats: Liiga (Finland) 2021-22 to 2026-27 (to 5 Dec 2026)

## Summary
- **NHL: NOT covered. Zero requests were made.** For every NHL path type (/v1/schedule, /v1/score, /v1/gamecenter/{id}/boxscore,
  right-rail and landing, /v1/standings, /v1/standings-season, /v1/roster, /v1/roster-season, and api.nhle.com/stats/rest), the
  access check on 6 Dec 2026 gave claude_agent ALLOWED but **script BLOCKED** (status BLOCKED_FOR_AI). robots.txt names
  ClaudeBot, Claude-Web, anthropic-ai and GPTBot, and the content signal is `search=yes,ai-train=no,use=reference`. This
  repository judges scripted bulk downloads by the `script` column (SRC-ALT-v3 / BULK-v1), so the NHL API is refused for scripted
  use. No request ever went to any nhle.com host, and RECEIPTS.csv has no nhle.com rows. www.nhl.com scored ALLOWED, but it serves
  the same data as the refused API, so it was not used as a workaround.
- **Liiga: covered** through the public JSON API at liiga.fi/api/v2. Every reader (claude_agent, chatgpt_browsing and script) was
  ALLOWED for every path type used: `games?tournament=…&season=…`, `games/{season}/{id}`, `games/stats/{season}/{id}` and
  `standings/?season=…`. The pages /fi and /fi/kayttoehdot were checked too (ALLOWED).
- Requests: 5,678 to liiga.fi, all HTTP 200, from 2026-12-06T01:12:34Z to 04:20:13Z. One connection, a gap of at least 1.2 s,
  generic UA. The run was paused 02:50–02:52Z on a coordinator stop meant for the NHL host only, then resumed once cleared. There
  was one TCP connection reset (no HTTP error), after which the script was restarted and resumed from RECEIPTS.csv. No 403 or 429.
- Size: raw about 47 MB (gzip), data about 49 MB.

## Season and scope notes
- The API's `season` parameter is the year the season ends (2026 = 2025-26). Tournaments: `runkosarja` (regular season), `playoffs`,
  and in 2024-25 only `playout` and `qualifications` (5 games each: relegation and qualification series).
- 2026-27 holds games that ended with a Finnish local date on or before 2026-12-05. Its standings are the table as retrieved on
  6 Dec 2026, not a final table.
- 2021-22 regular season: the game list itself holds 448 games, not 450.

## Tables (data/)
Every row carries competition, season, season_param, the source game_id or player_id, and source_url.
- games.csv: date (Helsinki), start in UTC and local time with offset, arena and city, home/away team id and name, final score,
  finished_type and decision (REG/OT/SO, mapped from the API's finishedType), period list and per-period score, game_time_s,
  spectators (attendance), game_week.
  - `period_entries` counts the period list as given. In playoffs this includes empty placeholder periods (up to 33), so use
    `decision` and `game_time_s` instead.
- team_game_stats.csv: goals, goals against, shots on goal, PIM, faceoff wins (own and opponent), 2/5/10/20-minute penalties,
  power-play and short-handed chances and goals, blocked shots (summed over players), expected goals, timeout time, distance,
  shots by period. Values are summed over the API's per-period team rows.
- player_game_stats.csv: one row per player listed for the team, skaters and goalies.
  - Fields: goals, assists, points, +/-, plus, minus, shots, PIM, TOI (s), PP and SH goals, PP and PK assists, empty-net goals,
    blocked shots, faceoffs total and won, Corsi for and against, zone starts, game-winning goal, skating distance, passes, xG.
  - Goalies (`goalie_stats=True`): saves, goals_allowed, shots_against, xG against. `save_pct_derived` = saves / shots_against.
    Per-game TOI comes from the period rows. There is no explicit starter flag or decision field in the API.
  - `has_stats=False` rows (48,286) are players in the team's squad list who have no stat row for that game. The API does not label
    them as scratches, so they are not called scratches here. The `squad_injured`, `squad_suspended` and `squad_removed` flags are
    copied as given.
- rosters.csv: per team per season, one row per player in any game squad list. Fields: player id, name, role (position),
  handedness, date of birth, height (cm), weight (kg), country and place of birth, nationality (bio from the latest game), and the
  first and last game date and number of games in the squad list.
- standings.csv: per season, the API's tables. `season` is the regular-season table; `playoffs`, `playout` and `qualifications` are
  stat tables for those phases. The preseason table (valmistavat_ottelut) is excluded. Column names are kept as the API gives them.
- Extra tables: goal_events.csv (scorer, assist ids, period, time, score after the goal, goal types, plus/minus jersey numbers),
  shootout_events.csv, officials.csv (referees and linesmen per game).
- Dropped by field name, as the rules require: `line` (the player's line number) and `playoffsLines`, which match the betting-name
  filter, plus logo, picture, video and sponsor URLs. No odds, prices or predictions appear in the responses.

## Known gaps and quirks
- **Coaches and scratches: not available.** The Liiga game endpoints give no coach or scratch data, and the NHL source was refused.
- Team and player shots are null in the source for 193 games in 2022-23 and 79 in 2024-25 (all regular season). Faceoffs are null
  for all of 2021-22 and for 75 games in 2024-25.
- Sum of player goals vs team goals: they differ for 303 of 5,646 team-games.
  - 235 are shootout games, where the team total counts the deciding shootout goal.
  - 68 are REG/OT games where the source's goal events and player rows hold a goal that the period scores and final score do not
    (example: 2021-22 playoffs game 50001). The final score is taken from the game record.

## Other leagues: not covered
- AHL: the hockeytech feed and theahl.com are refused (known). SHL: shl.se refused (known). Eliteprospects: refused (known).
- KHL (www.khl.ru), DEL (www.penny-del.org), NL (www.nationalleague.ch): RULES_UNKNOWN on 6 Dec 2026, so treated as refused.

## Licence and terms
- robots.txt allows every agent on the paths used, and no Content-Signal is declared for liiga.fi.
- https://liiga.fi/fi/kayttoehdot (ALLOWED) returned only a JavaScript app shell. The terms text loads from a CMS on another host and
  was not read, so **Liiga's terms on data reuse are unknown**. Check them before any redistribution.

## Files
scripts/fetch.py (polite fetcher with receipts), scripts/download_liiga.py (resumable), scripts/build_liiga.py (raw to CSV,
offline), scripts/coverage.py, RECEIPTS.csv, download.log, raw/*.gz.

## Coverage (competition × season × tournament or table → rows, first and last date)
| competition | season | tournament | table | rows | first date | last date |
|---|---|---|---|---|---|---|
| Liiga | 2021-22 | playoffs | games | 48 | 2022-03-24 | 2022-04-28 |
| Liiga | 2021-22 | runkosarja | games | 448 | 2021-09-09 | 2022-03-22 |
| Liiga | 2022-23 | playoffs | games | 45 | 2023-03-13 | 2023-04-27 |
| Liiga | 2022-23 | runkosarja | games | 450 | 2022-09-13 | 2023-03-11 |
| Liiga | 2023-24 | playoffs | games | 45 | 2024-03-15 | 2024-04-28 |
| Liiga | 2023-24 | runkosarja | games | 450 | 2023-09-12 | 2024-03-12 |
| Liiga | 2024-25 | playoffs | games | 65 | 2025-03-18 | 2025-05-03 |
| Liiga | 2024-25 | playout | games | 5 | 2025-03-21 | 2025-03-29 |
| Liiga | 2024-25 | qualifications | games | 5 | 2025-04-08 | 2025-04-17 |
| Liiga | 2024-25 | runkosarja | games | 480 | 2024-09-10 | 2025-03-15 |
| Liiga | 2025-26 | playoffs | games | 60 | 2026-03-20 | 2026-05-13 |
| Liiga | 2025-26 | runkosarja | games | 480 | 2025-09-09 | 2026-03-17 |
| Liiga | 2026-27 | runkosarja | games | 242 | 2026-09-01 | 2026-12-05 |
| Liiga | 2021-22 | playoffs | goal_events | 216 | 2022-03-24 | 2022-04-28 |
| Liiga | 2021-22 | runkosarja | goal_events | 2431 | 2021-09-09 | 2022-03-22 |
| Liiga | 2022-23 | playoffs | goal_events | 225 | 2023-03-13 | 2023-04-27 |
| Liiga | 2022-23 | runkosarja | goal_events | 2409 | 2022-09-13 | 2023-03-11 |
| Liiga | 2023-24 | playoffs | goal_events | 231 | 2024-03-15 | 2024-04-28 |
| Liiga | 2023-24 | runkosarja | goal_events | 2538 | 2023-09-12 | 2024-03-12 |
| Liiga | 2024-25 | playoffs | goal_events | 333 | 2025-03-18 | 2025-05-03 |
| Liiga | 2024-25 | playout | goal_events | 29 | 2025-03-21 | 2025-03-29 |
| Liiga | 2024-25 | qualifications | goal_events | 26 | 2025-04-08 | 2025-04-17 |
| Liiga | 2024-25 | runkosarja | goal_events | 2864 | 2024-09-10 | 2025-03-15 |
| Liiga | 2025-26 | playoffs | goal_events | 301 | 2026-03-20 | 2026-05-13 |
| Liiga | 2025-26 | runkosarja | goal_events | 2809 | 2025-09-09 | 2026-03-17 |
| Liiga | 2026-27 | runkosarja | goal_events | 1334 | 2026-09-01 | 2026-12-05 |
| Liiga | 2021-22 | runkosarja | officials | 1788 | 2021-09-09 | 2022-03-22 |
| Liiga | 2022-23 | playoffs | officials | 180 | 2023-03-13 | 2023-04-27 |
| Liiga | 2022-23 | runkosarja | officials | 1800 | 2022-09-13 | 2023-03-11 |
| Liiga | 2023-24 | playoffs | officials | 180 | 2024-03-15 | 2024-04-28 |
| Liiga | 2023-24 | runkosarja | officials | 1800 | 2023-09-12 | 2024-03-12 |
| Liiga | 2024-25 | playoffs | officials | 220 | 2025-03-18 | 2025-05-03 |
| Liiga | 2024-25 | runkosarja | officials | 1920 | 2024-09-10 | 2025-03-15 |
| Liiga | 2025-26 | playoffs | officials | 240 | 2026-03-20 | 2026-05-13 |
| Liiga | 2025-26 | runkosarja | officials | 1920 | 2025-09-09 | 2026-03-17 |
| Liiga | 2026-27 | runkosarja | officials | 968 | 2026-09-01 | 2026-12-05 |
| Liiga | 2021-22 | playoffs | player_game_stats | 2964 | 2022-03-24 | 2022-04-28 |
| Liiga | 2021-22 | runkosarja | player_game_stats | 24501 | 2021-09-09 | 2022-03-22 |
| Liiga | 2022-23 | playoffs | player_game_stats | 2683 | 2023-03-13 | 2023-04-27 |
| Liiga | 2022-23 | runkosarja | player_game_stats | 24577 | 2022-09-13 | 2023-03-11 |
| Liiga | 2023-24 | playoffs | player_game_stats | 2935 | 2024-03-15 | 2024-04-28 |
| Liiga | 2023-24 | runkosarja | player_game_stats | 26819 | 2023-09-12 | 2024-03-12 |
| Liiga | 2024-25 | playoffs | player_game_stats | 3807 | 2025-03-18 | 2025-05-03 |
| Liiga | 2024-25 | playout | player_game_stats | 365 | 2025-03-21 | 2025-03-29 |
| Liiga | 2024-25 | qualifications | player_game_stats | 333 | 2025-04-08 | 2025-04-17 |
| Liiga | 2024-25 | runkosarja | player_game_stats | 29349 | 2024-09-10 | 2025-03-15 |
| Liiga | 2025-26 | playoffs | player_game_stats | 3855 | 2026-03-20 | 2026-05-13 |
| Liiga | 2025-26 | runkosarja | player_game_stats | 30394 | 2025-09-09 | 2026-03-17 |
| Liiga | 2026-27 | runkosarja | player_game_stats | 14454 | 2026-09-01 | 2026-12-05 |
| Liiga | 2021-22 | - | rosters | 622 | 2021-09-09 | 2022-04-28 |
| Liiga | 2022-23 | - | rosters | 566 | 2022-09-13 | 2023-04-27 |
| Liiga | 2023-24 | - | rosters | 583 | 2023-09-12 | 2024-04-28 |
| Liiga | 2024-25 | - | rosters | 673 | 2024-09-10 | 2025-05-03 |
| Liiga | 2025-26 | - | rosters | 626 | 2025-09-09 | 2026-05-13 |
| Liiga | 2026-27 | - | rosters | 571 | 2026-09-01 | 2026-12-05 |
| Liiga | 2021-22 | runkosarja | shootout_events | 297 | 2021-09-10 | 2022-03-19 |
| Liiga | 2022-23 | runkosarja | shootout_events | 293 | 2022-09-16 | 2023-03-08 |
| Liiga | 2023-24 | runkosarja | shootout_events | 332 | 2023-09-13 | 2024-03-12 |
| Liiga | 2024-25 | runkosarja | shootout_events | 427 | 2024-09-10 | 2025-03-14 |
| Liiga | 2025-26 | runkosarja | shootout_events | 267 | 2025-09-09 | 2026-03-13 |
| Liiga | 2026-27 | runkosarja | shootout_events | 124 | 2026-09-01 | 2026-12-04 |
| Liiga | 2021-22 | playoffs | standings | 10 |  |  |
| Liiga | 2021-22 | season | standings | 15 |  |  |
| Liiga | 2022-23 | playoffs | standings | 10 |  |  |
| Liiga | 2022-23 | season | standings | 15 |  |  |
| Liiga | 2023-24 | playoffs | standings | 10 |  |  |
| Liiga | 2023-24 | season | standings | 15 |  |  |
| Liiga | 2024-25 | playoffs | standings | 12 |  |  |
| Liiga | 2024-25 | playout | standings | 2 |  |  |
| Liiga | 2024-25 | qualifications | standings | 2 |  |  |
| Liiga | 2024-25 | season | standings | 16 |  |  |
| Liiga | 2025-26 | playoffs | standings | 12 |  |  |
| Liiga | 2025-26 | season | standings | 16 |  |  |
| Liiga | 2026-27 | season | standings | 17 |  |  |
| Liiga | 2021-22 | playoffs | team_game_stats | 96 | 2022-03-24 | 2022-04-28 |
| Liiga | 2021-22 | runkosarja | team_game_stats | 896 | 2021-09-09 | 2022-03-22 |
| Liiga | 2022-23 | playoffs | team_game_stats | 90 | 2023-03-13 | 2023-04-27 |
| Liiga | 2022-23 | runkosarja | team_game_stats | 900 | 2022-09-13 | 2023-03-11 |
| Liiga | 2023-24 | playoffs | team_game_stats | 90 | 2024-03-15 | 2024-04-28 |
| Liiga | 2023-24 | runkosarja | team_game_stats | 900 | 2023-09-12 | 2024-03-12 |
| Liiga | 2024-25 | playoffs | team_game_stats | 130 | 2025-03-18 | 2025-05-03 |
| Liiga | 2024-25 | playout | team_game_stats | 10 | 2025-03-21 | 2025-03-29 |
| Liiga | 2024-25 | qualifications | team_game_stats | 10 | 2025-04-08 | 2025-04-17 |
| Liiga | 2024-25 | runkosarja | team_game_stats | 960 | 2024-09-10 | 2025-03-15 |
| Liiga | 2025-26 | playoffs | team_game_stats | 120 | 2026-03-20 | 2026-05-13 |
| Liiga | 2025-26 | runkosarja | team_game_stats | 960 | 2025-09-09 | 2026-03-17 |
| Liiga | 2026-27 | runkosarja | team_game_stats | 484 | 2026-09-01 | 2026-12-05 |


## Extra fields (12 Dec 2026)
Liiga (liiga.fi API JSON in raw/): existing tables untouched; backup of data/ in `data_prev_extra_1212/` (excluded from git). New side tables from `python3 -I scripts/build_liiga_extra.py` (~50 s; same game selection as build_liiga.py: 2,833 finished games to 2026-12-09, 2,823 unique season / game_id) and checks from `python3 -I scripts/check_liiga_extra.py`. Keys: competition, season, season_param, tournament, game_id (+ team_id / player_id); source_url and retrieved_at on every row.
| table | rows | content |
|---|---:|---|
| penalty_events | 20,251 | every penalty: period, game / penalty begin and end time (s), fault name / type, minutes, player, served-by, team |
| goalkeeper_events | 4,364 | goalie in / out events: previous / next goalie, empty net, begin / end time |
| goal_event_extra | 15,800 | scorer / assist ids with goals / assists so far in the season as printed |
| game_extra | 2,833 | playoff pair / phase / required wins, rankings, placeholders, stale flag, end time, current period |
| game_periods | 21,809 | per period start / end time and goals home / away |
| game_awards | 17,271 | game awards (id, name, category, points, issuer, player, team) |
| lineup_extra | 167,649 | line, rookie flag, jersey, role code per player |
| team_period_stats | 18,854 | per period team stats exactly as the stats file lists them |
| player_period_stats | 396,644 | per period player stats (11 top-level + 39 period keys, snake-cased with `period_` prefix); FLAG: includes the source's own expected-goals fields (`expected_goals_*`), a model output of the source, kept as printed; drop if not wanted |
| player_game_tracking | 119,189 | top speed, hardest shot |
| puck_control_periods | 8,296 | puck control durations per period |
Skipped: buyTicketsUrl (ticket link), logos / pictures / video URLs, sponsors, extra descriptions.
Checks: game_periods goals = final score 2,833/2,833; sum of penalty_events minutes = team_game_stats.penalty_minutes for 5,316 of 5,666 team-games (the stats file lacks some overtime periods; none of the 350 differences is in a game with 3 or fewer periods); team_period_stats `goals` summed over periods = final score in only 2,162 of 2,833 games (the source's period-level team goals are unreliable, e.g. game 49296 period 1 away goals 0 vs 3; reported as recorded); skater period goals = team period goals 2,332/2,833; 20 random rows per table vs raw JSON 20/20 for all 11 tables.
Pre-existing issues noticed (not changed): `games.csv` has 10 duplicated games (2,833 rows, 2,823 unique: playout / qualification games appear in both `playoffs` and their own list with different `tournament`), my extra tables keep the same key; `player_game_stats` has the builder-derived column `save_pct_derived`; games' `period_entries` is 5 or 33 (padded), not a period count.

## Gap fill (12 Dec 2026)

Liiga items of the gap round; details in `../ice_hockey_r2/GAPS_1212.md` and the "Gap fill (12 Dec 2026)" section of `../ice_hockey_r2/README.md`.
- Goalie goals against / shots against: new table `liiga_goalie_game_logs.csv.gz` (12,899 rows, key (player_id, game_id, tournament_key)) and `liiga_goalie_season.csv` (706 rows), written to `../ice_hockey_r2/data/`. Source liiga.fi `/api/v2/players/info/<id>/games/<season>` (the endpoint the player pages use; original; audit ALLOWED), seasons 2021-26 incl. 2021-22 and 2022-23 which had none. Every game in `games.csv` has goalie rows; goals against = team goals minus empty-net goals (goal type TM) minus shoot-out winner in 2,797 of 2,823 games (16 differ by +1, 10 by -1, kept as published). 20 random rows re-read from raw: 20/20.
- The 10 duplicate games in `data/games.csv` are 2024-25 qualification / playout games listed once under `playoffs` and once under their own tournament, same game id, date, teams, score. Not changed here (existing table): drop the `playoffs` copies to get 2,823 unique games.
- Finnish federation service (tulospalvelu.leijonat.fi) also gives Mestis, Naisten Liiga / Auroraliiga and national-team games (`fin_*` tables in `../ice_hockey_r2/data/`).
