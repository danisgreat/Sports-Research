# Rugby union: market-anchored models (18 December 2026)

## Verdict

**Nothing beats the book on the untouched test years (2023-01-01 to 2026-12-15).** No rule's test return interval is
above zero. 296 rule/model cells were tried on the development years.

- **Market-residual model (handicap).** It was chosen on 2016-2022. On the test years it is slightly *worse* than the
  closing market: log loss 0.6948 against the market's 0.6923. Its bets returned -6.1% [-14.0, +1.8] at the average
  closing price.
- **Totals.** No variant beat the market even on the development years.
- **The score model adds almost nothing once the close is known.** In the encompassing blend its weight is 0.08 on
  handicaps, 0.06 on totals and 0.05 on the winner.
- **Biases are real but too small to beat the margin:**
  - Favourites cover the handicap less often than the market implies: 47.3% (dev) and 48.9% (test), where the market
    says about 49.9%.
  - Backing every underdog still lost on test: -3.2% [-6.3, -0.2] even at the best book's price.
  - On the winner market, heavy favourites (no-vig 0.80 or more) are about break-even at the best price
    (test -0.4% [-2.1, +1.3]).
  - Longshots lose 30-40%.
- **Line shopping.**
  - Taking the best of up to ~15 books instead of the average cuts the cost of a no-information bet from about 7% to
    about 5%.
  - A rule that hunts for prices above the other books' consensus looked good on dev but lost badly on test:
    -19.5% [-37.8, -1.1].
- **Japan League One and Tests hints (pre-registered).** On the test years the model's side won 54.3%-57.7% of the time.
  The returns were between -0.1% and +9.4%, and every interval includes zero.
  - These test years were already included in the 18 Dec closing-line test that produced the hints, so this is not a
    clean confirmation.
  - Only games from 16 Dec 2026 onward can confirm the hints.
- **Opening prices.** The model does not anticipate price moves: 47.0% of test moves went toward its side. Its bets at
  bet365/William Hill/bwin opening prices lost money (handicap -8.1% [-16.0, 0.0]).

**What is deployed.** `predict_market.py` returns **p = the line's own implied probability** for HANDICAP and TOTAL. That
is 0.5 at a standard two-way line, or the de-margined price if prices are given. The fitted models did not beat that.
For WINNER with prices, it applies the dev-fitted blend: logit p = 1.165·logit(market) + 0.046·logit(model) + 0.039.
- That blend is the only fitted piece that was not worse on test: log loss 0.4911 vs 0.4936, difference -0.0025
  [-0.0057, +0.0008].
- It is a calibration correction, not a betting edge. It was never tested as a bet rule.

## Data and protocol

- **Prices.** Kaggle `archangel0x01/rugby-results-closing-odds-and-match-stats` (MIT; public aggregation of bookmaker
  closing prices, labelled workaround). It was downloaded by `../closing.py` and is reused here; nothing new was
  fetched.
  - Per game, it gives every book's closing price on every handicap and total line (up to ~20 books; handicap/total
    from 2016) and 1x2 prices from 2008.
  - `odds_history.parquet` gives bet365, William Hill and bwin first and later quotes. These are at a fixed line, so
    they are price moves. The median first quote is 25 hours before kick-off.
  - No price in the file was updated after kick-off, so there are no in-play prices.
  - A book's two-way price pair with an overround outside 1.00-1.20 is dropped as a data error.
- **Consensus close.**
  - Each book's main line is the one with no-vig probability nearest 0.5.
  - The consensus line is the most common main line.
  - The prices are the average and best over the books quoting that line.
  - The market probability is the mean no-vig probability at that line.
- **Outcomes.** Our 80-minute score where the game is in our table (9,171 matched); otherwise the source's score.
- **Model.** The walk-forward fold predictions of the score model (`../closing.py`, `joined_private.csv`). Each comes
  from games dated before the game, with outcome distributions fitted on earlier years.
- **Periods.**
  - Development: games up to 2022-12-31. For handicap and total that is 2016-2022, 7 of 11 priced seasons (64%). For
    1x2 it is 2008-2022.
  - Test: 2023-01-01 to 2026-12-15.
- **How the test was run.**
  - All debugging ran in a dev-only mode (`MARKET_DEV_ONLY=1`, test rows hidden).
  - Selections were written to `results/market_preregistered.csv` before the single test pass.
  - One change was made after the test pass, and it did not alter any test number: a log-loss interval for the WINNER
    blend and the deployment rule below were added, and `run` was re-executed with the same frozen choices.
  - Because the bootstrap shares one random stream, some development intervals in the final CSVs differ from the
    dev-only run in the third decimal. Example: S1 handicap at EV ≥ 0.08 had a dev lower bound of +0.024 in the
    dev-only run and +0.030 in the final CSV.
- **Bets and intervals.** Flat 1-unit stakes, pushes refunded. 95% intervals come from a game bootstrap with 10,000
  resamples. There were 4,580,760,000 bootstrap draws in all (`results/market_simulation.json`).

| Rows | Dev | Test |
|---|---|---|
| Games with consensus handicap | 6,341 | 3,755 |
| Games with consensus total | 6,078 | 3,790 |
| Games with 1x2 | 13,665 | 4,357 |
| Handicap rows with a model prediction (residual models) | 5,689 | 2,984 |
| Total rows with a model prediction | 5,493 | 3,016 |
| Winner rows (blend) | 6,725 | 3,312 |

## The market itself (`results/market_calibration.csv`)

- At its own consensus line the close is close to a coin flip. Log loss is 0.692-0.693; a coin flip scores 0.6931.
- On the market's no-vig probabilities the close is well calibrated, with one exception: **favourites cover less than
  priced.** The table shows how often the favourite covered (the market implies about 49.9%):

| Competition | Dev | Test |
|---|---|---|
| All | 47.3% | 48.9% |
| Pro D2 | 44.7% | 46.6% |
| Tests | 43.6% | 42.9% |
| NPC | 44.5% | 48.4% |

- The pattern is not stable everywhere. In Super Rugby favourites covered 47.1% on dev and 54.0% on test; in Japan
  League One, 46.6% and 54.4%.
- Totals: overs went 49.4% (dev) and 50.2% (test). There is no stable over/under shading.

## Rules tried and test results (all intervals 95%)

**Pre-registered selections (P1-P8):**

| ID | Rule | Test bets | Hit | Return, avg price | Return, best price |
|---|---|---|---|---|---|
| P1 | NPC home underdog (only dev cell of 92 with lower bound > 0) | 78 | 56.4% | +4.5% [-16.7, +25.5] | +7.3% [-14.6, +27.6] |
| P2 | Line shopping: largest EV ≥ 0.08 vs other books' consensus, handicap | 213 | 27.2% (fair 35.5%) | -19.5% [-37.8, -1.1] (price taken) | — |
| P3 | Residual logistic V2 (C=1), EV ≥ 0.04, handicap | 532 | 50.6% | -6.1% [-14.0, +1.8] | -4.3% [-12.4, +3.7] |
| P4 | Totals: market only (no variant beat the market on dev) | — | — | no bets | — |
| P5 | Japan League One, model side at close, handicap | 243 | 54.3% [48.0, 60.5] | +0.5% [-11.0, +12.1] | +2.1% [-9.4, +13.8] |
| P5 | Japan League One, totals | 240 | 55.4% [49.1, 61.6] | +3.0% [-8.6, +14.7] | +3.9% [-8.0, +15.5] |
| P6 | Tests, handicap | 139 | 53.2% | -0.1% [-15.9, +15.8] | +2.0% [-13.5, +17.9] |
| P6 | Tests, totals | 142 | 57.7% [49.5, 65.6] | +7.7% [-7.8, +23.0] | +9.4% [-5.6, +24.7] |
| P7 | Every handicap underdog (secondary) | 3,755 | 51.1% [49.5, 52.7] | -5.2% [-8.2, -2.3] | -3.2% [-6.3, -0.2] |
| P8 | Opening-price rules | none selected (negative on dev) | | | |

On the development years the hints were already present:
- Japan League One: 57.0% (handicap) and 60.9% (totals).
- Tests: 56.7% (handicap) and 55.4% (totals).

Pooled over the four test cells the model's side went 421 of 764 (55.1%). That is suggestive but not significant.

**Residual models** (`results/market_residual_models.csv`). Dev numbers are leave-one-year-out log loss on 2016-2022:

| Family | Market only (V0) | Blend V1 | Residual logistic V2 | V2 plus book dispersion/count | Gradient boosting V3 (monotone) |
|---|---|---|---|---|---|
| Handicap | 0.69219 | 0.69206 | **0.69195** | 0.69226 | 0.69415 |
| Total | **0.69386** | 0.69397 | 0.69393 | 0.69403 | 0.69843 |

- V2's 0.0003 gain on dev handicaps did not survive. On test it was +0.0025 worse than the market, interval
  [-0.0004, +0.0055].
- On totals the frozen V2 scored 0.69270 against the market's 0.69295 on test (information only; it was not deployed).

**Other rules** (all reported in the CSVs; none had a test interval above zero):
- **Market-only biases (B1-B15).** Favourite, underdog, home and away underdog, big underdog, small favourite, home
  side, over, under, high and low totals, and winner favourite/longshot/home. They were tested overall and by
  competition, at the average and best price.
  - Best overall test result: winner favourites ≥ 0.80 at the best price, -0.4% [-2.1, +1.3].
  - Classic favourite-longshot bias: longshots at the best price returned -31.6% on test.
- **Line shopping without information (S0).** Every side at the consensus line: on test handicaps, -6.9% at the average
  price and -4.8% at the best price; on totals, -7.4% and -5.9%. Shopping is worth about 2-2.5 points of return,
  which is not enough on its own.
- **S1 (EV vs consensus, thresholds 0-0.08).**
  - Every threshold lost on test.
  - The bigger the claimed edge, the worse the result: hits fell short of the consensus-fair probability by 2-8 points.
  - Prices that stand out from the other books are mostly stale or wrong, not value.
- **Opening prices (E1, O1, O2).**
  - E1: the slope of the price move on the model's edge is about 0 (dev +0.008, test -0.019). Moves toward the model's
    side: 50.3% on dev, 47.0% on test.
  - O1 at opening prices: handicap -8.1% to -9.6% on test; totals -14% to -21%.
  - O2 shows the closing price is better informed than the opener. The side the price moved toward covered 56.6% on
    test. Following the move at the closing price returned +0.5% [-6.0, +7.0]. The opening price is only "known" with
    hindsight, so the +7.5% at the opener cannot be bet.

## Deployable model (`predict_market.py`, `params/market_params.json`, 2.7 KB, coefficients only)

`predict(game, contracts, as_of=None, market=None, variant="default")`. Each contract's own line from the owner's
request is the market input, and `market` may add prices. It returns:
- `p`: the market-anchored probability.
- `p_push`: from the score model's distribution.
- `market_p`: the line's de-margined probability.
- `p_model`: the score model's own decided probability, for reference.
- `basis`: what was done.

How each family is handled:
- **HANDICAP and TOTAL: p = market_p.**
  - The deployment rule, stated after the test: a fitted family is the default only if its test log loss is no worse
    than the market's.
  - The dev-fitted handicap coefficients stay in `research_failed_test` and are opt-in with `variant="research"`.
- **WINNER:** the dev-fitted blend, when prices are given. With no prices it uses the score model and says so.

`tests/test_market.py` checks four things: params are small and price-free, the owner example, complements summing to
1 (with and without prices, and the research variant), and leakage (as_of replays use only earlier results and match
the base model). All 4 pass.

## Proposed next step (not built)

Forward-track the Japan League One and Tests cells from 16 Dec 2026 at the best available price, with nothing refitted.
A true edge of +3% at prices near 1.9 needs about 3,800 bets for its interval to clear zero. At about 200 such games a
year, that is a long wait. No current evidence says to stake on them.

## Files

- `market.py`: `build` and `run`; `MARKET_DEV_ONLY=1` hides the test years.
- `predict_market.py`, `params/market_params.json`.
- `tests/test_market.py`.
- `results/`, all aggregates:
  - `market_preregistered.csv`, `market_rules_tried.csv`
  - `market_calibration.csv`, `market_coverage.csv`
  - `market_bias_rules.csv`, `market_line_shopping.csv`
  - `market_residual_models.csv`, `market_winner_blend.csv`
  - `market_opening_moves.csv`, `market_opening_rules.csv`
  - `market_hints.csv`, `market_simulation.json`
- Private, in `~/sports_private_data/model_boost_2026_12_17/rugby_union/market/`:
  - `games_market.pkl`, `book_rows.pkl`, `history.pkl`, `shopping_rows.pkl`, `residual_test_bets.pkl`
  - `preregistered_before_test.csv`, `dev_only_results/`
- No per-game price table is in the repository.
- The edge/ round for this sport had not written `edge/REPORT_EDGE.md` when this ran, so none of its features were
  reused.
