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


## Update of 9 December 2026 (target competitions; owner instruction: raw main data for 2026 and 2025-26 first, no derived data)

The owner's list of ten sports and their top competitions is in `TARGET_COMPETITIONS.md`. Every sport folder now has a
`COVERAGE_TARGETS.csv` (competition, season, status, games saved, source, gap reason, next action); for cricket, rugby union and
rugby league these are in `cricket/`, `rugby_union/`, `rugby_league/`. Raw pages are still not committed, so this commit holds the
coverage files, index files, receipts, sources-tried lists and the small tables; the raw downloads themselves stay in the working
copy and were still growing when this snapshot was taken. Nothing derived was built in this round.

Owner amendment (9 December): original source first; where it is refused or unreachable, a public mirror may fill the gaps only,
labelled `source_type=workaround` with provider, repo, retrieval date and licence. No technical block is bypassed (no retry after
403/429, no challenge or CAPTCHA solving, no keys or logins).

| Area | What was added (raw, in the working copy) |
|---|---|
| `afl_r2/` (new) | AFL men's 2021-2026 game pages from AFL Tables (quarter scores, umpires, crowd, full player lines); Wikipedia season pages for AFLW, VFL, VFLW, SANFL, WAFL, WAFLW, QAFL, NTFL. No permitted per-game source for AFLW or state leagues. |
| `baseball_r2/` | 4 GB cap lifted. MLB 2026, Triple-A, NCAA and ABL complete; WBC 2026, Liga Mexicana and winter leagues downloading. NPB, KBO, CPBL, Premier12: no permitted game-level source. |
| `soccer_r2/` | World Cup 2022 and 2026, Euro 2020 and 2024, Copa America 2021 and 2024, Europa League (11v11, openfootball, StatsBomb, RSSSF, Wikipedia); shots, corners and cards for Ligue 1, Eredivisie, Primeira, Championship and Big Five 2021 to Sept 2026 from a labelled workaround mirror (odds columns dropped). |
| `basketball_r2/` | NBA, WNBA and NCAA men's box scores and play-by-play 2021-2026 from labelled sportsdataverse mirrors; B.League and FIBA results; EuroLeague, EuroCup, ACB, BSL on Wikipedia only. |
| `ice_hockey_r2/` | IIHF Worlds and Olympics boxes (Wikipedia); DEL and SHL game pages downloading from their official statistics sites. KHL, IIHF stats, Swiss NL (credentials needed), AHL regular season: no permitted source. |
| `american_football_r2/` | NCAA FBS 2021-2026 team and player box scores, drives and play-by-play from labelled mirrors (betting columns dropped); Wikipedia season pages for FCS, CFL, UFL, ELF, LFA. |
| `tennis_r2/` | Match Charting Project point files (2026: 184 men's and 355 women's charted matches); Wikipedia draw pages. ATP and WTA 2026 match statistics: no permitted source. |
| `rugby_r2/`, `cricket/`, `rugby_union/`, `rugby_league/` | Coverage files only: cricket 23,563 Cricsheet matches to 8 December with every listed competition present; rugby union and league complete apart from Super League player stats and Elite 1. |
| `browser_r2/` | Pages rendered in headless Chromium where the plain page is an empty script shell: futbol24 results, nationalleague.ch. AHL stopped by the host (HTTP 429). |
| `fox_r2/` | Fox box scores: NBA 2025-26, NHL 2025-26 crawl in progress (index only in git). |

Still open: the Fox NBA and NHL 2025-26 crawl, tennis and AFL Wikipedia crawls, DEL and SHL history, futbol24 older seasons.

## Update of 10 December 2026 (second snapshot; raw main data, no derived data)

Every downloader that can run has finished. The working copy holds about 14 GB of raw pages and tables; this commit carries the small
files (coverage files, indexes, receipts, sources-tried lists, scripts, tables) in the same way as the 9 December snapshot. Raw pages
are not committed.

- **Baseball:** the MLB Stats API queue finished ("all queued feeds done", 10 December 03:14 UTC): 41,100 game feeds saved for MLB,
  Triple-A, NCAA, WBC, Liga Mexicana, the winter leagues and the Caribbean Series, 2021-2026. The tables committed under
  `baseball_r2/data/` were built on 7 December (45,277 games) and were **not rebuilt** from the newer feeds, and
  `baseball_r2/COVERAGE_TARGETS.csv` is the 9 December table: the games-saved counts in both are out of date until they are
  regenerated from the feeds.
- **Fox Sports:** 9,682 pages. NBA and NHL 2025-26 and the soccer id ranges (UEFA ranges extended past their edge games) are done.
- **Soccer, American football, SHL, B.League, FIBA, futbol24, Swiss NL:** finished. Rugby refresh is a loop that only re-checks.
- **Stopped by the host, not retried or bypassed (11 entries in `STOPPED_HOSTS.txt` and the folder files):** en.wikipedia.org
  (tennis crawl, HTTP 429; tennis draw pages are complete for 2026 and 2025 and partial for 2023-24, none for 2021-22),
  en.tennistemple.com (403 challenge), theahl.com (429), www.del.org (403), www.footywire.com (challenge), www.euroleague.net,
  www.footballdatabase.eu, www.khl.ru, en.khl.ru, stats.iihf.com, www.hokej.cz.
- **No permitted source found:** NFL play-by-play, CFL box scores, KHL, AHL regular season, ATP/WTA 2026 match statistics beyond the
  Match Charting sample, xG and line-ups for Ligue 1, Eredivisie, Primeira, MLS and Brasileirao 2025-26.

## Update of 10 December 2026, later (third snapshot; data cutoff 9 December 2026; raw main data, no derived data)

Owner: keep the raw data, cut off at 9 December 2026, cover the full calendar year 2026 up to 9 December and the 2025-26 season, then 2021-2025.
Every sport folder's `COVERAGE_TARGETS.csv` was regenerated from the files on disk (counts are computed, not typed). Where this section and the
earlier 10 December section differ, this one holds.

- **Baseball:** the MLB Stats API queue finished with a re-check of every schedule to 9 December. Every Final game in 2021-2026 has its
  feed except about 860 MLB spring-training and All-Star games, which were queued last. The existing tables in `baseball_r2/data/` were
  rebuilt from all feeds (same schema and file names, 0 feed errors; `games.csv.gz` 45,383 rows); the 7 December tables were not
  re-committed. `plays` is now split into three parts. No permitted game-level source for NPB, KBO, CPBL or Premier12.
- **Basketball:** NBA 2026-27 to 8 December (mirror) and Fox to 9 December; NCAA D-I men to 8 December; NBL 2026-27 83 games with box scores
  to 9 December. EuroLeague, EuroCup, ACB, BSL and Greek league stay at their 5-6 December Wikipedia state (host stopped).
- **Ice hockey:** NHL 2021-22 to 2026-27 from a labelled public mirror (fastRhockey, CC BY 4.0; workaround for the NHL API, which is
  blocked for scripts): 498 games for 2026-27 to 9 December. SHL regular-season series ids were wrong for 2021-22 to 2024-25 and
  were corrected; 2025-26 has 364 games and the older seasons were still downloading. Liiga to 9 December. KHL, DEL, AHL regular season,
  Swiss NL, Czech and Danish: no permitted source.
- **American football:** NFL 2026 (193 games to 7 December) from `nfldata` and `nfl-raw` mirrors (workaround; odds/spread/ticket/fantasy
  fields dropped); the per-game JSON for earlier seasons was downloading. NCAA FBS mirror stops 29 November. No CFL box scores.
- **Soccer:** 11v11 lists to 9 December for the Premier League, Champions League, Europa League and Championship; Fox box pages for the big four and
  Champions League still crawling. Dated results for Ligue 1, Eredivisie, Primeira and Brasileirao end 20 September. The
  football-data-style team-stats mirror ends 3 September and is now refused by the access check. No xG or shots from a permitted source.
- **Cricket:** Cricsheet to 8 December (13,263 matches in the tables from 2021 on; the whole archive is larger). **Rugby:** union lists to 6 December,
  league seasons ended by 21 November.
- **Tennis:** results to November from TennisExplorer (new labelled workaround, results only, odds cells removed) plus the round-one
  mirrors; Match Charting refreshed (937 charted 2026 matches); serve and return stats stay partial. **AFL:** men's 2021-2026 complete
  to the Grand Final (26 September 2026) plus Brownlow and season stats pages; AFLW and state leagues Wikipedia season pages only.
- **Wikipedia:** `en.wikipedia.org` returned HTTP 429 on 9 December in the tennis crawl and is stopped for every sport. About 40 soccer and 7 cricket
  Wikipedia pages were fetched on 10 December after that, before the stop was applied to the other folders (it had been recorded only for
  tennis); no 429 came back on those requests. Saved pages are kept.
- **Not in this commit:** raw pages (about 14 GB), earlier table backups, and downloads still running when it was taken (SHL older
  seasons, NFL per-game JSON, Fox soccer crawl, TennisExplorer lower tiers).

## Update of 10 December 2026, final (fourth snapshot; data cutoff 9 December 2026; raw main data, no derived data)

Hosts that became reachable when the environment network was opened were each audited on the full URL first (ALLOWED or NO_RULES_FILE only).
Receipt hosts re-audited for this snapshot: 76 hosts, 58 ALLOWED, 18 NO_RULES_FILE, none refused. Coverage tables regenerated from files on disk.

- **Soccer:** Premier League match-centre API (keyless, `source_type=original`): xG, shots, possession, line-ups and events; 2026-27 and 2025-26 first, 2021-2024 queued.
  Ligue 1 needs a token (not used); MLS, Eredivisie, Liga Portugal and UEFA gave no keyless feed. Still no xG or line-ups for other leagues beyond Fox pages.
- **Basketball:** NBA G League team and player game logs 2021-22 to 2026-27 from the league's stats host (2026-27 regular season empty at fetch time; Showcase only);
  per-game box scores filling newest first. Liga ACB 2026-27 and part of 2025-26 (2021-22 to 2024-25 not on the new site).
- **Ice hockey:** Champions Hockey League, 654 matches 2021/22 to 2026/27 (schedule feeds saved; per-match feeds downloading). SHL regular-season ids fixed.
- **Baseball:** NPB box pages, 2026 (917 games listed) then back to 2021, downloading. CPBL: not usable (404 to scripts). KBO stays refused.
- **American football:** CFL tracker shells for 2026 only (box scores sit behind a key-gated API: not used). NCAA FBS feed frozen at 29 Aug 2025: not usable.
- **Tennis:** `api.wtatennis.com` (keyless, original): all-year results lists 2021-2026 and serve/return stats for main-draw singles, 2026 first; stats will take about 16 more hours.
  Davis Cup and Billie Jean King Cup pages hold rosters only. `www.wtatennis.com` was stopped after one HTTP 403 on a guessed script path (api host unaffected).
- **AFL:** `aflapi.afl.com.au` fixtures and results for AFLW, VFL, VFLW, SANFL, WAFL, Talent League and U18 (no player stats); WAFL 2026 League per-game pages with player stats (96 games);
  Squiggle games, standings and teams 2021-2026 (no tips or predictions; generic User-Agent, no contact email sent).
- **Rugby league:** Super League match-centre reports (line-ups, events, per-player stats) 2021-2026, about 1,000 reports downloading. NRL and NRLW 2026 already complete.
- **Zenodo:** search and API disallowed by the access check; nothing fetched.
- **Still running at the time of this snapshot, so incomplete here:** Premier League API, WTA API, Super League reports, CHL, NPB, G League box scores, ACB, SHL older seasons,
  Fox soccer crawl, TennisExplorer lower tiers. Resume with `resume_all.sh`; cached URLs are not refetched.
- **Open decision for the owner:** Squiggle's terms ask for a contact email in the User-Agent; none was sent. A project mailbox is needed before heavier use.
- **Not in this commit:** raw pages (about 19 GB on the build container), earlier table backups, pitch-level tables.

## Update of 10 December 2026, final (fifth snapshot; downloads still running; data cutoff 9 December 2026; raw main data, no derived data)

Taken at about 14:15 UTC on the owner's request while downloads continued. Coverage tables regenerated; receipt hosts re-audited (76 hosts, 58 ALLOWED, 18 NO_RULES_FILE, none refused).
Progress at the time (saved files against planned totals; some totals are estimates):
- Finished: Super League reports (999), Liga ACB, SHL older seasons, TennisExplorer lower tiers.
- Running: Premier League feed about 42% (2026-27 and 2025-26 done, 2024-25 about 90%, 2021-2024 to do); Champions Hockey League 70% (457 of 654 matches);
  NPB about 41% (2,248 of about 5,400 box pages); NBA G League box scores 26% (1,042 of 3,984 games); WTA stats 16% of main-draw singles (3,052 of 19,576) and 9% of the full plan (35,840);
  Fox soccer plan about 96%.
- Tables built from partial downloads are partial. Rerun the coverage scripts after each run ends.

## Update of 10 December 2026, final (sixth snapshot; WTA stats still downloading; data cutoff 9 December 2026)

Taken at about 21:35 UTC on the owner's request while the WTA download continued. Receipt hosts re-audited (none refused).
- **Finished downloads (raw, on the build container only):** Premier League match-centre feed (2,033 matches 2021-22 to 2026-27), NBA G League box scores (3,984 games), NPB box pages (5,462),
  Champions Hockey League (654 matches), Super League reports (999), Liga ACB, SHL, TennisExplorer lower tiers, Fox soccer.
- **WTA stats:** about 77% of main-draw singles (2026 to 2023 complete, 2022 under way), 42% of the full plan. Qualifying and doubles follow.
- **Correction:** the fourth and fifth snapshots (`624d22b`, `c6a40f5`) described these sources as added raw-extract tables. They were not. Only receipts, logs, scripts, coverage tables and the older extract tables
  were committed. The new raw files are not in the repository, and no extract tables have been built from them yet. This snapshot likewise holds receipts, logs and refreshed coverage tables for them, not their contents.
- **Open decision for the owner:** build flat raw-extract tables (no derived fields) from the new raw files so the data is in the repository, or commit compressed raw files for these sources.

## Update of 10 December 2026, final (seventh snapshot; first with the extract tables for the new sources; WTA, FotMob and others still downloading)

Taken at about 22:30 UTC. 95 receipt hosts re-audited (73 ALLOWED, 22 NO_RULES_FILE, none refused). Header scans: no odds, price, spread, ticket, fantasy, prediction or betting columns.
- **New extract tables (values as recorded, no derived fields; provenance columns on every row):**
  - Soccer: Premier League match-centre feed (2,040 matches 2021-22 to 2026-27 with team stats including xG, line-ups, events), StatsBomb open data, Fox soccer, international results, worldfootballR and xgabora results.
  - Tennis: WTA tournaments, 35,848 matches and about 99,000 stat rows (2023 to 2026 main-draw singles complete; 2022 and 2021 and qualifying and doubles still downloading); TennisExplorer lower tiers.
  - Basketball: NBA G League (3,984 games), Liga ACB (1,072 games), sportsdataverse NBA/WNBA/college tables.
  - Hockey: Champions Hockey League (643 played matches), SHL (2,228 games), NHL mirror tables.
  - Baseball: NPB (5,462 games, 858 regular-season games each year 2021-2026); Fox MLB rebuilt.
  - American football: NFL games, plays, drives, player-play stats (1,617 games) and college football tables.
  - Rugby league: Super League (999 matches). AFL: AFL API (6,046 matches across AFLW, VFL, VFLW, SANFL, WAFL, Talent League), WAFL 2026 player stats, Squiggle games (no tips or predictions).
  - Browser crawls: Swiss National League and futbol24.
- **Held back from git for size (owner's choice):** play-by-play and college tables listed in `HELD_BACK.md` (about 530 MB). They are rebuilt by the scripts named there.
- **Still downloading, raw only, no tables yet:** WTA stats (qualifying, doubles, 2022 and 2021), FotMob (xG, line-ups and player stats for 15 competitions), ESAKE (Greek basketball), KBO English scoreboards, US Open, Wimbledon and Roland-Garros 2026 match stats, CFL player game logs.
- **Gaps with no permitted source:** KHL, DEL, AHL regular season, Czech Extraliga, Danish league, KBL, EuroLeague and EuroCup, CPBL, CFL box scores, ATP tour stats after 17 January, ITF men, NCAA FBS after 29 November, AFLW/VFL/SANFL player stats.
- **Known source mismatches kept as recorded:** 6 NFL games (last scoring summary vs final score), 8 NHL games (skater goals vs team total), 24 G League games (box vs line score), Squiggle vs AFL API on 1 score (2026 Round 24).

## Update of 11 December 2026 (eighth snapshot; new extract tables for KBO, US Open, Wimbledon, Roland-Garros, CFL players, ESAKE; WTA stats table refreshed; FotMob and WTA still downloading; data cutoff 9 December 2026)

Taken at about 04:30 UTC. Header scans (price, odds, spread, ticket, fantasy, prediction, betting and similar words): 0 hits. No file over 95 MB; nothing new held back (the nine files in `HELD_BACK.md` stay held). Receipt hosts re-audited: 45 hosts, 35 ALLOWED, 10 NO_RULES_FILE, none refused.
- **New extract tables (values as recorded, no derived fields; provenance columns on every row):**
  - Baseball: KBO English scoreboards, 4,731 games (4,710 final; 21 scheduled or rained out) and 11,300 pitcher decisions, 2021 to 2026. No box scores exist on the English site.
  - Tennis, 2026 slams: US Open 712 matches, Wimbledon 713 (singles, main draws and qualifying), Roland-Garros 254 (main-draw singles only), with per-set and match stat rows; slam doubles were not downloaded. WTA stats table refreshed to 158,684 rows covering 2021 to 2026 (main-draw singles complete; qualifying and doubles still being fetched, so those are partial).
  - American football: CFL 2026 players (566), regular-season player game logs (6,612 rows; the pre-2026 fixtures on the same pages are kept in a separate file), 95 games, stat definitions. Nine of the 15 CFL category lists carry no player rows, so a pure kicker, returner or lineman could be missing.
  - Basketball: ESAKE (Greek Basket League), 875 games from 2021-22 to 2026-27, 3,500 team-box rows, 20,545 player-box rows. The 2023-24 to 2025-26 playoffs were first missing (wrong series codes in the downloader), then fetched with the right codes (136 requests, all HTTP 200). No play-by-play events (a widget draws them) and no overtime quarter scores.
- **Checks reported by the builders:** KBO innings sum to runs on all 9,420 sides; slam sets and aces agree with the feeds; ESAKE player points equal team points on 1,750 of 1,750 sides and team totals equal the headline score on 1,748 (2 source errors kept as recorded); CFL scores agree with the existing games table on all 95.
- **Still downloading, raw only, no tables yet:** FotMob (xG, line-ups and player stats for 15 competitions, about 74 percent) and WTA stats (qualifying and doubles, about 71 percent of the plan).
- **Gaps with no permitted source (unchanged):** KHL, DEL, AHL regular season, Czech Extraliga, Danish league, KBL, EuroLeague and EuroCup, CPBL, CFL box scores, ATP tour stats after 17 January, ITF men, NCAA FBS after 29 November, AFLW/VFL/SANFL player stats.
- **Stopped hosts (unchanged):** en.wikipedia.org (HTTP 429) and www.wtatennis.com (HTTP 403 on a guessed path); no retry, no bypass.

## Update of 11 December 2026 (ninth snapshot; FotMob extract tables; WTA stats table refreshed; WTA qualifying and doubles still downloading; data cutoff 9 December 2026)

Taken at about 05:30 UTC. Header scans (price, odds, spread, ticket, fantasy, prediction, betting and similar words): 0 hits other than `line_breaking_passes`, a passing stat. No file over 95 MB; the nine files in `HELD_BACK.md` stay held back. www.fotmob.com audited ALLOWED.
- **FotMob tables (soccer_r2/data, values as recorded, provenance on every row):** 6,864 matches (`fotmob_matches`), 1,788,480 team-stat rows including xG (`fotmob_team_stats`), 292,361 player-stat rows (`fotmob_player_stats`), 319,283 line-up rows, 112,963 events (goals, cards, substitutions, VAR, missed penalties) and 181,030 shots with xG (`fotmob_shots`). Fifteen competitions: the 2025-26 and 2026-27 seasons for the top European leagues plus MLS, Brasileirão, Copa Libertadores and the 2026 World Cup.
- **Checks:** 6,864 distinct match ids, none on two list pages, no unreadable files; every one of the 13,728 team line-ups has 11 starters; scores equal the goal events in 6,860 of 6,862 matches that have events; player goals plus own goals credited to the other side equal the team score in 6,862 of 6,863. The two exceptions are awarded 0-3 results (Copa Libertadores 2025 and 2026) with no goal events, kept as recorded.
- **Gaps:** 3 Championship 2025/26 matches are listed as finished but have no page saved; the list pages show 6,867 finished matches up to the cutoff. FotMob market-value and price fields were not read or tabled.
- **WTA stats:** table refreshed to 170,042 rows; qualifying and doubles are still downloading, so those are partial.
- **Gaps with no permitted source and stopped hosts:** unchanged from the eighth snapshot.

## Update of 11 December 2026 (tenth snapshot; WTA download finished; data cutoff 9 December 2026)

Taken at about 13:15 UTC. Header scans (price, odds, spread, ticket, fantasy, prediction, betting and similar words): 0 hits. No file over 95 MB; the nine files in `HELD_BACK.md` stay held back.
- **WTA tables (tennis_r2/data, values as recorded, provenance on every row):** `wta_match_stats` now has 224,638 rows over the 35,848 matches (2021 to 2026), covering main-draw singles, qualifying and doubles; 1% of match files (61 to 84 per season) came back empty from the WTA API and have no stat rows. `wta_tournaments` now lists 3,891 tournaments, 3,326 of them ITF-level events; the WTA API returns no matches for ITF events, so those rows are tournament details only.
- **Download:** the WTA download is finished. The rules check that gates each run failed three times while fetching robots.txt (api.wtatennis.com returns 404 there, so there is no rules file); each time the run stopped itself, was restarted, and fetched the skipped matches. That was a failed check, not a block by the site, and no host was added to the stopped list.
- **All the downloads started this round are finished** (FotMob, ESAKE, KBO, US Open, Wimbledon, Roland-Garros, CFL players, WTA). Coverage tables regenerated.
- **Gaps with no permitted source and stopped hosts:** unchanged (en.wikipedia.org and www.wtatennis.com stopped; no retry, no bypass).

## Update of 12 December 2026 (eleventh snapshot; the nine held-back tables committed)

At the owner's request the nine tables held back on 10 December (about 530 MB, none over 82 MB) are now in git, in two pushes: college football plays (2 files) and NHL mirror plays (2 files), then sportsdataverse basketball (5 files). Header scans: no price, odds, spread, ticket, fantasy, prediction or betting columns; no secrets. `HELD_BACK.md` now says nothing is held back. No other change.

## Update of 12 December 2026 (twelfth snapshot; extra fields from raw files)

At the owner's request, fields present in the saved raw files but missing from the tables were added, checked against the source (20 random rows per new table re-read from raw; internal sums; cross-table equality) and recorded in each folder's README under "Extra fields (12 Dec 2026)".
- **Soccer:** FotMob (25 new match columns, 7 new tables incl. momentum series, attacking zones, referee stats, team form), StatsBomb (managers, flattened event details, shot freeze frames, tactics, 360 visible area), futbol24 (commentary 244,296 rows, dominance, league tables, listings), Fox soccer (formation players, plays), SkillCorner and Brasileirao extras, 11v11 Europa League, World Cup, Euro and Copa America pages (1,219 matches; the old parser misses 142 own goals, listed in a side table).
- **Basketball:** G League starters/bench, series and broadcasters; ACB per-period box lines; NBL fancrew plays and shots (2026-27); B.League and FIBA game lists; Wikipedia extra fields and 2,063 games of other competitions; Fox NBA play ids and scores at play; sportsdataverse tables re-split under 37 MB.
- **Ice hockey:** NHL shift changes (3.4 M rows); DEL (13 tables, previously untabled); SHL standings and series; Liiga penalties, goalkeeper events, period stats and tracking; CHL series scores; Fox NHL extras.
- **Baseball:** statsapi extras (game_extra 107 columns, runner movements, actions, boxscore info, rosters), Retrosheet comments and adjustments, standings records, NPB schedule results (5,465), Fox MLB extras.
- **American football:** cfbfastR extra play fields (939,726 plays; the 2026 mirror was re-downloaded on 12 December so college football tables were rebuilt: 3,110 more plays), CFL (nine tables), NFL game extras and broadcast metadata, Fox NFL top performers and notes.
- **Tennis:** TML database, Match Charting Project (CC BY-NC-SA 4.0; 14 stat tables and 1.5 M points), slam day feeds, WTA tournament winners, TennisExplorer player records, titles, injuries and season matches.
- **AFL:** AFL Tables (1,280 games: player stats, scoring progression, umpires, Brownlow, crowds). **Rugby league:** NRL.com line-ups, officials, timeline, team scoring.
- **Cricket and rugby union:** Cricsheet powerplays, reviews, replacements, flags and match fields; rugby game, team, event, commentary and substitution extras; rugby_r2 Wikipedia standings and match boxes.
- **Cutoff:** Fox NHL (24 games), Fox NFL (2 games, 8 official rows) and Fox NBA (34 games) rows dated after 9 December removed.
- **Flags:** source-printed model values kept as recorded and labelled in READMEs (Liiga expected_goals_*, DEL xgf/xga, statsapi expectedRecords, FotMob momentum "xT"); drop them if model values are unwanted. Known source discrepancies are listed in each README.
- **Not committed (size):** about 750 MB in `HELD_BACK.md`.
- **Gaps with no permitted source and stopped hosts:** unchanged.

## Update of 12 December 2026 (thirteenth; player statistics by year)

Derived player-by-year tables for all ten sports are in `player_year/` (about 98 MB, largest file 3.7 MB); see its README for method, checks and coverage gaps. This is the only derived table set in the bulk statistics; the match-level tables are unchanged. The three-hourly download check-in, held-back tables (`HELD_BACK.md`) and stopped hosts are unchanged.

## Update of 12 December 2026 (fourteenth; held-back play-by-play tables committed)

At the owner's request the 24 files held back from the twelfth snapshot (about 750 MB: sportsdataverse college basketball plays and shots, StatsBomb 360 frames) are committed, in three pushes. Nothing is held back.

## Update of 12 December 2026 (automated snapshot, interim1)

Tables extracted offline from the raw downloads that had finished, rebuilt player-by-year tables for the sources with builders, checked (price/secret/header scans, source audit at fetch time, full tests) and pushed by `research/bulk_stats/pipeline/pipeline.sh` at the owner's request (1039 changed files). Values as recorded; per-folder READMEs and `GAPS_1212.md` list sources, licences, checks and gaps.
