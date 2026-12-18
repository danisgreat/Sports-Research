# Review of 68 missed pairs and ten-sport refit

The new model got **at least one pick right on 354 of 420 settled games**. The published model got 352. The gain was 0.48 percentage points, with a 95% interval from −0.45 to +1.43 points using 50,000 paired resamples of whole game dates. The results support further testing. They do not establish a lasting advantage.

Use `python -m ml.boost request.txt --reviewed --json` with the local private histories installed. This is a research option. The earlier `--trained` and `--refit` options remain available for comparison. The CLI reports adjusted pair probabilities and raw individual-side estimates. Prices and logged ranks are excluded.

## Where the misses went

[All 68 original misses](diagnosis.csv) were checked against supplied contracts, grades, timing and alternatives. The [diagnosis](diagnosis.md) covers score evidence and limitations. The [follow-up register](miss_followup.csv) shows every earlier miss and the new miss, including the revised probability on the original two picks.

- 65 misses persisted. Of the 16 changed selections, three recovered a miss and one introduced a miss. The [change log](validation_changes.csv) records every transition.
- P-240 switched to White Sox +1.5 and under 8.5. P-505 switched from Cojute +2.5 to Salvadorenos −2.5. P-607 switched from under 6.5 to over 6.5 while keeping Penguins +1.5.
- P-215 lost its winning over 169.5 when the model chose the under. That leaves 66 misses in total.
- The saved scores reproduced 978 full-game grades, including both picks on 42 of the 68 misses. The other 26 lack a complete check against saved scores. Original grades and unresolved data are unchanged. A different pair would have hit in 67 of 68 cases in hindsight. That information never enters selection.

## Probabilities and selection

| [Matched results](validation.csv) | Published | Reviewed |
|---|---:|---:|
| At least one win | 352/420 (83.81%) | 354/420 (84.29%) |
| Both win | 138 | 138 |
| Neither wins | 68 | 66 |
| Average chance of at least one win | 86.95% | 84.86% |
| Forecast minus actual | +3.14 pp | +0.57 pp |
| Brier score for at least one win | 0.13436 | 0.13012 |
| At least one win from 1 November | 47/58 | 47/58 |
| Average forecast from 1 November | 83.86% | 81.61% |
| Brier score from 1 November | 0.15162 | 0.14568 |

Lower Brier is better. The [fixed-pick comparison](fixed_pairs.csv) applies the new scores and calibration to the published picks. Holding those contract IDs fixed, average bias fell to +1.04 points and Brier to 0.13276. The remaining change reflects selection. For both winning, average forecast bias fell to −0.11 points, but Brier worsened from 0.20659 to 0.21148.

Aggregate calibration can hide large differences. The reviewed at-least-one estimates still exceed observed rates by 19.97 points in rugby league (18 games), 11.25 in cricket (43 games) and 6.81 in ice hockey (38 games). The model underestimates some other sports. See [sport and date breakdowns](validation_reliability.csv) and [probability bands](validation_bins.csv). These samples are small, especially by sport.

## How training works

1. [Refit all 13 score variants](refit.md) on the same 670,818 eligible observations, with overlap across targets. Availability ends **15 December 2026 AEDT**. Annual forecasts use earlier outcomes. Team histories are updated as results become available. The new score models add 12 ridge fits per variant to the four earlier weighting schemes. Overall score RMSE was essentially unchanged, with 11 targets improving, 12 worsening and three tied. Player and lineup modules are unchanged.
2. [Rebuild all 3,559 sides](lines.csv) and the identical 1,667 eligible candidate pairs. Each pair uses two distinct measures from the same historical score distribution and the same card. Outcomes, original pick ranks and prices stay outside candidate construction. Each game gets one selection. Pushes count as nonwins and the single void game is excluded from performance scores.
3. [Fit the four joint outcomes](joint.py) using earlier game results. A small continuity correction prevents zero empirical probabilities. The model separately adjusts evidence about each side and the dependence between them. Ridge regularization limits extreme corrections, and the candidates for a given game share one unit of training weight. A second stage learns pooled and sport-level corrections from earlier out-of-period selections, with partial pooling toward the global estimate. It estimates the chance of either winning, then the chance of both winning given at least one win.
4. Rank by the adjusted chance of at least one win, with both winning as the tiebreaker. [Monthly fits](joint.json) impose a 21-day delay on grade use because historical grade receipt timestamps are incomplete. The November fit stays fixed through the rest of the replay. The final fit uses 1,488 pairs from 384 settled games dated through 24 November and applies from 15 December. The score history uses the full allowed availability window.
5. [Compare research variants](profiles.csv) on the same games. The primary joint profile achieved 354 hits. The score-only ranking and a version with extra directional features each achieved 353. The directional version achieved 48 hits in the last 58 games versus 47 for the primary profile. These outcomes were already accessible during research. All comparisons are retrospective, including November onward.

[Predictions](predictions.csv) preserve row IDs, cutoffs and grades. The [trillion-trial aggregate check](trillion.json) samples counts for both, exactly one and neither from fixed adjusted probabilities. It verifies arithmetic only. [Input hashes](receipts.json) cover the source ledgers, predictions, coefficients, private histories and states.

## Reproduce

Use the repository root with the [published training prerequisites](../README.md). The review keeps its private files separately under `~/sports_private_data/claude_20261218/review`. The previous private candidate file is required for the audit.

```powershell
python -m research.model_boost_2026_12_17.continuation.training.review.diagnose --scores
python -m research.model_boost_2026_12_17.continuation.training.review.refit
python -m research.model_boost_2026_12_17.continuation.training.review.extract
python -m research.model_boost_2026_12_17.continuation.training.review.joint
python -m research.model_boost_2026_12_17.continuation.training.review.validate
python -m research.model_boost_2026_12_17.continuation.training.review.readback
python -m pytest -q research/model_boost_2026_12_17/continuation
```

The [sport calibration follow-up](specific/README.md) traces all 66 misses and evaluates direct training on the chance of at least one win.
