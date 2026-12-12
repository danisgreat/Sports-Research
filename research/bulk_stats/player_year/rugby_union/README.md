# Rugby union: player x competition x calendar year x team (RugbyPass)

Source: RugbyPass match-centre pages (www.rugbypass.com; attribute RugbyPass; match data supplied by Opta/Stats Perform per its llms.txt), from the already-extracted tables in `rugby_union/data/` and `rugby_r2/data/`
(both are RugbyPass; different competitions, no shared game ids, same player-id space). Nothing is merged with any other source. Rugby league (rugby_r2/league) and the Wikipedia tables (coaches, standings, top scorers) are out of scope here.

## Window and dates
Games with kickoff 2021-02-06 to 2026-12-06 (cutoff 2026-12-09). Calendar year = year of `kickoff_utc` (UTC date; a late local kickoff can fall on the next UTC day). Undated games: 0. Games after the cutoff in the tables: 0
(10 games kicked off 10-11 Dec 2026 exist in rugby_r2/raw but were not parsed into the tables). See `data/exclusions.csv`.

## Tables (data/)
| file | rows | what |
|---|---|---|
| rugby_union_player_year.csv.gz | 52,452 (2.8 MB gz, 20.8 MB raw) | one row per player x competition x calendar year x team |
| coverage_by_competition_year.csv | 95 | competition x year: games, games with line-ups / player rows, players |
| competition_seasons_without_full_player_data.csv | 13 | union competition-seasons with status none/partial in COVERAGE_TARGETS.csv (no competition in the downloaded set is NONE; see below) |
| checks_team_vs_players_by_competition_year.csv | | player sums vs team stats / game scores per competition-year |
| hand_check_rows.csv | 20 | random rows recomputed from game-level rows |
| exclusions.csv, build_log.txt, ../verify_log.txt | | |
| _intermediate/player_game.csv.gz | 293,596 | player x game rows with derived minutes (input to the checks) |

Rows by year: 2021 6,274; 2022 8,743; 2023 9,244; 2024 9,763; 2025 9,476; 2026 8,952. 9,020 players; 7,037 games, 293,596 player-game rows.
Competitions (21; rows): Top 14 4,680; United Rugby Championship 4,968; Pro D2 4,821; Challenge Cup 5,683; European Champions Cup 6,287; Premiership 3,327; Super Rugby 2,686; Internationals 4,107; Six Nations 1,113; Rugby Championship 719 (2021-25);
Bunnings NPC 3,123; Currie Cup 2,075; Japan League One 2,519 (2022-26); Major League Rugby 2,460; Pacific Nations Cup 724; Rugby World Cup 650 (2023); Nations Championship 522 (2026); World Rugby Nations Cup 472 (2026); Autumn Nations Series 911 (2024-25);
British & Irish Lions 435 (2021, 2025); Rugby's Greatest Rivalry 170 (2026).

## Columns
Identity: `source`, `source_player_id` (RugbyPass player id), `player_name`, `player_uri`, `competition`, `comp_uri`, `calendar_year`, `seasons` (season labels within the year, `;`-joined; club seasons straddle two years so a player-season gives two rows),
`team`, `team_id` (a player for two teams in the same competition-year gets two rows: 2,244 such rows), `position_group` (most common), `first_game_date`, `last_game_date`.
Appearances: `games_squad` (named in the match-day 23), `games_played` (played = 1), `starts`, `bench_appearances`, `minutes_est`, `games_minutes_unknown`, `games_with_player_stats`, `games_with_points_stat`.
`minutes_est` is an ESTIMATE: from the substitutions table (off/on events with minute and second; handles temporary replacements) against a nominal 80-minute match (the pages give no match-end minute); starters with no sub event = 80; 110 player-games had inconsistent event sequences (ignored transitions), 26 used the row's own sub minutes; players with no minutes information are counted in `games_minutes_unknown` (0 in this build).
Event counts (from the page's scoring events; successful events only): `tries_events`, `penalty_tries_events` (always 0: the source records no separate penalty-try rows), `conversions_events`, `penalty_goals_events`, `drop_goals_events`, `yellow_cards_events`, `red_cards_events`.
Player-stat sums (from the page's player stat lists; blank when no game in the group had the stat): `points_stat`, `tries_stat`, `try_assists`, `carries`, `carry_metres`, `clean_breaks`, `defenders_beaten`, `offloads`, `passes`, `total_kicks`, `total_tackles`, `completed_tackles`, `missed_tackles`,
`dominant_tackles`, `turnovers_won`, `turnovers_conceded`, `ruck_turnovers`, `lineouts_won`, `penalties_conceded`, `yellow_cards_stat`, `red_cards_stat`. A stat cell is blank (not 0) when the source gave no stat list for that game, so use `games_with_player_stats` (and `games_with_points_stat`) to see how many of a row's games the stat sums cover.
Provenance: `game_ids` (`;`-joined RugbyPass game ids; join to games.csv for source_url), `source_table`, `provenance`. No ratios (completion %, per-minute rates), no odds/prices/fantasy/votes.

## Checks (verify_log.txt)
1. Team level (12,765 team-games with player rows): team points = game score in 100% (14,074 of 14,074 team rows overall). Sum of player points = team points in 91.5% of 12,447 comparable team-games; player-stat tries = team tries 93.4%; event tries = team tries 92.6%;
   conversions 98.6%, penalty goals 98.5%, drop goals 99.9% equal team stats; 5/2/3/3 event points = score 90.7%. The shortfalls are incomplete event / stat lists on the source pages (worst: Major League Rugby 60-70%, Challenge Cup 2021 72%); per competition-year in checks_team_vs_players_by_competition_year.csv.
   Player rows: tries stat = tries from events 285,019 of 285,463; points stat = 5/2/3/3 from events 279,802 of 280,486. Recorded as is.
2. Conservation: all 36 summed columns of the final table equal the sums of the source player rows (0 mismatches); 6,385 of 7,037 games have player rows.
3. Hand check: 20 random rows recomputed from the two player_game_stats.csv files, games.csv and substitutions with an independent csv loop: 20/20 identical on 36 columns and on the game list.
4. Coverage: 21 competitions; no competition has zero player data, but 21 competition-years are PARTIAL because 652 listed games have no line-up on the source page (no player rows; scores and team stats remain in games.csv): Pro D2 2021-2025 (games with players: 82 of 120, 82 of 245, 113 of 237, 215 of 253, 123 of 245), Major League Rugby 2025 (21 of 95),
   Super Rugby 2025 (48 of 83), Six Nations 2024 (4 of 15), Bunnings NPC 2021 (53 of 69), European Champions Cup 2021 (16 of 24), Internationals 2023-2026 and others (see coverage file).
   Not in the data at all: Rugby World Cup in non-RWC years, Rugby Championship 2026 (not listed by RugbyPass), Japan League One 2021 and 2026 (none played), women's / U20 / sevens / Rugby Europe competitions (not downloaded).

## Rebuild (about 1.5 min; base folder = bulk_stats)
    B=<path to bulk_stats>
    python3 -I $B/player_year/rugby_union/scripts/build_player_year_rugby_union.py $B
    python3 -I $B/player_year/rugby_union/scripts/verify_player_year_rugby_union.py $B
