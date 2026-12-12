# Bulk sports statistics, 2021 to 5 December 2026 (owner request of 6 December 2026)

The owner asked for "the last 5 years of detailed stats … for all major basketball, ice hockey, cricket, rugby league, rugby
union, American football, soccer, tennis, with detailed stats and information on teams and players and coaching staff".
This folder holds what free sources that this repository's access rules permit could give. Each sport folder has its own
README (sources, coverage table, gaps), RECEIPTS.csv (URL, time, HTTP status, SHA-256 of each body) and the scripts that
built the tables. Raw pages are not committed (size, and some embed third-party tokens); the receipts identify them.
Tables over 3 MB are gzipped (`*.csv.gz`; pandas reads them directly).

These tables are research data. Nothing here enters the data packs, the reference or RANK-v6 by itself; the learning-store
refreshes of 6 December are recorded separately under `research/verified_history/`.

Round two (basketball, baseball, Fox Sports box scores, more soccer, rugby, hockey and tennis, and the post-match report index) is in [ROUND2.md](ROUND2.md).

## Rules every download followed

- **Free sources only**; no login, key, trial or payment.
- **Access check for scripted reading.** A host was used only when `ml.source_audit` answers ALLOWED or NO_RULES_FILE in its
  `script` column (SRC-ALT-v3: robots.txt must permit every AI agent name). The first instructions of 6 December wrongly
  used the per-page `claude_agent` column; it was corrected within the run. Pages fetched under that error
  (basketball-reference.com 860, espn.com.au 112 for basketball) are **not** in this folder and were not used. No request
  was made to the NHL API.
- **No prices.** Betting fields were removed by name before storage (NFL games: eight columns; tennis pages: odds cells),
  and the stored tables were scanned for price-like columns.

## What is here

| Sport | Competitions and seasons | Tables | Source |
|---|---|---|---|
| Cricket | Every Cricsheet match 2021 to 4 Dec 2026 (13,242: Tests, ODIs, T20Is, IPL, BBL, WBBL, The Hundred, PSL, CPL, county, Shield…) | matches, innings, batting, bowling, fielding, XIs, officials, ball-by-ball, people register | cricsheet.org (ODC-BY: credit Cricsheet) |
| Soccer | EPL, Bundesliga, La Liga, Serie A, Ligue 1, Champions League 2021-22 to 2026-27 (results to Sept/Oct 2026); A-League Men 2024-25 | games (10,472), goals (2025-26), StatsBomb open-data detail for 92 matches | openfootball (public domain), StatsBomb open data (attribution) |
| American football | NFL 2021 to 3 Dec 2026 | games (1,604) with head coaches, QBs, referee, stadium, weather; standings, teams, draft, trades, coaches | nflverse/nfldata |
| Tennis | ATP and WTA tour-level singles 2021 to 2026 | matches (30,555), players (1,263), tournaments (705) | tennisexplorer.com (sporting fields only) |
| Ice hockey | Liiga (Finland) 2021-22 to 5 Dec 2026, regular season, playoffs, play-out, qualifiers (2,823 games) | games, team and player game stats (skaters and goalies), rosters with birth date, height, weight, handedness, goal and shootout events, officials, standings | liiga.fi public API (terms unreadable: check before redistributing) |
| Rugby league | NRL, Super League, State of Origin (men's and women's), NRLW, men's internationals 2021 to 2026 (2,793 games) | games, team lists and scoring per player, coaches, referees, scoresheet events; for NRL, NRLW and Origin also player and team match stats (runs, metres, tackles) and match timelines | rugbyleagueproject.org, nrl.com draw data (NRL/Stats Perform: private use) |
| Rugby union | Premiership, Top 14, URC, Super Rugby, Six Nations, Rugby Championship, World Cup 2023, Lions, tests 2021 to 2026-27 (3,470 games) | games, line-ups and player stats, team stats (possession, territory, tackles, carries, metres, penalties, cards, set piece), scoring events | rugbypass.com (attribution and link requested) |


## Not covered, and why

- **NBA, WNBA, NBL, NCAA basketball:** no free source passes the scripted-reading check (basketball-reference names GPTBot,
  ESPN names anthropic-ai, nba.com is blocked, stats.nba.com and cdn.nba.com rules unreadable, sports-reference CBB
  unreadable). Current-season NBA results are refreshed page by page from Fox Sports (`research/verified_history/`).
- **NHL, AHL, SHL, KHL, DEL, Swiss NL:** the NHL API names ClaudeBot and anthropic-ai; the others refuse or are unreadable.
  Liiga has no coaches or scratches in its API.
- **Soccer lineups and match statistics** (beyond 92 StatsBomb matches), **NFL box scores and player stats**, **tennis
  serve statistics:** no permitted free source in bulk (fbref, football-data, understat, transfermarkt, fotmob,
  pro-football-reference, nflverse releases on github.com, atptour.com and Tennis Abstract's stats pages are refused).
- **Coaching staff:** NFL head coaches and rugby league coaches (per game), soccer managers in the StatsBomb matches.
  Cricsheet, the tennis source and RugbyPass have none.
- **Rugby:** Super League and international rugby league player stats beyond scoring (rugby-league.com unreadable); union
  coaches; 57 union games without line-ups on the source; no 2026 Rugby Championship on RugbyPass.
