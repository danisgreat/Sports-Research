# Why 68 pairs missed

The published selection won at least one leg in 352 of 420 settled games (83.81%). Both legs won in 138 games (32.86%). One further selection, P-540, was void. This is a retrospective analysis through 15 December 2026 AEDT. The choice of alternatives below uses the results and cannot serve as a prediction.

## What could have changed

- In 67 misses a different eligible pair won at least one leg. In 64 a different pair won both. No winning alternative had a higher raw either-win score than the published choice on a miss. In 20 misses the best winning alternative was within two percentage points. A tie or narrow gap does not identify which side to choose ahead of play.
- Many games offered multiple ways to win. Even on the 352 successful selections, 336 had another either-win pair and 240 had another both-win pair. These counts are per game and alternatives often share legs.
- P-426 had no winning eligible pair. Both full-match unders and the supplied away handicap lost. The first-half under 1.5 won but was outside this full-time candidate pool. The full-match overs were synthetic complements.
- P-616 TNT +2 and P-587 over six goals pushed. Their partners lost. The other 66 misses were double losses. P-040 Adelaide -23.5 was withdrawn according to PREDICTION_LOG_COMBINED.md line 9010. It stays void even though the final score is known.

## Confidence and evidence

The mean calibrated either-win forecast was 86.95% against 83.81% realised. The mean was 85.10% on misses and 87.30% on hits. The 119 games assigned at least 90% averaged 94.92% and returned 107 hits (89.92%). Calibrated Brier was 0.13436 against raw 0.13471 on these same selections. The both-win forecast averaged 36.36% against 32.86% realised.

Cricket returned 33/43 against 90.83% forecast, ice hockey 27/38 against 84.02%, and rugby league 12/18 against 89.01%. These are small groups. Review calibration on fresh dates, particularly when support is thin. In 47 of 68 misses the saved calibration count was below 30. This flag is descriptive. It does not exclude a fixture or imply that these forecasts were individually calibrated.

The checks reconciled all 1,667 candidate pairs to original book IDs, supplied sides, contract text, grades, fixture keys and dates, then matched the 68 published miss records. No numeric grade conflicts were detected. On 66 misses neither selected book row contained an observed number. An additional check against saved team scores reproduced 978 full-game grades across 251 fixtures, including both selected grades on 42 misses. The other 26 misses have no complete verification from that check. Saved scores can share upstream sources with the register. This does not independently authenticate every final or overtime rule.

## Files and reproduction

Run from the repository root using the same private candidate export and refit tables.

~~~powershell
$r = 'research/model_boost_2026_12_17/continuation/training/review'
python "$r/diagnose.py" --scores
python -m pytest "$r/test_diagnose.py" -q
~~~

The candidate export SHA-256 is 841464da002e582caba47b6d0c10b5106f8c46e9dbc9e31bd19cb4329b5a129e. Without --scores the script regenerates only the main three tables.

- diagnosis.csv contains one row per miss. diagnosis_all.csv includes the 352 successful controls. First and second are zero-based BOOK_LINES.csv data row IDs. Read the side and line columns when a contract names both directions. The best columns identify the highest raw either-win score among other settled pairs with a win. Ties use descending raw both-win score then candidate file order. Rank counts all candidates before grade filtering. Gap equals selected minus best alternative raw either-win probability. Empty best fields mean no other settled pair won.
- Alternative counts exclude the selection and any pair with a void. Push lines count distinct eligible IDs in that game. DISTINCT_ENDPOINTS identifies different periods to inspect, including cricket opening segments paired with innings totals. The script checks numeric grade constraints only within a shared axis, endpoint and subject. It treats match winners separately from handicap constraints.
- diagnosis_summary.csv splits settled games by outcome, sport, basis, confidence and November onward. Confidence intervals here are bins with inclusive lower limits. Brier on a subset selected by outcome is descriptive only.
- diagnosis_scores.csv identifies checked IDs. This optional pass uses unique ordered team, group and date matches from six team sports with full-game margin, winner and total lines. It skips voids and does not infer period results from final scores.
