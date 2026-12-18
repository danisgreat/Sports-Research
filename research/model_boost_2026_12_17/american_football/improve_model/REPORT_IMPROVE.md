# American football: improvement round, MODEL agent (18 December 2026)

## Verdict

**`predict_improved.py` passes the acceptance test, so it can replace `best/predict_best.py`.** The comparison used the same held-out games, 1 January 2023 to 15 December 2026.

- It is **better in three families**: HANDICAP, WINNER when the request also carries the spread, and WINNER with no line.
- It is **identical in the TOTAL family.**
- It is **worse in none.**

| Family (test years) | Lines or games | Log loss: best → improved | Difference (95%) | Brier difference (95%) |
|---|---:|---|---|---|
| HANDICAP (pushes on whole-number lines) | 3,877 | 0.75445 → **0.75379** | **−0.00066 (−0.00133 to −0.00005)** | −0.00009 (−0.00018 to −0.00001) |
| TOTAL | 5,650 | 0.71869 → 0.71869 | 0 (no change) | 0 |
| WINNER, spread in the same request, no moneyline Price | 3,875 | 0.52639 → **0.50859** | **−0.01780 (−0.02362 to −0.01205)** | −0.00678 (−0.00929 to −0.00426) |
| WINNER, no line and no Price | 8,220 | 0.52408 → **0.52278** | **−0.00130 (−0.00196 to −0.00064)** | −0.00047 (−0.00075 to −0.00020) |
| WINNER with a moneyline Price | — | unchanged: the de-margined price | 0 | 0 |

The intervals come from a game bootstrap with 20,000 resamples. The full table is `results/improve_compare.csv`.

**Betting is unchanged.** No new betting rule was made, and the `bet` field is exactly best's:
- It never says BET, because no rule has passed a frozen test.
- It says "WATCH: …" for the same five rules as best.
- The college WATCH rules still assume a −110 price. The DATA agent's new openers with real prices cover only NFL games (968 games, 2022-2024), and no college price source appeared.

**None of this beats the bookmaker.** The gains come from using the line the owner already types into the request:
- The spread gives a better win probability than the score model.
- The line is where the key numbers sit, so it gives a better push probability.
- The one model-side gain is the DATA agent's college starting-QB block, used only for college WINNER requests that have no line.

## What changed (and only where it was shown to help)

1. **WINNER when the request also carries the spread (NFL and college, no moneyline Price).**
   - Before: best used the score model's own win probability.
   - Now: `p` comes from a **line-anchored margin distribution** (`anchor.py`):
     - a discrete Student-t (ν = 8) centred on the request's spread;
     - a scale that changes with the size of the spread and with the request's total line;
     - key-number weights over |margin|.
   - All of these are fitted on earlier seasons' closing lines and results.
   - Test years:
     - NFL: 0.6289 → **0.6033** (−0.0256, −0.0362 to −0.0149).
     - College: 0.4856 → **0.4709** (−0.0147, −0.0216 to −0.0077).
   - Reference: the de-margined NFL closing moneyline scores 0.6038 on the same games. So the spread alone gives a moneyline-quality win probability. When a moneyline Price is given, best's de-margined price is still used.
2. **HANDICAP on whole-number college lines: P(push).**
   - Before: P(push) came from the score model's distribution, centred on the model's own mean.
   - Now: it comes from the same line-anchored distribution, because the key numbers 3, 7, 10, 14 … sit on the line.
   - The split of the decided outcome between the two sides is still best's (the market).
   - College test years: −0.00092 (−0.00186 to −0.00006).
   - Out of time the score model **under-predicted** college pushes: 3.4% predicted against 5.2% observed on 2023+ whole-number lines.
   - NFL handicap pushes are unchanged. The anchored push did not beat the NFL v2 model there, in development or on test (−0.00014, −0.00092 to +0.00052).
3. **WINNER for NCAA FBS games with no line and no Price: the college starting-QB block.**
   - The block is the DATA agent's (`../improve_data/features.py`, `value.py`). It is a ridge on the model's margin residuals with home-minus-away starting-QB inputs: change of starter, new starter, value, and value gap.
   - It shifts the score model's margin mean. The request's `QB` line is used; without one, the team's usual starter is assumed.
   - FBS test years: 0.4839 → **0.4810** (−0.0029, −0.0044 to −0.0014).
   - The live QB table and the ridge are in `params/cfb_qb_state.json`, as of 15 December 2026.
     - The ridge coefficients, in points of margin: change of starter +0.10, new starter −1.95, value gap +0.56, value +0.34.
     - The table is used only for live predictions. An `as_of` before 16 December 2026 does not apply it, to avoid leakage.

Everything else is exactly predict_best's:
- TOTAL (college totals stay on the frozen residual model, the NFL on the market);
- NFL handicap pushes;
- WINNER without a line for the NFL, FCS, CFL and NFL preseason;
- WINNER with a moneyline Price;
- `p_model`, `market_p`, `quality`, `info_used`, `info_missing`, `bet` and the WATCH rules.

Two exceptions:
- college WINNER rows with no line add `qb` to `info_used` when it was given, or to `info_missing` when it was not;
- the push-adjusted rows rescale `p` and `market_p` by the new P(push), so the sides still add up to 1 − p_push.

## Protocol (no fooling ourselves)

- **Walk-forward everywhere.**
  - The anchored distributions, stacks and recalibrations used for calendar year Y are fitted only on games dated before 1 January Y.
  - Closing lines are used from 2012. Score-model forecasts exist from 2016.
  - The committed parameters keep one anchored fit per year (`params/improve_params.json`, keys 2017-2027, where 2027 = every game up to 15 December 2026). So a prediction `as_of` a past date uses only earlier games.
- **Development, 2017-2022, made every choice** (`results/improve_dev.csv`, `params/frozen_choices.json`).
  - Rule: a candidate replaces best in a segment only if its development bootstrap interval of the log-loss difference is entirely below 0. Among such candidates, the one with the lowest development log loss is chosen.
- **What was tried in total:**
  - 18 candidate-segment evaluations:
    - P(push) anchored and stacked, in 4 segments;
    - WINNER anchored and stacked, in 2 segments;
    - logit recalibration of p_model, in 5 competitions;
    - the college-QB shift, in 1 segment.
  - 2 versions of the anchored fit. The first used the shared Nelder-Mead start, which left the NFL scale slope stuck at 0. The second has an explicit initial simplex and is the one used. The choices were the same under both.
  - 2 selection rules. Rule v1 (adopt the lowest mean if it is below 0) was replaced by v2 before any test run, because v1 picked two unstable stacks (the NFL totals push stack's development interval ran from −0.0063 to +0.0072) and a recalibration with an interval through 0.
- **Test years, 2023-01-01 to 2026-12-15, were run twice, each run once.**
  - **Run 1** (`validate_improved.py test`) covered every line-based candidate and the recalibrations.
  - **Run 2** (`qb_block.py test`) covered only the college-QB candidate. It was added when the DATA agent's block appeared, chosen on development years (−0.00225, −0.00358 to −0.00085). The DATA agent had already scored that block on the same test years, with margin log loss and winner Brier.
  - Marker files in the private folder stop either run being repeated.
- **For the record, choices the rules rejected that the test years would have liked.** These did not change any choice:
  - the NCAA FBS recalibration: development −0.0003 (interval through 0), test −0.0034;
  - the college WINNER stack: test −0.0151, against −0.0147 for the anchored distribution chosen.

## Segment detail (test years; `results/improve_compare.csv`, all candidates in `results/improve_test_detail.csv`)

| Segment | Chosen | n | Best | Improved | Difference (95%) |
|---|---|---:|---:|---:|---|
| NFL handicap (push) | best | 1,106 | 0.76269 | 0.76269 | 0 |
| NFL total (push) | best | 1,106 | 0.71775 | 0.71775 | 0 |
| NFL WINNER, spread in request | anchored | 1,104 | 0.62890 | **0.60330** | −0.02560 (−0.03620 to −0.01487) |
| College handicap (push) | anchored | 2,771 | 0.75116 | **0.75024** | −0.00092 (−0.00186 to −0.00006) |
| College total (push) | best | 4,544 | 0.71892 | 0.71892 | 0 |
| College WINNER, spread in request | anchored | 2,771 | 0.48555 | **0.47086** | −0.01469 (−0.02163 to −0.00767) |
| NFL WINNER, no line | best | 1,104 | 0.62890 | 0.62890 | 0 |
| NFL preseason WINNER, no line | best | 188 | 0.70974 | 0.70974 | 0 |
| NCAA FBS WINNER, no line | college-QB shift | 3,672 | 0.48388 | **0.48097** | −0.00290 (−0.00438 to −0.00142) |
| NCAA FCS WINNER, no line | best | 2,934 | 0.51031 | 0.51031 | 0 |
| CFL WINNER, no line | best | 322 | 0.64019 | 0.64019 | 0 |

**Consistency** (`results/improve_consistency.csv`):
- `predict_improved` was replayed as of the game date on 12 sampled test games.
- It reproduces the validated anchored push, the side split and the win probability with a maximum absolute difference of 0.

**Draws:** 5,033,640,000 game-bootstrap draws (`results/improve_simulation.json`).

## Priorities from the brief: what was done and what was not

- **College: key numbers.** Done (item 2 above).
- **College: talent gaps between FBS and FCS.** Tested as cross-division terms in the recalibration, and rejected on development years.
- **College: FBS/FCS rating pooling.** Already in place: the 17 December model rates every division in one pool.
- **College starting QBs.** Done through the DATA agent's block (item 3).
- **NFL: QB-adjusted ratings.** Already in best (edge v2: QB change, new starter, value).
- **NFL injury report.**
  - The DATA agent's block: development margin log loss −0.00048 (−0.00121 to +0.00030) and winner Brier −0.00030 (−0.00067 to +0.00010).
  - It fails the development-interval rule, so it was not used.
  - Backup-QB values: an unknown starter is still treated as a new starter with value 0, as in best.
- **NFL totals residual.** No new model. The frozen W5 rule is unchanged, and the TOTAL family keeps the market's probability.
- **Calibration near the line.** The push and win-probability work above is that calibration. Logit recalibration of p_model was rejected everywhere on development years.
- **Replacing −110 in the WATCH rules.** Not done: no college prices appeared. The NFL W5 rule already uses real prices.

## Limits

- The WINNER gain assumes the request's spread is the market's current line. An alternative or stale line moves the anchored win probability with it.
- The handicap gain is small: about 0.0007 log loss on whole-number lines, and nothing on half-point lines.
- The college-QB table stops on 15 December 2026, and 2026 college closing lines are missing from every source. The live anchored college fit therefore uses seasons up to 2025.
- The QB identity in the history is the first QB to drop back in each game, so the starter is known only after kick-off. Live, it comes from the request's `QB` line.
- The DATA agent's folder was checked again at 08:00 UTC. Three of its blocks are not used here:
  - **College absences** are an after-the-game proxy, so they cannot be known before kick-off. Their winner Brier change also has an interval through 0.
  - **NFL injuries** fail the development rule (see above).
  - **An NFL table of nfelo lines** (with an NFL block on v2close) appeared at 08:00, after both test runs. It was not evaluated in this round.
- An old QB name can be wrong for the current season. The owner example's `QB: Alabama = Ty Simpson` is read as a change of starter, because the data's 2026 Alabama starter is Keelon Russell.

## Files

- `anchor.py`: the line-anchored distributions. Pure numpy.
- `predict_improved.py`: `predict(game, contracts, as_of=None)`, with the same outputs as `predict_best`.
- `validate_improved.py`:
  - `dev`: development choices;
  - `test`: run 1, once;
  - `export`: per-year anchored fits;
  - `consistency`: replay check.
- `qb_block.py`: `dev`, `test` (run 2, once) and `export` (the college QB table and ridge) for the college-QB candidate.
- `params/`:
  - `improve_params.json` (58 KB);
  - `cfb_qb_state.json` (204 KB);
  - `frozen_choices.json`;
  - `frozen_choices_qb.json`.
- `results/`:
  - `improve_compare.csv`;
  - `improve_dev.csv`;
  - `improve_test_detail.csv`;
  - `improve_qb_dev.csv`;
  - `improve_qb_test.csv`;
  - `improve_consistency.csv`;
  - `improve_simulation.json`.
- `tests/test_improved.py`: 8 tests, all passing. They cover:
  - the owner's example, and the same with every info line;
  - whole-number college pushes;
  - WINNER from the spread;
  - WINNER without a spread;
  - NFL info and never BET;
  - leakage (`as_of`);
  - the college QB block.
- Private work: `~/sports_private_data/model_boost_2026_12_17/american_football/improve_model/`. This holds the logs and the TEST_TOUCHED markers.
