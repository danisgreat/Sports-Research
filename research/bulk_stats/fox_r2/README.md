# fox_r2: Fox Sports box pages (www.foxsports.com)

Raw box pages in `raw/<sport>/`, decoded JSON in `state/ext/<sport>/`, index `state/index.csv`, receipts `RECEIPTS.csv`.
Tables are built offline by `python3 -I scripts/build.py <sport> [...]` (sports: mlb nba nfl nhl soccer; mlb writes `data/baseball/`).

## 10 Dec 2026: soccer tables built, MLB rebuilt
- `python3 -I scripts/build.py soccer` -> `data/soccer/`: games.csv 2,542 rows (Premier League, Bundesliga, La Liga, Serie A, Champions League, MLS,
  plus OTHER:<slug> competitions such as Eredivisie, Europa League, EFL Cup, A-League Women; 2025-26 and 2026-27, MLS 2026), team_game_stats.csv 83,566
  (MATCH STATS group: possession, shots, etc.), linescores.csv 15,090, lineups.csv 71,287, events.csv 326,094, key_plays.csv 111,618. No player stat tables
  (Fox soccer pages carry line-ups, not player boxes). Columns as written by build.py (competition, season, game_id, ..., source_url).
- `python3 -I scripts/build.py mlb` -> `data/baseball/` rebuilt from all 2,500 extracted games (was 824 on 6 Dec).
- Known gaps / caveats: build.py adds its own `season` and `game_type` columns (from date and slug) and competition names for soccer come from the URL slug
  (`OTHER:<slug>` where unmapped); 232 soccer index rows have no raw page (not fetched or pre-game). No odds columns are written.
- Size warning: `data/nba/events.csv` (188 MB) and `data/nhl/events.csv` (371 MB) exceed the 90 MB per-file limit and must be split/gzipped before commit.


## Extra fields (12 Dec 2026)
Soccer only. `build.py` is untouched (shared); the new tables come from `python3 -I scripts/extra_soccer.py` (about 10 s, reads `state/ext/soccer/*.json.gz`, 2,542 games, none dated after 2026-12-09). Backup of the previous soccer CSVs: `data_prev_extra_1212/soccer/`. Home = left team, away = right team, as in build.py.
- `data/soccer/soccer_games_extra.csv` 2,542 rows: home / away penalty score (shoot-out), is_loser flags, long names, stacked names, game_notes, standings_link, formations_available.
- `data/soccer/soccer_formation_players.csv.gz` 53,696 rows: formation, column and order in the formation grid, shirt number, card alt text, goals text, sub info.
- `data/soccer/soccer_plays_extra.csv.gz` 326,094 rows (same game_id + seq as events.csv): play id, time of play, running left / right team score and the score-change flags.
- `data/soccer/soccer_key_plays_extra.csv.gz` 111,618 rows: key-play id, left / right emphasised flags.
- Checks (data/soccer/_extra_soccer_checks_1212.csv): play rows equal events.csv (seq, description, clock) in 2,542 of 2,542 games; key plays equal key_plays.csv in 2,542 of 2,542; competition / season equal games.csv in 2,542 of 2,542; 8 games have a shoot-out (7 level after extra time, 1 not level, as recorded) and is_loser equals the lower penalty score in 8 of 8; formation-grid starters equal the lineups.csv starters in 4,879 of 4,890 team-matches (11 differ, as recorded); the latest score-change play carries the games.csv score in 1,701 of 1,704 games with plays (3 shoot-out games differ). 22 games of the games table, 20 games each of formation / plays / key plays re-read from the raw by a separate script: 0 differences.
- Not tabled: eventHeadline (editorial), team-logo alt texts and images; the soccer pages have no officials, attendance or player boxes.
- Size note (existing files, not changed here): `data/soccer/events.csv` 70 MB, `key_plays.csv` 25 MB, `lineups.csv` 18 MB, `team_game_stats.csv` 15 MB are plain CSV above the 3 MB gzip rule (events.csv above 40 MB); they should be gzipped / split by `build.py`.


## Extra fields (12 Dec 2026): MLB and NHL
`build.py` is untouched (shared); new side tables come from `python3 -I scripts/extra_mlb_nhl.py` (about 25 s; reads `state/ext/mlb|nhl/*.json.gz`; files over 3 MB are gzipped) and are checked by `python3 -I scripts/check_extra_mlb_nhl.py`. No existing MLB / NHL table was changed, so there is no backup for them. Keys equal games.csv / events.csv (competition, season, game_id, seq); away = left team, home = right team; games dated after 2026-12-09 are not written (NHL: 24 pages skipped).
- `data/baseball/game_header_extra.csv` 2,500 rows and `data/nhl/game_header_extra.csv` 1,962 rows: `game_notes` (series line such as 'NLDS GAME 1 - LAD LEADS 1-0'; 122 MLB, 82 NHL), `event_headline` (Fox recap headline text as printed), `away_is_loser`, `home_is_loser`, `away_penalty_score`, `home_penalty_score` (NHL shoot-out score, 162 games), page meta title / date text / status.
- `data/baseball/events_extra.csv.gz` 257,349 rows (2.6 MB) and `data/nhl/events_extra.csv.gz` 1,449,719 rows (8.8 MB): same (game_id, seq) as events.csv: Fox play id, group id / title (TOP_1, '1ST PERIOD'), outs subtitle ('1 OUT'), gameInfo text (e.g. pitching changes), away / home score as printed on the play (only some plays print one), group-level score.
- `data/baseball/inning_summaries.csv.gz` 43,047 rows: 'INNING RECAP' items per half inning as printed. `data/baseball/box_details.csv.gz` 56,624 rows: boxscore detail lines per team (BATTING: 2B, 3B, HR, RBI, TB, 2-Out RBI, GIDP, Team LOB ...; BASERUNNING: SB, CS, PO; FIELDING: errors, pickoffs ...; PITCHING: pitches-strikes, batters faced ...), label + text exactly as printed.
- Checks: events_extra rows and (game_id, seq) equal events.csv in 2,500 / 2,500 MLB and 1,962 / 1,962 NHL games; header rows = games.csv rows up to the cut-off; running scores never decrease in MLB, 136 decreasing steps in NHL, all inside SHOOTOUT groups in 110 games (the page restarts the score at the shoot-out); last printed running score = final score in 2,263 of 2,460 MLB and 1,755 of 1,952 NHL games (the page prints a score on only some plays); 20 random rows per table vs raw JSON 20/20 (mlb 4 tables, nhl 2 tables). 'Team LOB' detail does not equal the BATTERS TOTALS LOB column (28 of 4,938) - different definitions, as printed.
- Not tabled: countdown / TV / live-start fields (pre-game widgets), long / stacked team names (redundant), logo alt texts. The NHL pages carry no boxscore detail lines or inning summaries.
- Pre-existing issue (not changed): `data/nhl/games.csv` still holds 24 rows dated 2026-12-10 .. 12-12 (no scores); build.py applies the 9 Dec cut-off to the basketball sports only. They should be dropped when build.py is next edited (`nhl` needs the same `late` filter as BASKET). Size: `data/nhl/events.csv` 371 MB and `data/baseball/events.csv` 49 MB are still plain CSV (see the 10 Dec size warning).

## Extra fields (12 Dec 2026): NFL
NFL fields present in the decoded Fox box pages (`state/ext/nfl/<id>.json.gz`) but not in `data/nfl/*.csv`, written as two NEW tables by `scripts/extra_nfl.py` (about 2 s; `build.py nfl` was not re-run and the existing NFL tables are untouched; earlier files copied in `data_prev_extra_1212/nfl/`). Rebuild: `cd fox_r2 && python3 -I scripts/extra_nfl.py`. Source URL and fetch time come from games.csv and state/index.csv. Values as recorded, nothing derived.
- `data/nfl/top_performers.csv`: 6,048 rows (4 per game, 1,512 games): position_in_list, player, player link title, player_url, player_uri, subtitle text (e.g. 'TEN · #2 QB'). 
- `data/nfl/game_header_extra.csv`: 1,512 rows: gameNotes (52 games: WILD CARD 24, DIV PLAYOFF 16, CONF CHAMPIONSHIP 8, SUPER BOWL 4), header status/time/uri, and for left and right team the name, long name, stacked name top/bottom, record, score, is_loser flag, team title, team web url and uri.
Skipped: images and alt text, tvStation, countdown fields, liveStartTime. The two upcoming games 11311 (2026-12-10) and 11312 (2026-12-13) are dated after the 9 Dec cutoff and are not in the new tables; they are still in the older data/nfl/games.csv (and 8 officials rows), left unchanged.
Checks: header scores, team uris, abbreviations and records equal games.csv for all 1,512 games; is_loser matches the lower score in all 1,512; every top performer appears in a player_game_stats table of the same game (6,048/6,048); hand spot-check 20/20 against the JSON.

## Extra fields (12 Dec 2026), NBA only
`python3 -I scripts/build.py nba` rebuilt `data/nba/` (about 30 s). The previous tables are in `data_prev_extra_1212/nba/` (excluded from git). Old columns are unchanged: every old column and row compared equal (1,867 games, 822,907 events, 39,203 player-game rows, 164,296 team rows, key_plays, linescores).
- `games.csv` new columns at the end: `game_notes` (header gameNotes, 230 games) and `event_headline` (eventHeadline, 1,428 games). The header field tvStation exists only on 34 pre-game pages (all dated after the cutoff), so it was not added.
- `events.csv.gz` new columns at the end: `play_id` (the play's id as recorded, 822,907 rows), `away_score_at_play`, `home_score_at_play` (the running score printed on the play). Checks: 20/20 random games and 20/20 random plays equal the raw extract; the last play score equals the final score in 1,718 of 1,720 games that have play scores (106748 and 106354: the play list stops early; recorded as is).
- Cutoff: build.py now skips basketball games dated after 9 Dec 2026 (34 NBA games dated 12 to 16 Dec 2026, scheduled, no scores or plays). The previous data/nba tables contained those 34 rows in games.csv; they are gone now. Other sports are untouched; wnba and college-basketball builds were not run.
- Size: events (188 MB), player_game_stats and team_game_stats are now written as `.csv.gz` (events 14 MB); `build.py` splits any file over 36 MB into `_partNN.csv.gz`. games, key_plays and linescores stay plain CSV (all under 3 MB). The old plain `events.csv`, `player_game_stats.csv`, `team_game_stats.csv` were removed (copies in data_prev_extra_1212).
- Not present in the Fox NBA payload (columns stay blank): officials, attendance, duration, line-ups. Fox terms of use were not read (still needs a go-ahead before any commit).
