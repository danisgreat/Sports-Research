# Two-pick research training · 18 December 2026

A [follow-up review of all 68 misses](review/README.md) adds the `--reviewed` option and an updated calibration model.

**The measured change was one fewer game with neither pick winning.** The 95% interval for the change in the hit rate covers zero. This replay cannot establish a future advantage. Use the new model as a research option with the local histories installed.

```powershell
python -m ml.boost request.txt --trained --json
```

The base route and `--refit` remain available. The new option returns both the raw shared-score probabilities and adjusted pair estimates. The command-line summary shows adjusted values. Individual side forecasts remain raw. No bookmaker prices enter training or ranking.

## Results on the original supplied lines

[Independent checks](audit.csv) match each pair to the original card, supplied sides, date, grades and contract text. [Line replay](lines.csv) covers 3,559 rows. [Predictions](predictions.csv) cover the same 421 games as the [previous selector](../either_pairs.csv), including one void game excluded from both denominators. Pushes count as nonwins. Only distinct score measures with a shared distribution are eligible. Each game supplies at most one selected pair.

| Settled results | Previous refit | New ensemble |
|---|---:|---:|
| At least one win | 351/420 (83.57%) | 352/420 (83.81%) |
| Exactly one win | 212 | 214 |
| Both won | 139 | 138 |
| Neither won | 69 | 68 |
| Average probability of at least one win | 87.19% | 86.95% |
| Brier score for at least one win, lower is better | 0.13558 | 0.13436 |
| At least one win from 1 November | 47/58 | 47/58 |
| Average probability from 1 November | 85.27% | 83.86% |
| Brier score from 1 November | 0.15173 | 0.15162 |

Seven settled selections changed. Australian rules and basketball each gained one hit. Rugby league lost one. The 50,000 paired resamples of 89 calendar days put the 95% interval at −0.50 to +1.12 percentage points. All 58 later selections stayed the same. Estimated probabilities remain high by 3.14 percentage points overall. [All 68 misses](misses.csv) retain both versions and the grades. No log outcome was rewritten.

## Training scope

The 15 December 2026 AEDT availability boundary and existing source exclusions remain unchanged. Data gaps were left alone. [Score training](ensemble.md) fits four historical weighting schemes per lane, then combines their coefficients using past annual prediction errors. Of 26 score targets, 18 improved, six worsened and two tied. Average relative error fell by 0.037%. Training uses 670,818 observations across 13 lanes in ten sports. Different targets can use the same game. Existing player and lineup modules were left unchanged.

[Pair training](rank.py) uses 1,667 candidate pairs across 421 fixtures. The response is whether at least one pick wins. A second regression estimates both winning given at least one win. Penalized logistic corrections use estimated side probabilities, dependence, direction, sport, type of score and whether the distribution is a prior. No grade, book price or original pick rank is a predictor. All eligible pairs from the same game together carry one game's weight. Probability calibration uses earlier out-of-period selections and constrains the reliability slope between 0.05 and 1 to avoid sharpening already extreme predictions.

[Monthly coefficients](ranker.json) train on games at least 21 days old at the beginning of each month. The November fit is frozen through the end of the replay. The separate final fit for predictions from 15 December uses 1,488 settled training pairs from 384 games dated through 24 November. Score histories use the full permitted availability window. The 21-day delay estimates grade availability because precise receipt times are missing.

[Selector comparison](comparison.csv) reports four research variants. The unrestricted correction gained two hits overall relative to the previous refit but lost three on the later 58 games. The adaptive blend also lost three later hits. The chosen rule keeps the ensemble's raw leader unless the trained alternative leads by more than one estimated standard deviation of their log-odds difference. The estimate uses the inverse penalized information matrix and is a heuristic. No override cleared that bar in this replay. The observed selection gain came from the score ensemble. The decision to retain the conservative rule followed a comparison of these already exposed outcomes. Future, separately recorded forecasts are needed to evaluate it.

## Numerical verification

Both runs allocate 1,000,000,000,000 trials over 421 games using seeded multinomial counts. This samples the same count distributions as independent categorical trials without storing a trillion individual rows.

- [Shared score paths](paths.json) reconstruct the supplied lines from the private histories and sample counts over individual historical rows. Both legs use the same row. Maximum at-least-one error was 0.00209 percentage points against raw summation.
- [Calibrated outcomes](trillion.json) draw counts for both, exactly one and neither from the adjusted probabilities. Maximum at-least-one error was 0.00256 percentage points.

These checks verify probability arithmetic. They add no observed outcomes or evidence of profitability.

## Reproduction

Use the repository root and the [existing private inputs](../README.md). The training directory under `~/sports_private_data/claude_20261218/` retains the new states, histories and candidate pool separately from the previous refit. The previous simulation receipt records its original evaluator at commit `ba23137cb`. The evaluator now accepts a separate history table for this experiment.

```powershell
python -m research.model_boost_2026_12_17.continuation.training.ensemble
python -m research.model_boost_2026_12_17.continuation.training.rank
python -m research.model_boost_2026_12_17.continuation.training.audit
python -m research.model_boost_2026_12_17.continuation.training.paths
python -m research.model_boost_2026_12_17.continuation.training.trillion
python -m pytest -q research/model_boost_2026_12_17/continuation
```
