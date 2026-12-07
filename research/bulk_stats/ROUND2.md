# Bulk statistics, round two (owner request of 6-7 December 2026; snapshot of 7 December 2026)

Adds basketball, baseball and more of every other sport to round one, plus an index of post-match report **links**. Same rules as
round one: free sources only, no login or key, a host used only when `ml.source_audit` gave ALLOWED or NO_RULES_FILE in its
`script` column, no prices. Raw pages are not committed. Tables over 3 MB are gzipped. This is a snapshot: the Fox Sports crawl and
the report-link index were still growing when it was taken.

Checks run before this commit: price-like column names in 184 table headers (none); secrets scan of text files and the first
5 MB of each gzip (the only hit is a regex pattern in `fox_r2/scripts/nuxt.py`); `ml.source_audit` over all 20 hosts named in the
`RECEIPTS.csv` files (all ALLOWED or NO_RULES_FILE); no file over 95 MB.

## Folders

| Folder | What it holds |
|---|---|
| `baseball_r2/` | MLB Stats API: 45,277 games (MLB 2021-2026, WBC 2023, Triple-A, ABL, Caribbean Series, partial NCAA, Liga Mexicana and winter leagues), plays, lineups, player and team game stats, officials, transactions, rosters, draft; Retrosheet game logs and plays 2021-2025; FanGraphs MLB, KBO and NPB season stats; Wikipedia series tables. MLB regular season matches Retrosheet on date and score in 12,146 of 12,148 games. |
| `fox_r2/` | Fox Sports box scores (events, key plays, line scores, player and team stats): NBA, NHL, MLB, NFL. Partial: the crawl was still running (about 329 NBA, 431 NHL, 825 MLB and 8 NFL games at snapshot). |
| `soccer_r2/` | 11v11 matches with line-ups, substitutions, goals and cards (6,046 matches); openfootball and Wikipedia results; managers by game. |
| `basketball_r2/` | NBL box scores (800 games), Wikipedia games and results. European leagues: no permitted source. |
| `ice_hockey_r2/` | 8,124 games with goal events, goalie lines and officials. The folder with blocked-host fetches (`QUARANTINE_blocked_path`) is not included. |
| `american_football_r2/`, `rugby_r2/`, `tennis_r2/` | CFL, NFL rosters and draft; rugby union and league tables; tennis serve and return statistics (about 12,600 of 30,555 matches). |
| `reports_r2/` | Post-match report index: link and metadata only, never article text, up to two links per game. `data/links_*.csv` (17 columns), `data/games_*.csv` (found, no_report_found, not_attempted), `COVERAGE_*.csv`, `data/verification_*.csv` (spot checks of links). 7,711 link rows at snapshot. Supersedes the pilot described in its own README. |

## Left out of this commit

- Baseball pitch-level tables: `pitches.csv.gz` (MLB Stats API, 7.28M pitches, 1.2 GB) and Statcast 2021-2026 (4.36M pitches,
  17 parts under 60 MB). The scripts that rebuild them are in `baseball_r2/scripts/`; `baseball_r2/table_counts.csv` lists the counts.
- Raw pages and crawl caches (`raw/`, `fox_r2/state/ext`), logs over a few KB, temporary files. See `PACKAGING_LOG_r2.csv`.

## Gaps

- Robots-blocked or unavailable: European basketball box scores, Ligue 1, Eredivisie and Primeira stats, Super League player stats,
  2026 ATP and WTA match statistics, CFL box scores other than the Grey Cup, NPB, KBO and CPBL game-level data.
- Triple-A, Liga Mexicana and winter-league game feeds are partial (download stopped at a 4 GB raw cap).
- Report links: the NHL, NBA and big-four Europe indexes are mostly complete; EuroLeague, Championship, Brasileirão, cricket, rugby,
  tennis and Liiga are partial. See each `COVERAGE_*.csv`.

## Licences and cautions

MLB Stats API responses carry an MLBAM copyright notice and Retrosheet has its own notice: check both before any redistribution.
Cricsheet (ODC-BY), Match Charting Project (CC BY-NC-SA) and Tennis Abstract data are non-commercial or attribution only. Fox Sports
pages were read for research use only. Report links point to third-party articles; no article text is stored.
