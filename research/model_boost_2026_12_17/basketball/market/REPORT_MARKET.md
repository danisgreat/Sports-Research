# Basketball market-anchored models · 18 December 2026

**Research only.** On 18 December 2026 the owner allowed bookmaker lines and prices to be used as model inputs and priors ("Sure"). Every model here starts from the market's own probability and models only where the market tends to be wrong.

## Verdict

**One frozen rule beat the book on the untouched test years, and only against the opening line: NBA opening totals, using a model that predicts how far the total will move.** Nothing beats the closing line.

- **The rule.** Predict the move from opening total to closing total using the score model's view of the opener plus schedule context. Bet the opener in the predicted direction when the predicted move is at least 1.5 points.
- **Test results, 1 Jan 2023 to 15 Dec 2026, touched once.**
  - 527 bets, 320 won: 60.7% (Wilson 95%: 56.5% to 64.8%).
  - Return at the opening prices: **+15.3% a bet. The game-bootstrap 95% interval, from 1,000,000 resamples, is +7.3% to +23.1%.**
  - The closing total moved toward the bet 75% of the time, by +3.4 points on average.
  - Under the hypothesis that the opener is right (1,000,000 simulated seasons), no simulation did as well: p < 1e-6. That stays significant after allowing for the 21 rules evaluated on the test years.
- **Why this is a lead and not money in the bank.**
  - Openers carry low limits.
  - The test opener is ESPN's record of each book's first line, and its exact posting time is unknown.
  - The score model uses results up to the day before the game. Some openers are posted before the previous night's games finish, so the model may have known things the opener did not. The rule still won +17.8% (+8.4% to +27.1%) on games where neither team had played the night before, which argues against this explanation without ruling it out.
  - The edge was weaker in 2025-26: +6.7% (−7.9% to +21.2%) on 170 bets.
- **At the closing line the market already holds what the score model knows.**
  - Fitted on 2013–2022, the weight on the score model at the close is about 0 in the NBA (−0.01 for handicaps, −0.03 for totals).
  - On the test years every closing-line model matched or lost to the market's log loss. NBA handicaps: 0.6927 model against 0.6926 market. NBA totals: 0.6929 against 0.6929.
- **The pre-registered NCAA totals hypothesis failed.** The frozen rules, tested at DraftKings' real prices on 6,683 games from 2025-26 and 2026-27:
  - closing total: −2.0% (−9.0% to +5.1%)
  - opening total: +4.3% (−0.7% to +9.3%), 1,403 bets, 54.7%
  - opener move model: +7.3% (−3.7% to +18.1%)

  No interval is above 0. The opening-total rule made +9.0% in 2025-26 and −4.4% so far in 2026-27.
- **NBA handicaps, NCAA handicaps and the literature bias rules show no edge** on the test years:
  - home underdogs
  - always under
  - fade the back-to-back team
  - early-season line-move fade
  - moneyline favourite-longshot rules

  All of these returned between −26% and +4%, and none has an interval above 0.

## Data (raw lines private; [results/market_data_coverage.csv](results/market_data_coverage.csv))

| Period | Source | Lines | Games |
| --- | --- | --- | ---: |
| Development, 2013 – 31 Dec 2022 | sportsbookreviewsonline archive (`Open` and `Close` columns) | NBA open and close; NCAA D-I men open and close to April 2021. No spread or total prices, so −110 is assumed | NBA 12,920; NCAA 37,462 (about 30,000 with openers) |
| Development | GitHub mirror kyleskom `OddsData.sqlite` (labelled workaround) | NBA close, Oct–Dec 2022 | 544 |
| Test, 2023 – 15 Dec 2026 | ESPN core odds (fetched by the edge round; median line across books, median price) | NBA open and close with prices | 5,120 (about 4,340 with openers, from 2023-24) |
| Test | ESPN pickcenter (DraftKings) | NBA, WNBA and NCAA open and close **with prices** | NBA 1,454; WNBA 351; NCAA **6,698** (every game from 24 Nov 2025; 5,653 newly fetched by `fetch_ncaa.py`) |
| Test | kyleskom mirror | NBA close, no prices | 3,902 |

**Source precedence on the test years:** ESPN pickcenter, then core odds, then SBR, then the mirror.

**Source checks (no results used):**
- Openers more than 12 points from the close on a spread, or more than 20 on a total, were dropped.
- Spreads that contradict their own moneylines were also dropped (`closing.clean`).

**Not covered:**
- NCAA lines for 2021-22 to 2024-25: there is no source.
- NBL Australia: aussportsbetting serves a Cloudflare challenge and was not used, and ESPN carries no NBL odds.
- WNBA before 2026: there are no development years, so WNBA is descriptive only.

**Model forecasts.** These are the walk-forward fold predictions from `validate.py fit ext`. Each game uses only earlier games, with the residual shape taken from the six earlier years. The edge round's lagged player-availability correction (`edge/games_variants.parquet`, snapshotted once) enters as the feature `av`.

## Models and rules (development only; [market_dev_models.csv](results/market_dev_models.csv))

All probabilities are relative to the line: P(home covers) or P(over), with pushes removed. The model form is:

logit p = logit(p_market) + f(x)

On development lines priced at −110, p_market is 0.5. Each variant was fitted walk-forward inside development (2016–2022 predicted year by year from earlier years):

1. **lp**: the score model's own probability at the line.
2. **line**: lp plus line size, home-favourite and 10-point-spread terms.
3. **ctx**: line plus early season, playoff, neutral site, back-to-backs, rest difference, pace and availability.
4. **ctx_move**: ctx plus the open-to-close move (closing models only).
5. A monotone gradient-boosting version of ctx.

The regularisation strength C was varied in {0.01, 0.1, 1}. Each of these was fitted at the close and at the open, for handicaps and totals, in the NBA and NCAA.

**Opener move model:** a ridge regression of (close − open) on the score model's view of the opener and the schedule context. The bet threshold was chosen from {0.5, 1, 1.5, 2} points.

**Bet rule:** bet the side whose expected return is at least τ × 1.909 − 1, with τ in {0.5238, 0.53, 0.54, 0.55, 0.56}. τ was chosen on development returns, requiring at least 150 bets.

**Bias rules** were pre-registered with fixed definitions and never tuned.

**Selection count.** 160 models and rules were evaluated on development prices. The test evaluated 9 frozen rules plus the 12 bias rules: 21 in all. Everything was frozen in [market_frozen.json](results/market_frozen.json) (sha256 `5dde4466…`) before the test was run.

Development highlights (inner walk-forward, −110):

| Market | Log-loss gain vs market (×1000) | Frozen rule | Development return |
| --- | ---: | --- | --- |
| NBA handicap, close | −0.47 (best) | none: no τ had ≥150 bets with a gain | |
| NBA total, close | −0.04 | none | |
| NBA total, open | +0.89 | lp, τ 0.53 | +9.9% (523 bets) |
| NBA total, open move | R² 0.10 | ≥1.5 points | +16.5% (305 bets) |
| NCAA total, close | +0.84 | ctx, τ 0.55 | +4.2% (1,895 bets; interval −0.2% to +8.4%) |
| NCAA total, open | +4.13 | ctx, τ 0.56 | +10.7% (3,831 bets) |

## Test years, touched once ([market_test.csv](results/market_test.csv); intervals: game bootstrap, 1,000,000 resamples)

| Frozen rule | Bets | Hit (Wilson 95%) | Return | 95% interval | CLV: toward / mean points |
| --- | ---: | --- | ---: | --- | --- |
| **NBA total, opener move ≥1.5 points** | 527 | 60.7% (56.5–64.8) | **+15.3%** | **+7.3% to +23.1%** | 75% / +3.38 |
| NBA total, open, lp τ 0.53 | 808 | 55.6% (52.1–59.0) | +5.7% | −0.8% to +12.2% | 69% / +2.64 |
| NBA handicap, open, ctx τ 0.54 | 352 | 53.7% (48.5–58.8) | +2.7% | −7.3% to +12.6% | 57% / +1.18 |
| NBA handicap, opener move ≥1 point | 226 | 54.4% | +3.6% | −8.9% to +16.0% | 61% / +1.83 |
| NCAA total, close, ctx τ 0.55 (pre-registered) | 702 | 51.4% | −2.0% | −9.0% to +5.1% | |
| NCAA total, open, ctx τ 0.56 (pre-registered) | 1,403 | 54.7% (52.1–57.3) | +4.3% | −0.7% to +9.3% | 63% / +1.31 |
| NCAA total, opener move ≥2 points (pre-registered) | 289 | 56.4% | +7.3% | −3.7% to +18.1% | 69% / +1.97 |
| NCAA handicap, open, line τ 0.54 | 110 | 53.6% | +1.9% | −15.5% to +19.4% | |
| NCAA handicap, opener move ≥0.5 points | 248 | 53.2% | +1.5% | −10.2% to +13.3% | |

- Of the NBA move-rule bets, 89% were at real opening prices. On those alone the return was +13.5% (+5.0% to +21.9%).
- **Splits for the NBA move rule** ([market_test_robustness.csv](results/market_test_robustness.csv); computed after the test and not used to choose anything):

  | Split | Return (95% interval) |
  | --- | --- |
  | Core odds | +16.1% |
  | DraftKings | +13.4% (−0.6% to +27.4%) |
  | Unders | +27.9% |
  | Overs | +9.5% (−0.2% to +19.1%) |
  | 2023-24 | +22% |
  | 2024-25 | +17% |
  | 2025-26 | +7% |

- **Log loss and Brier at the close against the market's de-margined probability, test years:** the model was equal or worse in every market.
  - NCAA totals: 0.6940 model against 0.6930 market.
  - At the open, the NBA-totals model beat the opener: 0.6910 against 0.6929.
- **Calibration:** [market_test_calibration.csv](results/market_test_calibration.csv).
- **Bias rules:** [market_test_bias_rules.csv](results/market_test_bias_rules.csv).
- **WNBA 2026 (descriptive only):** 351 games. The market's log loss was 0.6931 (spread) and 0.6925 (total). The score model alone scored 0.708 (spread) and 0.800 (total).

## Monte Carlo

- 78,000,000 game-bootstrap resamples, 1,000,000 for every reported interval.
- 164.7 billion simulated bet outcomes under the hypothesis that the market is right.
- Details are in [results/market_simulation.json](results/market_simulation.json).

## Using it

`predict_market.py` reads `params_market.json` (8 KB, fitted on games up to 2022), and needs `../predict.py` and its params.

```python
from predict_market import predict
rows = predict(game, contracts)                                    # request's line, standard -110 assumed
rows = predict(game, contracts, market={"prices": {("TOTAL", "OVER"): 1.87, ("TOTAL", "UNDER"): 1.95}})
rows = predict(game, contracts, market={"line_is": "open"})        # adds move_pred / move_bet (NBA totals passed the test)
```

**What each row returns:** `p`, `p_push`, `p_decided`, `market_p` (0.5 at −110 unless prices are given), `score_p` and `basis`.

**How the competition affects `p`:**
- **NBA:** at the line, `p` stays within about 0.01 of `market_p`.
- **NCAA totals:** the model keeps a small weight on the score model.
- **Other competitions:** `p` equals `market_p`, and the basis says so.

**Moneyline (WINNER) rows** return the score model's `p`.

**Owner example (Spurs −2.5, total 217.5, no prices):**

| Row | p | score model alone |
| --- | ---: | ---: |
| Spurs −2.5 | 0.505 | 0.577 |
| Over 217.5 | 0.496 | 0.634 |

**Opener mode.** With `line_is="open"`, the predicted total move is +1.40 points toward the over, which is under the 1.5-point threshold, so the rule places no bet.

**Live inputs.** When the predictor runs live, player availability is set to 0 and early-season status comes from the stored state.

**Tests:** `python -m pytest research/model_boost_2026_12_17/basketball/market/tests -q` (6 pass). They cover:
- the owner example
- sides summing to 1
- an integer line with prices
- unknown-competition fallback
- leakage (results on or after `as_of` scrambled; the prediction does not move)
- parameter size
- opener-mode consistency

**Rebuild:**
1. `python fetch_ncaa.py` (about 1 request/second)
2. `python market.py build`
3. `python market.py dev`
4. `python market.py test` (run once only)
5. `python market.py export`

## Limits

- **Development prices are assumed −110** at both open and close, because SBR has no spread or total prices. Test prices are real for 89–100% of bets.
- **Openers differ between periods.** The development opener is SBR's archive opener. The test opener is the median of each book's first line (core odds) or DraftKings' opener. Neither has a posting time.
- **NCAA test years cover only 2025-26 and 2026-27.**
- **The owner's own requests arrive near game time**, so their lines are close to the close. There the market-residual model adds nothing, and its probabilities are about the market's.
