# Competition calibration and joint forecast study

The competition-adjusted and blended forecasts are available as research options. The published selector remains the default. The two candidates improved some score and probability estimates, with lower two-pick hit rates on the full matched replay.

| Candidate | Both won across matched binary pairs | Both won November onward | Joint Brier across 689 settled pairs |
|---|---:|---:|---:|
| Published December audit | 242/684 (35.4%) | 37/127 | 0.22317 |
| Competition adjustment and regularised score paths | 240/684 (35.1%) | 39/127 | 0.22367 |
| Blend learned from earlier cards | 235/684 (34.4%) | 36/127 | 0.22036 |

The original fixed-line test had 102/281 both-wins for the original joint model, 94/281 for the competition-adjusted version and 93/281 for the blend. The test used the original eligible contracts for all three. On the broad sample the competition-adjusted rule gained nine both-wins and lost eleven. November onward it gained five and lost three. The archive informed development in earlier turns, so these are retrospective comparisons. [Actual-line validation](actual_line_validation.csv) · [Original fixed lines](original_fixed_lines.csv) · [Selected pairs](top_two.csv)

## Score model changes

Every score lane passed through the same date-ordered model selection. Competition adjustments shrink local bias and slopes towards the pooled regression, with optional shorter recency weighting. Choices were locked from 2023–2025 rolling evaluations, and their coefficients were refitted on each available monthly slice through 15 December 2026 AEDT. The pooled score prediction was selected for both targets in AFL, baseball, corners, rugby union, soccer and sevens. Sevens had 33 development rows and no eligible 2026 score test. The other seven lanes selected ten adjustments. Nine improved their endpoint's 2026 RMSE, ranging from 0.08% for American football margin to 1.14% for rugby league margin. Full-time soccer margin changed by less than 0.01% in the adverse direction. [Monthly score validation](score_validation.csv)

Both revised forecasters keep integer match outcomes together, with a penalty and an effective sample-size floor to limit concentration in the fitted score distribution. Tennis mirrors score and match-winner outcomes under reversed player order. The revised J1 forecast fits first-half goals, full-time goals and corners together. Prior and lineup coverage are inherited from the preceding audit. The revision uses historical player rotations where already available. It has no new verified game-day lineups.

The blend combines corresponding outcome probabilities before applying the joint correction. Mixture weights and calibration are trained on earlier archive rows, using the existing three-day availability delay, or 21 days for tennis. Both are frozen for November onward. Settlement and bookmaker price joins occur after forecasting. Four timestamped NHL single markets had one win each for the candidates and bookmaker favourites. No two-market comparison had timestamps for both prices. [Competition market comparison](competition_market.csv) · [Blend market comparison](blend_market.csv)

An additional calibration experiment preserved the published selections and updated only the estimated probability. The Brier score was 0.22300 versus 0.22317 on all settled pairs and 0.20258 versus 0.20197 in November and December. It is an audit result. [Same-pair calibration](published_pair_calibration.csv)

## Reproduce and issue a research forecast

Run these commands from the repository root. Fitting and score regeneration require the private observations and player histories from the preceding audit. The saved score and joint coefficients and the forecast and settlement tables are included.

~~~powershell
$prefix = 'research.audit_2026_12_16.improve'
python -m "$prefix.competition"
python -m "$prefix.validate_revised"
python -m "$prefix.published_calibration"
python -m pytest research/audit_2026_12_16/improve -q
~~~

To recalculate only the comparisons from the saved predictions, pass `--reuse` to `validate_revised`. To freeze a future research forecast, use `python -m research.audit_2026_12_16.improve.journal freeze card.json --model competition` or select `--model blend`. Each receipt identifies the model and retains the same pre-start and grading checks.
