# Annual score ensemble

The 13 final fits use 670,818 eligible lane observations. The annual replay produced 605,409 out-of-year score forecasts starting in 2014. Different lanes can cover the same fixture.

## What changed

For each lane the training script fits four ridge regressions with penalty 120. Each uses the original two-year model's feature centring, scaling, missing-value handling and clipping. The half-lives for outcome weights are six months, two years, eight years and uniform weighting over all available history. Tennis keeps the mirrored training rows. There are no prices, bookmaker lines, exam labels or player lineup inputs.

For every January fit, the script uses outcomes available by that date. During each held-out year the team states continue to update as results become available. The model coefficients stay fixed. The final fit includes observations available through 15 December 2026 AEDT. It is for new predictions only. Earlier dates use the annual forecasts stored in the private parquet files.

The [weights table](ensemble_weights.csv) records each lane, cutoff and target. For each target, nonnegative weights summing to one minimise the sum of squared prediction errors on previous calendar years' held-out games known by the cutoff. A penalty equal to the reference mean squared error times squared distance from the two-year weights discourages unstable changes. The script solves all 15 nonempty subsets of the four experts. Under 200 prior forecasts the two-year model keeps full weight. The final weights exclude all 2026 games, even though the final regressions can train on available 2026 outcomes. The first target u is margin, first-half goals, corners or early runs. The second target v is total or innings.

## Historical comparison

[Annual results](ensemble_annual.csv) and [pooled RMSE](ensemble_comparison.csv) cover 201,133 lane observations from January 2023 through June 2026 under the original diagnostic protocol. Lower RMSE is better. The ensemble improved 18 of 26 targets versus the original two-year model. Six regressed slightly, including both cricket targets. Both sevens targets were unchanged with just 33 eligible forecasts. The mean relative RMSE reduction across the 26 targets was 0.037%, with each target weighted equally. The corner-count error still exceeded the expanding competition average. The simple average benchmark uses zero for tennis margin.

These changes are small. The archive has already informed research choices. The comparison cannot establish prospective improvement, probability calibration or pair success.

## Reproduction

With the [existing private refit prerequisites](../README.md) and completed refit in place, run from the repository root.

    python -m research.model_boost_2026_12_17.continuation.training.ensemble
    python -m pytest -q research/model_boost_2026_12_17/continuation/training/test_ensemble.py

The training run rechecks the private export, replacement digests, source admissions, observation identity and result availability. It verifies every held-out two-year prediction against the original and checks that pooled coefficients reproduce the weighted expert predictions. All original source limitations apply, including date-level availability estimates and incomplete histories. No source gaps were modified.

The public coefficients in coefficients/{lane}.json retain the engine.predict model schema. State and paired histories remain private in ~/sports_private_data/claude_20261218/training/{lane}_state.json and {lane}.parquet. Cricket format coverage still uses the original private refit/formats.parquet when required.
