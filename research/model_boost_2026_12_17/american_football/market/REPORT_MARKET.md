# American football: market-anchored models, 18 December 2026

**Research only.** The owner agreed on 18 December 2026 that bookmaker lines and prices may be model inputs ("Sure"). Here the market's own line is the starting point, and the models only try to learn where the line tends to be wrong.

## Verdict

**No frozen rule beats the book.** 19 frozen rules were run once on the test years (1 January 2023 to 15 December 2026). None has a test-years return interval above zero.

The two closest are both about **college lines**:

1. **Opening-line model, college spreads** (bet at the opener, where the model expects the line to move).
   - 378 bets, hit 56.3% (95% interval 51.3% to 61.3%).
   - Return at an assumed −110: **+7.4%** (−2.1% to +16.8%).
   - The line moved towards the bet on 57.7% of bets, by +2.2 points on average.
   - The same bets placed at the closing line would have returned −8.3%, so all the value comes from betting early.
   - Under a fair market, 1,000,000 simulated seasons do this well 0.9% of the time. After correcting for 19 rules, that is 16%.
2. **College totals residual model, at EV ≥ 0.** This was a pre-declared reference threshold, not the frozen one.
   - 704 bets, 56.5%, **+7.7% (+0.7% to +14.6%)** at an assumed −110.
   - Positive in each season: 2023 +8.7%, 2024 +7.0%, 2025 +7.6%. 632 of the 704 bets are unders on high totals.
   - Its frozen threshold (EV ≥ 0.05) placed only 27 bets: +20%, interval −15% to +56%.
   - The same frozen model is the **only one that beats the closing market's log loss on the test years**: 0.6919 against 0.6931, difference −0.0012 (−0.0022 to −0.0002), 4,511 games.

Both are **leads, not proof**:
- The development step picked different thresholds.
- About 180 rules were tried in development.
- College prices are assumed to be −110, because no source has college spread or total prices for these years.

Everywhere else the market wins or ties:
- On the **NFL**, with real closing prices, quarterback, weather, rest and key-number inputs, the residual models score the same as the de-margined close. Spreads: log loss +0.0007 (−0.0010 to +0.0025). Totals: +0.0003 (−0.0035 to +0.0043).
- No NFL rule clears zero. The best is totals at EV ≥ 0.02: 254 bets, 55.4%, +6.3% (−5.4% to +17.9%) at real prices.
- All 12 literature bias hypotheses fail on the test years.

## Data (all private, reused; nothing new downloaded)

- **Lines and prices.** Taken from the edge round's per-game table, snapshotted at 04:06 UTC on 18 December to `~/sports_private_data/.../american_football/market/snap/`:
  - **NFL closing.** nflverse consensus spread, total and moneyline with their prices, 2012 to 14 December 2026.
  - **NFL openers.** sportsbookreviewsonline, 2015-16 to 2021-22 only, with no opening prices.
  - **NCAA FBS closing.** The median over books from the cfbfastR betting mirror (sportsbookreviewsonline as a fallback), seasons 2012 to 2025. No college line source covers 2026.
  - **NCAA openers.** One book's opener and that same book's close: sportsbookreviewsonline for 2015-2022, then DraftKings, Bovada or ESPN Bet from the mirror for 2023-2025.
  - **NCAA FCS closing.** 2019-2025. The test years have 1,795 FCS totals but only 21 FCS spreads, a gap in the mirror's spread rows.
  - **Prices.** College spread and total prices do not exist in these sources, so −110 is assumed.
- **Model forecast at the line.** The stored walk-forward predictions of the 17 December model (`folds/new.npz`): ratings updated to the day before each game, refitted each 1 January. Probability distributions exist from the 2016 season, so the development years are **2016 to 31 December 2022** and the test years are 2023 to 2026.
- **Pre-game information.**
  - NFL starting-quarterback change and value, from the edge round's features (known from the inactive list before kick-off).
  - Kick-off wind, temperature and roof: nflverse, with the edge round's Open-Meteo values as a fallback.
  - Rest days and team games this season (early season = either team has played fewer than 3 games).
  - Division game.
  - Previous game's cover margin, known before the next opener.
  - College tier: P5 or Notre Dame, G5, or FCS.
- **Rows.** NFL: 1,890 development and 1,106 test games, each with a spread and a total. College: 7,802 development spreads and 7,894 totals. Test college spreads: 2,750 FBS and 21 FCS. Test college totals: 2,749 FBS and 1,795 FCS. With openers in the test years: 2,649 spreads and 2,676 totals.

## What was built (`market.py`: build, dev, test, breakdown, export)

**1. Market-residual models.** The target is whether the home side covers, or whether the game goes over, at the closing line. Inputs:
- logit of the model's P(side), and the model-minus-line distance in points;
- logit of the de-margined price (NFL);
- size of the line, key numbers 3/7/10/14 and the half-points around 3 and 7, home underdog;
- early season, postseason, neutral site;
- NFL: QB value change and new-starter flags, rest difference, division game, wind above 8 mph, cold, indoor;
- college: P5 v G5 and FBS v FCS (signed), conference game, FCS game, P5 v P5.

Candidates for each of NFL spreads, NFL totals, college spreads and college totals:
- the market alone;
- the score model alone;
- **blend**: logit p = a·logit(p_market) + b·logit(p_model) + c;
- L2 logistic regression at three strengths;
- a monotone gradient-boosting model.

Each candidate was scored on forward-chained season folds inside 2016-2022 (train on earlier seasons, predict the next; 2017-2022 scored). A bet is placed when EV at the price is at least 0, 0.02, 0.05 or 0.08.

**2. Opening-line model.** This predicts the close-minus-open move from information known at the open: model minus opener, the opener's size, early season, home underdog, the previous game's cover-margin gap, tier, and postseason. It is a ridge regression with alpha 1, 30 or 300. Two rule types were tried:
- bet the side the predicted move favours when the move is at least 0.5, 1.0 or 1.5 points;
- bet the model's side when model minus opener is at least 3, 5 or 7 points.

All bets are settled against the opener at an assumed −110. CLV is measured against the same book's close.

**3. NFL moneyline blend** of the no-vig closing moneyline and the score model's win probability, at real closing prices.

**4. Twelve pre-registered bias hypotheses.** Their directions were fixed from the literature and nothing was fitted:
- home underdogs (NFL and college);
- unders (NFL and college);
- underdogs at exactly +3 or +7 (NFL);
- early-season fade of the previous game's big ATS winner (NFL gap ≥ 10, college ≥ 14);
- wind ≥ 15 mph under (NFL);
- big college underdogs, +21 or more;
- the FCS side in FBS v FCS games;
- NFL moneyline favourites with no-vig p ≥ 0.70 (favourite-longshot bias);
- NFL divisional underdogs.

**Freezing (development years only).** For each segment:
- the model with the lowest development log loss (not the market itself) was chosen;
- its EV threshold was the one with the best development return among thresholds with ≥ 150 bets;
- for opening lines, the rule with the best development return among those with ≥ 150 bets.

Rules tried in development: **180** (104 residual, 48 opening-line, 16 moneyline, 12 bias). The frozen list is in `frozen.json` (written 04:18 UTC). The test years were then run once (04:27 UTC). `market.py test` refuses to run a second time.

## Development years (2017-2022 forward folds; files `results/market_dev_*.csv`)

| Segment | Frozen model | Dev log loss: model / market | Frozen rule: bets, hit, return (95%) |
|---|---|---|---|
| NFL spreads | blend | 0.6938 / 0.6923 | EV ≥ 0.02: 528, 47.9%, −3.0% (−11.7 to +5.7), real prices |
| NFL totals | L2 (strongest) | **0.6921 / 0.6930** | EV ≥ 0.02: 481, 52.8%, +4.2% (−4.8 to +13.0), real prices |
| College spreads | blend | 0.6932 / 0.6931 | EV ≥ 0: 617, 52.7%, +0.6% (−6.9 to +8.0), −110 |
| College totals | L2 (strongest) | 0.6935 / 0.6931 | EV ≥ 0.05: 489, 53.0%, +1.1% (−7.5 to +9.7), −110 |
| NFL moneyline | blend | 0.6105 / 0.6095 | EV ≥ 0: 668, 58.5%, −3.2% (−9.8 to +3.6), real prices |

- **The score model alone loses to the line in every segment.** Its log loss is 0.711 to 0.715, against 0.693 for the line. Its college spread return is −3.7% (−6.2% to −1.2%).
- **Fitted blends put almost no weight on the model.** On NFL spreads the model's logit gets 0.04 and the price's logit gets 0.85. On college spreads the model gets 0.07. On NFL moneylines the model gets −0.09 and the price 1.12, which is a mild favourite-longshot tilt.
- **Opening lines (`market_dev_opening.csv`).** The model does predict college line moves.
  - College spreads, move ≥ 1.5: 443 bets, 61.6%, +17.3% (+8.5% to +25.7%), with the line moving the bet's way 67% of the time.
  - College totals, move ≥ 1.5: 269 bets, 60.5%, +15.1% (+3.7% to +26.1%).
  - NFL spreads, move ≥ 1.0: 157 bets, +10.7% (−3.9% to +25.3%).
  - NFL totals: about 0%.

## Test years, run once (`results/market_test.csv`, `market_test_scores.csv`, `market_test_breakdown.csv`)

Every test interval uses **1,000,000 game-bootstrap resamples**. Every rule also has a **1,000,000-draw Monte Carlo null**, in which each bet wins at the market's de-margined probability. The Bonferroni correction uses the 19 frozen rules that placed bets.

| Frozen rule | Bets | Hit (Wilson 95%) | Return (95%) | MC null p | Bonferroni |
|---|---:|---|---|---:|---:|
| NFL spreads, blend, EV ≥ 0.02 (real prices) | 4 | 2 of 3 decided | +23% (−51 to +97) | 0.13 | 1 |
| NFL totals, L2, EV ≥ 0.02 (real prices) | 254 | 55.4% (49.2-61.4) | +6.3% (−5.4 to +17.9) | 0.037 | 0.70 |
| College spreads, blend, EV ≥ 0 | 59 | 55.2% (42.5-67.3) | +5.2% (−19.1 to +29.4) | 0.26 | 1 |
| College totals, L2, EV ≥ 0.05 | 27 | 63.0% (44.2-78.5) | +20.2% (−15.2 to +55.6) | 0.12 | 1 |
| NFL moneyline blend, EV ≥ 0 (real prices) | 113 | 54.0% (44.8-62.9) | −4.0% (−21.4 to +13.6) | 0.50 | 1 |
| **Opening line, college spreads, move ≥ 1.5** | 378 | 56.3% (51.3-61.3) | **+7.4% (−2.1 to +16.8)** | **0.009** | 0.16 |
| Opening line, college totals, move ≥ 1.5 | 44 | 65.9% (51.1-78.1) | +25.8% (−0.2 to +51.9) | 0.024 | 0.46 |
| Opening line, NFL spreads and totals | 0 | no NFL openers after 2021: not testable | | | |
| B1 NFL home underdogs | 420 | 48.8% | −6.3% (−15.4 to +2.7) | 0.67 | 1 |
| B2 college home underdogs | 822 | 50.3% | −3.9% (−10.3 to +2.6) | 0.44 | 1 |
| B3 NFL unders | 1,106 | 49.0% | −6.3% (−12.0 to −0.7) | 0.75 | 1 |
| B4 college unders | 4,544 | 50.4% | −3.7% (−6.5 to −0.9) | 0.29 | 1 |
| B5 NFL underdog at +3 or +7 | 219 | 47.7% | −7.5% (−19.5 to +4.6) | 0.71 | 1 |
| B6 NFL early-season fade of ATS winner | 112 | 57.4% | +9.5% (−7.8 to +26.6) | 0.057 | 1 |
| B7 college early-season fade | 278 | 46.5% | −11.0% (−22.0 to 0.0) | 0.89 | 1 |
| B8 NFL wind ≥ 15 under | 52 | 56.0% | +6.2% (−19.3 to +31.4) | 0.23 | 1 |
| B9 college underdogs of 21+ | 593 | 50.3% | −3.8% (−11.4 to +3.8) | 0.45 | 1 |
| B10 FCS side v FBS | 347 | 47.5% | −9.2% (−19.1 to +0.7) | 0.83 | 1 |
| B11 NFL ML favourites p ≥ 0.70 | 373 | 78.8% | −2.9% (−8.2 to +2.2) | 0.35 | 1 |
| B12 NFL divisional underdogs | 383 | 51.5% | −1.2% (−10.8 to +8.3) | 0.26 | 1 |

Pre-declared references, which are not frozen rules and do not count towards the verdict:
- residual models at EV ≥ 0:
  - NFL spreads: 56 bets, −4.2%.
  - NFL totals: 393 bets, −0.5%.
  - **College totals: 704 bets, 56.5%, +7.7% (+0.7% to +14.6%), MC p 0.0004.**
- college opening-line variants:
  - spreads, move ≥ 1.0: 802 bets, 55.1%, +5.1% (−1.5% to +11.6%), MC p 0.002.
  - spreads, model minus opener ≥ 7: 284 bets, +8.3% (−2.7% to +19.1%).
  - totals, move ≥ 1.0: 232 bets, +7.5% (−4.8% to +19.4%).

**Log loss and Brier against the de-margined closing probability** (test years; 1,000,000 bootstrap resamples):

| Model | Games | Log loss: model / market | Difference (95%) | Brier difference (95%) |
|---|---:|---|---|---|
| NFL spreads, blend | 1,079 | 0.6935 / 0.6927 | +0.0007 (−0.0010 to +0.0025) | +0.0004 (−0.0005 to +0.0012) |
| NFL totals, L2 | 1,099 | 0.6934 / 0.6931 | +0.0003 (−0.0035 to +0.0043) | +0.0002 (−0.0018 to +0.0021) |
| College spreads, blend | 2,720 | 0.6936 / 0.6931 | +0.0004 (−0.0004 to +0.0013) | +0.0002 (−0.0002 to +0.0006) |
| **College totals, L2** | 4,511 | **0.6919 / 0.6931** | **−0.0012 (−0.0022 to −0.0002)** | −0.0006 (−0.0011 to −0.0001) |
| NFL moneyline, blend | 1,104 | 0.6030 / 0.6038 | −0.0008 (−0.0026 to +0.0011) | −0.0003 (−0.0011 to +0.0005) |

**The two college leads in more detail** (`market_test_breakdown.csv`; descriptive, no choices made):

- **Opening-line model, college spreads, by season.**
  - 2023: 115 bets, −2.8%.
  - 2024: 134 bets, +14.0%.
  - 2025: 128 bets, +10.4%.
- **The same model by book.**
  - DraftKings openers: 293 bets, +9.9% (−0.9% to +20.6%).
  - Bovada openers: 71 bets, −3.1%.
  - Placing the same bets at the closing line would have returned −8.3% (−17.7% to +1.3%). The edge is in the timing, which is what CLV says.
- **College totals model at EV ≥ 0.** The weights say three things: high totals go under, neutral sites go under, and postseason games lean over.
  - Its bets are 90% unders.
  - FBS: +6.1%. FCS: +11.8%.
  - Regular season: +7.5% (+0.2% to +14.6%).
  - Plain "all college unders" (B4) lost 3.7%, so the signal is specific to high totals.

## Draws

- **Test years: 48,405,000,000 draws.** That is 1,000,000 bootstrap resamples × games for each interval, plus 1,000,000 Monte Carlo null seasons per rule.
- **Development: 6,612,160,116 draws.** Each interval has at least 20,000 resamples, and resamples × games is at least 1,000,000.
- **Breakdown: 144,460,253 draws.**
- **Total: about 55.2 billion.**

## Using it (`predict_market.py`)

`predict(game, contracts, as_of=None, market=None)` returns these fields for each contract:
- `p`: the market-anchored P(side wins), excluding the push.
- `p_push`.
- `market_p`: the line's own probability. This is 0.5 × (1 − push) at a standard −110 line. If `market` supplies `spread_prices`, `total_prices` or `moneyline`, it is the de-margined price instead.
- `p_model`: the 17 December model alone.
- `rule_bet`: whether the frozen rule would bet this side.
- `basis`.

Other inputs and behaviour:
- **Optional `market` keys:** QB change, new-starter and value fields, `wind_mph`, `temp_f`, `roof` and `div_game`.
- **Opening lines.** `{"is_opening_line": True}` switches to the opening-line model.
- **No market model.** NFL preseason and CFL have none, so `p` = `market_p` there. Without moneyline prices, WINNER returns the score model.
- **Parameters.** `params/market_params.json` (8 KB) holds the development-year fits, which are the ones tested.
- **Tests.** `tests/test_market.py` (5 tests, all pass) covers:
  - the owner's example;
  - NFL prices and a key-number push;
  - the opening-line path;
  - live features rebuilt exactly as in training;
  - leakage: the fits are dated ≤ 2022-12-31, and the `as_of` replay uses only earlier results.

Example: Alabama −14.5 at Vanderbilt.
- Market 0.500 for each side.
- The score model alone says Vanderbilt +14.5 covers 0.397.
- The market-anchored `p` is 0.485, and no rule fires.

## Limits

- **College prices are assumed to be −110** at both open and close. Real opening prices are often −115 or worse, and limits at the open are small. At −115 the opening-line return would fall by about 2.5 points.
- **Small leakage risk in the opening-line model.** The model's forecast uses results up to the day before the game, not up to the moment the opener was posted. Other teams' midweek results can reach it through the rating chain. This effect should be small, but it is not zero.
- **Openers are thin.** NFL openers exist only for 2015-2021, so no NFL opening rule could be tested. The college test openers come from 2 or 3 books, mostly DraftKings.
- **Short history.** Walk-forward probabilities start in 2016, so the NFL residual models learned from 4 to 7 seasons.
- **The edge round's market table has few test-year FCS spreads** (21 games).
- **Other agents' files.** The edge round's files were read, not edited. Its own college-opener lead (H4, +3.8%, interval −0.5% to +8.0%) points the same way as the opening-line model here.

Plainly: the closing market is as good as or better than every model here on the NFL and on college spreads. The only places where the models carry information beyond the market are **college opening lines** (CLV +2.2 points) and **college totals**. Neither clears zero on the frozen protocol. To confirm or kill them, the next step is a forward test on the 2026 bowls and the 2027 season, using real opening prices from one book.
