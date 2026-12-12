# Rugby league bulk stats (downloaded 2026-12-06)

Seasons: 2021-2026 (calendar years; 2026 complete). NRLW is labelled by competition season (the 2021 NRLW season was played Feb-Apr 2022).

## Sources and access-check answers (ml.source_audit; script reader, i.e. all eight AI agent names)
| host | paths used | claude_agent | script (bulk) | requests |
|---|---|---|---|---|
| www.rugbyleagueproject.org | /competitions/<id>/results.html, /seasons/<s>/results(-league).html, /competitions/<s>/summary.html, /matches/<id> (301) -> match summary pages, /calendar/<y>/comps.html (discovery) | ALLOWED | ALLOWED | 3,242 (2,844 x 200, 398 x 301) |
| www.nrl.com | /draw/data?competition=&season=&round= and <matchCentreUrl>data (JSON) | ALLOWED | ALLOWED | 1,829 (all 200) |

- One connection per host, 1.5 s between requests (each redirect hop counted), generic User-Agent. No 403/429 met.
- Every response body is in raw/ (gzip) and listed in RECEIPTS.csv; 301 targets are in raw/_redirects.csv.
- raw/_exploratory_probes/: about 20 pages fetched by hand with curl while working out the site structure (same allowed hosts); not used for any CSV.
- No odds, prices or tips are stored. The nrl.com draw JSON carries only a boolean "showOdds" flag (no values); it is not used. nrl.com "fantasyPointsTotal" is dropped by name.
- ESPN (espn.com.au): never requested (0 requests); it is BLOCKED for the script reader (robots.txt names anthropic-ai, GPTBot, ChatGPT-User).

## Files (data/)
From rugbyleagueproject.org (all competitions):
- games.csv: one row per match: competition, season, match_id (RLP), round, date, kickoff_local, kickoff_utc (local time + venue-city timezone; blank for 85 minor-venue internationals whose city timezone was not mapped; kickoff_tz_assumed says which zone), venue_id/venue/venue_city, crowd, referee(+id), touch_judges, video_referee, player_of_match, home/away team and slug, score, half-time score, penalties, scrums, status, part_of (all RLP competitions the match belongs to, e.g. "2025 NRL Finals", "World Cup"), source_url.
- player_game_stats.csv: team lists: player_id (RLP), name, jersey, position + code, captain, interchange (bench) flag, tries, goals, goal_attempts, field goals (1 pt and 2 pt), sin bins, send-offs.
- coaches.csv: head coach per team per match.
- scoresheet_events.csv: scoresheet lines (T, PT, G made/attempts, FG, FG-2, SB, SO) per player; RLP gives counts, not minutes.
- team_game_stats.csv: per team: points, half-time points, penalties, scrums.
- Check: points rebuilt from scoresheet (T/PT 4, G 2, FG 1, FG-2 2) equal the final score for all but 3 of 5,548 team scores (forfeits/scoresheet gaps).
From nrl.com (NRL, NRLW, State of Origin, Women's State of Origin only):
- nrlcom_matches.csv: kickoff_utc, venue, attendance, weather, ground, officials, coaches, half-time, rlp_match_id link (1,539 of 1,559 linked).
- nrlcom_player_match_stats.csv: ~60 per-player stats per match (minutes, runs, run metres, post-contact metres, line breaks, tackles made/missed, tackle efficiency, kicks, kick metres, errors, offloads, try assists, penalties, play-the-ball speed, etc.).
- nrlcom_team_match_stats.csv: team stats in long form (group, stat, value, numerator/denominator): possession, completions, metres, tackles, errors, penalties, interchanges...
- nrlcom_match_events.csv: timeline (tries, goals, misses, sin bins, penalties, interchanges, challenges) with game seconds and running score.
- _match_index.csv: discovery index (RLP listing -> match ids).

## Coverage (RLP tables)
| competition | season | games | player_game_stats | coaches | scoresheet_events | team_game_stats | first date | last date |
|---|---|---|---|---|---|---|---|---|
| Men's Internationals | 2021 | 12 | 404 | 12 | 129 | 24 | 2021-06-06 | 2021-10-24 |
| Men's Internationals | 2022 | 54 | 1829 | 88 | 535 | 108 | 2022-03-05 | 2022-11-27 |
| Men's Internationals | 2023 | 39 | 1324 | 49 | 402 | 78 | 2023-04-29 | 2023-12-05 |
| Men's Internationals | 2024 | 40 | 1294 | 73 | 391 | 80 | 2024-02-04 | 2024-12-07 |
| Men's Internationals | 2025 | 34 | 1088 | 66 | 341 | 68 | 2025-02-22 | 2025-12-06 |
| Men's Internationals | 2026 | 38 | 1292 | 76 | 400 | 76 | 2026-02-27 | 2026-11-21 |
| NRL | 2021 | 201 | 6833 | 403 | 1923 | 402 | 2021-03-11 | 2021-10-03 |
| NRL | 2022 | 201 | 6833 | 411 | 1852 | 402 | 2022-03-10 | 2022-10-02 |
| NRL | 2023 | 213 | 7240 | 427 | 2013 | 426 | 2023-03-02 | 2023-10-01 |
| NRL | 2024 | 213 | 7238 | 427 | 2082 | 426 | 2024-03-02 | 2024-10-06 |
| NRL | 2025 | 213 | 7225 | 426 | 2023 | 426 | 2025-03-01 | 2025-10-05 |
| NRL | 2026 | 213 | 7218 | 426 | 2070 | 426 | 2026-02-28 | 2026-10-04 |
| NRLW | 2021 | 18 | 610 | 36 | 162 | 36 | 2022-02-27 | 2022-04-10 |
| NRLW | 2022 | 18 | 612 | 36 | 161 | 36 | 2022-08-20 | 2022-10-02 |
| NRLW | 2023 | 48 | 1639 | 96 | 447 | 96 | 2023-07-22 | 2023-10-01 |
| NRLW | 2024 | 48 | 1634 | 96 | 414 | 96 | 2024-07-25 | 2024-10-06 |
| NRLW | 2025 | 71 | 2412 | 142 | 606 | 142 | 2025-07-03 | 2025-10-05 |
| NRLW | 2026 | 71 | 2408 | 142 | 679 | 142 | 2026-07-02 | 2026-10-04 |
| State of Origin | 2021 | 3 | 102 | 6 | 20 | 6 | 2021-06-09 | 2021-07-14 |
| State of Origin | 2022 | 3 | 102 | 6 | 28 | 6 | 2022-06-08 | 2022-07-13 |
| State of Origin | 2023 | 3 | 102 | 6 | 27 | 6 | 2023-05-31 | 2023-07-12 |
| State of Origin | 2024 | 3 | 103 | 6 | 26 | 6 | 2024-06-05 | 2024-07-17 |
| State of Origin | 2025 | 3 | 102 | 6 | 23 | 6 | 2025-05-28 | 2025-07-09 |
| State of Origin | 2026 | 3 | 104 | 6 | 31 | 6 | 2026-05-27 | 2026-07-08 |
| Super League | 2021 | 155 | 4678 | 276 | 1301 | 310 | 2021-03-26 | 2021-10-09 |
| Super League | 2022 | 167 | 5667 | 334 | 1542 | 334 | 2022-02-10 | 2022-09-24 |
| Super League | 2023 | 167 | 5667 | 334 | 1404 | 334 |  | 2023-10-14 |
| Super League | 2024 | 167 | 5667 | 334 | 1505 | 334 | 2024-02-15 | 2024-10-12 |
| Super League | 2025 | 167 | 5635 | 332 | 1427 | 334 | 2025-02-13 | 2025-10-11 |
| Super League | 2026 | 194 | 6579 | 388 | 1842 | 388 | 2026-02-12 | 2026-10-03 |
| Women's State of Origin | 2021 | 1 | 34 | 2 | 5 | 2 | 2021-06-25 | 2021-06-25 |
| Women's State of Origin | 2022 | 1 | 34 | 2 | 9 | 2 | 2022-06-24 | 2022-06-24 |
| Women's State of Origin | 2023 | 2 | 68 | 4 | 14 | 4 | 2023-06-01 | 2023-06-22 |
| Women's State of Origin | 2024 | 3 | 102 | 6 | 21 | 6 | 2024-05-16 | 2024-06-27 |
| Women's State of Origin | 2025 | 3 | 102 | 6 | 25 | 6 | 2025-05-01 | 2025-05-29 |
| Women's State of Origin | 2026 | 3 | 103 | 6 | 18 | 6 | 2026-04-30 | 2026-05-28 |

## Coverage (nrl.com tables)
| competition | season | nrlcom_matches | nrlcom_player_match_stats | nrlcom_team_match_stats | nrlcom_match_events | first date | last date |
|---|---|---|---|---|---|---|---|
| NRL | 2021 | 201 | 7172 | 12760 | 9903 | 2021-03-11 | 2021-10-03 |
| NRL | 2022 | 201 | 7236 | 12944 | 10177 | 2022-03-10 | 2022-10-02 |
| NRL | 2023 | 213 | 7668 | 13622 | 10705 | 2023-03-02 | 2023-10-01 |
| NRL | 2024 | 213 | 7668 | 13730 | 10948 | 2024-03-03 | 2024-10-06 |
| NRL | 2025 | 213 | 7668 | 13598 | 10840 | 2025-03-02 | 2025-10-05 |
| NRL | 2026 | 213 | 8095 | 13766 | 10785 | 2026-03-01 | 2026-10-04 |
| NRLW | 2021 | 18 | 648 | 1074 | 910 | 2022-02-27 | 2022-04-10 |
| NRLW | 2022 | 18 | 648 | 1076 | 922 | 2022-08-20 | 2022-10-02 |
| NRLW | 2023 | 48 | 1728 | 2888 | 2451 | 2023-07-22 | 2023-10-01 |
| NRLW | 2024 | 48 | 1728 | 2856 | 2418 | 2024-07-25 | 2024-10-06 |
| NRLW | 2025 | 71 | 2556 | 4254 | 3643 | 2025-07-03 | 2025-10-05 |
| NRLW | 2026 | 71 | 2554 | 4272 | 3954 | 2026-07-02 | 2026-10-04 |
| State of Origin | 2021 | 3 | 108 | 190 | 130 | 2021-06-09 | 2021-07-14 |
| State of Origin | 2022 | 3 | 108 | 194 | 140 | 2022-06-08 | 2022-07-13 |
| State of Origin | 2023 | 3 | 108 | 194 | 144 | 2023-05-31 | 2023-07-12 |
| State of Origin | 2024 | 3 | 108 | 200 | 157 | 2024-06-05 | 2024-07-17 |
| State of Origin | 2025 | 3 | 108 | 190 | 149 | 2025-05-28 | 2025-07-09 |
| State of Origin | 2026 | 3 | 114 | 196 | 156 | 2026-05-27 | 2026-07-08 |
| Women's State of Origin | 2021 | 1 | 36 | 60 | 51 | 2021-06-25 | 2021-06-25 |
| Women's State of Origin | 2022 | 1 | 36 | 58 | 51 | 2022-06-24 | 2022-06-24 |
| Women's State of Origin | 2023 | 2 | 72 | 120 | 91 | 2023-06-01 | 2023-06-22 |
| Women's State of Origin | 2024 | 3 | 108 | 180 | 132 | 2024-05-16 | 2024-06-27 |
| Women's State of Origin | 2025 | 3 | 108 | 182 | 143 | 2025-05-01 | 2025-05-29 |
| Women's State of Origin | 2026 | 3 | 108 | 172 | 126 | 2026-04-30 | 2026-05-28 |

## Not covered / gaps
- 4 Super League 2021 matches and 1 Super League 2023 match from the RLP listings could not be read: their slug URL serves a different fixture of the same pairing in the same round (postponed/rescheduled duplicates), and /matches/<id> redirects to the same slug.
- Match 58410 (Super League 2023) has no date on its page.
- Interchange minutes: RLP gives only bench membership; nrl.com gives minutesPlayed and interchange events for NRL/NRLW/Origin. No interchange times for Super League or internationals.
- Player stats beyond scoring (runs, metres, tackles) only for NRL, NRLW and Origin (nrl.com). For Super League and internationals no allowed free source was found within this run (www.rugby-league.com returned RULES_UNKNOWN in the access check, so it was refused; superleague.co.uk was not checked for lack of time).
- Men's World Cup 2022 (played 2022) and 2026 matches are included under "Men's Internationals" (see part_of). Women's internationals, Challenge Cup, Championship, pre-season: not downloaded (not requested).

## Licence / terms seen
- rugbyleagueproject.org: "(c) 2005-2026 Shawn Dollin, Andrew Ferguson and Tim Costello"; volunteer-compiled; sources noted per match (e.g. "Official League Website"). Use for private research; credit the project.
- nrl.com: content (c) National Rugby League; data supplied by Stats Perform. Private research use only; do not republish.

## Scripts (scripts/)
politefetch.py (resumable fetcher), crawl_rlp.py, crawl_nrlcom.py, parse_rlp.py, parse_nrlcom.py; crawl logs. Re-running a crawl skips every URL already in RECEIPTS.csv.

## Refresh, 10 Dec 2026
See rugby_r2/README.md (same refresh and parse run). Last played game saved: Premiership and Top 14 2026-12-06, URC 2026-12-05 (union); rugby league seasons ended by 2026-11-21. COVERAGE_TARGETS.csv regenerated 2026-12-10. en.wikipedia.org is a stopped host.

## 10 December 2026, gap-fill with the newly reachable official hosts (container network opened)
- **Super League player stats beyond scorers (www.superleague.co.uk, robots ALLOWED for the exact paths)**: `scripts/fetch_superleague.py` (launcher `scripts/run_superleague.sh`, log `superleague.log`, raw + RECEIPTS in `official_1210/`; run with `../resume_all.sh`). Method: the match centre's own htmx GET (`/match-centre?compId=1&seasonId=<565|528|485|445|405|354>&cat=men` for the week list, `?week=<id>&cat=men&compId=1&seasonId=<id>` per round), then `/match-centre/report/<id>`: server-rendered line-ups, event timeline and a per-player Opta table (T, TA, TK, MT, MI, TB, AT, C, M, AG, CB, DR, E, FT, G, MG, OF, P, DG, KGP, YC, RC). Seasons 2026..2021; report counts discovered: 2026 194, 2025 167, 2024 167, 2023 167. The "Key Stats" team panel in the saved pages shows zeros (live widget). Pages also show fan-prediction widget labels; nothing from them is parsed or stored.
- NRL / NRLW 2026 player stats: already complete from nrl.com (213 and 71 match centres, last games 2026-10-04); no new requests. RL World Cup 2026 / Pacific games after 21 Nov: not checked on nrl.com in this pass (competition ids unknown).
- zenodo.org: robots BLOCKED_FOR_AI, not fetched. SOURCES_TRIED.csv created in this folder.

## Super League match-centre extract tables (10 Dec 2026)
Source: www.superleague.co.uk /match-centre/report/<id> pages (source_type=original), saved in official_1210/raw by scripts/fetch_superleague.py. Built by `python3 -I scripts/extract_superleague.py` (reads disk only, re-runnable). Every row has source_url, source_file, retrieved_at (official_1210/RECEIPTS.csv). Values as shown on the page ("-" in the player table is kept as "-"). Not parsed: the Live Stats / Key Stats team panel (live widget, zeros on saved pages) and anything from fan-prediction, predictor or fantasy widgets and links.
| table | rows | columns |
|---|---|---|
| data/superleague_matches.csv | 999 (2021 138, 2022 166, 2023 167, 2024 167, 2025 167, 2026 194) | report_id, season, in_match_list, competition, round, date_text, date, kickoff_local, home/away_team_badge_id, home/away_team (short names as shown), home/away_score, status, half_time_score, venue, home/away_try_scorers, home/away_goal_kickers, home/away_drop_goals (header lists as given), n_lineup_home/away, n_events, n_player_stats_home/away |
| data/superleague_lineups.csv.gz | 33,966 (17 per side) | report_id, season, side, team, list_order, position, shirt_number, first_name, last_name, player_image_id |
| data/superleague_events.csv.gz | 47,405 | report_id, season, event_seq (1 = earliest; the page lists newest first), minute, event_label (START/END/TRY/GOAL/DROP GOAL/CARD/INT ON/INT OFF), home_team, home_score_after, away_team, away_score_after, detail_text, detail_action, detail_team, detail_player, detail_suffix (ON/OFF/Sin Bin/Sent Off), head_shot_image_id |
| data/superleague_player_stats.csv.gz | 23,216 | report_id, season, side, team, row_order, first_name, last_name, player_image_id, tries, try_assists, tackles, marker_tackles, missed_tackles, tackle_busts, attacking_kicks, carries, metres, av_gain, clean_breaks, runs_from_dummy_half, errors, forty_twenty, goals, missed_goals, offloads, penalties, drop_goals, kicks_in_general_play, yellow_cards, red_cards (the page's own stats key, T..RC) |
Gaps and checks:
- Season/week list pages name 1,002 reports; 999 were saved and parsed. 133787 and 133790 (2021) and 154573 (2022) redirect to /404.
- Position and shirt number are only in the home list markup (the page draws each row label once); away rows have list_order only.
- The per-player table is partial on the site: rows per match average 14 (2021), 17 (2022), 20.5 (2023), 23 (2024), 29 (2025), 33 (2026) out of 34 players; 18 matches have an empty table for both sides and 22 more for one side. Checked: rows written = `<tr>` rows in the saved tables.
- No events: 133780, 133856, 133857, 221365 (221365 is shown 0-48 with venue "CANCELLED"). Card events name only the team in 706 of 715. Half-time score missing on 136 pages; venue missing on 201481, 221355. No attendance or referee on the pages.

## Extra fields (12 Dec 2026)
NRL.com FullTime match JSON (1,559 matches) fields that parse_nrlcom.py did not table, added as NEW tables by `scripts/extract_rl_extra.py` (about 10 s). Rebuild: `cd rugby_league && python3 -I scripts/extract_rl_extra.py`. Earlier files are copied in `data_prev_extra_1212/`; existing tables untouched. Every row has rlp_match_id (from nrlcom_matches.csv) and source_url / source_file / retrieved_at. Values as recorded, nothing derived.

| table | rows | content |
|---|---:|---|
| nrlcom_timeline_extra (.gz) | 113,800 | timeline events not kept in nrlcom_timeline (event types outside EVENT_KEEP, plus description and off-player id of kept types) |
| nrlcom_officials | 7,921 | match officials and head coaches with profile ids |
| nrlcom_top_performers | 4,631 | the match page 'top performers' lists as printed (the 'Most Fantasy Points' lists, 1,559 rows, are dropped as banned) |
| nrlcom_lineups | 56,491 | per-player lineup entries (position number, interchange flags, jersey, off-player) |
| nrlcom_position_groups | 29,887 | positional groups of the lineups |
| nrlcom_team_scoring | 11,601 | scoring made counts as printed per team (tries, conversions, penalty goals, field goals, points) |
| nrlcom_team_stat_flags (.gz) | 98,776 | the isLeader flag and ordering of each team statistic (row count = 2 x raw stat count) |
| nrlcom_player_stat_definitions | 56 | stat key, title, group (Fantasy group skipped) |
| nrlcom_match_extra | 1,559 | remaining match-level fields |
Skipped: fantasyPointsTotal and the Fantasy stat group (banned), images and URLs of media. Super League pages carry no referee/attendance/weather in the saved files, so nothing was added there; Rugby League Project match pages are already fully covered by games.csv.
Checks: made counts to points = final score for 3,118/3,118 team-matches; summary counts vs made counts (tries/conversions): 6,084 compared, 15 differ in the source (kept as recorded); top performers vs player stats (tackles, run metres, line breaks): 9,262 compared, 0 differences; every lineup player is in the player stats table; interchange off-player on the same side: 27,001, 0 differences; timeline event counts equal the earlier raw counts; hand spot-check 20 random rows each for timeline_extra, officials, top_performers, team_stat_flags: 20/20. isLeader is on the lower value in 14,159 of 49,388 rows because lower-is-better statistics exist (as recorded). Largest new file 2.7 MB.

## Gap fill (12 Dec 2026)
See `GAPS_1212.md`. NRL 2021 score question: not golden point; see `data/nrlcom_score_check_1212.csv` (`scripts/extract_nrl_score_fix_1212.py`). New tables: `nrlx_*` (nrl.com match-centre JSON for Pacific Championships, RL World Cups, internationals, WCC, NSW Cup, Hostplus Cup, NSW/QRL women's, All Stars etc.; `scripts/dl_nrl_extra_1212.py`, `extract_nrl_extra_1212.py`, `verify_nrl_extra_1212.py`) and `rlpx_*` (Rugby League Project summaries for Women's Super League, League 1, 1895 Cup, internationals, women's competitions, Super League line-ups; `scripts/dl_rlp_gaps_1212.py`, `extract_rlp_gaps_1212.py`, `verify_rlp_gaps_1212.py`). Per-competition counts: `data/nrlx_coverage.csv`, `data/rlpx_coverage.csv`. `scripts/finish_gaps_1212.sh` rebuilds both families once the downloads end.
