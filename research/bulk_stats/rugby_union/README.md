# Rugby union bulk stats (downloaded 2026-12-06)

Seasons: club leagues 2021-22 to 2025-26 plus 2026-27 to date (5 Dec 2026); southern hemisphere and tests 2021-2026.
One source for every competition: RugbyPass (www.rugbypass.com, owned by World Rugby), because its match-centre pages give
results, line-ups, scoring events with minutes, team stats and player stats in one page (embedded JSON).

## Sources and access-check answers (ml.source_audit)
| host | paths | claude_agent | script (bulk reader) | used? | requests |
|---|---|---|---|---|---|
| www.rugbypass.com | /<comp>/fixtures-results/ (GET, and the page's own season-filter POST), /live/<pair>/?g=<id> match centre, /sitemap*.xml, /llms.txt, /robots.txt | ALLOWED | ALLOWED | yes | 3,952 receipted (all 200) |
| www.ultimaterugby.com | /, /league, /match/... , /match/.../lineup, /chart, /commentary | ALLOWED | ALLOWED | no: gives only score, date and line-up names/positions (no half-time, referee, scorers, stats) and no route to past seasons | ~10 exploratory (raw/_exploratory_probes) |
| www.espn.com.au | /rugby/... (match, lineups, matchstats, results) | ALLOWED | BLOCKED (robots.txt disallows anthropic-ai, GPTBot, ChatGPT-User); /rugby/scoreboard BLOCKED for every reader | **no: refused, 0 requests** | 0 |
| eu-cdn.rugbypass.com (site JS bundle) | | RULES_UNKNOWN | RULES_UNKNOWN | refused (one curl attempt was made before reading the audit answer; the proxy refused it and nothing was received) | 0 bodies |
| en.wikipedia.org /w/api.php | | BLOCKED | BLOCKED | refused | 0 |
| premiershiprugby.com, unitedrugby.com, sixnationsrugby.com, super.rugby, lnr.fr, epcrugby.com, therugbychampionship.com, rugbyworldcup.com, espnscrum.com, espn.co.uk, statbunker, allrugby, itsrugby, planetrugby, bbc.co.uk, flashscore, sofascore, rugbydatabase.co.nz | | RULES_UNKNOWN (session network refused them) | RULES_UNKNOWN | refused | 0 |

- One connection per host, >= 1.5 s between requests, generic User-Agent. No 403/429 met.
- Every response body used is in raw/ (gzip) and listed in RECEIPTS.csv. POST bodies are keyed as "<url>#POST:<fields>".
  The season-filter POST sometimes answered with the HTML page instead of JSON; those answers are kept in raw/ but were
  retried (60 s apart) until the JSON came.
- raw/_exploratory_probes/: ~30 bodies fetched by hand with curl while working out the sites (RugbyPass, Ultimate Rugby); not used for any CSV.
- Odds / predictions: RugbyPass pages carry fan-vote fields (winVotes, voteHomeWin, voteAwayWin, userVoted*) and an "expert" UI flag.
  The parser reads only a whitelist of sporting fields and never touches these.

## Discovery
1. Link-following from each competition's current fixtures page (scripts/crawl_rugbypass_bfs.py; data/_page_index.csv).
2. Season lists: the fixtures page's own season filter (multipart POST action=filter-fixtures) for every competition season
   (scripts/crawl_rugbypass.py; data/_season_list_index.csv, 3,788 fixtures). Every played in-scope fixture in those lists
   was fetched: parsed games = listed played games for every competition season (checked).

## Files (data/)
- games.csv: competition, comp_uri, season, season_code, game_id (RugbyPass), kickoff_utc, round, venue, referee,
  home/away team (+short name, team id), score, half-time score (from the page's key events, else its points-flow chart),
  status, has_lineups, has_team_stats, source_url.
- player_game_stats.csv: match-day 23 per team: player_id, name, jersey 1-23, position (from jersey) and RugbyPass position
  group, starter, played, sub on/off minute, scoring from events (tries, penalty tries, conversions, penalty goals, drop goals,
  cards) and player stats (points, tries, try assists, carries, carry metres, clean breaks, defenders beaten, offloads, passes,
  kicks, tackles made/completed/missed/dominant, turnovers won/conceded, ruck turnovers, lineouts won, penalties conceded,
  cards). A player-stat cell is 0 when the player played and the stat list exists but does not name him, blank when unknown.
- team_game_stats.csv: per team per match: tries, conversions, penalty goals, drop goals, carries, line breaks, turnovers,
  possession %, territory %, possession last 10 min, tackles made/missed/completion %, scrums and win %, lineouts and win %,
  restarts, passes, ball carries, post-contact metres, penalties conceded, yellow/red cards, kicks, kick-to-pass ratio,
  22 m entries and points per entry, ruck speed buckets, dominant tackles, sum of player carry metres.
- scoring_events.csv: per player event with minute/second/period: try, conversion, penalty, drop-goal, yellow-card,
  red-card, sub-on, sub-off.
- Coaches: not given on RugbyPass match pages (checked the match centre and its team-sheet page); no coaches.csv.

## Coverage (comp_uri x season; dates are kickoff UTC)
| competition | season | games | player_game_stats | team_game_stats | scoring_events | first date | last date |
|---|---|---|---|---|---|---|---|
| autumn-nations-series | 2024 | 21 | 966 | 42 | 1092 | 2024-11-02 | 2024-11-30 |
| autumn-nations-series | 2025 | 22 | 1012 | 44 | 1161 | 2025-11-01 | 2025-11-29 |
| british-irish-lions | 2021 | 9 | 417 | 18 | 434 | 2021-06-26 | 2021-08-07 |
| british-irish-lions | 2025 | 10 | 460 | 20 | 469 | 2025-06-20 | 2025-08-02 |
| internationals | 2021 | 30 | 1380 | 60 | 1239 | 2021-07-02 | 2021-11-26 |
| internationals | 2022 | 36 | 1656 | 72 | 1525 | 2022-06-18 | 2022-11-19 |
| internationals | 2023 | 14 | 552 | 28 | 476 | 2023-05-05 | 2023-11-18 |
| internationals | 2024 | 58 | 2576 | 116 | 2433 | 2024-05-04 | 2024-11-24 |
| internationals | 2025 | 38 | 1656 | 76 | 1809 | 2025-06-27 | 2025-11-22 |
| internationals | 2026 | 18 | 528 | 36 | 529 | 2026-01-10 | 2026-10-24 |
| nations-championship | 2026 | 42 | 1932 | 84 | 2267 | 2026-07-04 | 2026-11-29 |
| pacific-nations-cup | 2022 | 6 | 276 | 12 | 282 | 2022-07-02 | 2022-07-16 |
| pacific-nations-cup | 2023 | 6 | 276 | 12 | 278 | 2023-07-22 | 2023-08-05 |
| pacific-nations-cup | 2024 | 11 | 506 | 22 | 554 | 2024-08-23 | 2024-09-21 |
| pacific-nations-cup | 2025 | 11 | 506 | 22 | 596 | 2025-08-23 | 2025-09-21 |
| pacific-nations-cup | 2026 | 4 | 138 | 8 | 156 | 2026-09-12 | 2026-09-19 |
| premiership | 2021-22 | 156 | 7176 | 312 | 7203 | 2021-09-17 | 2022-06-18 |
| premiership | 2022-23 | 113 | 5198 | 226 | 5318 | 2022-09-10 | 2023-05-27 |
| premiership | 2023-24 | 93 | 4278 | 186 | 4349 | 2023-10-13 | 2024-06-08 |
| premiership | 2024-25 | 93 | 4278 | 186 | 4663 | 2024-09-20 | 2025-06-14 |
| premiership | 2025-26 | 93 | 4278 | 186 | 4639 | 2025-09-25 | 2026-06-20 |
| premiership | 2026-27 | 29 | 1334 | 58 | 1465 | 2026-09-25 | 2026-12-05 |
| rugby-world-cup | 2023 | 48 | 2208 | 96 | 2453 | 2023-09-08 | 2023-10-28 |
| rugbys-greatest-rivalry | 2026 | 8 | 368 | 16 | 405 | 2026-08-07 | 2026-09-12 |
| six-nations | 2021 | 15 | 690 | 30 | 730 | 2021-02-06 | 2021-03-26 |
| six-nations | 2022 | 15 | 690 | 30 | 701 | 2022-02-05 | 2022-03-19 |
| six-nations | 2023 | 15 | 690 | 30 | 726 | 2023-02-04 | 2023-03-18 |
| six-nations | 2024 | 15 | 184 | 30 | 202 | 2024-02-02 | 2024-03-16 |
| six-nations | 2025 | 15 | 690 | 30 | 778 | 2025-01-31 | 2025-03-15 |
| six-nations | 2026 | 15 | 690 | 30 | 769 | 2026-02-05 | 2026-03-14 |
| super-rugby | 2021 | 69 | 3174 | 138 | 3359 | 2021-02-19 | 2021-06-18 |
| super-rugby | 2022 | 91 | 4186 | 182 | 4493 | 2022-02-18 | 2022-06-18 |
| super-rugby | 2023 | 91 | 4186 | 182 | 4632 | 2023-02-24 | 2023-06-24 |
| super-rugby | 2024 | 91 | 4186 | 182 | 4462 | 2024-02-23 | 2024-06-22 |
| super-rugby | 2025 | 83 | 2208 | 166 | 2455 | 2025-02-14 | 2025-06-21 |
| super-rugby | 2026 | 83 | 3818 | 166 | 4240 | 2026-02-13 | 2026-06-20 |
| the-rugby-championship | 2021 | 12 | 552 | 24 | 603 | 2021-08-13 | 2021-10-02 |
| the-rugby-championship | 2022 | 12 | 552 | 24 | 597 | 2022-08-06 | 2022-09-24 |
| the-rugby-championship | 2023 | 6 | 276 | 12 | 291 | 2023-07-08 | 2023-07-29 |
| the-rugby-championship | 2024 | 12 | 552 | 24 | 615 | 2024-08-10 | 2024-09-28 |
| the-rugby-championship | 2025 | 12 | 552 | 24 | 634 | 2025-08-16 | 2025-10-04 |
| top-14 | 2021-22 | 187 | 8602 | 374 | 9689 | 2021-09-04 | 2022-06-24 |
| top-14 | 2022-23 | 187 | 8602 | 374 | 10165 | 2022-09-03 | 2023-06-17 |
| top-14 | 2023-24 | 187 | 8602 | 374 | 10029 | 2023-08-18 | 2024-06-28 |
| top-14 | 2024-25 | 187 | 8602 | 374 | 10516 | 2024-09-07 | 2025-06-28 |
| top-14 | 2025-26 | 187 | 8602 | 374 | 11062 | 2025-09-06 | 2026-06-27 |
| top-14 | 2026-27 | 76 | 3496 | 152 | 3962 | 2026-09-05 | 2026-12-05 |
| united-rugby-championship | 2021-22 | 151 | 6946 | 302 | 7098 | 2021-09-24 | 2022-06-18 |
| united-rugby-championship | 2022-23 | 151 | 6946 | 302 | 7349 | 2022-09-16 | 2023-05-27 |
| united-rugby-championship | 2023-24 | 151 | 6946 | 302 | 7077 | 2023-10-21 | 2024-06-22 |
| united-rugby-championship | 2024-25 | 151 | 6946 | 302 | 7293 | 2024-09-20 | 2025-06-14 |
| united-rugby-championship | 2025-26 | 151 | 6946 | 302 | 7381 | 2025-09-26 | 2026-06-19 |
| united-rugby-championship | 2026-27 | 48 | 2208 | 96 | 2323 | 2026-09-25 | 2026-12-05 |
| world-rugby-nations-cup | 2026 | 35 | 1610 | 70 | 1786 | 2026-07-04 | 2026-11-21 |

## Not covered / gaps
- Line-ups missing on the source page (score and team stats present): Six Nations 2024 11 of 15, Super Rugby 2025 35 of 83,
  internationals 2023 2, 2024 1, 2025 2, 2026 5, Pacific Nations Cup 2026 1 (57 games; games.has_lineups = False).
- Event-based points (try 5, conversion 2, penalty 3, drop goal 3, penalty try 7) equal the final score for ~94% of team
  scores; the rest have incomplete event lists on the source (team totals in team_game_stats are the better source).
- The Rugby Championship 2026: RugbyPass lists no 2026 season (2026 tests are under Nations Championship, Rugby's Greatest
  Rivalry and Internationals).
- Internationals 2023 has only 14 games in RugbyPass' "Internationals" list; other 2023 warm-up tests may sit under a
  competition not crawled.
- Autumn Nations Series appears as its own competition only for 2024 and 2025; earlier November tests are under Internationals.
- British & Irish Lions 2021 and 2025 tours are included (tests and tour matches; comp_uri british-irish-lions).
- Rugby Europe Championship and women's / U20 / sevens competitions: not downloaded (not requested).
- Premiership 2021-22: 156 played of 159 listed fixtures (the other 3 were not played).
- Half-time score blank for 61 games, referee blank for 17.

## Licence / terms seen
- RugbyPass llms.txt: content may be used for factual reference with attribution to RugbyPass and a link to the original URL;
  robots.txt explicitly allows GPTBot, ChatGPT-User, ClaudeBot, anthropic-ai. Match data is supplied by Opta/Stats Perform
  (optaCompId fields). Private research use; attribute RugbyPass.

## Scripts (scripts/)
politefetch.py, crawl_rugbypass_bfs.py, crawl_rugbypass.py (discover | matches), parse_rugbypass.py, crawl logs.
Re-running skips every URL already in RECEIPTS.csv.

## Refresh, 10 Dec 2026
See rugby_r2/README.md (same refresh and parse run). Last played game saved: Premiership and Top 14 2026-12-06, URC 2026-12-05 (union); rugby league seasons ended by 2026-11-21. COVERAGE_TARGETS.csv regenerated 2026-12-10. en.wikipedia.org is a stopped host.


## Extra fields (12 Dec 2026)
Walked every saved RugbyPass match page (3,921 pages in RECEIPTS; all raw files are on disk) and listed the key paths of the embedded `game` and `stats` objects, then added the factual objects the tables did not yet hold. New tables only: games.csv, player_game_stats.csv, team_game_stats.csv, scoring_events.csv are byte-identical to the pre-change copies in `data_prev_extra_1212/`. `parse_rugbypass.py` now also applies a kickoff cutoff of 2026-12-09 (no effect here: last kickoff 2026-12-06). New tables carry `source_url` + `source_sha256` (hash of the saved page, from RECEIPTS.csv) on every row; tables over 20,000 rows are gzipped.

| table | rows | what |
|---|---|---|
| data/games_extra.csv | 3,472 | per game: round_type_id, status_code, comp_rp_id, has_team_sheets |
| data/team_game_extra.csv | 6,944 | per team per game: World Rugby id (`team_wr_id`), RugbyPass ids, team gender code, card totals from the page's card summary, minutes and % of the game in the lead, points in the last 10 minutes, average ruck speed (unit not stated by the source) |
| data/key_events.csv.gz | 47,143 | the match timeline: try-with-conversion, try, penalty goal, drop goal, penalty try, yellow and red cards, start / half time / full time rows; player, minute, running score after the event and conversion player/minute/score |
| data/sinbin_ends.csv | 3,567 | sin-bin end events: player, team, minute, period, score at the time |
| data/substitutions.csv.gz | 59,373 | who replaced whom: player off/on (+ids), minute, second, period |
| data/commentary.csv.gz | 139,158 | the page's text commentary: minute, label, text, event flags (try, penalty try, penalty goal, conversion, drop goal, yellow, red); it records missed kicks (conversions, penalty goals, drop goals) that the scoring_events table (successful events only) cannot hold |
| data/player_game_extra.csv | 92 | separate shirt number where a team sheet gives one (equals the jersey in all 92) |

Skipped and why: fan-vote fields `winVotes`, `voteHomeWin`, `voteAwayWin`, `userVoted*` and the `enableExpert`/expert screens (polls / prediction UI, banned); league `standings`, `headToHead`, `teamsForm`, `relatedGames` (snapshots built from other games, with rankings points, not stats of this match); `keyPlayers` (a selection of the player stats already tabled); `attackRadar`/`defenceRadar` (values already in team_game_stats; the radar scale is the site's own index); per-player `carries_per_minute`, `tackles_per_minute` (rates, derived) and `last_try` (a flag derivable from events); `pointsFlow.wormData` minute-by-minute scores and `diff` (interpolated copy of the running scores in key_events); possession / territory `bars` + `percents` arrays (segment definition not stated and values do not sum consistently); `lastPenalties` (only the last few events, meaning unclear); `time` (a kick-off clock time in a US zone, not the venue's), team/competition logos and colours, player photos, menu/UI keys. Season-list JSON (`_season_list_index.csv`) already holds its fields except the Opta team id `oid`, not added.

Checks (scripts/verify_extra_1212.py, log data/verify_extra_1212.log): same game ids in games_extra and games.csv; key_events full-time score equals games.csv score in 3,382 of 3,392 games that have a full-time row (80 games have none), and the newest event's running score equals the final score in 3,369 of 3,392 games (the others are incomplete event lists on the source, as already noted for scoring_events); card summary equals team_game_stats yellow cards in 6,617 of 6,850 team rows and red cards in 6,828 (the page's two card figures disagree in the rest, as recorded); substitution rows equal sub-on events in 6,780 of 6,782 game-sides (59,373 vs 59,371 rows); 18 substitution rows lack a player id on the page; sin-bin ends never exceed yellow cards in 2,102 of 2,184 games with sin-bin ends (cards in the rest are not followed by a recorded end); commentary try messages equal the team try totals in 3,404 of 3,425 games; 20/20 random rows per table re-read from the raw page agree.

Note: data/player_game_stats.csv (existing table) is 40.33 MB (just above 40 MB decimal); it was not changed. Rebuild: `cd rugby_union && python3 -I scripts/parse_rugbypass.py` (about 1.5 min), `python3 -I scripts/verify_extra_1212.py`.

## Gap fill (12 Dec 2026)
Full write-up: `rugby_r2/GAPS_1212.md`. New files only, in `rugby_r2/gap_1212/data/` (existing tables untouched).
- The 652 games with no RugbyPass line-up (Pro D2 2021/22/24, MLR 2025, Super Rugby 2025, Six Nations 2024, NPC 2021, Champions Cup 2021, a few others) cannot be filled: RugbyPass itself publishes no team sheet for them (re-fetch 0/32, related-block scan 0), LNR forbids automated access (terms), MLR/provincial.rugby/superrugby.co.nz/itsrugby stopped (403 or challenge), other league sites are client-rendered, BLOCKED or RULES_UNKNOWN.
- New from RugbyPass: `rp_gap_*` for 2,613 games of women's Six Nations, Premiership Women's Rugby, women's internationals (incl. WXV, Pacific Four), Women's RWC 2021/2025, U20 Six Nations, World Rugby U20 Championship, Rugby Europe Championship, SVNS sevens 2023/24-2026/27 (76,558 player-game rows; key game_id, team_id, player_id).
- New from the Rugby Europe official site: `reurope_games/lineups/team_stats/staff_officials` (1,421 games of all Rugby Europe competitions 2021/22-2026/27, 37,386 squad rows).
- `mlr_*` (15 MLR 2025 games, line-ups with sub minutes and player stats, cross-check only), `match_end_minute.csv` (end minute from the full-time commentary line, 6,248 games).
- Verification: `gap_1212/verify.log` (20/20 random re-reads for player rows, Rugby Europe line-ups and scores; score vs events differences are all penalty tries).
- Newly stopped hosts: prod2.lnr.fr, top14.lnr.fr, www.lnr.fr (terms), www.provincial.rugby, itsrugby.com, www.superrugby.co.nz, www.majorleague.rugby.
- Not available: sevens before 2023/24, Olympic and RWC Sevens, Celtic Challenge, Premiership Cup, Aupiki, Shute Shield (RugbyPass 404, other sources blocked), Top League 2021, substitution minutes for Rugby Europe, player-level data for Rugby Europe beyond the squad list.
