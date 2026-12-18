# Scope · on-request comprehensive audit · 6 December 2026

Written before the analysis.

- **Trigger:** the owner's request at 08:40 AEDT on 6 December 2026 (AUDIT-ANYTIME-v1). The owner chose to start now
  and to add Capitals @ Flames once it settles.
- **Level and scope:** COMPREHENSIVE, scope ALL.
- **Versions:** method MDS-2026.12.03-v30.0, prompt suite P-2026.12.03-v30.0, scoring SCV-2026.12.05-v23, selection
  SEL-2026.12.03-v6 (VERSIONS.csv).
- **Authority:** LOCAL_WORKING_TREE, branch `claude/dreamy-ramanujan-t028gt`, HEAD `2c687a5`, clean tree at the start.
- **Previous comprehensive audit:** `retrospective_2026-11-16-1` (P-001 to P-685).

## Cohort

| Item | Value |
|---|---|
| Cards | Every ONE-CHAT card admitted from the seals: intake `research/one_chat/intake/2026-12-06-1`, 44 cards, scheduled 18 November to 6 December 2026 |
| By sport | Basketball 19, Ice Hockey 13, Cricket 6, Soccer 6 |
| Lines | 194 line-sides: Total 80, Handicap 64, Period 20, Winner 16, Team total 12, Corners 2 |
| Requests | 64 registered requests: 44 cards and 20 dispositions |
| Outcomes | Every `research/one_chat/outcomes/*/OUTCOMES.csv` (seven folders, 22 November to 6 December) |
| Unsettled at the start | MINI20261206T0130A-G0001 (Punks v Prizma: no permitted source) and MINI20261206T0737A-G0001 (Capitals @ Flames, still in play) |
| Legacy cards since the last comprehensive audit | P-686 to P-696, imported 22 November: listed, not re-scored (they are PICKS_V2 cards under the old method) |
| Model lanes | Reviewed from `ml learning-status` and `ml pregame status` |

## Exposure and comparisons

- **Outcome exposure:** complete for every settled card. Every result was known before this analysis, so everything
  here is retrospective and descriptive. Cards were sealed with outcome exposure NONE (all 44).
- **Assessment rule:** the ONE-CHAT-v3 sequential score (AVERAGE-CONDITIONAL-MEAN-EB-v2, e-value threshold 20) is
  the only verdict. Nothing in this audit changes it, or any card, grade or rule (FREEZE-v2).
- **Comparisons declared before the analysis:**
  - Stated p against 0.5, overall and by sport, competition, contract family and sealing time.
  - Calibration by probability band, with empty bins shown.
  - Request accounting, timing, MISSING facts, priced share, custody, settlement sources and the unsettled queue.
  - Framework documents against code and practice.
- **Excluded:** the decision lab. No price, odds or tip was read or used.
- **What this cannot show:** prospective skill. The cohort is far below 100 games, and every interval is wide.
