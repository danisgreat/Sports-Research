# Comprehensive audit · ONE-CHAT cohort · 6 December 2026

Requested by the owner at 08:40 AEDT on 6 December (AUDIT-ANYTIME-v1). Scope, versions and comparisons were fixed
in advance in [SCOPE.md](SCOPE.md). Everything here is retrospective and descriptive: every result was known before
the analysis. Nothing in this audit changes a card, grade or rule (FREEZE-v2).

## Verdict

**NOT_ASSESSABLE.** No verdict is possible yet, for two separate reasons:

1. **Custody.** The score finds 98 custody problems. All of them are captures saved by sessions on 22 November to
   1 December that no longer exist in any container. While any custody problem stands, the scorer forces
   NOT_ASSESSABLE (`ml/one_chat.py`, the `if custody:` branch of the decision).
2. **Sample size.** Even with custody clean, 28 games is far short of the 100-game cohort, and the lower bound is
   well below zero.

| Measure (score at this run) | Value |
|---|---|
| Games in the scored sequence | 28 |
| Held back behind an unsettled earlier game | 5 |
| Mean d (Brier gain over 0.25 per game) | +0.0110 |
| 95% lower bound | −0.141 |
| e-value (threshold 20) | 1.07 |
| Calibration slope / intercept | 2.27 / −0.96 |
| Custody problems | 98 |
| Settlement unattainable (14-day deadline) | 0 |

A slope above 1 with a negative intercept means the stated probabilities were, if anything, too timid on this
sample. With 28 games, that cannot be told apart from noise.

Files: `SUMMARY.csv`, `SEQUENCE.csv`, `COVERAGE.csv`, `SPORT_EVIDENCE.csv`, `TABLES.csv`, `CUSTODY_PROBLEMS_at_run.csv`.

## Cohort and coverage

- **Requests and cards:** 44 admitted cards and 64 registered requests. 20 of the requests ended as dispositions:
  - 9 auto-disposed;
  - the rest were refused drops, requests that produced no card, a blocked tool, outcome exposure, or a game found
    too late.
- **Timing:**

  | Timing class | Cards |
  |---|---|
  | Sealed before start (server time) | 36 |
  | Sealed after start (3 to 14 minutes after the listed start) | 3 |
  | Sealed after play had begun | 1 |
  | Timing unknown | 4 |

  - Median seal lead: 2.8 minutes.
  - Seven sequence games were sealed 3 to 14 minutes after the listed start, and LATE-GRACE-v1 admitted them.
- **Exclusions from the sequence:**

  | Reason | Cards |
  |---|---|
  | Unpriced supplied line | 4 |
  | Not fully settled (Punks v Prizma; Capitals @ Flames) | 2 |
  | First play unverified | 1 |

- **Held back (5):** Leverkusen, Leipzig, Ässät, Pelicans and Man United are settled but sit behind the unsettled
  Punks v Prizma. Their mean d is shown below only as description. It must not drive any stopping decision.
- **MISSING facts:** 64% of required facts were missing at sealing, and 67% for cards sealed 0 to 15 minutes before
  the start.

Per-card rows are in `COHORT_CARD_ROWS.csv`.

## Descriptive results (not a verdict)

| Slice | Cards | Mean d |
|---|---|---|
| All 38 fully settled priced cards | 38 | +0.023 |
| Basketball | 18 | −0.005 |
| Ice Hockey | 9 | +0.010 |
| Cricket | 6 | +0.025 |
| Soccer | 5 | +0.147 |

- **Favoured side:** won 44 of 80 settled priced line-sides.
- **Rank 1 lines:** 20 games, mean stated p 0.64, win rate 0.45.
- **Calibration:** in the 0.50–0.55 and 0.55–0.60 bands the favoured side won about 35% of the time. This is the
  weakest part of the record. It is consistent with forced ranks on weak slates (see the deep-loss patterns below).
- **By sport:** every sport slice is under 20 cards, so no sport-level claim is supportable.

## Settlement sources

- Effective sources of record:

  | Source | Line-sides |
  |---|---|
  | StatMuse | 42 |
  | Fox Sports | 28 |
  | Futbol24 | 26 |
  | TheSportsDB | 22 |
  | Others | Fewer each |

- No search-results page remains as a source of record (see the 6 December follow-up).
- Two refused feeds still sit behind rows:
  - The keyed hockeytech feed is behind G0005 (AHL, 18 Nov), an excluded card.
  - The apiv2.cricket.com.au feed is behind MINI…7E4F-G0003 L1.
  - Both are custody problems now; see below.

## Custody repair: what was done and why the rows are not scored

The owner approved re-capturing the lost result pages and appending same-grade correction rows.

**Re-captured or re-sourced:** 40 of the 49 affected lines. Every grade was confirmed. Evidence is in
`RECAPTURE_EVIDENCE.csv`, with new SHA-256 and paths under `2026-12-06-3/`.

| Group | Lines | Source now |
|---|---|---|
| Same page re-opened | 26 | Fox box scores for 5 games (3 NBA, 2 NCAAB), each with a period sum check. StatMuse game pages for 8 NBA/NHL games, reached through the original "ask" URL's redirect (target checked ALLOWED); four of them show the final only. |
| Pistons @ Pelicans | 2 | StatMuse game page (Fox page now 404): DET 122–109 |
| Illawarra v Adelaide (NBL) | 2 | ESPN AU box score, quarters sum to 103–97 |
| Strikers v Renegades (WBBL 28th) | 2 | ESPN AU scorecard: Renegades 165/4; 34 at 6.6 overs bounds the 6-over score below 42.5 |
| Stars v Renegades (WBBL 32nd), L1 | 1 | ESPN AU scorecard: Stars 159/7 in 20 overs. The match itself was **No result** (rain in the chase); the contract is the Stars innings only, which was complete, so the grade stands |
| Renegades v Heat (WBBL 33rd), L1 | 1 | ESPN AU scorecard: Heat 137/8 |
| 3rd T20I Australia v England | 2 | ESPN AU scorecard: 108 all out; powerplay overs 0.1–6.0 = 64 runs. Replaces a cricket.com.au narrative report, which CORE:49 does not allow |
| Chiba v Akita (B.League) | 2 | TheSportsDB team page: 89–84 on 18 Nov (final only, class C) |
| Beer Sheva v Ness Ziona (Israel) | 2 | TheSportsDB team page: 90–80 on 20 Nov (final only, class C; total 170 against 169.5) |
| WBBL Final L1 (5 Dec) | 1 | ESPN AU scorecard, replacing the cricket.com.au narrative report |

Total in the table: 40 lines from the lost captures, plus the WBBL Final re-source. Of the 49 lines with lost
captures, 40 are covered; 9 are not:

| Card | Lines | Why not |
|---|---|---|
| AHL Crunch v Americans (18 Nov, excluded card) | L1–L3 | Original is a keyed feed (refused). TheSportsDB team pages list only the latest results. theahl.com was refused earlier. |
| NCAAB USC Upstate v Samford | L1–L2 | Club sites give RULES_UNKNOWN. StatMuse has no page. Fox's date page does not list the game. |
| NCAAB Washington St v Sam Houston | L1–L2 | Fox page now 404. StatMuse has no page. |
| Stars 6-over score (WBBL 32nd), L2 | 1 | ESPN AU commentary loads only the last overs. The scorecard bounds it between 38 and 80, which does not decide 41.5. |
| Heat 6-over score (WBBL 33rd), L2 | 1 | Same. The scorecard bounds it between 21 and 52, which does not decide 44.5. |

**Why the rows are kept as evidence, not as scored outcome rows.** A trial score with them in
`research/one_chat/outcomes/` showed two code facts that the approved plan did not anticipate:

1. **Custody is checked on every row, superseded ones included** (`ml/one_chat.py`, outcome reader). Keeping the
   originals, as approved, keeps all 98 problems no matter how many correction rows are added. Custody went from 98 to
   99 (the new, uncommitted file was the extra one).
2. **The latest row's `settled_at` decides the 14-day deadline.** A correction made today supersedes the original
   row, so games from 18–29 November were treated as settled too late. Ten games became SETTLEMENT_UNATTAINABLE, and
   the sequence fell from 28 to 20 games.

Committing those rows would have damaged the score, so they were moved to this folder. The score above uses only
the committed outcome files.

**What would clear custody (owner decision; a rule change under FREEZE-v2):** either of

- a rule that lets a later same-grade row with a verified capture cure an earlier row's custody problem, while the
  deadline keeps using the original settlement time; or
- restoring the original captures, if a copy exists anywhere (for example on the owner's computer).

**Captures branch.** Raw captures for 5 and 6 December and the re-captures are on the `captures` branch, which is
data only and never merged.

- Seven Fox Sports HTML files are left out because Fox's page code embeds a third-party API token. GitHub's push
  protection refused the push, and the token is not ours to publish.
- Their text extracts and SHA-256 are kept on the branch (see its README).
- None of those seven files is cited by a scored row.

## Framework against code and practice

Each defect below was verified against the files.

| # | Finding | Evidence |
|---|---|---|
| D1 | "Never grade from a search snippet" is not enforced in code. | Committed `outcomes/2026-12-06-1` still carries Bing sources for Djurgården (superseded by same-grade rows). The `not_started_source` for MINI…0335A is a Bing URL. |
| D2 | RUNBOOK:73 says to pass ALL intake folders. Doing so crashes the scorer ("card appears in two intakes"). | Only the latest intake can be passed. |
| D3 | Corrections cannot change a grade. A different grade raises an error, and same-grade rows win by command-line order. | `ml/one_chat.py` (two outcome rows give different grades). There is no documented route for a genuine regrade. |
| D4 | Custody makes every fresh container NOT_ASSESSABLE until the captures are restored. | Captures live outside the repo. This is the cause of the current verdict. |
| D5 | The cohort guard reads `research/one_chat/scores/*/COHORT.csv`, which does not exist. | The guard never fires. |
| D6 | CORE:49 (settle from a box score with a sum check) is broken in practice. | WBBL Final L1 was graded from a narrative report (now re-sourced). The SHL, AHL, B.League and Israel grades rest on TheSportsDB finals with no linescore. |
| D7 | No OWNER-CAPTURE route at settlement in RUNBOOK §4. | Punks v Prizma has no permitted source. |
| D8 (new) | Custody is checked per row, not per effective row. A correction row sets a new deadline clock. | See "Custody repair" above. |
| D9 (new) | Captures can carry third-party secrets embedded by the site. | Fox box-score HTML; push protection caught it. Captures should be scanned before they are committed. |

**Stale or wrong documentation:**

- **RUNBOOK:**
  - Line 141 has a broken link; it needs `../external/`.
  - It names brief v29.5; the current brief is v30.0. ACTIVE_FILE_INDEX does the same.
- **CURRENT_STATE:**
  - The scoreboard (lines 117–118) is stale.
  - Line 63 says FREEZE-v1; FREEZE-v2 applies.
  - Plan amendments are not linked.
- **Prompt 6:** its "100-game assessment" points to external evaluate v24.19 and SCV-v14.
- **CLI:**
  - A bare `ml learning-status` fails; it needs `--store`.
  - `python -m ml --help` prints "unknown command".
- **Other documents:**
  - AUDIT_REVIEW_PROTOCOL is out of date.
  - The source-routes README counts are 187/108; the files hold 194/110.
- **Source rows:**
  - TheSportsDB rows show `access_status` BLOCKED_FOR_AI while their notes say script readers are allowed.
  - The AHL rows carry a note copied from the Liiga row.

**Observations (not defects):**

- The hold-back rule includes games that could never count, such as G0009, which was sealed after the start.
- The whole-card UNPRICED exclusion is not documented.
- Auto-dispose needs `--publish` before scoring.

**Process slips in this session's own work:**

- shl.se was rendered once before its access check.
- The disposition count moved from 19 to 20 between reports without explanation. The 20th is the 36ers request
  closed as no-forecast.

## Deep-loss patterns (for prompt 8, proposal only)

There are 54 deep-loss reviews in the register:

| Verdict | Reviews |
|---|---|
| VARIANCE | 22 |
| ERROR | 16 |
| MIXED | 9 |
| MODEL_LIMIT | 7 |

Classes seen three or more times since P-686:

| Class | Count |
|---|---|
| BASKETBALL_TOTAL_WITHOUT_PACE_MODEL | 5 |
| UNFITTED_ANALYST_ADJUSTMENT | 4 |
| REGIME_IGNORED | 3 |
| WEAK_SLATE_FORCED_RANK | 3 |
| UNMEASURED_AVAILABILITY_PRICED (alias) | 3 |

These route to prompt 8 as proposals. Nothing here changes a rule. The register holds no ONE-CHAT cards yet, so
ONE-CHAT losses are not in these counts. Tally: `DEEP_LOSS_TALLY.csv`.

## Model lanes

`ml learning-status --store` (`LEARNING_STATUS_at_run.md`):

- 6,124 settled games are in the store, but 0 are ML-admissible, with 0 frozen model forecasts and 0 prospective
  evaluation games.
- The interim and comprehensive learning reviews show as DUE on counts. With nothing admissible, there is nothing to
  promote.

## Scope correction

[SCOPE.md](SCOPE.md) lists the legacy cards since the last comprehensive audit as P-686 to P-696. That is wrong: the
range is **P-686 to P-716**, 31 cards from three imports (22 November ×2 and 29 November). They are PICKS_V2 cards
under the old method. They were listed, not re-scored, as SCOPE said.

## Still open

| Item | State |
|---|---|
| Capitals @ Flames (MINI20261206T0737A-G0001) | Settled after the report was first written; see the addendum below. |
| Punks v Prizma (MINI20261206T0130A-G0001) | No permitted source. It holds back five settled cards. The owner can paste the final under OWNER-CAPTURE-v1. Deadline 20 December. |

## Recommendations (each needs the owner's decision)

1. **Custody:** decide between the cure rule above and restoring the original captures. Until one happens, no
   ONE-CHAT verdict is possible.
2. **Captures in the repo flow:**
   - commit captures to the `captures` branch at settlement time, not afterwards;
   - scan them for embedded secrets first.
3. **Enforcement:** enforce in code the search-snippet ban (D1) and the box-score/sum-check rule (D6). For example,
   require a linescore field, or a class C flag that the report shows.
4. **Documentation:** fix the RUNBOOK intake instruction (D2), the cohort guard path (D5) and the stale documents
   listed above.
5. **Cricket phase lines:** a permitted over-by-over source should be named before more 6-over lines are sealed. Two
   such lines now cannot be re-verified.

No price, odds or tip was read for this audit.

## Addendum: Capitals @ Flames settled (10:27 AEDT, 6 December)

- **Result:** Washington 10, Calgary 3, all in regulation. By period: 5–2, 4–0, 1–1; the sums check (10 and 3).
- **Sources:**
  - Of record: the ESPN AU game page (`https://www.espn.com.au/nhl/game/_/gameId/401892863`), with linescore and sum
    check. Capture `2026-12-06-4/G0737A_espn.html`.
  - Confirming: StatMuse, final only (`2026-12-06-4/G0737A_statmuse.html`).
  - Fox Sports' box score returned "page not found" to the renderer, so it is not used.
- **Grades** (`research/one_chat/outcomes/2026-12-06-4/OUTCOMES.csv`):

  | Line | Winning side |
  |---|---|
  | L1 handicap | AWAY −0.5 |
  | L2 handicap | AWAY −1.5 (HOME +1.5 loses) |
  | L3 total | OVER 6.5 (13 goals) |

- **Card:** sealed before the start on server time, eligible.
- **Effect on the score:** none. The card is a sequence candidate, but it is held back behind Punks v Prizma, so the
  score is unchanged: 28 games in sequence, 6 held back, e-value 1.07, custody 98.
- **Descriptive mean d** from stated p is about −0.096. Most of it comes from L2: HOME +1.5 at p 0.73 lost.
- **Process note:** the first draft of these rows wrote the event identity with `wsh-capitals`. The frozen request
  says `was-capitals`. The scorer caught the mismatch as a custody problem, and it was corrected before the push.
