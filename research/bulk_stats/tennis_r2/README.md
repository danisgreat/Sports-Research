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

## 10 December 2026 addendum (data cutoff 9 Dec 2026; owner: keep all raw data)
- **en.wikipedia.org is a HARD STOP** (HTTP 429, 9 Dec). No tennis or AFL script requests it any more: scripts/run_wiki.sh, scripts/fetch_wiki.py (and afl_r2/run_wikipedia.sh, afl_r2/scripts/crawl_wikipedia.py) exit immediately; run_wiki.sh stays commented out in ../resume_all.sh. The 3,824 Wikipedia raw pages already saved on 9 Dec are kept (workaround, CC BY-SA 4.0, labelled in data/SOURCE_LABELS.csv). Also stopped: en.tennistemple.com (403). See STOPPED_HOSTS.txt.
- **Freshness (data/FRESHNESS.csv, last match date saved per class and season)**: round-one results (TennisExplorer) run to the 2026 ATP Finals final on 22 Nov 2026 and the WTA Finals on 15 Nov 2026 (US Open 13 Sep ATP / 12 Sep WTA; Wimbledon 12 Jul; Roland-Garros 7 Jun; Australian Open 1 Feb); Davis Cup finals week to 29 Nov 2026, BJK Cup to 22 Nov 2026, United Cup 2026 (Jan) to 11 Jan. Serve/return STATS are much older: TML-Database ends 17 Jan 2026 (re-fetched 10 Dec: byte-identical, no newer file; ongoing_tourneys.csv is the Australian Open R1-R2); Match Charting Project (re-fetched 10 Dec, files changed) has charted matches to 29 Nov 2026 (937 in 2026).
- **Mirror refresh** (scripts/refresh_mirrors.py, log refresh_mirrors.log, data/REFRESH_LOG.csv): new copies in raw/refresh_20261210/ next to the old ones (nothing overwritten); TML unchanged, Match Charting changed.
- **New working source for lower tiers (workaround, results only)**: TennisExplorer calendar + tournament pages (www.tennisexplorer.com, audit ALLOWED, odds cells removed before storage) for everything round one left out: ATP Challenger, WTA 125 (inferred: prize 100-130k, draw 32), ITF women (TennisExplorer has no ITF men calendar), Davis Cup, BJK Cup, United Cup, other events. Script scripts/fetch_te_lower.py, detached launcher scripts/run_te_lower.sh, log te_lower.log (resume: `../resume_all.sh`, line `tennis_te_lower`). Tables data/te_lower_events_<year>.csv and data/te_lower_matches_<year>.csv are rebuilt from the cached raw pages (`TE_PARSE_ONLY=1 python3 -I scripts/fetch_te_lower.py <years>`, no network; coverage_targets.py does this). Scores, rounds, dates only: no serve/return statistics exist in this source. Order: 2026, 2025, 2024, 2023, 2022, 2021. Counts in COVERAGE_TARGETS.csv are of what is saved at the time of the last run of scripts/coverage_targets.py.
- Still no permitted source for: ATP matches' serve/return stats after 17 Jan 2026 (except charted matches), WTA stats beyond charted matches, ITF men results, official feeds (atptour, itftennis, wtatennis API, daviscup, billiejeankingcup, unitedcup, Slam sites: RULES_UNKNOWN or refused by the network).
- COVERAGE_TARGETS.csv regenerated 10 Dec with `python3 -I scripts/coverage_targets.py` (previous version kept as scripts/coverage_targets_v1_9dec.py).

## 10 December 2026, gap-fill with the newly reachable official hosts (container network opened)
- **WTA official public JSON, api.wtatennis.com (robots NO_RULES_FILE, no key/login; the endpoints wtatennis.com's own pages call). source_type=original.** `scripts/fetch_wta_api.py` (launcher `scripts/run_wta_api.sh`, log `wta_api.log`, raw + `RECEIPTS.csv` in `official_1210/`, a separate folder so the running TennisExplorer crawl's RECEIPTS.csv is untouched). Endpoints: `/tennis/tournaments/?page&pageSize=100&excludeLevels=ITF&from&to` (tournament list), `/tennis/tournaments/{id}/{year}/matches` (every match of the event: round, singles/doubles/mixed, qualifying flag, players with ids/countries/seeds, set scores and tie-breaks, `MatchTimeTotal` duration, state), `/tennis/tournaments/{id}/{year}/matches/{MatchID}/stats` (whole match and per set: aces, double faults, 1st serve points played/won, total points won on serve, break points played/converted, service games, points won). 2026: 123 tournaments (WTA 1000/500/250/125, Grand Slams, United Cup, Finals), 8,389 matches listed. Order of work: 2026 then 2025..2021; main-draw singles stats, then qualifying singles, then doubles, then ITF-level lists. One connection, 2.2 s between requests, resumable (cached URLs are not refetched; 404s are not retried). Status is in COVERAGE_TARGETS.csv rows "WTA official API".
- Davis Cup / Billie Jean King Cup / United Cup (www.daviscup.com, www.billiejeankingcup.com, www.unitedcup.com, all ALLOWED): the public pages are Next.js shells that carry team nominations only; ties, rubbers and scores load client-side from hosts that are not permitted, so no tie results or stats came from them (raw pages for 2026 and 2025 stages saved in `official_1210/raw`, rosters only). United Cup 2026 is in the WTA feed instead (tournament group 2084); BJK Cup is not in the WTA feed. Davis Cup men's rubbers stay with TML + TennisExplorer.
- **STOPPED www.wtatennis.com** (HTTP 403 on a guessed, non-existent script path while reading the page's own JS); STOPPED_HOSTS.txt. The API host api.wtatennis.com was not affected.
- zenodo.org: robots BLOCKED_FOR_AI for /search and /api: not fetched. ATP serve/return stats after 17 Jan 2026 still have no permitted source (atptour.com, tennis-data.co.uk, itftennis.com refused).

## 10 Dec 2026: WTA official API raw-extract tables (data/wta_*)
Source: api.wtatennis.com JSON (robots NO_RULES_FILE, source_type=original), raw + RECEIPTS in `official_1210/`. Built offline by
`python3 -I scripts/extract_wta.py` (no network; re-runnable while `fetch_wta_api.py` is still downloading: only files whose RECEIPTS row
says HTTP 200 and whose decompressed sha256 matches the receipt are read). Values as recorded, snake_case names, source ids kept, cutoff 2026-12-09
(match `MatchTimeStamp` date, tournament `startDate`). No odds/price/fantasy fields exist in this feed. Counts as of the 21:5x UTC run on 10 Dec.
- `data/wta_tournaments.csv` (635 rows): one row per tournament (group id, year, start date) from the tournament list pages (2021-2026 non-ITF; 2026 also with ITF, 79 ITF events)
  plus match-list headers. Columns: tournament_group_id/name/level, year, title, start/end date, surface, in_outdoor, city, country, singles/doubles draw size,
  prize_money (+currency), live_scoring_id, level, status, winner_singles_player_id/name/seed, winner_doubles_player_ids/names/seed (`;` within a pair), source_url, retrieved_at.
- `data/wta_matches.csv.gz` (35,848 rows, 555 match-list files): every match of every event list: tournament_group_id, tournament_year (from the URL), then all API fields:
  event_id, event_year, match_id, draw_match_type (S/D/X), draw_level_type (M main, Q qualifying, X), round_id, match_state (F/P/U/C), match_time_stamp,
  match_time_total, num_sets, score_sys, winner, result_string, score_string, score_set1..5_a/_b, score_tb_set1..4, players A/B (+A2/B2 for doubles: id,
  first/last name, country), seed_a/b, entry_type_a/b, court/date_seq/serve/point/message/last_updated and the rare scheduling fields, source_url, retrieved_at.
  Not kept: `BinPacketBase64` (opaque base64 live-scoring packet). `event_id` differs from `tournament_group_id` for 7,262 matches (as given).
- `data/wta_match_stats.csv.gz` (98,928 rows): one row per match x side (A/B) x set, `set_num` 0 = whole match as the API gives it. Columns: tournament_group_id,
  tournament_year, event_id, event_year, match_id, draw_match_type, draw_level_type, player_id, player_id2 (copied from the match list), set_num, set_time,
  side, score (that side's games in the set), score_tb, then the API stats with the a/b suffix removed: aces, dblflt, ptswon1stserv, ptsplayed1stserv,
  ptstotwonserv, totservplayed, breakptsconv, breakptsplayed, servgamesplayed, pts1stservlost, totptswon, acesss; source_url, retrieved_at.
- Stats coverage (matches with stats / main-draw singles listed): 2026 4,547/4,573 (+81 qualifying, 3 mixed, 1 doubles), 2025 4,086/4,110, 2024 3,046/3,064,
  2023 2,877/2,904, 2022 934/2,554 (download in progress), 2021 0/2,370 (not yet requested). 15,575 matches with stats in total; 102 stats files were empty lists.
- Known gaps: qualifying, doubles and 2021-2022 stats still downloading (rerun the extractor when `wta_api.log` says ALL DONE); ITF match lists not yet fetched;
  Davis Cup / BJK Cup / United Cup official pages hold rosters only (no table).
- TennisExplorer lower tiers already have tables (`data/te_lower_events_<year>.csv`, `data/te_lower_matches_<year>.csv`, results only, odds cells removed;
  rebuild `TE_PARSE_ONLY=1 python3 -I scripts/fetch_te_lower.py`); they carry source_url but no retrieved_at column.

## Addendum 11 Dec 2026: Grand Slam 2026 official match-feed extract tables (source_type=original, robots ALLOWED)
Built from raw files only (no network) by `python3 -I scripts/extract_slams.py [usopen|wimbledon|rolandgarros]` (about 15 seconds; helper scripts/nuxtjs.py is a non-evaluating parser for the Roland-Garros Nuxt payload, nothing from raw/ is executed). Raw: raw/usopen_1210/ (712 singles matches), raw/wimbledon_1210/ (713), raw/rg_1210/ (254 pages SM001-127, SD001-127; SM003 is stored as .clean.gz). Values as recorded (lists such as speeds kept as compact JSON text), snake_case names, source ids kept, provenance source_file/source_url/retrieved_at from each folder's RECEIPTS.csv. Banned columns (odds, price, spread, ticket, fantasy, prediction): none exist in these feeds (checked by name on every column and every stat key). The win-factor and match-insight feeds were never downloaded. Cutoff 2026-12-09: nothing dropped.
- The three `*_matches` tables share one 98-column header and the three `*_match_stats` tables one 14-column header, so they can be unioned (columns a feed does not have are empty; `tournament` = us_open / wimbledon / roland_garros, `season` 2026).
- `usopen2026_matches.csv` 712 rows, `wimbledon2026_matches.csv` 713, `rolandgarros2026_matches.csv` 254. One row per singles match, every event in the feed (main draws, qualifying, juniors, wheelchair, quad, Wimbledon 14&U, one US Open exhibition). Columns: match_id, event_name, event_code (the schedule feed's code, e.g. MS) and stats_event_code (the stats feed's own letter), round_code/name, court, tourn_day, day_label, match_date (ISO date read from the feed's own day label, season 2026; Roland-Garros from dateSchedule), epoch_ms (feed epoch of the match record), duration ("4:53"; Roland-Garros duration_minutes), status/status_code, stats_level, winner (1 or 2), server, upset, umpire (Roland-Garros), team1_/team2_ player_id (feed ids such as atpz355; Roland-Garros numeric id), names, nation, seed, entry_status, total_sets_won, won (plus ranking, ranking_double, short_name, sex, end_cause for Roland-Garros; challenges_available/used for Wimbledon), set1..set5 games and tiebreak for each team, set durations in minutes (US Open, Wimbledon), stats_feed_sets_raw (the stats feed's own set list as JSON), sets_won_raw and game_score_raw (the feeds' arrays, kept unparsed because their meaning is not documented).
- Set scores come from the schedule (day) feed: a deciding match tie-break appears there as a third "set" such as 10-7 (the stats feed prints it as 1-0 with a 10-7 tiebreak), and a set without tiebreak has an empty tiebreak (the stats feed prints "0").
- `usopen2026_match_stats.csv.gz` 639,958 rows, `wimbledon2026_match_stats.csv.gz` 673,334, `rolandgarros2026_match_stats.csv.gz` 22,236. One row per match x scope (match, or set with set_no) x team_no (1 or 2) x stat, with player_id. IBM-run feeds (US Open, Wimbledon): stat_group = base_stats, serve_stats, return_stats, rally_stats, dss (serve speed and placement groups), serves, distance_run; `stat` is the feed key (t_ace, t_f_srv_in, t_w, ...), value as given (speeds and distances are JSON pairs such as ["221 KMH","137 MPH"]). Roland-Garros: stat_group = statistics (aces, break_point, double_faults, first_serve_rate_in, net_points_won, return_points, total_points_won, unforced_errors, win_rate_on_first_serve, win_rate_on_second_serve, winners) and service_statistics (fastest, when present), value as printed ("51/80 (64%)"), label = the page's label.
- Counts and checks: the main draws have 127 matches each (US Open MS 127, WS 127; Wimbledon 127 / 127; Roland-Garros 127 / 127); qualifying 112 per tour at the US Open and Wimbledon (a 128 qualifying draw); juniors 63 per sex; wheelchair 15 / quad 7 or 15. Completed matches (status D): in all 698 US Open and 705 Wimbledon matches the sets won from the set scores equal total_sets_won (match tie-breaks, 19 and 25, are not counted as sets) and the set winner equals the feed's winner; Roland-Garros: the feed's set-winner flags agree with the games in all 254. Retired, walkover and default: US Open 13 E + 1 F, Wimbledon 7 E + 1 G, Roland-Garros 10 "r." and 3 "w/o.". In both IBM feeds the per-set aces sum to the match aces for all 2,848 team records. The stats feed and the schedule feed agree on set count except 3 US Open retirements where the stats feed lists an unplayed 0-0 set.
- Not parsed or empty: the US Open match with stats_level N has no stats (0 rows); Roland-Garros SM002, SM043 and SM048 (walkovers) have no statistics (0 rows) and SM048 has no match_date; US Open also has a stray raw file completed_matches_matches_1701.json (a copy of the final), not used. Doubles and mixed matches were not downloaded. Roland-Garros player image, news and sponsor fields in the page were ignored.

## Extra fields (12 Dec 2026)
Raw-only fields found in the saved files and added as NEW tables (existing tables untouched; earlier files copied in `data_prev_extra_1212/`; the WTA raw files were not touched, only `extract_wta.py` was re-run). Extraction only, values as recorded, no derived statistics. Every row carries provenance (source_url / source_file / retrieved_at, from RECEIPTS.csv; the newest receipt per URL is used, so the 10 Dec refresh copies win). Nothing dated after 2026-12-09 is kept.
Rebuild: `cd tennis_r2 && python3 -I scripts/extract_tennis_extra.py` (about 65 s), `python3 -I scripts/extract_slams_extra.py` (about 4 s), `python3 -I scripts/extract_wta.py` (about 20 s).

| table | rows | content |
|---|---:|---|
| tml_matches (.gz) | 14,884 | TML-Database match files as published (all columns); dedupe key (tourney_id, match_num, winner_id, loser_id) as in build_stats.py; latest tourney_date 20260121 |
| tml_players | 7,643 | TML player file as published |
| mcp_matches (.gz) | 12,428 | Match Charting Project match list (ATP + WTA, `tour` column) |
| mcp_stats_Overview, KeyPointsReturn, KeyPointsServe, NetPoints, Rally, ReturnDepth (2 parts), ReturnOutcomes (2 parts), ServeBasics, ServeDirection, ServeInfluence, ShotDirOutcomes, ShotDirection, SnV | 89,294 / 99,374 / 99,376 / 96,710 / 159,202 / 443,513 / 512,711 / 74,531 / 74,531 / 49,695 / 281,549 / 98,336 / 61,067 | all 14 charting stat files (men and women headers verified identical) |
| mcp_points_2010s (2 parts), mcp_points_2020s (3 parts) | 535,887 / 971,755 | point-by-point charting records |
| slams2026_day_feed_matches | 1,944 | US Open and Wimbledon 2026 day feeds (956 and 988 matches, incl. doubles partner fields and set scores; `in_singles_table` flags the 712 + 713 matches that are also in the singles tables) |
| slams2026_event_days | 39 | event day list |
| rolandgarros2026_match_extra | 254 | umpire names/country, match url, player card url, wheelChair/hasService flags, set winner and in-progress flags, labels |
| wta_tournament_winners | 11,491 | long form singles and doubles champions per WTA tournament (player id, names, country code, birth date, seed) |
Licence: Match Charting Project data are CC BY-NC-SA 4.0 (credit: The Tennis Abstract Match Charting Project, Jeff Sackmann). TML-Database is used as published on GitHub.
Skipped: WTA tournament announcements.draws/players (null in all 3,891 tournaments, so no table); images, logos and branding blocks of the slam pages; betting-like or model fields (none present in these sources). WTA matches and match_stats keys were already fully tabled; US Open and Wimbledon singles statistics sections were already fully tabled.
Checks: MCP headers men = women for all file kinds; Overview set rows vs Total row, 24,776 player-matches compared, 14 differ in the source (as recorded); Overview serve points vs counts in the point files, 19,692 compared, 1,403 differ in the source (as recorded); TML matches vs match_stats TML rows: 13,124/13,124 equal on minutes, aces, serve points; day feed: for Completed matches the sets won computed from the set scores equal total sets won, 1,914 checked, 0 differences (statuses Completed 1,914, Retired 22, Walkover 7, Default 1); day feed vs singles tables: 712 + 713 matched, only team1/2 total sets won differ in 19 + 25 rows (as recorded); WTA winners vs wta_tournaments: 3,891/3,891 singles winners equal (13 winners without country code). Hand spot-check 20 random records per group: TML 20/20, MCP 20/20, day feed 20/20, WTA winners 20/20. Largest new file 5.8 MB (compressed parts).

## Gap fill (12 Dec 2026)
Research log: GAPS_1212.md; attempts in SOURCES_TRIED.csv (rows marked `[1212]`); labels appended to data/SOURCE_LABELS.csv. Cutoff 2026-12-09. Existing tables untouched (only rows appended to SOURCE_LABELS.csv). Raw is never committed. Rebuild everything offline: `python3 -I scripts/extract_tml_site_1212.py; python3 -I scripts/extract_sackmann_hf_1212.py; python3 -I scripts/extract_slams_archive_1212.py; python3 -I scripts/coverage_new_1212.py`.

**Sources**
- TML's own site, `https://stats.tennismylife.org/data/*.csv` (robots Allow /, Disallow /api/; only /data files fetched; source_type=original; script scripts/dl_tml_site_1212.py, raw/tml_site_1212). The GitHub TML repo stopped on 21 Jan 2026 because the project moved to this site. Terms printed on the site: personal, educational and non-commercial research use only; redistribution or resale of the raw CSV files is not authorised. Keep raw private; decide before publishing `data/tml_site_*` (they are verbatim rows).
- Sackmann data via the Hugging Face mirror `Aneeshers/tennis-sackmann-archive` (revision 8ac86f7c...; source_type=workaround because the original repos answer 404; licence CC BY-NC-SA 4.0 read from the dataset LICENSE; provider Jeff Sackmann / Tennis Abstract; raw/hf_sackmann_1212, script dl_hf_sackmann_1212.py).
- US Open official feeds 2022-2025 and 2026 doubles/mixed (raw/usopen_1212; dl_usopen_days_1212.py, dl_usopen_matches_1212.py) and Roland-Garros match pages 2021-2025 plus 2026 doubles (raw/rg_1212; dl_rg_archive_1212.py); source_type=original. US Open 2021 feeds answer 404. Wimbledon 2021-25: HTTP 403 on the first request, host stopped.

**Tables (data/, per-match player rows: serve stats are per side in the winner/loser columns)**
| table | rows | key columns |
|---|---:|---|
| tml_site_atp_<2021..2026> | 17,497 | tourney_id, match_num, winner_id, loser_id, round (+ w_/l_ ace, df, svpt, 1stIn, 1stWon, 2ndWon, SvGms, bpSaved, bpFaced, minutes) |
| tml_site_challenger_<year> | 35,558 | same |
| tml_site_wta_<year> | 15,872 | same (WTA ids = Sackmann WTA ids) |
| tml_site_atpquali_<year> | 7,860 | same |
| tml_site_ongoing | 100 | Next Gen RR 9 Dec (4) and Challenger R32 of the week of 7 Dec (96); later rounds dropped because the file has only the week start date |
| tml_site_players | 12,939 | id (= TML winner_id/loser_id), birthdate, height, hand, ioc |
| sackmann_atp_<year>, sackmann_wta_<year> | 16,105 / 14,780 | tourney_id, match_num, winner_id, loser_id (2026 files end in January) |
| sackmann_atp_qual_chall_<year> | 56,740 | Challenger (level C) and ATP qualifying; serve stats ~99% |
| sackmann_atp_futures_<year> | 88,988 | ITF men; serve stats only 2025 (97%) and 2026 (100%) |
| sackmann_wta_qual_itf_<year> | 160,487 | WTA qualifying, WTA 125 and ITF women; serve stats 7% in 2021-24, 98% in 2025-26 |
| sackmann_players_atp / _wta | 66,912 / 70,571 | player_id, dob, hand, height, ioc |
| sackmann_slam_matches; sackmann_slam_points_<year>_<slam>_<event> | 3,909; 674,888 points (28 files) | match_id, PointNumber (US Open and Wimbledon 2021-24, AO and RG 2021; singles, doubles, mixed); Momentum and TurningPoint columns dropped |
| usopen_archive_matches / _match_stats (2 parts) | 2,131 / 1,906,654 | match_id + year; stats long form: match_id, year, scope, set_no, team_no, player_id, player_id2, stat_group, stat, value |
| rolandgarros_archive_matches / _match_stats | 1,997 / 163,008 | same layout |
| coverage_new_sources_1212.csv, coverage_tml_site_1212.csv | | competition class x year counts; share of round-one TennisExplorer matches found with stats |
| te_lower_events_without_matches_1212.csv | 51 | events listed by TennisExplorer with no match rows |

**Result.** ATP tour serve stats for 2026 rose from 12.7% to 99.8% of round-one's played matches (coverage_tml_site_1212.csv); WTA 2026 93%; Challenger 2021-26 98-99% with stats; ITF men/women with serve stats from 2025.

**Checks**
- Internal (serve stats): service points, first serves in, points won, break points saved/faced, aces, double faults: no violations in 17,497 ATP, 35,558 Challenger, 15,872 WTA, 7,860 qualifying rows (12 rows have a null cell).
- TML site vs older GitHub TML copy, ATP 2021-25: 14,318 identical, 344 differ (site is the later revision; 263 of them in minutes), 5 site-only.
- TML site WTA vs WTA official API (aces, double faults, service points, 1st in/won; 9,610 matches, 76,880 values): 98.8% identical.
- Challenger, TML site vs Sackmann mirror: 27,502 matches compared, 99.86% identical stat lines (38 differ).
- ATP tour, Sackmann mirror vs TML site 2021-25: 12,106 identical, 85 differ.
- US Open official aces vs TML site (singles, ATP + WTA): 989 of 1,004 equal; Roland-Garros: 1,236 of 1,250.
- Sackmann point-by-point aces vs US Open official aces, singles 2022-24: 653 of 669 equal.
- Official feeds: US Open per-set aces sum to match aces for all 4,250 team records with values (6 null skipped); completed matches 1,607, sets-won check 4 exceptions (2025 mixed doubles 5103/5104/5107/5108: the feed gives total sets won 0-0, as recorded). Roland-Garros: set-winner flags agree with games in all 1,997 matches.
- Random re-read from raw, 20 per group: tml_site 20/20, sackmann matches 20/20, sackmann points 20/20, usopen_archive stats 20/20, rolandgarros_archive stats 20/20 (scripts/verify_random_1212.py).

**Still missing and why**: ATP tour-level doubles stats (no permitted source: Sackmann doubles end 2020; atptour.com RULES_UNKNOWN); Wimbledon official feeds 2021-26 (403, host stopped; ATP and WTA serve stats exist from TML/WTA API); Australian Open official stats (prod-scores-api RULES_UNKNOWN); US Open 2021 official feed (404); official Wimbledon 2026 doubles; ITF men serve stats 2021-24 and ITF women 2021-24 (93% missing: not in any permitted source; itftennis.com refused; WTA API ITF lists are empty); Davis Cup rubbers 2022, 2023, 2025 early rounds without stats in TML; Laver Cup 2021-23; Tokyo Olympics 2021; slam point-by-point beyond 2024 (and AO/RG after 2021); TML data after 9 Dec; Hopman Cup was not played. Newly stopped host: www.wimbledon.com.
Not used: www.tennisabstract.com / tennisabstract.com (AI crawlers blocked by the site), github.com (RULES_UNKNOWN).
