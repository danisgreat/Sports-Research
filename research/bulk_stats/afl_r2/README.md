# AFL (Australian rules football) round 2 (started 9 December 2026)

New sport, nothing before this folder. Raw pages only (gzip in raw/, hashes in RECEIPTS.csv); no derived tables.

## Working sources (script audit ALLOWED / NO_RULES_FILE)
- afltables.com (NO_RULES_FILE): AFL season page (every game, quarter scores, venue, crowd), season player-stats and crowds
  pages, and every game page (quarter scores, field umpires, scoring progression, full player lines: KI MK HB DI GL BH HO TK
  RB IF CL CG FF FA BR CP UP CM MI 1% BO GA %P, both teams). Seasons 2026 down to 2021. Script scripts/crawl_afltables.py,
  launcher run_afltables.sh, log afltables.log, index data/afltables_games_index.csv.
- en.wikipedia.org (/wiki/ pages only; /w/api.php is BLOCKED): season articles for AFL, AFLW (incl. 2022 season 7), VFL, VFLW,
  SANFL, WAFL, WAFLW, QAFL (2023-26), NTFL (2020-21 to 2025-26), Tasmanian State League 2021, SANFLW 2021, plus general
  articles (Talent League, AFL International Cup, etc.). Script scripts/crawl_wikipedia.py, index data/wikipedia_pages_index.csv
  (every title tried with its HTTP status).

## Workaround files (source_type=workaround; owner rule: original first, mirrors only to fill gaps, never bypass a block)
- github.com/akareen/AFL-Data-Analysis via raw.githubusercontent.com (branch main; commit sha not retrievable because
  api.github.com is RULES_UNKNOWN; retrieved 2026-12-09; licence MIT, Copyright 2023 Adam Kareen). Original provider:
  afltables.com. Saved: LICENSE, README.md, data/matches/matches_2021..2025.csv (quarter scores, venue, crowd; 2025 file is
  partial, 2026 file does not exist). Listed in data/workaround_index.csv (source_type column). AFL Tables itself is reachable,
  so these are a cross-check and fallback, not the primary data. The mirror's odds files were never requested.
- No GitHub or other mirror was found for AFLW, VFL, VFLW, SANFL, WAFL, Talent League etc.; footywire (the original for AFLW
  match stats) is challenge-blocked and is not bypassed. fitzRoy has no data files. Other mirror repos cannot be searched
  (api.github.com and github.com are RULES_UNKNOWN), so none were guessed.

## Not usable (see SOURCES_TRIED.csv, STOPPED_HOSTS.txt)
- footywire.com: Cloudflare Turnstile challenge (503) on match list and match statistics: stopped, not worked around.
- afl.com.au pages carry no match data (loaded from RULES_UNKNOWN API hosts); aflapi/api.afl.com.au, Squiggle, VFL, SANFL,
  WAFL, Talent League, QAFL/NTFL, AFL International Cup sites: RULES_UNKNOWN. espn.com.au: BLOCKED.
- akareen/AFL-Data-Analysis (GitHub): same upstream as AFL Tables and ships odds files; not used.

## Gaps
- AFLW, VFL, VFLW, SANFL, WAFL, WAFLW, QAFL, state leagues: season articles only (results/ladders/finals as Wikipedia
  publishes them); no per-game player/team stats from any permitted source.
- Coates Talent League, Talent League Girls, SANFLW 2022-26, TSL 2022+, AFL International Cup editions: no Wikipedia season
  pages found (404 on title variants) and the official sites are RULES_UNKNOWN: no permitted source.

## Coverage
See COVERAGE_TARGETS.csv (regenerate with `python3 -I scripts/coverage_targets.py`, counts files saved only).
Resume downloads: `cd <this folder> && nohup ./run_afltables.sh >/dev/null 2>&1 &` (idempotent; skips saved URLs).
