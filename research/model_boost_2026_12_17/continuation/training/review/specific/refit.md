# Sport and score reliability

The retraining run rebuilt the [published four-model ensemble](../../ensemble.md) and the [nested review](../refit.md) across all 13 lanes. It kept the original sources, admission rules, score definitions, availability lags and date window. It used no prices, supplied lines or card grades. The 670,818 final training observations and 605,409 out-of-year forecasts include overlapping lanes.

## How weights are learned

The [weight table](refit_weights.csv) has separate entries by lane, cutoff and target. The first target u is margin, first-half goals, corners or early runs. The second target v is total or innings.

1. Start from the published score model. Estimate how far to move toward the nested review using prior forecasts from completed calendar years whose outcomes were available by the cutoff.
2. Save the resulting forecast in each held-out year. Compare these historical blends with the competition's lagged scoring levels. Estimate a second share toward those levels, again using earlier years only.
3. Combine the three sets of coefficients on the common feature scale. The competition forecast uses the engine's two lagged group features, including its 200-game smoothing window after warm-up, standardisation and clipping. Tennis uses zero for neutral margin.

For each step, regress the historical forecast error on the proposed change without an intercept. Subtract one year-clustered standard error from the estimated share, then limit the result to the interval from zero to one. This reduces the weight of changes with inconsistent yearly evidence. The adjustment is a heuristic. Few earlier years can make it unstable. With fewer than 200 eligible forecasts, fewer than three annual cohorts or negligible differences between forecasts, the share is zero.

The annual models train through each January cutoff. Team states update only as results become available. The final regressions use outcomes available by 15 December 2026 AEDT. No 2026 outcomes enter the final blend weights. At that cutoff 16 of 26 targets changed from the published forecast and ten kept it unchanged.

## Historical comparison

The [annual](refit_annual.csv) and [pooled](refit_comparison.csv) tables cover identical observations from January 2023 through June 2026, totalling 201,133 lane observations. Lower RMSE is better. Deltas subtract the named comparator from the new model. The baseline column uses expanding competition averages with a zero tennis margin.

| Comparator | Improved | Worse | Tied | Mean relative RMSE change |
| --- | ---: | ---: | ---: | ---: |
| Published ensemble | 6 | 10 | 10 | +0.03008% |
| Nested review | 8 | 15 | 3 | +0.02974% |

Each target has equal weight in the mean. Corner-count RMSE fell from 3.394 to 3.389, still above the simple benchmark of 3.386. Rugby union total RMSE rose from 15.715 to 15.789. This historical experiment does not justify replacing the published score model. It does not test pair selection or future calibration.

## Reproduce

After completing both earlier refits with the private inputs, run from the repository root.

    python -m research.model_boost_2026_12_17.continuation.training.review.specific.refit
    python -m pytest -q research/model_boost_2026_12_17/continuation/training/review/specific/test_refit.py

The build checks both earlier forecast archives and both final coefficient sets against its fresh fits. It verifies that the pooled coefficients reproduce the weighted forecasts. The public coefficients retain the engine.predict schema. The updated p and q forecasts and team states live under ~/sports_private_data/claude_20261218/specific. The earlier archives stay unchanged.
