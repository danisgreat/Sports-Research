# Ice hockey: beat-the-book round (18 December 2026)

## Verdict

**No betting rule beats the book on the test years.**

- The rule frozen on development years (2016-2022) was: bet the NHL total at the opening line when the v4 model's
  expected value at the opening price is at least +8%.
- On the test years it made 99 bets (2025-26 and 2026-27, the only test seasons with public prices).
  - It hit 48 of 93 decided bets: 51.6%, Wilson 95% interval 41.6-61.5%.
  - The return was -1.3% per bet, game-bootstrap 95% interval -19.7% to +16.9%. The interval is not above 0.
- **What does hold up is closing-line value (CLV).** The model's view of the total predicts which way the market moves
  between the open and the close:
  - development (SBR): the line moved toward the model's side in 70% of all opening-total bets and 85% of the +8% bets;
  - test (consensus file, line moves only): 92% of all bets (n=340) and 100% of the +8% bets (n=47).
  - But by the close the market has absorbed it. At the close, the model is no better than the market on totals and
    worse on moneylines.
- **Starting goalies add almost nothing, and travel adds nothing, to the frozen v4 model.**
  - Actual starters (an optimistic upper bound, see below) improve mean log loss by about 0.0001 on both development
    and test.
  - A starter predicted from the schedule alone, and the travel features, make the model slightly worse.
- **predict_v2.py is not added.** Only the actual-starter version improves, the gain is about 0.0001, and it would
  need confirmed starters as an input, which the owner's request format does not carry.
- **European leagues: no public price archive was found.** So no softer-market price test was possible (details below).

## What was tested

### 1. Pre-game information that is not in the score history

**Goalies** (`goalies.py`): MoneyPuck shot-level files, 2010-11 to 2026-27 (17 zips from MoneyPuck's own download
links, sha256 receipts in the private folder). They cover 21,139 NHL games, with both starters found for 99.99% of
table games.

- The starter is the goalie who faced his team's first unblocked attempt.
- Goalie quality is a decayed, shrunk goals-saved-above-expected per 100 unblocked attempts. It uses only games
  dated before the game day.
- The feature is the starter's quality minus the team's norm (the quality of its last 20 starters), plus two flags:
  newcomer (under 10 prior starts) and started yesterday.
- **Timing.** The goalie who actually started is read from the game itself. Confirmed starters usually become public a
  few hours before puck drop, after most openers are posted. **So the "actual" variant is an optimistic upper bound for
  opener betting**, and about what the closing line already knows.
- A no-lookahead variant predicts the starter from the schedule: the team's most frequent starter in its last 10
  games, or its usual backup when the No. 1 started the day before. This predicted starter was the actual starter
  63.7% of the time.

**Travel**: great-circle distance from the previous game's arena and the time-zone shift, for each side. These come
from a fixed arena table and the schedule. The Atlanta years and the 2020 bubble are handled.

**How the features enter.** They adjust the log scoring rates of the frozen v4 model (`../model.py`, `../validate.py`;
its walk-forward distributions are reproduced exactly, max difference 5e-13).

- The coefficients are refitted each 1 January, on NHL regulation scores from 2013 to the previous year. The fit
  maximises the likelihood under v4's own score grid.
- Prices are never an input.
- Goalie-quality settings were chosen on 2016-2022 log loss from 5 settings (half-life 365 days, prior 1,500 attempts).

Walk-forward results, NHL, mean log loss over 7 margin/total events (lower is better):

| model | dev 2016-2022 (8,935 games) | test 2023-01-01..2026-12-15 (5,548 games) |
|---|---|---|
| v4 (current boost model) | 0.630667 | 0.628290 |
| + travel | 0.630654 | 0.628361 |
| + predicted starter (pre-game knowable) | 0.630740 | 0.628318 |
| + predicted starter + travel | 0.630741 | 0.628362 |
| + actual starter (upper bound) | 0.630584 | 0.628178 |
| + actual starter + travel | 0.630568 | 0.628252 |

The fitted goalie effect is small: about -4.5% scoring rate per +1 goal saved above expected per 100 attempts, after
shrinkage. Single-season goalie performance is noisy, and the team ratings already carry the usual goalie.

The market does move on starter news. The correlation between (model minus opening probability) and the opener-to-close
moneyline move rises with actual starters:

- development: 0.325 to 0.342;
- test: 0.187 to 0.230.

So goalie news is real information, but the closing line already prices it.

### 2. Earlier prices: openers and CLV

**Development: sportsbookreviewsonline NHL archive**, 2015-16 to 2022-23, games 2016-01-01 to 2022-12-31 (8,696 games).

- It has opening and closing moneylines and totals, with American prices.
- The parser and joins reuse the closing agent's alias table; the over price sits on the V row, and this was re-checked
  for the opening total.
- Median opening overround: moneyline 3.96%, totals 4.71%.

**Test: Hugging Face minmaxxxer NHL consensus files**, 2025-26 and 2026-27 to 14 Dec 2026 (1,924 games). This is a
labelled third-party compilation under CC-BY-4.0.

- It has no-vig opening and closing home-win probabilities, plus opening and closing total lines, but no opening
  total price.
- **Opening prices in the test were therefore assumed:**
  - moneyline: the no-vig opening probability plus the development median margin;
  - totals: the main line taken to open at a fair 50/50 (the source picks the line closest to 50/50), plus the
    median margin.
- Totals CLV in the test counts only games whose line moved.
- A development replay with the same assumed prices gave returns similar to the actual SBR prices
  (`edge_dev_price_assumption_check.csv`): for example v4 totals at +8%, +6.5% assumed against +7.4% actual. So the
  assumption is not what drives the test result.

**No public prices exist for 2023-01..2025-06.** SBR ends on 27 Nov 2022 and 2023-24/2024-25 return 404. Those test
games carry model metrics only.

**Real-price spot check: Pinnacle opening and closing prices** for one week (24-31 Oct 2026, 59 NHL games, HF
minmaxxxer/pinnacle-closing-lines-nba-nhl).

- The frozen rule fired once (1 win).
- Moneyline rules there lost, on 17-48 bets.
- It is too small to mean anything.

#### Rules tried in development (multiple-comparison count)

- 30 rules: 3 models (v4, + predicted starter + travel, + actual starter + travel) x 2 markets (moneyline, total) x 5
  expected-value floors (0, 2, 4, 6, 8%).
- Also 5 goalie settings and 6 model variants.
- Only pre-game-knowable models could be frozen.
- The best development return with at least 300 bets was **v4, totals, EV >= 8%**:
  - 1,204 bets, hit 55.8% (Wilson 52.9-58.6%);
  - ROI +7.4% at SBR opening prices, bootstrap interval +2.0% to +12.7%;
  - CLV 85%.
- Many development rules had intervals above 0 (all v4 totals floors). With 30 rules, a few such results are
  expected by chance.

#### Frozen rule on the test years (touched once)

| set | bets | hit rate (Wilson 95%) | return at opening price (bootstrap 95%) | CLV | break-even |
|---|---|---|---|---|---|
| dev SBR 2016-2022 | 1,204 | 55.8% (52.9-58.6%) | +7.4% (+2.0 to +12.7%) | 85% (n=1,079) | 51.9% |
| **test HF 2025-26 + 2026-27** | **99** | **51.6% (41.6-61.5%)** | **-1.3% (-19.7 to +16.9%)** | **100% (n=47 line moves)** | 52.4% |
| test HF 2025-26 | 70 | 48.4% | -6.8% | 100% | |
| test HF 2026-27 | 29 | 58.6% | +12.0% | 100% | |

By season in development, the return was positive in 7 of 8 seasons. Two were near zero: 2018-19 (-0.9%) and 2019-20
(+0.6%) (`edge_frozen_rule_by_season.csv`).

Other test rules, all with return intervals spanning 0 (`edge_rules_test.csv`):

- v4 totals at EV >= 0: 978 bets, 53.3%, return +1.7% (-4.2 to +7.6%), CLV 92%.
- Moneyline rules returned -5.5% to +0.6%, CLV 61-66%.

#### Model against the market (Brier score, lower is better)

| | model v4 | opening | closing |
|---|---|---|---|
| moneyline, dev SBR (8,695 games) | 0.2390 | 0.2382 | 0.2371 |
| moneyline, test HF (1,924 games) | 0.2429 | 0.2411 | 0.2397 |
| totals, dev SBR (6,596 games whose line did not move) | 0.2490 | 0.2496 | 0.2490 |
| totals, test HF (1,313 games whose line did not move) | 0.2506 | n/a | 0.2483 |

- On totals the model is a little better than the SBR opener and level with the SBR close in development.
- On the test consensus close it is worse.
- On moneylines it is worse than both the opener and the close in both periods.

### 3. Softer markets (European leagues)

No free public price archive was found for KHL, SHL, Liiga, DEL, the Swiss league, AHL or the others:

- the Princeton "Historical Sports Odds Database" is purchased from OddsWarehouse and covers the NHL only;
- the Mendeley line-movement and NHL datasets sit behind a Cloudflare challenge, which was not bypassed;
- OddsPortal is a JavaScript site whose terms forbid scraping, and was not used;
- odds APIs are paid;
- the HF minmaxxxer files cover the NHL only (its KHL/AHL data is paid).

So the European models have no price test.

## Interpretation

- The v4 total model sees part of what the market learns between the open and the close. Its totals side predicts the
  line move 85-100% of the time.
- That is real CLV. It could only be monetised:
  - by betting very early, at openers whose limits are small;
  - at books that are slow to move.
- In the one test window with prices (99 bets), that did not produce a measurable return. The interval is too wide to
  confirm or rule out the +7% seen in development.
- Starting-goalie information is priced by the close, and adds almost nothing to v4's own accuracy.

## Proposal (not built; owner rule: prices are never a model input)

A "market-move" model would predict the opener-to-close total move from the model's gap to the opener, plus the
starter news. It would be tested only on out-of-time openers with real timestamps and prices.

The cleanest way to get those is prospective: log the opening total line and price at the time each card is made, for
example from the owner's own cards or a timestamped feed. After a season (~1,000 games), test the frozen v4 totals
rule at the logged price.

## Files

Repository (`research/model_boost_2026_12_17/ice_hockey/edge/`):

- `goalies.py`: MoneyPuck download and goalie table.
- `edge.py`:
  - `features`: per-game goalie and travel features plus v4 inputs;
  - `dev`: walk-forward models and the development rule search;
  - `devcheck`: the price-assumption replay;
  - `test`: the frozen rule, run once.
- `results/edge_*.csv` and `results/edge_frozen_rule.json`: aggregates only.
- `results/edge_simulation.json`: 3.29e9 game-bootstrap draws.

Private (`~/sports_private_data/model_boost_2026_12_17/ice_hockey/edge/`):

- `raw/` (MoneyPuck shots, the Pinnacle sample);
- `tables/` (goalie_games.csv, features, the joined per-game price table, model distributions, the frozen rule);
- logs.

Run order: `python3 goalies.py all`, then `python3 edge.py features`, `dev`, `devcheck`, `test`. Use at most 1
process and OMP_NUM_THREADS=1.
