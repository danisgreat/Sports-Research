# Tennis: market-anchored model (18 December 2026)

## Verdict first

- **Nothing beats the book.** The rule frozen on the development years (back the side where the market-anchored
  probability gives at least 2% expected value at the closing price) made **+3.7%** on the 2023-2026 test years, with
  a game-bootstrap 95% interval of **−5.3% to +12.7%**. That is 591 bets at the Pinnacle close (OddsPortal average close
  in 2026, when Pinnacle is missing). The interval includes zero, so by the protocol this is not a win.
- **The market-anchored probability scores almost the same as the closing price.** On 18,204 test matches:
  - log loss 0.58655 against the market's 0.58674 (−0.00019, interval −0.00053 to +0.00014);
  - Brier 0.20189 against 0.20196.
  The improvement is in the right direction in 3 of 4 test years, but it is not significant.
- **One real finding about the residual.** The v2 schedule/fatigue/form score (built in `../edge`, with weights fixed
  on 2016-2022) still predicts the result after the closing price is known:
  - development 2016-2022: weight 0.265 (s.e. 0.058);
  - test 2023-2026: **0.267 (s.e. 0.088, z = 3.0, p ≈ 0.003)**.
  The model's own player-strength view adds nothing once the close is known: test weight 0.03 ± 0.06. Most of the
  signal is the lay-off term: players back from more than 45 days off do worse than the price says (−0.24 logit,
  z = −2.3). The effect is real but small, worth about 0.0002 of log loss. That is too small to beat a 3% margin.
- **Favourite-longshot bias.** The raw prices carry the classic bias: the margin sits on the longshot. Backing
  longshots of 10% or less loses 32-35%, while backing their favourites loses 0.1-0.3%. Once the prices are
  de-margined with the power method, though, the probabilities are calibrated:
  - the FLB slope is 1.006 (s.e. 0.014) in development and 0.991 (s.e. 0.019) in test;
  - no tier or surface has a bias that pays after margin in both periods.
  The one pattern that held in both periods is ATP Masters 1000/Finals, where the slope is 0.90 and 0.91: prices
  there are slightly too extreme. It was not a frozen rule, so treat it as a hypothesis only.
- **Games handicap and total games, the owner's markets, could not be price-tested.** No historical archive of
  games lines exists. `predict_market.py` therefore treats the request line as the market's 50% point and shifts
  it by the model-minus-market view, using the weights learned on the match-winner market. That carry-over is an
  assumption, not a tested result.
  - With a standard −110 line the shift is usually 1-2 percentage points. So p rarely clears the 52.38% break-even.
  - On the owner's logged lines, which are the final exam and were never tuned on, its side hit 61 of 92
    (66.3%, Wilson 56.2-75.1%; 48 games, assumed price 1.91).
  - Only 7 of those 92 sides had p above 0.53. The model itself says almost none of them were bets at −110.
- **Source caveat for the coordinator.** The only price data are tennis-data.co.uk workbooks, read from two labelled
  third-party GitHub copies (already downloaded by `../closing.py`; no new download here). tennis-data.co.uk itself
  answers us with a Cloudflare block. MARKET_SPEC says never to use a mirrored copy of a site that blocks us, while
  this agent's prompt said to reuse these files. The edge agent raised the same question. **Please decide whether this
  source is acceptable.** If it is not, every number in this report falls away; the deployable games-line shift and
  its weights k1/k2 do too.

## Data

- **Matches.** 49,542 completed ATP/WTA tour-level matches, 2016-01 to 2026-08-29: the same set as the
  closing-line test in `../REPORT.md`. Retirements and walkovers are left out: the model covers completed matches,
  and books settle retirements differently.
  - development 2016-2022: 31,338 matches;
  - test 2023-2026: 18,204 matches. The data end on 29 Aug 2026 for ATP and 27 Jun 2026 for WTA.
- **Prices.** Closing match odds, described by the workbooks as "most recent before play starts":
  - Pinnacle where present (45,995 matches);
  - otherwise the OddsPortal average (3,547 matches, almost all in 2026).
  - The mean margin is 2.6% in development and 3.4% in test.
  - Bet365 and the best price across books are used only as sensitivity checks.
- **Model inputs.**
  - p_model: the boosted model's walk-forward P(match win) (`full_ixcal`; each year from that year's fold).
  - The 14 v2 schedule/form features (`../edge/features_edge.parquet`), pre-game by construction.
  - s_v2: their frozen handicap-weighted sum (`../edge/params_v2.json` `beta_m`).
- **Orientation.** Each match is oriented on a fixed coin (row_id parity), so every input is antisymmetric and no
  model has an intercept.
- **What is stored where.** Per-match prices stay private (`~/sports_private_data/.../tennis/market/frame.parquet`).
  Only aggregates and fitted parameters are here.

## Protocol and everything tried (36 choices)

- **Development years: 2016-2022.** Every model was predicted walk-forward for 2018-2022, each year from fits on
  2016 to the year before.
- **Selection rules,** fixed in `market.py` before the run:
  - probability model: the lowest pooled 2018-2022 log loss;
  - bet rule: the highest pooled 2018-2022 return among rules with at least 300 bets.
- **Test years: 2023-2026,** run once with the frozen choices in `results/market_frozen.json`.

1. **De-margin method (4).** Proportional, additive, power and Shin, scored by 2016-2022 log loss:
   0.58554, 0.58520, **0.58510** and 0.58519. Power was chosen.
2. **Probability models (7),** with walk-forward 2018-2022 log loss minus the market's, in 1e-4 units
   (`results/market_dev_models.csv`):

   | model | inputs | Δ log loss 2018-22 | by year 2018/19/20/21/22 |
   |---|---|---|---|
   | flb | a·logit q | +0.55 | +1.8 / +0.6 / 0.0 / +0.1 / −0.1 |
   | flb_ts | slopes by tier (8) and surface | +3.94 | |
   | blend | a·logit q + b·logit p_model | +0.97 | |
   | **blend_v2 (chosen)** | blend + c·s_v2 | **−1.45** | −1.5 / −5.5 / −10.6 / −2.2 / +7.7 |
   | blend_x | blend + 14 v2 features (ridge) | +0.82 | |
   | full | flb_ts + p_model + 14 features | +5.20 | |
   | gbm | gradient boosting, symmetrised | +18.5 | |

   Only blend_v2 beat the market in development. The free 14-feature fits overfit.

3. **Bet rules (25),** all at the Pinnacle-else-average close (`results/market_dev_rules.csv`):
   - **Value rules (21).** Back the side whose p × price − 1 exceeds 0, 0.02 or 0.05, for each of the 7 models.
   - **Pre-registered bias rules (4):**
     - back every favourite at q ≥ 0.80: −0.2%;
     - back Slam favourites at q ≥ 0.65: +0.3%;
     - back the fresher player when |s_v2| ≥ 0.10 or ≥ 0.20: −3.0% and −4.2%.
   - **Chosen: `value:blend_v2:0.02`.** In development it made 2,284 bets at +2.5% (−2.7% to +7.5%), positive in
     3 of 5 years. 2022 was −12.8%.
   - The only other rules above zero were blend_v2 at threshold 0 (+0.4%) and Slam favourites (+0.3%).
     No development interval was above zero.

**Development caveat.** The s_v2 weights were fitted by the edge agent on 2016-2022 handicap outcomes, mostly ITF but
including these tour matches. So s_v2 is partly in-sample in the development years. The test years are clean.

## Test years 2023-2026, touched once (`results/market_test.csv`)

**Scores.** n = 18,204; Δ is the frozen model minus the market, with a game-bootstrap 95% interval.

| model | log loss | Brier | Δ log loss | Δ Brier |
|---|---|---|---|---|
| market (Pinnacle/avg close, power de-margin) | 0.58674 | 0.20196 | — | — |
| **blend_v2 (frozen)** | 0.58655 | 0.20189 | −0.00019 (−0.00053, +0.00014) | −0.00007 (−0.00021, +0.00007) |
| blend (no v2 score) | 0.58676 | 0.20197 | +0.00002 | |
| flb | 0.58675 | 0.20196 | +0.00001 | |
| flb_ts | 0.58669 | 0.20194 | −0.00005 | |

- **By year:** −0.00025 in 2023, −0.00039 in 2024, −0.00014 in 2025, +0.00009 in 2026 (2026 is mostly
  average prices).
- **By tour:** ATP −0.00015, WTA −0.00024.
- **Calibration.** The deciles of both the market and blend_v2 are within about 0.02 of observed
  (`results/market_test_calibration.csv`).

**Frozen bet rule.** value:blend_v2:0.02, flat stakes.

| price taken | bets | return | 95% game bootstrap |
|---|---|---|---|
| **Pinnacle close (avg close in 2026)** | 591 | **+3.7%** | −5.3%, +12.7% |
| Pinnacle only | 582 | +4.1% | −4.9%, +13.2% |
| OddsPortal average close | 591 | +0.2% | −8.4%, +8.8% |
| Bet365 close | 590 | +1.3% | −7.3%, +10.2% |
| best close across books (optimistic, not one book) | 591 | +5.9% | −3.3%, +15.0% |

- Hit rate was 50.4% (Wilson 46.4-54.4%) against a mean break-even of 47.7%.
- By year: +5.0% in 2023, −2.2% in 2024, +13.3% in 2025, and −29.6% in 2026 on 13 bets.
- **No interval is above zero, so this does not beat the book.**

**Residual.** These are refits on the test years, as a check on the frozen idea:

- **blend_v2:**
  - logit q 0.971 (s.e. 0.046);
  - logit p_model 0.028 (s.e. 0.056);
  - **s_v2 0.267 (s.e. 0.088)**, the same as development's 0.265.
- **The 14 v2 features given the close.** The likelihood-ratio χ² is 22.9 on 14 df (p ≈ 0.06). The largest term is
  lay-off > 45 days: −0.236 per side difference (s.e. 0.104).
- The single pre-defined score is the cleaner test. Its z of 3.0 says the closing match price under-reacts to
  schedule, lay-off and unabsorbed form, but only slightly. The s.d. of s_v2 is 0.24 logit, so a typical shift is
  0.26 × 0.24 ≈ 0.06 logit, about 1.5 percentage points.

## Favourite-longshot bias by tier and surface

Files: `results/market_flb.csv` (favourite bins: win rate against the de-margined q, and the return of backing the
favourite or the dog at the close) and `results/market_flb_slopes.csv` (slope a in logit p = a·logit q).

- **All matches.**
  - Development: favourites at q 0.90-1.00 win 94.1% against 93.7% priced; backing them returns −0.1%, backing the
    dogs −32.5%.
  - Test: favourites win 94.2% against 93.9% priced; −0.3% for favourites and −35.1% for dogs.
  - So the margin is loaded onto the longshot. A proportional de-margin therefore overstates longshots, which is
    why power de-margin wins.
- **Slopes by tier,** development / test:

  | tier | development | test |
  |---|---|---|
  | ATP Slam | 1.06 | 1.02 |
  | ATP 1000/Finals | **0.90** | **0.91** |
  | ATP 500 | 0.99 | 1.07 |
  | ATP 250 | 0.95 | 0.98 |
  | WTA Slam | 1.06 | 0.99 |
  | WTA 1000/Finals | 1.01 | 0.97 |
  | WTA 500 | 1.05 | 1.06 |
  | WTA 250 | 1.03 | 1.01 |

  Standard errors are 0.04-0.07. Only ATP 1000/Finals is consistent, and it is too extreme in both periods. The
  tier-slope model (flb_ts) still lost to the market in development, so it was not frozen.
- **Slopes by surface:** clay 0.99 / 1.03, grass 1.00 / 0.93, hard 1.01 / 0.99 (development / test). Nothing is
  consistent.

## Deployable: `predict_market.py`

`predict(game, contracts, as_of=None, market=None)` returns `p`, `p_push`, `basis`, `market_p`, `p_model` and `p_v2`
for each contract.

- **Games handicap and total games:**
  `logit p = s·logit m + k1·(logit p_model − logit m) + k2·(logit p_v2 − logit p_model)`.
  - m is 0.5 at the request line, or the power de-margined pair when prices are given.
  - s = 1.036, k1 = 0.103 and k2 = 0.265 come from the 2016-2022 match-winner fit (`params_market.json`).
  - Pushes on integer lines come from the exact games distribution.
  - **Not price-tested.** The carry-over from the match-winner market is an assumption, and the basis says so on every
    row. For totals there is no market evidence at all; the same shrinkage is used.
- **Match winner with odds** (`market={"winner": {...}}`): the frozen blend_v2 on the de-margined odds, the model and
  the v2 score.
- **Match winner without odds:** the model alone, with `market_p` set to None and the basis saying "treat as no edge".
- **Owner example** (Tubello +3.5 / Teichmann −3.5, O/U 20.5):

  | contract | model | v2 | market-anchored p | market_p |
  |---|---|---|---|---|
  | Tubello +3.5 | 0.534 | 0.534 | 0.503 | 0.5 |
  | Over 20.5 | 0.483 | 0.496 | 0.498 | 0.5 |

  Neither side clears the 52.38% break-even, so there is no bet at −110.
- **Book-line exam** (`results/market_booklines.csv`). These are the owner's 48 logged games with handicap/total
  rows and a decided result; nothing was tuned on them. Returns assume a price of 1.91.

  | model | sides with p > 0.5 | hit | Wilson 95% | return at 1.91 (game bootstrap) |
  |---|---|---|---|---|
  | v2 alone | 92 | 63.0% | 52.8-72.2% | +20.4% (+2.0%, +37.9%) |
  | market-anchored | 92 | 66.3% | 56.2-75.1% | +26.6% (+9.1%, +43.3%) |
  | market-anchored, p > 0.53 | 7 (4 games) | 57.1% | 25.0-84.2% | |

  These are encouraging, but there are only 48 games, the rows within a game are correlated, and the prices are
  assumed. The market-anchored p averages 0.513, so by its own estimate most of these sides were negative-EV
  at −110.
- **Tests:** `tests/test_market.py` passes all 5 (owner example, sides sum to 1, prices and pushes, winner without
  odds, leakage as-of check, params size).

## Draws

`results/market_simulation.json` records 1.15 × 10⁹ game-bootstrap resample draws. They are resampled indices from
the development rules, the test intervals and the book-line exam. No new match simulations were run.

## Files

- **Code:** `market.py` (`build`, `dev`, `test`, `booklines`, `export`; run with `OMP_NUM_THREADS=1 python3 -I
  market.py <step>`), `predict_market.py`, `tests/test_market.py`.
- **Parameters:** `params_market.json` (5 KB).
- **Results:**
  - `results/market_dev_models.csv`, `market_dev_rules.csv`, `market_dev_blend_coefs.csv`
  - `market_frozen.json`
  - `market_test.csv`, `market_test_calibration.csv`
  - `market_flb.csv`, `market_flb_slopes.csv`
  - `market_booklines.csv`, `market_simulation.json`
- **Private:** `~/sports_private_data/model_boost_2026_12_17/tennis/market/` holds `frame.parquet` (per-match prices)
  and `build_receipt.json`.

## Limits

- **Tour level only.** There are no prices for Challenger or ITF, where the v2 gain was largest (`../edge`).
- **2026 prices** are mostly the OddsPortal average, not Pinnacle.
- **Retirements left out.** The bet returns assume a completed match.
- **The data end** on 29 Aug 2026 for ATP and 27 Jun 2026 for WTA. Live use of the v2 score needs fresh results
  (`../edge/REPORT_EDGE.md`).
- **The base model's own design** was chosen in an earlier round with 2016-2026 scores in view. Only this layer's
  choices are confined to 2016-2022.
