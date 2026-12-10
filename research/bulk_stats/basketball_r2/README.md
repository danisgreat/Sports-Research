# basketball_r2 (6 Dec 2026)
data/nbl_games.csv, nbl_team_box.csv, nbl_player_box.csv: fancrew (800 games; 2021-22 148, 22-23 154, 23-24 154, 24-25 159, 25-26 179, 26-27 5).
data/wiki_games.csv (3399 games with quarters/arena/attendance/officials where Wikipedia has boxes) and wiki_grid_results.csv (9380 final scores).
Cross-check NBL fancrew vs Wikipedia: 398 of 399 matched. See SOURCES_TRIED.csv. Box scores for the European leagues: no permitted source (gap).
Gaps: team/player box for all non-NBL leagues; quarter scores for most non-EL/ACB games; coaches everywhere; officials/attendance outside Wikipedia boxes; NBL 2026-27 from fancrew only 5 games (Wikipedia has 81).

## Addendum 9 Dec 2026 (target-competition pass; owner: original source first, workaround where refused)
Every receipt is labelled in SOURCE_INDEX.csv (source_type = original_allowed | reference_allowed | workaround | probe; original provider, mirror repo, branch/retrieval date, licence). SOURCES_TRIED.csv records the original-source refusals (audit 9 Dec 2026) and the workaround rows. COVERAGE_TARGETS.csv = per competition/season status. sdv_game_counts.csv = plain counts of saved games per file (no derived stats).

Workaround files (source_type=workaround), all in raw/sdv/ (gz parquet as published; no odds/fantasy columns present; sanitiser by name left everything intact):
- sportsdataverse/hoopR-nba-data (ESPN): NBA 2020-21 to 2026-27 schedules, team_box, player_box, pbp, shots, officials, game_rosters, rosters, standings, season stats.
- sportsdataverse/wehoop-wnba-data (ESPN): WNBA 2021-2026, same datasets.
- sportsdataverse/hoopR-mbb-data (ESPN): NCAA D-I men 2020-21 to 2026-27, same datasets.
- sportsdataverse/hoopR-nba-stats-data (NBA Stats): schedules and lineups 2021-2027 (raw/sdv/nbastats).
- sportsdataverse/ncaa-mbb-hoops-data (stats.ncaa.org): schedule, team_box, player_box, pbp, shots, lineups, rosters 2021-2027 (raw/sdv/ncaa_mbb; schedule 2026 and player_box 2026 sit under raw/probe3 because a probe fetched them first, RECEIPTS paths are authoritative). Mirror-computed columns exist in team_box (ortg, drtg, netrtg, o_poss, d_poss): saved as published by the mirror, not computed here.
Licence: CC BY 4.0 (LICENSE.md of each repo, saved in raw/probe3). The raw host exposes no commit id; ref = branch main, retrieved 2026-12-09. Data runs to 2026-12-07.
Not fetched: nba/betting_lines (odds), possessions/matchup_stints (derived; one possessions probe file sits in raw/probe3, unused), GitHub release assets (github.com RULES_UNKNOWN: injuries, depth charts).
Wikipedia raw pages added (wiki_pages.tsv, raw/wikipedia/): Greek Basket League, B.League, KBL, G League, NBA seasons, WNBA seasons/playoffs/Finals/Cup, NCAA tournament and season pages, FIBA Olympics/World Cup/EuroBasket/AmeriCup/AfroBasket and qualifier pages. Not parsed (no derived tables in this pass).
Refresh commands: see run_sdv.sh / run_sdv2.sh in scripts (resumable via RECEIPTS; use refetch for 2026-27 files).

## Addendum 2 (9 Dec 2026, after owner allowlisted original hosts)
Re-audit: www.bleague.jp and www.fiba.basketball are ALLOWED (original sources, now downloading); basketball.eurobasket.com ALLOWED but box pages live on www.eurobasket.com (RULES_UNKNOWN, not allowlisted) and subscription-gated. euroleague.net: HTTP 429 on robots -> stopped (STOPPED_HOSTS.txt). acb.com and bsl.org.tr: URLError even after allowlist (retried once). kbl.or.kr: no robots rules (HTML shell) = RULES_UNKNOWN. nba.com, wnba.com, basketball-reference.com, asia-basket.com: BLOCKED for AI agents by robots.
Running (detached, resumable): scripts/run_bleague.sh (log bleague_crawl.log, index bleague_index.tsv; raw/bleague/schedule/*) and scripts/run_fiba.sh (log fiba_crawl.log; raw/fiba/events, raw/fiba/history). Raw HTML only. B.League box scores and FIBA box scores are NOT in the page HTML (loaded from unaudited feeds), so only results/scores/venues come from these originals.

## Addendum 10 Dec 2026 (freshness refresh to 9 Dec; owner: data cutoff 9 Dec 2026)
- Stopped host: en.wikipedia.org (HTTP 429 in the tennis crawl, 9 Dec) is on the shared STOPPED_HOSTS list; added to STOPPED_HOSTS.txt here. The wiki_crawl*.py scripts must not run; saved Wikipedia pages are kept; Wikipedia-only gaps are recorded as blocked.
- Mirror refresh (source_type=workaround, sportsdataverse, CC BY 4.0): all 2026-27 files re-read (scripts/refresh_current2.py, log refresh_20261210.log; ETag had changed). NBA completed games 342 to 2026-12-08; NCAA D-I men 2069 (ESPN) / 2072 (stats.ncaa.org) to 2026-12-08. The mirror lags about one day: 9 Dec games are not in it (NBA 9 Dec games: Fox crawl). Previous copies: raw/sdv_prev_20261209/. WNBA 2026 and 2025-26 NBA/NCAA are final (last games 2026-10-29, 2026-06-13, 2026-04-06).
- NBL 2026-27: nbl.com.au sitemap now lists 165 men matches (it listed few on 6 Dec); fancrew pages for 84 slugs fetched; data/nbl_games.csv, nbl_team_box.csv, nbl_player_box.csv regenerated (877 games; 2026-27: 83 with box scores, last 2026-12-09). Older tables in data_prev_20261209/. scripts/nbl_refresh_1210.py.
- B.League (www.bleague.jp, original): Dec month and day pages 5-9 Dec re-read; index bleague_index.tsv has 2026-27: B1 253, B2 293, B3 36 listed games (to 2026-12-07 / 12-09 / 12-06). FIBA (www.fiba.basketball, original): all 69 event /games pages re-read (raw/fiba/events; old copies raw/fiba/events_prev_20261209). scripts/refresh_bleague_fiba.py.
- Still no permitted source: EuroLeague/EuroCup (euroleague.net stopped), ACB, BSL, Greek, KBL, G League box scores; see SOURCES_TRIED.csv. Fox Sports NBA box pages: crawl in fox_r2 (plan_priority_bbhfb_dec9.tsv); Fox pages for ids beyond 9 Dec are pre-game pages and are not results.
- COVERAGE_TARGETS.csv regenerated by B/coverage_targets_bhf.py from the files.

## Addendum 10 Dec 2026 (gap fill on newly reachable hosts; raw only, no derived tables yet)
- NBA G League: stats.gleague.nba.com (league's own stats host, robots ALLOWED per full URL). scripts/dl_gleague_1210.py (log gleague_dl_1210.log): leaguegamelog team+player lines 2021-22 to 2026-27 (Regular Season, Playoffs, Showcase), then boxscoretraditionalv2 + boxscoresummaryv2 per game, newest first. 2026-27 regular season returned 0 rows at fetch time (only Showcase games, 176). SeasonType "PlayIn" returns the same rows as "Showcase" (parameter ignored); deduplicate by GAME_ID. gleague.nba.com pages are client-rendered shells; cdn.nba.com is RULES_UNKNOWN (refused).
- Liga ACB: live.acb.com game pages by numeric id (robots ALLOWED), scripts/dl_acb_1210.py (log acb_dl_1210.log). Found ids 105375+ (2026-27, from 26 Sep 2026) and around 104500 (2025-26). 2021-22 to 2024-25 ids are not on the new site (gap). acb.com calendar is a shell for the current edition only.
- Not usable: stats.ncaa.org (403), euroleague.net (refused), cdn.nba.com. zenodo.org: /api and /search disallowed, no dataset found.
