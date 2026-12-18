# Sport calibration and at least one win

On 420 settled games the new pair won at least once in **355 (84.52%)**. The previous [joint model](../README.md) hit 354 (84.29%). One void, P-540, stays outside both denominators. The [66-miss investigation](diagnosis.md) retains the earlier grades. The [case register](diagnosis.csv) and [paired outcomes](validation_misses.csv) can be joined by game_key. The [full comparison](validation_transitions.csv) includes new failures.

## How much changed

| Metric | Previous | Sport calibration |
|---|---:|---:|
| Misses | 66 | 65 |
| Both win | 138 | 140 |
| Either wins from November | 47/58 | 47/58 |
| Mean either probability | 84.86% | 83.90% |
| Either Brier score | 0.13012 | 0.12789 |
| Either log loss | 0.42429 | 0.41548 |
| Average absolute sport gap, weighted by games | 6.09 pp | 4.77 pp |
| Same gap with each sport weighted equally | 10.06 pp | 8.31 pp |
| Either calibration error across ten probability bins | 1.11 pp | 1.19 pp |
| Both-win sport gap, weighted by games | 4.19 pp | 5.08 pp |

Of 35 changed pairs on settled games, seven recovered an old miss and six created a new one. The other 59 old misses persisted. The paired 95% interval for the hit-rate change spans −1.40 to +2.04 percentage points. The change in weighted sport gap spans −2.32 to +0.73 points. These descriptive intervals resample 89 game dates together across models 50,000 times. They exclude uncertainty from model selection. All games, including November onward, have been reviewed before. The observed gain is too small to establish a prospective advantage.

[Holding the original selections fixed](fixed_pairs.csv) and scoring them in their complete menus reduces the sport gap to 5.86 points and Brier to 0.12815. The remaining improvement includes the effect of choosing different pairs. November onward covers only four sports on 17 dates. Its weighted gap moves from 11.60 to 2.60 points with four recoveries and four regressions.

## Signed calibration by sport

Positive values mean overconfidence. Gaps compare each version's mean predicted probability with its own observed hit rate in percentage points. The [group file](validation_groups.csv) also includes competition results.

| Sport | Old hits | New hits | Old gap | New gap |
|---|---:|---:|---:|---:|
| American football | 8/11 | 9/11 | +8.34 | −1.67 |
| Australian rules | 16/21 | 16/21 | +9.77 | +5.12 |
| Baseball | 124/144 | 123/144 | −2.92 | −2.69 |
| Basketball | 76/86 | 75/86 | −3.95 | −2.83 |
| Cricket | 33/43 | 33/43 | +11.25 | +9.03 |
| Ice hockey | 28/38 | 30/38 | +6.81 | +2.03 |
| Rugby league | 12/18 | 12/18 | +19.97 | +16.49 |
| Rugby union | 2/2 | 2/2 | −17.76 | −20.71 |
| Soccer | 50/52 | 50/52 | −5.59 | −6.99 |
| Tennis | 5/5 | 5/5 | −14.28 | −15.54 |

Rugby league and cricket still overpredict. Soccer, tennis and rugby union became more conservative. Five or fewer games cannot measure calibration reliably. A separate score check corroborated both legs in 41 of the 66 original misses. The other 25 retain the recorded grades with incomplete arithmetic verification. Unresolved data stays unchanged.

## Training and limits

1. [Retrain 13 score lanes](refit.md) through 15 December 2026 AEDT with earlier-year reliability estimates. Mean relative target RMSE rose 0.03008% versus the published ensemble. Replay the same 3,559 line records and 1,667 eligible pairs in 421 fixtures. Bookmaker prices, game identifiers and outcomes are excluded from forecast features.
2. Fit four joint outcome probabilities using leg strength, dependence, prior status and direction by market. Minimize binary log loss for neither leg winning, with equal total weight per fixture and ridge regularization. A push is a nonwin. Voids are excluded from training. The chosen binary profile tied the Brier profile for most hits and gave slightly lower Brier error and sport gap among [eight comparisons](profiles.csv). This choice uses historical results.
3. Estimate each game's reference probability by averaging all eligible pairs. Start by shrinking 40% of the clipped log-odds advantage toward that reference. Fit shared and sport-specific intercepts and slopes on earlier out-of-period selections with ridge penalties. A sport without earlier selections uses the shared fit. Refit the conditional chance of both winning on earlier hits. Multiply by the adjusted chance of either winning to preserve ordering. Rank by either probability with both as the tie-breaker. The raw line probabilities remain separate.
4. Refit monthly from July to November with a 21-day gap. Reuse the 1 November pair fit through the last historical game. Score inputs follow their own pregame availability dates. The 15 December pair fit has 384 eligible games through 24 November and is reserved for requests at or beyond that cutoff. [Validation](validation.csv) and [calibration gaps](validation_gaps.csv) use historical fits only. The trillion aggregate categorical draws check arithmetic, adding no independent outcomes.

## Run with private inputs

From the repository root, after the earlier training and review exports are present, run the following commands in PowerShell. The private histories, states and candidate rows stay outside Git. The [digest list](receipts.json) records inputs and artifacts. The existing default stays unchanged.

~~~powershell
$m = "research.model_boost_2026_12_17.continuation.training.review.specific"
foreach ($step in "diagnose","refit","extract","model","validate","readback") {
    python -m "$m.$step"
    if ($LASTEXITCODE) { throw $step }
}
python -m pytest -q research/model_boost_2026_12_17/continuation/training/review/specific
python -m ml.boost request.txt --specific --json
~~~
