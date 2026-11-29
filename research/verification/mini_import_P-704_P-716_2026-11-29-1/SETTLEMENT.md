# Mini settlement · MINI202611257E4F4FBD, MINI20261129FROS7B21, MINI20261129T0949A · P-704 to P-716 (mini-settlement-10)

<!-- SETTLEMENT-FORMAT: mini-settlement-10 -->
**Settled:** 2026-11-29T20:30:00+11:00 · **Framework:** MDS-2026.11.23-v29.4 / CR-2026.11.23-R2 / SCV-2026.11.18-v20 / P-2026.11.23-v29.4 (settlement); the v29.5 rules released in the same change apply to new cards only · **Authority:** `LOCAL_WORKING_TREE`, branch `settle/minis-2026-11-29` from `main` `16b40c070`.
**Cards were written under:** MDS-2026.11.23-v29.4 (main `16b40c070`). They are settled on their own frozen contracts; no v29.5 rule is applied to them retroactively.

**Frozen originals (FROZEN_SOURCE, recorded before any settlement text):** pulled byte for byte on 29 November 2026 from `origin/forecast-seals` at `18ecefc8f` (16 registered requests, 11 sealed cards, seal ledger rows) and `origin/card-drops` at `cd69c8caa` (11 card drops, 3 check drops). The owner-supplied running logs are archived beside them under `received/`. Every file has bytes, SHA-256 and source ref in its mini's FROZEN_MANIFEST.csv: [7E4F4FBD](../../../archive/settled_minis_2026-11-29/MINI202611257E4F4FBD/FROZEN_MANIFEST.csv) (59 files), [FROS7B21](../../../archive/settled_minis_2026-11-29/MINI20261129FROS7B21/FROZEN_MANIFEST.csv) (11 files), [T0949A](../../../archive/settled_minis_2026-11-29/MINI20261129T0949A/FROZEN_MANIFEST.csv) (23 files). Per-card core bytes and hashes: [FROZEN_SOURCE.csv](FROZEN_SOURCE.csv).
**Supplied-log check:** the 7E4F4FBD log pasted with the request (`PREDICTION_MINI_RUNNING_LOG_MINI202611257E4F4FBD.md`, 45,629 B, SHA-256 `6289c17c…`) stops at G0008. A later copy in the owner's Downloads (`… (1).md`, 51,137 B, SHA-256 `775b2519…`, saved 29 Nov 19:04) has the same prefix plus the G0009 card pointer and a G0007 research-only addendum. Both are archived; GitHub holds the G0009 sealed card and the G0010 registration. The T0949A file is a summary export, not a mini-log-10 file; it has no card bytes.
**Source growth check:** rechecked at 2026-11-29T19:30 AEDT: no drop or seal under these three keys after the refs above.
**Inventory:** 16 registered requests. 13 cards with full bytes, all settled: 11 sealed (7E4F4FBD G0002, G0003, G0005–G0009; FROS7B21 G0002; T0949A G0001, G0003, G0004), 1 check-only (7E4F4FBD G0004) and 1 local-only card (FROS7B21 G0001). 1 summary-only record settled descriptively without an ID (T0949A G0002). 2 requests with no card: 7E4F4FBD G0001 (NO_FORECAST, outcome exposure) and G0010 (no card).

## Executive summary

- **Games settled and imported:** 13 events, **P-704 to P-716**, **54 contract rows**: 26 WIN, 26 LOSS, 0 PUSH, 0 VOID, **2 UNRESOLVED** (both sides of the Heat 6-over line on P-705).
- **Descriptive slot counts (13 cards):** Rank 1 **5W / 7L** (1 unresolved); Rank 2 **7W / 6L**. Sealed cards only (11): Rank 1 4W / 6L (1 unresolved), Rank 2 6W / 5L. Both top-two picks won on 2 of 13 cards (P-707, P-713).
- **Card-mean Brier:** mean 0.263 (`d = -0.0130` against a constant 0.5); sealed cards 0.2624 (`d = -0.0124`). Descriptive only; the cards on average scored slightly worse than a coin flip.
- **Summary-only record (no ID):** T0949A G0002 Pacers @ Bulls: Bulls +2.5 (60.68%) WIN, Over 230.5 (61.29%) LOSS. Retained until the chat supplies the original card.
- **Track P:** no game qualifies yet. First play is unverified on all 11 sealed cards; three (P-707, P-708, P-715) were sealed after the scheduled start. Outcomes are in `research/one_chat/outcomes/2026-11-29-1/OUTCOMES.csv`.
- **Deep loss reviews:** **13 registered reviews** (`DLR-2026-11-29-001` to `013`), joint sections for P-704 and P-708, and one prose review for the summary-only record.
- **Pattern:** `UNMEASURED_AVAILABILITY_PRICED` gains three games (P-711, P-715, P-716). The registered group (class `UNFITTED_ANALYST_ADJUSTMENT`) now has 7 reviews on 5 games, and P-711 is recorded under `LATE_INFORMATION` (alias `STALE_AVAILABILITY_REPORT`). `NO_DIRECTION_RANKED` (class `WEAK_SLATE_FORCED_RANK`) reaches 3 games (P-704, P-706, P-708) and is routed to prompt 8. In two of them (P-711, P-716) the card's own printed scenarios said the lean depended on players it priced as available. This is the main input to the v29.5 rules (AVAIL-SIZE, AVAIL-LATE).

## Local identity and canonical handoff

LOCAL_ID_MAPPING: each settled key keeps `LOCAL-<card key>` and its native identity. The prompt-4 import in this same session assigned P-704 to P-716 in scheduled-start (UTC) order ([LOCAL_ID_MAPPING.csv](LOCAL_ID_MAPPING.csv), [ALL_RECORD_MAPPING.csv](ALL_RECORD_MAPPING.csv)). The settlement text itself records NOT_ASSIGNED / PENDING_PROMPT_4_IMPORT until the import.

## Source discovery, corroboration and reuse register (EXH-v1 / SRC-ALT-v3)

Information completion: **INFORMATION_INCOMPLETE**. Every final and every grade but one label is closed; the Heat 6-over score (P-705 L2) and actual first play on every card are open.

Every URL was checked with `ml.source_audit` and fetched only through `ml.source_access.fetch_bytes` (script reader). Captures are byte-exact outside the repository under `one_chat_captures/2026-11-29-1/` with `ATTEMPTS.csv`; every attempt is in [SOURCE_SEARCH_ATTEMPTS.csv](SOURCE_SEARCH_ATTEMPTS.csv). Script-blocked hosts were not opened: `www.basketball-reference.com`, `www.hockey-reference.com`, `www.cbssports.com`, `www.nba.com`, `www.skysports.com`, `crickettimes.com`, `www.cricbuzz.com` (`BLOCKED_FOR_AI`), `www.espncricinfo.com` (`RULES_UNKNOWN`). StatMuse was the first lineage for every NBA and NHL game and the score check for the Serie A game; StatMuse has no college basketball pages (404), so Fox Sports and the clubs were used there. Fox Sports pages carry price fields; only score fields were read, and none are recorded. A further attempt to read undocumented Cricket Australia data paths was refused by the session's permission check and was not retried.

| Source ID | URL | Fields | Capture SHA-256 |
|---|---|---|---|
| SRC-20261129-1-P-704-1 | https://www.foxsports.com/college-basketball/sam-houston-bearkats-vs-washington-state-cougars-nov-24-2026-game-boxscore-270306 | Fox Sports game page: SHSU 33-40=73; WSU 35-45=80 (halves sum) | `5acbe065767024ce…` |
| SRC-20261129-1-P-704-2 | https://wsucougars.com/sports/mens-basketball/schedule/2026-27 | Washington State schedule (club): final score corroboration | `8e4a6fde02b3d0e2…` |
| SRC-20261129-1-P-705-1 | https://apiv2.cricket.com.au/web/views/scorecard?fixtureId=40653&jsconfig=eccn%3Atrue&format=json | Cricket Australia scorecard data: Heat 137/8 (20.0 ov, batting first after winning the toss); Renegades 138/7 (20.0 ov). Heat FOW 1-7 (1.2), | `404d9286441dc1f3…` |
| SRC-20261129-1-P-705-2 | https://sportsguff.com/scorecard/women-s-big-bash-league-2026-27/melbourne-renegades-women-vs-brisbane-heat-women-33rd-match | sportsguff scorecard summary: final score corroboration | `22a1b5f498edaac3…` |
| SRC-20261129-1-P-706-1 | https://www.statmuse.com/nhl/ask/hurricanes-vs-lightning-box-score-november-25-2026 | StatMuse box score: final score | `1f4c5fa18177c3dc…` |
| SRC-20261129-1-P-706-2 | https://www.foxsports.com/nhl/carolina-hurricanes-vs-tampa-bay-lightning-nov-25-2026-game-boxscore-44943 | Fox Sports box score: period scores: CAR 0-0-3=3; TB 0-1-0=1 (period sum) | `74c3fd42bfbd6a11…` |
| SRC-20261129-1-P-707-1 | https://www.statmuse.com/nhl/ask/canadiens-vs-avalanche-box-score-november-25-2026 | StatMuse box score: final score | `5e084c0be51410ba…` |
| SRC-20261129-1-P-707-2 | https://www.foxsports.com/nhl/montreal-canadiens-vs-colorado-avalanche-nov-25-2026-game-boxscore-44951 | Fox Sports box score: period scores: MTL 0-0-0=0; COL 1-3-2=6 (period sum) | `b56f499ef04f134e…` |
| SRC-20261129-1-P-708-1 | https://www.statmuse.com/nba/ask/spurs-vs-trail-blazers-box-score-november-25-2026 | StatMuse box score: SAS 35-22-30-24=111; POR 38-22-24-32=116; box SAS 39x2+10+23=111, POR 37x2+19+23=116 | `1720c66288e500c2…` |
| SRC-20261129-1-P-708-2 | https://www.foxsports.com/nba/scores?date=2026-11-25 | Fox Sports NBA scores 25 Nov (score fields only): final score corroboration | `3bcf84b37ede32a3…` |
| SRC-20261129-1-P-709-1 | https://www.cricket.com.au/news/4615413/match-report-australia-england-3rd-t20i-jamie-overton-stats-highlights-latest-news | Cricket Australia match report: Australia 108 all out (16.5 ov, batting first; England won the toss and bowled); 2-64 after the 6-over Power | `15db4e736168e348…` |
| SRC-20261129-1-P-709-2 | https://apiv2.cricket.com.au/web/views/scorecard?fixtureId=40182&jsconfig=eccn%3Atrue&format=json | Cricket Australia scorecard data (same owner): final score corroboration | `911108e0309ce759…` |
| SRC-20261129-1-P-710-1 | https://www.foxsports.com/college-basketball/western-kentucky-hilltoppers-vs-illinois-fighting-illini-nov-27-2026-game-boxscore-266943 | Fox Sports game page: WKU 43-33=76; ILL 56-60=116 (halves sum) | `25cf02a531318b67…` |
| SRC-20261129-1-P-710-2 | https://fightingillini.com/game-center/29439 | Illinois game center (club); WKU schedule agrees: final score corroboration | `9dba4b2b0ec18d02…` |
| SRC-20261129-1-P-711-1 | https://www.statmuse.com/nba/ask/heat-vs-knicks-box-score-november-27-2026 | StatMuse box score: MIA 31-29-26-22=108; NYK 21-23-35-26=105; box MIA 39x2+11+19=108, NYK 37x2+8+23=105 | `f134e0c7ed1f40a1…` |
| SRC-20261129-1-P-711-2 | https://www.foxsports.com/nba/scores?date=2026-11-27 | Fox Sports NBA scores 27 Nov (score fields only): final score corroboration | `9c3aace4fa87e201…` |
| SRC-20261129-1-P-712-1 | https://www.fotmob.com/matches/frosinone-vs-parma/3bs0pu | FotMob match: HT 0-0; FT 3-0 (Bobcek 55, 61; third goal 79); corners 10-5=15 (first half 4-4, second half 6-1; sum check) | `d064c29124bcaa5f…` |
| SRC-20261129-1-P-712-2 | https://www.statmuse.com/fc/ask/frosinone-vs-parma-november-28-2026 | StatMuse FC (final score only): final score corroboration | `9277f77555576171…` |
| SRC-20261129-1-P-713-1 | https://www.statmuse.com/nba/ask/nets-vs-hornets-box-score-november-28-2026 | StatMuse box score: BKN 39-34-23-22=118; CHA 21-29-38-28=116; box BKN 43x2+17+15=118, CHA 40x2+11+25=116 | `c299a172ecfd2db4…` |
| SRC-20261129-1-P-713-2 | https://www.foxsports.com/nba/scores?date=2026-11-28 | Fox Sports NBA scores 28 Nov (score fields only): final score corroboration | `907fb1e0710ebfe6…` |
| SRC-20261129-1-P-714-1 | https://www.statmuse.com/nhl/ask/islanders-vs-flyers-box-score-november-28-2026 | StatMuse box score: final score | `b37699053fe0fc44…` |
| SRC-20261129-1-P-714-2 | https://www.foxsports.com/nhl/new-york-islanders-vs-philadelphia-flyers-nov-28-2026-game-boxscore-44976 | Fox Sports box score: period scores: NYI 0-2-0=2; PHI 0-0-1=1 (period sum) | `ae87a96c46531f78…` |
| SRC-20261129-1-P-715-1 | https://www.statmuse.com/nba/ask/thunder-vs-bucks-box-score-november-28-2026 | StatMuse box score: OKC 26-38-18-29=111; MIL 27-31-34-27=119; box OKC 44x2+18+5=111, MIL 42x2+16+19=119 | `fed24b3c32a2113e…` |
| SRC-20261129-1-P-715-2 | https://www.foxsports.com/nba/scores?date=2026-11-28 | Fox Sports NBA scores 28 Nov (score fields only): final score corroboration | `907fb1e0710ebfe6…` |
| SRC-20261129-1-P-716-1 | https://www.statmuse.com/nba/ask/76ers-vs-rockets-box-score-november-28-2026 | StatMuse box score: PHI 26-24-25-18=93; HOU 36-26-31-38=131; box PHI 38x2+9+8=93, HOU 51x2+17+12=131 | `351a9d414b92e893…` |
| SRC-20261129-1-P-716-2 | https://www.foxsports.com/nba/scores?date=2026-11-28 | Fox Sports NBA scores 28 Nov (score fields only): final score corroboration | `907fb1e0710ebfe6…` |
| SRC-20261129-1-T0949A-G0002-1 | https://www.statmuse.com/nba/ask/pacers-vs-bulls-box-score-november-28-2026 | StatMuse box score: IND 32-26-26-23=107; CHI 21-29-28-30=108; box IND 38x2+10+21=107, CHI 38x2+12+20=108 | `e5d4e4a8780460f6…` |
| SRC-20261129-1-T0949A-G0002-2 | https://www.foxsports.com/nba/scores?date=2026-11-28 | Fox Sports NBA scores 28 Nov (score fields only): final score corroboration | `907fb1e0710ebfe6…` |

## Per-card settlements, R1–R12 retrospectives and DEEPLOSS-v1 reviews

<!-- BEGIN SETTLEMENT P-704 LOCAL-MINI202611257E4F4FBD-G0002 revision-1 -->
### P-704 · Basketball/NCAAB — Sam Houston State @ Washington State · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI202611257E4F4FBD-G0002` · `REQ:basketball:ncaab:washington-state:sam-houston-state:2026-11-25T0200Z`.
- **Custody & timing:** `SEALED` (seal workflow run 45529248994 reported SEALED at `2026-11-25T01:56:09Z`; official scheduled start `2026-11-25T02:00:00Z`, so sealed 3m51s before it). Card research 2026-11-25T12:53:00+11:00 to 2026-11-25T12:53:44+11:00; not-started page observed 2026-11-25T12:53:29+11:00. Assessment `SEALED_BEFORE_SCHEDULED_FIRST_PLAY_UNVERIFIED`. Actual first play `NOT_VERIFIED`: no permitted page gives a wall-clock start.
- **Verified final (A):** SHSU 33-40=73; WSU 35-45=80 (halves sum). Decision: Regulation.
- **Sources & captures:** Fox Sports game page `G0002_7E4F_fox.html` (SHA-256 `5acbe065767024ce…`); Washington State schedule (club) `G0002_7E4F_wsu_schedule.html` (SHA-256 `8e4a6fde02b3d0e2…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 HANDICAP FULL_GAME / FINAL_SCORE; L2 TOTAL FULL_GAME / FINAL_SCORE. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.3116 / -0.0616.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| R1 | Sam Houston State +6.5 | 0.582735 | UNAVAILABLE | **LOSS** | yes (rank 1) | home margin +7; away +6.5 -> -0.5 |
| NOT_RANKED | Washington State -6.5 | 0.417265 | UNAVAILABLE | **WIN** | no | home margin +7; home -6.5 -> +0.5 |
| R2 | Total Over 155.5 | 0.532495 | UNAVAILABLE | **LOSS** | yes (rank 2) | 153 < 155.5 |
| NOT_RANKED | Total Under 155.5 | 0.467505 | UNAVAILABLE | **WIN** | no | 153 < 155.5 |

Ranks are the registered ranks from intake `2026-11-29-1`.

**R1–R12 retrospective:** A six-game, D1-only form model (75% season, 25% last three D1 games) with a FIBA-40 home edge of 1.49 and assumed SDs of 16 and 20. Washington State led 35-33 at half-time and won the second half 45-40 to win by 7. The Sam Houston +6.5 side missed by half a point; the total of 153 missed Over 155.5 by 2.5. Both misses sit near the centre of the frozen distribution. The card disclosed that rest, injuries and confirmed lineups were missing and that the home edge was not NCAA-calibrated. No market input; the CBS page it cites is script-blocked for GPTBot but was read by the chat's browser, which the card disclosed.

**Deep-review triggers (DEEPLOSS-v1):** top side Sam Houston +6.5 (0.583, LOSS) = rank 1 · top total Over 155.5 (0.532, LOSS) = rank 2 → two reviews and a joint section.

#### Deep loss review · P-704 · TOP_SIDE_AND_RANK_1 · Sam Houston State +6.5 (`DLR-2026-11-29-001`)

**1. Exact frozen claim.** L1 HANDICAP AWAY +6.5, final score including overtime, p = 0.582735; centre Washington State by 3.03 (Gaussian, margin SD 16 assumed). Sealed 3m51s before the scheduled tip; actual tip unverified.
**2. Verified outcome.** Washington State 80-73 (halves 35-45 and 33-40; sums check). Home margin +7: Sam Houston +6.5 lost by half a point.
**3. Distribution check.** z = (7 − 3.03)/16 = +0.25 (PIT about 0.60). The card gave a Washington State win by 7 or more about 41%. Row Brier 0.3396 against 0.25; log loss 0.874 against 0.693.
**4. Error decomposition.** The centre was 4 points short of the outcome, a quarter of an SD. The half-point line made the grade flip on one possession. The 1.49 home edge (FIBA-40 family row) is below typical college home edges, which would push the centre towards Washington State; the card said the edge was not NCAA-calibrated.
**5. Research audit, fact by fact.** Prior scores for both teams: consistent with the cited schedules (not re-opened). Excluding the two non-D1 games: a declared method choice. Injuries and lineups: marked MISSING. No market, exposure or invented-fact breach found.
**6. What decided the game.** A 45-40 second half by Washington State after a two-point half-time lead. No further box detail was captured.
**7. Knowable at the cutoff?** The weak home edge: KNOWABLE (a method choice). The second-half margin: NOT_KNOWABLE.
**8. Process audit.** The analyst threshold was 0.65 and the card declared no strong pick; the registered ranker ranked 0.583 first. Arithmetic reproduces (Φ((3.03 − 6.5)/16) for the home side ≈ 0.414).
**9. Verdict.** **VARIANCE**: a PIT 0.60 outcome decided by half a point. Whether the pick should have been made: a 0.58 number on a six-game sample with an uncalibrated home edge is weak; the card said so.
**10. Cutoff-only counterfactual.** Declared scenario, diagnostic only: a +3.0 college home edge instead of +1.49 moves the centre to about 4.5 and P(Sam Houston +6.5) to about 0.55. The direction holds.
**11. Failure class and recurrence.** `VARIANCE`.
**12. Correction.** NO_CHANGE. An NCAAB competition row (home edge, widths) is already in the v30.0 list.
**13. Matched wins.** None on this card.
**14. Honesty checklist.** PASS.

#### Deep loss review · P-704 · TOP_TOTAL · Over 155.5 (`DLR-2026-11-29-002`)

**1. Exact frozen claim.** L2 TOTAL OVER 155.5, p = 0.532495; centre 157.26, total SD 20 assumed.
**2. Verified outcome.** 153 points; under by 2.5.
**3. Distribution check.** z = (153 − 157.26)/20 = −0.21 (PIT 0.42). Row Brier 0.2836; log loss 0.761.
**4. Error decomposition.** A 4-point centre miss, 0.2 SD. No pace or possession model; the centre is points for and against only.
**5. Research audit.** As above.
**6. What decided the game.** 68 first-half points and 85 second-half points; no pace data captured.
**7. Knowable at the cutoff?** NOT_KNOWABLE.
**8. Process audit.** p = 0.532 carries no direction (intake flag NO_DIRECTION); ranked second by the registered ranker. The margin and the total come from one score process; they were priced separately as marginals (disclosed joint 0.313).
**9. Verdict.** **VARIANCE**; the number had no direction and should not have been a ranked pick.
**10. Cutoff-only counterfactual.** NOT_ASSESSABLE (no NCAAB pace row).
**11. Failure class and recurrence.** `WEAK_SLATE_FORCED_RANK`, alias `NO_DIRECTION_RANKED`.
**12. Correction.** NO_CHANGE under FREEZE-v1: unranking no-direction rows is what SELECT-SHADOW-v2 tests before any adoption.
**13. Matched wins.** None.
**14. Honesty checklist.** PASS.

**Joint section (P-704).** Both top-two rows lost on one game decided by 7 points with 153 scored. The side lost by 0.5 and the total by 2.5. Neither loss shows a modelling defect beyond the disclosed small sample; the second row should not have been ranked at 0.53.

<!-- END SETTLEMENT P-704 LOCAL-MINI202611257E4F4FBD-G0002 revision-1 -->

<!-- BEGIN SETTLEMENT P-705 LOCAL-MINI202611257E4F4FBD-G0003 revision-1 -->
### P-705 · Cricket/WBBL|12 Match 33 (CA:40653) — Brisbane Heat(W) @ Melbourne Renegades(W) · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** PARTIALLY_SETTLED (1 label UNRESOLVED).
- **Local key / native ID:** `LOCAL-MINI202611257E4F4FBD-G0003` · `CA:40653`.
- **Custody & timing:** `SEALED` (seal workflow run 45573569447 reported SEALED at `2026-11-25T08:08:16Z`; official scheduled start `2026-11-25T08:10:00Z`, so sealed 1m44s before it). Card research 2026-11-25T19:04:51+11:00 to 2026-11-25T19:05:54+11:00; not-started page observed 2026-11-25T19:05:45+11:00. Assessment `SEALED_BEFORE_SCHEDULED_FIRST_PLAY_UNVERIFIED`. Actual first play `NOT_VERIFIED`: no permitted page gives a wall-clock start.
- **Verified final (A (L1) / UNRESOLVED (L2)):** Heat 137/8 (20.0 ov, batting first after winning the toss); Renegades 138/7 (20.0 ov). Heat FOW 1-7 (1.2), 2-21 (3.6), 3-52 (7.4), 4-59 (8.5), 5-90 (12.3), 6-93 (12.5), 7-131 (18.3), 8-132 (18.5); score at 6.0 overs lies between 21 and 52 and was not found. Decision: Renegades won by 3 wickets (last ball).
- **Sources & captures:** Cricket Australia scorecard data `G0003_7E4F_ca_api_scorecard.json.txt` (SHA-256 `404d9286441dc1f3…`); sportsguff scorecard summary `G0003_7E4F_sg.html` (SHA-256 `22a1b5f498edaac3…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 TEAM_TOTAL FIRST_INNINGS_HEAT_W / SCHEDULED_20_OVERS_OR_ALL_OUT; L2 PERIOD FIRST_INNINGS_HEAT_W_OVER_6 / END_OF_COMPLETED_OVER_6. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.3554 / -0.1054.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| R2 | First-innings 20-over total Over 156.5 | 0.596165 | UNAVAILABLE | **LOSS** | yes (rank 2) | 137 < 156.5 |
| NOT_RANKED | First-innings 20-over total Under 156.5 | 0.403835 | UNAVAILABLE | **WIN** | no | 137 < 156.5 |
| NOT_RANKED | First-innings 6-over score Over 44.5 | 0.398225 | UNAVAILABLE | **UNRESOLVED** | no | score after 6 overs between 21 and 52; line 44.5 inside the bound |
| R1 | First-innings 6-over score Under 44.5 | 0.601775 | UNAVAILABLE | **UNRESOLVED** | pending (rank 1) | score after 6 overs between 21 and 52; line 44.5 inside the bound |

Ranks are the registered ranks from intake `2026-11-29-1`.

**R1–R12 retrospective:** The card was conditional on the Heat batting first in a full 20-over innings; that happened (the Heat won the toss and batted). It centred the 20-over total at 164.1: eight parts league prior (153.5) to four verified recent first innings (154, 178, 184 and 225), then scaled a raw phase simulation to that target. Sophie Molineux took 4-20, including Grace Harris for a golden duck in the first over, and the Heat made 8-137. That is 27 runs under the card's centre and 16.5 under the league prior. The 6-over row (rank 1) cannot be graded: no permitted capture gives the Heat score after six overs. The scorecard shows 2-21 at 3.6 overs and 3-52 at 7.4, which straddles 44.5.

**Deep-review triggers (DEEPLOSS-v1):** top side none · top total Heat 20-over Over 156.5 (0.596, LOSS) = rank 2 · rank 1 Heat 6-over Under 44.5 UNRESOLVED (reviewed when resolved) → one review now.

#### Deep loss review · P-705 · TOP_TOTAL · Heat 20-over total Over 156.5 (`DLR-2026-11-29-003`)

**1. Exact frozen claim.** L1 TEAM_TOTAL OVER 156.5, Heat first innings (20 overs or all out), p = 0.596165; final mean 164.08, target width 32, correlated with the 6-over row (0.66). Sealed 1m44s before the scheduled start.
**2. Verified outcome.** Heat 137/8 in 20.0 overs (Cricket Australia scorecard; sportsguff agrees). Under by 19.5.
**3. Distribution check.** z = (137 − 164.08)/32 = −0.85 (PIT about 0.20). Row Brier 0.3554 against 0.25; log loss 0.906 against 0.693.
**4. Error decomposition.** The centre was set 10.6 runs above the WBBL row (153.5) by four recent innings, one of them 225, the highest of the four by 41 runs. The raw kit-style simulation gave 161.0 at run_scale 2.7, itself an analyst proposal, and was then shifted to the target by an affine transform that is not part of the kit. Without the 225, the centre is about 158 and P(Over 156.5) about 0.53 (the card's own sensitivity: 0.532).
**5. Research audit, fact by fact.** The four Heat first innings and the 22 November chase: as cited. Jonassen out for the season: TRUE as reported. Toss and XIs: marked MISSING; the toss went the way the card conditioned on. Rain: no adjustment; the innings was not interrupted. No market or exposure breach.
**6. What decided the game.** Molineux's spell: Harris bowled for a golden duck in her first over and a second wicket in her second (the scorecard has 1-7 at 1.2 and 2-21 at 3.6), then two wickets in three balls in the 13th (5-90 and 6-93 at 12.3 and 12.5). The Heat's top score was Prendergast's 23 off 15.
**7. Knowable at the cutoff?** The 225 outlier's weight: KNOWABLE. The Renegades' attack with Molineux: KNOWABLE in general, no measured effect. The spell itself: NOT_KNOWABLE.
**8. Process audit.** Four innings were given the weight of four league games each against an eight-game prior, and the sample included a 225. The transform to a target mean replaced the simulation's own centre; the card disclosed that it is not the kit. The two rows were coherent in one joint model (correlation 0.66), which is better than earlier cricket cards.
**9. Verdict.** **MIXED**: an UNFITTED_ANALYST_ADJUSTMENT part (the 225-weighted centre), and a VARIANCE part (a four-wicket spell). The direction did not survive the card's own sensitivity (league only 0.467; without the 225 0.532), so it was not a robust pick.
**10. Cutoff-only counterfactual.** The card's own league-only scenario: P(Over 156.5) = 0.467. The lean flips.
**11. Failure class and recurrence.** `UNFITTED_ANALYST_ADJUSTMENT`, alias `OUTLIER_WEIGHTED_CENTRE`.
**12. Correction.** v29.5 SENS-FLIP (report-only): a row whose lean flips under the card's own declared sensitivity is reported as `SENSITIVITY_FLIPS`. No change to the registered ranker.
**13. Matched wins.** None graded on this card.
**14. Honesty checklist.** PASS.

<!-- END SETTLEMENT P-705 LOCAL-MINI202611257E4F4FBD-G0003 revision-1 -->

<!-- BEGIN SETTLEMENT P-706 LOCAL-MINI202611257E4F4FBD-G0004 revision-1 -->
### P-706 · Ice Hockey/NHL (2026020388) — CAR Hurricanes @ TB Lightning · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI202611257E4F4FBD-G0004` · `REQ:ice-hockey:nhl-regular-season:tb-lightning:car-hurricanes:2026-11-26T0000Z`.
- **Custody & timing:** `CHECK_PASSED_NOT_SEALED`: the card went to `drops/check/` (preflight workflow 45725591533, CHECK_PASSED at 11:01:27 AEDT, before the 11:00 AEDT scheduled start + estimate 11:07) but no final drop was made. Research only.
- **Verified final (A):** CAR 0-0-3=3; TB 0-1-0=1 (period sum). Decision: Regulation.
- **Sources & captures:** StatMuse box score `G0004_7E4F_statmuse.html` (SHA-256 `1f4c5fa18177c3dc…`); Fox Sports box score `G0004_7E4F_fox.html` (SHA-256 `74c3fd42bfbd6a11…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 WINNER FULL_GAME / FULL_GAME_INCL_OT_SO; L2 TOTAL FULL_GAME / FULL_GAME_INCL_OT_SO. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.2323 / +0.0177.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| R1 | CAR Hurricanes to win (incl. OT/SO) | 0.5397 | UNAVAILABLE | **WIN** | yes (rank 1) | home margin -2; away +0 -> +2 |
| NOT_RANKED | TB Lightning to win (incl. OT/SO) | 0.4603 | UNAVAILABLE | **LOSS** | no | home margin -2; home +0 -> -2 |
| R2 | Total Over 6.5 | 0.502655 | UNAVAILABLE | **LOSS** | yes (rank 2) | 4 < 6.5 |
| NOT_RANKED | Total Under 6.5 | 0.497345 | UNAVAILABLE | **WIN** | no | 4 < 6.5 |

Ranks are the registered rule computed on the card, not registered ranks.

**R1–R12 retrospective:** A check-only card (CHECK_PASSED, never sealed). A shrunk-rate Poisson with a 30% home-defence blend made Carolina a 54-46 winner and the total a coin flip at 6.53. Carolina won 3-1: no goals in the first period, Tampa Bay's Cirelli scored on the power play in the second, and Carolina scored three in the third, the last into an empty net. The winner row won; the Over 6.5 row, ranked second at 0.503, lost with 4 goals.

**Deep-review triggers (DEEPLOSS-v1):** top side Carolina win (0.540, WIN) = rank 1 · top total Over 6.5 (0.503, LOSS) = rank 2 → one review.

#### Deep loss review · P-706 · TOP_TOTAL · Over 6.5 goals (`DLR-2026-11-29-004`)

**1. Exact frozen claim.** L2 TOTAL OVER 6.5 including OT/SO, p = 0.502655; final mean 6.53, SD 2.52. Never sealed (check drop only).
**2. Verified outcome.** Carolina 3-1 (periods 0-0, 0-1, 3-0; StatMuse and Fox agree). 4 goals.
**3. Distribution check.** A Poisson total of mean 6.53 puts P(total ≤ 4) at about 0.22. Row Brier 0.2527; log loss 0.698.
**4. Error decomposition.** The centre (6.53) sat above both teams' season goals-per-game sums once Tampa's home defence was blended in only at 30%. The width is Poisson; no width error.
**5. Research audit.** Season GF/GA: corroborated by team records, retrieval limits disclosed. Goalies: projected Bussi and Vasilevskiy, not confirmed. No breach.
**6. What decided the game.** Two goals in the first 40 minutes; one of Carolina's three in the third was an empty-net goal.
**7. Knowable at the cutoff?** NOT_KNOWABLE.
**8. Process audit.** A 0.503 number is no forecast; the card said no row reached 0.65. The registered ranker ranked it second.
**9. Verdict.** **VARIANCE** on a no-direction number; the pick should not have been ranked.
**10. Cutoff-only counterfactual.** The card's 60% venue blend gives Over 0.485: the lean flips with a declared parameter.
**11. Failure class and recurrence.** `WEAK_SLATE_FORCED_RANK`, alias `NO_DIRECTION_RANKED`.
**12. Correction.** NO_CHANGE under FREEZE-v1: unranking no-direction rows is what SELECT-SHADOW-v2 tests before any adoption.
**13. Matched wins.** Carolina (rank 1, 0.540) won: a near-coin-flip win; it is not evidence for the model.
**14. Honesty checklist.** PASS.

<!-- END SETTLEMENT P-706 LOCAL-MINI202611257E4F4FBD-G0004 revision-1 -->

<!-- BEGIN SETTLEMENT P-707 LOCAL-MINI202611257E4F4FBD-G0005 revision-1 -->
### P-707 · Ice Hockey/NHL (2026020397) — MTL Canadiens @ COL Avalanche · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI202611257E4F4FBD-G0005` · `NHL:2026020397`.
- **Custody & timing:** `SEALED` (seal workflow run 45736756687 reported SEALED at `2026-11-26T01:36:03Z`; official scheduled start `2026-11-26T01:30:00Z`, so sealed 6m03s after it). Card research 2026-11-26T12:33:55+11:00 to 2026-11-26T12:34:51+11:00; not-started page observed 2026-11-26T12:34:38+11:00. Assessment `SEALED_AFTER_SCHEDULED_FIRST_PLAY_UNVERIFIED`. Actual first play `NOT_VERIFIED`: no permitted page gives a wall-clock start.
- **Verified final (A):** MTL 0-0-0=0; COL 1-3-2=6 (period sum). Decision: Regulation.
- **Sources & captures:** StatMuse box score `G0005_7E4F_statmuse.html` (SHA-256 `5e084c0be51410ba…`); Fox Sports box score `G0005_7E4F_fox.html` (SHA-256 `b56f499ef04f134e…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 WINNER FULL_GAME / FULL_GAME_INCL_OT_SO; L2 TOTAL FULL_GAME / FULL_GAME_INCL_OT_SO. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.2016 / +0.0484.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| NOT_RANKED | MTL Canadiens to win (incl. OT/SO) | 0.40101 | UNAVAILABLE | **LOSS** | no | home margin +6; away +0 -> -6 |
| R1 | COL Avalanche to win (incl. OT/SO) | 0.59899 | UNAVAILABLE | **WIN** | yes (rank 1) | home margin +6; home +0 -> +6 |
| NOT_RANKED | Total Over 6.5 | 0.492255 | UNAVAILABLE | **LOSS** | no | 6 < 6.5 |
| R2 | Total Under 6.5 | 0.507745 | UNAVAILABLE | **WIN** | yes (rank 2) | 6 < 6.5 |

Ranks are the registered ranks from intake `2026-11-29-1`.

**R1–R12 retrospective:** Colorado won 6-0 (periods 1-3-2; Blackwood made 28 saves; Toews scored twice). Both ranked rows won: Colorado to win (0.599) and Under 6.5 (0.508, no direction; the total landed on 6, half a goal under). The card was sealed 6m03s after the scheduled puck drop; it counts for Track P only with a permitted first-play capture later than the seal. No deep review is triggered. The Under win at 0.508 says nothing about the totals model.

<!-- END SETTLEMENT P-707 LOCAL-MINI202611257E4F4FBD-G0005 revision-1 -->

<!-- BEGIN SETTLEMENT P-708 LOCAL-MINI202611257E4F4FBD-G0006 revision-1 -->
### P-708 · Basketball/NBA (0022600063) — SA Spurs @ POR Trail Blazers · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI202611257E4F4FBD-G0006` · `NBA:0022600063`.
- **Custody & timing:** `SEALED` (seal workflow run 45747037827 reported SEALED at `2026-11-26T03:09:44Z`; official scheduled start `2026-11-26T03:00:00Z`, so sealed 9m44s after it). Card research 2026-11-26T14:07:41+11:00 to 2026-11-26T14:08:36+11:00; not-started page observed 2026-11-26T14:08:36+11:00. Assessment `SEALED_AFTER_SCHEDULED_FIRST_PLAY_UNVERIFIED`. Actual first play `NOT_VERIFIED`: no permitted page gives a wall-clock start.
- **Verified final (A):** SAS 35-22-30-24=111; POR 38-22-24-32=116; box SAS 39x2+10+23=111, POR 37x2+19+23=116. Decision: Regulation.
- **Sources & captures:** StatMuse box score `G0006_7E4F_statmuse.html` (SHA-256 `1720c66288e500c2…`); Fox Sports NBA scores 25 Nov (score fields only) `fox_nba_2026-11-25.html` (SHA-256 `3bcf84b37ede32a3…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 HANDICAP FULL_GAME / FULL_GAME_INCL_OT; L2 TOTAL FULL_GAME / FULL_GAME_INCL_OT. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.2885 / -0.0385.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| R2 | SA Spurs -3.5 | 0.50913 | UNAVAILABLE | **LOSS** | yes (rank 2) | home margin +5; away -3.5 -> -8.5 |
| NOT_RANKED | POR Trail Blazers +3.5 | 0.49087 | UNAVAILABLE | **WIN** | no | home margin +5; home +3.5 -> +8.5 |
| NOT_RANKED | Total Over 225.5 | 0.436275 | UNAVAILABLE | **WIN** | no | 227 > 225.5 |
| R1 | Total Under 225.5 | 0.563725 | UNAVAILABLE | **LOSS** | yes (rank 1) | 227 > 225.5 |

Ranks are the registered ranks from intake `2026-11-29-1`.

**R1–R12 retrospective:** A custom TB-2-MD centre (kit not executed) gave San Antonio by 3.56 and a total of 222.5. Wembanyama, listed questionable, played and scored 44 with 16 rebounds. Portland won 116-111: it made 19 of 50 threes to San Antonio's 10 of 36 and won the fourth quarter 32-24. The total (227) beat the Under by 1.5 points. The card was sealed 9m44s after the scheduled tip; the NBA page still showed PREGAME at 14:08:36 AEDT, so the actual tip may have been after the seal, but it is unverified.

**Deep-review triggers (DEEPLOSS-v1):** top side San Antonio −3.5 (0.509, LOSS) = rank 2 · top total Under 225.5 (0.564, LOSS) = rank 1 → two reviews and a joint section.

#### Deep loss review · P-708 · TOP_TOTAL_AND_RANK_1 · Under 225.5 (`DLR-2026-11-29-005`)

**1. Exact frozen claim.** L2 TOTAL UNDER 225.5 including OT, p = 0.563725; final mean 222.48, reference total SD 19.4.
**2. Verified outcome.** Portland 116-111 (quarters and box check above); 227 points, over by 1.5. Regulation.
**3. Distribution check.** z = (227 − 222.48)/19.4 = +0.23 (PIT 0.59). Row Brier 0.3178; log loss 0.830.
**4. Error decomposition.** A 4.5-point centre miss. The centre was the league-shrunk points model with no pace input. Portland's 50 three-point attempts at 38% added the margin over the line.
**5. Research audit.** Season rates (CBS): as cited. Availability from a UAT blueprint page, not production: disclosed. Wembanyama questionable → played 35 minutes. No breach.
**6. What decided the game.** Portland's 19 threes (57 points from three) against San Antonio's 10; San Antonio's 14 turnovers to 8.
**7. Knowable at the cutoff?** Wembanyama playing: PARTLY (questionable). Three-point volume: NOT_KNOWABLE.
**8. Process audit.** No pace model; this is the registered `BASKETBALL_TOTAL_WITHOUT_PACE_MODEL` class (4 earlier reviews, already routed). The card's own ±3-point scenarios moved Under between 0.50 and 0.64.
**9. Verdict.** **VARIANCE**, by 1.5 points at PIT 0.59.
**10. Cutoff-only counterfactual.** NOT_ASSESSABLE without a measured pace row.
**11. Failure class and recurrence.** `BASKETBALL_TOTAL_WITHOUT_PACE_MODEL` (now 5 reviews / 5 games).
**12. Correction.** Already in the v30.0 list (pace-based NBA totals). v29.5 STATMUSE-PRIMARY requires the StatMuse pace and efficiency fields on every NBA card so a pace-aware model can be tested on recorded inputs.
**13. Matched wins.** None.
**14. Honesty checklist.** PASS.

#### Deep loss review · P-708 · TOP_SIDE · San Antonio −3.5 (`DLR-2026-11-29-006`)

**1. Exact frozen claim.** L1 HANDICAP AWAY −3.5, p = 0.50913; centre San Antonio by 3.56, SD 15.1.
**2. Verified outcome.** Portland by 5; San Antonio −3.5 lost by 8.5.
**3. Distribution check.** z = (−5 − 3.56)/15.1 = −0.57 (PIT 0.29). Row Brier 0.2592; log loss 0.712.
**4. Error decomposition.** The centre equalled the line within 0.06 points: no direction.
**5. Research audit.** As above.
**6. What decided the game.** Three-point shooting (+27 points from three for Portland) and the fourth quarter.
**7. Knowable at the cutoff?** NOT_KNOWABLE.
**8. Process audit.** Ranked second at 0.509 by the registered ranker; the card declared no strong selection.
**9. Verdict.** **VARIANCE** on a no-direction number.
**10. Cutoff-only counterfactual.** NOT_ASSESSABLE.
**11. Failure class and recurrence.** `WEAK_SLATE_FORCED_RANK`, alias `NO_DIRECTION_RANKED`.
**12. Correction.** NO_CHANGE under FREEZE-v1: unranking no-direction rows is what SELECT-SHADOW-v2 tests before any adoption.
**13. Matched wins.** None.
**14. Honesty checklist.** PASS.

**Joint section (P-708).** Both ranked rows lost, by 1.5 points (total) and 8.5 points (side). The two rows share one driver: Portland's three-point volume both raised the total and flipped the margin. `SHARED_DRIVER_TOP_TWO` noted in prose.

<!-- END SETTLEMENT P-708 LOCAL-MINI202611257E4F4FBD-G0006 revision-1 -->

<!-- BEGIN SETTLEMENT P-709 LOCAL-MINI202611257E4F4FBD-G0008 revision-1 -->
### P-709 · Cricket/Men's T20I (CA:40182) — England @ Australia · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI202611257E4F4FBD-G0008` · `CA:40182`.
- **Custody & timing:** `SEALED` (seal workflow run 45963612274 reported SEALED at `2026-11-27T08:10:54Z`; official scheduled start `2026-11-27T08:15:00Z`, so sealed 4m06s before it). Card research 2026-11-27T19:08:01+11:00 to 2026-11-27T19:09:31+11:00; not-started page observed 2026-11-27T19:08:33+11:00. Assessment `SEALED_BEFORE_SCHEDULED_FIRST_PLAY_UNVERIFIED`. Actual first play `NOT_VERIFIED`: no permitted page gives a wall-clock start.
- **Verified final (B):** Australia 108 all out (16.5 ov, batting first; England won the toss and bowled); 2-64 after the 6-over Powerplay (CA report); FOW 2-55 (5.1), 3-65 (6.2) consistent. England 93/3 (8.5 ov, DLS target 93). Decision: England won by 7 wickets (DLS).
- **Sources & captures:** Cricket Australia match report `G0008_7E4F_ca_report.html` (SHA-256 `15db4e736168e348…`); Cricket Australia scorecard data (same owner) `G0008_7E4F_ca_api_scorecard.json.txt` (SHA-256 `911108e0309ce759…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 TEAM_TOTAL FIRST_INNINGS_AUSTRALIA / SCHEDULED_20_OVERS_OR_ALL_OUT; L2 PERIOD FIRST_INNINGS_AUSTRALIA_OVER_6 / END_OF_COMPLETED_OVER_6. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.2931 / -0.0431.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| NOT_RANKED | First-innings 20-over total Over 192.5 | 0.39714 | UNAVAILABLE | **LOSS** | no | 108 < 192.5 |
| R2 | First-innings 20-over total Under 192.5 | 0.60286 | UNAVAILABLE | **WIN** | yes (rank 2) | 108 < 192.5 |
| NOT_RANKED | First-innings 6-over score Over 58.5 | 0.345355 | UNAVAILABLE | **WIN** | no | 64 > 58.5 |
| R1 | First-innings 6-over score Under 58.5 | 0.654645 | UNAVAILABLE | **LOSS** | yes (rank 1) | 64 > 58.5 |

Ranks are the registered ranks from intake `2026-11-29-1`.

**R1–R12 retrospective:** The card used confirmed XIs and the toss, both from Cricket Australia. Australia batted first after England chose to bowl, as the card conditioned. The 20-over centre of 179.8 blended a broad T20I prior (148.2) with recent Australian innings; the powerplay centre of 52.6 put 30% on the broad T20I powerplay prior (43.2). Australia were 2-64 after the powerplay (over 58.5 by 5.5). Australia then lost 5-30 in the eight overs that Overton (5-12) and Rashid (0-17) bowled in tandem, and Australia were all out for 108 in 16.5 overs (under 192.5 by 84.5). Rank 2 won, rank 1 lost. The two rows are one innings: a fast start, then a collapse.

**Deep-review triggers (DEEPLOSS-v1):** top side none · top total Under 192.5 (0.603, WIN) = rank 2 · rank 1 Under 58.5 after 6 overs (0.655, LOSS) → one review.

#### Deep loss review · P-709 · RANK_1 · Australia 6-over Under 58.5 (`DLR-2026-11-29-007`)

**1. Exact frozen claim.** L2 PERIOD UNDER 58.5, Australia runs at the end of completed over 6, p = 0.654645; bivariate normal, mean 52.56, SD 14.85 (broad T20I row), correlation with the 20-over total assumed 0.5. Sealed 4m06s before the scheduled start.
**2. Verified outcome.** 2-64 after 6 overs (CA match report; fall of wickets 2-55 at 5.1 and 3-65 at 6.2 consistent). Over by 5.5. Evidence B (one owner).
**3. Distribution check.** z = (64 − 52.56)/14.85 = +0.77 (PIT 0.78). Row Brier 0.4286; log loss 1.062 against 0.693. The card's worst row.
**4. Error decomposition.** The centre was 11.4 runs low. 30% weight went to a powerplay prior of 43.2 drawn from 2,864 T20Is of every standard, associates included. Australia's own powerplays in the series were 58/4 and 53/2. Without the broad prior (weights renormalised 0.714/0.286 on 58 and 53) the centre is 56.6 and P(Under 58.5) about 0.55, no direction.
**5. Research audit, fact by fact.** XIs and toss: TRUE (CA). 58/4 on 24 November: TRUE as cited. 53/2 on 21 November: from an indexed secondary snippet, not opened (disclosed). Gabba venue average 196: navigation only (disclosed). No market breach.
**6. What decided the game.** Australia scored 64 in the powerplay for two wickets (1-11 at 1.2, 2-55 at 5.1). The collapse came after over 6.
**7. Knowable at the cutoff?** The prior's population: KNOWABLE (a method choice). The powerplay itself: NOT_KNOWABLE.
**8. Process audit.** The wrong reference population for a full-member side was given 30% weight. The card's own sensitivity (centre 58) gave Under 0.513, no direction. The original kit was run as SENSITIVITY only (Under 0.677), because the kit bars primary cricket.
**9. Verdict.** **ERROR (MODEL_LIMIT)**: the lean came from a prior that does not describe Australia's batting, and it did not survive the card's own sensitivity. The pick should not have been ranked first at 0.65.
**10. Cutoff-only counterfactual.** Drop the broad prior: P(Under 58.5) ≈ 0.55. The pick loses its direction.
**11. Failure class and recurrence.** `OTHER`, alias `WRONG_REFERENCE_POPULATION`.
**12. Correction.** v30.0 list: a full-member T20I competition row (or a team-strength tier) in place of the all-T20I row. v29.5 SENS-FLIP (report-only) applies now.
**13. Matched wins.** Under 192.5 (rank 2) won by 84.5 runs because of the collapse, not because the centre (179.8) was right.
**14. Honesty checklist.** PASS.

<!-- END SETTLEMENT P-709 LOCAL-MINI202611257E4F4FBD-G0008 revision-1 -->

<!-- BEGIN SETTLEMENT P-710 LOCAL-MINI202611257E4F4FBD-G0009 revision-1 -->
### P-710 · Basketball/NCAAB (Illinois 29439) — Western Kentucky @ Illinois · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI202611257E4F4FBD-G0009` · `ILLINOIS:29439`.
- **Custody & timing:** `SEALED` (seal workflow run 46079827977 reported SEALED at `2026-11-27T22:59:40Z`; official scheduled start `2026-11-27T23:00:00Z`, so sealed 0m20s before it). Card research 2026-11-28T09:57:37+11:00 to 2026-11-28T09:58:27+11:00; not-started page observed 2026-11-28T09:57:50+11:00. Assessment `SEALED_BEFORE_SCHEDULED_FIRST_PLAY_UNVERIFIED`. Actual first play `NOT_VERIFIED`: no permitted page gives a wall-clock start.
- **Verified final (A):** WKU 43-33=76; ILL 56-60=116 (halves sum). Decision: Regulation.
- **Sources & captures:** Fox Sports game page `G0009_7E4F_fox.html` (SHA-256 `25cf02a531318b67…`); Illinois game center (club); WKU schedule agrees `G0009_7E4F_illini_gamecenter.html` (SHA-256 `9dba4b2b0ec18d02…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 HANDICAP FULL_GAME / FULL_GAME_INCL_OT; L2 TOTAL FULL_GAME / FULL_GAME_INCL_OT. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.1778 / +0.0722.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| NOT_RANKED | Western Kentucky -26.5 | 0.0193367114 | UNAVAILABLE | **LOSS** | no | home margin +40; away -26.5 -> -66.5 |
| R1 | Illinois +26.5 | 0.9806632886 | UNAVAILABLE | **WIN** | yes (rank 1) | home margin +40; home +26.5 -> +66.5 |
| NOT_RANKED | Total Over 175.5 | 0.4039927871 | UNAVAILABLE | **WIN** | no | 192 > 175.5 |
| R2 | Total Under 175.5 | 0.5960072129 | UNAVAILABLE | **LOSS** | yes (rank 2) | 192 > 175.5 |

Ranks are the registered ranks from intake `2026-11-29-1`.

**R1–R12 retrospective:** The registered contracts were the owner's literal Illinois +26.5 and WKU −26.5. The card warned that the signs looked inverted and priced them literally: Illinois +26.5 at 0.981. Illinois won 116-76 (halves 56-60 and 43-33), so the literal Illinois +26.5 won by 66.5 points. Had the signs been the other way (Illinois −26.5), the card's raw opposite-sign figure (0.463) would also have been on the wrong side: Illinois covered −26.5 by 13.5. The total (192) beat the card's Under 175.5 by 16.5; Illinois alone scored 116.

**Deep-review triggers (DEEPLOSS-v1):** top side Illinois +26.5 (0.981, WIN) = rank 1 · top total Under 175.5 (0.596, LOSS) = rank 2 → one review.

#### Deep loss review · P-710 · TOP_TOTAL · Under 175.5 (`DLR-2026-11-29-008`)

**1. Exact frozen claim.** L2 TOTAL UNDER 175.5 including OT, p = 0.596007; final mean 169.45, analyst-widened SD 25; FAMILY_PRIOR FIBA-40 row (no NCAAB row). Sealed 20 s before the scheduled tip.
**2. Verified outcome.** Illinois 116-76; 192 points (Fox halves; Illinois game center and WKU schedule agree). Over by 16.5.
**3. Distribution check.** z = (192 − 169.45)/25 = +0.90 (PIT 0.82). Row Brier 0.3552; log loss 0.906.
**4. Error decomposition.** Illinois had scored 106.4 a game over its last five and 109.1 for the season, and scored 116. The centre shrank both teams towards a FIBA-40 family mean built for 40-minute professional leagues. The 120-45, 114-52 and 133-83 blowouts were kept in the rates, which raises Illinois' scoring and lowers its points allowed at once.
**5. Research audit.** Both teams' seven results: consistent with the clubs' schedules. Mirkovic and Davis out, Brown uncertain: from an indexed CBS snippet (GPTBot-disallowed host; disclosed). No breach.
**6. What decided the game.** Illinois' 116: 56 in the first half and 60 in the second. WKU's 76 was close to its season average (81.3).
**7. Knowable at the cutoff?** Illinois' scoring level: KNOWABLE. The 116: NOT_KNOWABLE.
**8. Process audit.** No NCAAB competition row exists, so the family prior is a stand-in; its pull on a 109-points-a-game team is a model limit. The card widened both SDs to 25, which kept the probability modest.
**9. Verdict.** **MIXED**: MODEL_LIMIT (family-prior pull on an extreme-scoring team) and VARIANCE (PIT 0.82).
**10. Cutoff-only counterfactual.** NOT_ASSESSABLE without an NCAAB row.
**11. Failure class and recurrence.** `REGIME_IGNORED`, alias `FAMILY_PRIOR_FOR_NCAAB`.
**12. Correction.** v30.0 list: an NCAAB competition row. NO_CHANGE now.
**13. Matched wins.** Illinois +26.5 at 0.981 won by 66.5. That says nothing about skill: the literal line made it near certain, and the owner's intended contract is unknown.
**14. Honesty checklist.** PASS.

<!-- END SETTLEMENT P-710 LOCAL-MINI202611257E4F4FBD-G0009 revision-1 -->

<!-- BEGIN SETTLEMENT P-711 LOCAL-MINI202611257E4F4FBD-G0007 revision-1 -->
### P-711 · Basketball/NBA Cup (0022600064) — MIA Heat @ NY Knicks · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI202611257E4F4FBD-G0007` · `NBA:0022600064`.
- **Custody & timing:** `SEALED` (seal workflow run 45914521559 reported SEALED at `2026-11-27T00:04:33Z`; official scheduled start `2026-11-28T00:00:00Z`, so sealed 23h55m27s before it). Card research 2026-11-27T11:02:17+11:00 to 2026-11-27T11:03:17+11:00; not-started page observed 2026-11-27T11:02:54+11:00. Assessment `SEALED_BEFORE_SCHEDULED_FIRST_PLAY_UNVERIFIED`. Actual first play `NOT_VERIFIED`: no permitted page gives a wall-clock start.
- **Verified final (A):** MIA 31-29-26-22=108; NYK 21-23-35-26=105; box MIA 39x2+11+19=108, NYK 37x2+8+23=105. Decision: Regulation.
- **Sources & captures:** StatMuse box score `G0007_7E4F_statmuse.html` (SHA-256 `f134e0c7ed1f40a1…`); Fox Sports NBA scores 27 Nov (score fields only) `fox_nba_2026-11-27.html` (SHA-256 `9c3aace4fa87e201…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 HANDICAP FULL_GAME / FULL_GAME_INCL_OT; L2 TOTAL FULL_GAME / FULL_GAME_INCL_OT. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.2989 / -0.0489.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| R1 | NY Knicks -3.5 | 0.5926657214 | UNAVAILABLE | **LOSS** | yes (rank 1) | home margin -3; home -3.5 -> -6.5 |
| NOT_RANKED | MIA Heat +3.5 | 0.4073342786 | UNAVAILABLE | **WIN** | no | home margin -3; away +3.5 -> +6.5 |
| NOT_RANKED | Total Over 223.5 | 0.4965070236 | UNAVAILABLE | **LOSS** | no | 213 < 223.5 |
| R2 | Total Under 223.5 | 0.5034929764 | UNAVAILABLE | **WIN** | yes (rank 2) | 213 < 223.5 |

Ranks are the registered ranks from intake `2026-11-29-1`.

**R1–R12 retrospective:** The owner's request carried the wrong date (27 Nov AEDT instead of 28 Nov), and the card was sealed 23h55m before the corrected tip. It used the injury report of 26 November, 17:00 EST: Anunoby doubtful; Clarkson, Drummond and McBride questionable. The chat's own later addendum (28 Nov, after the seal) read the 27 November 18:00 EST report: Anunoby, Clarkson, Drummond and McBride all OUT, Towns questionable. The sealed card could not use it. The Knicks shot 8 of 32 from three and turned the ball over 17 times to Miami's 10. Miami won 108-105. Rank 2 (Under 223.5, no direction) won with 213; rank 1 (Knicks −3.5) lost.

**Deep-review triggers (DEEPLOSS-v1):** top side Knicks −3.5 (0.593, LOSS) = rank 1 · top total Under 223.5 (0.503, WIN) = rank 2 → one review.

#### Deep loss review · P-711 · TOP_SIDE_AND_RANK_1 · Knicks −3.5 (`DLR-2026-11-29-009`)

**1. Exact frozen claim.** L1 HANDICAP HOME −3.5, p = 0.592666; original kit PRIMARY, centre Knicks by 6.77, SD 15.1. Sealed 2026-11-27T00:04:33Z, 23h55m before the scheduled tip.
**2. Verified outcome.** Miami 108-105, regulation (quarters 31-21, 29-23, 26-35, 22-26; sums and box checks pass). The Knicks lost by 3; −3.5 missed by 6.5.
**3. Distribution check.** z = (−3 − 6.77)/15.1 = −0.65 (PIT 0.26). Row Brier 0.3513; log loss 0.898.
**4. Error decomposition.** The centre carried four Knicks rotation players at full strength, three of them questionable and one doubtful, all four ruled out at tip. The card's own scenario of Knicks −3 points gave 0.514 cover, no direction.
**5. Research audit, fact by fact.** Season and recent rates (CBS): consistent. Injury report of 26 Nov: TRUE as of its time, but 26 hours old at tip. Starting fives: MISSING. No market breach.
**6. What decided the game.** Knicks 8/32 from three (25.0%) and 17 turnovers against Miami's 13 steals; Miami led 60-44 at half-time and held off a 35-26 Knicks third quarter.
**7. Knowable at the cutoff?** At the card's cutoff, the four OUT rulings: NOT_KNOWABLE. They were knowable about an hour before tip. The card was written a day early because of the request's date error.
**8. Process audit.** The card read the latest report available when it was written; nothing was hidden. The defect is timing: the seal was a day before the game, while availability for four rotation players was still open. Pricing four doubtful or questionable players at zero effect is the registered `UNMEASURED_AVAILABILITY_PRICED` pattern.
**9. Verdict.** **ERROR (LATE_INFORMATION / process)**: the pick should not have been carded a day before tip with four rotation players unresolved. With them priced out, the row had no direction.
**10. Cutoff-only counterfactual.** The card's own Knicks −3 scenario: P(Knicks −3.5) = 0.514.
**11. Failure class and recurrence.** `LATE_INFORMATION`, alias `STALE_AVAILABILITY_REPORT` (the zero-effect pricing of the four players is the `UNMEASURED_AVAILABILITY_PRICED` pattern; the root cause is the stale report).
**12. Correction.** v29.5 AVAIL-LATE: a card for a league with an official injury report is researched in the last three hours before the scheduled start from the latest official report, then sealed before first play. A request that arrives a day early is registered and waits. v29.5 AVAIL-SIZE: a doubtful or questionable top-rotation player is sized, not set to zero.
**13. Matched wins.** Under 223.5 (rank 2, 0.503) won with 213: a coin flip, partly explained by the same absences.
**14. Honesty checklist.** PASS.

<!-- END SETTLEMENT P-711 LOCAL-MINI202611257E4F4FBD-G0007 revision-1 -->

<!-- BEGIN SETTLEMENT P-712 LOCAL-MINI20261129FROS7B21-G0001 revision-1 -->
### P-712 · Soccer/Italy Serie A — Parma @ Frosinone · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI20261129FROS7B21-G0001` · `REQ:soccer:italy-serie-a:frosinone:parma:2026-11-28T1400Z`.
- **Custody & timing:** `NOT_DROPPED`: request registered (workflow 46151856011, 00:54:19 AEDT); the chat's publication tool was blocked, so the card exists only in the owner-supplied mini log. Research 00:54:20 to 00:55:25 AEDT. Owner clarification in the mini log: include in descriptive performance, separate from the sealed cohort. Research only.
- **Verified final (A (score) / B (half-time, corners)):** HT 0-0; FT 3-0 (Bobcek 55, 61; third goal 79); corners 10-5=15 (first half 4-4, second half 6-1; sum check). Decision: 90 minutes.
- **Sources & captures:** FotMob match `G0001_FROS_fotmob.html` (SHA-256 `d064c29124bcaa5f…`); StatMuse FC (final score only) `G0001_FROS_statmuse_fc.html` (SHA-256 `9277f77555576171…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 PERIOD FIRST_HALF / FIRST_HALF_INCL_STOPPAGE; L2 TOTAL FULL_MATCH / REGULATION_90; L3 CORNERS FULL_MATCH / REGULATION_90. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.3011 / -0.0511.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| R1 | First-half goals Over 0.5 | 0.7467685580 | UNAVAILABLE | **LOSS** | yes (rank 1) | 0 < 0.5 |
| NOT_RANKED | First-half goals Under 0.5 | 0.2532314420 | UNAVAILABLE | **WIN** | no | 0 < 0.5 |
| R2 | Total Over 2.5 | 0.6037736437 | UNAVAILABLE | **WIN** | yes (rank 2) | 3 > 2.5 |
| NOT_RANKED | Total Under 2.5 | 0.3962263563 | UNAVAILABLE | **LOSS** | no | 3 > 2.5 |
| R3 | Total corners Over 10.5 | 0.5658008303 | UNAVAILABLE | **WIN** | no | 15 > 10.5 |
| NOT_RANKED | Total corners Under 10.5 | 0.4341991697 | UNAVAILABLE | **LOSS** | no | 15 > 10.5 |

Ranks are the registered rule computed on the card, not registered ranks.

**R1–R12 retrospective:** Research only: the chat could not publish the card (tool blocked), so it was never dropped or sealed. The owner asked for it to count in descriptive performance. The Serie A kit row put the first-half goal rate at 1.37 (share 0.44 of 3.12). The first half finished 0-0: Frosinone had 22 shots in the match to Parma's 14. Bobček scored at 55 and 61 and a third goal came at 79, so the Over 2.5 (rank 2) won with 3 goals. Corners were 10-5 = 15, so the corners Over (rank 3) won as well. FotMob's own clock gives the first half starting at 15:02:12 CET (about 01:02 AEDT), after the card's research ended at 00:55:25; that is not an official capture.

**Deep-review triggers (DEEPLOSS-v1):** top side none · top total Over 2.5 (0.604, WIN) · rank 1 first-half Over 0.5 (0.747, LOSS) → one review.

#### Deep loss review · P-712 · RANK_1 · First-half goals Over 0.5 (`DLR-2026-11-29-010`)

**1. Exact frozen claim.** L1 PERIOD OVER 0.5, first half including stoppage time, p = 0.746769; Poisson, first-half rate 1.373 (kit share 0.4398 of total 3.123). Not sealed.
**2. Verified outcome.** 0-0 at half-time (FotMob events; goals at 55, 61 and 79). Evidence B for the half-time score: FotMob only; StatMuse FC confirms 3-0 at full time.
**3. Distribution check.** The card gave a goalless first half 25.3%. It happened. Row Brier 0.5577 against 0.25; log loss 1.374 against 0.693.
**4. Error decomposition.** The centre (3.12 goals) was close to the outcome (3): the full-match model was right and the half split was not. Season first-half overs were 11 of 12 for Frosinone and 7 of 12 for Parma; the card's 0.747 sits below the simple average of those (0.75), so it was not overreaching.
**5. Research audit.** Season and venue scoring: from scoutspecialist and statsnext, as cited. Confirmed XIs: from Eurosport, TRUE. Raimondo (8 goals) on the bench: TRUE per the card. No market breach.
**6. What decided the game.** A goalless first half with corners 4-4; Frosinone's three goals all came after 55 minutes. Parma had scored 10 goals in 12 games.
**7. Knowable at the cutoff?** NOT_KNOWABLE.
**8. Process audit.** The first-half row and the full-time row share one goal process; they were priced from one model (coherent). The `FIRST_HALF_GOAL_OVERSELECTION` class exists in the register for this pattern; this is its first registered review.
**9. Verdict.** **VARIANCE**: a 25% outcome. The number was a fair reading of the inputs.
**10. Cutoff-only counterfactual.** NOT_ASSESSABLE.
**11. Failure class and recurrence.** `FIRST_HALF_GOAL_OVERSELECTION` (1 review).
**12. Correction.** NO_CHANGE.
**13. Matched wins.** Over 2.5 (rank 2) and corners Over (rank 3) won from the same process; together with the loss they are consistent with a calibrated goal model, one game is not evidence either way.
**14. Honesty checklist.** PASS.

<!-- END SETTLEMENT P-712 LOCAL-MINI20261129FROS7B21-G0001 revision-1 -->

<!-- BEGIN SETTLEMENT P-713 LOCAL-MINI20261129FROS7B21-G0002 revision-1 -->
### P-713 · Basketball/NBA (0022600298) — BKN Nets @ CHA Hornets · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI20261129FROS7B21-G0002` · `NBA:0022600298`.
- **Custody & timing:** `SEALED` (seal workflow run 46198825438 reported SEALED at `2026-11-28T22:53:24Z`; official scheduled start `2026-11-28T23:00:00Z`, so sealed 6m36s before it). Card research 2026-11-29T09:49:51+11:00 to 2026-11-29T09:51:34+11:00; not-started page observed 2026-11-29T09:51:34+11:00. Assessment `SEALED_BEFORE_SCHEDULED_FIRST_PLAY_UNVERIFIED`. Actual first play `NOT_VERIFIED`: no permitted page gives a wall-clock start.
- **Verified final (A):** BKN 39-34-23-22=118; CHA 21-29-38-28=116; box BKN 43x2+17+15=118, CHA 40x2+11+25=116. Decision: Regulation.
- **Sources & captures:** StatMuse box score `G0002_FROS_statmuse.html` (SHA-256 `c299a172ecfd2db4…`); Fox Sports NBA scores 28 Nov (score fields only) `fox_nba_2026-11-28.html` (SHA-256 `907fb1e0710ebfe6…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 HANDICAP FULL_GAME / FULL_GAME_INCL_OT; L2 TOTAL FULL_GAME / FULL_GAME_INCL_OT. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.1754 / +0.0746.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| R1 | BKN Nets +6.5 | 0.6376897615 | UNAVAILABLE | **WIN** | yes (rank 1) | home margin -2; away +6.5 -> +8.5 |
| NOT_RANKED | CHA Hornets -6.5 | 0.3623102385 | UNAVAILABLE | **LOSS** | no | home margin -2; home -6.5 -> -8.5 |
| R2 | Total Over 212.5 | 0.5313840639 | UNAVAILABLE | **WIN** | yes (rank 2) | 234 > 212.5 |
| NOT_RANKED | Total Under 212.5 | 0.4686159361 | UNAVAILABLE | **LOSS** | no | 234 > 212.5 |

Ranks are the registered ranks from intake `2026-11-29-1`.

**R1–R12 retrospective:** Original kit PRIMARY (NBA row): Charlotte by 1.08 at home, total 214.2. Brooklyn, on the road on a back-to-back, won 118-116: 43 of 80 from the field and 17 of 39 from three, leading 73-50 at half-time. Both ranked rows won: Brooklyn +6.5 (0.638) by 8.5 points and Over 212.5 (0.531, no direction) with 234. The card's last-five scenario reversed the handicap, and the card said no robust direction existed. A win does not make the 0.638 a strong number. No deep review is triggered.

<!-- END SETTLEMENT P-713 LOCAL-MINI20261129FROS7B21-G0002 revision-1 -->

<!-- BEGIN SETTLEMENT P-714 LOCAL-MINI20261129T0949A-G0001 revision-1 -->
### P-714 · Ice Hockey/NHL (2026020423) — NY Islanders @ PHI Flyers · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI20261129T0949A-G0001` · `REQ:ice-hockey:nhl-regular-season:phi-flyers:ny-islanders:2026-11-29T0037Z`.
- **Custody & timing:** `SEALED` (seal workflow run 46206211244 reported SEALED at `2026-11-29T00:25:02Z`; official scheduled start `2026-11-29T00:30:00Z`, so sealed 4m58s before it). Card research 2026-11-29T11:22:10+11:00 to 2026-11-29T11:23:23+11:00; not-started page observed 2026-11-29T11:23:23+11:00. Assessment `SEALED_BEFORE_SCHEDULED_FIRST_PLAY_UNVERIFIED`. Actual first play `NOT_VERIFIED`: no permitted page gives a wall-clock start.
- **Verified final (A):** NYI 0-2-0=2; PHI 0-0-1=1 (period sum). Decision: Regulation.
- **Sources & captures:** StatMuse box score `G0001_T0949A_statmuse.html` (SHA-256 `b37699053fe0fc44…`); Fox Sports box score `G0001_T0949A_fox.html` (SHA-256 `ae87a96c46531f78…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 WINNER FULL_GAME / FULL_GAME_INCL_OT_SO; L2 TOTAL FULL_GAME / FULL_GAME_INCL_OT_SO. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.2575 / -0.0075.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| NOT_RANKED | PHI Flyers to win (incl. OT/SO) | 0.460590484 | UNAVAILABLE | **LOSS** | no | home margin -1; home +0 -> -1 |
| R2 | NY Islanders to win (incl. OT/SO) | 0.539409516 | UNAVAILABLE | **WIN** | yes (rank 2) | home margin -1; away +0 -> +1 |
| R1 | Total Over 5.5 | 0.550284514 | UNAVAILABLE | **LOSS** | yes (rank 1) | 3 < 5.5 |
| NOT_RANKED | Total Under 5.5 | 0.449715486 | UNAVAILABLE | **WIN** | no | 3 < 5.5 |

Ranks are the registered ranks from intake `2026-11-29-1`.

**R1–R12 retrospective:** Both teams were on the second night of a back-to-back, Sorokin (.917) faced Woll (.887), and the card priced Over 5.5 at 0.550 (rank 1) and the Islanders at 0.539 (rank 2). The Islanders won 2-1 in regulation (goals by Maccelli and Schenn in the second period; York in the third). Three goals: the Over lost and the Islanders won. The card was sealed 4m58s before the scheduled start (19:30 EST); first play unverified.

**Deep-review triggers (DEEPLOSS-v1):** top side Islanders (0.539, WIN) = rank 2 · top total Over 5.5 (0.550, LOSS) = rank 1 → one review.

#### Deep loss review · P-714 · TOP_TOTAL_AND_RANK_1 · Over 5.5 goals (`DLR-2026-11-29-011`)

**1. Exact frozen claim.** L2 TOTAL OVER 5.5 including OT/SO, p = 0.550285; exact grid, final mean 6.14. Independent reproduction of the kit arithmetic (module not executed).
**2. Verified outcome.** Islanders 2-1 (periods 0-0, 2-0, 0-1; StatMuse and Fox agree). 3 goals.
**3. Distribution check.** Under a Poisson total of mean 6.14, P(total ≤ 3) is about 0.14. Row Brier 0.3028; log loss 0.800.
**4. Error decomposition.** The league mean (6.23) and season rates set the centre; both teams' back-to-back and the goaltending gap were noted but not sized. Philadelphia's 2.68 goals a game is low.
**5. Research audit.** Records, GF/GA rates, starters, absences: as cited from club and NHL pages. No breach (one incidental price snippet, disclosed and ignored).
**6. What decided the game.** Sixty minutes with three goals; both goalies held.
**7. Knowable at the cutoff?** Both back-to-backs: KNOWABLE, no measured size. The low score: NOT_KNOWABLE.
**8. Process audit.** A 0.550 number at the edge of no direction, ranked first. Back-to-back fatigue on both sides points to fewer goals, not more; the card left it at zero. This repeats `BACK_TO_BACK_FATIGUE_TOTAL_OVER` (P-694).
**9. Verdict.** **MIXED**: REGIME_IGNORED (fatigue unsized) and VARIANCE (a 14% low-score outcome).
**10. Cutoff-only counterfactual.** NOT_ASSESSABLE: no measured back-to-back effect row.
**11. Failure class and recurrence.** `REGIME_IGNORED`, alias `BACK_TO_BACK_FATIGUE_TOTAL_OVER` (now 2 reviews: P-694, P-714).
**12. Correction.** v29.5 SENS-FLIP: the card's narrative now states each row whose lean flips under a declared scenario, back-to-back included. A measured back-to-back effect row is in the v30.0 list.
**13. Matched wins.** Islanders (rank 2, 0.539) won 2-1: a coin-flip win.
**14. Honesty checklist.** PASS.

<!-- END SETTLEMENT P-714 LOCAL-MINI20261129T0949A-G0001 revision-1 -->

<!-- BEGIN SETTLEMENT P-715 LOCAL-MINI20261129T0949A-G0003 revision-1 -->
### P-715 · Basketball/NBA — OKC Thunder @ MIL Bucks · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI20261129T0949A-G0003` · `REQ:basketball:nba:mil-bucks:okc-thunder:2026-11-29T0100Z`.
- **Custody & timing:** `SEALED` (seal workflow run 46209101243 reported SEALED at `2026-11-29T01:01:05Z`; official scheduled start `2026-11-29T01:00:00Z`, so sealed 1m05s after it). Card research 2026-11-29T11:58:33+11:00 to 2026-11-29T11:59:33+11:00; not-started page observed 2026-11-29T11:58:55+11:00. Assessment `SEALED_AFTER_SCHEDULED_FIRST_PLAY_UNVERIFIED`. Actual first play `NOT_VERIFIED`: no permitted page gives a wall-clock start.
- **Verified final (A):** OKC 26-38-18-29=111; MIL 27-31-34-27=119; box OKC 44x2+18+5=111, MIL 42x2+16+19=119. Decision: Regulation.
- **Sources & captures:** StatMuse box score `G0003_T0949A_statmuse.html` (SHA-256 `fed24b3c32a2113e…`); Fox Sports NBA scores 28 Nov (score fields only) `fox_nba_2026-11-28.html` (SHA-256 `907fb1e0710ebfe6…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 HANDICAP FULL_GAME / FULL_GAME_INCL_OT; L2 TOTAL FULL_GAME / FULL_GAME_INCL_OT. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.2435 / +0.0065.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| NOT_RANKED | MIL Bucks +12.5 | 0.4921550517 | UNAVAILABLE | **WIN** | no | home margin +8; home +12.5 -> +20.5 |
| R2 | OKC Thunder -12.5 | 0.5078449483 | UNAVAILABLE | **LOSS** | yes (rank 2) | home margin +8; away -12.5 -> -20.5 |
| R1 | Total Over 222.5 | 0.5213384000 | UNAVAILABLE | **WIN** | yes (rank 1) | 230 > 222.5 |
| NOT_RANKED | Total Under 222.5 | 0.4786616000 | UNAVAILABLE | **LOSS** | no | 230 > 222.5 |

Ranks are the registered ranks from intake `2026-11-29-1`.

**R1–R12 retrospective:** The card made Oklahoma City (10-9) a 12.8-point road favourite over Milwaukee (2-18, on a back-to-back after losing at Detroit), with extensive absences on both sides unmeasured. Milwaukee won 119-111: 16 of 44 threes, 19 of 27 free throws against Oklahoma City's 5 of 9, 51 rebounds to 42, and a 34-18 third quarter. Rank 1 (Over 222.5, 0.521) won with 230; rank 2 (Thunder −12.5, 0.508) lost by 20.5. The card was sealed 1m05s after the scheduled tip.

**Deep-review triggers (DEEPLOSS-v1):** top side Thunder −12.5 (0.508, LOSS) = rank 2 · top total Over 222.5 (0.521, WIN) = rank 1 → one review.

#### Deep loss review · P-715 · TOP_SIDE · Thunder −12.5 (`DLR-2026-11-29-012`)

**1. Exact frozen claim.** L1 HANDICAP AWAY −12.5, p = 0.507845; exact grid, centre Thunder by 12.82 after a 1.8-point back-to-back adjustment, SD 15.1.
**2. Verified outcome.** Milwaukee 119-111, regulation (quarter sums and box checks pass). Thunder −12.5 missed by 20.5.
**3. Distribution check.** z = (−8 − 12.82)/15.1 = −1.38 (PIT 0.08). Row Brier 0.2579; log loss 0.709.
**4. Error decomposition.** A 20.8-point centre miss, 1.4 SD. The centre took season rates at face value for a team listed with extensive absences, without a size. The card's own 5- and 10-game windows put Milwaukee's cover at 0.77 and 0.60: recent form pointed the other way.
**5. Research audit.** StatMuse game logs: consistent. Absences "per the official 19:30 ET report": named on the card only as extensive, with no player list and no effect. No breach.
**6. What decided the game.** The free-throw line (+14 for Milwaukee), the glass (+9 rebounds) and the third quarter (+16).
**7. Knowable at the cutoff?** The absences: KNOWABLE (official report). Their size: not measured. The outcome: NOT_KNOWABLE.
**8. Process audit.** A no-direction number (0.508) with unsized absences and a sensitivity that disagreed, ranked second.
**9. Verdict.** **ERROR (process)**: it should not have been ranked. The number carried no direction and the card's own windows disagreed with it.
**10. Cutoff-only counterfactual.** The card's L10 window: P(Bucks +12.5) = 0.598; the lean flips.
**11. Failure class and recurrence.** `UNFITTED_ANALYST_ADJUSTMENT`, alias `UNMEASURED_AVAILABILITY_PRICED`.
**12. Correction.** v29.5 AVAIL-SIZE and SENS-FLIP.
**13. Matched wins.** Over 222.5 (rank 1, 0.521) won with 230: a coin-flip win.
**14. Honesty checklist.** PASS.

<!-- END SETTLEMENT P-715 LOCAL-MINI20261129T0949A-G0003 revision-1 -->

<!-- BEGIN SETTLEMENT P-716 LOCAL-MINI20261129T0949A-G0004 revision-1 -->
### P-716 · Basketball/NBA — PHI 76ers @ HOU Rockets · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI20261129T0949A-G0004` · `REQ:basketball:nba:hou-rockets:phi-76ers:2026-11-29T0130Z`.
- **Custody & timing:** `SEALED` (seal workflow run 46211222835 reported SEALED at `2026-11-29T01:27:55Z`; official scheduled start `2026-11-29T01:30:00Z`, so sealed 2m05s before it). Card research 2026-11-29T12:24:34+11:00 to 2026-11-29T12:26:02+11:00; not-started page observed 2026-11-29T12:26:02+11:00. Assessment `SEALED_BEFORE_SCHEDULED_FIRST_PLAY_UNVERIFIED`. Actual first play `NOT_VERIFIED`: no permitted page gives a wall-clock start.
- **Verified final (A):** PHI 26-24-25-18=93; HOU 36-26-31-38=131; box PHI 38x2+9+8=93, HOU 51x2+17+12=131. Decision: Regulation.
- **Sources & captures:** StatMuse box score `G0004_T0949A_statmuse.html` (SHA-256 `351a9d414b92e893…`); Fox Sports NBA scores 28 Nov (score fields only) `fox_nba_2026-11-28.html` (SHA-256 `907fb1e0710ebfe6…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 HANDICAP FULL_GAME / FULL_GAME_INCL_OT; L2 TOTAL FULL_GAME / FULL_GAME_INCL_OT. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.2827 / -0.0327.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| NOT_RANKED | HOU Rockets -13.5 | 0.3562974790 | UNAVAILABLE | **WIN** | no | home margin +38; home -13.5 -> +24.5 |
| R1 | PHI 76ers +13.5 | 0.6437025210 | UNAVAILABLE | **LOSS** | yes (rank 1) | home margin +38; away +13.5 -> -24.5 |
| R2 | Total Over 220.5 | 0.6114481302 | UNAVAILABLE | **WIN** | yes (rank 2) | 224 > 220.5 |
| NOT_RANKED | Total Under 220.5 | 0.3885518698 | UNAVAILABLE | **LOSS** | no | 224 > 220.5 |

Ranks are the registered ranks from intake `2026-11-29-1`.

**R1–R12 retrospective:** Philadelphia played at Indiana the night before. The official report had Brown, Embiid and James OUT (with Barlow, Hukporti and Wade). The card printed stress cases in which Philadelphia scoring 10 points less flips both rows. It still priced Philadelphia at full strength: 76ers +13.5 at 0.644 (rank 1). Houston won 131-93: 51 of 86 from the field (59.3%), 17 of 35 threes, 32 fast-break points to 13 and 66 in the paint to 48, with a 42-point biggest lead. Rank 1 lost by 24.5 points; rank 2 (Over 220.5) won with 224.

**Deep-review triggers (DEEPLOSS-v1):** top side 76ers +13.5 (0.644, LOSS) = rank 1 · top total Over 220.5 (0.611, WIN) = rank 2 → one review.

#### Deep loss review · P-716 · TOP_SIDE_AND_RANK_1 · 76ers +13.5 (`DLR-2026-11-29-013`)

**1. Exact frozen claim.** L1 HANDICAP AWAY +13.5, p = 0.643703; exact grid, centre Houston by 7.95 (including a 1.8-point back-to-back adjustment), SD 15.1. Sealed 2m05s before the scheduled tip.
**2. Verified outcome.** Houston 131-93, regulation (quarters 36-26, 26-24, 31-25, 38-18; sums and box checks pass). The 76ers lost by 38; +13.5 missed by 24.5.
**3. Distribution check.** z = (38 − 7.95)/15.1 = +1.99 (PIT 0.98). The card gave a Houston win by 14 or more about 36%, and by 38 or more about 2%. Row Brier 0.4144; log loss 1.032.
**4. Error decomposition.** Philadelphia's season rates (114.9/111.7) were applied to a team missing three starters including Embiid, on the second night of a back-to-back. The card's own stress cases: −5 points → Houston cover 0.485, −10 → 0.616, −15 → 0.734. The card printed them and set the effect to zero.
**5. Research audit, fact by fact.** Official injury report (page 4): TRUE as cited. Game logs and records (StatMuse): consistent. The Oct 31 example of a win without Embiid and James: correctly called "not analogous". No market breach.
**6. What decided the game.** Houston's shooting (59.3% FG, 48.6% from three) and transition (32-13 fast-break points), against a short-handed team; the game's top scorer was Houston's Sengun with 21.
**7. Knowable at the cutoff?** The three absences and the back-to-back: KNOWABLE and recorded on the card. The 38-point size: NOT_KNOWABLE.
**8. Process audit.** This is the clearest instance of the registered `UNMEASURED_AVAILABILITY_PRICED` pattern: the card had the information, printed that it reverses the direction, and priced the row as if the players were available. It conflicts with the standing owner rule that research moves the forecast its way (sized). The registered ranker then ranked it first.
**9. Verdict.** **ERROR**: the pick should not have been made. The card's own evidence said the direction depended on an unsized effect that every plausible size reversed.
**10. Cutoff-only counterfactual.** The card's own −10-point case: P(76ers +13.5) = 0.384. The pick flips to Houston.
**11. Failure class and recurrence.** `UNFITTED_ANALYST_ADJUSTMENT`, alias `UNMEASURED_AVAILABILITY_PRICED` (with P-715 the registered group has 7 reviews on 5 games, already routed to prompt 8; P-711 is recorded under `LATE_INFORMATION`, alias `STALE_AVAILABILITY_REPORT`).
**12. Correction.** v29.5 AVAIL-SIZE (this release): an OUT, doubtful or questionable player among a team's top rotation is sized from StatMuse with-and-without data (`MEASURED`); if it cannot be measured and the card's own stress case at the declared size flips the lean, the row is `UNPRICED` (a `LEAN` may be marked), so it is never scored or ranked. SENS-FLIP: a row whose own printed scenarios flip it is flagged.
**13. Matched wins.** Over 220.5 (rank 2) won with 224 because Houston alone scored 131, not because the centre (226.2) was right.
**14. Honesty checklist.** PASS.

<!-- END SETTLEMENT P-716 LOCAL-MINI20261129T0949A-G0004 revision-1 -->

## Summary-only record (no canonical ID)

<!-- BEGIN SETTLEMENT UNASSIGNED LOCAL-MINI20261129T0949A-G0002 revision-1 -->
### NOT_ASSIGNED · Basketball/NBA — IND Pacers @ CHI Bulls · revision-1

**Revision:** revision-1 · parent NONE · effective 2026-11-29T20:30:00+11:00 · affected ALL · changes NONE.
**Card state:** SETTLED.
- **Local key / native ID:** `LOCAL-MINI20261129T0949A-G0002` · `REQ:basketball:nba:chi-bulls:ind-pacers:2026-11-29T0100Z`.
- **Custody & timing:** `NOT_SUBMITTED`: request registered (workflow 46208390889); no card was dropped or sealed. The owner export holds rounded probabilities only; no card bytes, centre or inputs exist in custody. Settled descriptively; **no canonical ID** until the original card is supplied.
- **Verified final (A):** IND 32-26-26-23=107; CHI 21-29-28-30=108; box IND 38x2+10+21=107, CHI 38x2+12+20=108. Decision: Regulation.
- **Sources & captures:** StatMuse box score `G0002_T0949A_statmuse.html` (SHA-256 `e5d4e4a8780460f6…`); Fox Sports NBA scores 28 Nov (score fields only) `fox_nba_2026-11-28.html` (SHA-256 `907fb1e0710ebfe6…`). Full hashes in [EVENT_FINALS.csv](EVENT_FINALS.csv).
- **Definition:** registered contracts — L1 HANDICAP FULL_GAME / FULL_GAME_INCL_OT; L2 TOTAL FULL_GAME / FULL_GAME_INCL_OT. Operator terms unknown and not needed.
- **Card-mean Brier / d:** 0.2651 / -0.0151.

| Rank | Exact original proposition | Original p | BASELINE_P | Grade | Counts toward wins | Basis |
|---|---|---:|---|---|---|---|
| R2 | CHI Bulls +2.5 | 0.6068 | UNAVAILABLE | **WIN** | yes (rank 2) | home margin +1; home +2.5 -> +3.5 |
| NOT_RANKED | IND Pacers -2.5 | 0.3932 | UNAVAILABLE | **LOSS** | no | home margin +1; away -2.5 -> -3.5 |
| R1 | Total Over 230.5 | 0.6129 | UNAVAILABLE | **LOSS** | yes (rank 1) | 215 < 230.5 |
| NOT_RANKED | Total Under 230.5 | 0.3871 | UNAVAILABLE | **WIN** | no | 215 < 230.5 |

Ranks are the registered rule computed on the card, not registered ranks.

**R1–R12 retrospective (summary only, no canonical ID):** The chat registered this request but never dropped or sealed a card, and the export holds only rounded probabilities: Over 230.5 61.29%, Bulls +2.5 60.68%. Without the card there is no centre, no method and no inputs to audit. Chicago won 108-107 (regulation): Bulls +2.5 won and the total of 215 lost the Over by 15.5. Indiana had lost 111-87 at Philadelphia the night before (Fox scores of 27 November): a back-to-back for the Pacers, which points to fewer points, not more.

**Deep-review trigger:** top total Over 230.5 (61.29%, LOSS) = rank 1. Without the card the review is limited to the result: a 15.5-point miss on a back-to-back team, the same `BACK_TO_BACK_FATIGUE_TOTAL_OVER` pattern as P-694 and P-714, recorded here in prose only. It enters the register when the original card is supplied and imported.

<!-- END SETTLEMENT UNASSIGNED LOCAL-MINI20261129T0949A-G0002 revision-1 -->

## Requests without a card

| Card key | Disposition | Reason |
|---|---|---|
| MINI202611257E4F4FBD-G0001 | NO_FORECAST | Registered (workflow 45414020653); outcome exposure during research; L1/L2 UNPRICED. A later research-only scenario addendum in the chat log is not a card. |
| MINI202611257E4F4FBD-G0010 | NO_FORECAST | Registered (workflow 46093782567, Memphis @ Minnesota); the chat log records no numeric forecast issued. |
| MINI20261129T0949A-G0002 | RETAINED_PENDING_ORIGINAL_CARD | Registered (workflow 46208390889); no card dropped. Settled above from rounded figures; imported when the original card is supplied. |

The 7E4F4FBD log's G0007 "revised-contract addendum" (Knicks −2.5 / 221.5, 28 Nov) is a research-only reprice after the seal, not a registered contract. For the record: Knicks −2.5 lost (−3) and Under 221.5 won (213). These grades are informational and count for nothing.

## UNRESOLVED_CARRYOVER

| Canonical ID | Card key | Label | Open field | Bound | Next source | Responsible |
|---|---|---|---|---|---|---|
| P-705 | MINI202611257E4F4FBD-G0003 | L2 (both sides) | Heat runs at end of completed over 6 | 21–52 (2-21 at 3.6, 3-52 at 7.4) | cricket.com.au match-centre overs view, or a permitted ball-by-ball scorecard | next settlement run; the owner may supply the figure |

Also open on every card: actual first play (`NOT_VERIFIED`).

## Learning record (LEARN-v2 / LEARNLOG-v1)

Each settled event's final score, regulation score, decision and terminal sources are in [EVENT_FINALS.csv](EVENT_FINALS.csv) with capture hashes. No `research/learning_log/<key>/` folders exist for one-chat cards (none were opened at issue), so none are built after the result, as LEARNLOG-v1 requires. Ledger inputs: [RESULTS.csv](RESULTS.csv) and [ACTUALS.csv](ACTUALS.csv). No reference or model stage was run on these cards (NOT_RUN); no frozen shadow rows exist to settle.

**Mini-level diagnostics.** Rows with a stated probability: 52 graded. Card-mean Brier 0.263. No method is declared better or worse here, and no rank is changed. MINI_SETTLEMENT review row: [REVIEW_LOG_CANDIDATE.csv](REVIEW_LOG_CANDIDATE.csv) (disposition `PROMPT_8_ROUTED`, see the v29.5 release in this same change).

## SETTLEMENT_MANIFEST

[SETTLEMENT_CHECKS.csv](SETTLEMENT_CHECKS.csv) (S1–S19) · [MASTER_GRADES.csv](MASTER_GRADES.csv) · [EFFECTIVE_SETTLEMENT_ROWS.csv](EFFECTIVE_SETTLEMENT_ROWS.csv) · [EVENT_FINALS.csv](EVENT_FINALS.csv) · [CARD_TIMING.csv](CARD_TIMING.csv) · [FROZEN_SOURCE.csv](FROZEN_SOURCE.csv) · [INPUT_MANIFEST.csv](INPUT_MANIFEST.csv) · [LOCAL_ID_MAPPING.csv](LOCAL_ID_MAPPING.csv) · [ALL_RECORD_MAPPING.csv](ALL_RECORD_MAPPING.csv) · [SOURCE_DISCOVERY_REGISTER.csv](SOURCE_DISCOVERY_REGISTER.csv) · [SOURCE_SEARCH_ATTEMPTS.csv](SOURCE_SEARCH_ATTEMPTS.csv) · [SOURCE_ACCESS_AUDIT.csv](SOURCE_ACCESS_AUDIT.csv) · [REQUIREMENT_CLOSURE.csv](REQUIREMENT_CLOSURE.csv) · [UNRESOLVED_POST_IMPORT.csv](UNRESOLVED_POST_IMPORT.csv) · [SUMMARY_ONLY_GRADES.csv](SUMMARY_ONLY_GRADES.csv) · [RESULTS.csv](RESULTS.csv) · [ACTUALS.csv](ACTUALS.csv).
