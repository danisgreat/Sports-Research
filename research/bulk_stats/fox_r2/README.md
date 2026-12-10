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
