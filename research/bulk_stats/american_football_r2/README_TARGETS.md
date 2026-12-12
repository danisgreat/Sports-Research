# American football target competitions (9 Dec 2026): what was added to american_football_r2

Owner rule (9 Dec): original source first; where refused/unreachable use public GitHub mirrors/open datasets on raw.githubusercontent.com,
labelled source_type=workaround (SOURCES_TRIED.csv column `source_type`; WORKAROUND_FILES.csv lists each file with original provider,
mirror repo, retrieval date, licence). No github.com, no release redirects, no API, no derived tables.

## Original-source files (source_type=original)
- en.wikipedia.org /wiki/ pages (script reader ALLOWED): FBS and FCS season pages 2021-2026, conference season pages, ~1,630 FBS/FCS
  team-season pages (crawl running, manifest data_manifest_team_urls.txt), bowl and College Football Playoff pages 2021-22 to 2026-27,
  UFL 2024-2026, ELF 2023-2025, LFA 2023/2024/2026, USFL/XFL 2023-24, plus league/IFAF overview pages.
## Workaround files (source_type=workaround; original provider ESPN / CollegeFootballData; mirror sportsdataverse, CC BY 4.0)
- cfbfastR-cfb-data: cfb/{team_box,player_box,drives,linescores,schedules,pbp}/parquet/*_{2021..2026}.parquet
- cfbfastR-cfb-raw: cfb/schedules/csv/cfb_schedule_{2021..2026}.csv
- cfbfastR-data: player_stats/csv (play-level player involvement), rosters/csv, data/games_in_data_repo.csv
- Betting-named columns dropped by name before storage (pbp: gameSpread, overUnder, homeTeamSpread, etc.; see WORKAROUND_FILES.csv).
- Per-game ESPN JSON (cfbfastR-cfb-raw cfb/json/raw/{id}.json) NOT fetched: odds fields cannot be separated by name.
- Licence: maintainers state CC BY 4.0 for their processing; provider terms are not covered by it.
## Not obtainable
NFL play-by-play / player game stats (nflverse releases are on github.com, robots 403 = RULES_UNKNOWN; raw.githubusercontent has code only),
CFL box scores (cfl.ca, static.cfl.ca, api.cfl.ca unreachable/RULES_UNKNOWN), NCAA FCS box scores, GFL, X-League, official ELF/UFL/LFA sites
(RULES_UNKNOWN). No commit id is recorded for mirrors: it cannot be resolved without api.github.com.
## Resume
cd scripts && nohup ./run_targets_loop.sh >loop.log 2>&1 &     # Wikipedia crawl (resumable via RECEIPTS.csv)
python3 -I scripts/coverage_targets.py                          # rewrites COVERAGE_TARGETS.csv
## Follow-up 9 Dec (scripts/targets_crawl2.py, run_targets2.sh; finished DONE2)
Real Wikipedia titles found from saved overview pages: GFL = `<year>_German_Football_League` (2020-2026), German_Football_League_2, GFL2, German_Bowl_XL-XLII;
UFL = 2026_United_Bowl, 202x_UFL_championship_game; ELF successor 2026 pages; IFAF 2023/2025 + regional pages. X-League has no season articles on en.wikipedia
(overview/bowl pages only). No page exists for: German Bowl XLIII+, GFL2 seasons, 2025 LFA season, 2021 IFAF WC, ELF 2025 final (inline on season page).
FBS/FCS team-season crawl complete: 1633/1633 manifest URLs saved (status 200).
