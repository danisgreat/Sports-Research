# Baseball (MLB) market-anchored models · 18 December 2026

## Verdict

**One frozen rule clears the bar, but only narrowly, and it does not survive a correction for testing three rules.** Treat it as the strongest lead so far, not as a proven way to beat the book.

The rule is **F3: MLB totals bet at the OPENING price, using an opening-line model that predicts where the total will close.** Bet when the expected return at the opener, judged by the predicted closing probability, is at least 2%.

On the untouched test years (2023-01-01 to 2026-12-15):
- **682 bets, 55.1% won** (Wilson 95%: 51.2-58.9%). Break-even at the prices taken was 51.1%.
- **Return +7.7% per bet** (1,000,000-resample game bootstrap, 95% interval **+0.5% to +14.9%**).
- The total moved toward the bet in **81%** of the games where it moved.

Three things weaken it:
1. **Multiple comparisons.** Three rules were frozen. With a Bonferroni 98.33% interval, F3's return interval is −1.1% to +16.5%, which includes 0.
2. **Most of the gain is in the 2023-Aug 2025 mirror data.** That data is a DraftKings scrape: +11.3% (+2.4 to +20.0) on 441 bets. On the most recent, cleanest source (ESPN, Aug 2025-2026) the return is **+1.3% (−11.1 to +13.6) on 241 bets**, and 2026 alone is −4.7%.
3. **The same bets taken at the closing price return +0.1%.** All of the profit is the move from open to close. It only exists for someone who can bet the opener at size, and the archives do not record when each "opening" price was posted or how much it would take.

The other two frozen rules used the market-residual model at the opener. Both are positive on the test years, but their intervals include 0:
- **F1:** +2.8%, interval −1.0 to +6.6, on 2,320 bets.
- **F2:** +4.0%, interval −3.9 to +11.9, on 540 bets.

At the CLOSING price nothing works:
- No market-anchored model beats the closing market on log loss, for totals, moneyline or run line.
- No closing-price rule has a test interval above 0.
- None of the 12 pre-registered bias rules beats the book (favourite-longshot, home underdogs, unders, early season, wind, Coors Field, run-line sides). Each returns about the bookmaker's margin, −3% to −7%.

**The MLB closing market shows no favourite-longshot bias.** The fitted slope on the market's log-odds is 1.017 (±0.038) on development years, so the close is calibrated.

**New positive finding (forecasting, not betting): at the opener, the market-anchored totals model beats the market as a forecaster on the test years.**

| Totals, test years 2023-2026 (9,219 games) | Log loss |
|---|---:|
| Market-residual model at the opener | 0.69140 |
| Opening market | 0.69273 |

The difference interval is −0.0025 to −0.0001, entirely below 0. The score-only model's information is not yet in the opening total (encompassing coefficient 0.35, z = 4.3), but it is largely priced in by the close (0.15, z = 1.7).

## What was built

Everything starts from the market's own de-margined probability. Data are the MLB opening and closing prices already stored privately by the closing-line and edge rounds:
- sportsbookreviewsonline archive, 2010-2021;
- labelled GitHub mirror of a sportsbookreview.com scrape, 2022 to 16 Aug 2025;
- ESPN core odds, 17 Aug 2025 to 2026.

The same in-play and typo guards as `../edge/edge.py` were applied. 39,966 games were joined. The run line is close only, from the closing round.

Model inputs are known before the game:
- the 17 December model and the edge round's v2 multipliers (walk-forward);
- confirmed starters (actual starters stand in for announced probables);
- temperature (the day-before forecast in the test years);
- roof and night;
- home-plate umpire (shrunk, earlier games only);
- bullpen fatigue (relief outs in the previous 3 days);
- lineups (close only);
- April flag;
- park (shrunk one-hot);
- line level;
- open-to-close movement (close only).

| Specification | Form |
|---|---|
| market | p = de-margined market probability (baseline) |
| recal | logit p = a + b·logit(market): favourite-longshot bias / totals shading |
| blend | logit p = a + b·logit(market) + c·(logit(model) − logit(market)) |
| blend_x | blend + pre-game features (L2-shrunk) |
| blend_x_park | blend_x + 30 park effects (strongly shrunk; totals only) |
| resid_x | logit p = logit(market) [offset] + c·gap + pre-game features: the market-residual model |
| opener_move | ridge on logit(close) − logit(open): predicted close from the opener + model + features; bet the opener when predicted-close EV ≥ threshold |

At the opener, the model probability is v2 "open_safe": day-before forecast temperature, roof, night, umpire and bullpen, with no wind and no lineups. The forecast archive starts in 2022, so in development years 2016-2021 the first-pitch temperature stands in for the forecast. This is a small information advantage in development only. The test years use the real day-before forecast.

For totals, the closing market is re-expressed at the opening line: the closing no-vig P(over) is shifted by the model's probability mass between the two lines. This is used only as the opener model's training target and for CLV.

## Protocol

- **Development:** games up to 31 Dec 2022. The first season with every input is 2014. Fitting starts in 2014, and seasons 2016-2022 are scored walk-forward (fit on 2014..Y−1, score Y).
- **Test:** 2023-01-01 to 2026-12-15, touched once. Models were fitted on 2014-2022 only. The rules and the probability model per family were frozen in `market_run.py` (FROZEN_RULES, FROZEN_MODEL) before the test ran.
- **Freeze criterion (declared before the test):** the development return interval is above 0 with at least 500 bets. Four cells met it. The blend_x cell was dropped in favour of resid_x because it is the same family with a better development log loss.
- **Tried in development:** 27 model specifications, 88 bet cells (specification × family × open/close × EV ≥ 0/2/4/6%), 8 opener-model cells and 12 bias hypotheses, for 135 cells in total. Three rules were frozen.
- **Prices:** returns are flat 1-unit stakes at the price actually quoted (opening or closing), so the margin is included. Pushes are refunded.
- **Intervals:** every return and log-loss interval is a game-level Poisson bootstrap with **1,000,000 resamples** (exact over the distinct per-game values). That makes **249 intervals, about 1.0 × 10^12 resampled game draws** (`results/simulation_market.json`). Hit rates use Wilson 95% intervals.

## Development results (walk-forward 2016-2022)

Log loss against the market (`results/market_dev_scores.csv`):

| Family / price | Market | Best spec | Best log loss | 95% interval of difference |
|---|---:|---|---:|---|
| Moneyline open | 0.67178 | blend | 0.67169 | −0.00028 to +0.00009 |
| Moneyline close | 0.67019 | market | — | every spec worse |
| Totals open | 0.69235 | resid_x | 0.69153 | −0.00194 to +0.00030 |
| Totals close | 0.69241 | blend | 0.69230 | −0.00050 to +0.00030 |
| Run line close | 0.67703 | market | — | every spec worse |

The betting cells with a development return interval above 0 were all totals at the OPENER:

| Rule | Bets | Hit | Return (95%) | CLV toward |
|---|---:|---:|---|---:|
| resid_x EV ≥ 2% (F1) | 4,909 | 53.7% | +2.7% (+0.1 to +5.3) | 67% |
| resid_x EV ≥ 6% (F2) | 1,501 | 54.9% | +5.2% (+0.4 to +10.0) | 73% |
| blend_x EV ≥ 6% | 1,708 | 54.5% | +4.9% (+0.4 to +9.4) | 74% |
| opener_move EV ≥ 2% (F3) | 821 | 56.0% | +8.6% (+2.1 to +15.1) | 82% |

Every moneyline, run-line and closing-total cell had an interval including or below 0 (`results/market_dev_rules.csv`).

The opener model explains 11% of the variance of the totals open-to-close move in training. Its out-of-sample correlation with the actual move is 0.31; for moneylines it is 0.25.

What the fitted coefficients say (`results/market_dev_coefficients.csv`, development fit):

**Totals at the opener (resid_x), beyond the market:**
- temperature +0.071 per 10°F (z 4.5);
- April +0.096 (z 2.2);
- the higher the posted total, the more it goes under: −0.046 per run (z −3.1);
- the model gap +0.20.

**Totals at the close (resid_x):** temperature is still +0.044 (z 2.7) and the line level −0.050 (z −3.4). However, these do not turn into closing-price profits after the margin.

**Moneylines:**
- recal slope 1.025 (open) and 1.017 (close): no favourite-longshot bias;
- blend weight on the model 0.24 at the open (z 2.1) and −0.01 at the close.

## Test years 2023-01-01 .. 2026-12-15 (frozen, touched once)

| Rule | Bets | Hit (Wilson 95%) | Break-even | Return (95%, 10^6 resamples) | Bonferroni 98.33% | CLV toward | Same bets at the close |
|---|---:|---|---:|---|---|---:|---:|
| F1 resid_x EV ≥ 2% at the opener | 2,320 | 53.9% (51.9-56.0) | 52.5% | +2.8% (−1.0 to +6.6) | −1.9 to +7.4 | 71% | −3.0% |
| F2 resid_x EV ≥ 6% at the opener | 540 | 54.4% (50.0-58.6) | 52.4% | +4.0% (−3.9 to +11.9) | −5.7 to +13.6 | 74% | −5.9% |
| **F3 opener model EV ≥ 2%** | **682** | **55.1% (51.2-58.9)** | **51.1%** | **+7.7% (+0.5 to +14.9)** | −1.1 to +16.5 | **81%** | +0.1% |

F3 by source and season (`results/market_test_by_season.csv`, `market_frozen_detail.csv`):

| Source / season | Bets | Return (95%) |
|---|---:|---|
| Mirror 2023 | 168 | +11.5% (−2.7 to +25.5) |
| Mirror 2024 | 129 | +13.9% (−2.5 to +30.2) |
| Mirror 2025 | 144 | +8.5% (−7.1 to +24.0) |
| ESPN 2025 | 98 | +10.0% (−10.4 to +30.2) |
| ESPN 2026 | 143 | −4.7% (−20.2 to +10.9) |

By side, F3's unders returned +9.9% (+1.4 to +18.4) on 474 bets and its overs +2.8% (−10.5 to +16.1) on 208 bets.

Test log loss (`results/market_test_scores.csv`):

| Family / price | Market | Frozen model | Frozen model log loss | 95% interval of difference |
|---|---:|---|---:|---|
| Moneyline open | 0.67851 | blend | 0.67828 | −0.00059 to +0.00012 |
| Moneyline close | 0.67743 | market | 0.67743 | — |
| **Totals open** | 0.69273 | resid_x | **0.69140** | **−0.00254 to −0.00012** |
| Totals close | 0.69247 | blend | 0.69227 | −0.00066 to +0.00027 |
| Run line close | 0.67482 | market | 0.67482 | — |

Encompassing on the test years is description only: outcome ~ logit(market) + b·(logit(model) − logit(market)) (`results/market_test_encompassing.csv`).

| Family / price | b | z |
|---|---:|---:|
| Totals open | 0.35 | 4.3 |
| Moneyline open | 0.38 | 2.5 |
| Moneyline close | 0.28 | 1.8 |
| Totals close | 0.15 | 1.7 |
| Run line close | 0.05 | 0.4 |

All 88 development cells re-scored on the test years are in `results/market_test_all_cells.csv`. This is for transparency only and selects nothing. Some resid_x and blend_x cells at the opener are positive, for example blend_x EV ≥ 4% at +6.3% (+0.9 to +11.7). They are not counted, because they were not frozen.

## Pre-registered bias hypotheses (no fitting; `results/market_dev_bias.csv`, `market_test_bias.csv`)

| Hypothesis | Development return (95%) | Test return (95%) |
|---|---|---|
| H1 every moneyline favourite at the close | −2.2% (−3.3 to −1.0) | −5.6% (−7.3 to −3.9) |
| H2 every longshot (+150 or longer) at the close | −3.3% (−6.6 to −0.1) | −4.0% (−9.7 to +1.6) |
| H3 heavy favourites (−200 or shorter) | −0.1% (−2.4 to +2.2) | −4.9% (−8.3 to −1.5) |
| H4 home underdogs | −2.9% (−5.4 to −0.3) | −3.8% (−7.4 to −0.2) |
| H5 every under at the close | −3.2% (−4.5 to −1.9) | −3.9% (−5.8 to −2.1) |
| H6 unders on totals ≥ 10 | −2.1% (−6.1 to +1.8) | −0.2% (−7.0 to +6.7) |
| H7 March-April unders at the opener | −3.1% (−6.5 to +0.2) | −3.6% (−7.9 to +0.8) |
| H8 wind out ≥ 10 mph: overs | −5.3% (−9.9 to −0.6) | −3.1% (−10.9 to +4.7) |
| H9 wind in ≥ 10 mph: unders | −6.2% (−13.9 to +1.5) | +0.5% (−14.5 to +15.4) |
| H10 Coors Field overs | −7.9% (−15.0 to −0.7) | −6.3% (−17.0 to +4.5) |
| H11 home −1.5 run line | −4.2% (−6.1 to −2.2) | −7.0% (−10.1 to −3.9) |
| H12 road +1.5 run line | −3.2% (−4.7 to −1.8) | −2.8% (−5.1 to −0.5) |

None is positive in development, so none was eligible to freeze. The MLB market prices wind, Coors, favourites and longshots.

## Comparison with the edge round (same games, same prices)

| Rule | Bets | Return (95%) |
|---|---:|---|
| Edge R1 (score model + forecast weather, no market input, totals at the opener, EV ≥ 6%) | 3,506 | +1.8% (−1.3 to +4.9) |
| Market-anchored F1 | 2,320 | +2.8% (−1.0 to +6.6) |
| Market-anchored F3 | 682 | +7.7% (+0.5 to +14.9) |

Using the opener as an input sharpens the edge round's lead. It is the same signal: the model sees where the total will move.

## Deployable model: `predict_market.py`

```
predict(game: dict, contracts: list[dict], as_of=None, market: dict | None = None) -> list[dict]
```

Each contract row's own `line` is the market input. `market` may give `when` ("close" is the default; "open" for an early line) and `prices` (e.g. `{"TOTAL|OVER": -105, "TOTAL|UNDER": -115, "WINNER|HOME": -150, ...}`), or a row may carry its own `price`. The function returns:
- `p`: pushes separated, so the two sides plus `p_push` sum to 1;
- `p_push`;
- `market_p`: 0.5 at an assumed standard −110 two-way line unless prices are given, with `market_p_assumed`;
- `p_model`: the v2 score model;
- `ev` at the given or assumed price;
- `basis`.

For an MLB total at the opener it also returns `p_close_hat` and `f3_signal` (rule F3).

| Request | Model used |
|---|---|
| MLB totals, close | blend |
| MLB totals, open | resid_x |
| MLB moneyline with prices | blend at the open; the market itself at the close |
| MLB run line with prices | the market itself |
| Moneyline or run line without prices | the v2 model's own probability. A line alone does not fix the market probability for these markets; `basis` says so. |
| Non-MLB | model-only |

`params_market.json` (6 KB) holds both fits:
- the frozen development fit (2014-2022), which the test used;
- the same specification refitted on 2014-2026 for deployment (`FIT = "deploy_2014_2026"`).

`tests/test_market.py` passes (5 tests):
- the owner example at close and open;
- sides sum to 1 with pushes;
- price anchoring;
- non-MLB is model-only;
- params size and no prices;
- the leakage check.

The deployed formula reproduces `market.py`'s fitted predictions to 1e−16.

## Limits

- **Opener timing and limits.** No archive documents when its "opening" price was posted or what it would accept. The mirror's opener is one book (DraftKings in 99.6% of games), and F3's profit there may reflect early, low-limit numbers. On the ESPN period F3 is about break-even.
- **Pre-game timing.** Actual starters stand in for announced probables. HP umpires and retractable-roof status may not be known when the line opens; umpire and roof carry real weight in the opener model (umpire coefficient 0.28-0.30). Development temperatures for 2016-2021 are first-pitch readings, not forecasts.
- **Size.** 682 test bets at +7.7% gives a standard error of about 3.7%. A forward paper test of F3 alone at the actual opener, logging the price and its time, needs several MLB seasons to separate a +3-5% edge from zero.
- **Coverage.** Moneyline and run-line opening prices exist only for moneylines. No run-line opener was stored, and no KBO, NPB or CPBL prices exist. Everything here is MLB only.

## Files

| File | Contents |
|---|---|
| `market.py` | Build (`python3 market.py build`), families, specifications, logistic/ridge fits, the 1,000,000-resample Poisson bootstrap and bet rules |
| `market_run.py` | `dev`, `test`, `detail`, `export`; FROZEN_RULES / FROZEN_MODEL |
| `predict_market.py`, `params_market.json`, `tests/test_market.py` | Deployable model and tests |
| `results/market_*.csv`, `results/simulation_market.json` | Aggregates only; no per-game prices |

Private files (`~/sports_private_data/model_boost_2026_12_17/baseball/market/`):
- `table.parquet`: per-game prices and probabilities;
- `dev_oos.pkl`;
- `test_bets_F*.parquet`;
- `dev.log`, `test.log`.

Run with OMP_NUM_THREADS=1 and one process. Nothing new was downloaded.
