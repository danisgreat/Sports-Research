# Basketball improvement round, MODEL agent · 18 December 2026

## Verdict

**Switch: yes, by the acceptance rule.** On the same held-out games, `predict_improved.py` is better than `best/predict_best.py` in one family and not worse in any:

- **Better: NBA opening totals.** Log loss falls by **2.1 per 1,000** (95% interval −3.9 to −0.3) on 3,207 games from 2023 to 2026. Brier falls by 1.0 per 1,000 (−1.9 to −0.2).
  - With the `Out:` line (game-day report): −2.4 (−4.2 to −0.5).
  - With the evening-before report, which is what is known when openers are posted: −2.2 (−4.0 to −0.4).
- **Not worse anywhere else.** NBA opening spreads are −0.9 (−2.3 to +0.6). All four NCAA cells have intervals that include 0. NBA closing lines, every WNBA line and all winner rows are identical to predict_best (the market's price).

**Caveat on the size of the gain.** A large share of it comes from ESPN core "opening" totals that sit far from the close.
- 11% of 2023–26 test games have an opener at least 6 points from the close. In the development years (SBR openers) it is 4%.
- Limited to games whose opener is within 4 points of the close, the gain is −1.0 per 1,000 (−2.8 to +1.0). The direction is the same, but it is no longer significant.
- Some of the test-year openers look wrong, for example 202.5 against a 214.5 close.

**Betting: no BET. One new rule is at WATCH.** "NBA opening total, improved residual EV rule" (τ = 0.56, chosen on development years) was tested once on 2023–26:
- 490 bets, 62.2% won, **+18.6% a bet** at the recorded opening prices.
- Game-bootstrap interval **+10.4% to +26.8%** (1,000,000 resamples). Under the market-is-right null the p-value was below 0.000001.

By the frozen protocol, that interval qualifies as **BET**. I am holding it at **WATCH** because the post-test data audit found three problems:
- 26% of its bets are on openers at least 6 points from the close, against 11% of all games.
- On bets whose opener was within 2 points of the close, it returned +3.1% (interval −10.4% to +16.4%).
- The ESPN core "open" field has not been checked against a recorded opener.

To get a clean verdict, record openers live (`Opening:` with the posting time) and re-test, or verify the 2023–26 openers.

## Comparison with predict_best (test years; Δ = improved − best, per 1,000 games; 95% game-bootstrap interval, 2,000 resamples)

Full table: [results/improve_compare.csv](results/improve_compare.csv). Per year: [results/improve_by_year.csv](results/improve_by_year.csv). Calibration: [results/improve_calibration.csv](results/improve_calibration.csv).

Scenario "Price, no Out" (the played-last-game rule):

| Cell | Games | Improved uses | Δ log loss | Δ Brier | Improved vs market | Best vs market |
| --- | ---: | --- | --- | --- | --- | --- |
| NBA total, open | 3,207 | stack | **−2.11 (−3.86 to −0.30)** | **−1.03 (−1.85 to −0.17)** | −5.77 (−8.66 to −2.86) | −3.66 |
| NBA spread, open | 3,190 | ctx_int (new) | −0.86 (−2.34 to +0.61) | −0.43 (−1.22 to +0.31) | −0.86 | 0 (market) |
| NBA spread / total, close | 5,072 / 5,083 | market | 0 | 0 | 0 | 0 |
| NCAA spread, close | 2,122 | stack_ctx | +0.24 (−0.58 to +1.13) | +0.12 (−0.29 to +0.54) | +0.34 | +0.10 |
| NCAA spread, open | 2,116 | stack_ctx | +0.05 (−1.68 to +1.82) | +0.03 (−0.86 to +0.85) | +0.60 | +0.55 |
| NCAA total, close | 2,126 | stack_ctx | −0.06 (−1.65 to +1.49) | −0.03 (−0.83 to +0.78) | +1.10 | +1.16 |
| NCAA total, open | 2,126 | stack_ctx | −0.56 (−3.45 to +2.64) | −0.25 (−1.74 to +1.27) | −0.58 | −0.02 |
| WNBA, all four cells | 351 | market (transfer not deployed) | 0 | 0 | 0 | 0 |
| Winner rows, all competitions | — | market | 0 | 0 | — | — |

The NBA opening total row under other information:

| Information | Δ log loss vs best |
| --- | --- |
| Price + Out, game-day report | −2.36 (−4.24 to −0.46) |
| Price + Out, evening-before report | −2.22 (−3.96 to −0.39) |
| No Price (market 0.5 at the line) | −2.15 (−3.89 to −0.45) |
| Stale player state (no availability) | −1.53 (−3.25 to +0.16) |

Data check, openers within 4 points of the close (uses the close, so it is a diagnostic and not a rule):

| Line | Games | Δ log loss vs best |
| --- | ---: | --- |
| NBA total, open | 2,586 | −0.97 (−2.79 to +0.98) |
| NBA spread, open | 3,021 | −0.69 (−2.16 to +0.79) |

By year, NBA opening totals, improved − best:

| Year | Games | Δ log loss |
| --- | ---: | ---: |
| 2023 | 477 | +1.34 |
| 2024 | 1,278 | −3.56 |
| 2025 | 244 | −1.76 |
| 2026 | 1,208 | −2.01 |

**Where the NBA opening-total gain comes from.** The same stacked features with weights frozen at the end of 2022 give −2.04 (−3.77 to −0.32). Refitting predict_best's own one-input form each year gives only −0.39 (−0.81 to +0.04). So the gain is from the new inputs, not from the yearly refit.

## What changed (predict_improved.py)

predict_improved keeps predict_best's structure. The market's de-margined probability at the request's line is moved by a residual model, `logit p = logit market_p + a + b·x`. Only the residual changes.

1. **Stacked score-model inputs (ensembles/stacking).**
   - The GBM's distance to the line, in sd units.
   - Next to it, the plain, fast and slow ratings' distances (`z_rt`, `z_fast`, `z_slow`).
   - The residual learns how far to trust each rating relative to the line. At NBA opening totals the 2026 weights are 0.43 (GBM), −1.20 (plain), +0.71 (fast) and +0.72 (slow): in effect, recent-form disagreement with the slow and plain ratings.
2. **Player availability as its own term.** The edge round's minutes-weighted availability shift (game score, plus-minus and points per minute of the players expected to play, against the team's baseline) gets its own coefficient. With an `Out:` line it uses the request's list (the official-report rule). Without one it uses the played-last-game rule. This is what wires `Out:` into NBA opening spreads, which predict_best left at the market.
3. **Context terms where development years chose them.**
   - Line level, early season (fewer than 8 games), early × model, playoffs.
   - Rest and back-to-backs (both teams' back-to-backs for totals).
   - Pace, with possessions relative to the competition mean, for totals.
4. **Fitting.**
   - An offset logistic with an L2 penalty, solved exactly by Newton steps. Real prices in later years and assumed −110 in development years are both handled.
   - It is refitted each 1 January on every earlier game with that line.
   - The committed weights use every game to 15 Dec 2026.
   - For `as_of` before that, predict_improved uses the fit made at the start of `as_of`'s year, so there is no look-ahead (tested).
5. **Calibration near the line.** The residual is the calibration map. The improved model's top and bottom deciles are better aligned than predict_best's, which is under-confident there. In the 0.6–0.7 bin, for example: improved mean 0.63, best 0.58, actual 0.78.
6. **Unchanged:**
   - NBA closing lines (nothing beat the close on development years)
   - WNBA
   - winner rows
   - the edge WATCH rule
   - all request parsing, `info_used`, `info_missing`, `quality`
   - `p_model`

   New output fields: `p_best` (predict_best's p) and `model` (`improved` or `best`).
7. **Availability refresh.** If predict_best's committed player state is stale, the DATA agent's `improve_data/features.py` (`nba_availability_from_game`: refreshed state, cached official reports) is used when it applies. Its historical tables were not built when this finished (`available_tables()` all False), so no DATA-agent feature entered the fitted or validated model.

## Protocol

- **Development selection** ([develop_improved.py](develop_improved.py), [params/improved_dev.json](params/improved_dev.json), [results/improve_dev_selection.csv](results/improve_dev_selection.csv)).
  - Every competition × family × line was scored by an inner walk-forward on development years only: NBA 2016–2022, each year fitted on earlier years from 2013; NCAA 2016–2021.
  - Candidates: 9 feature sets × 4 penalties, plus 2 recency half-lives on each cell's winner.
  - The lowest inner log loss won, and the residual was used only if it beat the market there.
  - Development gains over the market, per 1,000:

    | Cell | Improved | predict_best's form |
    | --- | ---: | ---: |
    | NBA open total | +1.90 | +1.26 |
    | NBA open spread | +0.42 | −0.20 |
    | NCAA open total | +5.06 | +3.84 |
    | NCAA close total | +1.15 | +0.61 |
    | NCAA close spread | +0.18 | +0.06 |
    | NCAA open spread | +0.48 | +0.18 |
    | NBA closing lines | ≤ 0 (market kept) | — |

  - **313 models and rules were tried on development years**, including the 5 rule thresholds.
- **Test** ([validate_improved.py](validate_improved.py)). The test years are the same as validate_best.py: NBA 1 Jan 2023 – 15 Dec 2026, NCAA 2024-25/2025-26, WNBA 2026. predict_best's p is recomputed exactly as validate_best.py does; it reproduces −4.217 at NBA opening totals with `Out:`.
- **Live check.** On 60 sampled 2026 games, `predict_improved.predict` matched the validation frame to a median difference of 0.0000. The largest difference was 0.023, on one game where predict_best's own live p differed by the same amount.
- **WNBA.** The pre-registered transfer (NBA weights for WNBA opening totals, allowed because NBA weights beat the market on NCAA development years) failed its first out-of-sample check: +13.5 per 1,000 against the market (−11.2 to +38.8) on 351 games. The WNBA ratings' fast/slow distances are on a different scale. **Not deployed; WNBA p stays the market's.** This decision was made after seeing the test, and it can only return WNBA to predict_best.

## WNBA totals and other priorities not improved

- **WNBA totals** (the weakest segment). There are no WNBA lines before 2026, so no WNBA residual can be fitted or chosen without using the test season. The NBA→WNBA transfer failed (above). The next step is to log `Price:`, `Opening:` and `Close:` on WNBA requests. One season, about 250 games, would allow a WNBA-specific penalty fit.
- **On/off player values.** No free lineup (on/off) history was available. The availability term uses the edge round's box-score rates.
- **Pace-based totals.** Pace was offered in every context set. Development years chose it for NCAA (stack_ctx) but not for NBA opening totals.

## Files

| File | What |
| --- | --- |
| `predict_improved.py` | Same signature and outputs as best/predict_best.py, plus `p_best` and `model` |
| `improve_lib.py` | Feature definitions (shared by fit, validation and live) and the offset-logistic fitter |
| `frames.py` | Builds evaluation frames from the earlier rounds' private tables (read-only) |
| `develop_improved.py` | Development-years selection, then freezes the choices |
| `validate_improved.py` | Test comparison against predict_best, the one-time rule test and its audit, deployable weights |
| `params/improved_params.json` | Deployed weights, per-year fits, rule and status |
| `tests/test_improved.py` | 9 tests: owner example, every info line, sides sum, open-total residual, never BET, WNBA not deployed, as_of leakage (2) |

Private logs are in `~/sports_private_data/model_boost_2026_12_17/basketball/improve_model/`: develop.log, validate.log, audit_rule.py and consistency.py.

Run: `OMP_NUM_THREADS=1 python develop_improved.py && python validate_improved.py && python -m pytest tests -q`
