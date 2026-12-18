# Australian rules: market-anchored models (18 December 2026)

Research only. Nothing here changes live picks, ranking rules or logs.

## Verdict

**Nothing beats the book.** Six rules were frozen on the development games (2021 to 31 Aug 2024) and run once on the test
games (1 Sep 2024 to Dec 2026). Every one lost money at the Betfair prices that were really on offer, after 5% commission.
Each one's test return interval includes zero, and every point estimate is negative:

| Frozen rule (chosen on development) | Dev bets / return | Test bets | Test hit (Wilson 95%) | Test return per unit, after 5% commission (game bootstrap 95%) |
|---|---|---:|---|---|
| **Primary:** back the score model's side when it disagrees by ≥ 10 points (handicap) / ≥ 12 (total), closing price | 189 / +11.3% | 140 | 49.3% (41.1-57.5) | **−6.9% (−23.0 to +9.3)** |
| Handicap residual R1 (model gap only), EV ≥ 0.04, **60-minute** price | 117 / +13.2% | 92 | 48.9% (39.0-59.0) | −5.9% (−25.3 to +13.8) |
| Handicap residual R1, EV ≥ 0.04, closing price | 157 / +4.1% | 112 | 51.8% (42.6-60.8) | −0.7% (−18.2 to +16.9) |
| Handicap residual R1 + Squiggle Punters 2019-20 training, EV ≥ 0.04, closing price | 146 / +6.6% | 111 | 51.4% (42.2-60.5) | −1.8% (−19.5 to +15.8) |
| Handicap GBM (monotone in the model gap), EV ≥ 0.04, closing price | 489 / +4.9% | 262 | 49.6% (43.6-55.6) | −5.0% (−16.7 to +6.7) |
| Handicap logistic blend of market and model, EV ≥ 0.02, closing price | 142 / +3.4% | 97 | 48.5% (38.8-58.3) | −6.3% (−24.7 to +13.2) |

- The break-even hit rate at the prices taken (median about 1.95 to 1.97) is 52.1% to 52.8% after commission.
- No rule's development interval was above zero either: the best development lower bound was −2.5%.
- **Probability quality on the test games.** At the closing line, the market's own probability had log loss 0.6932 (handicap) and 0.6930 (total).
  - No market-plus-model model beat it. The best were the logistic blend (0.6931 handicap, 0.6966 total) and R1p (0.6950 handicap; AFL 0.6931 against the market's 0.6930, AFLW 0.6990 against 0.6936).
  - The feature models (travel, familiarity, rest, finals, early season, the late move, Squiggle) were worse than the market every time: 0.703 to 0.709.
- **In plain words:** the Betfair AFL/AFLW closing line already contains everything in our score model and in the pre-game venue, travel and rest information we have. The model's disagreements carry a little real information (see the timing results), but far too little to pay the exchange's margin and commission.

## Data and split

- **Betfair Exchange ladders.** These are the Betfair Data Scientists CSVs, AFL and AFLW 2021-2026, already downloaded by `closing.py` (private).
  - For every event and each snapshot (60, 30 and 1 minute before the start), the market median comes from a weighted logistic fit through the two-sided mid-prices of the Handicap and Total Points ladders.
  - The fit also gives the market's own distribution, P(margin > x) = sig(a + b·x), and therefore the market's probability at any line.
  - The "close" is the latest snapshot with a two-sided ladder: 1 minute, else 30. The "early" price is 60 minutes.
  - Matching to the games table uses `closing._match` (1,962 events, of which 28 are matched on score with a listing date). There are 1,732 priced games.
- **Squiggle "Punters".** This is Squiggle's aggregate of bookmaker head-to-head odds, converted to a home margin: AFL 2019-2026.
  - Its "updated" time is the grading time, after the game, so we do not know when its last pre-game value was taken. It is used only as a bookmaker-consensus value near the close.
  - It enters as a feature (R4, B10) and as extra development rows for the handicap slope, 2019-2020, 369 games (R1p). It has no prices.
- **Model.** The out-of-time walk-forward "boost" projections from `../folds/walk_predictions.csv.gz`. Each game was rated on earlier games only.
- **Pre-game features.** These come from `model.prep` and use earlier games only:
  - interstate travel (away minus home);
  - travel km;
  - ground familiarity (log games at the venue in the previous 3 years, difference);
  - rest-day difference;
  - finals;
  - early season (either team in its first 4 games of the season);
  - AFLW.
  Team selections, injuries and weather are not available historically and were not invented.
- **Split.** Priced seasons start in 2021, so development is the first 60% of priced games in date order: up to 31 Aug 2024 (1,041 games). The test is 1 Sep 2024 to Dec 2026 (691 games: AFL finals 2024, AFL 2025-26, AFLW 2024-26). See [results/market_split.json](results/market_split.json).
  - The test was run once, after the selection rule and the frozen parameters were written to [results/market_frozen.json](results/market_frozen.json).
  - Rows (game × market) at the close: handicap 1,010 development and 648 test; total 947 and 591. At 60 minutes: handicap 933 and 530; total 853 and 471.
  - AFLW ladders are thin: 380 handicap and 262 total closes in all, of which 220 and 124 are priced.
- **Prices one could take.** The side's best back price at the snapshot if the runner was two-sided (lay/back ≤ 1.30), else the equivalent of laying the opposite runner, L/(L−1). Stale one-sided quotes are skipped.
  - Each bet is 1 unit, settled at the half-point line nearest the market median at that snapshot, so there are no pushes. Winnings pay 5% commission.

## What was tried (all counted)

There were **62 bet rules** and **16 development probability fits**. Development probabilities are leave-one-season-out *within* development.

1. **Market-residual models.** The model predicts the shift of the result from the market median: shift = f(model − median, x). It is applied to the market's own ladder as P(y > x) = sig(a + b(x − shift)). Bets need EV ≥ 0, 0.02 or 0.04 at the available price.
   - R1: model gap only.
   - R2: R1 plus the pre-game features.
   - R3: R2 plus the late move (1-minute median − 60-minute median).
   - R4: R3 plus Squiggle − exchange (handicap only).
   - R5: GBM classifier, monotone in the gap.
   - R6: logistic blend, logit p = a·logit(p_market) + b·logit(p_model) + c.
   - R1p: R1 with Squiggle 2019-2020 rows added.
2. **Opening-line model ("early").** R1 and R2 fitted against the 60-minute median, bet at the 60-minute price. Closing-line value (CLV) is reported for these.
3. **Pre-registered bias rules** (closing price, no fitting):
   - favourite-longshot on big lines (≥ 30 points), each direction;
   - home underdog;
   - totals under, and totals over;
   - back the non-travelling side in interstate games;
   - early season, back the model's side;
   - rest edge of 3 days or more;
   - finals underdog;
   - AFLW totals over;
   - follow the late move (≥ 2 points), and fade it;
   - bookmakers (Squiggle) against the exchange (≥ 3 points);
   - model side on big disagreement.

**Selection rule** (in code before the test): freeze every candidate with a development return above 0 and at least 100 development bets. Keep the best threshold per model, market and snapshot. The primary rule is the frozen rule with the highest development lower bound. This gave 6 frozen rules, listed above.

Full tables:
- [results/market_dev_candidates.csv](results/market_dev_candidates.csv)
- [results/market_dev_probability.csv](results/market_dev_probability.csv)
- [results/market_test.csv](results/market_test.csv): frozen rules, plus every other candidate run on the test as a transparency table (`frozen=0`)
- [results/market_test_probability.csv](results/market_test_probability.csv)

## Findings worth knowing

- **What carries over from development.** The development residual slope of result − close on model − close was 0.30 for AFL/AFLW handicaps (REPORT.md: 0.21 over 2021-2026) and 0.12 for totals.
  - On test probabilities this slope adds nothing for AFL handicaps (0.6931 against 0.6930) and hurts AFLW.
  - Every added pre-game feature made the out-of-season forecasts worse. Their in-sample coefficients change sign from season to season.
- **Timing signal** ([results/market_timing.csv](results/market_timing.csv), descriptive). Between 60 minutes and 1 minute before the start, the exchange handicap line does move toward the score model:
  - by 0.033 points per point of disagreement in development (s.e. 0.007) and 0.042 in the test (s.e. 0.008);
  - 54-56% of AFL handicap moves go the model's way;
  - so the model holds a little information the market takes in late.
  - **It is far too small to bet.** The R1 60-minute bets had the line move toward them 60% of the time in both periods (+0.29 points in development and +0.55 in the test). The closing probability of their side was only 0.506, worth about 0.6% against roughly 5% margin plus commission. Test return −5.9%.
  - The size of the late move does not predict the result beyond the closing line. The slope was −0.55 (s.e. 0.84) in development and +1.88 (s.e. 0.96) in the test, which is not stable.
- **Bias rules.**
  - None was frozen except the model-gap rule. Most were negative in development.
  - In the test transparency table, two rules that lost heavily in development made money in the test: follow-the-late-move (development −10.9%, test +13.8%, interval −0.5 to +28.0) and rest edge (development −26.5%, test +14.4%). Their signs flip between periods, so this is noise. Neither is a finding.
  - Totals over lost in the test (−10.7%, interval −19.5 to −2.1). Over-or-under at the exchange close is a coin toss less the margin.
- **One hypothesis for untouched data (post hoc; it looked at the test years, so it is NOT a finding).** In AFLW handicaps, the table-home side covered the Betfair close 55.7% of the time in development (174) and 54.9% in the test (206).
  - At closing prices: development +6.0% (−11.1 to +22.2, 118 priced), test +7.5% (−10.7 to +25.4, 102 priced).
  - It can only be tested honestly on the AFLW 2027 season.
- **The market itself.** At the closing line the market's probability averages 0.500. The observed home-cover and over rates are 0.50 / 0.51 for AFL and 0.55 / 0.49 for AFLW. The ladder slope is about −0.051 per point for the AFL handicap (implied SD of about 35 points) and −0.062 for the AFL total.

## Deployable predictor

[predict_market.py](predict_market.py): `predict(game, contracts, as_of=None, market=None)` returns `p`, `p_push`, `market_p`, `p_model`, `verified_edge` and `basis` for each contract.

- **The market input.** The request's own line is the market's 50% point (`market_p` = 0.5), unless `market["prices"]` (two-way prices per label) or `market["winner_prices"]` are given; those are de-margined.
- **The distribution.** The market's distribution is a logistic ladder with the typical development slope for the competition and market.
- **The residual.** Only the handicap is moved, by the development-chosen R1p residual: shift = 0.29 × (model − market median) + 0.4 points. Totals use no residual, because on development log loss no model beat the market.
- **WINNER** uses head-to-head prices, else the margin median implied by the request's handicap line. With neither, it returns the model's own probability and says so.
- **Integer lines and finals.** Integer lines get push mass from the ladder. In finals, a WINNER has no draw.
- **Every row has `verified_edge = False`.** Treat p as "the market's probability, lightly adjusted", not as a betting signal.
- **Parameters.** [params/market_params.json](params/market_params.json) is 1.4 KB, fitted on development games only.

Example (Collingwood −12.5 v Carlton, 20 Mar 2027):
- the model projects +0.8;
- p(Collingwood −12.5) = 0.462 against the market's 0.5 (the base model alone says 0.358);
- the total is 165.5 at 0.5 / 0.5.

Tests: [tests/test_market.py](tests/test_market.py), 4 tests, all passed. They cover:
- the owner's example;
- each pair of sides summing to 1 with the push;
- prices, integer lines and the AFLW WINNER;
- a leakage check (with `as_of`, games on or after it cannot change p, and earlier games do).

## Re-run

```
cd research/model_boost_2026_12_17/australian_rules/market
OMP_NUM_THREADS=1 python3 market.py all   # ladder, build, dev, test, timing, export
pytest tests -q
```

Private outputs are in `~/sports_private_data/model_boost_2026_12_17/australian_rules/market/`:
- `ladder_games.csv` and `ladder_runners.csv.gz`: ladders and per-runner prices;
- `table.csv` and `rows.csv`: per-game lines and outcomes.

No per-game price table is in the repository.

## Limits

- **Small samples.** The test has about 100-260 bets per rule, so it cannot detect an edge smaller than about ±15%. But no rule even had a positive point estimate on the test.
- **No real opening price.** The "early" price is 60 minutes before the start, not a true opener (Betfair markets open days before). Bookmaker openers for AFL sit behind a Cloudflare challenge (aussportsbetting) or a CAPTCHA (footywire), and neither was got round.
- **Thin AFLW ladders.** 42% of AFLW handicap closes have no price one could take.
- **No team selections, late changes or weather.** These are exactly what the market prices in the final hours.
