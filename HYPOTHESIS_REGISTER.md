# Hypothesis register: what is proposed, what is pre-registered, what has been tested

**Version HYP-2026.10.12-v3 (Markdown only).** The v3 amendment of 2026-10-12, below, completes the acceptance designs (audit R25) and registers FC11-FORM, FC11-MIX, FC11-DELTA and FC11-BIAS. The earlier text is unchanged. Document implementation, data readiness and predictive acceptance are separate. Current definitions are in CURRENT_RULES, SELECTION_RULES and SCORING_AND_VALIDATION. Original registrations below are preserved as dated historical protocols; their old arithmetic, sample-power claims and now-contradictory operating instructions do not override v10. No issued forecast is changed. Removed executable registries remain historical.

## October 11 v10 amendments — registered before future v10 collection

Authority: user requested replacement of prompts 1–8 and alignment of supporting rules, then invoked prompt 8. Source cohort P-557–P-576 is development evidence already inspected, not a future test. Full map: [implementation](research/verification/framework_change_2026-10-11-1/IMPLEMENTATION.md).

Start trigger: first actual issued card that reads MDS-2026.10.11-v10.0. Record its ID/time when it exists; currently NONE. Include every requested event in coverage. Predictive pairs require original numeric candidate and same-contract baseline, verified timing and resolved field/definition, with all excluded events counted. Separate league/format/endpoint/policy; average rows within event and events within week. No retrospective baseline or gate reconstruction enters the test.

| Amendment | Frozen comparison / collection floor | Acceptance design and stopping | Current status |
|---|---|---|---|
| FC10-BASELINE-v1 (RET-02) | BASELINE_LEAGUE_V1 versus original card on identical primary lines; freeze recipe/source/parameters at issue; at least 40 events and 8 ISO weeks | Primary paired event/week Brier difference; negative favours card; log loss and calibration/coverage guardrails. No promotion without a predeclared meaningful effect, precision/power rationale and fixed evaluation endpoint. These numerical design inputs remain unestimated and must be registered before a promotion cohort; this initial collection is feasibility/development only | RECORDING_ACTIVE; PREDICTIVE_ACCEPTANCE_BLOCKED_DESIGN; 0 paired events |
| FC10-GATE-v1 (RET-03) | Original gate and different-quantity shadow gate, same constants; original ≥8-week/≥30 shadow-PASS floor retained | Measure gate feasibility, selection coverage and original probabilities/outcomes; no replacement merely to obtain PASS. Hypothesis: shadow partition improves useful discrimination without calibration or coverage harm. Meaningful effect and group sample plan still required; no optional early win declaration | SHADOW_READY; BLOCKED_DESIGN; 0 events |
| FC10-PAIR-v1 (RET-04 / XCARD-6) | P_ORDER_V2 primary pair; RET04 highest-p different-quantity and XCARD6 minimum-joint shadows frozen separately; original RET04 ≥40-event/4-week floor | Compare paired proper scores/expected primary wins, coverage and correctly conditioned joint-loss events; different quantity does not imply independence. Hypothesis: a shadow improves a predeclared utility without score deterioration; utility/noninferiority tolerance/sample plan must be fixed before promotion cohort | SHADOW_READY; BLOCKED_DESIGN; 0 events |
| FC10-PROFILE-v1 (RET-01) | Audited refreshed NBL profile versus retained old profile, same future games/lines; original 12-event/4-week floor is monitoring only | Data coverage and endpoint checks first. Future paired Brier and score MAE/bias, with predeclared practical bias/calibration tolerances and sample plan. A CI containing zero or mean absolute z in an arbitrary band is insufficient. No +16.8 offset inferred from three games | DATA_PENDING; BLOCKED_DESIGN (data readiness superseded by the dated update of 2026-10-11 below: DATA_READY; predictive acceptance still BLOCKED_DESIGN) |

Any amendment to these designs gets a new dated version before its new evaluation cohort. Minimum collection counts do not demonstrate statistical power. Evaluate only at the predeclared endpoint; integrity/source failures can suspend affected comparisons immediately, with exclusions preserved. Rollback uses a forward revision, never erasure of failed outcomes.

Operational monitoring (not predictive acceptance): next 40 requested events track ≥90% verified pregame with at least five scheduled minutes at issue (RET-05); next 10 KBO cards track ≥8 A-grade field-owner settlements (RET-06); next 40 cards track zero arithmetic/gate/vocabulary violations (RET-07). No requested research is suppressed to meet these targets. Actual collection is 0 at release. Fix baseline inconsistency or false-positive checks transparently rather than dropping evidence requirements.

### Dated status update, 2026-10-11 (run 2: NBL profile refresh and data audits)

Source: [framework_change_2026-10-11-2](research/verification/framework_change_2026-10-11-2/IMPLEMENTATION.md). This adds to the table above; it does not edit it.

- **FC10-PROFILE-v1 (RET-01): definitions frozen now, before any card uses them.** Candidate = the NBL row of `LP-2026.10.11-v2` (2023-25, n 450: mean home 92.35, away 90.79, total 183.14; margin SD 16.34; total SD 19.26; corr 0.163; overtime 4.0%). Baseline = the retained NBL row of `LP-2026.10.09-v1` (2022-24, n 425: 91.41, 89.72, 181.13; 15.28; 19.53; 0.241; 4.7%). Start trigger: the first NBL card that cites `LP-2026.10.11-v2`; currently none, so 0 events. Unit: the NBL event; compare the two priors on identical games and lines with paired signed and absolute total error and paired Brier on the card's rows, rows averaged within event and events within ISO week. Cohort exclusions are counted. **Not registered, because the inputs are not known:** the practical bias tolerance, the effect size that would count as better and the sample plan. Until they are set, predictive acceptance stays blocked.
- **Status.** Data readiness: `DATA_READY` (profile refreshed, window comparison, schedule reconciliation and a 29-game 2026-27 snapshot; limits in the audit). Predictive acceptance: `BLOCKED_DESIGN`. The original 12-event, 4-week floor is monitoring only.
- **The +16.8 finding, re-read.** The three-card excess was not a stable offset. The 29 games played to 2026-10-11 average 187.4 against 183.1 (z 1.1) for the new row and 181.1 (z 1.7) for the retained prior; no 2026-27 shift is established. No offset is applied.
- **Data defects found in the archive (not hypotheses; nothing repaired).** The NBL 2025 file has blank dates on its regular-season rows, 14 post-season rows typed `Regular Season` and some quarter columns that do not sum; the KBO and NPB `Extra Innings` and `Innings Played` columns are placeholder defaults, so the extras shares were withdrawn from the profile. See ARCHIVE_USE_GUIDE §8.
- **Open and untouched:** FC10-BASELINE-v1, FC10-GATE-v1 and FC10-PAIR-v1 (0 events each), the operational monitoring targets (0 collected) and the lineage audit.

## October 12 v3 amendment — completed designs (R25) and new registrations, before any v11 card

Authority: [framework change 2026-10-12-1](research/verification/framework_change_2026-10-12-1/IMPLEMENTATION.md). This adds to the tables above and edits none of them. The design inputs below were chosen **before any v11 outcome exists** (0 v11 cards at registration). They may be amended only by a dated entry made before the stage-2 cohort of the affected experiment starts.

### Common design for every FC10 and FC11 predictive test (two-stage, internal pilot)

| Element | Fixed now |
|---|---|
| Unit and aggregation | The event. Paired row differences are averaged within the event (equal weight over the available rows of the test), then events within ISO week. The week mean is the analysis unit (SCORING §5) |
| Primary metric | Paired Brier difference d = Brier(candidate) − Brier(comparator) on identical frozen rows. Negative favours the candidate. FC11-FORM and FC11-BIAS use paired squared error of the expected total instead (below) |
| Secondary | Paired log-loss difference (finite rows only); calibration-in-the-large \|mean p − hit rate\| on the candidate rows; for gate and pair tests, Rank-1/Rank-2 win rates with Wilson intervals (descriptive) |
| Guardrails (must hold for acceptance) | Calibration-in-the-large ≤ 0.05; paired-row coverage ≥ 80% of eligible events, otherwise `COVERAGE_INSUFFICIENT`; headline evidence view (A/B) and sensitivity view (adding C/E) agree in sign |
| Error rates | α = 0.025 one-sided (0.05 two-sided); power 0.80 |
| Stage 1 (pilot, held out) | From the start trigger to the later of 8 ISO weeks and 40 eligible events. Estimates only SD_w, the standard deviation of week means of d. **No efficacy conclusion is drawn from stage 1, and its events are excluded from the confirmatory test** |
| Sample size, frozen at the end of stage 1 | weeks needed = ⌈((1.960 + 0.842) × SD_w ÷ δ)²⌉, minimum 8. Recorded in a dated entry here before any stage-2 outcome is observed. If it exceeds 52 weeks, the test is recorded `INFEASIBLE_AT_THIS_EFFECT` and not run |
| Stage 2 (confirmatory) | Starts with the first eligible event issued after that dated entry. One analysis, at the frozen number of weeks, with no interim efficacy looks. Integrity or source failures may suspend affected events, which stay counted as exclusions |
| Decision | Superiority: the upper bound of the one-sided 97.5% interval of mean d (t-interval over week means) is below −δ_min (stated per test). Non-inferiority, where stated: the upper bound is below +NI. Both require the guardrails |
| Dependence | Week blocks. Sensitivity: repeat excluding the events of the most frequent team; a sign change blocks acceptance |
| Multiplicity | Holm adjustment across the primary tests that reach their analysis point within the same calendar month |
| Rollback | Forward revision only; failed results stay visible |

### Per-test inputs

| ID | Candidate vs comparator | Start trigger | Effect δ (for sizing) / decision threshold | Status |
|---|---|---|---|---|
| FC10-BASELINE-v1 | Card p_card vs BASELINE_LEAGUE_V1 on primary rows | First v11 numeric card with a frozen BASELINE_P | δ = 0.010 Brier; superiority if the upper bound is < 0 and the point estimate ≤ −0.005 | DESIGN_REGISTERED; STAGE_1_PENDING; 0 events |
| FC10-GATE-v1 | Rank-1 Brier skill (vs BASELINE_P) of original-gate PASS cards minus that of RANK1_UNSTABLE cards; shadow RET03 partition reported alongside | First v11 card with a printed gate | δ = 0.020 Brier skill between groups. Each group needs ≥ 30 events in stage 2; otherwise `INSUFFICIENT_PASS_CARDS` | DESIGN_REGISTERED; STAGE_1_PENDING |
| FC10-PAIR-v1 | Shadow Rank 2 (RET04, XCARD6 separately) vs primary Rank 2 on the same events | First v11 card with a frozen shadow Rank 2 | Non-inferiority NI = 0.005 Brier; superiority δ = 0.010 | DESIGN_REGISTERED; STAGE_1_PENDING |
| FC10-PROFILE-v1 | NBL `LP-2026.10.11-v2` vs the retained 2022–24 prior, same games | First NBL card citing v2 | Paired squared error of expected total. δ = 5% reduction of the comparator's mean squared error. Bias tolerance \|mean error\| ≤ 3.0 points | DESIGN_REGISTERED; STAGE_1_PENDING |
| **FC11-FORM-v1** (PR-01) | Expected total and margin from (a) the L20/season shrunk rate vs (b) no form adjustment, and (c) the four-window recency blend vs (a) | First mini-log-7 card that prints form windows | Paired squared error of expected total and margin. δ = 3% reduction of the comparator's mean squared error (the historical recency study found 1–10% effects) | REGISTERED; 0 events |
| **FC11-MIX-v1** (PR-03) | Mixture p_card vs `p_base` on identical rows of mixture-priced cards | First mini-log-7 card priced from a mixture | Non-inferiority NI = 0.002 Brier; superiority δ = 0.005. Also reported: hit rate vs mean p in the 0.80–0.90 band | REGISTERED; 0 events |
| **FC11-DELTA-v1** (PR-05) | `SHADOW_RANK_DELTA` top two vs primary top two: paired Brier skill against BASELINE_P | First mini-log-7 card with ≥ 2 baselined rows | δ = 0.010 Brier skill | REGISTERED; 0 events |
| **FC11-BIAS-v1** (PR-09) | Per sport and league, a bias-corrected expected total (prior cards' mean error, shrunk by n/(n+20)) vs uncorrected, as a shadow only | Starts per league once that league has the cards the 2026-10-11 retrospective estimated: basketball 56, ice hockey 82, soccer 94, KBO 121 | A correction is promoted only if stage 2 shows a ≥ 5% reduction of squared total error and the bias interval excludes 0 | REGISTERED; 0 events; no correction applied now |

Operational targets stay monitoring only: RET-05 (≥ 90% buffered pregame), RET-06 (KBO evidence A), RET-07 (zero arithmetic, gate or vocabulary violations); add C17–C20 compliance on the next 40 mini-log-7 cards.

## Preserved earlier registrations and status snapshots

The following text records what was proposed or believed at the time. The new amendments do not silently rewrite its acceptance tests or claim they passed.

## How a hypothesis is tested without code

1. **Pre-register in this file** before the cohort starts: the hypothesis, the baseline, the candidate method, the cohort rule, the number of rows and weeks, the effect size and the acceptance rule. Do not edit it afterwards; add a dated line.
2. **Record the method on each card** (the card's distribution object and adjustments table). The cohort is every card that meets the cohort rule after the registration date.
3. **Score by hand** at the retrospective (prompt 6): for each row, Brier = (p - outcome)^2; the candidate's mean minus the baseline's mean; group by ISO week; take the mean and standard error across weeks; the 95% interval is the mean plus or minus 1.96 standard errors.
4. **Accept** only if the interval's upper bound is below 0 for Brier and log loss, the calibration slope's interval contains 1, and at least 8 week-blocks are in the sample.
5. **Report honestly** if the cohort is infeasible. Rows and weeks below are computed at 20 cards a week, power 0.8 and one-sided alpha 0.025; "not feasible" means more than 26 weeks.

## Pre-registered cross-card experiments (XCARD)

All six were registered but never run. The candidate engines that were meant to price them were removed with the runtime; each is now priced by hand from the sport block in [research/prompts/1_GAME_CARD.md](research/prompts/1_GAME_CARD.md). Because the comparison now depends on analyst arithmetic, record the full grid parameters on every card in the cohort. XCARD-6 additionally needs the priced ladder in each card's appendix A5 so the shadow Rank 2 can be graded from the final score.

| ID | Sport | Failure class | Hypothesis | Baseline | Candidate method (now by hand) | Cohort | Rows | Weeks | Effect | Status |
|---|---|---|---|---|---|---|---:|---:|---:|---|
| XCARD-1 | Soccer | FIRST_HALF_GOAL_OVERSELECTION | A fitted half-split model (separate first/second-half rates with a per-half correction) prices first-half goal rows with lower Brier loss than the analyst first-half estimate used on cards P-148, P-234, P-250, P-342 and P-377. | analyst first-half probability stated on the card | Separate first-half and second-half lambda in the Dixon-Coles grid (SELECTION_RULES section 5). | every 1st-half goals row (Over/Under/BTTS-1H) on a soccer card issued after the freeze; both models price the same row | 164 | 24 | -0.02 | REGISTERED_NOT_RUN |
| XCARD-2 | Baseball | RUNLINE_CUSHION_CEILING | A bivariate run model with a shared environment shock and starter-leash mixture prices +1.5 run-line rows with lower Brier loss than the analyst cushion estimate, removing the cushion ceiling seen on P-274, P-524, P-544 and P-547. | analyst cushion probability on the card | Run-line price from the negative-binomial environment model of the baseball sport block. | every baseball run-line row (+1.5 or -1.5, either side) on a baseball card issued after the freeze | 170 | 22 | -0.015 | REGISTERED_NOT_RUN |
| XCARD-3 | Basketball | BASKETBALL_TOTAL_WITHOUT_PACE_MODEL | A pace x efficiency bivariate model with a calibrated total spread prices combined-total rows with lower Brier loss than a raw points-average total, addressing P-527, P-548 and P-553. | raw points-per-game average total | Pace x efficiency total and margin from the basketball sport block. | every combined-total Over/Under row on a basketball card issued after the freeze | 214 | 36 | -0.015 | REGISTERED_NOT_RUN (not feasible within 26 weeks at 20 cards per week) |
| XCARD-4 | Tennis | TENNIS_IID_UNDERDISPERSION | The exact point-to-match tree with a match-level form shock prices total-games and set-score rows with lower Brier loss than the i.i.d. tree, whose deciding-set rate was 0.50 against a 0.358 population rate (P-541, P-551, P-555). | same tree with form_sigma = 0 (i.i.d.) | Exact point-to-match tree with a match-level form shock (tennis sport block). | every total-games and games-handicap row on a tennis card issued after the freeze | 175 | 59 | -0.02 | REGISTERED_NOT_RUN (not feasible within 26 weeks at 20 cards per week) |
| XCARD-5 | All | WEAK_SLATE_FORCED_RANK | Cards whose Rank 1 passes the gate (p_card >= 0.62 and a lead of >= 0.04 over the best non-complementary alternative) win Rank 1 at least 5 points more often than cards labelled RANK1_UNSTABLE (PRD-03; also covers P-234 and P-520). | ungated Rank 1 (the RANK1_UNSTABLE cohort) | Rank-1 gate in force (SELECTION_RULES section 2). | Rank 1 of every card issued after the freeze; the gate label is recorded on the card before the event | 6633 | 332 | 0.05 | REGISTERED_NOT_RUN (not feasible within 26 weeks at 20 cards per week) |
| XCARD-6 | All | SHARED_DRIVER_TOP_TWO | Choosing Rank 2 to minimise P(Rank 1 and Rank 2 both lose) lowers the realised TOP2_ALL_LOST rate against choosing the next-highest p_card row (PRD-02; P-176, P-492, P-541, P-549, P-555). | Rank 2 = next-highest p_card (shadow row, graded from the final score) | Rank-2 diversification by joint top-two failure (SELECTION_RULES section 3). | every card issued after the freeze; the shadow Rank 2 comes from the priced ladder (appendix A5) and is graded from the final score. Requires the machine-readable ladder; until it exists the experiment is REGISTERED_BLOCKED | 1960 | 98 | -0.05 | REGISTERED_BLOCKED (not feasible within 26 weeks at 20 cards per week) |

## Selection-rule experiment

**SEL-1** (also XCARD-5): the provisional Rank-1 gate in [RULES_REFERENCE.md (SELECTION_RULES)](RULES_REFERENCE.md#part-b-selection_rules) §2 stays provisional until at least 8 weeks of cards have been issued with the gate label printed before the event. The test compares the Rank-1 win rate of `PASS` cards with `RANK1_UNSTABLE` cards. Until then the numbers do not change.

## Retrospective proposals (RIP)

Eleven proposals came out of the P-527 to P-537 reviews. They are retained verbatim as `PROPOSED_NOT_TESTED`. A written acceptance rule is not a passed experiment. Further proposal sets, for 4 events in the all-log resolution (2026-10-05), 12 events in the mini rollover (2026-10-08) and 65 events in the carryover review (2026-10-08), were stored as JSON files under `research/verification/` that were removed; their text is recoverable from commit `37203fc2b`. Each remains `PROPOSED_NOT_TESTED`.

| Proposal | Card | Event | Hypothesis and acceptance test | Status |
|---|---|---|---|---|
| RIP-20261005-P-527 | P-527 | Hapoel Tel Aviv vs Real Madrid | Prospectively test whether forecast margin and total need separate rotation/pace scenarios in high-scoring comeback games. Before future games lock both scenario probabilities and use identical endpoints; compare paired proper scores against the unchanged model on a preregistered holdout, with event-clustered uncertainty. Accept only improvement whose confidence interval excludes zero and whose calibration does not deteriorate; this game is excluded from that test. | PROPOSED_NOT_TESTED |
| RIP-20261005-P-528 | P-528 | Grand Rapids Griffins at Cleveland Monsters | For a prospective AHL sample, lock goalie confirmation and special-teams exposure before issuance and test a separate empty-net tail against a model that omits it. Use event-level paired log loss/Brier on identical full-game totals, with sample size fixed by power analysis before collection. Accept only a positive held-out improvement with confidence interval excluding zero; do not train on this retrospectively imported result. | PROPOSED_NOT_TESTED |
| RIP-20261005-P-529 | P-529 | Philadelphia Flyers at New Jersey Devils | On future NHL cards lock distinct regulation and full-game IDs/endpoints and goalie evidence before cutoff. Test a regulation draw component plus conditional OT winner model against a single winner model, using the same predeclared games and paired proper scores. Accept only held-out improvement with event-clustered confidence interval above zero and endpoint audit completeness of 100%; this game supplies a diagnostic example only. | PROPOSED_NOT_TESTED |
| RIP-20261005-P-530 | P-530 | Philadelphia Phillies at Atlanta Braves, Wild Card Game 3 | Prospectively separate opener/bulk-pitcher workload from named-starter identity and require measured wind direction before applying weather adjustments. Lock p_model and p_card on identical full-game rows. On a preregistered held-out sample accept the added features only if paired proper-score improvement has confidence interval above zero and no timing/identity failures; this late imported card is excluded. | PROPOSED_NOT_TESTED |
| RIP-20261005-P-531 | P-531 | Indiana Fever at Las Vegas Aces, First Round Game 3 | Prospectively lock a joint team-score/margin distribution and actual starting-unit confirmation rather than treating recent totals and underdog covers as independent support. Test the closing-separation and one-team-scoring-floor features on a preregistered holdout against the unchanged baseline; require improved event-level proper scores with confidence interval above zero and stable margin/total calibration. Do not use this late card for performance estimation. | PROPOSED_NOT_TESTED |
| RIP-20261005-P-532 | P-532 | Tasmania JackJumpers vs Melbourne United | In a future preregistered NBL shadow cohort test team-level free-throw conversion and offensive-rebound scenarios separately from pace, with injury availability locked before start. Require held-out paired proper-score improvement versus the unchanged baseline with event-clustered confidence interval excluding zero and unchanged NO_FORECAST eligibility rules. This intake-only event is excluded from live-card performance. | PROPOSED_NOT_TESTED |
| RIP-20261005-P-533 | P-533 | KIA Tigers at LG Twins | Prospectively lock supplied-contract IDs before ranking and model regulation late-inning tie-state scoring separately from extra innings. Compare the added late-run component to unchanged totals on a preregistered KBO holdout, using identical endpoints and event-level proper scores. Accept only improvement with confidence interval excluding zero plus 100% supplied-to-ranked contract matching; this retrospective event is excluded. | PROPOSED_NOT_TESTED |
| RIP-20261005-P-534 | P-534 | Sydney Roosters vs Newcastle Knights, Grand Final | Prospectively estimate separate outright-win and cover probabilities, with late-score branches, for knockout rugby league. Lock all gapped thresholds and compare a joint margin/total model to the unchanged baseline on a preregistered holdout. Accept only improved event-level proper scores with confidence interval above zero and no deterioration in threshold calibration; do not derive a finals or hooker-change penalty from this single game. | PROPOSED_NOT_TESTED |
| RIP-20261005-P-535 | P-535 | Panathinaikos AKTOR vs Vikos Falcons | Prospectively test a remaining-rotation usage/depth feature versus a uniform injury penalty for heavy favourites, with confirmed minute expectations before cutoff. Use a preregistered holdout and paired margin/total proper scores at all frozen thresholds. Accept only improvement with confidence interval above zero and no loss of tail calibration; this game cannot establish a universal 'injuries do not matter' rule. | PROPOSED_NOT_TESTED |
| RIP-20261005-P-536 | P-536 | Bayern Munich vs EWE Baskets Oldenburg | Prospectively lock actual available rotation and elapsed rest hours, then test asymmetric team-score tails against a model using only combined-total averages. Compare identical frozen endpoints on a preregistered holdout with event-clustered proper-score intervals. Accept only improvement whose interval excludes zero and perfect pregame timestamp compliance; exclude this late imported card from the test. | PROPOSED_NOT_TESTED |
| RIP-20261005-P-537 | P-537 | Kyrgyzstan vs Lebanon, senior international friendly | Before future first-half or corners rows, require two correctly identified phase/provider records including an admitted authoritative phase field and explicit disagreement handling. Test the phase adapter on a fixed validation corpus with 100% period/extra-time identity matches and no unresolved conflicts silently graded. Only then conduct a preregistered forecast holdout with paired proper scores; this disputed phase must not enter training or performance scoring. | PROPOSED_NOT_TESTED |

## Failure-class counts feeding new proposals

The failure taxonomy is [RULES_REFERENCE.md (SELECTION_RULES)](RULES_REFERENCE.md#part-b-selection_rules) §8. The baseline counts for the 2026-10-09 cohort are in [FRAMEWORK_RETROSPECTIVE_2026-10-09.md](archive/root_documents_2026-10-14/FRAMEWORK_RETROSPECTIVE_2026-10-09.md) (its failure-class table). The next retrospective (prompt 6) adds a dated section here with the new counts and any new proposals, each with a pre-registered acceptance test, a minimum sample and a rollback condition.

## Retrospective 2026-10-11 (new cohort P-557 to P-576)

Source: [research/verification/retrospective_2026-10-11/RETROSPECTIVE_REPORT.md](research/verification/retrospective_2026-10-11/RETROSPECTIVE_REPORT.md) (tables in `COHORT_TABLES.md`). Nothing below changes a rule, a probability or an issued forecast.

**Failure-class counts.** New cohort, 4 Rank-1 losses: `OVERCONFIDENT_PROBABILITY` × 4 (P-560, P-564, P-571, P-576), each at `p_card` 88.0–90.0% on a line 1.2–1.3 SD from the card's own centre. Comparison cohort (P-126 to P-556), 28 Rank-1 losses by primary class: first-half goal 5, run-line cushion 4, rank by q 3, shared driver 3, basketball total without pace 2, tennis i.i.d. 2, and one each of nine other classes. None of the six named baseline classes recurred in the new cohort. Exposure was almost zero for five of them, so their correction is not yet tested.

**Dated status lines (2026-10-11).** These are counts only; the registrations above are unchanged.
- XCARD-1: 3 qualifying rows, 0 paired (164 required).
- XCARD-2: 2 qualifying rows, 0 paired (170 required).
- XCARD-3: 17 qualifying rows, 0 paired (214 required).
- XCARD-4: 0 rows.
- XCARD-5 / SEL-1: 20 Rank-1 rows, all `RANK1_UNSTABLE`, 0 `PASS`. 1 of 8 week-blocks (2026-W41). The gate stays provisional.
- XCARD-6: still `REGISTERED_BLOCKED`; 0 shadow Rank-2 rows graded.
- No card priced the baseline method beside the candidate, so no paired comparison is being collected.

**New proposals (all `PROPOSED_NOT_TESTED`).**

| ID | Priority | Addresses | Proposal | Acceptance test | Minimum sample | Rollback condition | Status |
|---|---|---|---|---|---|---|---|
| RET-01 | P1 | NBL expected totals low on 3 of 3 cards (mean +16.8 points); NBL profile 2022–24, two seasons old | Recompute the NBL row of LEAGUE_PROFILES from 2025-26 and 2026-27 games (prompt 7). Cards whose league row is more than one season old print the recomputed level beside the stale one. | Mean NBL total error (final − expected) has a 95% interval containing 0; mean total \|z\| between 0.6 and 1.0 | 12 NBL cards, at least 4 week-blocks | Revert if the absolute mean error with the new row exceeds 16.8 points over those 12 cards | PROPOSED_NOT_TESTED |
| RET-02 | P1 | Counted rate measures line choice; top-two Brier skill −0.03 | Every ranked row prints `BASELINE_P`, its probability from the league row alone. Settlement reports Brier(card) − Brier(baseline). The scoreboard headlines that skill. | Week-block mean of Brier(card) − Brier(baseline) on Ranks 1–2 with upper 95% bound below 0 | 8 week-blocks, at least 40 cards | Drop if two independent recomputations of `BASELINE_P` differ by more than 2 points on more than 10% of rows | PROPOSED_NOT_TESTED |
| RET-03 | P1 | Rank-1 gate unreachable (0 of 20 PASS, margins ≤ 2.5 points) | Shadow gate: the best non-complementary alternative excludes other lines on the same quantity; the 62% and 4-point values are unchanged; both labels printed. Feeds SEL-1. | Shadow-PASS cards win Rank 1 at least 5 points more often than `RANK1_UNSTABLE` cards; shadow-PASS calibration within its Wilson interval | 8 week-blocks, at least 30 shadow-PASS cards | Abandon if under 20% of cards shadow-PASS after 4 weeks, or if shadow-PASS cards win less often than UNSTABLE cards | PROPOSED_NOT_TESTED |
| RET-04 | P1 | Stated P(both lose) 0.0% by construction on 20 of 20 cards; Hit@2 mechanical | Rank 2 on a different quantity from Rank 1. Until adopted, cards print the shadow Rank 2 under this rule, graded from the final (unblocks XCARD-6). | Realised `TOP2_ALL_LOST` within the Wilson interval of the mean stated P(both lose); shadow Rank 2's Brier skill against `BASELINE_P` at least that of the current Rank 2 | 40 cards, at least 4 week-blocks | Revert if realised `TOP2_ALL_LOST` exceeds 35% with the Wilson lower bound above 30% | PROPOSED_NOT_TESTED |
| RET-05 | P1 | 12 of 20 cards completed after the scheduled start | Cards completed after, or within 5 minutes of, the scheduled start go to a `LATE_START` sub-cohort shown separately on the scoreboard | At least 90% of cards `PREGAME`, with research completed at least 5 minutes before the start | 40 cards | Return to label-only if more than 20% of requested events go without a card | PROPOSED_NOT_TESTED |
| RET-06 | P2 | KBO evidence A on 0 of 6 cards | Settle KBO from the official KBO box score at least 12 hours after the final; MyKBO stays as the B corroboration | At least 8 of the next 10 KBO cards at A | 10 KBO cards | Revert if the official route returns a non-terminal record for a settled game | PROPOSED_NOT_TESTED |
| RET-07 | P3 | Gate line without numbers (P-572); 3 non-standard regime labels; winner masses summing to 98.0% (P-568) | Self-audit: C5 prints the gate numbers; C8 uses the SELECTION_RULES §6 vocabulary; C4 covers the winner line (masses sum to 100%) | 0 violations of the three checks | the next 40 cards | Drop a check that yields false positives on more than 2 of 40 cards | PROPOSED_NOT_TESTED |

## 15 October 2026 amendment - manual research timing

Owner explicitly removes fixed advance research/freeze deadlines and permits research to finish after play starts. [TIMING-2026.10.15-v1](RESEARCH_PROTOCOL.md#part-e-timing_research_protocol) supersedes RET-05's five-minute/90%-buffered monitoring target for future manual work; original RET-05 registrations and all prior observations above remain unchanged. No request is suppressed or forced to issue early to meet a timing rate.

New monitoring TIMING-COMPLETE-v1: retain every request and report comprehensive-search completion, source-known-at coverage, actual issue phase and outcome exposure. CLEAN_PRE_START_INPUTS / POST_START_ISSUE is a separate descriptive research cohort. No acceptance hit-rate, efficacy sample size or operational automation invented. Status IMPLEMENTED_PROCEDURE / PREDICTIVE_EFFECT_NOT_TESTED. Existing FC10/FC11/XCARD/prospective model tests retain their exact originally frozen populations and timing gates; late-issued events do not join them by this amendment. A new predictive comparison of late-issued clean-input research requires a separate prospective preregistration; design/power NOT_ESTIMATED, no promotion.

## 15 October 2026 - Primary model-selection research amendment

Owner authorises MODEL_ASSISTED_PRIMARY_V1 / PRIMARY_EXP3_V1 as experimental primary use. [Protocol](ML_PIPELINE.md#part-a-primary_prediction_protocol). Two fitted decay experts plus league-only comparator; contextual bandit learns only from available resolved original-primary sporting errors. IMPLEMENTED_MECHANISM / PREDICTIVE_EFFECT_NOT_TESTED. Old registered manual/shadow/model experiments retain their exact populations and thresholds; assisted cards do not silently join them. Confirmatory incremental skill design, practical effect and power remain BLOCKED_DESIGN/NOT_ESTIMATED, not inferred from tests or synthetic demonstrations.

**Amendment (PRIMARY-2026.10.15-v2).** PRIMARY_EXP3_V1 is replaced by MODEL_ASSISTED_PRIMARY_V2 / PRIMARY_HEDGE_MIX_V2 before any V1 bundle was issued: a deterministic full-information mixture of the same three experts, with weights learned from every expert's losses on common questions. Basis: [policy replay](research/model_shadow/PRIMARY_POLICY_REPLAY/RESULTS.md), HISTORICAL_DEVELOPMENT, pooled home-win Brier mixture − Exp3 −0.0081 [−0.0087, −0.0074], 23/28 competitions below zero, none above. Status IMPLEMENTED_MECHANISM / PREDICTIVE_EFFECT_NOT_TESTED prospectively; the same blocked confirmatory design applies. The evidence horizon is the game-log scheduled start.

## 15 October 2026 — Primary V3 integrity amendment

PRIMARY_HEDGE_MIX_V3 / MODEL_ASSISTED_PRIMARY_V3 corrects known-at warm fitting, duplicate observations, exact-policy/timed parameter admission and ledger receipts. IMPLEMENTED_INTEGRITY / PREDICTIVE_EFFECT_NOT_TESTED. This supersedes no old experiment observations or acceptance thresholds. The prior 41,752-game policy replay uses different state/history/feedback and clustering; it cannot qualify V3 or tune its default. Online aggregation is not a trained RL agent. A matching chronological/prospective comparison, practical effect and power remain BLOCKED_DESIGN.

## Retrospective 2026-10-16 (P-577 to P-600)

Source: [research/verification/retrospective_2026-10-16/RETROSPECTIVE_REPORT.md](research/verification/retrospective_2026-10-16/RETROSPECTIVE_REPORT.md) (inputs and tables in `COHORT_TABLES.md`). Dated status lines and new proposals only; the registrations above are unchanged.

**Dated status lines (2026-10-16).**
- FC10-BASELINE-v1 (RET-02): 4 paired events (P-581, P-582, P-587, P-589) in 2 ISO weeks; primary card − baseline Brier +0.0107 (card worse); `RECORDING_ACTIVE`, design inputs still unregistered.
- FC10-GATE-v1 (RET-03): 3 events with the shadow gate printed, 1 shadow PASS (P-581, whose Rank 1 lost).
- FC10-PAIR-v1 (RET-04 / XCARD-6): 3 events graded; RET04 shadow Rank 2 3–0, XCARD6 3–0 (mechanically protected).
- FC10-PROFILE-v1 (RET-01): 0 NBL events.
- RET-06: 0/1 KBO at evidence A (P-583, `NO_FORECAST`, box conflict open). RET-07: gate numbers on 11/11 counted cards.
- XCARD-5 / SEL-1: 2 of 8 week-blocks, 0 PASS. XCARD-4 (tennis): 2 counted tennis cards, Rank 1 0–2, no paired method.
- Primary V3: 0 executions on 24 cards (7 documented `No module named ml`); LEARN-v1 counters all 0 (store empty).

**Failure classes.** Counted Rank-1 losses 3: P-577 `TENNIS_IID_UNDERDISPERSION` (hypothesis; 89.9% ceiling Under, 35 games), P-581 `SMALL_SAMPLE_STRENGTH_OVERREACH` / `OVERCONFIDENT_PROBABILITY` (hypotheses; z +2.36), P-585 `MODEL_TAIL_REALISATION / WEAK_RANK1` (52.5%).

**New proposals (all `PROPOSED_NOT_TESTED`).**

| ID | Priority | Addresses | Proposal | Acceptance test | Minimum sample | Rollback condition | Status |
|---|---|---|---|---|---|---|---|
| RET-08 | P1 | 0/24 V3 runs; 7 `No module named ml` | Executable runtime route for prompt 1 (pinned checkout + requirements, or named maintainer executor) and a capability receipt on every card | ≥ 80% of the next 40 V3-supported cards carry an executed verified bundle or a data/admission (not capability) failure | 40 cards | Revert an executor route that returns an unverified bundle | PROPOSED_NOT_TESTED |
| RET-09 | P1 | Empty learning store; legacy extra-time cluster (4 of 7, P ≈ 0.0004 at 6%) | Backfill RESEARCH_EXPORTs for P-577–P-600 under prompt 7/8 after field-owner re-verification of every extra-time result, then ingest | learning-status counts the cohort; every quarantine has a reason; 0 unverified extra-time results | 33 terminal events | Failed rows stay quarantined, never edited | PROPOSED_NOT_TESTED |
| RET-10 | P1 | Baseline coverage 8/22 primary rows | Every supplied line prints a same-line BASELINE_LEAGUE_V1 from the prior completed season, or an enumerated reason | ≥ 80% primary baseline coverage on the next 40 cards; FC10-BASELINE reaches 8 weeks | 40 cards / 8 weeks | Drop if independent recomputations differ by > 2 points on > 10% of rows | PROPOSED_NOT_TESTED |
| RET-11 | P2 | Tennis Rank 1 0–2; primary tennis NOT_IMPLEMENTED | Freeze TENNIS_EXPERIMENTAL_HEDGE_V1 as a prospective shadow on every tennis request | Prospective evaluation on identical contracts reaches its preregistered delta, else INSUFFICIENT_EVIDENCE reported | 8 weeks + preregistered sample | Stop if > 20% of tennis requests cannot be priced | PROPOSED_NOT_TESTED |
| RET-12 | P2 | Margin mean \|z\| 1.05; 2/10 inside the 50% band | Report realised-margin coverage of the card's central 50% and 80% bands by sport | Coverage intervals contain 50% and 80% | 40 cards | None (monitoring) | PROPOSED_NOT_TESTED |
| RET-13 | P2 | P-577, P-596, P-598 definition ambiguity | Every supplied contract states unit, period and action before pricing; ambiguous text frozen with both readings and an operator query | 0 UNKNOWN_DEFINITION grades from unrecorded definitions in 40 cards | 40 cards | Revert if > 10% of contracts lose numeric assessment | PROPOSED_NOT_TESTED |

## Full-history retrospective 2026-10-16 (P-001 to P-600)

Source: [research/verification/retrospective_2026-10-16-full/RETROSPECTIVE_REPORT.md](research/verification/retrospective_2026-10-16-full/RETROSPECTIVE_REPORT.md) (tables generated by `python -m ml card-history`). Dated status lines and new proposals only; registrations above are unchanged.

**Dated status lines (2026-10-16, full history).**
- Slots: Rank 1 352–207 (63.0%), Rank 2 298–229 (56.5%), Ranks 3–4 572–457 (55.6%); excluding 21 colliding IDs 62.8% / 57.2%. Rank 1 beats the same card's Ranks 3–4 by +7.7 points (week-cluster bootstrap +1.7 to +12.5).
- Calibration: 837 stated-p rows, slope 0.82 (SE 0.11); Rank 1 130/206 against 139.6 expected (−4.6 points, bootstrap −10.0 to −0.7). Chronological calibration study selected IDENTITY (test Brier 0.2072; Platt refit 0.2063): NO_CHANGE.
- FC10-BASELINE: 4 baseline-paired events in the entire history. RET-08, RET-10, RET-11 and RET-13 now have mechanisms (capability receipt, standalone baseline, shadow adapters, definition gate); their registered acceptance tests start counting from the next cards.
- Sport cells at Rank 1: soccer 76.3% (68.5–82.7); American football 36.8% (19.1–59.0, 19 cards); AFL 48.1%; rugby league 47.4%.

**New proposals (all `PROPOSED_NOT_TESTED`).**

| ID | Priority | Addresses | Proposal | Acceptance test | Minimum sample | Rollback condition | Status |
|---|---|---|---|---|---|---|---|
| RET-14 | P1 | 21 IDs with two events in original headings (block P-139–P-153; P-155, P-156, P-160, P-272, P-370, P-415) | Prompt 7 identity repair from the frozen original bodies, recorded as dated identity addenda; never renumber | Every colliding ID has one verified event mapping or UNRESOLVED_IDENTITY; the card-history collision list reconciles | 21 IDs | None (additive) | PROPOSED_NOT_TESTED |
| RET-15 | P1 | Empty learning store; history unusable for learning | Extend RET-09 to the full history in supported sports, field-owner re-verifying each result, E3–E4 first | learning-status counts ≥ 80% of supported-sport terminal cards; every quarantine has a reason | Supported-sport cards P-001–P-600 | Quarantine, never edit | PROPOSED_NOT_TESTED |
| RET-16 | P2 | American football 7–12, AFL 13–14, rugby league 9–10 at Rank 1 | Freeze BASELINE_P beside every Rank 1 in these sports; paired Brier per sport | Paired card − baseline Brier interval per sport | 8 weeks and 30 events per sport | None (monitoring) | PROPOSED_NOT_TESTED |

## Retrospective 2026-10-21 (P-601 to P-622)

Source: [research/verification/retrospective_2026-10-21/RETROSPECTIVE_REPORT.md](research/verification/retrospective_2026-10-21/RETROSPECTIVE_REPORT.md). This section adds dated status lines and new proposals only. Registrations above are unchanged.

**Dated status lines (2026-10-21, 11 ANALYST_PRIMARY_V1 cards, 2 ISO weeks).**
- **RET-10 (baseline coverage).** 8/50 primary-cohort rows (16%) and 4/22 primary slots carry a frozen BASELINE_P, so the acceptance test (≥ 80% on 40 cards) is failing on this cohort. Paired card − baseline Brier is +0.0244 on 2 events: `INSUFFICIENT_EVIDENCE`.
- **RET-12 (margin coverage).** Margin z RMS 1.46 (n = 6; P-614 −2.31, P-618 +2.42). Totals z RMS 0.48 (n = 10, none beyond ±1). Both are descriptive.
- **RET-13 (definitions).** P-616 has one grade-changing overtime-definition question (UNRESOLVED_DEFINITION, operator unknown). The card declared its own full-game convention.
- **RET-15 (learning store).** It now holds 21 events from this cohort (`ingest_seq` 7, 0 quarantined). The cards' prior-game tables remain un-ingested (no captures).
- **Rank 1 by stated p.** 5W/0L at p ≥ 0.60 and 1W/5L below (n = 11). This is consistent with the full-history band table. No registration changes.

**New proposals (all `PROPOSED_NOT_TESTED`).**

| ID | Priority | Addresses | Proposal | Acceptance test | Minimum sample | Rollback condition | Status |
|---|---|---|---|---|---|---|---|
| RET-17 | P1 | `card-history` stops at P-600; rank log not refreshed past P-600 | Read every `mini_import_*/EFFECTIVE_SETTLEMENT_ROWS.csv`; refresh the rank log through the latest import in a dedicated task | card-history reproduces this report's COHORT_ROWS figures for P-612–P-622 exactly | This cohort | Revert if any earlier cohort's figures change without a recorded grade revision | PROPOSED_NOT_TESTED |
| RET-18 | P1 | P-606 settlement score 117 v actual 116 (recap-video title) | Settlement checklist: the final score comes from a box score or linescore with a sum check, never a headline or video title | 0 score mismatches when the next 40 settlements are recaptured | 40 settlements | None (control) | PROPOSED_NOT_TESTED |
| RET-19 | P2 | Totals z RMS 0.48 v margins 1.46 | Report realised totals coverage beside RET-12 margins. Consider PROBABILITY_TOOLKIT σ constants only after 40 cards per family | Central 50%/80% coverage intervals contain 50%/80% per family | 40 cards per family | None (monitoring) | PROPOSED_NOT_TESTED |
| RET-20 | P2 | `primary verify-execution` KeyError on a 17-Oct attempt | Version-gated or backward-compatible bundle verification | Retained old attempts verify, or fail with an explicit version error | Existing retained attempts | Revert if a current-schema bundle fails | PROPOSED_NOT_TESTED |
| RET-21 | P2 | Card prior-game tables not ingestible (ENV-v1 chats cannot capture or hash) | Prompt 7/8 recapture of prior-game rows from keyless field-owner routes for imported events, or a registered transcription-to-quarantine path | ≥ 80% of the next cohort's history rows admitted, or each quarantined with a reason | Next cohort | Stop if recapture cost exceeds the owner's budget | PROPOSED_NOT_TESTED |

## 22 October 2026 registrations (REV-H1 to REV-H4), registered before any v24.0 card is scored

Source: [framework_change_2026-10-22-2](research/verification/framework_change_2026-10-22-2/IMPLEMENTATION.md) implementing the [revamp review](research/verification/review_2026-10-22_framework_revamp/REPORT.md). Start trigger: first issued card that reads MDS-2026.10.22-v24.0 with a `PICKS_V2` block. Currently NONE; all counts below start at 0.

| Hypothesis | Frozen comparison / collection floor | Acceptance design and stopping | Current status |
|---|---|---|---|
| REV-H1 TB-2-MD (additive attack/defence) is a better reference than TB-1-MD for points leagues | TB-2-MD versus TB-1-MD (`TEAM_BASELINE_P`) and versus the competition's release, identical frozen rows; at least 8 settled ISO weeks and 50 paired games per competition | Paired week-block interval of the Brier difference (TB-2 minus TB-1), negative favours TB-2; calibration slope reported; no promotion on fewer rows | DEV_EVIDENCE_ONLY: NBA 2023-26 (3,603 games) Brier 0.2106 against 0.2189, slope 1.04 against 2.12; NHL 0.2417 against 0.2429 and MLB 0.2427 against 0.2450 (intervals not computed). Not predictive acceptance |
| REV-H2 LEDGER-1 (value of research) | Final p minus reference, over information rows | After at least 150 information rows over eight weeks: if the mean of final minus reference is not below zero with its interval, propose reference-only cards with confirmed-availability scenarios; if below, entry size follows λ | BLOCKED_DESIGN (variance unknown until an eight-week pilot) |
| REV-H3 LEDGER-2 (abstention) | Abstained share and Brier of the most-likely list at p ≥ 0.65, monthly | The 0.65 floor is revisited only on 400 or more rows from this procedure | BLOCKED_DESIGN |
| REV-H4 WIDTH-1 | Margin and total z RMS per family | In 0.85-1.15 over 40 cards per family; outside it the competition row is the first suspect | BLOCKED_DESIGN |

Any amendment to these designs gets a new dated version before its new evaluation cohort. Development numbers above are in-sample to date and are not evidence of prospective skill.

## 11 November 2026 registrations (EXT-H1, SOC-H1, LINEUP-H1, FREEZE-H1), registered before any v24.13 card is scored

Source: [framework_change_2026-11-11-1](research/verification/framework_change_2026-11-11-1/IMPLEMENTATION.md). Start trigger: the first card that reads MDS-2026.11.11-v24.13. All counts start at 0.

| Hypothesis | Frozen comparison / collection floor | Acceptance design and stopping | Current status |
|---|---|---|---|
| EXT-H1 Abstaining on contracts where the external pricing runs disagree (both sides of 0.5, or spread above 0.10) improves the ranked rows | Ranked supplied rows of cards with two or more pricing runs, against the same cards' disagreed contracts as they would have been ranked (counterfactual rank recorded in the card's appendix) | After 60 cards with at least one disagreed contract over 8 weeks: keep the rule if the disagreed contracts' Brier is not better than the ranked rows' (one-sided week-block interval); drop it otherwise | NOT_STARTED |
| SOC-H1 Soccer: the margin from TB-2-MD (additive, k 10) and the total from TB-1-MD (average, k 2) beats TB-1-MD alone | Walk-forward on the 2026-27 season of every soccer competition in the bulk history (games after 11 November 2026 only, so none was seen by POOLED-v1), identical games | Adopt only if three-way Brier improves with a competition-block interval below zero and O/U 2.5 log loss is not worse (upper bound at most 0.001); a single decision at the end of the 2026-27 European season | NOT_STARTED (post-hoc idea from POOLED-v1: the tuned additive form won on winner, lost on totals) |
| LINEUP-H1 Confirmed absences captured at every card (LINEUP-CAPTURE-v1) give a measurable effect size per sport | Learning-log availability rows joined to settled margins, sport by sport, starter-weighted absences | Estimate after 200 cards in a sport; an effect row is written MEASURED_NOT_CONFIRMED and enters at half size until it improves a held-out half | NOT_STARTED |
| FREEZE-H1 The v24.13 method, frozen, beats the league baseline | Paired Brier of final p against BASELINE_P on supplied rows, all strata reported apart | After about 100 settled v24.13 cards: report the interval whatever it shows; a statistical change waits for this report (FREEZE-v1) | NOT_STARTED |


## 11 November 2026 amendment: EXT-EVAL-v1 (CR-2026.11.11-R2)

The unstarted EXT-H1 and FREEZE-H1 draft registrations above are superseded prospectively by [EVALUATION_PLAN_v24.14](archive/superseded_2026-11-22/research/external/EVALUATION_PLAN_v24.14.md). Primary comparison: frozen FIVE_LANES:v24.14 versus SINGLE_RESEARCH:v24.14 on identical supplied contracts and evidence horizon. Secondary comparisons: REFERENCE and BASELINE. One decision at the close of the first ISO week reaching at least 100 paired settled events and eight settled ISO weeks; include every eligible event in that completed week. Primary practical effect is a -0.01 Brier difference, paired interval below zero, existing calibration/log-loss guards, and external publication/source audit. Counts are floors, not guaranteed power. Report effort, all exclusions and competition strata. No early favourable stop, backfilled baseline, historical availability fabrication or automatic promotion. Status NOT_STARTED; original registration text is preserved.


## Owner-authorized amendment - 11 November 2026, CR-2026.11.11-R3

This amendment preserves every original registration above. No v24.14 card has been issued. The unstarted confirmatory comparison now begins under v24.15 after the explicit measured-soccer baseline and admission correction. FULL_FIVE versus SINGLE_RESEARCH retains identical complete contract keys, actual pre-exposure SINGLE freezing, 100 paired decisive events, eight settled ISO weeks and the first completed week meeting both floors. Weekly source-only audits preserve method identity. Reduced/six-role, late, exposed, unpaired, changed-horizon and unpriced coverage are reported separately and never backfilled. Publication audits remain required.

TEAM-CENTRE-v1 is a separate fixed-recipe shadow candidate (last 20 exact-scope games, five-game league-mean shrinkage, own attack/opponent defence average). Its bounded retrospective chronological diagnostic on held-out competitions is not prospective pregame evidence or probability qualification. Missing sports and single-competition validation limits stay visible; no automatic primary adoption. Descriptive fact scorecards after 20-30 games can identify errors but cannot stop or qualify the forecast experiment. Player/weather/pitcher/goalie effects remain unestimated until actual prospective features and held-out evidence support them. A real five-chat pilot remains pending actual event, supplied lines and genuine chat returns.


## Owner-authorized count-based assessment amendment - CR-2026.11.11-R4

The owner's instruction is to permit assessment at 100 games without waiting eight weeks or another calendar floor. EXT-EVAL-v2 supersedes the unstarted EXT-EVAL-v1 stopping/aggregation policy for current v24.15 forecast identities. No forecast, primary distribution, kit parameter or historical experiment is revised. Select exactly the first 100 fully settled eligible paired games by actual complete shared-contract settlement availability (event ID breaks ties). No minimum weeks, no completed-week wait, no outcome-based expansion of the cohort. Require all common numeric contracts terminal and at least one decisive pair per game; average contracts within game and then games equally. Use a 95% event t interval with its independent-event assumption explicit. Report temporal/team/competition dependence, calibration, log loss and publication/coverage audit separately; the 0.01 Brier practical effect and no automatic promotion remain. A READY assessment at 100 can find no advantage or uncertain evidence. Preserve and reuse the exact frozen cohort on subsequent audits. Earlier registered model/shadow studies retain their original populations and gates; they are not silently repopulated. [New plan](archive/superseded_2026-11-22/research/external/EVALUATION_PLAN_v24.16.md).

## Owner-authorized on-request audits - CR-2026.11.15-R3 (AUDIT-ANYTIME-v1)

The owner's instruction is that a comprehensive audit can be done at any time, without 100 games, eight weeks or another minimum. EVALUATION_PLAN_v24.19 adds an on-request audit of every eligible settled paired game to date. The registered EXT-EVAL-v2 first-100 cohort, its ordering, its promotion criterion and FREEZE-v1 are unchanged; an on-request audit cannot return PROMOTION_ELIGIBLE. No forecast, distribution, kit parameter or historical experiment is revised.

## On-request audit amendment - CR-2026.11.16-R1 (16 November 2026)

From the [on-request audit of P-001 to P-685](research/verification/retrospective_2026-11-16-1/RETROSPECTIVE_REPORT.md). Every original registration above is preserved. All six rest on outcome-exposed tables and are PROPOSED_NOT_TESTED / SAMPLE_SIZE_NOT_ESTIMATED; none is applied to any card (FREEZE-v1). Details, evidence and the test for each: [CHANGE_PROPOSAL](research/verification/framework_change_2026-11-16-1/CHANGE_PROPOSAL.md) priority 4.

| ID | Hypothesis | Status |
|---|---|---|
| H-NODIR | A stated probability within 5 points of 0.5 is no direction and is never ranked | PROPOSED_NOT_TESTED |
| H-BAND | Stated 0.60 to 0.65 is overconfident by about 10 points | PROPOSED_NOT_TESTED |
| H-AVAIL-CHAT | A chat lean resting on an absence with no measured effect is recorded UNPRICED (deep loss pattern, 4 reviews: P-674, P-676) | PROPOSED_NOT_TESTED |
| H-OWN-EVIDENCE | A lean contradicting a figure printed on the same card is refused at intake (deep loss pattern, 4 reviews: P-662, P-671, P-678, P-680) | PROPOSED_NOT_TESTED |
| H-SPORT | Tennis, American football and Australian rules stated probabilities are worse than 0.5 | PROPOSED_NOT_TESTED |
| H-PERIOD | Period and corner Overs win more often than Unders at supplied lines | PROPOSED_NOT_TESTED |

The registered FIVE_LANES against SINGLE_RESEARCH assessment (EXT-EVAL-v2) has no eligible game and no longer matches the owner's operation of one chat per game. A replacement cohort (ONE-CHAT-v1, proposal M-1 to M-6) is BLOCKED_DESIGN pending an owner decision; the existing registration stands until then.

## Owner-ordered measured-card cohort - CR-2026.11.16-R2 (ONE-CHAT-v1 / EVAL-ONECHAT-v1)

Owner order, 16 November 2026: implement the audit's recommendations. The BLOCKED_DESIGN note in the CR-2026.11.16-R1 amendment is resolved: [EVALUATION_PLAN_v25.0](archive/superseded_2026-11-22/research/external/EVALUATION_PLAN_v25.0.md) registers the ONE-CHAT-v1 cohort (first 100 eligible games by settlement; game-mean Brier on supplied lines against 0.25; criterion -0.01 with the interval below zero) before any cohort game. EXT-EVAL-v2 and every earlier registration are preserved and take no new game. H-NODIR, H-BAND, H-AVAIL-CHAT, H-OWN-EVIDENCE, H-SPORT and H-PERIOD are now REGISTERED_FOR_COHORT: their flags and splits are fixed in the plan and in `ml/one_chat.py`, they change no card during the cohort, and their status stays PROPOSED_NOT_TESTED until its assessment. FREEZE-v1 holds until then.

## Owner-ordered demonstration of predictive advantage - CR-2026.11.16-R3 (ONE-CHAT-v2 / EVAL-ONECHAT-v2)

Owner order, 16 November 2026, after an independent review of v25.0 (six defects, all reproduced and fixed with tests). [EVALUATION_PLAN_v26.0](archive/superseded_2026-11-22/research/external/EVALUATION_PLAN_v26.0.md) replaces EVALUATION_PLAN_v25.0 before any game was scored. The claim: the mean advantage d over a constant 0.5 on supplied lines is above zero. Decision by an anytime-valid e-process (threshold 20, practical mean 0.01, horizon 400 games, bet cap 0.75); eligibility now needs a GitHub-timed seal before play and committed, hash-checked inputs. Status: REGISTERED_NOT_STARTED. The six hypotheses keep their flags and stay PROPOSED_NOT_TESTED. Historical context: on 280 unsealed historical cards the same test would cross (e-value 59, lower bound +0.005); on the 31 chat-research cards on supplied lines it shows nothing (e-value 1.0). Neither is evidence for the registered claim.

## 16 November 2026 — ONE-CHAT-v3 replacement before any real sealed game

Owner-authorized v27 registration: original request, complete seal sequence, exact Git blobs, current-average empirical-Bernstein confidence sequence and frozen assessed prefix replace ONE-CHAT-v2. [Plan](archive/superseded_2026-11-22/research/external/EVALUATION_PLAN_v27.0.md). Historical associations remain retrospective; the six research hypotheses remain exploratory, not adopted. No new model is promoted.

## Owner-ordered review fixes - CR-2026.11.17-R1 (v28.0 registration)

Owner order, 17 November 2026: implement every fix from the review of v27.0. [EVALUATION_PLAN_v28.0](archive/superseded_2026-11-22/research/external/EVALUATION_PLAN_v28.0.md) replaces EVALUATION_PLAN_v27.0 before any real request or card was registered or sealed (`forecast-seals` held none). Two statistical constants change: the confidence-sequence mixture uses lambdas (0.5, 0.7, 0.9) instead of eight values from 0.05 to 0.9, and the decision horizon is 600 games instead of 400. The registered simulation ([POWER.csv](research/verification/framework_change_2026-11-17-1/power/POWER.csv)) shows no false crossing in 400 null runs, and a calibrated card favouring sides at 58–72% shown within 600 games in 99% of runs (median 289 games). Custody, eligibility, the comparator, alpha 0.05 and the 0.01 practical threshold are unchanged. Status: REGISTERED_NOT_STARTED. The six hypothesis flags stay PROPOSED_NOT_TESTED.

## Owner-ordered parallel operation - CR-2026.11.18-R1 (v29.0 registration)

Owner order, 18 November 2026: four chats a day with up to ten games each. [EVALUATION_PLAN_v29.0](research/external/EVALUATION_PLAN_v29.0.md) replaces v28.0 before any real request or card was registered or sealed. Statistical constants unchanged (lambdas 0.5, 0.7, 0.9; horizon 600; alpha 0.05; practical mean 0.01). Population rules added before any game: a 14-day settlement deadline after which unsettled rows are dropped by rule (worst-case sensitivity reported with every dropped line counted as lost), first-play-unverified games excluded without holding back the sequence, and scoring from the first sealed copy of every card. Status: REGISTERED_NOT_STARTED.

## v30.0 registrations - CR-2026.12.03-R1 (owner order of 3 December 2026)

From the [audit of 3 December 2026](research/verification/audit_2026-12-03-1/AUDIT_REPORT.md). Registered before any RANK-v6 pick. **Stop rule for all six:** the review at 100 settled RANK-v6 picks (FREEZE-v2), or 26 weeks, whichever comes first; a hypothesis is then ACCEPTED, REJECTED or EXTENDED once by the owner, never left open. Measures come from `ml one-chat score` and `ml audit-metrics`; every pick is counted, including the losses.

| ID | Hypothesis | Comparator | Decision at the review | Status |
|---|---|---|---|---|
| H30-RANK | RANK-v6 picks win more often than their calibrated chance says they lose: Rank 1 and Rank 2 win at least 0.58 | The 0.58 floor; RANK-v5's 31 one-chat picks (50%) | ACCEPT if the Wilson lower bound of the top-two win rate is above 0.50 and the calibrated chance is within 0.05 of the result; REJECT if the rate is below 0.55 | REGISTERED |
| H30-REF | Cards beat the frozen repository reference on identical rows | `baseline_p` (TEAM-CENTRE-v2 + SR-KIT-v30.0) | ACCEPT if `card_minus_baseline_mean` is below 0 with its interval; REJECT (the research does not yet add to arithmetic) if the interval lies above 0 | REGISTERED |
| H30-DEPTH | Cards with every decisive fact predict better than THIN_RESEARCH cards | Brier on all priced rows, by card | ACCEPT if the full-research cards' mean Brier is lower by 0.01 or more | REGISTERED |
| H30-DRIVER | Removing same-driver second picks lowers the both-lose rate | RANK-v5's top two | Descriptive: report both-lose share with and without SAME_DRIVER | REGISTERED |
| H30-KIT | SR-KIT-v30.0's hockey tie share and NFL key margins price their lines better than v24.15 | v24.15 arithmetic on the same centres | Paired Brier on hockey and NFL rows; ACCEPT if not worse | REGISTERED |
| H30-SUSPEND | Each suspended cell (American football, rugby league, Australian rules handicaps and totals) would still have lost as picks | Its RANK-v6 shadow rank (scored, not ranked) | Reinstate a cell whose shadow picks win at least 0.55 on 25 or more | REGISTERED |

Superseded by this release (no verdict was reached; their rules are replaced): H-NODIR (became RANK-v5's 0.55 floor, now the calibrated 0.58 floor) and H-AVAIL-CHAT (became AVAIL-SIZE-v1, kept, plus the UNMEASURED exclusion).
