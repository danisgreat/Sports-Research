# Baseball (MLB) improvement round, MODEL agent · 18 December 2026

## Verdict

**`predict_improved.py` meets the acceptance rule against `best/predict_best.py`.**

- **Better in one family.** On the run line without a price (9,479 test games, 2023 to 15 Dec 2026):
  - log loss −0.00122, 95% game-bootstrap interval **−0.00205 to −0.00038**;
  - Brier −0.00059 (−0.00098 to −0.00018).
- **Not worse in any family.** Every other interval includes 0 or the cell is identical:
  - moneyline without a price: −0.00082 (−0.00168 to +0.00005);
  - moneyline at the opening price: −0.00014 (−0.00043 to +0.00015);
  - every totals cell is identical, and so are the closing moneyline and the closing run line.

The score model underneath improves clearly as a forecaster of runs. Out-of-time Poisson deviance per team-game:

| Period | Change | 95% interval |
|---|---:|---|
| Development | −0.0081 | −0.0112 to −0.0049 |
| Test | **−0.0085** | **−0.0122 to −0.0047** |

For scale: the starting pitchers were worth +0.0100 on test in the best model's ablation.

**What does not change:**
- **The market.** Once a closing price is known, the market price is still the forecast for the moneyline and the run line. Totals stay on `predict_best`'s layers, because the development rule kept them.
- **Betting.** No new betting rule was tried. The `bet` field is `predict_best`'s frozen field: "NO BET", or "WATCH: F3 ..." for MLB totals at the opener, never "BET".

## Comparison on the same held-out games (results/improve_compare.csv)

Test years 2023-01-01 to 2026-12-15, MLB games with a recorded price. Log loss is for side A (home or over). A negative difference means `predict_improved` is better.

| Family | Price | Deployed source | Games | Best | Improved | Diff (95%) | Brier diff (95%) | Market |
|---|---|---|---:|---:|---:|---|---|---:|
| Run line | none | improved score model | 9,479 | 0.67859 | **0.67737** | **−0.00122 (−0.00205, −0.00038)** | −0.00059 (−0.00098, −0.00018) | 0.67484 |
| Moneyline | none | improved score model | 9,607 | 0.68006 | 0.67924 | −0.00082 (−0.00168, +0.00005) | −0.00038 (−0.00080, +0.00004) | 0.67746 |
| Moneyline | opening | blend refitted on the improved model | 9,613 | 0.67829 | 0.67815 | −0.00014 (−0.00043, +0.00015) | −0.00007 (−0.00021, +0.00008) | 0.67854 |
| Moneyline | closing | market price (same) | 9,607 | 0.67746 | 0.67746 | 0 | 0 | 0.67746 |
| Run line | closing | market price (same) | 9,479 | 0.67484 | 0.67484 | 0 | 0 | 0.67484 |
| Totals | none | best kept | 9,320 | 0.69287 | 0.69287 | 0 | 0 | 0.69247 |
| Totals | closing | best kept | 9,320 | 0.69237 | 0.69237 | 0 | 0 | 0.69247 |
| Totals | opening | best kept | 9,219 | 0.69134 | 0.69134 | 0 | 0 | 0.69273 |

For information only, here is what would have happened with the improved model in the totals cells too (not deployed; columns `info_all_improved_*`). Every interval includes 0:
- totals at the opener: −0.00012 (−0.00040, +0.00016);
- totals without a price: −0.00007 (−0.00032, +0.00017);
- totals at the close: −0.00001 (−0.00018, +0.00016).

Calibration by test deciles (`results/improve_calibration_test.csv`) is close to observed in every served cell.

## What was built

The structure is the best model's: v1 ratings × a pre-game Poisson factor × the NB/gamma score distribution.

**The new factor.** A Poisson GLM on regulation runs with offset log(v1 mean × exposure).
- Refitted every 1 January on 2011..Y−1, with 2020 left out.
- Ridge on the slopes (λ = 30).
- Every input comes from games dated before the game day only.
- The coefficients below are from the deployed fit (through 2026, `params/imp_glm.json`); ± is the standard error.

| Input | Built from (Retrosheet; earlier games only) | Coefficient |
|---|---|---|
| Temperature, wind out/in | As in the best model. A closed roof means 72°F and no wind. | +0.032 / +0.039 / −0.010 |
| Opposing starter K−BB rate | Exponentially weighted over 365 days, shrunk with 200 batters faced | −0.173 ± 0.010 per 0.1 |
| Starter HR rate, walk rate | Same | +0.012, −0.074 |
| Starter reliability | 1/√(1 + starts/5) and its interaction with the v1 starter rating | +0.049 ± 0.010 |
| v1 starter rating re-weighted | — | −0.085 ± 0.011 |
| Long layoff | 8-29 days since his last start in the same season | −0.020 ± 0.006 |
| Bullpen quality | Relief K−BB, HR and runs per out; decay 0.985 per game; prior 300 batters faced; halved at a new season | K−BB −0.049 ± 0.012, runs −0.026 ± 0.006 |
| Bullpen quality × starter depth | Starter's shrunk average outs per start | −0.011 ± 0.022 |
| Park factor with shrinkage by season | Residual of v1 without its own online park term. Seasons weighted 0.85^age, plus 150 pseudo-games. v1's online park value is kept as a separate input. | +0.046 ± 0.010 (shrunk park), −0.048 ± 0.006 (v1 park) |
| First three weeks of the season | Date vs that season's opening day | +0.038 ± 0.007 |

**Tried and dropped on development years** (`results/improve_dev_selection.csv`, 64 configurations):
- short rest;
- previous-start batters faced (the free stand-in for pitch count: Retrosheet pitching lines have no pitch counts);
- the starter's throwing hand;
- v1's bullpen residual.

**Totals distribution by park and weather.** The NB size was scaled by (expected total / 8.8)^c, for c = 0 to −2.
- c = −2 was best on development years (more dispersion when more runs are expected).
- That choice was moot, because the development rule then kept `predict_best`'s totals layers.

**Calibration near the line.** The same layer specifications as `predict_best` were refitted on 2014-2022 for the improved model:
- recalibration at the request's line without a price;
- a blend at the close;
- resid_x at the opener.

Stacking both score models in one layer was also tried on development years. It was worse there (`results/improve_dev_layers.csv`).

## Protocol and choices (no fooling ourselves)

**All choices were made on development years 2016-2022 and frozen in `params/choices.json` before the test:**
- the feature set, ridge λ and park shrinkage;
- the dispersion slope;
- which model each served cell uses.

**The cell rule.** The improved model serves a cell only if its walk-forward development log loss is below `predict_best`'s in that cell. Otherwise the cell is computed exactly as `predict_best` computes it.

| Cell | Development result | Decision |
|---|---|---|
| Moneyline, no price | −0.00145 | improved |
| Run line, no price | −0.00185 | improved |
| Moneyline at the opener | −0.00022 | improved |
| Totals without a price | +0.00026 | best kept |
| Totals at the close | +0.00023 | best kept |
| Totals at the opener | +0.00015 | best kept |

**Tried in development** (counted in `results/improve_simulation.json`):
- 64 score-model configurations;
- 10 dispersion variants;
- 54 layer variants (single and stacked);
- 6 served-cell choices;
- 0 new bet rules.

**The test years were scored twice.** The second run only changed `predict_best`'s reference: its market-feature means were aligned with `validate_best.py`, using 2016-2022 rows. That makes the F3 reference reproduce best's 660 bets at +7.9%. The improved numbers and every choice were unchanged.

**Bootstrap.** 600,000 resamples and 5.6 billion game draws, at 20,000 resamples per interval.

## F3 (WATCH only) re-checked, `results/improve_f3_info.csv`

**F3 as frozen** (best's open-time inputs), test years: 660 bets, +7.9% (+0.4 to +15.4). In 2026 it returned −7.0% on 136 bets.

**Announced, not actual, starters.** This uses the DATA agent's `improve_data/features.py` → `load_probables()`.
- In only 2 of the 660 F3 games did the probable differ from the actual starter, and both bets lost.
- Without them, F3 returns +8.2% (+0.9 to +15.6) on 658 bets.
- Caveat: before 2026 the probables come from the statsapi schedule. They have no timestamp and may be back-filled. Only 1,330 games in 2026 have a game-day feed timestamp.

**Real forecast wind.** This could not be re-validated. The DATA agent's day-before wind forecast covers only about 20% of 2016-2026 games so far (Open-Meteo returned 429 for some requests). F3's opener model never uses wind, so this does not affect F3 as frozen.

**F3 with the improved open-time inputs** (information only): 560 bets, +2.4% (−5.8 to +10.6), and −14.9% in 2026. A better score model makes F3 weaker, not stronger. This adds to the doubts about F3: it is still WATCH, never BET.

## Deployment notes

`predict_improved.predict(game, contracts, as_of=None)` has the same signature and outputs as `predict_best`, plus `model_version`.
- It calls `predict_best` and replaces `p`, `p_push`, `p_model` and `ev` only in the three improved MLB cells. Every other cell and every non-MLB competition is `predict_best` unchanged.
- It uses committed files only:
  - `params/imp_glm.json` (fits for 2024-2027);
  - `params/imp_state_<snapshot>.json.gz` (pitcher, bullpen, park and opening-day tables, dated before each v1 snapshot);
  - `params/layers.json`.
- Committed files total about 670 KB.

**Checked.** The deployed factors equal the walk-forward multipliers exactly for opening-day 2024, 2025 and 2026 games. The only exceptions are explained:
- the Seoul and Tokyo opening series, which come after the snapshot;
- the Athletics' new team code (ATH);
- one name collision, described under Fixes.

`tests/test_improved.py`: 10 tests pass. The best model's 11 tests still pass.

### Fixes in the improved cells (the coordinator should know; both are pre-existing in `predict.py` / `predict_best`)

1. **A named starter's rating is not regressed at a new season.** The walk-forward ratings regress a starter's rating by ρ_sp = 0.65 at his first start of a new season. `predict.py` does not do this for a NAMED starter, so all 2027 requests use the full end-of-2026 rating. `predict_improved` restores the validated value in its own cells.
2. **The surname fallback can match the wrong pitcher.** The fallback in `predict.py`'s pitcher resolver can pick a different pitcher, e.g. "Clay Holmes" → Grant Holmes when Clay has no recent start. `predict_improved` accepts a starter only on the exact name, or on the same surname plus first initial if that match is unique; otherwise it uses the rotation average. `predict_best`'s own cells still use the old resolver.

## Limits

- **Snapshots.** Predictions use the snapshot before `as_of`: 15 Dec 2026 for live requests. Pitcher, bullpen and park inputs do not update during 2027 until a new snapshot is exported. The same holds for v1.
- **Unknown starters.** When a starter is not given or not rated, the starter inputs take their training means, and v1 uses the rotation average. This combination was not separately validated (`imp_nosp` in development covers only the starter inputs). `quality` is MINIMAL in that case anyway.
- **Bookmaker prices.** They stay private. The committed results are aggregates only.
