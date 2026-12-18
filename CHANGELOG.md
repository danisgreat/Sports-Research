# Australian rules request format and finals extra time — MDS/P v24.12 / CR-2026.11.10-R2 / P-2026.11.10-v24.10, 10 November 2026

## 12 December 2026 (automated snapshot, interim1) — bulk statistics (owner request; no version change)

Owner: push the finished data in rounds. [Index](research/bulk_stats/ROUND2.md).
- Automated extraction, checks and push of 1039 changed files; sources audited, values as recorded.
- FREEZE-v2 holds: no statistical, selection or kit change.

## 12 December 2026 (fourteenth) — bulk statistics, held-back play-by-play tables committed (owner request; no version change)

Owner: push the held-back play-by-play tables as well. [Index](research/bulk_stats/ROUND2.md).
- Sportsdataverse college basketball plays and shots and StatsBomb 360 frames (24 files, about 750 MB) are committed in three pushes; values as recorded.
- FREEZE-v2 holds: no statistical, selection or kit change.

## 12 December 2026 (thirteenth) — bulk statistics, player statistics by year (owner request; no version change)

Owner: individual statistics of players, year by year, for the leagues extracted, from 2021 to 9 December 2026. [Index](research/bulk_stats/player_year/README.md).
- Derived tables, one per source, aggregated from the extracted match-level tables (counting stats and games only; no ratios; players matched within one source). Checked against team totals and by recomputing 20 random rows per table; coverage gaps listed per competition-year. Values as recorded.
- FREEZE-v2 holds: no statistical, selection or kit change.

## 12 December 2026 (twelfth) — bulk statistics, extra fields from the raw files (owner request; no version change)

Owner: extract additional stats from the raw data already collected, and add them to the existing tables where possible. [Index](research/bulk_stats/ROUND2.md).
- Fields that were in the raw files but not yet in tables are now tabled for all ten sports (new columns at the end of existing tables, or new side tables). Old columns and rows are unchanged; backups were checked, not committed. Values as recorded; no computed or model statistics were added, and odds, price, fantasy, ticket and prediction fields stay excluded.
- Large play-by-play and tracking tables (about 750 MB: three sportsdataverse basketball play tables, StatsBomb 360 frames) are built but not committed; see `HELD_BACK.md`.
- Strict cutoff applied to Fox NHL, Fox NFL and Fox NBA tables (rows dated after 9 December 2026 removed).
- FREEZE-v2 holds: no statistical, selection or kit change.

## 12 December 2026 (eleventh) — bulk statistics, held-back tables committed (owner request; no version change)

Owner: push the held-back tables as well. [Index](research/bulk_stats/ROUND2.md).
- The nine tables held back for size (college football plays, NHL mirror plays, sportsdataverse basketball) are now committed in two pushes; values as recorded.
- FREEZE-v2 holds: no statistical, selection or kit change.

## 11 December 2026 (tenth) — bulk statistics, WTA download finished (owner request; no version change)

Owner: keep building the raw extract tables. [Index](research/bulk_stats/ROUND2.md).
- WTA stats table completed for 2021 to 2026 (224,638 stat rows; main draw, qualifying and doubles); tournament table now includes ITF-level events (details only). Sources audited, values as recorded.
- All downloads started this round are finished; the nine tables in `HELD_BACK.md` stay held back.
- FREEZE-v2 holds: no statistical, selection or kit change.

## 11 December 2026 (ninth) — bulk statistics, FotMob extract tables (owner request; no version change)

Owner: keep building the raw extract tables. [Index](research/bulk_stats/ROUND2.md).
- Tables added for FotMob (6,864 matches, team and player stats with xG, line-ups, events and shots, 15 competitions); the WTA stats table is refreshed. Sources audited, values as recorded.
- WTA qualifying and doubles stats are still downloading; the nine tables in `HELD_BACK.md` stay held back.
- FREEZE-v2 holds: no statistical, selection or kit change.

## 11 December 2026 (eighth) — bulk statistics, extract tables for the KBO, slams, CFL players and ESAKE (owner request; no version change)

Owner: push a snapshot now and continue the download. [Index](research/bulk_stats/ROUND2.md).
- Tables added for KBO, the 2026 US Open, Wimbledon and Roland-Garros, CFL 2026 players, and ESAKE (Greek basketball, playoffs filled); WTA stats table refreshed; sources audited, values as recorded.
- FotMob and the WTA qualifying and doubles stats are still downloading; the nine tables in `HELD_BACK.md` stay held back.
- FREEZE-v2 holds: no statistical, selection or kit change.

## 10 December 2026 (final, seventh) — bulk statistics, first snapshot with the extract tables for the new sources (owner request; no version change)

Owner: continue the extract tables and the gap research; commit all but the biggest tables. [Index](research/bulk_stats/ROUND2.md).
- Tables added for the Premier League feed, WTA, G League, ACB, CHL, NPB, Super League, AFL API and WAFL, NFL and college football, SHL, NHL mirror, StatsBomb, sportsdataverse, Swiss NL and futbol24; sources audited, values as recorded.
- About 530 MB of play-by-play and college tables are held back (`HELD_BACK.md`). WTA, FotMob, ESAKE, KBO, slam and CFL downloads are still running.
- FREEZE-v2 holds: no statistical, selection or kit change.

## 10 December 2026 (final, sixth) — bulk statistics, sixth snapshot with the WTA download still running (owner request; no version change)

Owner: push a snapshot now and continue the download. [Index](research/bulk_stats/ROUND2.md).
- Premier League, G League, NPB, CHL, Super League, ACB, SHL, TennisExplorer and Fox soccer downloads finished; WTA stats about 77% of main-draw singles.
- Correction: the two previous snapshots did not add tables for these sources; only receipts, logs, scripts and coverage tables are committed. Extract tables for them are not built yet.
- FREEZE-v2 holds: no statistical, selection or kit change.

## 10 December 2026 (final, later) — bulk statistics, fifth snapshot with downloads still running (owner request; no version change)

Owner: push a snapshot now and continue the download. [Index](research/bulk_stats/ROUND2.md).
- Premier League feed about 42%, CHL 70%, NPB about 41%, G League box scores 26%, WTA stats 16% of main-draw singles; Super League, ACB, SHL and TennisExplorer finished.
- Raw pages are not committed. FREEZE-v2 holds: no statistical, selection or kit change.

## 10 December 2026 (final) — bulk statistics, fourth snapshot after the network was opened (owner request; no version change)

Owner: push the final snapshot when the agents finish. [Index](research/bulk_stats/ROUND2.md).
- New original-source downloads, each audited on the full URL: Premier League match-centre API, WTA API, NBA G League stats host, Champions Hockey League feeds, NPB, ACB, AFL API, WAFL, Super League, CFL shells.
- `www.wtatennis.com` stopped after one HTTP 403. CPBL, CFL box scores, NCAA FBS (frozen 29 Aug 2025) and Zenodo search: no permitted source. Downloads still running are listed in ROUND2.md.
- Raw pages and unfinished downloads are not committed. FREEZE-v2 holds: no statistical, selection or kit change.

## 10 December 2026 (later) — bulk statistics, third snapshot to the 9 December cutoff (owner request; no version change)

Owner: keep the raw data, cut off at 9 December 2026, calendar 2026 and the 2025-26 season. [Index](research/bulk_stats/ROUND2.md).
- Coverage tables regenerated from files; baseball tables rebuilt from all feeds; NHL, NFL and NBA/NCAA mirrors refreshed; SHL ids fixed.
- `en.wikipedia.org` stopped for all sports after HTTP 429 (9 December); a few Wikipedia pages were fetched before the stop reached every folder.
- Raw pages and unfinished downloads are not committed. FREEZE-v2 holds: no statistical, selection or kit change.

## 10 December 2026 — bulk statistics, second snapshot (owner request; no version change)

Owner: push a snapshot to PR #27 and report. [Index](research/bulk_stats/ROUND2.md).
- All runnable downloaders finished: baseball game feeds 41,100 (raw), Fox pages 9,682, cricket 23,563 matches; eleven hosts stopped by
  the host and not retried. `STOPPED_HOSTS.txt` added.
- Baseball tables and coverage table not rebuilt from the newer feeds. Raw pages are not committed. FREEZE-v2 holds: no statistical,
  selection or kit change.

## 9 December 2026 — bulk statistics, target competitions (owner request; no version change)

Owner: make sure the listed top competitions in ten sports are recorded and downloading, raw main data for 2026 and 2025-26 first, no derived data. [Index](research/bulk_stats/ROUND2.md), [list](research/bulk_stats/TARGET_COMPETITIONS.md).
- New `afl_r2/` and `browser_r2/`; `COVERAGE_TARGETS.csv` in every sport folder; mirror-sourced data is labelled `source_type=workaround`.
- Raw pages are not committed. FREEZE-v2 holds: no statistical, selection or kit change.

## 7 December 2026 — bulk statistics round two (owner request; no version change)

Owner: more leagues and games, baseball, basketball, and post-match reports. [Index](research/bulk_stats/ROUND2.md).
- `research/bulk_stats/*_r2/`: baseball (MLB Stats API, Retrosheet, FanGraphs), Fox Sports box scores (NBA, NHL, MLB, NFL, partial),
  11v11 soccer line-ups, NBL, hockey, rugby, CFL and tennis match statistics from sources whose rules allow scripted reading.
- `research/bulk_stats/reports_r2/`: 7,711 post-match report links (link and metadata only, up to two per game, partial coverage).
- Baseball pitch-level tables are left out of this commit (size). FREEZE-v2 holds: no statistical, selection or kit change.

## 6 December 2026 — fixing why the picks lost: reporting rule, current history, country-named leagues (owner requests; no version change)

Owner: "fix the problems you found so the picks improve". [Record](research/verification/framework_change_2026-12-06-1/IMPLEMENTATION.md).
- RUNBOOK §10 (REPORT-v1): card replies lead with the RANK-v6 result, "No pick" when nothing is ranked; excluded sides are
  leans with their reason, never "Pick". RANK-v6 has ranked no line since 4 December.
- Learning store: NBA and NHL results to 5 December, Bundesliga, Premier League, La Liga and Serie A results to 5 December
  (Fox Sports scoreboards, record-advance checks), and Liiga 2021-22 to 5 December (liiga.fi API). Data packs read CURRENT.
- `research/one_chat/COMPETITION_ALIASES.csv`: "Germany Bundesliga 1", "English Premier League", "Finland SM Liiga" and
  "Australia NBL" now reach their history; every soccer card's pack had said NO_HISTORY_FOR_COMPETITION.
- `research/bulk_stats/`: five seasons of cricket, soccer, NFL, tennis, rugby and Liiga statistics from free sources whose rules
  allow scripted reading.
- FREEZE-v2 holds: no statistical, selection or kit change.

## 5 December 2026 — NBL sources re-tested and one added (owner request; no version change)

Owner request after the Adelaide 36ers v Tasmania JackJumpers request could not be researched: "add these as alternative
sources, and keep checking for accessible sources". [Record](research/verification/source_retest_2026-12-05-1/REPORT.md).
- `research/source_routes/PREGAME_SOURCES.csv`: new NBL row, Wikipedia's 2026–27 NBL season page (ladder with points for
  and against, results by round; plain fetch). Fancrew's NBL team stats row is now `RENDERER_ONLY`: a plain fetch shows
  no figures, a browser shows the full team table.
- The owner's cloud environment now allows the NBL, Fancrew, ESPN Australia, Wikipedia, both clubs', AHL and
  cricket.com.au hosts.
- Not added: the NBL ladder page, the AHL game centre and the cricket.com.au scorecard (their figures come from separate
  keyed feeds), ESPN Australia (refuses the chat reader) and the club sites (no fact checked yet).

## 5 December 2026 — LATE-GRACE-v1 (owner order; SCV-2026.12.05-v23, other versions unchanged): the first 15 minutes after the listed start are normal

Owner order: "add a rule that pre game research can go on up to 15 minutes past the official start time, and this should be
treated as a normal thing." [Amendment](research/external/EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-05.md).
- Research and the seal may run up to 15 minutes past a game's scheduled start. The research is not stopped, hurried or
  flagged; once it passes the scheduled start the not-started page is read again and that time recorded.
- `ml one-chat score`: a game timed from its scheduled start (FIRSTPLAY-PROXY-v1) is timed from that start plus 15 minutes
  when the card's not-started page was read at or after the scheduled start. A captured first play still governs; a
  `NONE_FOUND` card and a card with no such observation keep the scheduled start. New summary field
  `games_first_play_late_grace`.
- **Games already sealed are rescored (owner decision the same day).** Seven games of 18 to 26 November 2026, sealed 3 to
  14 minutes after their listed start with a not-started page read after it, now count: the sequence goes from 13 games
  to 20, the mean from −0.0217 to −0.0118, and the verdict does not change. Their results were known when the rule was
  made ([record](research/verification/framework_change_2026-12-05-1/IMPLEMENTATION.md)).
- The chat packet from `one-chat prepare` states the rule, and the seal note for a seal inside the window names it.
- Tests: `ml/tests/test_scv23_late_grace.py`. The brief v30.0 is unchanged (its late-start wording already allows it).
- Test repair: `test_omitting_a_sealed_intake_is_not_assessable` and
  `test_an_unsettled_earlier_game_holds_back_later_games_until_it_settles` read today's clock, so from 4 December 2026 their
  unsettled 20 November game passed the 14-day settlement deadline and both failed on `main`. Each now passes a fixed `as_of`.
- No statistic, selection rule, kit or card format changes (FREEZE-v2 holds).

## 4 December 2026 — rejected sources re-tested, second pass (owner request; no version change)

Owner request: "merge it and try the remaining 67 again."
[Record](research/verification/source_retest_2026-12-04-2/REPORT.md).
- 61 of the 67 rows not reached in the first pass were asked again live, for every reader. The cloud environment would not
  allow six sites (Cricbuzz, Reuters, both Transfermarkt addresses, AP News, Yonhap); those rows keep their November answer.
- 8 rows were good enough. `PREGAME_SOURCES.csv` gains 8 rows (179 → 187): Basketball-Reference NBA 2026-27 season page,
  Hockey-Reference NHL 2026-27 standings, CBS Sports NBA and NHL injury tables, National Football Teams, HC Olomouc, CREX,
  WNBA standings. All are read only by the chat or the agent (`RENDERER_ONLY`); a script is refused there and hands them on.
  The `hokej.cz` row is closed: that address now redirects to the listed `www.hokej.cz`.
- 53 rows stay rejected with the reason found on 4 December 2026 (116 → 108 rows). Yahoo Sports stays out because its game
  cards carry point spreads and over/unders; football-data.co.uk and basketballstats.net are betting-data sites.
- No access rule, statistic, selection rule, kit or card format changes (FREEZE-v2 holds). No code changes.

## 4 December 2026 — rejected sources re-tested (owner request; no version change)

Owner request: "Reevaluate the blocked or failing websites and see if they're good enough this time and if so change this list."
[Record](research/verification/source_retest_2026-12-04-1/REPORT.md).
- 43 of the 110 re-testable rows of `PREGAME_SOURCE_REJECTIONS.csv` were asked again live, for every reader. The cloud
  environment refused to allow more sites, so 67 rows were not reached and keep their November answer.
- 8 rows were good enough and moved to `PREGAME_SOURCES.csv` as 10 rows (169 → 179): NBAstuffer, FanGraphs, Warren Nolan,
  hokej.cz (2), NHL stats API, Baseball-Reference 2026 team statistics, Baseball Data (Japan), Core Tennis, Asia-Basket.
  Five of them are read only by the chat or the agent (`RENDERER_ONLY`); a script is refused there and hands them on.
- 35 rows stay rejected with the reason found on 4 December 2026 (124 → 116 rows). Hashtag Basketball is now recorded as a
  prohibited fantasy service. The NHL schedule feed stays out because every game record carries betting odds.
- No access rule, statistic, selection rule, kit or card format changes (FREEZE-v2 holds). No code changes.

## 3 December 2026 — SRC-LADDER-v1 (owner orders; added under v30.0, no version change): live sources in order, free sources only

Owner order: "make it so that it goes to live internet sources for information. If one source don't give the information then
it will go to the next source and so on." [Record](research/verification/framework_change_2026-12-03-2/IMPLEMENTATION.md).
- `ml source-ladder`: for a game's sport and competition, the ordered live sources for each kind of fact; `--check` asks every
  site live for each SRC-ALT-v3 reader; `--fetch` opens them in order through `source-cycle` until one names both sides.
- `research/source_routes/LIVE_FEEDS.csv`: official feeds addressed by the game's date; the MLB schedule feed is read into values.
- `one-chat prepare` prints each game's ladders in the chat packet, asked live (`--no-live-check`, `--reader`), and writes
  `SOURCE_LADDER.csv`. No access rule, statistic, selection rule, kit or card format changes (FREEZE-v2 holds).
- **Free sources only** (second owner order the same day: "It has to be free source and don't need to pay for access"). A ladder lists only
  sources read with no payment, login or key: feeds marked `FREE_NO_KEY`, listed sources with a free `retrieval` record, and
  nothing named in the new `research/source_routes/PAID_SOURCES.csv`. During `--fetch` a pay or login wall is logged as
  `NOT_FREE` and the next source is opened. The chat packet carries the same rule. The 3 feeds and 168 of the 169 listed sources pass (see StatMuse below).
- **Open by hand** (owner decision the same day). A walk stays the script reader. When it finds nothing, it lists the sources
  it was refused at that the repository agent or the research chat may open (`OPEN_BY_HAND.csv`); the agent opens one such
  page itself, or the chat does. Verified live on the NHL score feed. No access rule changes.
- **All-sports live test** (owner request the same day). Ten sports build full ladders; handball and volleyball have no listed
  results sources. Of 64 sites whose rules could be read, the chat and the agent may open 64 and a script 63. Real fixtures
  were found in the NHL, the NFL and the Top 14. The test found pages counted as found on names in hidden code or an echoed
  query: a page now counts only when the words a reader sees show both sides, together on a results or line-up page. The
  news search now names the game.
- **StatMuse, ESPNcricinfo and X** (owner question the same day), each asked live. StatMuse's question-and-answer pages now
  ask for an account and declare themselves not free: they are named in PAID_SOURCES.csv; its league pages stay. ESPNcricinfo's
  rules answered 403, which blocks every reader. X refuses every AI reader: the chat packet now says to use the club's own
  site and, failing that, owner capture.

## 3 December 2026 — v30.0 / CR-2026.12.03-R1 / P-2026.12.03-v30.0 / SEL-2026.12.03-v6: the audit's improvements

Owner order: implement the improvements of the [audit of 3 December 2026](research/verification/audit_2026-12-03-1/AUDIT_REPORT.md).
[Implementation](research/verification/framework_change_2026-12-03-1/IMPLEMENTATION.md) · [plan amendment](research/external/EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-03.md).
- AUDIT-METRICS-v1: `ml audit-metrics` (top two by group, calibration, line base rate, one-chat cards, FACTS missing, RANK-v6 replay).
- DATA-PACK-v1 / TEAM-CENTRE-v2: per-game data pack and frozen repository reference (`baseline_p`) at `one-chat prepare`; the
  pack is published with the request. Points sports use the additive centre (NBA walk-forward Brier 0.2134, slope 1.05).
- KIT-v2 / SR-KIT-v30.0: measured hockey regulation-tie share and NFL key margins; v24.15 kept byte for byte in `ml/kit/legacy/`;
  `ml kit upgrade`; verification by the receipt's own kit version.
- RANK-v6 / SEL-2026.12.03-v6, requests from 4 December 2026 AEDT: calibrated chances (0.74 / 0.40 from the record), 0.58 floor,
  THIN_RESEARCH, UNMEASURED and UNSUPPORTED_DEPARTURE exclusions, record-based suspensions, one pick per driver.
- Brief v30.0 (forecasting first, 35% shorter); FREEZE-v2 (100 RANK-v6 picks); six hypotheses registered with one stop rule.
- Sources: RotoWire, the r.jina.ai proxy and the Open-Meteo API removed from the chat lists (`PREGAME_SOURCES_<SPORT>_v30.0.csv`);
  StatMuse is no longer the first source (STATMUSE-PRIMARY-v1 retired).
- Not built, by standing owner rules: price or closing-line records, the line as a prior, earlier request times.

## 1 December 2026 — v29.9 / CR-2026.12.01-R4 / SCV-2026.12.01-v22: six owner items

- SEAL-COND-v1: `NONE_FOUND` not-started source seals when research ends before the scheduled start; timed from that start.
- AUTO-DISPOSE-v1: `ml one-chat auto-dispose [--publish]`, run by prompt 4.
- Learning store: 294 NBA and 428 NHL 2026-27 results (Fox scoreboards, record-reconciled), 485 official NBA injury
  snapshots, 204 team box statistics; 0 quarantined.
- KIT-AUTO-v1: `ml kit verify-cards`; fixes the verifier's v24.15 parameter path. 3 reproduced, 1 not accepted, 20 without.
- BASELINE-CMP-v1: `ml baseline-compare`; first run research/baseline_compare/2026-12-01-1: cards 0.2428, baseline 0.2347 (after a
  review fix: game dates are taken in US Eastern time, so no game's own result enters its baseline).
- Cohort: unchanged rule (first 100 eligible games freeze); 14 in the sequence. [Implementation](research/verification/framework_change_2026-12-01-1/IMPLEMENTATION.md).

## 1 December 2026 — v29.8 / CR-2026.12.01-R3: SRC-CYCLE-v2, ask every site every time

- Owner order: try sites instead of ruling them out, then cycle on if access is refused. Every source is asked live
  each time; the SOURCES table's last column is now "refused when last asked", not a ban. A refusal is still never
  worked around.
- New `python -m ml source-cycle` (ml/source_cycle.py): asks each listed site in order, fetches the first that permits
  access and holds the field (`--find`), logs every answer to ATTEMPTS.csv; `--all` keeps going for a second lineage.
  Tests: ml/tests/test_source_cycle.py. Live check: cricbuzz REFUSED_BY_SITE, ESPNcricinfo REFUSED_BY_SITE (403),
  cricket.com.au FIELD_NOT_FOUND, Cricket World FOUND.

## 1 December 2026 — v29.7 / CR-2026.12.01-R2: SRC-CYCLE-v1 and the P-705 six-over settlement

- Owner order: cycle through sources when one lacks a field, in every sport. SOURCES gains SRC-CYCLE-v1 with a general
  order, per-sport orders audited on 1 December 2026, and the hosts not to open. The rule is added to prompt 1, prompt 3
  and the chat brief (rule 7).
- The owner named cricbuzz and ESPNcricinfo; neither was opened. cricbuzz.com is `BLOCKED_FOR_AI` for every AI agent and
  espncricinfo.com is `RULES_UNKNOWN` (robots.txt 403).
- P-705 revision-2: Heat 34/2 after six overs, from Cricket World's ball-by-ball commentary (overs 1–6 sum to 34; the
  innings sums to 137; fall of wickets agrees with Cricket Australia). Under 44.5 (rank 1) WIN, Over LOSS. Queue item
  U-704-1 closed; addendum appended to Part 11; Track P outcomes `research/one_chat/outcomes/2026-12-01-1`.

## 1 December 2026 — v29.6 / CR-2026.12.01-R1 / SCV-2026.12.01-v21: FIRSTPLAY-PROXY-v1

- Owner order: stop sealed games going unused. A game whose outcome rows carry no first-play evidence is timed from its
  scheduled start (the earlier of the card's and the registered start) in fixed-start sports; the research and the
  GitHub-timed seal must still precede it. Census of 1 December: 12 eligible games instead of 1.
- A supplied capture still takes precedence; a failing capture still excludes; tennis keeps the capture rule.
- Training already admits every settled card, sealed or not; this is now stated in RULES_REFERENCE. Unsealed cards stay
  out of the Track P test. [Amendment](research/external/EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-01.md).
- `ml one-chat score` reports `games_first_play_scheduled_proxy`. Tests: `ml/tests/test_v29_6_firstplay_proxy.py`.

## 29 November 2026 — v29.5 / CR-2026.11.29-R1 / P-2026.11.29-v29.5: research rules from the P-704–P-716 audit

Owner order: add the rule changes the audit supports, and make StatMuse the primary statistics source.

- **ONE_CHAT_BRIEF_v29.5** replaces v29.2 (archived unchanged under `archive/superseded_2026-11-29/`), with six card-writing rules:
  STATMUSE-PRIMARY-v1, AVAIL-SIZE-v1, AVAIL-LATE-v1, SENS-FLIP-v1, CARD-RETAIN-v1 and SIGN-CHECK-v1.
- **SOURCES §2.3:** StatMuse is the primary statistics source and first settlement lineage for the NBA, WNBA, NFL, CFB, NHL,
  MLB and StatMuse FC soccer; it is not a field owner for schedule, availability or lineups. NCAAB keeps its routes.
- The basketball, soccer, ice hockey, baseball and American football prompts point to the rules at step 3.
- **Ranker (SEL-2026.11.29-v5, owner order):** RANK-v5 for requests from 30 November 2026 ranks only lines at least 0.55 given
  a decision and not flagged CONTRADICTS_OWN_CENTRE, INCOHERENT_ACROSS_LINES, NO_RESULT_SOURCE or SENSITIVITY_FLIPS (new
  optional `sensitivity_flips` header). Earlier cards keep RANK-v4 ranks byte for byte; `ml.selection_shadow` reports
  RANK-v4 beside it. On the 24 sealed development cards RANK-v4 went 22W / 25L and the SIGNAL filters 12W / 15L: no
  evidence either way yet.
- **Unchanged:** the kit, scoring, the Track P statistic and EVALUATION_PLAN_v29.0.
- **v30.0 list:** full-member T20I row, NCAAB row, measured back-to-back totals effect, and a ranker that skips flipping or
  absence-driven lines once a prospective shadow supports it. [Implementation](research/verification/framework_change_2026-11-29-1/IMPLEMENTATION.md).

## 29 November 2026 — Settlement, audit, canonical import and archive: P-704 to P-716 (`MINI202611257E4F4FBD`, `MINI20261129FROS7B21`, `MINI20261129T0949A`)

- Three chat minis pulled byte-exact from `forecast-seals` and `card-drops` with the owner's running logs; the pasted 7E4F4FBD log stopped at G0008, and GitHub supplied the sealed G0009 card and the G0010 registration.
- 13 cards settled from permitted, hashed captures (StatMuse first for NBA, NHL and Serie A; Fox Sports, clubs and Cricket Australia as second lineage): 54 rows, 26 WIN / 26 LOSS / 2 UNRESOLVED.
- Canonical import P-704–P-716 into Part 11: prefix byte-identical, 26/26 blocks read back. Next canonical ID P-717.
- 13 deep loss reviews (`DLR-2026-11-29-001`–`013`); intake 2026-11-29-1 from all 24 sealed cards; outcomes for the 11 sealed cards; five `NO_FORECAST` dispositions published.
- T0949A G0002 (Pacers @ Bulls) has no card bytes and gets no ID until the chat supplies the original card.

## 23 November 2026 — v29.4 / CR-2026.11.23-R2 / P-2026.11.23-v29.4: contracts and pairs (third external review)

The owner passed on a read-only external review (7.3/10), with an order to implement what actually needs
implementing. Each claim was reproduced first ([triage](research/verification/external_reviews_2026-11-23/TRIAGE.md)).

- **Contract identity.** A half-point run line is the match winner only in MLB; NPB, KBO and any other baseball
  competition allow ties, so `±0.5` stays a handicap there (`RULES_BASEBALL`). `prepare` keeps two different totals
  (140.5, 145.5) as two contracts, and each side of a winner or paired spread keeps the excerpt of the line that named
  it.
- **Coherence.** `INCOHERENT_ACROSS_LINES` compares lines only on one registered quantity (family, period, endpoint,
  action, unit). This replaces the v29.3 25% rule, which still confused 74.5/80.5 and missed 130.5/180.5. Intake and
  score use the same registered definitions; the check-drop preview says when none were found.
- **Kit aliases.** [KIT_COMPETITION_ALIASES.csv](research/one_chat/KIT_COMPETITION_ALIASES.csv) lets the packet name
  the reviewed row for six competition names; the kit is unchanged.
- **SELECT-SHADOW-v2** ([plan](research/external/SELECTION_SHADOW_PLAN_v2.md)) replaces v1 before any eligible game.
  - The decision is two distinct picks both winning per eligible request, with a pair-coverage floor of 0.5.
  - One conditional probability is used throughout (the 50/36/14 case is admitted at 58.14%).
  - Inputs must be a registered score with 0 custody problems, plus the plan's verified publication time.
  - Conflicting or missing grades are refused, and every pair is marked `SAME_QUANTITY` or `SAME_GAME`.
- **CURRENT_STATE.** The manual canonical-ID rows (P-696 / P-697) are replaced by a pointer to the generated block,
  and two undated status sentences are dated.
- **Unchanged.** Sealed cards, the registered rank and score, and EVALUATION_PLAN_v29.0. Intake 2026-11-22-2 rescored
  with 0 custody problems.
- **Deferred with reasons.** Missing facts, the frozen league comparator, joint pair probabilities, timing evidence and
  a durable capture store.

## 23 November 2026 — Settlement, audit, canonical import and archive: P-697 to P-703 (`20261120-495CEEB69E9540938CF6A7DAA7B546B4`)

Pulled the GitHub mini `20261120-495CEEB69E9540938CF6A7DAA7B546B4` (20–22 November 2026) from `origin/forecast-seals` (7 registered requests, 3 sealed cards: G0001, G0003, G0007) and `origin/card-drops` (4 refused drops: G0002, G0004, G0005, G0006). Archived byte-exact at `archive/settled_minis_2026-11-22/20261120-495CEEB69E9540938CF6A7DAA7B546B4/` with `FROZEN_MANIFEST.csv` and `DROP_LOG.csv`. Settled all 7 games (**P-697 to P-703**, 30 contract rows, 15 WIN / 15 LOSS, **0 UNRESOLVED**) from permitted captures in `../one_chat_captures/2026-11-22-2/`, audited under `SRC-ALT-v3` / `EXH-v1` / `DEEPLOSS-v1` / `ONE-CHAT-v3`, and appended 7 canonical wrappers and 7 settlement addenda to [Part 11](prediction%20logs/PREDICTION_LOG_COMBINED_11.md) (prefix byte-identical, 14/14 readback). 9 deep loss reviews (`DLR-2026-11-22-011`–`019`) appended to `research/deep_loss/DEEP_LOSS_REGISTER.csv`; `BASKETBALL_TOTAL_WITHOUT_PACE_MODEL` now has 4. `ml one-chat intake --from-seals` written to `research/one_chat/intake/2026-11-22-2` (all 13 sealed cards; supersedes 2026-11-22-1 as the census) and `ml card-training run` to `research/card_training/2026-11-23-1`. Highest canonical ID **P-703**, next **P-704**. No game is Track P-eligible (first play unverified on all three sealed cards). Two duplicate local exports already committed under `research/active_minis/received/OWNER_DROP_2026-11-15/` were deleted from the local "to be settled" folder after a byte-for-byte check. [Settlement](research/verification/mini_import_P-697_P-703_2026-11-22-2/SETTLEMENT.md), [Audit](research/verification/mini_import_P-697_P-703_2026-11-22-2/AUDIT_REPORT.md), [Import report](research/verification/mini_import_P-697_P-703_2026-11-22-2/CANONICAL_IMPORT_REPORT.md).

## 23 November 2026 — v29.3 / CR-2026.11.23-R1 / P-2026.11.23-v29.3: the coherence flag compares one quantity only

Found while settling: intake from seals flagged the WBBL card G0007 `INCOHERENT_ACROSS_LINES` because the v29.2 check compared its 6-over score (41.5) with its 20-over innings total (148.5). Card rows carry no period or endpoint, so two totals are now compared only when their lines are within 25% of each other (alternate lines on one quantity); handicaps are unchanged. The flag never refuses a card, and no sealed card or score changed. Test: `test_totals_on_different_quantities_are_not_compared`.

## 22 November 2026 — v29.2 / CR-2026.11.22-R1 / P-2026.11.22-v29.2: a request that registers can always be carded

Owner order: review the failed `seal-drops` runs and fix them. Six drops were refused between 18 and 22 November:
an AHL request with `ML` as a line (a raw "could not convert string to float" crash), an NBA card and an NBL card whose
FACTS `source` was prose instead of a page address, a soccer card with no not-started page, and an NHL card whose
request had been registered with one side per label, and a Jastar U20 card whose request put two different spreads
("Aktobe +4.5", "Torpedo -3.5") under one label: in both, no card could ever pass both the request and the card checks.
- Registration now runs the card's own line rules (`forecast_integrity.line_shape_problems`, shared with `one_chat.check`):
  every label carries all its sides, a winner line is empty, and a text line is refused with its reason.
- Registration refuses one contract registered twice. Where no draw is possible (basketball; ice hockey including the
  shootout; baseball including extras; tennis), a moneyline and either side's ±0.5 are the same winner contract: the
  re-registered AHL request (P-689) had two labels for one result, which counted it twice.
- `prepare` reads half-point spreads in those sports as that winner contract; a real spread stays a handicap.
- Refusal reasons say how to fix a FACTS `source` and `not_started_source`; the run summary keeps up to 3,000 characters.
- [ONE_CHAT_BRIEF_v29.2](research/external/ONE_CHAT_BRIEF_v29.2.md): a checklist before a card is handed over and the
  rules for a request written by hand; [drops/README.md](drops/README.md) and the [runbook](research/one_chat/RUNBOOK.md) point to it.
- Owner: two different spreads in a request ("Aktobe +4.5", "Torpedo -3.5") are asked for on purpose. `prepare` now
  registers them as two contracts, each priced on both sides, instead of refusing them.
- Check drops: a draft pushed to `drops/check/` runs the exact seal checks (one shared `_block_refusal`) and
  publishes nothing. A refused card, never sealed, may be corrected and pushed as a new file before first play.
  Seal summaries state the margin before the scheduled start. Refusal reasons are no longer cut at 300 characters.
- Two external reviews (owner, 22 Nov; [triage](research/verification/external_reviews_2026-11-22/TRIAGE.md)). The
  ±0.5 winner equivalence now needs the deciding score (a tennis games spread stays a handicap; this was a v29.2
  defect). `INCOHERENT_ACROSS_LINES` flags prices that break one score distribution; it is a flag and a check warning,
  never a refusal. The chat packet names the kit row and any family-prior fallback (the kit is unchanged). A replay at
  `as_of` ignores later seals and settlements, and a clock equal to first play is not before it.
  [SELECT-SHADOW-v1](research/external/SELECTION_SHADOW_PLAN_v1.md) registers a separate top-two policy that may
  issue one pick or none, compared with the frozen ranker on the same future games. Kit and model upgrades, availability
  effects, central pre-computation and gates on the registered rank need a v30.0 registration and are listed, not done.
- Owner: requests and cards may be sent after the scheduled start. Games often start late; the actual first play
  decides, so such a game is a full game log (request, seal, settlement, P-ID) and counts when the seal precedes the
  captured first play. The code already worked this way; the brief, drop README and runbook now say so, and a test
  covers a request registered after the scheduled start.
- Codex review of #12: the shadow comparison is confirmatory only with eligibility and the plan's publication time,
  takes games in the registered order, and reads "same contract" from the registered request definitions.
- Cleanup: 16 superseded `research/external/` files (evaluation plans v24.14 to v28.0, five-lane profiles and lane
  briefs v24.13 and v24.14, one-chat briefs v25.0 to v29.0) moved to
  [archive/superseded_2026-11-22/](archive/superseded_2026-11-22/README.md) with RELOCATIONS.csv (RELOC-v1). Live links
  repointed. Links left dead by the 19 November pruning now point at the `cb97bbc2a` permalinks.

The new checks run only when a new request is registered: an identical earlier registration is still recognised, and
sealed requests and cards keep the rules they were registered under. Scoring, the card format and
EVALUATION_PLAN_v29.0 are unchanged. [Implementation](research/verification/framework_change_2026-11-22-1/IMPLEMENTATION.md).

## 22 November 2026 — Settlement, audit, canonical import and archive: P-686 to P-696 (`20261118DA6D9F6251746B979F5895FA`, records only)

Pulled the >10-game GitHub mini `20261118DA6D9F6251746B979F5895FA` (18–20 November 2026) from `origin/forecast-seals` (10 sealed cards: `G0002`, `G0003`, `G0005`, `G0006`, `G0008`–`G0013`; 12 registered requests) and `origin/card-drops` (`G0001` unsealed card + `G0004` unregistered superseded AHL draft). Archived byte-exact at `archive/settled_minis_2026-11-22/20261118DA6D9F6251746B979F5895FA/` with `FROZEN_MANIFEST.csv`. Settled all 11 carded games (**P-686 to P-696**, 46 contract rows, **0 UNRESOLVED**) from robots-permitted official box-score captures saved to `../one_chat_captures/2026-11-22/`, audited under `SRC-ALT-v3` / `EXH-v1` / `DEEPLOSS-v1` / `ONE-CHAT-v3`, appended 11 canonical wrappers + 11 settlement addenda to [Part 11](prediction%20logs/PREDICTION_LOG_COMBINED_11.md) with byte-exact prefix and 22/22 block readback, appended 10 deep loss reviews (`DLR-2026-11-22-001`–`010`) to `research/deep_loss/DEEP_LOSS_REGISTER.csv`, ran `ml one-chat intake --from-seals` (`research/one_chat/intake/2026-11-22-1`) and `ml card-training run` (`research/card_training/2026-11-22-1`). Non-card keys `G0004` (superseded draft) and `G0007` (`NBA:0022600258` registered request with no card dropped — `NO_FORECAST`) consume 0 canonical IDs. Highest canonical ID **P-696**, next **P-697**, reserved **P-518–P-522** unchanged. `FREEZE-v1` holds; no method, rule, version or evaluation-plan change; no predictive advantage certified (`P-689` / `G0005` is the first game with verified pre-start server seal and official first-play capture). [Settlement](research/verification/mini_import_P-686_P-696_2026-11-22-1/SETTLEMENT.md), [Audit](research/verification/mini_import_P-686_P-696_2026-11-22-1/AUDIT_REPORT.md), [Import report](research/verification/mini_import_P-686_P-696_2026-11-22-1/CANONICAL_IMPORT_REPORT.md).

## 18 November 2026 — v29.1 / CR-2026.11.18-R2 / P-2026.11.18-v29.1: the owner's request text as written

Owner request: the chats work from the owner's usual request messages. Run on the owner's own text, `prepare` had refused all ten games. Six were real games refused for wording; four were unfilled templates, and refusing those is correct. `prepare` now reads:
- short side names;
- separator lines;
- spread wordings with a colon;
- `Away @ Home` headers;
- a moneyline on one side with a spread on the other, as two contracts.

It refuses template placeholders with a clear reason, and lists competitions still needing an official schedule page, once, in SCHEDULES_NEEDED.csv. A new `research/one_chat/SCHEDULE_SOURCES.csv` is read by default; a row covers competitions that start with it. Tests run on the owner's exact text (`ml/tests/fixtures/OWNER_REQUESTS_2026-11-18.txt`). No rule, registration or scoring change. [Implementation](research/verification/framework_change_2026-11-18-2/IMPLEMENTATION.md).

## 18 November 2026 — v29.0 / CR-2026.11.18-R1 / P-2026.11.18-v29.0 / SCV-2026.11.18-v20: several chats a day

Owner order: run four chats a day with up to ten games each, and fix what blocks that. Four problems were reproduced against v28.0 before the change: an intake of a chat's later copy voided the whole run; one unsettled game held back every later game indefinitely; one missing first-play capture stopped the whole scoring run; and one unfinished card in a mini blocked sealing of the rest. Fixes, each with tests in `ml/tests/test_v29_parallel.py`:
- `intake --from-seals` scores the first sealed copies;
- a registered 14-day settlement deadline, with a worst-case sensitivity;
- evidence problems recorded per game;
- sealing card by card, with retries when chats publish at the same time.

New `ml/one_chat_ops.py` adds `prepare` (requests, contracts, skeletons and a chat packet from the owner's messages), `register-requests` (a whole mini in one push), `seal --watch` and `templates` (per-sport blocks on main). Brief v29.0, plan v29.0 and runbook §7 are updated. Statistical constants are unchanged; no card, grade or canonical ID changed. [Implementation](research/verification/framework_change_2026-11-18-1/IMPLEMENTATION.md).

## 17 November 2026 — v28.0 / CR-2026.11.17-R1 / P-2026.11.17-v28.0 / SCV-2026.11.17-v19: review fixes

Owner order: implement every fix from the review of v27.0.
- **Windows bug:** `historical-pre-event append` crashed on Windows (`fcntl`). New `ml/file_lock.py` gives one cross-platform OS lock, now used there and by timing corrections, and a static test forbids POSIX-only imports elsewhere. A `windows-portability` CI job runs the lock, custody and historical tests on Windows.
- **Historical run:** a code change invalidates a run's current claim, so the initial HPPV run stays unchanged (it verifies at 8f2f38f). A new run, hppv_runs/2026-11-17-1, verifies with the current code; every output is byte-identical and only the code hash differs.
- **Rehearsal staging:** local staging and pending seal commits are now kept per seal branch, so a rehearsal cannot enter the registered evaluation.
- **GitHub activity:** fetched lazily, once per repository read, only when a server time is needed. A failed fetch raises and makes a score NOT_ASSESSABLE with the reason.
- **Statistics:** v28.0 registers lambdas (0.5, 0.7, 0.9) and a 600-game horizon with a reproducible power study (`ml one-chat power`) before any real request or card was registered.
- **Records:** stale v26/v27 pointers fixed, the workflow and archive rules now match practice, the drop-workflow trust model is documented, the HPPV README link and three lost dashes are corrected, and one_chat cleanups are done.

No card, grade, canonical ID, historical output or custody rule changed. [Implementation](research/verification/framework_change_2026-11-17-1/IMPLEMENTATION.md).

## 17 November 2026 — DROP-SEAL-v1: sealing through a drop branch (operational only)

Owner instruction: let an external research chat that can push files, but cannot run repository commands, register
requests and seal cards. It pushes to the `card-drops` branch (`drops/requests/<CARD_KEY>/`, then
`drops/cards/<CARD_KEY>.md`); the new `seal-drops` workflow runs `ml/drop_seal.py`, which calls the unchanged
`forecast_integrity.register_request`, `one_chat.publish_requests` and `one_chat.seal` and marks the drop commit
green or red. `ONE_CHAT_SEAL_BRANCH` may name only `forecast-seals` (default) or a `test-forecast-seals*` rehearsal
branch. No method, prompt, contract, timing rule, registry, statistical test or version changes; the drop push time
is not timing evidence. [Drop rules](drops/README.md), [runbook §3a](research/one_chat/RUNBOOK.md).

## 17 November 2026 — HPPV-v1 historical pre-event validation (separate Track H)

Implemented the owner's eight-stage Historical Prospective Performance Validation
Framework. A frozen census retains all 685 cards and 3,150 rows, original ranks,
probabilities, settlements and source references. New commands recover reviewed
originals, classify A–E evidence, append hash-chained custody/qualification revisions,
validate exact endpoints and independent outcomes, enforce sports-only benchmark
cutoffs, deduplicate actual event-contracts, and regenerate event-level statistics,
calibration, dependence sensitivities and historical verdicts from hash-bound inputs.
A separate strict-cutoff chronological algorithm study holds out entire events and
uses no unavailable features/labels. Initial assessment: zero independently Tier-A
qualified cards, HISTORICAL_EVIDENCE_INSUFFICIENT; missing custody proof is not
invented. README, state and scoreboard display separate H and P sections. No
canonical card or prospective v27.0 registry/test/400-game horizon is changed.
[Implementation and reproduction](research/verification/historical_pre_event_v1/README.md).

## CR-2026.11.16-R4 — v27.0: historical accounting, original-request custody and CI

Owner instruction: implement the repository review accurately and publish main. Every one of the 685 historical cards is accounted for, with its original cohort and missingness. Historical studies and current prospective certification are separately reported. Added immutable original requests and contract definitions, exact published-blob replay, independently verified server receipts, complete sequence checks, captured official first-play evidence, changing-average confidence sequences, typed feature candidates, protected code releases and a separate forecast-data branch. No historical card, grade or probability is rewritten and no success label is forced. See research/verification/framework_change_2026-11-16-4/IMPLEMENTATION.md.

## 16 November 2026 - v26.0 / CR-2026.11.16-R3 / P-2026.11.16-v26.0 / SCV-2026.11.16-v17 (ONE-CHAT-v2: demonstrated predictive advantage)

Owner order: implement the demonstrated predictive advantage fully, plus any other improvements needed, after an independent review rated v25.0 at 6/10 and reproduced six defects. All six are fixed with tests: one game counted once across every intake (game identity and native `event_id`); a supplied cohort must be the receipted, committed 100; intakes are manifest-hashed and must be committed, outcomes committed, and every capture re-hashed from its saved file; facts and the not-started check must fall inside the research window and before first play; whole-number lines are scored given no push; the timing-correction lock is an operating-system lock that a live writer can never lose. New: `ml one-chat seal` (commit, push, GitHub server push time), `receipts`, `history`, and an anytime-valid e-process verdict (DEMONSTRATED at e-value 20 with mean advantage at least 0.01; NOT_DEMONSTRATED at 400 games), simulated before registration (about 1% false alarms on a mean-zero null; median 176 games for a calibrated card favouring sides at 58-72%). Brief v26.0 and plan v26.0; v25.0 files retained. No card, grade or canonical ID changed. [Implementation](research/verification/framework_change_2026-11-16-3/IMPLEMENTATION.md).

## 16 November 2026 - Stale releases retired; bulk-history source check (CR-2026.11.16-R2, L-3)

Owner order of 16 November. MLB-CYCLE-4, NHL-CYCLE-6 and NBA-CYCLE-4 are RETIRED in the model registry (entries 17 to 19) and removed from CURRENT_RELEASES.csv: stale for the current code, zero frozen games. Tiers move from A to B; the declared card references (TB2-MD, BASELINE_ONLY) are unchanged. The 29 per-league workshop folders are marked retired in place. football-data.co.uk and tennis-data.co.uk were checked under STATS-ONLY-v2 and are BLOCKED for the script reader, so nothing was downloaded; no permitted multi-competition source for basketball, hockey or baseball was found, so the per-sport pooled test for those sports remains open.

## 16 November 2026 - Settlement revisions import 2026-11-16-1 (records only)

Owner order of 16 November (S-1). Revision-2 settles the 53 rows left UNRESOLVED by the 14 and 15 November imports from the owner's located sources (SRC-RECOVERY-20261116R1): P-664 Tappara 2-4 HPK; P-661 and P-662 six-over scores by a one-run threshold bound; P-678 England 19-1 after five overs; P-683 and P-647 corners from the official J.League club tables. 26 WIN, 27 LOSS, 0 UNRESOLVED remaining in the effective view. Captures re-hashed and re-read; no blocked page opened. One deep loss review (P-662) added to the register. Six addenda appended to Part 11 with exact readback. No card, rank, probability or canonical ID changed. [Report](research/verification/settlement_import_2026-11-16-1/CANONICAL_IMPORT_REPORT.md).

## 16 November 2026 - Combined Log rollover, Part 10 to Part 11 (records only)

Prompt 5 under the owner order of 16 November (K-1). Part 10 closed at 1,530,426 bytes with 26 originals P-660–P-685 (1.5 MB threshold exceeded); Part 11 opened with header, continuity and queues only. Highest P-685, next P-686 unchanged; no forecast, settlement or copied card. [Receipt](research/verification/combined_rollover_2026-11-16-1/README.md).

## 16 November 2026 - v25.0 / CR-2026.11.16-R2 / P-2026.11.16-v25.0 / SCV-2026.11.16-v16 (ONE-CHAT-v1, STATS-ONLY-v2)

Owner order: implement the recommendations of the 16 November audit; sources that carry prices may be used with the prices stripped. FORMAT + measurement policy + PROCEDURE. New `ml/one_chat.py` (`ml one-chat intake|score|template`): the chat's `ONECHAT_V1` block is parsed as written, admitted or refused with reasons, ranked by its own numbers and flagged for the registered hypotheses; scoring is the game-mean Brier on supplied lines against 0.25 with the first 100 eligible games frozen as the cohort and on-request audits at any count. New [chat brief](research/external/ONE_CHAT_BRIEF_v25.0.md) replaces the five-lane upload set for new games; [EVALUATION_PLAN_v25.0](research/external/EVALUATION_PLAN_v25.0.md) supersedes the unstarted EXT-EVAL-v2 for new games; FREEZE-v1 now runs to this cohort. STATS-ONLY-v2 added to CORE, RULES_REFERENCE, AUDIT_REVIEW_PROTOCOL and DATA_PROVENANCE. `VERSIONS.csv` with `ml state --restamp`; `ml/deep_loss.py` and the deep loss register (21 reviews seeded); `ml learning-status --card-rows` clocks on card games; prompt 6's stale opening line fixed; CORE shortened (dated paragraphs reduced to pointers). No issued card, grade, earlier registration or model changed. Tests: ml/tests/test_one_chat.py, test_release_records.py. Originals in https://github.com/danisgreat/Sports-Research/blob/8f2f38faf2dda46986c20df3d503f4f8115e225b/archive/superseded_2026-11-16-2. [Implementation](research/verification/framework_change_2026-11-16-2/IMPLEMENTATION.md).

## 16 November 2026 - CR-2026.11.16-R1 (audit, repairs and records; no method change)

Owner instruction: review all files, apply the framework improvement rules and say how to improve it. On-request comprehensive audit of P-001 to P-685 (AUDIT-ANYTIME-v1): [report](research/verification/retrospective_2026-11-16-1/RETROSPECTIVE_REPORT.md). Main finding: no current card is a forecast of record (0 ledger rows, 0 frozen model-lane games, 0 games eligible for the 100-game assessment, 0 learning-log games), and the November chat numbers are not distinguishable from 0.5. Four defect repairs with tests: plus-handicap check extended to period and corner side lines; timing-correction binding fixed to the ledger's registered columns; stale correction lock recovered; owner-requested reviews counted by the review clocks. PROMPTS.md and CURRENT_STATE pointers corrected. Six hypotheses registered PROPOSED_NOT_TESTED. No forecast, grade, selection rule, parameter, model, prompt version or scoring version changed. [Proposal](research/verification/framework_change_2026-11-16-1/CHANGE_PROPOSAL.md), [implementation](research/verification/framework_change_2026-11-16-1/IMPLEMENTATION.md).

## 16 November 2026 - SRC-RECOVERY-20261116R1 (sources only)

Owner request: find and add permitted sources for unresolved sporting fields. Added eight exact-field settlement routes, official J.League CK-table alternatives and a mixed-clock reader snapshot, with immutable source captures kept externally. Fresh reader checks still refuse ESPNcricinfo/Sofascore unknown rules and blocked Cricbuzz. WBBL phases are explicit one-run bounds, not invented exact scores. Original audits, grades, canonical IDs, training studies and MDS v24.20/profile v24.15 remain unchanged. [Evidence and limits](research/verification/source_recovery_2026-11-15-1/REPORT.md).

## 15 November 2026 - CR-2026.11.15-R5 (records only)

Owner instruction: fully review and settle every game log in the to-be-settled folder under the framework rules. Seven chat-local minis (75 cards, 26 games, 14-15 Nov) copied byte for byte to research/active_minis/received/OWNER_DROP_2026-11-15/; audited; finals from audited permitted sources; P-660–P-685 imported to Part 10 one ID per game in order of scheduled start (101/101 exact readback); 140 W / 135 L / 50 UNRESOLVED rows, zero primary; 21 deep loss review groups. P-664 (Tappara U20 v HPK U20) final not verified. Owner note: future game logs come from one chat per game. Package: research/verification/mini_import_P-660_P-685_2026-11-15-1.

## 15 November 2026 - v24.20 / CR-2026.11.15-R4 / P-2026.11.15-v24.18 (CARD-TRAIN-v1)

Owner instruction: all the records and settled game logs must be ingested, admitted and used in an actual training run. New `ml/card_training.py` (`ml card-training run|verify`): ingests the effective card history, admits or excludes every row with a reason, and trains walk-forward calibration (identity, Platt, per-sport Platt) and outcome (L2 logistic) models on earlier weeks only, with card-clustered intervals. Prompt 4 runs it after every import; prompt 6 too. Studies only (ML-SEP-v1). Tests: ml/tests/test_card_training.py. ML_PIPELINE section 12, CORE, RULES_REFERENCE; prompts restamped. Originals in https://github.com/danisgreat/Sports-Research/blob/8f2f38faf2dda46986c20df3d503f4f8115e225b/archive/superseded_2026-11-15-4.

## 15 November 2026 - v24.19 / CR-2026.11.15-R3 / P-2026.11.15-v24.17 / SCV-v15 (AUDIT-ANYTIME-v1)

Owner instruction: a comprehensive audit can be done at any time, without 100 games, eight weeks or any other minimum. Prompt 6 runs at any level on request; learning-status counts are reminders. `ml/external_evaluation.py` gains `on_request` (CLI `external evaluate --on-request`): every eligible settled paired game to date, status AUDITED_ON_REQUEST, never PROMOTION_ELIGIBLE. The frozen first-100 cohort, FREEZE-v1, forecasts, models and settlements are unchanged. New research/external/EVALUATION_PLAN_v24.19.md; SCORING section 14; CORE, RULES_REFERENCE, ML_PIPELINE, EXTERNAL_RESEARCH_PROTOCOL_V3, HYPOTHESIS_REGISTER and indexes updated; prompt suite restamped. Tests: ml/tests/test_audit_anytime.py. Originals in https://github.com/danisgreat/Sports-Research/blob/8f2f38faf2dda46986c20df3d503f4f8115e225b/archive/superseded_2026-11-15-3.

## 15 November 2026 - v24.18 / CR-2026.11.15-R2 / P-2026.11.15-v24.16 / SCV-v14

Owner-authorized implementation of the audit recommendations and two reproduced timing gaps. Shared card/primary evidence admission; hash-chained official-first-play corrections consumed by scoring; mandatory new-card contract reviews; opponent-strength and measured-availability checks; method/sample/uncertainty and legacy separation; actual source-access rows in packets; native rematch identity and exact final-mini handover manifests. No invented effects, predictive promotion, historical card rewrites or ASSESS-100 backfill. [Implementation and issue closure](research/verification/framework_change_2026-11-15-2/IMPLEMENTATION.md).


## 15 November 2026 - v24.17 / CR-2026.11.15-R1 / P-2026.11.15-v24.15 (TIMING-v3)

Owner instruction after reviewing the 14 Nov audit: research that begins before the actual start is good enough; a card written after the start is fine if writing began before it. New timing label `PRE_START_RESEARCH` (ml/picks.py lint, ml/ledger.py derivation and scoring strata, ml/primary.py phase, ml/learning_log.py input check; tests in ml/tests/test_timing_v3.py). It requires `research_started_at`, a not-started observation (URL and time, at or after the research start) and `outcome_exposure: NONE_RECORDED`, and is pooled with `PREGAME` in scoring. RESEARCH_PROTOCOL Part E, CORE, SCORING_AND_VALIDATION §12, CARD_AND_LOG_TEMPLATES and prompts 1 and 3 updated; every prompt file restamped P-2026.11.15-v24.15. The 14 Nov audit's 30-minute proposal is withdrawn. Not changed: the input horizon, ENV-v2 issuance, the EXT-v3 paired-experiment freezes, earlier labels.

## 14 November 2026 - CR-2026.11.14-R1 (records only)

Owner instruction: audit every file in the owner drop, assign canonical IDs to each game in chronological order, run prompts 3 (settle), 4 (import) and 5 (next combined log) in order. Owner decisions: one ID per game; proceed without the missing D3C239297F final mini; write in the Projects clone. Results: P-639–P-659 imported to Part 9 (90 records, 113/113 exact readback), Part 9 closed, Part 10 opened. Every record is chat-local and NOT_ISSUED (zero primary rows). Audit findings, the disclosed session breach (hcmotor.cz opened before the audit) and proposals: [AUDIT_REPORT](research/verification/mini_import_P-639_P-659_2026-11-14-1/AUDIT_REPORT.md). Repair: `-text` for `archive/retired_active_minis_2026-11-12/**` (RELOC-v1 hashes failed on autocrlf clones). Test scope: the empty-unresolved-queue assertions in `test_card_history_imports.py` and `test_relocation.py` now apply to P-001–P-638 and pins the only later unresolved rows to P-647's three corner rows. No method, prompt, model, probability or earlier grade changes.

## 12 November 2026 - CR-2026.11.12-R1 (records only)

Owner instruction: remove the active mini logs from the repository so that each research chat keeps its own mini. All ten files under `research/active_minis/` move unchanged (git renames) to `archive/retired_active_minis_2026-11-12/research/active_minis/`; every one was already settled and imported or held no cards. CURRENT_STATE's active-mini pointer is NONE and the generated state block is rebuilt. No method, prompt, profile, kit, model, probability, grade or canonical ID changes.

## 11 November 2026 - v24.16 / CR-2026.11.11-R4

Owner-directed ASSESS-100 / EXT-EVAL-v2: assess the first 100 eligible fully settled paired games immediately, without an eight-week or completed-week requirement. Add an event-equal inference path, fixed settlement-ordered cohort and reusable cohort-hash verification. Preserve forecast/profile/kit v24.15, all historical records and model cores. Time/dependence diagnostics, uncertainty, exact pre-start comparison/publication evidence and no automatic promotion remain. [Implementation](research/verification/framework_change_2026-11-11-4/IMPLEMENTATION.md).


## 11 November 2026 - v24.15 / CR-2026.11.11-R3

Owner-authorized operational/statistical correction before any v24.14 card: EXT-v3 supports undated pre-start evidence, explicit reduced/six-lane modes, partial pricing, official delay amendments, separately dated source access and pre-exposure single-research comparisons. Install 32 measured soccer league rows in the main table/kit; correct aggregate-file cricket ingestion through a versioned hash-verified rebuild. Add shadow recent-team centres with explicit coverage/validation limits, settlement fact scorecards and effort reporting. Work in the clone outside OneDrive. Preserve originals and historical forecasts; live five-chat pilot and predictive benefit remain unproven. [Full explanation](research/verification/framework_change_2026-11-11-3/IMPLEMENTATION.md).


Owner instructions, 10 November 2026: add the Australian rules game request to the per-game formats, and treat AFL finals lines as including extra time. REQ-v4 now covers ten sports. GAME_REQUEST_TEMPLATE §1 holds the format verbatim, §1b reads its lines, and it replaces the free-form block in the AFL/AFLW prompt-1 sport file. AFL-ET-1, owner convention of the same date: every Australian rules finals line includes extra time, unless its own text names regulation or a segment. No retained final records extra time, so no earlier grade is revised. No card, grade, probability, canonical ID, method, model or selection rule changes. [Implementation](research/verification/framework_change_2026-11-10-2/IMPLEMENTATION.md).

# Records and versions aligned — MDS/P v24.11 / CR-2026.11.10-R1 / P-2026.11.10-v24.9, 10 November 2026

Owner instruction, 10 November 2026, after a full log audit that found nothing left to settle. PROCEDURE only: the scoreboard now covers P-584 and P-623–P-638; CURRENT_STATE's hand-kept highest and next IDs and its Be1–Neptunas note are corrected; the active mini has a dated authority, pointer and lease addendum; P-633 has an owner-requested deep loss review, appended to Part 9 and labelled as not required by DEEPLOSS-v1. The version bump also identifies the 9 November prompt 1 research-coverage section and reporting-code changes, which shipped without one. No card was issued in that gap. No card, grade, probability, canonical ID, method, model or selection rule changes. [Implementation](research/verification/framework_change_2026-11-10-1/IMPLEMENTATION.md).

# Models kept separate, and a learning log for every game — MDS/P v24.10 / CR-2026.11.09-R5 / P-2026.11.09-v24.8, 9 November 2026

Owner instruction: while the ML has not improved the predictions, keep its predictions separate from the framework, and build solid logs to teach models later. ML-SEP-v1 (`ml/ml_separation.py`): no fitted release is a card reference without an evidenced promotion row, and none exists. NHL and MLB reference rows are appended as BASELINE_ONLY, and the NBA keeps TB-2-MD. `pregame reference` refuses, the linter rejects a model_p number or a model reference_id, and the shadow block hides the model's probabilities. The releases still run as shadows and in the league-day lane. LEARNLOG-v1 (`ml/learning_log.py`, `python -m ml learning-log init|check|link|build`, research/learning_log/ with a 110-row feature dictionary): each new card gets point-in-time features, availability, prior games, outcome and grades, checked in code. Prompts 1, 3, 4 and 6 use it. The other agent's source_sweep_2026-11-09-1 folder is committed unchanged. Release code closure untouched. [Implementation](research/verification/framework_change_2026-11-09-4/IMPLEMENTATION.md).

# Pregame sources by sport and field — MDS/P v24.9 / CR-2026.11.09-R4 / P-2026.11.09-v24.7, 9 November 2026

Owner instruction: sweep every log for its pregame sources and add accurate, up-to-date alternates for every sport and competition. 201 log files (180 unique), 9,670 citations and 3,079 distinct URLs were audited under the eight-token rule: 694 are blocked for AI and 424 have unreadable rules. 226 candidates were tested by a policy-checked fetch. SRC-PRE-v1 adds research/source_routes/PREGAME_SOURCES.csv (139 sources, with field, replacement, when_to_check and use rule) and PREGAME_SOURCE_REJECTIONS.csv (118 rows, including 8 betting and prediction sites excluded by the firewall). Prompt 1 now reads both. Gaps that remain NOT_VERIFIED: all-league soccer xG, WNBA statistics, NCAA basketball ratings, and the official KBL and PBA statistics. No card, grade, ID, reference, release or ml/ code change. [Report](research/verification/source_sweep_2026-11-09-2/REPORT.md).

# Owner per-game request formats — MDS/P v24.7 / CR-2026.11.09-R2 / P-2026.11.09-v24.5, 9 November 2026

## 2026-11-09 · owner-directed permanent closure of nine corner contracts

All nine previously unresolved corner rows are UNATTAINABLE, completely resolved administratively and excluded from future settlement/research retries. Dated exact-key revisions preserve originals; both revision engines reject later reopening. Only the separate P126/P418 identity/custody tasks remain open. No sporting result, model label or new canonical ID. [Report](research/verification/historical_closure_2026-11-09-1/REPORT.md).

## 2026-11-09 · historical evidence and chronological custody repair

Source-bound aliases, literal-contract recovery and dated effective revisions preserve the immutable logs. P638 retains the distinct Geelong–Carlton card; P596/P598 definition losses and26 older-row corrections/corroborations feed reports without new primary forecasts.139 exactURL access checks and27 tested field routes added. All160 earlier queue rows reconciled; missing fields and nonrecoverable provenance remain explicit. [Report](research/verification/historical_resolution_2026-11-09-1/REPORT.md). No forecast method, calibrated parameter or prospective promotion.

## 2026-11-09 ·MDSv24.8 /CR-R3 /Pv24.6

Owner-authorized integrity fixes after review: exact standings identity/provenance/time admission; nested probabilities by contract scope; effect competition/target/unit admission;50games plus8weeks in general prospective evaluator; mandatory source access at every sporting HTTP fetch/redirect for OpenAI+Anthropic tokens. Added209 explicit competition/scope source rows with actual tests/limits. Imported15originalsP623–P637 preserving allcorebytes, settledP584 and two real frozen NBA bundles; old missing fields/aliases remain unresolved. New mini20261109R3NEXT, nextcanonicalP638. Releases integrity-refrozen only if realgatepasses; no performancepromotion. Full evidence: research/verification/framework_change_2026-11-09-3/IMPLEMENTATION.md.

The owner's request formats for nine sports are now GAME_REQUEST_TEMPLATE §1 (REQ-v4), verbatim: basketball, soccer, cricket, tennis, ice hockey, rugby league, rugby union, American football and baseball. Each one heads its prompt-1 sport file. §1b maps each line to a family, quantity, endpoint and deep-loss-review role. The DEEPLOSS-v1 top-total trigger now covers goals, corners and full-innings totals. AFL and other sports keep their free-form blocks.

# Sources that block AI agents — MDS/P v24.6 / CR-2026.11.09-R1 / P-2026.11.09-v24.4, 9 November 2026

Owner instruction: when a source blocks AI agents, find alternate sources for the same information, for every sport, league and competition. SRC-ALT-v1: `python -m ml source-audit` checks robots rules for the Anthropic agent tokens and `ai-input=no`. Only ALLOWED or NO_RULES_FILE sources are opened, and a blocked or unknown source is never reached another way. The register was audited (245 URLs: 45 blocked for AI, 32 unknown), as were 130 candidates, and permitted alternates by sport are now in SOURCES.md. Correction: Basketball-Reference permits Anthropic agents on its box-score pages (the 8 November note said it blocked them).

# Enforced integrity — MDS/P v24.5 / CR-2026.11.08-R2 / P-2026.11.08-v24.3, 8 November 2026

The owner asked to implement the review of v24.4: make the code enforce the rules and close the forecast, settlement and evaluation cycle. These fixes are now enforced in code, each with a rejection test:

- **Binding:** a reused pregame reference must match the event and the contracts, and a card's p must sit on its own PICKS_V2 row.
- **Card checks:** probabilities stay within [0, 1], dates and sides must be valid, and a late card cannot be labelled PREGAME.
- **Derived timing:** the ledger takes timing from evidence, not from the card's claim.
- **Ingest:** publication order and correction chronology are enforced, and a store lock stops a second writer.
- **Study scale:** the development study's loss scale now comes from past data only.
- **Effective settlements:** one view, validated revision chains, consumed by card history.
- **Promotion and scoring:** promotion needs the full declared improvement, a wrong certain forecast gets infinite log loss, and strata are scored separately.
- **Releases:** GATE-v2 checks lineage by registrable domain and by revision, needs both regulation scores, and binds each release to a receipt.
- **Adjustments:** structured, immutable ADJUSTMENTS rows.
- **Regime rows:** re-tested chronologically (NBA playoffs confirmed; MLB postseason, NRL early season and AFL finals at half size).
- **State:** a generated block in CURRENT_STATE.

The integrity fixes change the forecast-path code. NBA-CYCLE-2 is therefore frozen through the new gate. NHL and MLB fail it on data (one single-lineage NHL final; one MLB season), so their releases are listed as stale. Cleanup:

- live pages keep current instructions only, and their history moved to `research/history/`;
- PROMPTS.md now points to the single operator index;
- old engine sections are archived;
- lessons carry an applicability status;
- the regime study code moved to `ml/studies/`.

# Owner decisions and competition rules — MDS/P v24.4 / CR-2026.11.08-R1 / P-2026.11.08-v24.2, 8 November 2026

Owner instructions on the four items left open on 7 November, and a re-verification of every logged competition's rules. STATISTICAL + PROCEDURE.

- **Regime multipliers:** tested against the reference on verified NBA, MLB, AFL and NRL finals, with leave-one-season-out scoring ([study](research/verification/framework_change_2026-11-08-1/regime_study/REGIME_STUDY.md)). Four effect rows move a number; the rest are null, not estimable or retired.
- **External-chat route:** no accuracy gain and structural custody gaps, so it is retired; its files are archived.
- **Decision lab:** kept as a firewalled separate contributor, with a code test.
- **Deep loss reviews (DEEPLOSS-v1):** required for every losing top side, top total and rank 1 row, using a 14-section template.
- **Competition rules:** about 130 competitions re-verified; corrections in the sport files ([report](research/verification/framework_change_2026-11-08-1/COMPETITION_RULES_VERIFICATION.md)).

# Contradictions removed from the merged documents — MDS/P v24.3 / CR-2026.11.07-R3 / P-2026.11.07-v24.1, 7 November 2026

Owner instruction: "do comprehensive research to remove the contradictions in merged files and to shorten anything when necessary". Class PROCEDURE. Rewrote RULES_REFERENCE, RESEARCH_PROTOCOL, WORKFLOW, ML_PIPELINE and PARAMETERS, and cleaned the appended sections in REFERENCE_MODEL_PROTOCOL, RULES_ICE_HOCKEY, RULES_SOCCER, RULES_CRICKET and CORE. 47 contradictions were resolved, each with its governing rule. The receipt sentences of the eleven prompt-1 sport files now follow the v24 reading gate (suite v24.1). CURRENT_STATE's method and control rows were brought up to date; `.gitattributes` follows the archived prompt; CARD_AND_LOG_TEMPLATES now reads S1–S19. Web rechecks of the checklist publication times; two unsourced NHL numbers removed. 33% shorter overall. No method, width, constant, reference, ID or grade changed. Owner checks: regime multipliers (R-18), the external route, the decision lab. Erratum: S19 in today's settlement documents is N/A for those pre-v24 cards. [Report](research/verification/framework_change_2026-11-07-3/CONTRADICTIONS.md).

# Consolidated documents — MDS/P v24.2 / CR-2026.11.07-R2, 7 November 2026

Owner instruction: "implement all of the merge and archive actions" of the [framework review](research/verification/review_2026-11-07_framework/REPORT.md) §4. FORMAT only: no rule, number, prompt step, ID or grade changed. Root documents 67 → 44. New merged files: RULES_REFERENCE, RESEARCH_PROTOCOL, WORKFLOW, ML_PIPELINE, PARAMETERS. Appended: FORECAST_CYCLE → REFERENCE_MODEL_PROTOCOL; RULES_NHL → RULES_ICE_HOCKEY; LEAGUE_RULES_SOCCER → RULES_SOCCER; LEAGUE_RULES_CRICKET → RULES_CRICKET; METHOD → CORE. All merges are verbatim, with originals in `archive/consolidation_2026-11-07/merged_sources/`. Archived: BASKETBALL.txt, the extended supplied-first prompt, the two dated ML proposal documents, VALIDATION_EVIDENCE, RESULTS_REBUILD_PLAN, LEARNING_REGISTER and LEARNINGS_INDEX (operative lessons in LESSONS_PROMOTED). Moved: the rank log to `research/data/` (code paths updated), the October 1–6 verification folders to `archive/verification_2026-10/`, and `research/custody/` to `archive/`. Links in live documents were redirected (488 links, 48 path mentions, 41 labels); no live link broke. The prompt test now looks for WORKFLOW, and the dependency map was regenerated. Not done: the external-route files (GITHUB_REFERENCE_PROTOCOL, GOOGLE_DRIVE_EXCHANGE_PROTOCOL, `research/prompts/external_requests/`), which wait on the owner's choice of request route (review §3.6). [Implementation](research/verification/framework_change_2026-11-07-2/IMPLEMENTATION.md).

# Basketball lines include overtime — BK-OT-1, MDS/P v24.1 / CR-2026.11.07-R1, 7 November 2026

Owner instruction: "all basketball games have overtime inclusive lines, so do it accordingly, if this hasnt been included in the rules, then include it now". It was not in the rules: BK-P4 deferred to the operator's endpoint. Now every basketball total, spread, team total and winner line settles on the final score including overtime, unless its own text names regulation or a segment, and the endpoint is `FROZEN_FRAMEWORK_CONVENTION`. Changed: RULES_BASKETBALL (BK-P4, §0.5, §6, §8.1, controls 6 and 13), CORE, CURRENT_RULES, README and the two basketball prompt files ([implementation](research/verification/framework_change_2026-11-07-1/IMPLEMENTATION.md)). Applied: P-616 revision-2 closes U-603 with grades unchanged ([import](research/verification/settlement_import_2026-11-07-2/CANONICAL_IMPORT_REPORT.md)).

# Settlement of the MINI LOGS TO BE SETTLED owner drop — 7 November 2026

Owner request: settle every log in `MINI LOGS TO BE SETTLED/` under the stipulated process, then archive the folder. Prompts 3 and 4, P-2026.10.22-v24.0; no rule, prompt, method, ID or original grade changed. The folder's 14 files were byte-identical to the 2026-10-21 import inputs (all its cards are P-601–P-622). New settlement revisions: P-604 corners graded (13; evidence C), P-606 score repaired (116–98), P-620 result settled (South Africa by an innings and 31 runs). They were appended to Part 9. The folder is archived at `archive/owner_drop_settled_2026-11-07-1/`. [Import report](research/verification/settlement_import_2026-11-07-1/CANONICAL_IMPORT_REPORT.md).

# External-chat game requests per sport — REQ-v2, 22 October 2026

Owner request: a better, sport-specific version of the free-text game request for an external research chat. Added [research/prompts/external_requests/](archive/retired_2026-11-08/external_requests/README.md): eleven paste-ready requests, one per prompt-1 sport file, each with the exact `main` files and sections to read, the tier and reference to compute before research, a value-ranked research table with publication times and verified routes, what to compute, the simulation rule, the SEL v4 selection (probability for every contract, the most-likely four, information list, abstain) and the CARD_DELTA format for intake. Procedure addition only: no statistical rule, prompt version or issued record changed. GAME_REQUEST_TEMPLATE and the prompt index link to it.

# Reference-first cards, adjustment ledger, linted picks, tiers and league lane — MDS/P v24.0 / CR-2026.10.22-R2, 22 October 2026

Owner instruction: implement every improvement in the [framework revamp review](research/verification/review_2026-10-22_framework_revamp/REPORT.md) and push to main. Prompt 8, STATISTICAL + FORMAT + PROCEDURE. Disposition of REV-01 to REV-22 (adopted, partly adopted, deferred and why): [IMPLEMENTATION](research/verification/framework_change_2026-10-22-2/IMPLEMENTATION.md); decisions and before/after: [CHANGE_PROPOSAL](research/verification/framework_change_2026-10-22-2/CHANGE_PROPOSAL.md).

- **REFMODEL-v1 / REFSEL-v1 / TIER-v1 ([REFERENCE_MODEL_PROTOCOL](REFERENCE_MODEL_PROTOCOL.md)):** every card starts from a reference frozen before any probability is typed; the tier (A model release, B team baseline, C league-only or none) and the declared reference come from `research/competition_parameters/REFERENCE_CHOICE.csv`. **TB-2-MD** (additive attack/defence form) replaces TB-1-MD as the points-league reference: NBA 2023-26 Brier 0.2106 against 0.2189 and calibration slope 1.04 against 2.12; soccer keeps the average form.
- **LEDGER-v1 / PICKS-v2 ([ADJUSTMENT_LEDGER_PROTOCOL](ADJUSTMENT_LEDGER_PROTOCOL.md), [EFFECT_TABLES](PARAMETERS.md#part-b-effect_tables)):** p_card is the reference plus logged adjustments sized from the effect tables; a linted `PICKS_V2` block carries a probability for every supplied contract, a most-likely list, an information list (|final − reference| ≥ 0.03) and an abstain flag; the append-only ledger records reference, baseline, line-implied, frozen-model and final probabilities for every row. Adjustments run at half size until the adjustment value λ rests on 40 adjusted rows.
- **MLSCOPE-v3 ([FORECAST_CYCLE_PROTOCOL](REFERENCE_MODEL_PROTOCOL.md#merged-forecast_cycle_protocol), [ML_EXECUTION_PROTOCOL](ML_PIPELINE.md#part-b-ml_execution_protocol)):** `pregame reference` before the card, `pregame run` after it (re-using the executed reference); card, baseline and TB-2-MD rows are frozen on identical contracts. Fast-card rule (FASTCARD-v1) for late requests.
- **SEL-v4 / SCV-v12:** Rank-1 gate, Rank-2 floor and five shadows are replaced, for v24 cards only, by the most-likely list, information list and abstain flag; [SCORING_AND_VALIDATION](SCORING_AND_VALIDATION.md) §12 adds the ledger views (paired Brier against reference, baseline, line-implied, frozen model and benchmark; λ; width coverage 0.85-1.15; calibration by band). Earlier cards keep their original rules and grades.
- **BENCH-v1 ([BENCHMARK_PROTOCOL](BENCHMARK_PROTOCOL.md)):** external comparators (no-vig close, Squiggle, ClubElo, Tennis Abstract Elo) are entered by hand after the verified final, as probabilities, with a firewall that refuses price columns. They are never inputs.
- **WIDTH-1 ([COMPETITION_PARAMETERS](PARAMETERS.md#part-a-competition_parameters)):** width floors from residual SDs for 28 competitions plus 8 family priors; the family prior carries +10%.
- **SIM-v2 ([SIMULATION_PROTOCOL](SIMULATION_PROTOCOL.md), `ml/sim/`):** exact calculation first; simulators for baseball, tennis, hockey, cricket and props, each NOT_VALIDATED until its structural checks pass; none is used for a card yet.
- **GOV-v2 / STATFREEZE-v1 ([CORE](CORE.md), [RESEARCH_CHECKLISTS](RESEARCH_PROTOCOL.md#part-d-research_checklists), [GAME_REQUEST_TEMPLATE](GAME_REQUEST_TEMPLATE.md)):** CORE is the one page a card must read; statistical changes wait for a season boundary or a new lane; 323 verbatim boilerplate paragraphs in 51 documents became one-line pointers (181,978 bytes). Every replaced file is archived byte for byte in [archive/superseded_2026-10-22-2/](archive/superseded_2026-10-22-2/).
- **NBA lane:** two-lineage backfill of 2023-24 to 2025-26 (3,693 finals; `ml backfill-basketball`), release gate (`ml release-gate`), walk-forward study (`ml context-study`), **NBA-CYCLE-1** frozen and `ml league-day freeze|settle` for the daily league lane. Experimental; 0 prospective events.
- **Code (all new modules sit outside the release closure, so NHL-CYCLE-4 / MLB-CYCLE-4 stay valid):** `ml/reference.py`, `ml/picks.py`, `ml/ledger.py`, `ml/benchmarks.py`, `ml/releasegate.py`, `ml/context_study.py`, `ml/league_day.py`, `ml/backfill_basketball.py`, `ml/sim/`; `ml/pregame.py` and `ml/run.py` extended.
- **Prompts:** version P-2026.10.22-v24.0 for all eight prompts and the eleven sport files; prompt 1 gains the reference stage, value-ranked checklists and per-sport reference lines; prompts 3, 4, 6, 7 and 8 gain the ledger, dashboard, data-lane and statistical-freeze steps.

Archived originals: [archive/superseded_2026-10-22-2/](archive/superseded_2026-10-22-2/). No ID, grade, forecast or issued record changed.

# Everything runs here; model shadow after the card — MDS/P v23.0 / CR-2026.10.22-R1, 22 October 2026

Owner instruction: run the game logs in this repository, not in an external chat; run ML/RL as needed; judge models over at least 8 weeks or 50 games; check whether simulation helps; keep researching verifiable internet sources; assign canonical IDs only in the settlement phase. Prompt 8, STATISTICAL + PROCEDURE.

- **ENV-v2:** all eight prompts run as the repository agent with internet research and end with a commit and push ([EXECUTION_ENVIRONMENT_PROTOCOL](WORKFLOW.md#part-a-execution_environment_protocol)). ENV-v1 is retired for new work; its outputs still enter through prompt 4.
- **MLSCOPE-v2:** the analyst card is priced first and read back; then `python -m ml pregame run` freezes the model, league baseline and card p_card on identical contracts, or records NOT_RUN_NO_RELEASE / NOT_RUN_STALE_RELEASE / NOT_RUN_INPUT_REFUSED. Prompt 3 settles shadows (`cycle settle`), prompt 6 evaluates (`pregame status`, `cycle evaluate`, `pregame compare-card`), prompt 8 releases. Floors: 8 settled weeks and 50 settled paired games before any decision; a progress review is due at whichever comes first.
- **MINI-v2:** canonical IDs are assigned only in the settlement phase: prompt 3 runs the prompt-4 import after settling.
- **RELEASE-SCOPE-v1:** releases freeze the forecast cycle's import closure only (`ml/code_identity.py`). NHL-CYCLE-3 / MLB-CYCLE-3 had gone stale; NHL-CYCLE-4 / MLB-CYCLE-4 replace them with identical parameters.
- **Code:** `ml/pregame.py`, `ml/code_identity.py`, `ml/tests/test_pregame.py`; `ml/cycle.py` and `ml/chat.py` use the new digest; prompt-consistency tests rewritten for ENV-v2 / MLSCOPE-v2.
- **Simulation review:** [SIMULATION_REVIEW](research/verification/framework_change_2026-10-22-1/SIMULATION_REVIEW.md). Exact calculation suffices; NFL key numbers, hockey one-goal and baseball one-run margins need structural handling; Monte Carlo only in repository code for path-dependent families.
- **New active mini** [20261022F6K3OJNO](research/active_minis/20261022F6K3OJNO.md) carries the unsettled OKC @ SAS card (original key kept) and the Díaz Acosta v Basilashvili chat draft (G0001, NOT_ISSUED).

Archived originals: [archive/superseded_2026-10-22-1/](archive/superseded_2026-10-22-1/). [Proposal](research/verification/framework_change_2026-10-22-1/CHANGE_PROPOSAL.md) · [Implementation](research/verification/framework_change_2026-10-22-1/IMPLEMENTATION.md). No ID, grade, forecast or issued record changed.

# Combined Log rollover — Part 8 to Part 9, 21 October 2026

Owner-requested prompt 5. Part 8 contains 851,514 pre-closure raw bytes and 22 originals P-601–P-622; explicit request is the trigger because default thresholds were not reached. Append-only closure, empty Part 9 opening, current routing/README updates and preserved queues; highest P-622, next P-623 and reserved P-518–P-522 unchanged. [Receipt](research/verification/combined_rollover_2026-10-21-1/README.md). The separately authorised history-reporting repair and its 500-test verification are included in publication. No card, grade, settlement or model release changes.

# History-reporting integrity repair — 21 October 2026

Owner-requested fix for review point 2. `card-history` now discovers supported import inventories and numbered Combined Log parts instead of stopping at P-600/Part 7. It retains original probability roles, excludes research-only diagnostics from primary scores and calibration, reports cohort-level counts/Brier/baseline coverage and exposes canonical records without contract rows. Receipts include all consumed sources and reject inputs changed during execution. Existing records, the historical rank log, old reports, forecast/scoring policies and model releases remain unchanged. [Proposal](research/verification/history_reporting_2026-10-21-1/CHANGE_PROPOSAL.md) · [implementation and checks](research/verification/history_reporting_2026-10-21-1/IMPLEMENTATION.md).

# Cohort retrospective — 21 October 2026, P-601 to P-622

Prompt 6 (P-2026.10.17-v22.2, MLSCOPE-v1 ML/RL review, LEARN-v1 §§6–8), user-requested and outcome-exposed. New report folder: [retrospective_2026-10-21](research/verification/retrospective_2026-10-21/RETROSPECTIVE_REPORT.md), with DATA_INVENTORY, COHORT_TABLES/ROWS and a card-history run on the committed rank log.

**Results.** ANALYST_PRIMARY_V1 primary 11W/10L/1P, Brier 0.2041 (21 rows); frozen baseline on 8 of 50 rows; `INSUFFICIENT_EVIDENCE` (2 weeks).

**ML/RL steps.**
- First ingest of card outcomes into the learning store (`ingest_seq` 7: 21 events, 0 quarantined; captures outside the repository).
- 22 research-only label candidates in `research/training_candidates/`.
- `primary settle` on one unpaired local HEDGE_MIX_V3 shadow.
- Twelve REVIEW_LOG rows at USER_REQUEST / MINI_SETTLEMENT levels, so the threshold clocks keep counting.

**Findings.** P-606's settlement score should be 116–98, not 117–98. A candidate single source gives P-604 corners as 13. `card-history` and the rank log stop at P-600. `verify-execution` fails on older bundles. The cards' history tables cannot be ingested.

**Register and summaries.** HYPOTHESIS_REGISTER gains dated status lines and RET-17–RET-21 (`PROPOSED_NOT_TESTED`). SCOREBOARD and CURRENT_STATE gain dated summaries.

**Byte custody.** `.gitattributes` gains two `-text` rules (training candidates and this report folder), so the hashed bytes survive Windows clones.

**Unchanged.** No original log, grade, forecast, ID, rule, prompt, model or registry entry.

# Shared sport rules moved into the prompt 1 core — 17 October 2026

## 2026-10-17 — MDS/P v22.2 / CR-2026.10.17-R6

PROCEDURE, owner instruction. The 19 paragraphs that were identical in all eleven prompt-1 sport files now appear once, in the core (`research/prompts/1_GAME_CARD.md`), under **Shared steps for every sport**: before step 1, then steps 1, 3, 4, 5 and 7. Steps 2 and 6 had no shared rules.
- **Sport files** (about 10 KB each, down from 23 KB) keep their step headings, their own instructions, the `Read [COMMON…]` line and their Upcoming game block. Each affected step points to the core's shared rules.
- **Wording.** Every moved paragraph is unchanged apart from link depth and one cross-reference: the analyst method's "use the sport family below" now reads "use the sport file's step-4 distribution family".
- **Size.** An external chat reads core plus one sport file, about 32 KB.
- **Checks.** Owner game blocks are byte-identical (11/11). The consistency test checks that the core holds each shared rule once and that no sport file repeats one. DEPENDENCY_MAP is regenerated.

Requirements, outputs and probabilities are unchanged. Originals are archived in `archive/superseded_2026-10-17-6/`. [Implementation](research/verification/framework_change_2026-10-17-6/IMPLEMENTATION.md).

# Prompt 1 split into a core file and eleven sport files — 17 October 2026

## 2026-10-17 — MDS/P v22.1 / CR-2026.10.17-R5

PROCEDURE, owner instruction. Prompt 1 is now:
- **a core**, `research/prompts/1_GAME_CARD.md` (7 KB): shared rules, no-code, external chat, latest `main`, delivery and the sport-file index;
- **eleven sport files** in `research/prompts/1_sports/` (about 23 KB each): each holds its sport's complete seven-step workflow and its own Upcoming game block.

**What moved and what checks it.**
- Sections and game blocks moved byte-for-byte; 11 of 11 are identical once the relative links are adjusted for the new folder depth.
- An external chat reads the core plus one sport file, about 31 KB instead of 254 KB.
- ENV-v1's reading budget, CURRENT_RULES §1, COMMON, PROMPTS, README, ACTIVE_FILE_INDEX, the prompt index, prompt 8 and the regenerated DEPENDENCY_MAP (one row per sport file) describe the new layout.
- The consistency tests check every sport file for version, links, dependencies, one game block, the identical shared paragraphs and no commands, and check that the core links all eleven.

Requirements, outputs and probabilities are unchanged. Originals are archived in `archive/superseded_2026-10-17-5/`. [Implementation](research/verification/framework_change_2026-10-17-5/IMPLEMENTATION.md).

# Execution environments: prompts 1–3 external chat, prompts 4–8 here (ENV-v1) — 17 October 2026

## 2026-10-17 — MDS/P v22.0 / CR-2026.10.17-R4 / ENV-v1

FORMAT + PROCEDURE, owner instruction: prompts 1, 2 and 3 run in an external chat with internet access and access to the GitHub repository; prompts 4–8 run here. New [EXECUTION_ENVIRONMENT_PROTOCOL](WORKFLOW.md#part-a-execution_environment_protocol):
- **Who runs what.** Prompts 1–3 are EXTERNAL_CHAT: latest `main` pinned by SHA; no code, writes, hashes or local controls. Prompts 4–8 are REPOSITORY_AGENT with LOCAL_WORKING_TREE.
- **Reading.** External chats resolve and read the repository through raw GitHub URLs at the pinned SHA, within a per-prompt reading budget of named sections (one sport workflow, not all eleven). The full control set, about 276,000 tokens for one card, is more than a chat can hold.
- **Prompt 1 delivery.** The new card, intake row and replacement footer, with placement instructions. The full mini comes back too only when it fits without truncation (FULL_MINI or CARD_DELTA; C22 updated). A real 11-card mini was about 80,000 tokens.
- **Prompt 2** returns the new mini.
- **Prompt 3** returns a settlement document that names the frozen mini and its inventory. Its byte count and SHA-256 are PENDING_PROMPT_4; source tables are Markdown.
- **Prompt 4** gains "0. External-chat intake": assemble card deltas, compute bytes and SHA-256, complete FROZEN_SOURCE, join PREDICTION_MINI_SETTLED, run a structural check, save CSV sidecars and report defects.
- **Where it is stated.** CURRENT_RULES §0 authority modes, §1 reading gate and §8 freezing; the COMMON task table; the prompt index receipt gains an Environment line.
- **Tests** require EXTERNAL_CHAT, latest `main` and the protocol in prompts 1–3, forbid local-authority and file-write phrases there, and require prompt 4's intake.
- **Unchanged.** Owner game blocks (11/11), probabilities, selection, scoring, IDs and records. Originals are archived in `archive/superseded_2026-10-17-4/`. [Implementation](research/verification/framework_change_2026-10-17-4/IMPLEMENTATION.md).

# No-code game research; ML/RL moved to prompts 6 and 8 (MLSCOPE-v1) — 17 October 2026

## 2026-10-17 — MDS/P v21.0 / CR-2026.10.17-R3 / MLSCOPE-v1 / NOCODE-v1 / DRIVE-v2

STATISTICAL + PROCEDURE, owner instruction: "ML/RL doesn't seem to be implemented when I want to do research for each individual game log", so it moves to the combined-log retrospective and the framework-improvement prompts.
- **Prompt 1** runs no code in ChatGPT or any other chat: no Python, code interpreter, runtime pack or command. It researches the game and derives every p_card by hand from one coherent distribution: league anchor → shrunk team strength from verified online history → listed adjustments → benchmark width → PROBABILITY_TOOLKIT conversion, with checks against TEAM_BASELINE_P and the same-line BASELINE_P. Results are labelled ANALYST_PRIMARY_V1 / UNCALIBRATED_ANALYST_PRIMARY.
- **Prompt 1 sport workflows.** In each of the eleven, the ML paragraphs (CYCLE-v1 execution, PRIMARY_V3 pricing, LEARN-v1 CSV export and ingest commands, runtime capability receipt, tennis shadow commands) are replaced by the analyst-probability, Markdown learning-record and contract-definition paragraphs. The pre-ML hand-built distribution text for each sport is restored from `archive/superseded_2026-10-15-2/`.
- **Prompts 1 and 2** read the latest `main` branch on GitHub.
- **Prompts 2–5** drop the execution manifest, `primary verify-log`, `primary settle`, `cycle settle`, learning-store ingest and learning-status commands.
- **Prompts 6 and 8.** Prompt 6 gains the ML/RL review (ingest, feedback, shadows, paired comparisons). Prompt 8 owns all workshop changes. Their findings reach cards only as reviewed Markdown changes.
- **Google Drive** is an optional drop box (DRIVE-v2). The DRIVE-v1 mirror, sync receipt and push-to-both requirement are withdrawn.
- **Code.** `ml.execution.verify_log` checks a no-code mini without a manifest (`verify-log --mini` only) and accepts ANALYST_PRIMARY_V1. The prompt-consistency test now requires the no-code paragraphs and fails if prompts 1–3 or 5 instruct running code.
- **Unchanged.** Owner-entered prompt-1 game blocks (11/11), existing issued records, IDs and grades. Originals are archived in `archive/superseded_2026-10-17-3/`. [Implementation](research/verification/framework_change_2026-10-17-3/IMPLEMENTATION.md).

# Google Drive exchange and mirror (DRIVE-v1) — 17 October 2026

## 2026-10-17 — MDS/P v20.2 / CR-2026.10.17-R2 / DRIVE-v1

PROCEDURE, owner instruction. The owner's Google Drive folder `1ChlwkiOvd8c4MTaLC5BvkLniWogrm8Lj` may now be used to upload changes, prompts 1 and 2 may refer to it, and every authorised publication goes to GitHub and then to the Drive mirror. New [GOOGLE_DRIVE_EXCHANGE_PROTOCOL](archive/retired_2026-11-08/GOOGLE_DRIVE_EXCHANGE_PROTOCOL.md):
- **Reading.** GitHub `main` stays authoritative. A Drive mirror copy is used only when `DRIVE_SYNC_RECEIPT.md` lists it as current. An uploaded but uncommitted mini, runtime pack or attempt may be used after identity and custody checks.
- **Uploading.** A session that cannot push writes complete files with an `UPLOAD_MANIFEST.md` to `uploads/<date>/<label>/`. An upload is not a commit, freeze or publication.
- **Importing.** A checkout session imports uploads through the normal gates, then renames the upload folder `__IMPORTED_<sha>`.
- **Publishing.** Every push is followed by mirroring the committed bytes to Drive and rewriting `DRIVE_SYNC_RECEIPT.md`. Files that could not be mirrored are listed, and their stale copies are moved aside.

A DRIVE-v1 paragraph sits beside REF-v1 in CURRENT_RULES §0, CURRENT_STATE, README, PROMPTS, ACTIVE_FILE_INDEX, CONTRIBUTING and COMMON_OPERATING_PROTOCOL; prompts 1 and 2 gain their own header paragraph and a one-clause mode change, and GITHUB_REFERENCE_PROTOCOL steps 5–6 point to Drive. Suite version in every prompt; DEPENDENCY_MAP rows for prompts 1, 2 and COMMON. Owner-entered prompt-1 game blocks are unchanged. No model, scoring, selection, ID, grade or format change. [Implementation](research/verification/framework_change_2026-10-17-2/IMPLEMENTATION.md).

# Browser-chat execution (CHAT-EXEC-v1) — 17 October 2026

## 2026-10-17 — MDS/P v20.1 / CR-2026.10.17-R1 / CHAT-EXEC-v1

PROCEDURE + workshop code, owner prompt 8. A web chat's read-only GitHub connector cannot run `ml`; every recent ChatGPT card recorded `No module named ml`. New `ml/chat.py`: `pack` zips a commit's runtime (code, learning store, releases, store captures) outside the repository with a receipt; `run` builds exact cycle inputs from GAME.csv/LINES.csv and a capture inside a chat sandbox, executes and verifies `ml.workflow`, and returns RESULT.csv plus an upload zip; `accept` re-verifies, extracts only into `research/cycle_attempts/` and `research/chat_captures/`, and freezes shadow rows with the actual or pushed-commit clock. Refusals cover unsupported competitions, families and team names, P-IDs, naive times, non-text captures and missing outcome confirmation. The ml/ digest changed, so NHL-CYCLE-3 / MLB-CYCLE-3 (identical parameters) replace the unused v2 releases; registry entries 13–16. Prompt 1 gains one header paragraph; owner-entered game blocks are preserved and an empty basketball input block replaces the deleted one. End-to-end check: pack → clean folder without git → Python 3.12 / pandas 2.2 run (EXECUTED, PRE_START) → accept (8 ledger rows, PRE_START_VERIFIED, chain intact) in scratch only. No selection, scoring, format, ID or issued-record change; no model qualified. [Implementation](research/verification/framework_change_2026-10-17-1/IMPLEMENTATION.md).

# Combined Log rollover — 17 October 2026

Part 7 closed at 2,078,770 bytes / 51 canonical originals P-550–P-600; Part 8 opened with continuity and queue pointers only. Highest P-600 / next P-601 unchanged; zero IDs consumed. Entire old prefix and unrelated Prompt 1 edit preserved. Live state/status/index updated; earlier dated snapshots, evidence and model/learning artifacts retained. [Rollover receipt](research/verification/combined_rollover_2026-10-17/README.md). No framework version change.

# Full-history retrospective and runtime/baseline tooling — 16 October 2026, P-001 to P-600

## 2026-10-16 — MDS/P v20.0 / CR-R7 / CYCLE-v1

STATISTICAL + PROCEDURE, owner-authorised: connected research/ingest/forecast/settlement cycle, stdlib execution/failure receipts, competition-local contextual final-endpoint models, separate fitted baseball winner class, explicit missing regulation, source-addressed collision repair and unsafe-grade-join exclusion, verified online historical backfill, delayed discounted expert feedback and frozen paired prospective evaluation. No prospective skill or full historical grade-link closure is claimed. All eleven owner-entered Upcoming game blocks and existing issued/canonical records are preserved. [Implementation](research/verification/forecast_cycle_2026-10-16/IMPLEMENTATION.md).

Prompt 6 over every card (user request), then the changes the findings make necessary (P-2026.10.16-v19.2 / MDS-v19.2 / CR-2026.10.16-R6 / LEARN-v1.1, PROCEDURE + workshop code). [Report](research/verification/retrospective_2026-10-16-full/RETROSPECTIVE_REPORT.md) · [Implementation](research/verification/retrospective_2026-10-16-full/IMPLEMENTATION.md).

- **Full history** (599 records; 562 cards with graded counted slots; committed rank log at `b86f89d37`): Rank 1 63.0%, Rank 2 56.5%, Ranks 3–4 55.6%. Rank 1 beats the same card's lower rows (+7.7 points) and is mildly overconfident (−4.6 points; slope 0.82). A chronological calibration study selected IDENTITY (NO_CHANGE). Frozen baselines exist on 4 events only, and no model ever priced a card. 21 ID collisions were found, and headlines are robust to excluding them.
- **New tools:** `python -m ml capability` (runtime receipt), `python -m ml baseline` (standalone BASELINE_LEAGUE_V1, tested equal to V3's league expert), `python -m ml prospective rows` (V3 and tennis bundles into the shadow ledger) and `python -m ml card-history` (reproducible prompt-6 tables).
- **Prompts:** prompt 1 adds one identical runtime/baseline/contract-definition paragraph to all eleven workflows (Upcoming blocks byte-identical) and a tennis shadow step; prompt 6 uses the history tool.
- **Records:** REVIEW_LOG gains 12 rows (ALL `DATA_REPAIR_REQUIRED`, tennis `PROSPECTIVE_SHADOW`, other model sports `INSUFFICIENT_EVIDENCE`); HYPOTHESIS_REGISTER gains RET-14 to RET-16.
- **Tests:** 395 pass.
- **Unchanged:** V3, selection, scoring, formats, IDs and grades.
- **Excluded:** another session's uncommitted rank-log refresh was neither used nor staged.
- **Correction:** the earlier cohort review's review-log `recorded_at` values (20:45) post-date their commit (20:35:59); this is disclosed in the implementation record, and the append-only rows are not rewritten.

# Cohort retrospective — 16 October 2026, P-577 to P-600

Prompt 6 (P-2026.10.16-v19.1, LEARN-v1 §§6–8), user-requested, outcome-exposed. New report folder [retrospective_2026-10-16](research/verification/retrospective_2026-10-16/RETROSPECTIVE_REPORT.md) with DATA_INVENTORY and COHORT_TABLES. Counted cohorts kept separate: C1+C2 primary 10W/2L against 10.53 expected; C3 SUPPLIED_FIRST_V1 5W/5L against 5.72; frozen baseline +0.0107 on 4 events (`INSUFFICIENT_EVIDENCE`); legacy analyst diagnostics MSE 0.2861 with an extra-time cluster flagged for field-owner re-verification. V3 executed on 0 of 24 cards (7 documented `No module named ml`); the learning store is empty. Eight review dispositions appended to REVIEW_LOG; HYPOTHESIS_REGISTER gains dated status lines and RET-08–RET-13 (`PROPOSED_NOT_TESTED`); scoreboard and CURRENT_STATE gain dated summaries. No original log, grade, forecast, ID, rule, prompt, model or registry entry changed.

# Framework change — 16 October 2026, learning pipeline from the external improvement review

MDS/P v19.1 / CR-2026.10.16-R5 / LEARN-v1. PROCEDURE + workshop code. The owner asked to implement the necessary and better parts of the external review of `ba4fefaee`; its code claims were verified first. [LEARNING_PIPELINE_PROTOCOL](ML_PIPELINE.md#part-c-learning_pipeline_protocol) adds four auditable layers: research data, models, online selection and prospective evidence.

- Prompt 1 writes a structured RESEARCH_EXPORT (prior-game rows per source, target, dated availability, team statistics). The paragraph is identical in all eleven workflows, and every owner-entered Upcoming block is byte-identical.
- Prompt 4 ingests the export into an append-only, deduplicated, point-in-time `research/learning_store/` (five researches of one match = one event; conflicts quarantined; reviewed corrections are revisions).
- Point-in-time FEAT-v1 features feed immutable, byte-reproducible training releases that link research-only candidates.
- New studies: the BKB-FEATURE-RIDGE-C1 basketball challenger and its window/tail ablation against the exact V3 experts; a V3-equivalent backtest; Hedge learning-rate, forgetting, ESS-floor and context studies with regime alerts; and chronological calibration with coherent grid raking.
- New governance: a hash-chained prospective shadow ledger with paired, power-aware evaluation and dispositions; learning counters with interim (~100) and comprehensive (~300) review triggers plus per-sport and per-competition clocks (prompts 3/6); promotion gates (prompt 8); a hash-chained model registry seeded from Git history; and a prompt dependency map with consistency tests.

PRIMARY_HEDGE_MIX_V3, selection, scoring and formats are unchanged, as are highest P-600 / next P-601 and every issued record. Nothing has been run on real data or promoted. CI and branch protection remain owner decisions. [Proposal and dispositions](research/verification/framework_change_2026-10-16-6/CHANGE_PROPOSAL.md) · [Implementation](research/verification/framework_change_2026-10-16-6/IMPLEMENTATION.md) · [Verification](research/verification/framework_change_2026-10-16-6/VERIFICATION.md).

# Framework change — 16 October 2026, local mini keys and per-game document delivery

MDS/P v19.0 / CR-2026.10.16-R4 / MINI-v1 / RETAIN-v2. FORMAT + PROCEDURE: prompts 1–3 use stable local event keys; only prompt 4 assigns new canonical P-IDs through a source-preserving mapping. Every prompt-1 request appends/reuses the local card, reads back and returns the complete updated cumulative mini .md. New mini-log-10 / mini-settlement-10 with C22/S18. All eleven populated Upcoming blocks and earlier issued records are preserved. The execution verifier accepts new local keys, retains legacy8/9 P-card support and rejects malformed/nested/orphan markers. Numerical model/scoring/selection rules and highest P-600 / next P-601 are unchanged. No forecast or historical model output is regenerated.

[Implementation](research/verification/framework_change_2026-10-16-5/IMPLEMENTATION.md) · [Verification](research/verification/framework_change_2026-10-16-5/VERIFICATION.md) · [Local identity/delivery protocol](WORKFLOW.md#part-b-mini_log_identity_protocol).

# Changelog

## 2026-10-16 — persistent all-field sourcing and settlement source reuse (v18.0 / CR-R3)

FORMAT + PROCEDURE. EXH-v1 requires alternative-source pursuit for every missing research/log/settlement field, independent second-source verification, field-level attempts/closure and truthful INFORMATION_INCOMPLETE when a real gap survives. Single-authoritative-source early stops are superseded; process exhaustion never closes a fact. New mini-settlement-9 adds a visible Source discovery, corroboration and reuse register, three CSVs and S17. Mini-log-9, scoring11, selection3 and numerical policies unchanged.

All sport rules and eight prompts are aligned; eleven populated prompt1 input blocks remain exact. RESEARCH_SOURCE_REGISTER seeds eleven previously opened, preserved observations, not re-fetched/certified here. Coverage, failed routes, unknown lineage, fresh checks and shared-write boundaries remain explicit. No legacy card/settlement/report/ID/grade is retrofitted or resolved. [Implementation](research/verification/framework_change_2026-10-16-4/IMPLEMENTATION.md).


## 2026-10-16 — complete P-590-P-600 legacy settlement import and prompt alignment

Four new canonical originals P-597-P-600, seven exact existing skips, one P-590 source addendum, eleven revision-1 sporting reviews; highest P-600 / next P-601. Full1925672-byte prior Part7 prefix and all original cores preserved. Source cohort23W/21L/2 unknown-definition rows remains conditional sporting diagnostics, no operator or primary-model certification. All37 analyst diagnostic calculations checked without model promotion; old queues/timing/source gaps retained. P-596 existing canonical retention core captured separately, never the missing earlier full draft. Full report: [import](research/verification/mini_import_P-590_P-600_2026-10-16-1/CANONICAL_IMPORT_REPORT.md).

EDITORIAL clarification of existing v17.1 rules: all eleven sport/general first-Read instruction bodies repeat mandatory online L5/L10/L15/L20 and confirmed-player requirements; every actual owner-entered Upcoming block remains byte-identical. Legacy settlement/import keeps original rule versions and truthful evidence gaps. Filled current game inputs are explicitly included in this owner's authorized prompt publication; unrelated local work excluded. No numerical/scoring/selection/format or method version change. Base prompt/control copies: archive/prompt_alignment_2026-10-16_P590_P600.


## 2026-10-16 — mandatory online history and confirmed players (v17.1 / CR-R2)

PROCEDURE + DATA RETIREMENT. Owner requested deletion of the results store believed corrupted. Retired it and store-derived profiles; replaced store-first/fallback directions across all sports and eleven game workflows with online L5/L10/L15/L20 research, true n, source/known-at evidence and comparison where needed. AVAIL-v3 strengthens existing exact-game player confirmation. Fresh reviewed web primary inputs need no store; optional workshop discovery tolerates an absent reviewed-history root. No numeric selection/scoring/format, ID/grade or issued-original changes. See research/verification/framework_change_2026-10-16-3/IMPLEMENTATION.md and RESULTS_REBUILD_PLAN.md. No rebuild/model regeneration or predictive qualification claimed.

## 2026-10-16 - Retain research P-IDs without an ML model and preserve future learning labels

Owner requires researched events to be recorded/canonically retained regardless of model/runtime/adapter/baseline/calibration/receipt availability. [RETAIN-v1](RESEARCH_PROTOCOL.md#part-c-research_retention_protocol) supersedes EXEC-v1 issuance blocking. FORMAT + PROCEDURE: MDS-v17 / CR-2026.10.16-R1 / P-v17 / SCV-v11; mini-log-9 / mini-settlement-8. C21 and verify-log accept honest research-only no-run dispositions; model probability/feedback still requires actual frozen predictions. Source-reviewed terminal labels can be retained by ml.research_learning for future training admission without any existing model; no automatic calibration or fake Hedge reward. All standalone sport/lifecycle instructions aligned. [Implementation](research/verification/framework_change_2026-10-16-1/IMPLEMENTATION.md).

## 2026-10-15 - Require GitHub main fallback for incomplete local access

PROCEDURE: MDS-v16.1 / CR-R8 / P-v16.1. Standing reference https://github.com/danisgreat/Sports-Research/tree/main. [REF-v1](archive/retired_2026-11-08/GITHUB_REFERENCE_PROTOCOL.md) requires actual required-file recovery whenever local repository files are absent, unreadable, truncated or incomplete, with exact commit/path/read-time/fallback evidence in the existing reading receipt. All eleven standalone game workflows, all eight task prompts and core/ML/source/contribution instructions aligned. Preserve pinned authority and local differences; unpublished minis are never reconstructed from a different remote original. Both-route failure blocks only dependent work; reading a page never claims ML execution. No numerical algorithm, scoring/selection, mini format, issued card, ID or grade change. [Implementation](research/verification/framework_change_2026-10-15-8/IMPLEMENTATION.md).

## 2026-10-15 - Enforce actual ML execution and feedback across game/mini logs

FORMAT + PROCEDURE: MDS-v16.0 / CR-R7 / P-v16.0 / PRIMARY-v3.2; mini-log-8 / mini-settlement-7. [EXEC-v1](ML_PIPELINE.md#part-b-ml_execution_protocol) makes actual event-specific execution and a hash-bound manifest mandatory, with no pre-existing league baseline/profile/calibration exemption. Added `primary execute`, `verify-execution` and `verify-log`: retain actual successes/failures, verify every new mini card and feedback disposition. Fit comparator from exact reviewed history where supported; no borrowed parameters or fabricated probabilities. All eleven sport workflows and lifecycle prompts aligned. Primary V3 algorithms/selection/scoring unchanged; no unsupported adapter, calibrated performance or control-RL claim. Historical originals/IDs/grades preserved. [Audit/implementation](research/verification/framework_change_2026-10-15-7/IMPLEMENTATION.md).

## 2026-10-15 - Mandatory complete research despite model or administrative blockers

Owner requires the analysis, procedures and research to finish regardless of calibration or other issues. FORMAT + PROCEDURE: MDS-v15.2 / CR-R6 / P-v15.0; PRIMARY control v3.1 clarifies execution/fallback, numerical policy PRIMARY_HEDGE_MIX_V3 unchanged. [Research completion protocol](RESEARCH_PROTOCOL.md#part-a-research_completion_protocol) requires the complete seven-step sport workflow, A1-A9, source escalation, L5/L10/L15/L20, supported calculations and every supplied contract assessment. Calibration is disclosed, not an experimental-runtime prerequisite. Missing/failed/unsupported ML requires supported automatic analyst comparisons in a separate NOT_PRIMARY lane, then substantive qualitative analysis where numbers cannot be supported. A mandatory A9 matrix distinguishes research completion, numerical availability and issuance; an intake-only or NO_FORECAST-only supplement fails completion. Existing minis route continuation; write/lease/ID blockers require a full no-ID draft rather than abandonment. All eleven sport/Upcoming sections retained. No runtime code, primary selection/scoring formula, old card/grade/ID, archive data or qualification changes. [Implementation](research/verification/framework_change_2026-10-15-6/IMPLEMENTATION.md), [verification](research/verification/framework_change_2026-10-15-6/VERIFICATION_REPORT.md).

## 2026-10-15 — Prefer verified internet recovery for missing or faulty history

Owner requests online historical research as first recovery when Previous Sports Results is absent, incomplete or incorrect, across all sports/leagues/competitions. PROCEDURE: MDS-v15.1 / CR-R5 / P-v14.1; SCV-v10, primary V3 and scoring/selection/mini formats unchanged. [Historical source protocol](HISTORICAL_SOURCE_PROTOCOL.md): all eleven sport workflows directly require source discovery, field reconciliation, known-at/custody and honest usable coverage before data-missing issuance. Fresh reviewed web history can enter current ML/form inputs without waiting for shared archive repair; explicit evidence-backed competition-source routing supports missing/defective archive config. No old DATA_HOLD artifact, unsupported model or predictive qualification is promoted. [Implementation](research/verification/framework_change_2026-10-15-5/IMPLEMENTATION.md).

## 2026-10-15 — Primary mixture integrity review

Owner authorises review, verified bug fixes and main publication of the other session's changes. STATISTICAL source-policy + PROCEDURE: MDS-v15 / CR-R4 / SCV-v10 / P-v14; PRIMARY_HEDGE_MIX_V3. Corrects warm known-at leakage, duplicate history/feedback weight, parameter admission, retained learning ledgers, nonfinite validation and replay failure/pooling integrity. All eleven sport/Upcoming workflows retained and direct prompt wording aligned. Prior replay remains immutable proxy evidence; no new predictive advantage or RL-agent qualification is claimed. [Review](research/verification/framework_change_2026-10-15-4/REVIEW.md).

## 2026-10-15 - Primary mixture replaces Exp3; the evidence horizon is the game-log scheduled start

**Owner instructions:** "continue the implementation after checking the other session's most recent implementation to see if your implementation is better and more accurate"; "there shouldn't be any cutoff, the cutoff can be whatever time is the expected game start in the game log, gather sources of information like lineups, confirmed starters, bench, other news, etc, up until then". STATISTICAL + PROCEDURE: PRIMARY-2026.10.15-v2 / MDS-2026.10.15-v14.0 / CR-2026.10.15-R3 / TIMING-2026.10.15-v2; SCV-2026.10.15-v9, SEL-2026.10.12-v3, P-2026.10.15-v13.0 and record formats unchanged. [Implementation](research/verification/framework_change_2026-10-15-3/IMPLEMENTATION.md), [verification](research/verification/framework_change_2026-10-15-3/VERIFICATION_REPORT.md), [replay](research/model_shadow/PRIMARY_POLICY_REPLAY/RESULTS.md).

PRIMARY_EXP3_V1 drew one expert at random each game. PRIMARY_HEDGE_MIX_V2 publishes the exponentially weighted mixture of all three expert score grids, with weights learned from every expert's losses on common questions: a 30-game-week warm start plus settled bundles. On the runtime's own experts over 41,752 historical games in 28 competitions, the mixture's home-win Brier was 0.0081 lower than Exp3's [0.0074, 0.0087], below zero in 23 competitions and above in none (HISTORICAL_DEVELOPMENT, not prospective skill). No V1 bundle had been issued. Requests now carry `scheduled_start` from the game log instead of a `cutoff`. The horizon is the earliest of scheduled start, declared issue and verified actual start; the receipt records which. A `cutoff` column is refused. Rules, method, timing, templates C11/C19, selection, verification, state, register and the prompt companion are aligned. Prompt files are unchanged; their "bandit" and "Requested cutoff" wording is read through the companion amendment. No issued card, ID, grade, archive row or qualification status changes.

## 2026-10-15 - Primary ML and sporting RL integration

Owner explicitly authorises ML/RL in primary game predictions and main publication. STATISTICAL + PROCEDURE: MDS-2026.10.15-v13.0 / CR-2026.10.15-R2 / SCV-2026.10.15-v9 / P-2026.10.15-v13.0; selection thresholds, mini formats, issued IDs/grades and completion-based research timing unchanged. [Primary protocol](ML_PIPELINE.md#part-a-primary_prediction_protocol), [implementation](research/verification/framework_change_2026-10-15-2/IMPLEMENTATION.md).

Actual per-event fitting, coherent contract pricing, sports-only contextual Exp3 expert selection, immutable bundles and delayed settled sporting feedback replace the blanket primary-model exclusion. Old DATA_HOLD artifacts are not promoted. All eleven sport/upcoming workflows retained; unsupported endpoints/data/model failures retain NO_FORECAST. Source custody and actual proof remain distinct. No gambling/staking signal enters primary learning. Existing local cross-sport integrity fixes were brought to main; cricket writer's missing admission/hold references corrected and historical numerical passes kept on DATA_HOLD. Tests/demonstration receipts establish specified mechanics only, not predictive improvement.

## 2026-10-15 - Completion-based research, with truthful input and issue timing

**User-authorised instruction:** remove fixed manual research/freeze lead times, complete the research even after a game starts, preserve each sport/upcoming-game section, and publish main. STATISTICAL/measurement-policy + PROCEDURE: MDS-2026.10.15-v12.0, CR-2026.10.15-R1, SCV-2026.10.15-v8, P-2026.10.15-v12.0; selection SEL-2026.10.12-v3 and mini-log-7/mini-settlement-6/canonical-md-1 unchanged.

[Timing protocol](RESEARCH_PROTOCOL.md#part-e-timing_research_protocol), [implementation](research/verification/framework_change_2026-10-15-1/IMPLEMENTATION.md), [verification](research/verification/framework_change_2026-10-15-1/VERIFICATION_REPORT.md). No fixed countdown forces incomplete research or issuance. Independently proven pre-start inputs without live/final outcome exposure may be CLEAN_PRE_START_INPUTS even when research/issue finishes after actual start; actual POST_START_ISSUE stays explicit and separately scored. A near-start or delayed pre-start issue is PREGAME with valid not-started evidence, no minimum lead. Post-start issue is not described as a forecast released before start. This truth-preserving adaptation fulfils continued research without fabricating timing/prospective certification. Freeze at completed issuance, immutable originals, model independence and source/candidate/baseline chronology remain.

All eleven sport/general sections and their Upcoming game blocks retained. Rules, common protocol, all eight prompt versions, templates, scoring, verification, source-availability protocol and navigation aligned; original RET-05 retained with a dated amendment removing its buffered monitoring target. No existing forecast/grade/ID/archive/model parameter or qualified-status change. Local filled cricket inputs in Prompt1 preserved outside the publication diff. Effects on predictive scores remain untested.

## 2026-10-14 — ML/RL integrity review and full prompt release

**User-authorised scope:** review actual research implementation, optimise all eight prompts while preserving separate sport/upcoming-game sections, and publish all reviewed pending changes to main. PROCEDURE + integrity repairs; CR-2026.10.14-R3, P-2026.10.14-v11.3. Method, selection, scoring and record formats are unchanged.

[Review](research/verification/framework_change_2026-10-14-5/ML_WORKSHOP_REVIEW.md) · [implementation](research/verification/framework_change_2026-10-14-5/IMPLEMENTATION.md) · [verification](research/verification/framework_change_2026-10-14-5/VERIFICATION_REPORT.md). Prompt 1 has eleven complete sport/general workflows and eleven Upcoming game blocks, including separate rugby league and rugby union. Prompts 2–8 and the common protocol strengthen authority, source admission, independent manual forecasts, custody, settlement, evidence lanes and actual publication verification.

Repairs cover literal-certainty log loss, real committed-receipt readback, all-start package reveal, freeze/input identities, incomplete/duplicate finals, actual behaviour probabilities, date-batched closing feedback, feasible warm-up coverage, strong-label claims and stable-source completion receipts. Sixty executed workshop tests pass. Card calibration and the corrected paper decision replay were actually rerun; the latter does not establish RL gains. Twenty-nine historical model artifacts retain their generating source/receipts; one interrupted model stays incomplete. Four numerical passes remain DATA_HOLD. No model is a card input or promoted. The source snapshot and previous documents/reports are preserved; canonical and raw archive bytes remain unchanged. Publication includes the earlier availability/workshop amendments and the inactive supplied-first proposal, without changing P4 authority.

## 2026-10-14 — Comprehensive starters, bench and absence research

**User-authorised scope:** strengthen lineup/availability sources and game-card research for every sport, especially obscure competitions. Class: PROCEDURE plus source maintenance. **Control CR-2026.10.14-R2; prompts P-2026.10.14-v11.2.** Method, selection, scoring and mini formats unchanged.

[Availability protocol](ROSTER_AVAILABILITY_PROTOCOL.md) requires both sides' exact starting-role/selection, bench or replacements, medical/absence and eligibility checks, original club/competition releases, local-language discovery when needed, and a final late-change recheck. SOURCES §3.11 links current-season navigation and a cross-sport route matrix; all ten prompt-1 blocks and eleven sport-rule references apply it. Existing Evidence receipt/A3/A8/C20 record the work. An incomplete search fails the process audit; genuinely unavailable information retains its true status and supported scenario/qualitative disposition.

[Implementation and prediction review](research/verification/framework_change_2026-10-14-4/IMPLEMENTATION.md) · [fixtures](research/verification/framework_change_2026-10-14-4/FIXTURES.md) · [verification](research/verification/framework_change_2026-10-14-4/VERIFICATION_REPORT.md). Pre-edit working originals, including previous workshop amendments, are archived byte-for-byte. No model work, datasets, issued records, hypotheses, grades or IDs changed. Predictive benefit is untested; confirmation cannot be guaranteed when a competition has not published selections. This update is local and unpublished.

## 2026-10-14 — Archive ten historical root documents

**User-authorised scope:** archive exactly the ten root files classified ARCHIVE in the review and publish the change. Class: EDITORIAL (organisation/navigation only); all method, control, scoring, selection and prompt versions unchanged.

The ten originals are preserved in [archive/root_documents_2026-10-14/](archive/root_documents_2026-10-14/README.md), with working-byte and prior committed-blob identities recorded. Current navigation links now point to that archive. [Historical path recovery](HISTORICAL_LINK_INDEX.md#root-document-archive-2026-10-14) and a separate [original-link context map](archive/root_documents_2026-10-14/LINK_RECOVERY.md) keep frozen citations recoverable without rewriting old reports or archived originals. Before-edit navigation copies are retained in `archive/root_documents_2026-10-14/navigation_before/`.

The four MOVE recommendations and RULES_NHL consolidation remain outside this change. The untracked supplied-first extended prompt is preserved and not included in this publication. Forecasts, canonical logs/status, scoreboard, raw datasets, original research records, hypotheses and their acceptance criteria are unchanged; HYPOTHESIS_REGISTER receives only its retrospective-reference link update.

[Implementation and verification receipt](research/verification/root_document_archive_2026-10-14/ARCHIVE_RECEIPT.md).

## 2026-10-14 — Framework change 2026-10-14-1: basketball archive quarantine and observed-only rebuild (re-applies audit R01–R07, R26–R27)

[Implementation](research/verification/framework_change_2026-10-14-1/IMPLEMENTATION.md) · [receipt](research/verification/framework_change_2026-10-14-1/DATA_REBUILD_RECEIPT.md) · [verification](research/verification/framework_change_2026-10-14-1/VERIFICATION_REPORT.md). Class: data repair (archive) and source documentation. No rule, prompt, template, log, card, grade, P-ID, profile or threshold changed.

- **Why:** commit `e73c9c24e` (same day) staged the whole working tree and published what framework change 2026-10-12-1 had contained:
  - 63 Python files, 4 SQLite databases, 32 JSON files and an HTML capture (R07);
  - five basketball archives built with defaults (R01/R02) and a duplicate `Basketball/G League/` folder (R06);
  - an unscoped "verified" SOURCES §3.33 (R04);
  - unsourced reports and roster/venue prose.
- **Quarantine:** all of it moved byte-for-byte to `Sports Research LOCAL_QUARANTINE_2026-10-14` outside the repository (2,089 files, `cmp` 0 mismatches). The modified basketball files and SOURCES.md were restored to `65f780cef`.
- **Rebuild:** KBL (8,285 games), B League top division (6,350), Liga ACB (15,881), EuroCup (4,851) and NBA G League (10,947), each from the league's own record, using observed fields only. Placeholder values found in the sources are blanked with flags. Each folder has a `DATA_PROVENANCE.md`.
- **Docs:** SOURCES §3.33 (scoped); ACTIVE_FILE_INDEX §2 (40 populated folders, 522,048 rows); ARCHIVE_USE_GUIDE §8. Originals archived in `archive/superseded_2026-10-14/`.
- **Open:**
  - Removing `e73c9c24e`'s files from Git history needs a force-push (owner decision).
  - Not rebuilt: B League before 2016-17, EuroCup before 2002-03, NBA G League 2001-04.

## 2026-10-12 — Framework change 2026-10-12-1, phase D: claims, designs and data readiness (audit R24–R25, R28–R32); rules edit CR-R2

Same change folder ([implementation map](research/verification/framework_change_2026-10-12-1/IMPLEMENTATION.md), [verification](research/verification/framework_change_2026-10-12-1/VERIFICATION_REPORT.md)). Classes: data repair (archive), source documentation, and a user-made PROCEDURE edit to the rules.

**Versions:** CR-2026.10.12-R2 (was R1). MDS, SCV, SEL, HYP, template formats and prompts unchanged. LEAGUE_PROFILES stays LP-2026.10.12-v3 with additive notes only.

**Rules edit (user, PROCEDURE).** CURRENT_RULES §5 no longer has the LATE_START monitoring-band paragraph. The freeze step no longer says "no later than 5 minutes before the start".
- **Before:** record the scheduled lead time at issue. Within five minutes of the start was the LATE_START band. The freeze fell no later than T−5.
- **After:** freeze at the official lineup check. Issuing with lineup scenarios (`LINEUP_UNCONFIRMED`) if the lineup is unpublished at T−5 is unchanged.
- **Not yet aligned:** prompt 1 (its per-sport §2), the card template's "Scheduled lead / band" field and SCORING cohort text still use the T−5 / LATE_START terms. The user's local edit to prompt 1 (first sport section only) is not in this commit. The R1 text is archived at `archive/superseded_2026-10-12/CURRENT_RULES_v11.0_CR-R1.md`.

**Already shipped, now recorded:** R24 (skill wording), R25 (two-stage acceptance designs) and R28 (known-at rule) went out in `93b4b52e6`; the implementation map is corrected.

**Data repairs (no card, grade, P-ID or frozen profile row changed):**
- **NBL 2025 (R30):** 179 dates and weekdays filled. 14 post-season rows retyped from their printed round, so `Regular Season` is 165 games, 33 per team. The 2026-27 snapshot's denominator was checked against ESPN.
- **KBO 2025 (R31):** innings and extras for all 779 completed games checked against KBO's own scoreboard service. Two values from a first MyKBO pass were wrong and are reverted. Five opening-day games were typed Exhibition, and the Wild Card and Semi-Playoff labels were swapped; both are fixed. Measured 2025: extras 8.2% (59/720), ties 3.1%.
- **NPB 2025 (R31):** all 878 completed games read from npb.jp box scores; 109 innings values repaired (every row had read 9 / No). Two Climax Series games typed Regular Season are relabelled. Measured 2025: extras 11.8% (101/858), ties 2.7%.
- KBO/NPB 2000–2024 innings are still placeholders; the window extras share stays `NOT_ESTIMABLE`.

**Documentation:**
- [LINEAGE_MATRIX](research/verification/framework_change_2026-10-12-1/LINEAGE_MATRIX.md) for 12 leagues (R29, one-machine probes), with the new KBO and NPB owner routes.
- LEAGUE_PROFILES freshness table and Czech Extraliga row (R32; recomputed and matched).
- ARCHIVE_USE_GUIDE §8 rows, ACTIVE_FILE_INDEX notes.
- Status-register queue recheck: the P-577 and P-578 capture due times have now passed too; nothing was settled.

**Not published:** an uncommitted NBA G League build (`research/src/` code, JSON caches, three copies per season, SOURCES §3.33 claiming verified data) carries the R01/R02 default fingerprint (2010: every game 19:00, attendance 2,500). It is left unstaged for its owner.

## 2026-10-12 — Framework change 2026-10-12-1, phases B and C: v11 rules, prompts and formats (audit R08–R23, R26–R27, R33–R38; prediction items PR-01–PR-10)

Same instruction and change folder as phase A ([implementation map](research/verification/framework_change_2026-10-12-1/IMPLEMENTATION.md), [fixtures F01–F32](research/verification/framework_change_2026-10-12-1/FIXTURES.md)). Classes: process repair, format definition, scoring definition, and a user-authorised selection change (mixture pricing) with registered experiments.

**Versions:** MDS-2026.10.12-v11.0 · CR-2026.10.12-R1 · SCV-2026.10.12-v7 · SEL-2026.10.12-v3 · HYP-2026.10.12-v3 · mini-log-7 / mini-settlement-6 · prompts P-2026.10.12-v11.0 (revision class FORMAT + PROCEDURE).

**Prediction:**
- Every card reads L5/L10/L15/L20, season and league form, counted once. The centre may move only by the equal-weight L20/season rate shrunk with the toolkit k; the four-window recency blend is printed as a registered comparison (FC11-FORM-v1).
- Cards price from the declared low/base/high mixture whenever an input is labelled uncertain, with `p_base` and `SHADOW_BASE_ONLY` kept (FC11-MIX-v1).
- Two-step issue window (research by T−60, freeze after the lineup check).
- Line distance and z on every ranked row; baseline coverage with enumerated reasons.
- New shadow `SHADOW_RANK_DELTA` (FC11-DELTA-v1); bias-correction design FC11-BIAS-v1.
- The 2026-09 recency study was restored byte-exact to `archive/historical_restored/`.

**Corrections:**
- Prompt-1 source sections (R08).
- One authority mode per run (R09).
- Status-register wording (R10).
- Retired q-ranking, anchoring, ledger shares and the chase "cap" marked non-operative in the toolkit and all sport files (R11).
- Tennis games-handicap bound replaced (R12).
- Contract-specific tie and moneyline treatment (R13).
- Precision rule at the gate, with key-number mass applied through the normalised distribution (R14).
- SUSPECTED_DEFAULT and endpoint-specific reconciliation in prompt 7 (R26, R27).

**Lifecycle and custody:**
- Writer lease (R15) and FROZEN_SOURCE receipt (R16).
- Settlement revision chains (R17).
- Pre-mutation rechecks (R18) and marker checks (R19).
- Four named byte identities (R20). Also a finding: the byte-exact attribute rules exist only in the local `.git/info/attributes`. That is an owner decision.
- Calibrated rollover trigger (R21).
- Request intake (R22).
- Evidence-stratified scores (R23).
- Executable queue fields; the current P-577 to P-579 queue was given actors and due times, and P-579's missed capture time is recorded (R38).

**Maintenance:**
- Revision classes; this entry also clarifies the 2026-10-12 "generalise the operator prompts" entry below (R34). It was described as wording only, but it added an archive-validation step and competition-resolution behaviour, so under the new classes it was a PROCEDURE change. Its text is unchanged.
- Fixtures (R35).
- Recovery map for 38 missing link targets plus the status register's historical links; live links repointed (R36).
- New [ACTIVE_FILE_INDEX.md](ACTIVE_FILE_INDEX.md) (R37).
- **NEW-01, a scan of every archive folder:** 4 byte-identical alias pairs already on main, now marked with `ALIAS_OF_CANONICAL.md`, with no rows deleted; `SUSPECTED_DEFAULT` start times and attendance zeros noted in ARCHIVE_USE_GUIDE §8.

**Examples:** the new mini-log-7 pair passes the byte-prefix check (11,052-byte active file as a prefix of the 16,534-byte settled file). The v10 pair moved unchanged to `legacy_mini_log_6/`.

**Not changed:** any Combined Log byte, issued card, grade, P-ID (next P-580), dated report, profile row, or the gate, floor and ceiling numbers. Originals: [archive/superseded_2026-10-12/](archive/superseded_2026-10-12/ARCHIVE_NOTE.md). **Not claimed:** any predictive improvement. Every experiment has 0 events.

## 2026-10-12 — Framework change 2026-10-12-1, phase A: quarantine fabricated archive builds and rebuild the Czech and English top flights from observed fields (audit R01–R07)

User instruction: "implement all of the recommendations in order, carefully and methodically" (the 38 items of `AUDIT_RECOMMENDATIONS_2026-10-12.txt` and the 10 prediction recommendations). [Change proposal](research/verification/framework_change_2026-10-12-1/CHANGE_PROPOSAL.md), [implementation map](research/verification/framework_change_2026-10-12-1/IMPLEMENTATION.md), [data rebuild receipt](research/verification/framework_change_2026-10-12-1/DATA_REBUILD_RECEIPT.md). Class: data repair + integrity process repair.

**Containment.** An unpublished local build (02:05–02:34 AEDT today) had filled 102 yearly CSVs with invented values:
- **Czech hockey:** dates defaulted to 15 September; fixed start times, attendances and referee labels; balanced period scores.
- **English football:** half-time = full-time ÷ 2; fixed kick-offs and attendances; approximate matchweeks; a hand-typed Community Shield table whose 2025 row was false.

It also wrote unpublished SOURCES §3.34/§3.35 calling the rows verified. Everything is preserved outside the repository, in `Sports Research LOCAL_QUARANTINE_2026-10-12/` (README inside). The 320 local-only files are moved there, not deleted: code, HTML and odds-bearing caches, and duplicate alias trees. SOURCES and four generated roster/venue documents were restored to base.

**Rebuilt.**
- `Previous Sports Results/Ice Hockey/Czech Extraliga/1975…2025`: 18,752 games from hockeyarchives.info. Dates only where printed (16,909); 1,843 undated play-off games carry the round's printed date list; 145 rows flagged; 8/8 external sample.
- `Previous Sports Results/Soccer/Premier League/1975…2025`: 20,740 games from england.csv and football-data. 11,943 of 11,944 two-compiler agreement; 9/9 ESPN sample; no Community Shield; odds never read.
- Each folder has a `DATA_PROVENANCE.md` with a per-field matrix, schema migration, IDs, defects and use rules.
- New SOURCES §3.31/§3.32 with scoped claims; ARCHIVE_USE_GUIDE §1/§8 notes and a new §9 (archive integrity rules); a CONTRIBUTING rule that helpers and raw captures stay outside the repository; a note in the archive README.

**Not changed:** any Combined Log, issued card, grade, P-ID (next P-580), profile, rule threshold or version (versions change in later phases of this change). Originals of edited documents: [archive/superseded_2026-10-12/](archive/superseded_2026-10-12/ARCHIVE_NOTE.md).

**Not claimed:** the archive is not certified. The samples verify only the sampled games. No predictive effect is claimed.

## 2026-10-12 — Restructure prompt 1 with dedicated sections 1–7 per sport

User instruction: restructure prompt 1 ([research/prompts/1_GAME_CARD.md](research/prompts/1_GAME_CARD.md)) to provide complete, dedicated sections 1–7 for each of the 10 sport categories (Basketball, Cricket, Baseball, Soccer, Ice Hockey, Tennis, Rugby League / Union, AFL / AFLW, American Football, Other Sports), separated by the standard sport block format (`SPORT_NAME` over `----------------------------`). All sections maintain explicit references to the GitHub repository (`main` branch) in read-only mode (`GitHub writes NO`). Pre-edit version preserved in [archive/superseded_2026-10-12/prompt1_per_sport/](archive/superseded_2026-10-12/prompt1_per_sport/ARCHIVE_NOTE.md). No rules, thresholds, cards, logs, or canonical IDs changed.

## 2026-10-12 — Align prompts 1, 2, and 3 to explicitly reference the GitHub repository main branch in read-only mode

User instruction: ensure that prompt 1, prompt 2, and prompt 3 are referring to the GitHub repository, main branch, in read-only mode, and publish this to git. Updated headers, authority reading sections, and return statements in [prompt 1](research/prompts/1_GAME_CARD.md), [prompt 2](research/prompts/2_START_LOCAL_MINI.md), and [prompt 3](research/prompts/3_SETTLE_LOCAL_MINI.md), and clarified [prompts README](research/prompts/README.md). Originals preserved in [archive/superseded_2026-10-12/prompts_github_readonly/](archive/superseded_2026-10-12/prompts_github_readonly/ARCHIVE_NOTE.md). No rules, thresholds, cards, logs, or P-IDs changed.

## 2026-10-12 — Generalise the operator prompts across sports and leagues

User instruction: make the prompts general for multiple sports and leagues, not just NBL or KBO. Changed wording only in [prompt 1](research/prompts/1_GAME_CARD.md) (league-specific cautions in the baseball, basketball, soccer and American football blocks replaced by competition-neutral rules, and a new step to resolve each competition's own rules, profile row, source route, archive coverage and stage/tie/overtime conventions), [prompt 3](research/prompts/3_SETTLE_LOCAL_MINI.md) (the KBO-only retry rule became a rule for every competition, using the retry interval SOURCES gives or a stated one), [prompt 6](research/prompts/6_COMBINED_LOG_RETROSPECTIVE.md) (strata per sport, league and endpoint; shadow policies cited to SELECTION_RULES), [prompt 7](research/prompts/7_EXPAND_PREVIOUS_RESULTS.md) (target chosen from current forecast leagues; audit of default-filled columns, blank dates, period sums and stage typing for any file; no NBL/KBO/RET-01 text) and the [README](research/prompts/README.md) (the "nothing hard-coded" statement is now accurate). Originals are in [archive/superseded_2026-10-11/prompt_generalisation/](archive/superseded_2026-10-11/prompt_generalisation/research/prompts/README.md). No rule, threshold, template, version or log changed. Not changed and still open from the prompt audit: the dropped Windows-line-ending warning in prompt 4, the missing rollover threshold in prompt 5, the line-distance disclosure in prompt 1 and the settlement-marker matching in prompt 4.

## 2026-10-11 — Finish the latest retrospective's recommendations: NBL profile refresh and data audits (run 2)

User instruction: implement the latest retrospective's recommendations that were not already implemented. [Change proposal](research/verification/framework_change_2026-10-11-2/CHANGE_PROPOSAL.md), [implementation](research/verification/framework_change_2026-10-11-2/IMPLEMENTATION.md), [verification](research/verification/framework_change_2026-10-11-2/VERIFICATION_REPORT.md).

Checked first: RET-02 to RET-07 are present in the live v10 documents as controls (0 prospective events for any). RET-01, the NBL profile refresh, was the one item still pending, so this run did it.

Changed: [LEAGUE_PROFILES.md](PARAMETERS.md#part-d-league_profiles) to LP-2026.10.11-v2 (NBL row moved to the 2023-25 window, n 450, total 183.14; the 2022-24 row kept as comparator; KBO and NPB extra-innings shares withdrawn as `NOT_ESTIMABLE` because the source columns are placeholder defaults). [ARCHIVE_USE_GUIDE.md](ARCHIVE_USE_GUIDE.md) gained §8, a dated list of archive defects found, and none of the existing archive cells was changed. [SOURCES.md](SOURCES.md): the `local_windows` column of the reachability matrix was probed by hand once. [HYPOTHESIS_REGISTER.md](HYPOTHESIS_REGISTER.md): dated status freezing the FC10-PROFILE-v1 candidate and baseline definitions. [CURRENT_STATE.md](CURRENT_STATE.md): implementation paragraph.

Added: `Previous Sports Results/Basketball/NBL/2026/2026_games.csv` (29 completed 2026-27 regular-season games to 2026-10-11, ESPN site API, evidence B, 10 games confirmed against other publishers; a partial snapshot, not a season), and the run-2 verification folder with the NBL and KBO/NPB audits and a 165-row date-evidence sidecar for the 2025-26 NBL games.

Not changed: rules, thresholds, versions of the method, control, scoring and selection documents, prompts, templates, every Combined Log, issued card, grade, existing raw CSV and the next canonical ID (P-580). Originals of the six edited documents are in [archive/superseded_2026-10-11/profile_refresh/](archive/superseded_2026-10-11/profile_refresh/ARCHIVE_NOTE.md).

Not claimed: any predictive improvement. The refreshed NBL row is a better-documented prior; the 2026-27 level is not shown to differ from it (z 1.1). FC10-PROFILE-v1 predictive acceptance remains blocked on an unregistered effect size and tolerance; the archive-file repairs, the KBO/NPB innings recovery and the lineage audit are open.

## 2026-10-11 — Replace prompts 1–8 and align the framework (v10)

User authorized active replacement, supporting-rule alignment, review of the latest published retrospective/learnings, an implementation document and prompt-8 publication. [Change proposal](research/verification/framework_change_2026-10-11-1/CHANGE_PROPOSAL.md), [implementation](research/verification/framework_change_2026-10-11-1/IMPLEMENTATION.md), [verification](research/verification/framework_change_2026-10-11-1/VERIFICATION_REPORT.md).

Versions: MDS-2026.10.11-v10.0, CR-2026.10.11-R1, SCV-2026.10.11-v6, SEL-2026.10.11-v2; mini-log-6 / mini-settlement-5. Primary probability order is explicit; diversification/different-quantity gates and pairs are shadows. Baseline/time/coverage fields, unresolved-evidence settlement, any-size adjustment flips, full import readback and historical-header handling align across rules/prompts/templates/examples. RET-01–07 and additional high-value dependencies have concrete implementation/acceptance/status mappings.

Original operating files are preserved in [the pre-v10 archive](archive/superseded_2026-10-11/prompt_v10/ARCHIVE_NOTE.md). Issued logs/cards, dated reports, historical figures and source CSVs are unchanged. Existing minis retain their formats. Synthetic examples allocate no IDs. Document controls are implemented; prospective predictive effects, refreshed profiles and live source audits are not claimed tested.

## 2026-10-11 — Cohort retrospective (prompt 6), P-557 to P-576

**Why.** The user ran prompt 6 after the canonical import of P-557 to P-579. The new cohort has 20 settled cards, below the 30-card trigger; the run was requested.

**Added.** [research/verification/retrospective_2026-10-11/](research/verification/retrospective_2026-10-11/RETROSPECTIVE_REPORT.md) contains three files: `DATA_INVENTORY.md` (the scope, written first, and the file and line of every settlement block used), `COHORT_TABLES.md` (every input row and table, counted by hand) and `RETROSPECTIVE_REPORT.md` (the 13 quantitative questions, the deep-retrospection analysis, the status of all 57 recommendation IDs, and seven new proposals).

**Updated.**
- [research/scoreboard/SCOREBOARD.md](research/scoreboard/SCOREBOARD.md): by-sport rows for the RANK1_UNSTABLE and UNKNOWN_GATE cohorts; families for both; comparison failure classes; joint failure; Rank-1 and Rank-2 calibration lines; evidence by cohort.
- [CURRENT_STATE.md](CURRENT_STATE.md): the retrospective headline and pointer.
- [HYPOTHESIS_REGISTER.md](HYPOTHESIS_REGISTER.md): the section "Retrospective 2026-10-11", with failure-class counts, dated XCARD and SEL-1 row counts, and RET-01 to RET-07, all `PROPOSED_NOT_TESTED`.

**Headline.**
- New cohort 34/40 = 85.0% (70.9–92.9%) against 79/134 = 59.0% (50.5–66.9%). Every new top-two pair covers itself (stated and realised joint failure 0%), and top-two Brier skill is −0.03, so the rise reflects line choice, not skill.
- Rank 1 (80.0%) does not beat Rank 2 (90.0%) or ranks 3–4 (77.5%).
- All four Rank-1 losses are `OVERCONFIDENT_PROBABILITY`, at 88–90%.
- 0 of 20 cards passed the Rank-1 gate. SEL-1 has 1 of 8 week-blocks.
- No expected-score bias is established. NBL totals ran low on 3 of 3 cards.

**Unchanged.** Rules, prompts, SELECTION_RULES values (the gate stays provisional), every Combined Log and issued card, every settlement and grade, and the next canonical ID (P-580).

## 2026-10-09 — Expected score per sport (`mini-log-5`, `mini-settlement-4`)

**Why.** The user instructed, on 2026-10-09, that the individual game log must also give the expected runs, points, goals and other scoring terms for each sport.

**Changed (prompt 8, format class).**
- [CARD_AND_LOG_TEMPLATES.md](CARD_AND_LOG_TEMPLATES.md): the `Expected score` card bullet after `Distribution object`; §3a, the terms for each sport and the rules for the bullet; the `Expected vs final` settlement line; self-audits C1 to C21 and S1 to S14.
- Prompts [1](research/prompts/1_GAME_CARD.md) (the expected-score line in each sport block), [2](research/prompts/2_START_LOCAL_MINI.md), [3](research/prompts/3_SETTLE_LOCAL_MINI.md), [4](research/prompts/4_CANONICAL_IMPORT.md), [6](research/prompts/6_COMBINED_LOG_RETROSPECTIVE.md) (question 13: expected-score error by sport) and [research/prompts/README.md](research/prompts/README.md).
- Golden examples: `EXAMPLE_ACTIVE_MINI.md` (`mini-log-5`) and `EXAMPLE_SETTLED_MINI.md` (`mini-settlement-4`), which remains an exact prefix of the active example.
- Pointers: [CURRENT_STATE.md](CURRENT_STATE.md) (formats), [CURRENT_RULES.md](RULES_REFERENCE.md#part-a-current_rules) §8, [PROMPTS.md](PROMPTS.md) and [VERIFICATION_PROTOCOL.md](VERIFICATION_PROTOCOL.md).
- The replaced `mini-log-4` text is in [archive/superseded_2026-10-09/format_mini-log-4/](archive/superseded_2026-10-09/format_mini-log-4/).

**Unchanged.** Rules T2, R1 and P4, the Rank-1 gate, the distribution method, the scoring version, the control revision and every earlier card. Minis in `mini-log-4`, `mini-log-3` and `mini-log-2` stay valid and their cards write `N/A` where the field did not exist.

**Status.** Working-tree edits, not committed when this entry was written.

## 2026-10-09 — Markdown-only framework (MDS-2026.10.09-v9.0 / CR-2026.10.09-R5)

**Why.** The user instructed, on 2026-10-09: remove all Python and JSON files; remove every file that is not CSV, Markdown or text; consolidate all rules and framework information into the Markdown documents; rewrite the prompts fully for a Markdown-only framework; push to `main`; and make sure the rules, the source information and the previous sports results are carefully referred to in future work.

**Removed (commits `a64675cf7`, `a84bdc3c3`, `c58f53894`, `cd9e13b48`, `a93352c30`, pushed to `main`).** All Python source and tests (368 tracked files), all JSON and JSON Lines (678), archives, binary data and retained source bodies (172), the CI workflow and tooling configuration (18), and 21,798 `.gitkeep` placeholders. The last working state is commit `37203fc2b`. Untracked and ignored files, and the uncommitted edits, were saved outside the repository before deletion.

**Consolidated into documents.**
- [SELECTION_RULES.md](RULES_REFERENCE.md#part-b-selection_rules): the gate, Rank-2 floor, joint-failure procedure, family rules, ladders, regime rules, grades, evidence codes, card classes, settlement allowances and the failure taxonomy (from `selection_rules.json`, `regimes.json`, `top_two.py`, `settlement_sla`).
- [LEAGUE_PROFILES.md](PARAMETERS.md#part-d-league_profiles): league scoring levels, margin and total spreads, correlations, overtime, shootout, one-run, first-half and corner shares, the NFL margin table and sport constants (from `runtime/config/leagues` and `sports`).
- [ARCHIVE_USE_GUIDE.md](ARCHIVE_USE_GUIDE.md): where the previous results are, which columns to trust, the point-in-time rule, the recipes and the `Archive check` line.
- [HYPOTHESIS_REGISTER.md](HYPOTHESIS_REGISTER.md): XCARD-1 to XCARD-6, SEL-1 and the eleven retrospective proposals, with a by-hand test method (from `cross_card_v1.json`, `improvement_register.json`).
- [SOURCES.md](SOURCES.md): a Markdown-only source register block (core sources, adapter statuses and settlement fields, retired runtime sources, exclusions, reachability note).
- Rewritten: [CURRENT_RULES.md](RULES_REFERENCE.md#part-a-current_rules) (with the reading gate and the archive rule), [CARD_AND_LOG_TEMPLATES.md](CARD_AND_LOG_TEMPLATES.md) (`mini-log-4`, `mini-settlement-3`, `canonical-md-1`, self-audit checklists C1 to C20 and S1 to S13), [SCORING_AND_VALIDATION.md](SCORING_AND_VALIDATION.md) (hand formulas, Wilson interval, week-block comparison, scoreboard by hand), [VERIFICATION_PROTOCOL.md](VERIFICATION_PROTOCOL.md), [CURRENT_STATE.md](CURRENT_STATE.md) (now maintained by hand), [METHOD.md](CORE.md#merged-method), [README.md](README.md), [CONTRIBUTING.md](CONTRIBUTING.md), [PROMPTS.md](PROMPTS.md), [research/README.md](research/README.md), [runtime/README.md](runtime/README.md).
- **Prompts rewritten without code** ([research/prompts/](research/prompts/README.md)): prompts 1 to 6 now start with a reading gate and a reading receipt, cite rules, sources and previous results, and use self-audits instead of validators; prompt 4 (import) and prompt 5 (rollover) are hand edits with append-only checks; prompt 6 counts by hand. New prompt 7 (expand or repair the previous results) and prompt 8 (improve the framework). The golden examples are `mini-log-4` / `mini-settlement-3`.
- **New card requirements:** `Rules read`, `Archive check` and `Evidence quotes` (replacing hash snapshots); settlement header `Frozen original check` and `Rules read`.

**Banners, not rewrites.** [NUMERICAL_MODEL_REGISTER.md](NUMERICAL_MODEL_REGISTER.md), [H0_DATASET_CARD.md](H0_DATASET_CARD.md), [DATA_SOURCE_REGISTER.md](DATA_SOURCE_REGISTER.md) and [RECORD_ELIGIBILITY_SCHEMA.md](RECORD_ELIGIBILITY_SCHEMA.md) are now design notes. [FRAMEWORK_RETROSPECTIVE_2026-10-09.md](FRAMEWORK_RETROSPECTIVE_2026-10-09.md) marks its code-based recommendations `SUSPENDED_MD_ONLY`. The sport rules files label their numerical-engine sections as design records. Dated historical documents still name removed files; they are historical.

**Archived.** The previous versions of every rewritten document and prompt are in [archive/superseded_2026-10-09/](archive/superseded_2026-10-09/README.md). The superseded control manifest moved to `archive/controls/`.

**Unchanged.** Every issued card, Combined Logs 1 to 7, the P-518 to P-522 reservation, the next ID (P-557), the three rules T2, R1 and P4, the Rank-1 gate values, and the previous sports results CSVs.

**Consequences.** There is no CI, no hash freeze and no fitted model. Certification and live qualification are suspended. Verification is by hand ([VERIFICATION_PROTOCOL.md](VERIFICATION_PROTOCOL.md)). The Combined Logs' line-ending protection (`.gitattributes`) was removed with the file; the import and rollover prompts require a `git diff --numstat` check of 0 deleted lines.

## 2026-10-05 ? local-authority all-log settlement reconciliation

Inventory 537 slots; reconcile 71 TMP strings plus the P-528 local tracker; restore ten documentary rank/contract mappings; append four owner-supported sporting reviews and 48 retrospective sections without changing forecasts or allocating IDs. Select the full 53-record carryover through the logger. Register four further untested hypotheses, preserve strict source failures, and publish the authorized document repairs and redundancy cleanup to main.

**Local authority and all-log reconciliation (October 5):** Local working files govern; GitHub main publishes them. The latest user instruction supersedes earlier GitHub-only prompts. Current [all-log evidence](archive/verification_2026-10/all_log_resolution_2026-10-05/REPORT.md) accounts for all 537 slots and temporary aliases, ten repaired documentary mappings, four new sporting reviews and 53 precise carryovers. Existing IDs and frozen forecast/source bytes remain unchanged.

**Opened 2026-09-25(c).** This is the project's dated history. Until 2026-09-25(c) it lived in the body of `README.md`, which had grown into about twenty dated sections. That buried what the project is and how to use it. The complete former README body is preserved **verbatim** below, in its original order (SHA-256 of the whole former README: `003a7eaecb6b64e70a28811449a34e5f4a7572ef03dffca621675c7d200a9b71`). Its original link text is unchanged; links whose targets were removed are mapped in the [Historical Link Index](HISTORICAL_LINK_INDEX.md).

New entries go at the top, under **Entries from 2026-09-25(c)**. The governing rules live in [`CURRENT_RULES.md`](RULES_REFERENCE.md#part-a-current_rules) and the files it cites; this changelog is history, not instruction (`METHOD.md` §9). Older links to removed files refer to versions available in Git history.

## Entries from 2026-09-25(c)

### 2026-10-09 — implementation of the framework retrospective (MDS-2026.10.09-v8.3, CR-2026.10.09-R3, SCV-2026.10.09-v4)

Every recommendation in [FRAMEWORK_RETROSPECTIVE_2026-10-09.md](FRAMEWORK_RETROSPECTIVE_2026-10-09.md) §5 was worked through; §5.8 states what is implemented, what only prospective cards can show, and what could not be met offline. No issued forecast, probability, rank or grade changed; the pinned model-build files (`research/src` files hashed in `build_2026-10-01.json`) are unchanged.

- **Engineering.** Runtime import fixed and guarded by an import-smoke test; ruff and mypy in CI; `.python-version` 3.14.6 with `dev_check` mirroring CI; typed fit errors replace silent defaults; a zero score is a score.
- **Distributions.** Coherent full-game endpoints (NHL, NBA, MLB); league profiles from the archive (no cross-league defaults); exact tennis tree with a form effect; Dixon–Coles with cross-validated decay; soccer half-split and negative-binomial corners; baseball starter-leash mixture; basketball pace × efficiency; NFL key numbers; NRL and AFL structure; cricket exact innings program with the chase rule.
- **Machine learning and evaluation.** PAVA reference-tested calibrators and a rolling calibration layer; Elo, Glicko and a rating baseline; chronological stacking; dependency-free gradient boosting; rolling-origin receipts for seven engines (`research/model_builds/runtime_h0/`); an uncertainty-aware promotion gate; the rolling scoreboard with separate cohorts. The boosted challenger did **not** meet its acceptance test in any sport.
- **Prediction workflow.** `mini-log-3` (one distribution object, decision block plus appendix, Rank-1 gate, adjustments, regime flags, contract-definition fields, settlement fields, evidence snapshots), `candidates`, `reforecast`, `regimes`, `card_validator`, `settlement_lint`; the six prompts and golden examples updated.
- **Sources and governance.** Parsers for eight providers (three tested on recorded bodies, three on synthetic fixtures, five planned); `evidence_snapshot`, `capture_schedule`, `lineage_audit` (mechanism only; no audit could be performed offline), `reachability`, `registry_lint`, `settlement_sla`; the fantasy source moved to `research/excluded_sources.json`; the generated `CURRENT_STATE.md`; superseded control manifests archived unchanged in `archive/controls/`; dated status paragraphs preserved in `archive/status_notes/`; root scripts removed or moved (`archive/legacy_root/`).
- **Not met, stated plainly.** SRC-04 lineage audits and live adapter probes need web access; cricket and tennis engines are unfitted for want of ball-by-ball and serve-point data; `verify_custody` and `verify_all_logs` need the 52 local-only source bodies; PRD-02 and PRD-03 acceptance needs prospective cards.
- **Freeze.** [CONTROL_MANIFEST_2026-10-09-3.md](CONTROL_MANIFEST_2026-10-09-3.md) supersedes -2. `CURRENT_STATE.md`, `research/scoreboard/`, `research/reachability/` and `research/data/raw/evidence/` are generated or periodically refreshed and are excluded from the freeze; each has its own `verify`.

### 2026-10-09 — local-mini lifecycle prompts and tooling (MDS-2026.10.09-v8.2, CR-2026.10.09-R2, SCV-2026.10.09-v4)

The user's five operator prompts were rewritten and a sixth was added. The rewritten set is start mini, game card (common core plus nine sport blocks), settle, canonical import and Combined Log rollover; the addition is the cohort retrospective. All six are in [research/prompts/](research/prompts/README.md), with a validated golden example of an active and a settled mini. The local format is specified as [`mini-log-2`](CARD_AND_LOG_TEMPLATES.md#local-mini-format-mini-log-2).

New tools in `research/operations/`:
- `mini_log`: new, append, addendum, next-id, verify, join and verify-settled.
- `import_mini`: plan and apply. It keeps local working IDs, stops on a collision and is idempotent.
- `rollover`: plan and apply. It consumes no ID and keeps the per-part header receipts.
- `cohort_review`: Rule T2 scoreboard, slot comparison, calibration, joint failure and failure classes.
- `top_two`: shared counting and failure-class taxonomy.

The tools come with 43 tests. The cohort review reproduces the October 9 final settlement exactly: 79/134 counted; Rank 1 40–28–3.

Changes from the user's prompts:
- Local working IDs are kept by the importer, so the chat agent no longer needs GitHub write access.
- Settlement follows the settle-anyway evidence hierarchy; only non-terminal events carry forward.
- Soccer uses four candidates, like every other sport (Rule P4).

This partly addresses PRD-01, PRD-02, PRD-03, PRD-06, GOV-03, GOV-04, GOV-07, EVL-01 and EVL-05 of the [framework retrospective](FRAMEWORK_RETROSPECTIVE_2026-10-09.md) for cards written through the lifecycle. The rest of that register remains unimplemented. No forecast, grade or ledger record changed, and the next ID stays P-557. New freeze: CONTROL_MANIFEST_2026-10-09-2.md.

### 2026-10-09 — final settlement of all pending records; rules T2/R1/P4; framework retrospective (MDS-2026.10.09-v8.1, CR-2026.10.09-R1, SCV-2026.10.09-v4)

Settled all 72 pending records by user directive. Fifty records went into one consolidated Part 7 block: P-126–P-522, plus P-538–P-549, whose rollover verifier pins twelve addenda. The other 22 ledger cards each received a dated addendum. No ID was consumed and the next ID is P-557. Every row carries an evidence grade (A/B/C/E/OP/X), and rows with no admissible data are VOID. Results under the new top-two rule: 79 counted wins from 134 live top-two rows; Rank 1 40-28 with 3 void. There are 28 deep Rank-1 retrospections. The rules were added to CURRENT_RULES, the templates, scoring and prompts: only ranks 1–2 count as wins (T2), a Rank-1 failure needs a deep retrospection (R1), and supplied contracts are reference only, with picks priced from the event distribution (P4). Published FRAMEWORK_RETROSPECTIVE_2026-10-09.md, a recommendation register that is not implemented. It covers runtime import failure, isotonic calibrator defect, falsy-zero score coercion, endpoint incoherence, tennis under-dispersion, source coverage, and snapshot-coupled verifiers. New freeze CONTROL_MANIFEST_2026-10-09-1.md. Evidence: `research/verification/final_settlement_2026-10-09/`.

### 2026-10-05 — document reconciliation and strict custody reporting (I2)

Aligned current documents with canonical P-523–P-537, next P-538 and the selected October 5 receipt; corrected the sport-reference header that wrongly blocked uncalibrated requested research. Retained the two original closed mini archives and all carryover/diagnostic history; removed the redundant working mini pointer after hash readback. Registered eleven retrospective hypotheses as untested proposals. Custody now reports every failed body while preserving strict failure; CI runs canonical/custody/freeze checks independently. All original logs, ledger and four model builds remain unchanged. [Implementation evidence](archive/verification_2026-10/implementation_2026-10-05/REPORT.md).

### 2026-10-01 — requested-analysis and canonical-log repair (v7.1 / I2)

The user's instruction removes calibration/model/quorum/universe/pre-start-buffer blockers from requested research and canonical IDs. Current rules, prompts, templates and default workflow now permit qualitative or transparent uncalibrated analysis for all sports, late news and after-start delivery with honest timestamps. Calibration/performance claims remain separately labelled. Added a journaled research-card writer sharing the canonical ledger hash chain and lock, with duplicate-import checks, exact readback and interrupted-append recovery. Imported the Oriente–The Strongest, KT–Kia and supplied Chunichi–Hiroshima records into Part 6; added dated live NPB assessment and the Hanwha–Samsung card. Current ID pointers are in GAME_LOG_STATUS_CURRENT.md. Corrected the KBO regular-season extra-innings limit from the official owner rule page. No new retrospective, old forecast rewrite, model promotion or publication is performed. [Repair report](archive/verification_2026-10/log_repair_2026-10-01/REPORT.md) and manifests 3–4 record verification. Receipt 4 includes the continuous-integration command update and a regression-tested correction preventing repeated history headings during register refresh. Prior manifests and frozen model dependencies remain unchanged.

### 2026-09-29(c) — NBL source repair, locked holdout and first prospective shadow

The official NBL22–NBL26 score dataset now has an independent published score for every one of 738 games: 736 exact agreements with FixtureDownload and two explicit club/league-report adjudications. ESPN's 152 missing and 17 conflicting scores remain diagnostic. [NBL preregistration](research/NBL_PREREGISTRATION_2026-09-29.md) preceded tuning and holdout; the one-shot NBL26 moneyline log-loss comparison passed M2 versus population M0 (0.6063 versus 0.6957; 95% week-block difference interval [−0.1366, −0.0387]). NBL27 has 13 completed games cross-checked and two immutable model-only pregame shadow receipts. The official final adapter, source receipts and local-only raw-source quarantine are in `research/`. No card was issued and the live pilot remains closed. This is the same control revision, with a new freeze receipt `CONTROL_MANIFEST_2026-09-29-3.md`.

### 2026-09-29(b) — research pipeline and prospective gate (MDS-2026.09.29-v6.0, CR-2026.09.29-P1)

By the user's implementation instruction, added the `research/` code/data workspace and the [D1–D6/U1–U10 gate register](PIPELINE_IMPLEMENTATION_2026-09-29.md). The user specifically allowed non-Markdown files here and closing odds **after** terminal settlement. P-523 onward stays in combined Part 6; P-518–P-522 remain reserved. The 522-row CSV is an explicit sparse reconstruction because the asserted attachment was absent; all rows remain ineligible. Six completed EPL seasons (2,280 scores) matched the second result source; a locked 2025–26 holdout passed M2 versus population 1X2 log-loss. The live pilot remains unstarted. NBL cross-check disagreements block its build. No frozen historical forecast, source block, rank or settlement was edited.

### 2026-09-29(a) — log custody close-out and source/social lanes (MDS-2026.09.28-v5.1, CR-2026.09.29-MD7, manifest 2026-09-29-1)

**Why.** The user asked for the six-part consolidation to be finished properly, and for research into additional sources for every sport, with an immediate fallback from each source and official social media added where it works. **Category:** user-instructed custody and retrieval changes. No probability, width, centre, rank, issued card, contract, result or scoring rule changed.

- **Consolidation verified.** `prediction logs/` holds exactly Parts 1–6.
  - Every P-ID that appeared in the 14 removed files, and in the five former root copies, is present in the six parts.
  - Parts 1–4 differ from their pre-move bytes only by relative-link rewrites (`X.md` → `../X.md`); Part 2 differs only in line endings.
  - Part 6's embedded original block still hashes to `c4d497bf…cf30` (141,740 bytes).
  - The three `PREDICTION_LOG_COMBINED_5_PRE_*` files were backups taken before the 2026-09-23 imports (pre-reconciliation, pre-P-494 reconciliation and pre-consolidated-import). Their content is superseded by Part 5.
- **Manifest -9 no longer verified.** Nine files were edited after it was written, during the P-523 correction. It is kept as history; the new receipt is `CONTROL_MANIFEST_2026-09-29-1.md`.
- **Stale queue wording removed.**
  - `CURRENT_RULES.md` step 0 took the next ID from Part 5 and used a TMP ID while on hold.
  - Part 5's queue note said "The next ID is on hold".
  - The status header said "append … with TMP IDs".
  - All now say P-523 onward in Part 6, sequential in issue order until the user directs a new part. `GAME_LOG_STATUS_CURRENT.md` gains a P-518–P-522 reserved row and a P-523 open row.
- **Sources (`SOURCES.md`).** About 90 routes and social lanes were live-tested on 2026-09-28/29.
  - New data routes in every sport: Naver KBO starters and lineups, Yahoo! Japan NPB, the MLB probable-pitchers page, Umpire Scorecards, Retrosheet, the WNBA CDN, Cricbuzz recent results, OpenLigaDB, the AFL injury list, URC/Premiership/Top 14/Super Rugby, NFL weekly injuries, NHL landing/roster/club schedule, ATP draw PDFs and live rankings.
  - Cross-sport secondaries and discovery (§2.4): BBC Sport, TheSportsDB, Wikipedia REST, and Google/Bing News RSS.
  - A social-platform access matrix (§1.8). **X is readable again** through the timeline syndication and oembed routes (tested on official AFL, Premier League and MLB posts). Bluesky author feeds (`nba.com`, `wnba.com`, `mets.com` and others) and YouTube watch-page upload times work, and Threads works through the proxy with relative times. Instagram, Facebook, TikTok, Reddit, Weibo and YouTube RSS fail.
  - §3.12: a source-by-source fallback chain for all ten sports, with each organisation's official accounts **read from its own website**. Six organisations had no readable links and are marked not authenticated.
  - Newly failing routes are recorded in §4.
- **Rules and templates.** `CURRENT_RULES.md`, `PROMPTS.md` and `CARD_AND_LOG_TEMPLATES.md` require one attempt-ledger line per failed route and an immediate move to the failed source's next route (§3.12). A social post, when used, carries its own receipt.
- These changes improve retrieval coverage and traceability. They are not evidence of predictive lift.

### 2026-09-28(g) — six combined prediction logs in one folder (MDS-2026.09.28-v5.1, CR-2026.09.28-MD6, manifest -9)

**Why and exception.** The user requested that `prediction logs/` contain exactly six combined logs, in order, and no redundant combined-5 snapshots or running logs. This is a user-instructed custody consolidation and validity repair: several old files described themselves as active or authoritative despite being superseded. It is the same-day validity-repair exception to M33. No issued probability, rank, contract, scoring rule or game result was changed.

- Moved combined Parts 1–5 from the root into `prediction logs/`; Part 5 is closed to new cards at canonical P-517. Removed 14 source/snapshot files from that folder after coverage checks. Nine early logs' substantive card lines were already in Part 1; three Part-5 snapshots were superseded; the P-516 running log held no event card. [Historical Link Index](HISTORICAL_LINK_INDEX.md#2026-09-28g-six-part-log-consolidation) maps each former path to its current part and pinned Git original at `753f0a9`.
- Created combined [Part 6](prediction%20logs/PREDICTION_LOG_COMBINED_6.md) with the original 141,740-byte P-518–P-522 source embedded unchanged (raw SHA-256 `c4d497bf339010eae2ff5df23a2d76290983585671666e74791618342565cf30`). Its fully settled claim is expressly superseded by the custody note. Those five IDs remain reserved, unimported and ineligible.
- **User correction during the consolidation:** Part 6 is the continuing log, with **P-523** the next new prediction ID and subsequent IDs assigned in issue order until the user directs a new part. This authorization is independent of the old source block's `P-523 next` claim and does not settle P-518–P-522. Updated the current rules, prompts, templates, README, contributing guide, reconciliation record, status header, link index and verification protocol to point to the six-part layout. Historical snapshots in preserved ledgers remain historical.
- Receipt: `CONTROL_MANIFEST_2026-09-28-9.md`. Earlier manifests continue to document their own historical trees.

### 2026-09-28(f) — all-sport source and fallback expansion (MDS-2026.09.28-v5.1, CR-2026.09.28-MD5, manifest -8)

**Why and exception.** The user explicitly requested wider sources for every sport, immediate alternatives when a game-log field cannot be retrieved, and an assessment of social sources. The old blanket ban on social lineups incorrectly excluded visible original announcements from authenticated official team and competition accounts. This is a user-instructed retrieval change and a validity repair to that categorical rule, within the `C-RULE-FREEZE` exception in `CURRENT_RULES.md` §D9 and the same-day manifest exception to M33. It adds no named control, card field, probability, coefficient, width, centre or rank rule.

- `SOURCES.md` §1.7 defines a field-specific fallback and attempt ledger; §1.8 admits only original, timestamped, authenticated posts for fields the organisation controls. Its site and social account are one lineage. Blocked or inaccessible platforms remain retrieval misses, and search snippets remain discovery only.
- The ten sport tables now include additional official routes for baseball, basketball, cricket, soccer, AFL/AFLW, rugby league, rugby union, NFL/NCAA football, NHL and tennis. §3.11 gives the next practical route and conditional official-social use for each sport. `JS_ONLY`, dated-example and untested exact-game pages are labelled rather than claimed as reliable game-day feeds.
- `CURRENT_RULES.md` and `PROMPTS.md` apply the same fallback and social rules at card time. Earlier issued records and frozen mini logs are unchanged. These additions improve retrieval coverage and traceability; they are not evidence of predictive lift.
- Receipt: `CONTROL_MANIFEST_2026-09-28-8.md`; `METHOD.md` and the first line of `GAME_LOG_STATUS_CURRENT.md` point to it. The previous -7 receipt remains available for cards issued under it.

### 2026-09-28(e) — review improvements (MDS-2026.09.28-v5.1, CR-2026.09.28-MD4, manifest -7)

**Why.** A comprehensive review rated the repository 6/10, and the user instructed that every improvement it listed be implemented. **Category:** validity repairs, plus process and governance changes that the user explicitly instructed (the named exceptions to the closed rule inventory). No probability, width, centre, family mass, coefficient or in-domain rank changed. Dispositions: `LEARNING_REGISTER.md` §"2026-09-28(e)", L-20260928-10 to -15.

- **Issue before the start** (user-instructed). Four of the last five cards were `LIVE_ISSUED`.
  - Cards now freeze a **core** (everything that sets a probability or rank) by 5 minutes before the start, and append an **annex** of disclosures after the freeze. The annex cannot change a frozen number.
  - The long documents are read once per session, or when the receipt SHA changes.
  - Files: `CURRENT_RULES.md` §0, §A.5, §B, §C; `CARD_AND_LOG_TEMPLATES.md` §1, §1A, §3, §5, §6, §7; `PROMPTS.md`.
- **RM-1 domain guard restored** (validity repair). A sport outside RM-1's eight fitted sport groups gets `RM1_OUT_OF_DOMAIN` and ranks by p, as the retired tool required.
  - A `SIDE_FLIP` row in the top two must say that its own p is below 0.5.
  - RM-1's per-group evidence and its shape are documented (`PROBABILITY_TOOLKIT.md` §5.0, §5.2, §5.3).
  - The review's stronger proposal, to forbid p < 0.5 at Rank 1, was **not** implemented. The held-out evidence supports the flip, and the change would fail the user's 2026-09-27 bar.
- **Contradictions reconciled** (validity repair).
  - q is scored only as `T-RM1-PROSPECTIVE`'s paired diagnostic (`SCORING_AND_VALIDATION.md` §15).
  - The 100/30 and 25-card counts are preregistered read-out points, not proof thresholds (`SKILL_BASELINE_LEDGER.md` rule 7).
  - The preregistered decision-weighted estimate is restored as the read-out statistic. `989b62c` had made an event-weighted estimate "principal"; that estimate is now a secondary diagnostic.
- **Path audit** (validity repair). `VERIFICATION_PROTOCOL.md` §4 now covers every operating document, with rules L1 (local links resolve) and L2 (dead code-span paths qualified).
  - The unmodified tree failed 11 L1 and 86 L2 checks. After repair, both are 0.
  - The ten sport-file history links and one cricket link were repointed to pinned commits.
  - Instructions to run removed tools were rewritten as the Markdown procedures that replaced them (`SCORING_AND_VALIDATION.md` §13–§16, `MARKET_BENCHMARK_LEDGER.md`, `LEARNINGS_INDEX.md` §8).
  - 62 removed paths were indexed, all recoverable (`HISTORICAL_LINK_INDEX.md`, "Removed paths cited in operating documents").
- **Rule inventory closed** (user-instructed). No new control, test, M-number, card field or flag is created until `C-BASELINE-SKILL` and `T-RM1-PROSPECTIVE` read out. Lessons are parked in `LEARNINGS_INDEX.md` §10 (`CURRENT_RULES.md` §D9).
- **Disclosures.** The unmeasured table simplifications are disclosed beside their tables (`PROBABILITY_TOOLKIT.md` §1.3, §2.1, §3.1). The stale `MD1` control revision in the card template was corrected.
- **Receipt.** `CONTROL_MANIFEST_2026-09-28-7.md`; `METHOD.md` and the first line of `GAME_LOG_STATUS_CURRENT.md` point to it. This is the fourth manifest dated 2026-09-28, allowed by the validity-repair exception to the one-per-day rule (M33). The P-518 onward mini log and Parts 1–4 are unchanged.

### 2026-09-28(d) — Markdown evidence and custody repair

The P-518–P-522 working mini log remains byte-for-byte frozen. [P-518–P-522 Reconciliation](P518_P522_RECONCILIATION.md) records the five reserved, unimported IDs, official event/result checks, two wrong settlement event references, process conflicts, all 20 issue-versus-settlement baseline differences, and the P-520 q-order conflict. Canonical custody remains through P-517; next ID stays HOLD. None of the five cards is performance eligible.

[Validation Evidence](archive/consolidation_2026-11-07/archived/VALIDATION_EVIDENCE.md) restores the deleted P6 preregistration, aggregate results, home-edge inputs and historical implementation into Markdown. Its game-level input and dependent modules remain absent; published baseline effects are identified as historical, provisional reference evidence, not proof of card skill. [Record Eligibility Schema](RECORD_ELIGIBILITY_SCHEMA.md) states the strict prospective record gate in Markdown. [Historical Link Index](HISTORICAL_LINK_INDEX.md) maps deleted targets in preserved ledgers to reachable Git copies or marks them unavailable. [Verification Protocol](VERIFICATION_PROTOCOL.md) defines the maintainer checks. The new freeze receipt is named in [Method](CORE.md#merged-method); the dated execution result is in [Verification Receipt](VERIFICATION_RECEIPT_2026-09-28.md).

### 2026-09-28(c) — repository Markdown-only cleanup

The working tree and published `main` retain only root-level Markdown files and the `prediction logs/` folder. Two mini logs and three historical combined-log snapshots were moved there to preserve custody. All other folders and non-Markdown files were removed from the current tree; earlier versions remain in Git history. The five canonical combined prediction logs remain at the root. The freeze receipt was refreshed for the remaining Markdown governance files.

### 2026-09-28(b) — Markdown-only operation, validated hand procedures, more sources, consolidated documents

**Why.** The user asked for:
- a comprehensive review of the documents, rated out of 10;
- implementation of every improvement, especially to predictability and the probabilities;
- more sources, and the removal of redundant information and documents;
- that the model uses **no Python or non-Markdown files** in future.

**Category:** VALIDITY_REPAIR plus documentation (the method could not be carried out without the excluded tools). The receipt is `CONTROL_MANIFEST_2026-09-28-4.md`.

- **The model's documents (new or rewritten):**
  - `CURRENT_RULES.md`: a self-contained operating manual (MDS-2026.09.28-v5.0, CR-2026.09.28-MD1);
  - `PROBABILITY_TOOLKIT.md`: the Φ, Poisson, negative binomial and Elo tables; TB-1-MD; the RM-1 table; departures; scoring;
  - `CARD_AND_LOG_TEMPLATES.md`: the card, the settlement block, the mini log, the universe table, the self-audit that replaces `audit_card_controls.py`, ledger rows and the import procedure;
  - `PROMPTS.md`: the prompt set, updated for md-only operation;
  - `SOURCES.md`: one register.
- **Checked against the tools** (`research/md_only_2026-09-28/`):
  - the RM-1 table: 0 mismatches;
  - the margin and Skellam formulas: exact;
  - TB-1-MD: at least as accurate as the tool's TB-1 in all nine leagues, and better in the NBL (−0.0045 [−0.0088, −0.0005]).
- **Predictability.** P6, preregistered in `a3c39d2` before any run, extends the TB-1 anchor under the existing resolution rule:
  - results in La Liga, the Bundesliga, Serie A and Ligue 1 (and the EPL again) all pass 5/5 seasons, at −0.043 to −0.057 three-way Brier;
  - totals pass in La Liga and the Bundesliga.
  - Opened `T-TB1MD-NRL`.
- **Sources.** About 120 routes were tested live; about 30 sources were added. Examples: ESPN standings and injury feeds, NPB probable starters, CPBL, EuroLeague and ACB feeds, AFL API and team lineups, NRL draw, ladder and team lists, World Rugby rankings, Understat, Transfermarkt, FotMob, Daily Faceoff, the NHL stats API, Tennis Abstract Elo, the WTA API, NWS, BOM, JMA and MET Norway. Blocked routes are listed; football-data.co.uk is excluded because it carries odds.
- **Redundancy removed.**
  - 18 documents were retired verbatim to `archive/superseded_2026-09-28/`, with a map: RULES_GENERAL, METHOD's text, CONTROLS, AGENT_ROLE, EXTERNAL_LOGGING_WORKFLOW, FORECAST_PREFLIGHT, UPCOMING_GAME_RESEARCH_GUIDE, PERFORMANCE_ELIGIBILITY_POLICY, RECENCY_AND_REBOUND, DATA_SOURCE_REGISTER, the seven numerical-program documents and two snapshots.
  - 15 superseded manifests moved to `archive/manifests/`.
  - The ten sport files lost their dated history (4,215 lines, now in `sport_history/`).
  - Root Markdown files went from 64 to 34.
- **Integrity:**
  - M35: frozen fields are copied at settlement, never replaced (review F2);
  - the "decision Brier" label was corrected (F5);
  - the shadow lanes are suspended for md-only operation;
  - the SHA now travels via the freeze-receipt line in `GAME_LOG_STATUS_CURRENT.md`.
- **Unchanged:** every probability, width, centre and ranking rule; the P-518–P-522 reconciliation (that mini log is untouched); the Python tooling and CI (`tools/test_model_anchor.py` now reads `CURRENT_RULES.md`).

### 2026-09-26(e) — predictability across sports

**Why.** The user asked for predictability across all sports to be improved properly, then to continue thoroughly and accurately. **Category:** MEASUREMENT plus validity repairs. No probability, rank, width, centre or model constant moved (`C-RULE-FREEZE`).

- **Preregistered first.** P1–P4 were committed in `cc447c9` before any run (`research/predictability_2026-09-26/PREREGISTRATION.md`).
- **P1, the MLB declared-starter term:** not demonstrated on results in 2025 or 2026. It helped 2026 totals only.
- **P2, coverage:**
  - NBL 2025-26: A1 beat the population and TB-1.
  - NBL 2024-25: not significant on results.
  - NRL 2026: not significant on results.
- **P3, cards against models on 98 of the cards' own contracts (54 cards):** card 0.2438, A1 0.2505, population 0.2680. Card − A1 = −0.007 [−0.025, +0.011], so anchoring the cards on the models is not supported.
- **P4, the registry:** `tools/model_anchor.py` (+ tests), status `REFERENCE`, applied as `C-MODEL-ANCHOR`.
- **P5, the predictability map** (exploratory; `BASE_RATES_REGISTER.md` §7.8; `C-PREDICTABILITY-MAP`): the share of STRONG (≥ 0.70) favourites runs from AFL 39% (90.6% won) and basketball 26–29% (80–84%) to MLB 0%.
- **`T-MLB-V2-2025` concluded, replicated:** A1 − A0 = −0.0023 [−0.0042, −0.0005] over 2,121 unseen 2025 games.
- **Validity repairs:**
  - TB-1 `resolution` withdrawn for NRL sides and NFL totals (their intervals cross 0). NBA totals were kept on 2023–26 evidence.
  - `tools/mlb_model.py`'s claim that historical starters cannot be reconstructed was corrected.
- **Opened:** `T-FAV70-BAND` (NFL/NRL favourites at 0.70–0.80 look over-confident; tested prospectively, not fitted).
- **C1 (2026-09-27), the user's bar for a model change: none meets it.** The test was preregistered in `1bc57d7`.
  - NFL 2021–24 favourites at 0.70–0.80 won 66.7% at 0.744 (replicated).
  - NRL 2025 reversed (82.8%).
  - An NFL-only shrink did not improve Brier (exploratory).
- **Docs updated:**
  - `RULES_GENERAL.md` §"2026-09-26(e)" and `CURRENT_RULES.md`;
  - every sport's §0 page, with the NRL and American-football anchors corrected;
  - `CONTROLS.md` and `BASE_RATES_REGISTER.md` §7.8;
  - `LEARNING_REGISTER.md` §"2026-09-26(e)" (L-20260926-27–33) and `LEARNINGS_INDEX.md`;
  - `NUMERICAL_MODEL_REGISTER.md`, `research/sport_shadow/README.md` and `research/sport_models_2026-09-26/README.md`;
  - `CONTROL_MANIFEST_2026-09-27.md`.

### 2026-09-26(d) — second validation pass; shadow lanes for tennis and cricket; the settlement record

**Why.** The user asked to continue the implementation across the framework, for every sport, accurately and carefully.

- **Validation, second pass** (`research/sport_models_2026-09-26/`, constants unchanged except cricket):
  - **NBA 2023–26 and WNBA 2022–26:** A1 beat A0 and TB-1 on results and totals.
  - **NHL 2023–26:** A1 beat A0 and TB-1 on results, and was worse on totals.
  - **IPL cricket:** v1 was worse than a coin flip. v2 (elo_k 4, lam_team 200, re-selected on 2016–19; disclosed) is only level.

  Sources: sportsdataverse (research-only pyarrow dependency) and an IPL dataset. The NHL shootout flag is missing in the source, so shootouts were read from the scoring file.
- **Lanes.** Tennis and cricket now freeze and settle from the ESPN scoreboards (`tools/sport_data.py`). Tennis retirements void the games rows. Cricket's first innings is priced 50/50 on the toss, and scored only when it was full-length.
- **Integrity.** Shadow commands are blind and print the row ID only (both tools). Settlements print `SHADOW: <row id>` / `NO_LANE` / `MISSED`; this is audit field `10s`, strict from `CONTROL_MANIFEST_2026-09-26.md`.
- **Docs.** `RULES_GENERAL.md` §"2026-09-26" (k), (l), `CONTROLS.md`, `CURRENT_RULES.md`, the hockey, basketball, tennis and cricket §0 pages, `NUMERICAL_PROGRAM.md`, `NUMERICAL_MODEL_REGISTER.md`, the lane READMEs, `LEARNING_REGISTER.md` §"2026-09-26(d)" (L-20260926-19–25; `T-CRICKET-V2-UNSEEN`), `LEARNINGS_INDEX.md` and README are updated.
- **Tests.** Offline end-to-end shadow → settle → score for team sports, tennis and cricket; ESPN tennis and cricket parsers; audit `10s`.
- **Independent review** (a separate agent, before any shadow row existed).
  - **Leakage:** no look-ahead leakage; scrambling every later result left all forecasts identical.
  - **Protocol:** only the four disclosed constants changed after ac6fdc5.
  - **Fixed in the lanes:**
    - a stale cached pre-game scoreboard could never settle;
    - one unfindable event stopped all settlement;
    - a cricket super-over tie scored as a home loss;
    - cricket innings with no overs shown counted as full-length;
    - partial tennis scores without retirement text counted as complete;
    - soccer extra time was scored against a 90-minute model;
    - a side result was counted once per frozen line (also in `mlb_model.py score`).
  - **Wording corrected:** AFL and NFL against TB-1 (the intervals cross 0), cricket v2 ("no clear difference"), the not-validated lists, and the thinness of the v2 selections.

### 2026-09-26(c) — a numerical model for every sport

**Why.** The user asked for the numerical model to cover every sport, not only MLB.

- **Models.** `tools/sport_models.py` (with `tools/sport_data.py` for ESPN, CSV, TML-Database and cricsheet results) gives every sport an A0 baseline and a reduced-feature A1:
  - soccer: Poisson ratings with linked halves;
  - ice hockey: regulation Poisson plus OT/SO;
  - basketball, American football, AFL, rugby league and rugby union: ridge ratings, key-number weights and residual widths;
  - NPB, KBO and CPBL: the MLB joint with the league's tie rate;
  - tennis: surface Elo plus an exact serve chain;
  - cricket: Elo plus a first-innings ridge model.

  None reads odds.
- **Shadow lane.** `C-SPORT-SHADOW` (`research/sport_shadow/`, per league). It works like the MLB lane and is never a card input. `evidence_status.py` prints it.
- **Validation** (`research/sport_models_2026-09-26/`). Priors were committed before the first run (ac6fdc5). The comparisons are rolling origin on public results.
  - **Results and margins:** A1 beat A0 in soccer (five leagues), the NFL, AFL and NBA, and beat TB-1 on results in the EPL, AFL and NBA.
  - **Totals:** A1 rarely helped.
  - **MLB and tennis:** each failed at v1 and was re-selected on an earlier TUNE window. MLB's team prior went from 20 to 120, now also in `tools/mlb_model.py`; tennis got a gap effect of 0.09. Both are disclosed as not independent.
  - **Dixon–Coles:** no gain.
  - **Not validated:** NHL, WNBA, NBL, NRL, rugby union, cricket, NPB, KBO and CPBL.
- **Docs.**
  - Every sport's §0 page now says what its model is and what the validation showed.
  - `RULES_GENERAL.md` §"2026-09-26" (k), `CONTROLS.md`, `CURRENT_RULES.md`, `NUMERICAL_PROGRAM.md`, `NUMERICAL_MODEL_REGISTER.md` §"2026-09-26(c)", `MODEL_IMPLEMENTATION_RECIPES.md` §4, `LEARNING_REGISTER.md` §"2026-09-26(c)" (L-20260926-12–18; `T-MLB-V2-2025`) and `LEARNINGS_INDEX.md` are updated.
- **Receipt.** `CONTROL_MANIFEST_2026-09-26.md` was regenerated in place before merge; no card was issued under its earlier version.

### 2026-09-26(b) — review implementation: evidence before rules

**Why.** The 2026-09-26 repository review rated the project 6.5/10. It found careful honesty and tooling, but no demonstrated skill over a simple baseline, six control revisions in one day with no card issued under them, a self-selected event sample, no market benchmark, an MLB pilot that existed only in Markdown, and a reading gate of about 65,000 words per card. The user asked for every recommendation to be implemented. Record: `RULES_GENERAL.md` §"2026-09-26"; `LEARNING_REGISTER.md` §"2026-09-26". **No forecasting coefficient, cap or ranking override changed.**

- **Rules you read.** Every `RULES_<SPORT>.md` opens with a §0 live rules page (560–1,650 words against 6,800–18,700 for the full files). `RULES_GENERAL.md` §1 is now a two-tier reading gate (`C-READING-GATE`). Nothing was deleted.
- **Rule freeze.** `C-RULE-FREEZE` holds new predictive rules until `C-BASELINE-SKILL` and `T-RM1-PROSPECTIVE` report. `tools/make_manifest.py` requires `--category`, allows one manifest per issuing day except validity repairs, and refuses a `MODEL_CHANGE` during the freeze without the user's instruction.
- **New measurement lanes.** `C-EVENT-UNIVERSE` (`tools/slate_universe.py`; audit field `UV`); `C-MARKET-BENCHMARK` (`MARKET_BENCHMARK_LEDGER.md`, `tools/market_benchmark.py`; post-settlement closing probabilities only; forecasting stays market-blind); `C-MLB-SHADOW` (`tools/mlb_model.py`, the numerical programme's MLB A0/A1 pilot as tested code; declared priors, not fit; never a card input); `tools/evidence_status.py` (every gate in one table; also run in CI).
- **Fixes.** `tools/skill_baseline.py` had pooled seed and prospective rows; it now reports them separately. README calibration figures updated to the rebuilt dataset (0.2268 / slope 1.01 / +6.6%). RM-1 is described as promising and unproven, with a stricter reversion rule for its cushion term. Soccer's record is "strongest resolution", not proof.
- **Learning register.** `LEARNINGS_INDEX.md` indexes every lesson, test and recurring mistake with its status. M33 (rule churn) and M34 (self-selected sample) added. 80 untested historical candidates and early tests are `CLOSED_UNTESTED`; `C-RANK2-GAP` is answered; `C-WEIGHT-PROPAGATION`, `C-MARGIN-TAIL-MASS` and `C-OU-GEOMETRY` are closed or superseded.
- **Repository.** `drive_settlement_2026-09-21/`, the Drive-sync manifests and `scratch/` moved into `archive/`. 319 byte-identical retired-runtime copies were removed (`archive/DEDUP_INDEX_2026-09-26.md`); tracked files went from 952 to 648. `tools/repo_hygiene.py` fails on live duplicates.
- **Tests.** Tool tests went from 51 to 90; root tests from 77 to 78.
- **Receipt.** `CONTROL_MANIFEST_2026-09-26.md`.

### 2026-09-26(a) — canonical IDs for the two settled temporary IDs; merge to main

- **Assignments.** On the operator's instruction:
  - **P-516** = `TMP-20260923-NPB-CHU-DB-G25` (NPB game 25, frozen 23 Sep 18:59:17 AEST);
  - **P-517** = `TMP-20260923-NBL-CNS-TAS` (NBL Cairns v Tasmania, untimestamped).
- **Order rule.** The verifiably timestamped card takes the lower number.
- **Records.** The issued records are unchanged and keep their temporary headings as retired aliases. The record is Part 5 §"2026-09-26(a)".
- **Next ID: P-518.**
- **Extractor.** It maps the aliases to their canonical IDs. The dataset and RM-1 are unchanged: those rows carry no stated p.
- **Receipt.** `CONTROL_MANIFEST_2026-09-25-6.md`.

### 2026-09-25(e) — Rank 1 and Rank 2: the ranking model, the team baseline, oval references, settlement integrity

- **Ask.** A sport-by-sport review of sources and reasoning, to make Rank 1 and Rank 2 far more likely to win than lose, and a new probability model if one could be built.
- **Data fixes.**
  - The settled-row extractor was reading narrative columns: 17 rows had been graded the wrong way round and 55 dropped. P-514 was classed as NPB.
  - The dataset is rebuilt: 1,264 rows; 641 with p.
- **RM-1** (`tools/rank_model.py`; user-authorised `L-087` exception).
  - The model: logit(q) = −0.187 + 1.543·logit(p) − 1.127·[a +k.5 cushion outside baseball, hockey and soccer].
  - It beat the stated p on log loss in grouped CV and in four forward splits.
  - Ranking by q raised held-out top-two wins by +0.068 per card [+0.007, +0.128] and never lowered Rank 1 or Rank 2 in any forward split.
  - A per-sport/per-class challenger failed.
  - Controls: `C-RANK-MODEL`, `C-TOP2-QUALITY` (`SLATE_ADVISORY`).
- **TB-1** (`tools/team_baseline.py`).
  - A leak-free team-strength baseline, validated on 12 league-seasons plus 1,704 newly pulled NFL, AFL and NRL games.
  - It has resolution for sides in NBA, WNBA, NBL, NFL, AFL, NRL and EPL (5–19% Brier) and for NBA, WNBA and NFL totals; none in MLB or the NHL.
  - Control: `C-TEAM-BASELINE`.
- **References.**
  - The first NFL, AFL and NRL population rows, and the NFL key numbers.
  - Underdog-cushion cover rates by league (`BASE_RATES_REGISTER.md` §7.7). A small cushion on the weaker team covers 32–54%: the mechanism of M32.
  - `C-PLUS-CUSHION` amended.
- **Settlement integrity.**
  - The P-510–P-515 settlement had been script-typed. P-510, P-511 and P-514 lineup diffs were false; P-515's score was 36–20, not 36–14. Grades are unchanged.
  - New controls: `C-SETTLEMENT-FROM-FEED` and audit field `10n`.
  - P-514 is a `LINEUP_CLAIM_FALSE` process defect.
  - P-510–P-515 are imported into Part 5 §"2026-09-25(f)"; that mini log is archived; the next ID is P-516.
- **Sources.** Verified and admitted: ESPN NFL, AFL and NRL scoreboards; ESPN team schedules; the KBO English scoreboard; the NPB official score page. The NRL team schedule returns HTTP 500.
- **Audit.** New fields `RM`, `TB` and `10n`.
- **Sport files.** Each has a §"2026-09-25(e)".
- **Receipt.** `CONTROL_MANIFEST_2026-09-25-5.md`.

### 2026-09-25(d) — review of every settled log: calibration findings, construction tools

- **Dataset.** `research/settled_rows_2026-09-25/` extracts every graded row from Parts 1–5: 1,185 rows from 307 cards, 600 with probabilities from 149 cards. It reproduces the logged cohort figures.
- **Findings.**
  - Calibration overall is good: Brier 0.2249, slope 1.06, reliability 0.002. Skill is modest (resolution 0.019).
  - The skill sits at p ≥ 0.65 (80.3% won); 0.50–0.65 is coin-flip-grade (53.6%).
  - Non-baseball underdog cushions are over-confident: 17/40 at 0.642.
  - Soccer shows clear skill; MLB and basketball near-zero resolution; tennis, NFL/NCAA and AFL none.
  - Ranks #2–#4 are indistinguishable. Top-two joint failure equals independence.
- **Controls.** `C-PLUS-CUSHION` (CANDIDATE, audit field `PC`, M32), `C-DEPARTURE-LEDGER` (audit field `DL`), `C-TRACK-RECORD`, `C-LOW-RESOLUTION-BAND`, and the `SCORING_AND_VALIDATION.md` §14 review standard.
- **Tools.** `tools/card_math.py`: normal, negative-binomial, Poisson and Skellam queries, `no_zero` margins, push mass, exact joints, and the departure ledger. It reproduces the issued P-509 and P-500 probabilities. `tools/calibration_report.py`: reliability, Murphy decomposition, slope, card-cluster slices. A canonical settlement table format.
- **Tests.** `T-PLUS-CUSHION`, `T-TOTAL-DIRECTION-LEAGUE`, `C-LOW-RESOLUTION-BAND`; interim rows for `C-PROB-EXTREMITY` and `C-PHASE-VS-FULL-TOTAL`.
- **Receipt.** `CONTROL_MANIFEST_2026-09-25-4.md`.

### 2026-09-25(c) — repository hygiene, CI, current-rules summary, baseline skill check

- **Hygiene.** Untracked 16,142 files: two `node_modules` trees in `.codex_spreadsheet_tmp/`, a retired runtime's `node_modules`, `__pycache__`/`.pyc` and `.claude/settings.local.json`. They stay on disk. Added `.gitignore` and `.gitattributes` (CRLF checkout everywhere, so manifest hashes reproduce on any platform) and `LICENSE` (all rights reserved; third-party note). Removed three betting domains from the local permission allowlist. Fixed two literal-`\n` rendering bugs (README custody table; RULES_GENERAL header).
- **CI.** `.github/workflows/checks.yml` runs every test, `tools/repo_hygiene.py`, `tools/verify_manifest.py` and the strict card audit of the active mini logs on every push and pull request.
- **Tools.** `tools/verify_manifest.py`, `tools/make_manifest.py`, `tools/repo_hygiene.py`, `tools/skill_baseline.py` (with tests). `audit_card_controls.py` gains `--allow-empty` and field `BP`.
- **Docs.** `CURRENT_RULES.md` is the live operating summary and step 0 of the reading gate. `README.md` is rewritten as an overview and quickstart. `CONTRIBUTING.md` covers the branch/PR workflow, commit conventions and local checks.
- **Skill check.** `SKILL_BASELINE_LEDGER.md` and `C-BASELINE-SKILL`. The seed comparison of 29 decisions from 9 cards shows no demonstrated skill over a naive population baseline: card Brier 0.2461 v baseline 0.2360, interval [−0.059, +0.089].
- **Receipt.** `CONTROL_MANIFEST_2026-09-25-3.md`.

## Former README body (verbatim, as of 2026-09-25(b))

Current method: **MDS-2026.09.19-v4.3**, control revision **CR-2026.09.21-3**. All existing game logs remain **LEARNING_ONLY / NOT PERFORMANCE_ELIGIBLE**. This project records research forecasts, exact settlement evidence and testable model improvements in Markdown; no numerical model is fitted or validated yet.




<!-- THREE-SOURCE-TIME-GATE-2026-09-19-CR4 -->
## Universal event-verification gate — CR-2026.09.19-4 component (preserved under CR-2026.09.21-3)




Every new sports event now requires **at least three distinct reliable upstream source lineages**. Mirrors, syndicated copies, reposts, search-result snippets and generated summaries do not create independent verification.




Before issue or refresh, verify the official venue-local date/time and IANA timezone, then convert that exact instant to `Australia/Melbourne`, recording the correct **AEST/AEDT** label and any calendar-date rollover. User-supplied start times are estimates until independently verified.




Settlement requires **three independent reliable lineages** agreeing on the exact event/date, explicit terminal state and final result. A score without a terminal marker is insufficient; any credible current live/in-progress source or material source conflict blocks settlement. P-469 is the reference false-final incident that prompted this gate.




The executable preflight now enforces source-count/lineage diversity, event time-zone conversion and normal pregame state before a new card can pass.




## Cricket source-control implementation — 2026-09-21




**CR-2026.09.21-1** preserves the current forecasting method and CR-4 cross-sport gates while repairing cricket source retrieval.




- Separate `TOSS STATUS`, `STRIP STATUS` and `MATCH CONDITIONS STATUS`.
- Use field-owner match centres first for the toss; add verified board/competition/rightsholder video and sanctioned NV Play/board-branded Match Centre to the late-information ladder.
- Only named current-match P1–P5 sources in `RULES_CRICKET.md` §2 can establish today's strip. Previous same-venue matches, venue averages and ICC post-match ratings are context.
- A transcript and its underlying broadcast are one lineage. Identical/near-identical unusual pitch metadata across front ends is one suspected upstream feed until provenance proves independence.
- `AUTOMATED_PITCH_METADATA` cannot masquerade as an observed strip.
- `INSUFFICIENT_VENUE_HISTORY` is valid; no fabricated venue sample.
- Official dynamic pages are field-specifically stale when fresher reliable evidence proves the displayed state is outdated.
- Toss-window and final pre-issue refreshes are required.




See [Cricket rules](RULES_CRICKET.md) §2, [source register](DATA_SOURCE_REGISTER.md) §6A, [sources](SOURCES.md), [research guide](UPCOMING_GAME_RESEARCH_GUIDE.md), [implementation ledger](archive/audit_documents_implemented_2026-09-25/AUDIT_IMPLEMENTATION_2026-09-21.md), and [control manifest](CONTROL_MANIFEST_2026-09-21.md). This is an integrity/retrieval change; no predictive-lift claim is made.








## Current canonical rollover — 21 September 2026




Part 4 is closed at P-481. Part 5 (`PREDICTION_LOG_COMBINED_5.md`) is the active queue/next-ID authority; the rollover next ID is P-482. `GAME_LOG_STATUS_CURRENT.md` is the current state register. All current log material remains LEARNING_ONLY / NOT PERFORMANCE_ELIGIBLE.




## Historical state snapshot — 17 September 2026(c) *(superseded for active queue state)*




- Active canonical log remains [Part 4](PREDICTION_LOG_COMBINED_4.md). **Do not use this README to infer the next ID**; read the top Part-4 snapshot or the active mini-log reconciliation. P-372 remains reserved/unused.
- **No live event; 23 primary result/derivative handles plus 5 separate documentary/period follow-ups.** The top Part-4 snapshot is the sole queue/next-ID authority. The [status register](GAME_LOG_STATUS_CURRENT.md) provides the per-ID details.
- P-255-C05/P-256-C05 are **UNRESOLVED_PERIOD**. Whole-match corner counts do not prove their regulation Overs; existing audit handles -03/-04 are reopened. Other recorded rows remain unchanged.
- Corrected legacy scorecard: **477 rows, 114 cards, 273 W/204 L, mean 0.2265475891**. PRIMARY_SCORED subset: **136 rows, 33 cards, mean 0.246825**. P-344's mean is **0.283425**. These are descriptive legacy diagnostics, not improved-model results or calibration evidence.
- C-OU-GEOMETRY has **zero verified prospective cards** under the required timestamp/control-version join. Historical imports are development evidence.




## Audit and implementation - 2026-09-19




**Tested the bounce-back hypothesis empirically and it does not hold.** MLB 2026, 4,594 team-games and 108 starters: after a 0-run game teams score **0.102 runs BELOW** their own mean next time (95% CI [−0.456, +0.251]); top-10 offences behave no differently from bottom-10 (−0.126 vs −0.093); a starter's next-start ER after being hit for 6+ lands **−0.017** from his own average and his strikeouts do **not** spike (−0.070). Out-of-sample, shorter recency windows predict monotonically **worse** — last-1 RMSE 2.7677 against a flat league constant's 1.9844. New document [`RECENCY_AND_REBOUND.md`](RECENCY_AND_REBOUND.md) and control **`R-1`**: recent results revise an estimated *rate* through a named mechanism, never forecast a *deviation*.




- **New user directive implemented:** a loss **or push** on the card's highest-ranked over/under now triggers the same enhanced failure review as a Rank #1 loss (`METHOD.md` §7, logged as `TOP_OU_REVIEW`).
- **Social media tested directly, and it fails.** X: HTTP 200 login wall, 1,644 chars of visible text, zero post content; syndication lane 0 bytes; jina proxy 403 abuse-blocked. Reddit: interstitial, no JSON. Bluesky: API works but **6 of 6 sports handles failed identity** — `jeffpassan.bsky.social` is a squatter who posts *"I continue to not be Jeff Passan"*, `fabrizioromano.bsky.social` is a different Fabrizio posting in Turkish. New control **`S-1`**.
- **Press conferences (`S-2`):** admissible for availability, workload and role intent; never a signed adjustment to pace, efficiency or scoring rate.
- **Three structured lanes added instead:** MLB `hydrate=lineups` (distinguishes `LINEUPS_NOT_YET_PUBLISHED` from a `RETRIEVAL_MISS` — most prior flags were the former), `boxscore` `battingOrder`/`bench`/`bullpen`, and **debutant detection** via MLB `mlbDebutDate` and ESPN cricket `debuts[]`. A 6-day rookie batted 6th in `P-455` unflagged.
- **Cricket pitch-ladder drift repaired prospectively by CR-2026.09.21-1:** toss facts and exact-strip evidence now use separate ladders; preceding same-venue matches remain different-strip context unless reuse is confirmed; official video/NV Play are explicit late-information lanes; duplicate structured pitch feeds are one lineage; `INSUFFICIENT_VENUE_HISTORY` is legitimate.
- **One recorded success reclassified:** `P-453`'s Rank #1 rested on three-start form — the third-worst predictor measured. Directionally lucky, not validation.




[Recency & rebound](RECENCY_AND_REBOUND.md) · [Controls](CONTROLS.md) · [Sources](SOURCES.md) · [Forecast preflight manifest](FORECAST_PREFLIGHT_MANIFEST.md) · [Control manifest](CONTROL_MANIFEST_2026-09-19.md).




## Audit implementation




[Implementation ledger](archive/audit_documents_implemented_2026-09-25/AUDIT_IMPLEMENTATION_2026-09-17.md) · [Original model review](archive/audit_documents_implemented_2026-09-25/MODEL_REVIEW_2026-09-17.md) · Original evidence (`audit_2026-09-17_models/REVIEW_EVIDENCE.md`, not present in this repository) · Validation and control hashes (`audit_2026-09-17_implementation/VALIDATION.md`, not present in this repository).




The revision fixes integer push scoring, removes unsupported MLB run-line/push caps and fixed variance floors, corrects extra-inning completion logic, replaces overlapping-window pseudo-tests, permits declared hierarchical uncertainty, and prevents numerical row caps from contradicting a printed distribution. It preserves frozen issued predictions and appends settlement/score corrections. The old README's dated history is preserved in the before snapshot (`audit_2026-09-17_implementation/before/README_with_margin_band_addition.md`, not present in this repository); it is not current policy.




## Read first




| Document | Purpose |
|---|---|
| [METHOD](CORE.md#merged-method) | Single workflow, six-field forecast object, current authority and honesty rules |
| [Scoring and validation](SCORING_AND_VALIDATION.md) | Exact W/P/L/action conditioning, decision/event denominators, baseline comparison and prospective admission |
| [Controls](CONTROLS.md) | Compact current gate index and candidate dispositions |
| [General rules](RULES_GENERAL.md) | Detailed gate definitions and historical origins; METHOD replaces repeated presentation lists |
| Relevant RULES sport file and competition file | Sport-native exposures, state transitions, endpoints and source requirements |
| [Sources](SOURCES.md) / [full source register](DATA_SOURCE_REGISTER.md) | Field-owner routes, availability and numerical admission requirements |
| [Learning register](archive/consolidation_2026-11-07/archived/LEARNING_REGISTER.md) | Historical observations, current dispositions and prospective manifests |




## Numerical model work




| Document | Purpose / real state |
|---|---|
| [Numerical program](NUMERICAL_PROGRAM.md) | MLB A0/A1 first, soccer phase/full-match second; one stage/publication sequence |
| [Implementation recipes](MODEL_IMPLEMENTATION_RECIPES.md) | Executable empirical/count/scoring/phase/extra-state primitives and sport-specific estimation specifications inside Markdown |
| [H0 dataset card](H0_DATASET_CARD.md) | Restored root dependency; schema and source/time-join gates; NOT BUILT / NOT QUALITY-APPROVED |
| [Numerical model register](NUMERICAL_MODEL_REGISTER.md) | Existing models plus explicit tennis/union scopes; all NOT FIT; M0/M1 retired; advanced models dormant |
| [Training specification](NUMERICAL_TRAINING_SPEC.md), [model/data specification](MODEL_AND_DATA_SPEC.md), [algorithm portfolio](ALGORITHM_PORTFOLIO_AND_EVALUATION.md) | Detailed design reference under the current method, scoring specification and numerical program |
| [Base-rates register](PARAMETERS.md#part-c-base_rates_register) | Historical reference estimates with populations and provenance; never universal matchup limits |




The user has authorized the audit implementation and asked for improvements within Markdown as far as possible. No new permission gate is imposed on this work. Real data admission, fitting, held-out comparison and future prospective shadow cannot be claimed as completed by writing their specifications. No external data was pulled or fitted for this implementation. The supplied calculation tests are synthetic correctness checks, not measured prediction gains.




## Canonical custody




| Part | Coverage | Custody |
|---|---|---|
| [Part 1](PREDICTION_LOG_COMBINED.md) | P-001–P-271 | Closed; settlement corrections only, including reopened P-255/P-256 period questions |
| [Part 2](PREDICTION_LOG_COMBINED_2.md) | P-272–P-332 | Closed; nine inherited primary follow-up handles |
| [Part 3](PREDICTION_LOG_COMBINED_3.md) | P-333–P-423; P-372 reserved | Closed; 13 primary follow-up handles |
| [Part 4](PREDICTION_LOG_COMBINED_4.md) | P-424–P-481 | Closed at P-481; historical custody and unresolved follow-up handles remain tracked in the status register |
| [Part 5](PREDICTION_LOG_COMBINED_5.md) | P-482 onward | **ACTIVE queue / next-ID authority** |




The [current status register](GAME_LOG_STATUS_CURRENT.md) supersedes dated status indexes for current questions. Older component logs, archived mini variants and dated audits remain evidence; they do not create extra forecasts or new instructions. Preserve canonical IDs and temporary aliases. Follow [external-log workflow](EXTERNAL_LOGGING_WORKFLOW.md) for variant discovery, reconciliation and archival.




## Complete Markdown recording




Record every substantive change, source status, lesson, forecast, settlement correction and validation result in Markdown. Preserve issued records and immutable archival copies. Do not invent missing probabilities, lineups, timestamps or model outputs. Odds and market analysis never enter the SPORTS_ONLY / MARKET_BLIND forecast. Missing validated probabilities or required prices/terms means **NO VALUE DETERMINABLE**.




<!-- DEEP-RESEARCH-IMPLEMENTATION-2026-09-19-V42 -->
## Deep-research implementation — 19 September 2026




This revision makes the project **strictly market-independent at prediction time** and converts the audit findings into blocking controls.




- **Hard source firewall:** sportsbook/bookmaker material, odds aggregators, betting previews/picks/tipsters, prediction-market sentiment, fantasy/DFS projections/rankings/ownership/start-sit advice, and secondary material derived from those sources are **PROHIBITED as predictive evidence**. RotoWire, RotoGrinders and FPTrack are explicitly prohibited. They may only be used as discovery pointers to an upstream valid source; if the upstream fact cannot be recovered, the fact is `UNAVAILABLE`.
- **Threshold quarantine:** a user-supplied total/spread/alternate line is contract metadata only. It is kept out of priors, features, model inputs, scenario weights, calibration and narrative direction until the independent sports-outcome distribution has been frozen. Only then is the line queried.
- **Point-in-time provenance:** every material predictive fact records source class, field owner, upstream lineage, publication/first-known time, retrieval time, cutoff compatibility and freshness. Mirrors that share one upstream feed count as one lineage.
- **Fail closed:** contaminated source, post-cutoff fact, stale critical state, missing lineage, line leakage, postgame leakage or method/control-version mismatch blocks a normal forecast rather than merely lowering confidence.
- **Distribution-first evaluation:** future numerical builds are evaluated with distribution scores (CRPS/RPS/log score where applicable), W/P/L Brier/log loss, RMSE/MAE, interval coverage/width and calibration diagnostics, with chronological event-grouped validation. Hit rate and Rank@k remain secondary diagnostics.
- **No performance claim from documentation changes:** these controls are expected to reduce leakage and false confidence, but no accuracy improvement is claimed until a frozen out-of-sample/prospective comparison demonstrates it.




Executable gate: [`prediction_preflight.py`](prediction_preflight.py). Full rationale and implementation record: [`archive/audit_documents_implemented_2026-09-25/AUDIT_IMPLEMENTATION_2026-09-19.md`](archive/audit_documents_implemented_2026-09-25/AUDIT_IMPLEMENTATION_2026-09-19.md).




## Final implementation synchronization — CR-2026.09.19-3




CR-3 is a **control/read-back synchronization revision**, not a new forecasting method. It removes stale active references to v4.1/v0.4 and obsolete hard-coded next-ID state, aligns the preflight schema/executable with the current authority, and records a fresh control-file receipt. Forecasting semantics remain MDS-2026.09.19-v4.2.




This synchronization does **not** establish predictive skill. H0 remains not built/quality-approved and no numerical model has been fitted, calibrated, held-out validated or prospectively promoted.




<!-- ALL-SPORTS-AUDIT-RECONCILIATION-2026-09-21-CR2 -->
## All-sports historical-audit reconciliation — CR-2026.09.21-2




[`archive/audit_documents_implemented_2026-09-25/AUDIT_RECONCILIATION_ALL_SPORTS_2026-09-21.md`](archive/audit_documents_implemented_2026-09-25/AUDIT_RECONCILIATION_ALL_SPORTS_2026-09-21.md) is the current supersession/duplication ledger for historical audit findings across baseball, cricket, soccer, basketball, AFL/AFLW, rugby league, rugby union/sevens, American football, ice hockey and tennis. It prevents an older finding from being reintroduced after later evidence rejected or narrowed it, and prevents an already-implemented finding from being double-counted.




This reconciliation does not claim improved prediction accuracy and does not complete empirical tasks by documentation. H0 remains not quality-approved; no numerical champion is promoted; non-MLB rebound/recency magnitudes remain un-derived; and historical settlement/documentary gaps remain separate operational work.








## All-sports live-rule cleanup — CR-2026.09.21-3




CR-3 removes residual active wording that conflicted with the CR-2 supersession ledger, synchronizes the active log to Part 5 / P-482, and aligns the preflight control revision. Current analysis is distribution-first; rejected historical shortcut rules remain provenance only. This is a governance/consistency correction, not a predictive-lift claim.


<!-- CONSOLIDATED-MINI-LOG-IMPORT-2026-09-23 -->
## Consolidated mini-log import — 23 September 2026

- Four mini-log files were consolidated, settled and imported to Part 5 §"2026-09-23(c)":
  - **P-489**: the 22 Sep game 24, DeNA 7–3. Rank #1 Under 6.5 lost; `TOP_OU_REVIEW`.
  - **P-491**: Orix 1–0; both top rows won.
  - Two temporary-ID records: the NBL card and a previously unregistered WNBA card, which both claim **P-487**. P-487 is held.
- The P-489 "R1" was a **different game** (23 Sep game 25) and is now `TMP-20260923-NPB-CHU-DB-G25`.
- Live records (TMP-G25, P-493, P-494) were carried unsettled to the new active mini log, `Mini logs (to be sent to actual log later)/Mini Prediction Log - P-495 onward - 2026-09-23/`.
- The consolidated log is archived at `archive/mini_logs/Mini Prediction Log - P-487 to P-494 CONSOLIDATED - 2026-09-23/`.
- Content receipt: [CONTROL_MANIFEST_2026-09-23.md](CONTROL_MANIFEST_2026-09-23.md). Method and control revision are unchanged (MDS-2026.09.19-v4.3 / CR-2026.09.21-3).
- Everything remains LEARNING_ONLY / NOT PERFORMANCE_ELIGIBLE.


<!-- AUDIT-2026-09-24F -->
## Verification audit of the P-495–P-508 import — 24 September 2026(f)

**Scope.**
- A peer session settled TMP-G25 and P-493–P-508 at 22:47 AEST (`cb95acd`).
- This pass re-verified every final against field-owner or structured feeds and checked every causal claim against the real process record. Full record: Part 5 §"2026-09-24(f)".
- **P-509 (NBL, Perth v Adelaide) was live throughout and is not settled**, per the operator's instruction. It stays in the active mini log `Mini logs (to be sent to actual log later)/Mini Prediction Log - P-509 onward - 2026-09-24/`.

**Finals and grades.** All 17 finals are right. **One grade pair was wrong**: P-496 Vasa +0.5 is now a WIN and Marek −0.5 a LOSS, because the ITF draw sheet gives 15–15 games.

**The peer's process record was largely invented.** Linescores, decisions, goal types, goalies, quarter lines, coaches and game IDs were written rather than read. For example, TMP-G25 went 12 innings, not 9, and P-503 had no empty-net goal. The six single-game rules built on those narratives are **withdrawn or demoted**:
- doubleheader-G1 deflation: 2026 G1 P(total ≤ 7) is 0.435 (n=23) against 0.427 for other games;
- derby Under suppression: P-508's margin came from 4/41 three-point shooting;
- "dual run-line arbitrage": a mechanical cover, since both opposite +1.5 rows win in any one-run game (27.6%);
- FIBA qualifier pace;
- the clay handicap cap;
- NHL pre-season asymmetry.

**The biggest real defect is at issue time.** In 5 of the 7 cards that could be checked, the printed "reported/confirmed" lineups were wrong. P-501's Rank-1 Over was built on a Baltimore lineup of which only 2 of the 9 named players started. Two losing MLB Overs also printed the wind as blowing out when the official record says it was blowing in.

**Controls added.** All are integrity, measurement or retrieval controls; none is a forecasting coefficient: `C-PROCESS-RECORD-PROVENANCE`, `C-LINEUP-DIFF` with S-1 Rev 2 receipt enforcement, `G-L22(c) COVERING_PAIR`, `C-SUMMARY-FROM-CARD`, `C-PROMOTION-RECEIPT`, and MLB gamefeed weather at freeze.

**Where to look.** The descriptive batch record, the verified source lanes and the base rates are in Part 5 §(f) part M, `DATA_SOURCE_REGISTER.md` §"2026-09-24(f)" and `BASE_RATES_REGISTER.md` §5. Everything remains **LEARNING_ONLY / NOT PERFORMANCE_ELIGIBLE**.


<!-- AUDIT-CLOSURE-2026-09-25 -->
## Audit closure and archive — 25 September 2026

**Every audit's implementable recommendations are now in the governing files, and the audit documents are archived.** The 15 audit documents (2026-09-05 to 2026-09-23) moved to [`archive/audit_documents_implemented_2026-09-25/`](archive/audit_documents_implemented_2026-09-25/). Their index and item-by-item receipt is [`AUDIT_CLOSURE_LEDGER_2026-09-25.md`](archive/audit_documents_implemented_2026-09-25/AUDIT_CLOSURE_LEDGER_2026-09-25.md).

**What was still missing** came mainly from three sources:
- the 2026-09-22 cohort audit, whose mapping had never been written in;
- the 2026-09-23 read-only audit, items 4–10;
- the propagation of the 2026-09-24(f) controls.

**Key changes:**
- cricket phase totals by innings order;
- the tennis benchmark as a blocking precondition, and matchup holds from serve × return;
- the METHOD probability-wording contradiction resolved;
- `COVERING_PAIR` and settlement-integrity labels;
- the recurring-mistake registry (M1–M30) now in-repo;
- the audit script repaired (it had silently truncated issue-time cards) and extended;
- a preflight `participants` object.

**Still open** (empirical, not documentable): the H0 dataset, chronological fits, prospective shadow, ~~non-MLB `R-1` magnitudes~~ (derived for five competitions in the 2026-09-25(b) research pass, below) and every TESTING manifest. These are tracked in `NUMERICAL_PROGRAM.md`, `H0_DATASET_CARD.md` and `LEARNING_REGISTER.md`.

**Custody:**
- P-509 settled (Part 5 §"2026-09-24(g)").
- P-484–P-486, P-488 and P-492 imported verbatim (Part 5 §"2026-09-25(a)").
- Active mini log: `Mini logs (to be sent to actual log later)/Mini Prediction Log - P-510 onward - 2026-09-25/PREDICTION_MINI_RUNNING_LOG_P510_ONWARD.md`.
- Next ID: **P-510**.
- Control receipt: [`CONTROL_MANIFEST_2026-09-25.md`](CONTROL_MANIFEST_2026-09-25.md), superseded the same day by `CONTROL_MANIFEST_2026-09-25-2.md` (below).
- Everything remains **LEARNING_ONLY / NOT PERFORMANCE_ELIGIBLE**.

<!-- RESEARCH-2026-09-25 -->
## Research pass — 25 September 2026(b)

**Question asked:** what else can be implemented to improve future results? **Answer, in short:** the recurring losses of the last cohorts were mostly *retrieval* failures (lineups, weather, invented process records) and *uncalibrated widths*, not missing model sophistication. This pass therefore did two kinds of work.

**1. Derived the base rates the framework had marked `NOT_YET_DERIVED`,** from population data rather than the log's own cards.
- **Recency (`R-1`) in five more competitions** (NBA, WNBA, NBL, NHL, EPL) — [`RECENCY_AND_REBOUND.md`](RECENCY_AND_REBOUND.md) §7. There is no rebound anywhere. The previous game is the worst predictor in 6 of 6 competitions, 18–40% worse than the league average. In basketball, the opponent's defence to date is worth more than any recency window.
- **Reference rates** — [`BASE_RATES_REGISTER.md`](PARAMETERS.md#part-c-base_rates_register) §7:
  - league totals, margin bands, quarter shapes and width benchmarks;
  - NBL early season **−8.5** and WNBA early season **+6.5** points (three seasons each, opposite signs);
  - the WNBA 2026 regime shift of **+10.7** points;
  - the NHL empty-net structure (73% of two-goal wins) and preseason rates;
  - EPL first-half goals and corners;
  - WTA/ATP total-games and games-handicap conditionals, which close the recorded WTA gap;
  - all 30 MLB parks and first-five-innings rates.
- **Width check** of the 2026-09-24 cohort: basketball total widths ran about 39% too narrow (mean z² 1.93, n = 7).

**2. Built and wired the controls that act on it.**
- [`receipts.py`](receipts.py) prints freeze and settlement receipts with endpoints: MLB lineups, weather and probables; NHL goalies and empty-net goals; ESPN starters and DNPs; the regulation score; and the `C-LINEUP-DIFF` lines. It replays the settled P-500, P-503, P-504 and P-506 facts exactly. Tests: [`test_receipts.py`](test_receipts.py), 17.
- The controls themselves are in [`RULES_GENERAL.md`](RULES_GENERAL.md) §"2026-09-25(b)":
  - `C-WIDTH-BENCHMARK` (disclosure);
  - `C-WIDTH-Z` (measurement; prospective manifest in `LEARNING_REGISTER.md`);
  - `C-RECEIPT-TOOL`;
  - early-season and regime references;
  - the `R-1` one-game corollary;
  - tennis `C-HCP-COHERENCE`.
- The sport files each have a §"2026-09-25(b)"; the research guide and logging workflow have new checklist steps.
- `audit_card_controls.py` gained fields `WB`, `HC` and `10z`, and a settlement-key fix. Tests: 70 in total.
- Registry item **M31** was added: width chosen without a reference.

**None of this moves a probability, centre, width or rank by itself.** Everything is disclosure, measurement or retrieval, and no coefficient was fitted from the log (`L-087`).
- Queries, scripts and results: [`research/base_rates_2026-09-25/`](research/base_rates_2026-09-25/README.md).
- Custody: the stray root `PREDICTION_MINI_RUNNING_LOG_P474_ONWARD.md` was checked and moved intact into its archive folder.
- Control receipt: [`CONTROL_MANIFEST_2026-09-25-2.md`](CONTROL_MANIFEST_2026-09-25-2.md).


<!-- IMPLEMENTATION-2026-10-01-I1 -->
## 2026-10-01 - user-authorized prediction, source, archive and operating overhaul

Method MDS-2026.10.01-v7.0; control CR-2026.10.01-I1; scoring SCV-2026.10.01-v3. The user's instruction authorizes code, data, probability-model and process changes and supersedes conflicting older Markdown-only implementation restrictions. Issued forecasts and original numerical research outputs remain frozen.

Implemented versioned EPL coherent-result and NBL chronological residual-width candidates, family-level chronological diagnostics, population and strong comparators, pinned baseline definitions and complete model dependency/runtime receipts. All four versions remain SHADOW_ONLY; development evidence does not qualify a live model. Totals/BTTS have not passed every comparator gate. No claim is made that the new candidates outperform their original numerical models.

Added retained source-body fetching/receipts, a fifteen-route registry, immutable daily snapshots, full fixture coverage, model-only shadow freezes and diagnostic grades. Implemented evidence-derived qualification, exact native identity/endpoint checks, audited lineage requirements, immutable universe registration, journaled issuance/recovery, append-only settlement revisions and persistent scoped pilot decisions. Numerical issuance remains closed until actual qualification evidence exists.

Normalized the 522-card historical view into 2,004 learning-only contracts without inventing baselines or cutoffs. Added sports-only EPL/NBL CSV views. Rebuilt the canonical archive with conservative labels, explicit missing coverage, source-body validation and journaled official-source corrections; 20,943 header-only files remain unfilled rather than falsely complete. Restored meaningful behavior to thirteen former empty archive helpers.

Full offline suite: 107 passed in 64.39 seconds. Archive and custody acceptance passed. Three new NBL shadows were frozen in the first integrated daily run; no live card was issued and P-523 remains next. Current rules, schemas, prompts, verification instructions and freeze receipt are consolidated. The comprehensive implementation/evidence and remaining operating plan is [IMPLEMENTATION_2026-10-01.md](IMPLEMENTATION_2026-10-01.md).


<!-- SETTLEMENT-AUDIT-20261001 -->
## 2026-10-01 — all-log settlement and learning reconciliation

Inventoried522historical slots plus one manual claim; reviewed115historicalIDs and the manual claim. Added34exact-endpoint diagnostic grades on8cards/claims,455documentarysource-pointer recoveries, five shadow dispositions,49append-only legacy correction fields, and dated status/learning/Part6/mini-log appends. No certified prospective settlement, operatorVOID, canonical issue, model coefficient or rank change. Original forecast cores/source bytes/normalized views/shadows remain unchanged. Exact source receipts, unresolved cases and reproducible readback: `research/verification/settlement_2026-10-01/REPORT.md`.

## Fifteen experiment measures — 2026-10-05

Implemented source-bound target/feature protocols, proper probability and distribution measures, paired block uncertainty, fifteen-comparison handling, separate-pilot power planning, immutable evaluator/model/runtime locks, actual-time capture and complete cohort accounting. Added per-experiment next steps and regression checks. Preserved all fifteen hypothesis texts, original forecasts, canonical IDs and model-build bytes. No new experiment result or qualification is asserted.

## 2026-10-09 prediction repairs (v8.4 / R4 / SCV-v5)

Training-only league profiles and consistent unconditional winner evaluation replace the leaking/conditional v1 comparisons. Native game IDs preserve doubleheaders, and NHL training uses regulation scores reconstructed only from explicit OT flags. Versioned `runtime_h0_v2` receipts retain exact forecast rows; a saved engine-plus-joint-winner-calibrator pipeline is now used by default for supported regular-season candidate requests, with endpoint, team, cutoff and build-time guards. The scoreboard separates missing gates and preserves missing probabilities. Windows path and pending-mini test custody failures are fixed. Historical forecasts, original v1 receipts, source archives and admissions remain unchanged. All new models remain SHADOW_ONLY.


## 2026-10-16 - Explicit model-available and model-absent recording paths

EDITORIAL clarification of RETAIN-v1; MDS-v17.0 / CR-2026.10.16-R1 / P-v17.0, formats and numerical policy unchanged. Both paths produce the reconciled permanent P-ID and running-log card. Supported ML/RL remains usable; missing sport-specific models never suppress ID assignment or recording. Canonical import preserves the same ID and honest import status. No new game or settlement allocated. [Implementation and checks](research/verification/framework_change_2026-10-16-2/IMPLEMENTATION.md).


## 9 November 2026 - source field observations and execution guides

Supplement the owner’s v24.10 without changing its model separation or learning-log schemas: 36 new exact pregame URLs (175 rows total), 64 competition-route additions (300 total), 43 field/index observations with four reference-only samples, and consolidated dated access checks. Add the social/source-cycling/per-metric history playbook, three blank companion templates, mini/review/ML guide and source-sweep report. Record two open custody items and eleven generated rank/view reporting conflicts across seven settled cards; nine permanent corner closures stay closed. No runtime, original log, grade, model release or prediction-method change. [Report](research/verification/source_sweep_2026-11-09-1/REPORT.md).


## 9 November 2026 - neighbouring-record chronology clarification

Owner chronological instruction binds P126 to the intended28August slot between125 and127 and P418 to midSeptember (working14September), excluding unrelated June/July evidence. Add hash-bound neighbouring source extracts and a narrowed current queue; preserve issued originals, actual-start uncertainty, sporting grades and permanent closures. [Report](research/verification/historical_chronology_2026-11-09-1/REPORT.md).


## 9 November 2026 ·historical gap closure and reporting repair

Owner-directed closure of P126/P418 at explicit evidence limits; three missing-evidence VOID rows become terminal UNATTAINABLE, while P418 custody and P523 undefined proposition close without scored trials. Dates distinguish intended, secondary and verified event evidence. Preserve all original probabilities/ranks, Part 1–8 bytes, the Part 9 prefix and the nine permanent closures. Recover 54 literal propositions; retain P157 no-action exclusions. Replace seven cards' lossy rank aggregates with 72 hash-bound diagnostic view/contract rows and exclude non-scorable records from scored summaries. No model, framework prediction method, promotion or learning-store row changes. [Evidence, full sweep and verification](research/verification/historical_gap_resolution_2026-11-09-1/REPORT.md).

The legacy `ml cards` calibration reporter now reads the shared effective view, refuses unmatched revisions/input drift, and records every source input. All four P509 learning-only rows remain diagnostic. No saved model-shadow output is overwritten.


## 2026-11-11 - v24.14 / CR-2026.11.11-R2

Implemented the eighteen owner-requested integrity fixes: immutable native-event manifests, source-collector reviews, exact contract and requirement coverage, clock/horizon and finite probability guards, full receipt verification, dependency-bound five-lane intake/corrections, lease-held byte-preserving mini append and research-only retention, learning/ledger/card binding, exact-scope history and explicit cricket samples, simulator admission, complete upload files, exact paired experiment and real feature-readiness reporting. Preserved the unpublished draft and retained development-output provenance. Added adversarial and end-to-end lifecycle/cohort tests. No historical card, grade, ID, feature or source time is fabricated; no model promoted. Full explanation: research/verification/framework_change_2026-11-11-2/IMPLEMENTATION.md.
