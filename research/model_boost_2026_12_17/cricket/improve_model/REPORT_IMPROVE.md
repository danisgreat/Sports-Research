# Cricket improvement round: model (18 December 2026)

**Research only.** This doesn't change any card, rank, baseline or settlement. No bookmaker price is read or stored. Nothing is committed by this agent.

## Verdict

- **`predict_improved.py` meets the switch rule against `best/predict_best.py`.** The test years are 2018–2026, scored on the same innings and lines. The 95% intervals are match-bootstrap intervals of the difference.
  - **Team totals are better wherever the batting order matters.** With the order known, T20 log loss changes by −0.00198 (−0.00242, −0.00152) and ODI by −0.00170 (−0.00253, −0.00082). Before the toss, T20 changes by −0.00144 (−0.00180, −0.00108) and ODI by −0.00168 (−0.00233, −0.00104). The side batting first is unchanged.
  - **Early overs are better in most situations.** For ODI over 5, venue known: −0.00146 (−0.00291, −0.00005). For T20 over 6 with no venue: −0.00166 (−0.00239, −0.00083). With the announced XI: −0.00096 (−0.00176, −0.00017).
  - **Nothing is worse.** Every interval is either below 0 or includes 0. The ODI over 10 line and the batting-first team totals are unchanged.
  - Brier scores move the same way.
- **Two changes, each chosen by a rule fixed before the test years were scored:**
  1. **Chase dynamics (team totals, named side batting second).** The chase simulation's shift and correlation are re-chosen each year from the previous six years' chases, instead of being chosen once on 2012–2017.
     - Out of time, predict_best's chaser P(over) ran high in every test year: 0.345 against 0.301 observed at the T20 typical score.
     - After the change it is 0.316 against 0.301.
     - The T20 shift is now +5 runs every year (it was +10). For ODI it is −15 to 0, with ρ of 0.3 to 0.45 (it was +10 and 0.15).
  2. **Residual states (T20 over 6 / Hundred 25 balls, and ODI over 5).** The walk-forward mean is multiplied by 1 + ridge(z). Here z is the base model's own lagged out-of-time misses:
     - by competition, with a fast and a slow half-life;
     - by format family;
     - by venue;
     - by batting side and by bowling side;
     - plus the competition's season clock.
     This is the stage-2 shrinkage for venue levels and era inflation. The distribution is then re-estimated.
- **Betting is unchanged.** No rule has passed a frozen test. `bet` is "NO BET" or the existing "WATCH: logged-lines model side |p−0.5|≥0.05", never "BET". **No new betting rules were tried this round (0).**
- **How to read the gains.** They are real but small: 0.001 to 0.004 nats per line. They don't show that the model beats the book.

## Comparison numbers ([results/improve_compare.csv](results/improve_compare.csv))

Log loss at the base model's 5-line grid (the competition's lagged typical score, ±0.5 and ±1 sd), test years 2018–2026. Δ = improved − best. Negative is better.

| Situation | Target | Contracts | Best | Improved | Δ log loss (95%) | Δ Brier (95%) |
|---|---|---:|---:|---:|---|---|
| Batting first, venue known | T20 total | 11,413 | 0.51057 | 0.51057 | 0 (unchanged) | 0 |
| Order known, both sides | T20 total | 20,565 | 0.48831 | 0.48633 | **−0.00198 (−0.00242, −0.00152)** | **−0.00087 (−0.00103, −0.00072)** |
| Named side chases | T20 total | 10,295 | 0.46714 | 0.46319 | **−0.00395 (−0.00486, −0.00306)** | **−0.00175 (−0.00208, −0.00144)** |
| Pre-toss, both sides | T20 total | 20,540 | 0.52014 | 0.51870 | **−0.00144 (−0.00180, −0.00108)** | **−0.00054 (−0.00069, −0.00041)** |
| Batting first, venue known | ODI total | 2,708 | 0.53591 | 0.53591 | 0 (unchanged) | 0 |
| Order known, both sides | ODI total | 4,365 | 0.51930 | 0.51761 | **−0.00170 (−0.00253, −0.00082)** | **−0.00070 (−0.00101, −0.00038)** |
| Named side chases | ODI total | 2,185 | 0.50366 | 0.50027 | **−0.00339 (−0.00516, −0.00161)** | **−0.00140 (−0.00205, −0.00077)** |
| Pre-toss, both sides | ODI total | 4,360 | 0.54679 | 0.54510 | **−0.00168 (−0.00233, −0.00104)** | **−0.00064 (−0.00088, −0.00038)** |
| Batting first, venue known | T20 over 6 / H 25 balls | 11,962 | 0.54097 | 0.54016 | −0.00081 (−0.00160, +0.00003) | **−0.00038 (−0.00069, −0.00007)** |
| No venue given | T20 over 6 | 11,962 | 0.54801 | 0.54636 | **−0.00166 (−0.00239, −0.00083)** | **−0.00068 (−0.00097, −0.00038)** |
| Lineups given (XI) | T20 over 6 | 11,962 | 0.54024 | 0.53928 | **−0.00096 (−0.00176, −0.00017)** | **−0.00043 (−0.00073, −0.00011)** |
| Order known, both sides | T20 over 6 | 23,090 | 0.54622 | 0.54566 | −0.00056 (−0.00118, +0.00007) | **−0.00028 (−0.00051, −0.00003)** |
| Pre-toss, both sides | T20 over 6 | 23,090 | 0.54675 | 0.54610 | **−0.00065 (−0.00125, −0.00003)** | **−0.00031 (−0.00054, −0.00008)** |
| Batting first, venue known | ODI over 10 | 2,975 | 0.57900 | 0.57900 | 0 (unchanged) | 0 |
| Batting first, venue known | ODI over 5 | 2,982 | 0.49417 | 0.49272 | **−0.00146 (−0.00291, −0.00005)** | **−0.00055 (−0.00108, −0.00004)** |
| No venue given | ODI over 5 | 2,982 | 0.49748 | 0.49509 | **−0.00239 (−0.00377, −0.00106)** | **−0.00089 (−0.00141, −0.00038)** |
| Lineups given (XI) | ODI over 5 | 2,982 | 0.49233 | 0.49075 | **−0.00158 (−0.00297, −0.00022)** | **−0.00058 (−0.00110, −0.00005)** |
| Order known, both sides | ODI over 5 | 5,828 | 0.49914 | 0.49814 | −0.00100 (−0.00206, +0.00014) | −0.00040 (−0.00080, −0.00000) |
| Pre-toss, both sides | ODI over 5 | 5,828 | 0.50372 | 0.50280 | −0.00092 (−0.00193, +0.00014) | **−0.00039 (−0.00076, −0.00001)** |

- **"Best" reproduces predict_best's own probabilities.** In the first-innings rows the stored walk-forward P was matched to 1e−6. The chase rows use 4,000 draws per side per match, with the same random numbers for both models.
- **Development years 2016–2017 are in the CSV too.** There, the ODI over 5 order-known and pre-toss rows lean worse: +0.0028 (−0.0005, +0.0062) and +0.0022 (−0.0009, +0.0054). The intervals include 0, and the test years go the other way. It is still a caution for that small target.
- **Owner's logged lines** ([results/improve_logged_lines.csv](results/improve_logged_lines.csv); 112 contracts in 48 games; reference only, never used for a choice):

  | Probability | Best | Improved |
  |---|---:|---:|
  | Pre-toss log loss | 0.67983 | 0.67767 |
  | Actual-order log loss | 0.66695 | 0.66524 |

  The hit rate of the favoured side is 58.9% for both, and 58.0% pre-toss for improved. This set is far too small to separate the two models.
- **Calibration near the line** ([results/improve_calibration.csv](results/improve_calibration.csv)). At the typical score, T20 over 6 deciles were already within about 1–2 points under predict_best, and they stay so. A logistic recalibration was therefore not added.

## How it was chosen (protocol, counts)

- **Stage-2 corrections** ([experiments.py](experiments.py), [results/improve_candidates.csv](results/improve_candidates.csv)).
  - **Candidates.** Seven per target, 35 in all:
    - residual-state mean correction at two ridge strengths (α 30 and 300);
    - a scale model only;
    - the mean correction plus the scale model;
    - the mean correction plus the DATA agent's pre-toss columns from `improve_data/features.py` (venue history and last-sheet roles), with and without the scale model;
    - a gradient-boosting stack.
  - **Fitting.** For year Y, each stage-2 model is fitted on 2012…Y−1 out-of-time rows only.
  - **Choosing.** The rule was written in the file's docstring before the run: per target, lowest 2014–2017 log loss, kept only if it beats the base there. It chose:
    - T20 over 6: α 300;
    - ODI over 5: α 30;
    - base for the rest.
  - **The test numbers of every candidate were printed in the same run, and are all in the CSV.** The choice was not changed after seeing them. Some unchosen candidates looked better on test, for example the ODI total residual correction at −0.0031. They are not adopted, because adopting them now would be a post-hoc choice. They are leads to confirm on 2027 games.
  - **Why the development years favour the base.** In 2014–2017 the stage-2 model had only 2–5 years of residual history.
- **Chase** ([chase_experiments.py](chase_experiments.py), [results/improve_chase_candidates.csv](results/improve_chase_candidates.csv)).
  - **Candidates.** Three per format, 6 in all: additive shift × ρ grid; shift only; shift as a fraction of the mean × ρ.
  - **Re-estimation.** Each year from the chases of Y−6…Y−1, with that year's walk-forward distribution and common random numbers.
  - **Choosing.** The rule: lowest 2016–2017 chase log loss, beating the base. It chose:
    - T20: shift only. Development −0.00086, against −0.00083 for shift × ρ.
    - ODI: shift × ρ.
  - On test, shift × ρ would have been better for T20 (−0.0074 against −0.0039 on the chasing side). It wasn't switched to.
- **Betting rules tried this round: 0.** The WATCH rule is predict_best's, unchanged. It is evaluated on the improved p.

## What wasn't done, and why

- **A refit of the mean model on the announced XI's roles** (the DATA agent's `xr_*` at-toss columns). These need the roles computed for the request's named XI at prediction time. The DATA agent's own test was not significant against the base. Not tried.
- **Joint powerplay and full-innings model.** The marginal probabilities served don't depend on the joint law. The base report already shows that joint draws beat independent ones for four-way outcomes. Not changed.
- **Weather and toss prior.** The DATA agent found no gain. Not used.
- **Re-checked before finishing.** `improve_data/features.py` was last changed at 16:29 UTC. Its columns were tried (above) and not chosen by the development rule.

## Files

- **[predict_improved.py](predict_improved.py).** `predict(game, contracts, as_of=None)`, with the same fields as predict_best (p, p_push, p_model, market_p, info_used, info_missing, quality, bet and so on).
  - It wraps predict_best and swaps in the corrected base predictions. Information handling and the bet logic are unchanged.
  - The basis says "improved v1 …".
  - Live use reads committed files only: [params/stage2_params.json](params/stage2_params.json) (250 KB), [params/resid_state.json](params/resid_state.json) (residual states to 16 Dec 2026), [params/chase_choice.json](params/chase_choice.json) and [params/choice.json](params/choice.json).
  - An `as_of` replay rebuilds the residual states from innings before `as_of`, using the private tables.
- **[validate_improved.py](validate_improved.py).** Writes results/improve_compare.csv, improve_calibration.csv, improve_logged_lines.csv and simulation.json.
- **[stage2.py](stage2.py).** The pure functions.
- **[tests/test_improved.py](tests/test_improved.py).** Covers:
  - the owner example, without information lines and with all of them;
  - the same fields and information flags as predict_best;
  - that only the chosen targets move;
  - sides summing to 1 − p_push;
  - integer pushes;
  - that `bet` is never "BET";
  - leakage: residual features don't change when later results change, and the `as_of` replay.
  - All 8 tests pass, together with the 10 tests in best/tests.
- **Monte Carlo** ([results/simulation.json](results/simulation.json)): 2,160,236,000 draws. That is 222 million chase draws in chase_experiments plus 1.94 billion chase and bootstrap draws in validate_improved.
- **Rebuild** (about 7 CPU minutes on one process, with the private Cricsheet tables):

  ```
  python experiments.py
  python chase_experiments.py
  python validate_improved.py
  ```

- **Private files** are in `~/sports_private_data/model_boost_2026_12_17/cricket/improve_model/`: per-candidate predictions and logs.
