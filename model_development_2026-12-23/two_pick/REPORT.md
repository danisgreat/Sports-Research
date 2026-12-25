# Two-pick selection study, 23 December 2026

**Answer: no. No fixed pair rule raised both aims once every rule used the same forecasts.** The rule chosen on the older games, S3, beat the baseline on both aims in the holdout. That gain came from better single forecasts, not from the way pairs are chosen. S3's label is **RESEARCH ONLY**. Nothing should be promoted.

## The test
- The plan was locked first. Open points and departures went into its "Deviations" section before C2 was opened.
- Choice on C1 (739,748 games before 1 July 2025): **S3, the two best single sides**, +2.5 points any and +2.8 both.
- C2 (1 July 2025 to 15 December 2026): scored once, after choice.json was written. 134,765 games, 95% intervals from whole weeks.

| Rule | Any | Both | Change in any, points | Change in both, points | Label |
|---|---:|---:|---|---|---|
| R0 baseline | 80.0% | 37.8% | | | baseline |
| **S3 chosen** | **83.0%** | **41.0%** | **+2.99 (2.70 to 3.27)** | **+3.13 (2.78 to 3.48)** | **RESEARCH ONLY** |
| S1 highest any | 86.8% | 28.9% | +6.83 (6.55 to 7.10) | -8.98 (-9.64 to -8.29) | REJECTED |
| S2 highest both | 81.4% | 41.9% | +1.41 (1.09 to 1.71) | +4.08 (3.76 to 4.41) | RESEARCH ONLY |
| S4 near-highest any | 86.7% | 29.5% | +6.77 (6.48 to 7.04) | -8.35 (-9.00 to -7.69) | REJECTED |
| S5 keep unless both rise | 82.3% | 40.7% | +2.36 (2.08 to 2.65) | +2.86 (2.60 to 3.13) | RESEARCH ONLY |
| S6 as S5, 2 points | 82.2% | 40.6% | +2.25 (1.99 to 2.53) | +2.72 (2.46 to 2.99) | RESEARCH ONLY |
| S7 averaged, highest any | 86.5% | 28.0% | +6.58 (6.30 to 6.84) | -9.82 (-10.50 to -9.11) | REJECTED |
| S8 averaged, S5 rule | 81.9% | 40.2% | +1.91 (1.67 to 2.16) | +2.36 (2.11 to 2.61) | RESEARCH ONLY |
| S9 no link | 83.0% | 41.0% | +2.98 (2.70 to 3.27) | +3.13 (2.78 to 3.48) | RESEARCH ONLY |

- **Why S3 is not ready:** the plan asks for a lower both-win Brier score. It was 0.2281 against 0.2271 (+0.0010, -0.0002 to +0.0021). Pairs that win more often score higher by nature, and on the same pairs the new model beat the reference (-0.0133). The test was set in advance, so the label stands.
- S3 passed every other test. Stated chances were 0.4 points (any) and 0.3 points (both) too high. The worst band was off by 1.4 points. Both gains stayed positive without tennis, without the largest competition, without the best four weeks, and in the second half.
- S8 passed all the numbers, but it was not the rule under test.
- S3 rescued 11,999 misses, lost 7,972 hits, gained 16,260 doubles and lost 12,043.

## Where the gain comes from
- S9 is the baseline's own rule on the new model's chances. S3 picks the same pair as S9 in 99.9% of games.
- Against S9, no rule raised both aims. S1 gave +3.9 any and -12.1 both. S2 gave -1.6 and +0.9. S5, S6 and S8 lost on both.
- **Soccer, the usual menu:** S3 changed any by -0.04 points (-0.33 to +0.26) and both by +1.88 (1.44 to 2.31). It does not raise both there. In ice hockey the any gain is also unproven (+0.32, -0.14 to +0.79).
- The largest gains are in American football (+9.1 and +11.1) and basketball (+6.8 and +7.2), where the simple reference sets weak lines. Expect far less on a bookmaker's line.
- On the 420 real cards (development only) no gain shows: main 354 any and 138 both, primary 353 and 142. On the 418 cards with a full menu, main had 353 and 138, R0 347 and 151, S3 344 and 149, S1 349 and 138.

## The link between picks
The joint table beat independence on the same pairs: Brier -0.0024 (-0.0027 to -0.0021) for any and -0.0025 (-0.0028 to -0.0023) for both. It matters in soccer, tennis and cricket. It is close to zero in basketball, and unproven in rugby league and Australian rules. **Use it to state honest chances.** It cannot raise both aims, because any + both always equals the two single chances added together.

## Loss review
| | Games | Misses expected from stated chances (95% range) | Happened | If well calibrated |
|---|---:|---|---:|---|
| 420 cards, main | 420 | 53.8 (41 to 67) | 66 | about 70 (55 to 85), fitted in hindsight |
| 23 games, baseline | 23 | 3.9 (1 to 8) | 5 | about 4 |
| 23 games, selector | 23 | 4.0 (1 to 8) | 7 | about 4 |

Most misses were expected. The archive's excess is 12 misses, near the edge of chance (4%). These causes overlap and do not add up:
- **Chances stated too high: the likely main cause.** Both aims fell short: 354 any against 366 stated, 138 both against 155. A wrong link would push them in opposite directions. A hindsight correction explains all 12, but calibration from earlier cards recovered only 1.
- **Wrong link: no evidence.** Dropping the link predicts 7 more misses, with the same Brier score.
- **Pair choice: none in the archive.** S1 rescued 10 misses and made 14. In the 23 games the selector rescued none and made 2, both by switching from under to over.
- **Data or settlement fault: none found.** No main pick used a mislabelled line. One card had a wrong-team price and was not a miss. All 46 baseline grades and all 46 selector grades follow from the recorded scores.
- **Thin support: unproven.** Cards with no team history had 24 misses against 17 expected.

## Limits
- Every sport used the project's stored walk-forward forecasts and one simple reference written for this study. C2 had already been used to test the single-line models.
- Lines come from the simple reference, so hit rates flatter the model and say nothing about profit.
- Tennis is 44% of C2. Soccer covers 19,907 of 37,155 games, because corners are missing elsewhere.
- 13,024 C2 scores (ice hockey, basketball) are older Flashscore rows. S3 gains the same without them.
- Only 2 of the 23 games have verified pregame timing. Scores were not rechecked online.
- The first C1 run had a fault in the joint table and chose S1. It was fixed before C2 was opened, and both runs are on file.

Main tables: c2_table.csv, c2_groups.csv, set_a_counts.csv, loss_review.csv. Tests: `python tests.py` (8 pass).
