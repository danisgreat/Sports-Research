# Canonical import · 29 November 2026 · P-704 to P-716 (MINI202611257E4F4FBD, MINI20261129FROS7B21, MINI20261129T0949A)

Prompt 3→4 (P-2026.11.23-v29.4 · CANONICAL_IMPORT · LOCAL_WORKING_TREE) on three chat minis, pulled from `origin/forecast-seals` (`18ecefc8f`) and `origin/card-drops` (`cd69c8caa`) together with the owner-supplied running logs. Import time `2026-11-29T09:30:00+00:00` (`2026-11-29T20:30:00+11:00`). Archived byte-exact at [archive/settled_minis_2026-11-29/](../../../archive/settled_minis_2026-11-29/README.md).

## Assigned IDs (P-704 to P-716)

| ID | Scheduled (UTC) | Card key | Custody | Final | Rank 1 | Rank 2 | Card d |
|---|---|---|---|---|---|---|---:|
| **P-704** | 2026-11-25 02:00 | `MINI202611257E4F4FBD-G0002` | SEALED | Sam Houston State 73-80 Washington State | Sam Houston State +6.5 (LOSS) | Total Over 155.5 (LOSS) | -0.0616 |
| **P-705** | 2026-11-25 08:10 | `MINI202611257E4F4FBD-G0003` | SEALED | Heat 137/8 | First-innings 6-over score Under 44.5 (UNRESOLVED) | First-innings 20-over total Over 156.5 (LOSS) | -0.1054 |
| **P-706** | 2026-11-26 00:00 | `MINI202611257E4F4FBD-G0004` | CHECK_PASSED_NOT_SEALED | CAR Hurricanes 3-1 TB Lightning | CAR Hurricanes to win (incl. OT/SO) (WIN) | Total Over 6.5 (LOSS) | +0.0177 |
| **P-707** | 2026-11-26 01:30 | `MINI202611257E4F4FBD-G0005` | SEALED | MTL Canadiens 0-6 COL Avalanche | COL Avalanche to win (incl. OT/SO) (WIN) | Total Under 6.5 (WIN) | +0.0484 |
| **P-708** | 2026-11-26 03:00 | `MINI202611257E4F4FBD-G0006` | SEALED | SA Spurs 111-116 POR Trail Blazers | Total Under 225.5 (LOSS) | SA Spurs -3.5 (LOSS) | -0.0385 |
| **P-709** | 2026-11-27 08:15 | `MINI202611257E4F4FBD-G0008` | SEALED | Australia 108 all out | First-innings 6-over score Under 58.5 (LOSS) | First-innings 20-over total Under 192.5 (WIN) | -0.0431 |
| **P-710** | 2026-11-27 23:00 | `MINI202611257E4F4FBD-G0009` | SEALED | Western Kentucky 76-116 Illinois | Illinois +26.5 (WIN) | Total Under 175.5 (LOSS) | +0.0722 |
| **P-711** | 2026-11-28 00:00 | `MINI202611257E4F4FBD-G0007` | SEALED | MIA Heat 108-105 NY Knicks | NY Knicks -3.5 (LOSS) | Total Under 223.5 (WIN) | -0.0489 |
| **P-712** | 2026-11-28 14:00 | `MINI20261129FROS7B21-G0001` | NOT_DROPPED | Parma 0-3 Frosinone | First-half goals Over 0.5 (LOSS) | Total Over 2.5 (WIN) | -0.0511 |
| **P-713** | 2026-11-28 23:00 | `MINI20261129FROS7B21-G0002` | SEALED | BKN Nets 118-116 CHA Hornets | BKN Nets +6.5 (WIN) | Total Over 212.5 (WIN) | +0.0746 |
| **P-714** | 2026-11-29 00:30 | `MINI20261129T0949A-G0001` | SEALED | NY Islanders 2-1 PHI Flyers | Total Over 5.5 (LOSS) | NY Islanders to win (incl. OT/SO) (WIN) | -0.0075 |
| **P-715** | 2026-11-29 01:00 | `MINI20261129T0949A-G0003` | SEALED | OKC Thunder 111-119 MIL Bucks | Total Over 222.5 (WIN) | OKC Thunder -12.5 (LOSS) | +0.0065 |
| **P-716** | 2026-11-29 01:30 | `MINI20261129T0949A-G0004` | SEALED | PHI 76ers 93-131 HOU Rockets | PHI 76ers +13.5 (LOSS) | Total Over 220.5 (WIN) | -0.0327 |

Away team first in the final column. Ranks for the three unsealed cards (P-706, P-712 and, on P-712, rank 3 Over 10.5 corners, WIN) are the registered rule computed on the card.

- **Not imported:** `MINI202611257E4F4FBD-G0001` and `-G0010` (`NO_FORECAST`, no probabilities) and `MINI20261129T0949A-G0002` (no card bytes; settled descriptively, retained pending the original card). They consume no ID.
- **Canonical continuity:** highest ID before **P-703**; after **P-716**; next **P-717**. Reserved **P-518–P-522** untouched.

## Custody and readback

- `prediction logs/PREDICTION_LOG_COMBINED_11.md` before: **345,599 B**, SHA-256 `8e65cc64d0ab82dec8b5c88645450609cd3378af92694991e9beb8cac79cb5a3`, equal to the after-state recorded by the P-697–P-703 import.
- Appended: **199,464 B** (13 canonical wrappers holding the original card bytes, and 13 settlement addenda).
- After: **545,063 B**, SHA-256 `cc2407148537843ca9daaf70dc2f3532a07e69c0ab73b995530ef2e2e6d7112d`. The prefix is byte-identical; no CRLF in the suffix.
- [CANONICAL_READBACK.csv](CANONICAL_READBACK.csv): **26/26** blocks found byte-exact after the prefix.
- **Deep loss register:** 13 reviews (`DLR-2026-11-29-001` to `013`) appended to `research/deep_loss/DEEP_LOSS_REGISTER.csv`; `ml deep-loss check` reports the register valid (54 reviews).

## Track P (ONE-CHAT-v3) and training handoff

- Intake `research/one_chat/intake/2026-11-29-1` is built from every sealed card (24 admitted, 0 refused) and supersedes `2026-11-22-2` as the census; score with it alone. Outcomes for this batch's 11 sealed cards: `research/one_chat/outcomes/2026-11-29-1/OUTCOMES.csv` (P-705 L2 left out until resolved).
- Terminal `NO_FORECAST` dispositions were published on `forecast-seals` for the five registered requests with no sealed card (7E4F4FBD G0001, G0004, G0010; FROS7B21 G0001; T0949A G0002), commits `5f5d78523` to `b7387f4a9`.
- No game in this batch is Track P-eligible: first play is unverified on all 11 sealed cards. The verdict stays NOT_YET_DEMONSTRATED; `ml one-chat score` prints the current figures.
- CARD-TRAIN-v1 runs after the import commit (run folder listed in CURRENT_STATE). No learning-log folders exist for one-chat cards; none were built after the result.
