# Nested score refit

This research run compares a new score ensemble with the [published ensemble](../ensemble.md). It preserves the original endpoints, team features, availability rules and observation sources. The final fits cover 670,818 eligible lane observations, with overlaps between lanes. The annual forecasts cover 605,409 lane observations. Prices, bookmaker lines, card grades and miss reports never enter either level of training.

## Fitting

The training script verifies the original admissions and reproduces the published four models and their prior-year blend. It checks the published annual forecasts row by row, including their missingness, and compares the published final coefficients to the reconstructed ones.

Twelve additional models share the published two-year imputation, standardisation and clipping. Each of four ridge penalties uses one-year, four-year and uniform historical weighting. The penalties are 12, 0.01 times the training sample size, 0.1 times that size and the full sample size. Training weights have mean one. The sample size includes mirrored tennis observations. The weighted ridge solves use unpenalised intercepts.

1. Within each penalty, choose nonnegative weights summing to one from prior annual held-out errors separately for both targets.
2. For each previous year, retain the errors of the five complete blends as they were actually available then. Never reapply today's weights to those historical predictions.
3. Use those errors to estimate another convex combination. Average this combination equally with the published ensemble to retain at least 50% of the established model. The default below 200 usable previous forecasts is the published model alone.

Both levels reuse the earlier squared-error objective and its penalty toward the first candidate, scaled by one mean squared error. The [weights ledger](refit_weights.csv) records the five final shares and each family's internal weights. The first target u is margin, first-half goals, corners or early runs. The second target v is total or innings.

All annual regression fits use outcomes known by 1 January. Team states continue to update as earlier results become available. The final regression fit admits outcomes known by 15 December 2026 AEDT. The blend weights always exclude the current calendar year. Historical scores use their annual forecasts, never the final coefficients.

## Reproduction

After reproducing the published ensemble with its required private inputs, run from the repository root.

    python -m research.model_boost_2026_12_17.continuation.training.review.refit
    python -m pytest -q research/model_boost_2026_12_17/continuation/training/review/test_refit.py

The coefficients retain the engine.predict schema. The private files under ~/sports_private_data/claude_20261218/review contain team states and the original archive columns with new p and q projections. The earlier coefficient and history files stay separate.

## Historical comparison

[Annual results](refit_annual.csv) and [pooled RMSE](refit_comparison.csv) cover the same 201,133 lane observations from January 2023 through June 2026. The published column refers to the previous four-model ensemble. The baseline column refers to expanding competition averages, with zero for tennis margin.

Against the published ensemble, 11 targets improved, 12 worsened and three tied. Equal weighting of all 26 targets gives a mean relative RMSE increase of 0.000328%, effectively flat. The corner-count error fell from 3.394 to 3.388, still above the competition benchmark of 3.386. Both rugby union targets worsened. Sevens had only 33 held-out observations.

This retrospective comparison supplies no overall reason to replace the published model. Pair outcomes and probability calibration require separate evaluation. The data and research design have already been examined, so this replay cannot establish prospective performance.
