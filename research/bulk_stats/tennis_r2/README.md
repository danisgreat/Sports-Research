# Tennis round 2: match statistics for round one's ATP/WTA tour-level singles (retrieved 6 December 2026)

Adds serve/return statistics to `../tennis/data/matches.csv` (30,555 matches) by joining on TennisExplorer match id
(`te_match_id`). Round one stays intact.

## Sources (ml.source_audit, script reader)
| source | host / path | script | gives | used |
|---|---|---|---|---|
| TML-Database (TennisMyLife), `Tennismylife/TML-Database/master/{2021..2026}.csv`, `ongoing_tourneys.csv` | raw.githubusercontent.com | NO_RULES_FILE | ATP matches in Sackmann format: aces, DFs, serve points, 1st in, 1st won, 2nd won, service games, BP saved/faced, **minutes** | yes |
| Match Charting Project, `JeffSackmann/tennis_MatchChartingProject/master/charting-{m,w}-matches.csv`, `charting-{m,w}-stats-*.csv` | raw.githubusercontent.com | NO_RULES_FILE | crowd-charted matches (ATP and WTA): aces, DFs, serve pts, 1st in/won, 2nd won, BP faced/saved, return pts/won, winners, unforced errors | yes |

Everything else tried is in SOURCES_TRIED.csv. All four Grand Slam sites, itftennis.com, tennislive.net, tennis.com,
stevegtennis.com and stats.tennismylife.org are not reachable from this container (proxy: no rule allows host) and
their robots answer is RULES_UNKNOWN, so they were refused. wtatennis.com pages are ALLOWED but carry no scores/stats
(they load from api.wtatennis.com, RULES_UNKNOWN). Sackmann's tennis_atp / tennis_wta / slam point-by-point repos are 404.
Licences: TML "educational, analytical and research purposes only, no commercial use"; MCP CC BY-NC-SA 4.0 (attribute
"The Tennis Abstract Match Charting Project"). Research use only.

## Tables (data/)
- `match_stats.csv`: one row per (TE match, source). Columns: tour, season, tournament, round, date, te_match_id,
  winner/loser name (TE), source, source_match_id, minutes (TML only), w_/l_ ace, df, svpt, 1stIn, 1stWon, 2ndWon,
  SvGms (TML only), bpSaved, bpFaced; return pts/won, winners, unforced (MCP only); score_te, score_source,
  score_agree, source_url. A match can have both a TML and an MCP row (2,641 matches).
- `_coverage.csv`: tour × season counts.
- Join: same players (full-name tokens from round one's players.csv, or TE short surname) within the tournament's
  window (TML: tourney week start −3 to +17 days; MCP: ±14 days, then ±1); ambiguous candidates resolved by set score.
  Walkovers excluded.

## Cross-checks
- Set scores, TML vs TennisExplorer: 13,088 of 13,124 agree (99.7%).
- Stats, TML vs MCP on the 2,641 matches in both (aces, DFs, serve points, 15,840 values): 91% identical, 98% within 2.
  MCP is hand-charted; prefer TML where both exist.

## Coverage (played matches of round one with stats)
| tour | season | played | TML | MCP | any | % |
|---|---|---:|---:|---:|---:|---:|
| ATP | 2021 | 2361 | 2358 | 301 | 2359 | 99.9 |
| ATP | 2022 | 2615 | 2610 | 585 | 2611 | 99.8 |
| ATP | 2023 | 2684 | 2678 | 587 | 2678 | 99.8 |
| ATP | 2024 | 2684 | 2676 | 616 | 2678 | 99.8 |
| ATP | 2025 | 2622 | 2611 | 534 | 2613 | 99.7 |
| ATP | 2026 | 2581 | 191 | 162 | 329 | 12.7 |
| WTA | 2021 | 2217 | 0 | 251 | 251 | 11.3 |
| WTA | 2022 | 2342 | 0 | 304 | 304 | 13.0 |
| WTA | 2023 | 2454 | 0 | 307 | 307 | 12.5 |
| WTA | 2024 | 2472 | 0 | 376 | 376 | 15.2 |
| WTA | 2025 | 2580 | 0 | 455 | 455 | 17.6 |
| WTA | 2026 | 2698 | 0 | 332 | 332 | 12.3 |

By tier, 2021-2026 together: WTA Grand Slams 681 of 3,036 (22%), WTA 1000 683 of 3,935, WTA 500 314 of 2,345,
WTA 250 333 of 5,357, WTA Finals 14 of 90. Duration (minutes) is filled for 12,748 ATP matches (TML only).

## Gaps and reasons
- **ATP 2026 after mid-January**: TML stopped updating GitHub (moved to stats.tennismylife.org: unreachable /
  RULES_UNKNOWN). Only MCP's charted matches (162). atptour.com refused (round one).
- **WTA all seasons**: no full source. api.wtatennis.com RULES_UNKNOWN; Grand Slam sites unreachable; Sackmann
  tennis_wta 404. Only MCP's charted sample (11-18%).
- Duration for WTA and for MCP-only matches; service games for MCP rows.
- Fox Sports does not carry tennis match statistics that would fill this (not requested; foxsports.com untouched).

## Files
raw/ (gzip bodies), RECEIPTS.csv, SOURCES_TRIED.csv, scripts/ (politefetch.py, fetch_tml.py, fetch_mcp.py,
build_stats.py), probe/ (two wtatennis.com pages with their own RECEIPTS.csv). Size about 20 MB.

## 9 December 2026 addendum: target-competition coverage
- COVERAGE_TARGETS.csv (rerun: `python3 -I scripts/coverage_targets.py`): every competition on the owner's tennis list (four Slams, ATP/WTA Finals, Masters 1000, WTA 1000, 500s, 250s, Davis Cup, BJK Cup, United Cup, Challenger, WTA 125, ITF) by season 2021-2026: results/stats counts and gaps. Counts only, no derived tables.
- New working source: en.wikipedia.org/wiki/ article pages (ml.source_audit script = ALLOWED; api.php, index.php, REST and Special:Export are BLOCKED and unused). `scripts/fetch_wiki.py` saves raw HTML (gz) of the season pages (ATP Tour, WTA Tour, ATP Challenger Tour, WTA 125, ITF, Davis Cup, BJK Cup, United Cup, Finals, Slams) and every linked event and singles-draw page, 2026 first, then 2025 ... 2021. Draw pages carry scores and rounds only (no serve/return statistics). Index of titles/urls: data/wiki_index.csv; log wiki_fetch.log; receipts in RECEIPTS.csv. Wikipedia text is CC BY-SA 4.0.
- Still no permitted source for ATP matches after 17 Jan 2026 or WTA matches beyond the Match Charting sample; Sackmann tennis_atp / tennis_wta / slam point-by-point re-probed 9 Dec: 404.
- Resume: `cd tennis_r2 && setsid nohup scripts/run_wiki.sh > /dev/null 2>&1 < /dev/null &` (cached pages are not refetched).
- 9 Dec 2026, source labelling and workaround search: data/SOURCE_LABELS.csv labels each file group (source_type original or workaround, original provider, mirror, revision, retrieved date, licence). The Wikipedia crawl is the only workaround in use; Match Charting and TML are original. No Sackmann fork, TML successor or other Sackmann-format dataset is reachable (see SOURCES_TRIED.csv). Added originals: Match Charting point-by-point (charting-{m,w}-points-2020s and 2010s) and the remaining aggregate stats files (ReturnDepth, ServeDirection, ShotDirection, ShotDirOutcomes, SnV, NetPoints) in raw/. en.tennistemple.com answered 403 (Cloudflare challenge) and is stopped.
