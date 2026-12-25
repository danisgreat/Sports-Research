# Ice hockey (NHL): market-anchored models (18 December 2026)

## Verdict

**Nothing beats the book on the test seasons.** No rule's test return interval is above zero on the HF test.

- The only exception anywhere is one rule in the Pinnacle week: overs at lines of 5.5 or less, 7 bets. That is noise.
- Two rules lost significantly on the test:
  - betting the totals blend against the closing line: -8.0%, interval -15.7% to -0.3%;
  - puck-line favourites -1.5: -12.8%.

- **The frozen rule** was chosen on 2016-2022 only: bet the NHL total at the opening line when a market-anchored
  blend gives positive expected value at the opening price.
  - Development (SBR real opening prices, inner walk-forward 2018-2022): 2,712 bets, hit 55.3%, return **+5.9%**
    (95% interval +2.3% to +9.5%). Return was positive in all five years.
  - **Test** (Hugging Face consensus, 2025-26 and 2026-27, opening price assumed): 1,022 bets, hit 53.9%
    (Wilson 50.9-57.0%), return **+3.0% (95% interval -2.8% to +8.8%)**. The interval spans 0.
  - The line moved toward the bet's side in 86% of the 312 bets whose line moved (CLV).
  - Pinnacle week (real prices, 30 bets): +2.5% (-30.5% to +35.5%). Too few bets to tell.
- **At the closing line the market is as good as or better than every model.**
  - Test log loss, model layer minus market (negative = better than the market):
    moneyline BLEND +0.0005 (interval -0.0011 to +0.0022); puck line BLEND -0.0004 (-0.0011 to +0.0003);
    totals BLEND +0.0018 (-0.0002 to +0.0038).
  - The model alone is clearly worse than the market on moneylines (+0.0077, interval +0.0030 to +0.0125) and
    totals (+0.0034, +0.0009 to +0.0060).
  - **The totals tie does not survive the test.** On development years the totals blend beat the SBR closing price
    (-0.0012, interval -0.0022 to -0.0002). On the test it was slightly worse than the consensus close. The
    consensus is a median of about 20 books, so it is sharper than one book's SBR price.
- **Favourite-longshot bias: none.** The closing moneyline is well calibrated in every probability bin, in both
  development and test. Betting all favourites, all underdogs, heavy favourites or longshots loses in development.
  None has a test interval above zero.
- **Back-to-back spots are priced.**
  - Betting against a back-to-back side facing a rested side: +0.5% in development, 0.0% in test.
  - Overs when a side is on a back-to-back: -4.0% in development, -6.7% in test.
  - The edge round's starting-goalie and travel features add nothing to the market. BLENDX, which includes them, is
    worse than BLEND on development years.
- **Deployable:** `predict_market.py` gives market-anchored probabilities for the owner's request format.
  - **With a price**, the number to trust is the de-margined price. The fitted blend moves it only slightly, and on
    the test that move did not help.
  - **Without a price** (the owner's usual request), it returns a recalibrated model probability, and market_p = 0.5.
    Treat that as the model's opinion, not an edge.

## Data (nothing new downloaded; all private)

| set | source | games | what it has |
|---|---|---|---|
| development 2016-01-01..2022-12-31 | sportsbookreviewsonline NHL archive (closing agent's download) | 8,696 (ML), 8,695 (puck line), 8,091 decided totals | opening + closing moneyline, closing puck line +-1.5 with prices, opening + closing total with prices |
| test 2025-10-07..2026-12-14 | Hugging Face `minmaxxxer/nhl-closing-odds-2025-26`, `nhl-odds-2026-27` (CC-BY-4.0, labelled third-party consensus) | 1,924 | no-vig opening and closing home-win probability, closing puck line and no-vig cover probability, opening and closing total line, no-vig closing over probability; **no raw prices** |
| test spot check 24-31 Oct 2026 | Hugging Face `minmaxxxer/pinnacle-closing-lines-nba-nhl` (edge round's download) | 59 | Pinnacle real opening and closing prices: moneyline, puck line, total |

- **No prices exist for 2023-01 to 2025-06.** SBR stops on 28 Nov 2022, and its 2023-24 and 2024-25 pages return
  404. So the test is the two HF seasons.
- **Test prices are assumed.** The closing price is the consensus no-vig probability plus the development median
  closing overround: moneyline 2.6%, puck line 3.6%, totals 4.5%.
  - The opening moneyline is the no-vig opener plus 4.0%.
  - The opening total is assumed to be a fair 50/50 at the consensus opening line, plus 4.7%. The source picks the
    main line closest to 50/50.
  - A development replay with the same assumed prices gave nearly the same returns as the real SBR prices
    (`market_rules_dev.csv`, rows with kind=replay). For example, the frozen rule returned +5.6% (assumed) against
    +5.9% (real). So the assumption is not what drives the result.
- **Model inputs:**
  - the frozen v4 walk-forward distributions (`../model.py`, `../validate.py`);
  - the edge round's pre-game features, all knowable before the game: predicted starting goalie quality from earlier
    starts only, travel km;
  - rest, back-to-back, the team's game number in the season, and play-off.
  These were read from `~/sports_private_data/.../ice_hockey/edge/tables/`, which was not edited.

## What was built

Market probabilities are de-margined multiplicatively. Every model below was refitted inside development years.

| name | formula |
|---|---|
| MKT | p = market no-vig probability |
| CAL | logit p = a*logit(p_mkt) + c (catches favourite-longshot bias and shading) |
| BLEND | logit p = a*logit(p_mkt) + b*logit(p_model) + c |
| BLENDX | BLEND + back-to-back, rest, goalie quality, new goalie, travel, play-off, early season |
| GBM | gradient boosting on logit p_mkt (monotone), logit p_model, their gap and x; depth 2 |
| MODEL / LINE / LINEX | no price: recalibration of the model at the line (+ line features, + x) |
| OPENBL / OPENBLX | blend of the OPENING no-vig probability and the model at the opening line (bet at the opener) |
| OMOVE | predicts the moneyline move from open to close using the model gap, goalie and back-to-back; bet at the opener |

**Selection.** Models were chosen by inner walk-forward inside development: fit on 2016..y-1, predict y, for
y = 2018-2022. The lowest log loss won.

- ML: BLEND (tied with MKT, 0.66438 against 0.66440);
- puck line: MKT;
- totals: BLEND;
- no price: MODEL for all three.

**The primary bet rule** has the highest development lower 95% bound of the return among rules with at least
200 bets. This criterion was fixed before the test.

### Multiple comparisons

- **29 models**: 8 x 3 closing markets, plus 5 opening models.
- **38 rules**: 9 residual closing-price rules, 14 pre-registered bias rules and 15 opening-price rules.
- Nine development rules had intervals above 0, all in totals and opening prices. With 38 rules, some of that is
  chance.

## Development and test numbers

### Probability quality: log loss minus the market's (negative = better than the market)

95% intervals from a game bootstrap with 1,000,000 draws.

| market | model | dev inner walk 2018-2022 | test HF 2025-26/2026-27 |
|---|---|---|---|
| moneyline (6,022 / 1,924 games) | CAL | +0.00002 (-0.0003, +0.0004) | -0.0005 (-0.0012, +0.0003) |
| | BLEND (chosen) | -0.00002 (-0.0008, +0.0008) | +0.0005 (-0.0011, +0.0022) |
| | BLENDX | +0.0011 | -0.0001 |
| | MODEL | +0.0036 (+0.0012, +0.0060) | +0.0077 (+0.0030, +0.0125) |
| puck line (6,021 / 1,902) | MKT (chosen) | 0 | 0 |
| | BLEND | +0.0003 (-0.0001, +0.0007) | -0.0004 (-0.0011, +0.0003) |
| | MODEL | +0.0025 (+0.0003, +0.0047) | +0.0011 (-0.0022, +0.0045) |
| totals (5,741 / 1,867) | BLEND (chosen) | **-0.0012 (-0.0022, -0.0002)** | +0.0018 (-0.0002, +0.0038) |
| | MODEL | -0.0007 (-0.0024, +0.0010) | +0.0034 (+0.0009, +0.0060) |
| moneyline at the opener | OPENBL | -0.0011 (-0.0023, +0.0002) | +0.0009 (-0.0018, +0.0036) |
| | OMOVE | -0.0007 (-0.0013, -0.0000) | +0.0002 (-0.0008, +0.0012) |
| totals at the opener | OPENBL | **-0.0048 (-0.0068, -0.0027)** | -0.0008 (-0.0044, +0.0027) (vs an assumed 50/50 opener) |

Brier score differences (test) have the same signs; see `results/market_models_test.csv`.

### Bet rules: return per 1-unit bet

Prices: development SBR real prices; test HF assumed prices (above).

| rule | dev bets | dev return (95%) | test bets | test hit (Wilson) | test return (95%) |
|---|---|---|---|---|---|
| **FROZEN: totals at opener, OPENBL EV >= 0** | 2,712 | **+5.9% (+2.3, +9.5)** | 1,022 | 53.9% (50.9-57.0) vs 52.4% break-even | **+3.0% (-2.8, +8.8)**, CLV 86% |
| totals at opener, OPENBLX EV >= 0.02 | 2,475 | +5.5% (+1.7, +9.3) | 795 | 54.7% | +4.5% (-2.2, +11.0) |
| totals at opener, OPENBL EV >= 0.04 | 1,119 | +7.2% (+1.5, +12.9) | 480 | 51.7% | -1.3% (-9.7, +7.4) |
| moneyline at opener, OPENBL EV >= 0.04 | 418 | +14.7% (+0.9, +29.5) | 257 | 50.6% | -7.0% (-18.5, +4.6) |
| moneyline at opener, OMOVE EV >= 0 | 965 | +9.2% (-0.0, +18.7) | 201 | 44.3% | -0.3% (-16.3, +15.8) |
| totals at close, BLEND EV >= 0.02 | 497 | +9.4% (+0.6, +18.3) | 241 | 46.5% | -12.2% (-24.1, -0.3) |
| totals at close, BLEND EV >= 0 | 1,224 | +3.8% (-1.7, +9.3) | 586 | 48.5% | -8.0% (-15.7, -0.3) |
| moneyline at close, BLEND EV >= 0 | 2,294 | +1.2% (-3.0, +5.5) | 811 | 54.6% | -3.2% (-9.4, +3.1) |
| B01 all closing favourites | 8,574 | -1.8% (-3.6, -0.1) | 1,872 | 57.5% | -3.6% (-7.4, +0.2) |
| B02 all closing underdogs | 8,574 | -4.3% (-6.8, -1.8) | 1,872 | 42.5% | -1.8% (-7.1, +3.5) |
| B03 heavy favourites p >= 0.65 | 1,471 | -3.2% (-6.5, +0.1) | 237 | 73.4% | +3.2% (-4.9, +11.0) |
| B04 longshots p <= 0.35 | 1,471 | -1.6% (-9.2, +6.0) | 237 | 26.6% | -15.8% (-33.5, +2.4) |
| B05 home underdogs | 2,701 | -6.4% | 671 | 42.6% | -4.8% (-13.2, +3.7) |
| B06 against a back-to-back side vs a rested side | 1,910 | +0.5% (-3.7, +4.7) | 447 | 56.4% | -0.0% (-8.5, +8.4) |
| B07 puck-line favourites -1.5 | 8,695 | -3.6% (-6.4, -0.8) | 1,902 | 33.9% | -12.8% (-18.3, -7.2) |
| B08 puck-line underdogs +1.5 | 8,695 | -3.3% (-4.8, -1.7) | 1,902 | 66.1% | +1.6% (-1.7, +4.9) |
| B09 / B10 all overs / all unders | 8,091 | -2.9% / -5.5% | 1,867 | 50.8% / 49.2% | -3.5% / -5.5% |
| B11 unders when line >= 6.5 | 1,393 | -5.4% | 883 | 49.9% | -5.6% (-11.9, +0.6) |
| B12 overs when line <= 5.5 | 4,643 | -3.3% | 485 | 53.0% | -2.0% (-10.3, +6.2) |
| B13 overs when a side is on a back-to-back | 2,610 | -4.0% | 613 | 49.1% | -6.7% (-14.2, +0.8) |
| B14 early season, model side when the gap >= 0.05 | 628 | -0.2% | 166 | 44.0% | -8.9% (-24.8, +7.4) |

All 38 rules with their CLV, the Pinnacle real-price rows and the replays are in `results/market_rules_dev.csv` and
`results/market_rules_test.csv`.

**Frozen rule by period** (`market_frozen_rule_by_year_dev.csv`, `market_frozen_rule_by_season_test.csv`):

| period | 2018 | 2019 | 2020 | 2021 | 2022 | test 2025-26 | test 2026-27 | Pinnacle week |
|---|---|---|---|---|---|---|---|---|
| return | +8.2% | +6.0% | +11.9% | +5.8% | +2.9% | +1.8% (-4.9, +8.4) | +6.8% (-4.9, +18.5) | +2.5% (30 bets) |

91% of the frozen rule's test bets were overs. That is the blend's development intercept, a small lean to the over
at opening lines, together with the model's view.

### Favourite-longshot table

Closing no-vig favourite probability against the actual win rate (`market_flb_calibration.csv`):

- Development: every bin is within ±0.5 points, except 0.60-0.65 at +2.2 points (+0.0 to +4.4). With six bins,
  one marginal deviation is expected by chance.
- Test: no bin's interval excludes 0.
- There is no favourite-longshot bias to bet.

## How to use predict_market.py

```python
from predict_market import predict
rows = predict(game, contracts)                       # owner's request: line only
rows = predict(game, contracts, market={"prices": {"L2": {"HOME": -135, "AWAY": "+115"},
                                                  "L3": {"OVER": 1.95, "UNDER": 1.87}},
                                        "open_prices": {...}})
```

- Each row gains these fields:
  - `p` (and `p_push` on integer totals);
  - `market_p`: the de-margined price, or 0.5 for a standard two-way line with no price;
  - `model_p`: the v4 model;
  - `basis`.
- Coefficients are in `params_market.json` (2.5 kB). They were fitted on 2016-2022 SBR games only, and listed in
  `results/market_coefficients.csv`.
- For example, the totals blend is logit p = 0.584·logit p_mkt + 0.529·logit p_model + 0.057, and the moneyline
  blend is 0.862·logit p_mkt + 0.306·logit p_model - 0.045.
- `predict` falls back to the de-margined price, or to the base model, in these cases:
  - `as_of` on or before 2022-12-31, where the layer saw the games;
  - non-NHL competitions;
  - 60-minute endpoints;
  - team totals;
  - puck lines other than ±1.5.
- Tests: `tests/test_market.py`, 5 pass. They cover the owner's example with and without prices, complementary sides
  summing to 1, integer-total pushes, the fit window and as_of leakage.

Owner example (NY Rangers @ PHI Flyers, no prices), v4 model -> market layer:

| bet | v4 model | market layer |
|---|---|---|
| Flyers -1.5 | 0.320 | 0.343 |
| Flyers ML | 0.539 | 0.535 |
| Over 5.5 | 0.537 | 0.542 |

With prices of Flyers -135, total 5.5 at 1.95/1.87:

| bet | market (de-margined) | market layer |
|---|---|---|
| Flyers ML | 0.553 | 0.546 |
| Over 5.5 | 0.490 | 0.528 |

The layer still leans to the model on totals. **On the test that lean did not pay**, so for betting decisions treat
the de-margined price as the fair line.

## Limits

- **Test prices are not real prices.** They are the consensus no-vig probability plus the development median margin.
  Real best prices could be better, and real single-book prices worse. Only the 59-game Pinnacle week has real
  prices.
- **The test is 2 seasons (1,924 games).** An interval of ±6 points on 1,000 bets cannot confirm or rule out a 3-6%
  edge.
- **The development inner walk covers 2018-2022 only**, because 2016-2017 seed the first fit.
- **Opening totals in the test have no price.** "Assumed 50/50 at the consensus opening line" is a modelling
  assumption. The development replay suggests it is not what drives the result.
- **Starting goalies:** only the predicted starter is used. Confirmed starters come too late for openers (see the
  edge report).

## Files

Repository: `research/model_boost_2026_12_17/ice_hockey/market/`

- `market.py`: `build`, `dev`, `test`, `params`.
- `predict_market.py` and `params_market.json`.
- `tests/test_market.py`.
- `results/market_*.csv` and `results/market_frozen.json`: aggregates only.
- `results/market_simulation.json`: **298,000,000 bootstrap draws**, 1,000,000 per reported interval.

Private: `~/sports_private_data/model_boost_2026_12_17/ice_hockey/market/`

- `games.pkl`: the per-game prices, model probabilities and features;
- `frozen.json`;
- `TEST_DONE`: the test was run once, at 04:54 UTC on 18 Dec 2026;
- dev and test logs.

Run order: `OMP_NUM_THREADS=1 python3 market.py build`, then `dev`, `test` (once), `params` and `split` (the season split of the single test run).
