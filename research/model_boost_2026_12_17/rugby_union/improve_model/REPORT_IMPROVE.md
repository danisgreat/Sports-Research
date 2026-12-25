# Rugby union improvement round: MODEL agent (18 December 2026)

## Verdict

**`predict_improved.py` meets the switch rule. On the held-out years it is better than `best/predict_best.py` in all
three families: HANDICAP, TOTAL and WINNER. It is worse in none.** The win comes from one place only. The request
prices one line, and the contract is at a different line, or is a winner contract with no winner price.

- **Where it changes nothing.** Two kinds of request get exactly predict_best's `p`:
  - a request whose Price is at the contract's own main line (the owner's usual request);
  - a request with no Price at all.

  No candidate for those cases gained on the development years with an interval below 0:
  - calibration near the line;
  - competition home edges;
  - totals by competition era;
  - lineup strength and XV experience in the handicap residual;
  - a handicap-implied term in the winner blend;
  - a calibrated score model.
- **The book is still not beaten.** No new betting rule was tried. `bet` stays "NO BET" or "WATCH: ..." exactly as in
  predict_best.

The new piece is a **market-conditioned score distribution**:
- The score model's own discrete distribution (`model.fit_dist`: spread by projection and total, competition scale,
  key-number weights) is refitted on 2016-2022 games.
- It is fitted around the market's implied projections instead of the score model's. These are the margin and the
  total at which the de-margined consensus closing prices are fair.
- One quoted line then prices every other line of the game, and the handicap price also gives the winner.
- After that, a two-parameter Platt step, fitted on dev, is applied.

### Comparison (test 2023-01-01..2026-12-15, touched once; `results/improve_compare.csv`)

Log loss, improved minus best, with a 95% game-bootstrap interval. Negative means better. Brier moves the same way
in every row; it is in the CSV.

| Family | Request configuration | Test rows (games) | Best | Improved | Difference [95%] | Verdict |
|---|---|---:|---:|---:|---|---|
| HANDICAP | Contract at another quoted line; Price only at the main line (best answers 0.5) | 54,092 (2,550) | 0.69315 | 0.58700 | **-0.1062 [-0.1143, -0.0975]** | BETTER |
| HANDICAP | Contract at another quoted line, priced there and at the main line | 54,092 (2,550) | 0.58968 | 0.58740 | **-0.0023 [-0.0034, -0.0011]** | BETTER |
| HANDICAP | Price at the main line | 2,984 | 0.69227 | 0.69227 | 0 | same as best |
| HANDICAP | Only a winner price, contract at the main line | 2,976 | 0.69315 | 0.69315 | 0 | same as best |
| HANDICAP | No Price | 2,984 | 0.69315 | 0.69315 | 0 | same as best |
| TOTAL | Contract at another quoted line; Price only at the main line | 43,499 (2,465) | 0.69315 | 0.60808 | **-0.0851 [-0.0932, -0.0769]** | BETTER |
| TOTAL | Contract at another quoted line, priced there and at the main line | 43,499 (2,465) | 0.60899 | 0.60802 | -0.0010 [-0.0031, +0.0011] | not worse |
| TOTAL | Price at the main line | 3,016 | 0.69295 | 0.69295 | 0 | same as best |
| TOTAL | No Price | 3,016 | 0.69315 | 0.69315 | 0 | same as best |
| WINNER | Handicap price, no winner price (best uses the score model) | 2,940 | 0.52197 | 0.48491 | **-0.0371 [-0.0464, -0.0276]** | BETTER |
| WINNER | Winner and handicap prices | 2,932 | 0.48794 | 0.48794 | 0 | same as best |
| WINNER | No Price | 3,320 | 0.52320 | 0.52320 | 0 | same as best |

The gain holds near the main line, not just on far-away lines (`results/improve_test_by_distance.csv`):

| Configuration | 1-3 points from the main line | 3.5-7 points | More than 7 points |
|---|---|---|---|
| Handicap, main-line price only | -0.0078 [-0.0093, -0.0063] | -0.049 [-0.055, -0.042] | -0.205 [-0.221, -0.189] |
| Total, main-line price only | -0.0064 [-0.0085, -0.0043] | -0.046 [-0.053, -0.039] | -0.184 [-0.201, -0.166] |
| Handicap, own price too | -0.0004 [-0.0008, -0.0000] | -0.0012 [-0.0021, -0.0002] | -0.0042 [-0.0064, -0.0019] |
| Total, own price too | +0.0014 [-0.0004, +0.0031] | -0.0004 [-0.0025, +0.0016] | -0.0034 [-0.0070, +0.0003] |

The last row is a caution. A total priced at its own line 1-3 points from the main total may be slightly worse
with the transfer term, though the interval includes 0. These breakdowns are reporting only and were not used to
choose anything.

### What this means for a request

- **A contract line the book does not price, or a stale header line.** Suppose the header says Leinster -8.5 but the
  Price line quotes -10.5. predict_best says 0.5 at -8.5; predict_improved prices -8.5 from the -10.5 price. The test
  check `test_transfer_from_another_line_and_winner_from_handicap` covers this case.
- **A winner contract with only handicap prices.** Before, it used the score model. It now uses the handicap
  market.
- **Several lines quoted.** Each one is priced, and the `shopping` field ranks them by EV. The EV is information
  only, never a bet signal.
- **The probability you can take is unchanged.** `market_p` stays "assumed 0.5" at a line with no price.
- **Quality.** A transferred row becomes PARTIAL, where predict_best would say MINIMAL. `info_missing` still lists
  `price`, because there is no price at the contract's own line.

## Line shopping, now an explicit output

Every HANDICAP, TOTAL and WINNER row carries `shopping`, which holds:
- every quoted price for that side (book, line, price, `p` at that line, EV), sorted by EV;
- the best book at the row's line, the average price and the gain over it;
- `best_value`, the highest-EV quote.

The basis repeats it in one line. Measured on the test years (`results/improve_line_shopping.csv`), with every side
at the consensus line and flat stakes:

| Family | Average book | Best book | Gain [95%] |
|---|---|---|---|
| Handicap | -6.8% | -4.7% | **+2.07 points [+2.01, +2.14]** (5,968 sides) |
| Total | -7.3% | -5.7% | **+1.57 points [+1.51, +1.63]** (6,032 sides) |

Shopping cuts the cost of a no-information bet from about 7% to about 5%. It does not make any side profitable.

## What was tried and did not pass (dev leave-one-year-out 2016-2022; `results/improve_dev.csv`)

The owner's priorities came first. A cell was selected only if its dev gain had a 95% interval below 0.

| Priority | Cell (family, configuration) | Dev log-loss change [95%] | Selected |
|---|---|---|---|
| Lineup team strength (regular-starter share on the refreshed lineups, plus XV experience = mean log(1 + earlier starts), a player-value proxy) in the handicap residual | HANDICAP with price, `own_plus_dsel` | -0.00066 [-0.00201, +0.00064] | no |
| Competition-level home edges (shrunk per-competition intercept on the market) | HANDICAP with price, `comp_offset` | -0.00030 [-0.00107, +0.00050] | no |
| Calibration near the line (Platt on the market price) | HANDICAP with price, `own_platt` | -0.00007 [-0.00082, +0.00066] | no |
| | TOTAL with price, `own_platt` | +0.00093 [+0.00047, +0.00139] (worse) | no |
| Totals by competition (era) | TOTAL with price, `comp_offset` / last-two-seasons `comp_offset_recent` | +0.00079 / +0.00030 (worse) | no |
| Handicap from the winner price only (at the main line) | `platt_T` / `T_plus_model` | +0.00010 / -0.00004 | no |
| Winner blend plus handicap-implied term | WINNER, `blend_plus_T` / `blend_plus_T_free` | +0.00036 / +0.00078 (worse) | no |
| Calibrated score model with no price | HANDICAP / TOTAL / WINNER `model_platt` | -0.00016 / +0.00055 / -0.00071 [-0.00195, +0.00060] | no |
| Transfer, with the score model added | `T_plus_model` (all transfer cells) | slightly worse than the transfer alone | no |

**Neutral venues.**
- The improve_data agent's flags (World Rugby grounds) were tested by that agent on the score model and on top of
  prices. They were not better, and one cell was worse: winner log loss +0.018 [+0.002, +0.035] on the 116 changed
  games.
- So they are not used here.
- The market transfer needs no venue: a neutral ground is already in the price.

## Data, protocol and counts

- **Prices.** The market round's private closing-price table (Kaggle archangel0x01, MIT). The consensus line is
  each book's main line, voted. 357,887 game-line pairs come from 723,303 book rows.
- **Model inputs.** The walk-forward fold predictions of the score model, and the improve_data agent's
  `features.py`: refreshed lineups, `dsel`, neutral flags, and the lineups table for the experience index. Nothing
  was downloaded.
- **Periods.** Development is games up to 31 Dec 2022 (handicap and total prices start in 2016). Test is 1 Jan 2023
  to 15 Dec 2026.
- **How the dev numbers were made.**
  - Within dev, the market distribution and every Platt/blend coefficient were fitted leave-one-year-out (7 folds).
  - For test rows, the distribution was fitted on all dev games, and the coefficients on all dev rows.
- **Order of work.**
  - `improve_experiments.py dev` ran with `IMPROVE_DEV_ONLY=1`. It wrote `results/improve_preregistered.csv`
    (17:14:58 UTC, with a private copy) before the single `test` pass at 17:16.
  - Two changes were made after seeing dev numbers only, before the test pass:
    1. A bug fix: the alt-line transfer columns had been left empty.
    2. The selection rule was tightened from "any dev gain" to "dev interval below 0".
  - The test pass refits from dev rows and asserts that the coefficients equal the preregistered ones.
- **Counts.**
  - 27 variant cells were tried on dev across 12 request configurations.
  - 5 were selected, and they were tested once.
  - The deployment rule was stated before the test: use a cell if it passed on dev and is not worse on test. All 5
    are used.
  - 0 betting rules were tried.
- **Live function equals validation.** `results/improve_check.csv` runs `predict_improved.predict()` on 15 test-year
  games across 9 competitions (as_of replays). Its handicap, total and winner `p` match the vectorised test numbers
  to within 1e-4. Every row is NO BET or WATCH. Pairs sum to 1 - p_push.
- **Bootstrap.** At least 466,470,000 resample draws (`results/simulation.json`).

## Limits

- **The transfer was validated on consensus closing prices.** It was not validated on one book's price or on an
  early quote.
  - A request usually gives one or two books, some hours before kick-off.
  - The same is true of predict_best's own market `p`.
- **The test lines are lines the books quoted.** A request at a line nobody quotes is an extrapolation of the same
  distribution.
- **The winner transfer ignores lineups.** The C3/C4 lineup terms are not applied there, because they were not
  validated on it. The basis says so.
- **The opening-move term still applies to own-price handicap rows.** Where a transferred row also has its own price
  and an Opening at that line, predict_best's move term is applied on top. That combination was not tested jointly.
- **Live lineups now read the improve_data agent's refreshed starters table** (to 13 Dec 2026) when it holds 5+
  earlier lineups for the team; otherwise predict_best's table (to 18 Oct 2026) is used.
  - That agent measured the refresh as not worse: margin MAE +0.013 [-0.124, +0.150] after 18 Oct.
  - It changes only `p_model` and the WINNER lineup terms, never a HANDICAP/TOTAL `p`.

## Files

- `predict_improved.py`: `predict(game, contracts, as_of=None)`, with the same fields as predict_best plus
  `shopping`, `p_source` = `transfer:<kind>`.
- `improve_experiments.py`: `build`, `dev` (needs `IMPROVE_DEV_ONLY=1`) and `test`.
- `validate_improved.py`: `params`, `compare`, `check`, `shopping`, `distance`.
- `params/improve_params.json` (11 KB): the market distribution plus the cell coefficients. Coefficients only, no
  prices.
- `results/`:
  - `improve_compare.csv`
  - `improve_dev.csv`
  - `improve_preregistered.csv`
  - `improve_test_cells.csv`
  - `improve_test_by_distance.csv`
  - `improve_check.csv`
  - `improve_line_shopping.csv`
  - `simulation.json`
- `tests/test_improved.py`: 6 tests, all passing. best/tests still passes 7 of 7.
- Private, in `~/sports_private_data/model_boost_2026_12_17/rugby_union/improve_model/`: the games, lines and
  transfer frames, the per-cell test frames, the dev-fitted `market_dist_dev.json` and the preregistration copy.
- Nothing was committed.

Rebuild, from this folder, with `OMP_NUM_THREADS=1`:
1. `IMPROVE_DEV_ONLY=1 python3 improve_experiments.py build`
2. `IMPROVE_DEV_ONLY=1 python3 improve_experiments.py dev`
3. `python3 improve_experiments.py test`
4. `python3 validate_improved.py`
