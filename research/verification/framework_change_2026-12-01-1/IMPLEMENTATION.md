# v29.9 · CR-2026.12.01-R4 · SCV-2026.12.01-v22 · six owner items

Owner order of 1 December 2026: implement as much as possible of six items. Each is listed with what was built, the evidence, and what is still outside reach.

## 1. Conditional sealing when live match status cannot be accessed (SEAL-COND-v1) · done

A card may write `not_started_source: NONE_FOUND` when no permitted page shows live status.

- **When it seals.** Only if `research_end_at` is before `scheduled_start`; otherwise the card is refused with the reason.
- **How it is timed.** From the scheduled start, never from a later captured actual start, so nothing has to show that play had not begun after the scheduled time.
- **Where.** `ml/one_chat.py` (`check`, `timing_label`) and brief checklist item 4.
- **Tests.** `ml/tests/test_v29_9_seal_and_dispose.py`.

## 2. Automatic terminal dispositions (AUTO-DISPOSE-v1) · done

`python -m ml one-chat auto-dispose [--grace-hours 6] [--publish]` finds every registered request with no seal and no disposition 6 hours after its scheduled start. It reads the drop branch for the reason:
- a card dropped but never sealed;
- only a check draft;
- nothing dropped.

With `--publish` it records each request's immutable `NO_FORECAST` disposition. Prompt 4 now runs it after each import.

On 1 December 2026 at about 05:20 AEDT it found nothing overdue. `20261129EE548CBFC071-G0005` (scheduled 02:00 AEDT) falls due at 08:00 AEDT if no card is sealed.

## 3. Structured team and player feature database · done for the NBA and NHL

All of the following was ingested into the learning store (LEARN-v1, ingest sequences 16–18) with 0 rows quarantined:

| Data | Source | Rows |
|---|---|---:|
| 2026-27 NBA results, opening night 20 Oct to 30 Nov | Fox Sports scoreboards (score fields only), one page per date | 294 games |
| 2026-27 NHL results, opening night 29 Sep to 30 Nov | Fox Sports scoreboards | 428 games |
| Pregame player availability, dated at each report's publication | Official NBA injury reports (PDF), 25–28 Nov | 485 snapshots |
| Team box statistics (FG, 3P, FT, rebounds, assists, steals, blocks, turnovers, paint, fast-break and second-chance points) | StatMuse box scores of the six settled NBA cards | 204 values |

**How the results were checked.**
- Each game was accepted only when both teams' printed post-game records advanced by exactly one game. Preseason games and stale listings were rejected; 2 chips were skipped and logged.
- Every team's total matches its final printed record: NBA 296 games and NHL 429, including the 3 games already in the store.
- Captures are byte-hashed. Extracts with the original page or PDF SHA-256 are in `research/verified_history/2026-12-01-fox-2026-27/` and `2026-12-01-nba-features/`.

**Limits.**
- Results are date-only (US local date) and were captured after the games, so they serve history and studies, not prospective known-at forecasts.
- Player-level box statistics and other sports are not yet loaded.

## 4. Kit execution and receipt verification (KIT-AUTO-v1) · done

`python -m ml kit verify-cards --out <folder>` re-runs every KIT_RECEIPT on every sealed card with the repository kit and writes `KIT_VERIFICATION.csv`.

It also fixes a defect in the existing verifier, which looked for the v24.15 parameter file outside its versioned folder.

First run on all 24 sealed cards:
- **3 reproduced exactly** (P-710, P-711, P-713);
- **1 not accepted**: P-709 cricket used a phase-file excerpt, which the card had disclosed;
- **20 carried no receipt**.

So the automation works; most chats simply did not run the kit.

## 5. A frozen prospective cohort and demonstrated predictive advantage · partly outside reach

The cohort freezes itself: `ml one-chat score` fixes the first 100 eligible games once they exist (FREEZE-v1). After v29.6 and the P-705 settlement, 14 games are in the sequence.

**A predictive advantage cannot be implemented.** It can only be shown by results, and the current figures do not show it:
- Track P mean `d` is −0.017 on 14 games (the cards are slightly worse than 0.5);
- the baseline comparison below points the same way.

What this release adds towards it is more games reaching the sequence (items 1–2) and a stronger comparator (item 6).

## 6. Comparison with stronger sporting-data baselines (BASELINE-CMP-v1) · done, historical

`python -m ml baseline-compare` builds, for every settled NBA and NHL card, the team-strength centre (TEAM-CENTRE-v1) from learning-store games dated before the game. It turns the centre into probabilities with the same kit arithmetic as the cards and compares Brier scores row by row.

First run, [research/baseline_compare/2026-12-01-1](../../baseline_compare/2026-12-01-1/SUMMARY.csv): 12 cards, 48 rows.

| | Brier |
|---|---:|
| Cards | 0.2428 |
| Team-strength baseline | 0.2347 |
| Card minus baseline, per card (95% bootstrap) | +0.008 [−0.020, +0.040] |

A first run took each game's date in Australian time, which let an evening US game's own result into its baseline (0.2259). A code review caught it; dates are now taken in US Eastern time, and `eastern_date` has a regression test. **On this sample the cards did not beat a plain form model and may trail it slightly.** Twelve games settle nothing. The baseline knows no injuries, yet it scored better on average. The baseline was built after the fact from captures dated 1 December, so it is a historical study, never applied to a card (ML-SEP-v1).

**Not done.** A baseline for sports outside the store's coverage (cricket, soccer outside the bulk history, college basketball), and a frozen pregame baseline registered before games, which would need the store refreshed before each game.

## Checks

Tests: `ml/tests/test_v29_9_seal_and_dispose.py` (items 1, 2, 4 and 6). One older test (`test_v29_2_request_shape.py`) now uses a non-address value, because `NONE_FOUND` is no longer refused when research ends before the start. The full suite ran before the PR.
