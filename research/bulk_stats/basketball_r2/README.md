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
