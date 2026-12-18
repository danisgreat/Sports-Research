# Rugby league model boost, 17 December 2026

Scope: NRL, NRLW, State of Origin (men's and women's), Super League and the other UK competitions (Championship,
League 1, Challenge Cup), internationals including the Rugby League World Cup, the NSW Cup and QLD Cup, women's Super
League and the NSW/QLD women's premierships. Contract families: HANDICAP, WINNER and TOTAL points. Scores include
golden-point extra time.

**Short version.** The new model beats the repository's current approach on every pool and on both families when the
two are compared on the same 11,953 held-out games from 2016 to 2026. On the 87 book-line rows from the owner's logged
cards it does **not** show an edge. Its sides with p > 0.5 hit 23 of 44 (52.3%). The 95% Wilson interval is 37.9% to
66.3%, which includes the 52.38% break-even.

## 1. Data

| pool | games 1998-2026 | games 2011-2026 | source |
|---|---:|---:|---|
| UK (Super League 5,060, Championship 4,108, League 1 3,247, Challenge Cup and other cups 2,431) | 14,846 | 8,152 | RLP |
| NRL | 5,826 | 3,232 | RLP |
| QLD Cup | 4,054 | 2,324 | RLP |
| NSW Cup | 3,431 | 2,193 | RLP |
| Men's internationals (tests, World Cups, Four Nations, Pacific) | 1,115 | 681 | RLP |
| NSW and QLD women's premierships | 792 | 792 | RLP |
| Women's Super League | 501 | 501 | RLP |
| NRLW | 295 | 295 | RLP |
| Women's internationals | 251 | 178 | RLP |
| State of Origin | 87 | 48 | RLP |
| Women's State of Origin | 11 | 11 | RLP |
| **total** | **31,209** | **18,407** | |

* **Source.** The original source is rugbyleagueproject.org (RLP). The fetch read the yearly competition lists
  (`/calendar/<y>/comps.html`) and each selected competition's results page or, for representative competitions, its
  summary page. That came to 746 requests. Every request went through `ml.source_access` with robots checked, at least
  1.2 s apart. There was no refusal. The URL, status, bytes, SHA-256 and time of each request are in
  `results/receipts.csv`. The raw pages are kept in `~/sports_private_data/model_boost_2026_12_17/rugby_league/raw/`.
  RLP results pages carry no odds.
* **Table.** The private table is `tables/GAMES.csv`, one row per completed match. A match listed by two competitions
  (for example a final, or a cup tie shown on a league page) is kept once, by RLP match id. Tours, World Club games,
  nines, trials, All Stars, juniors and similar are left out.
* **Home advantage.** This is read from the listing. For internationals the flag comes from RLP's host-country column,
  and for State of Origin from the venue. Finals and Magic Round use a reduced home edge that is learned from the data.
* **Cross-checks** (`results/data_crosscheck.csv`):
  * The repository's own RLP table for 2021-2026 (branch `claude/dreamy-ramanujan-t028gt`): 2,769 of 2,771 matched by
    match id. 2,768 agree on date, score and orientation; the 1 mismatch is a missing date in that table.
  * The uselessnrlstats mirror, NRL 1998-2026: 5,728 of 5,744 agree. The 16 differences are all 2026 rows of the
    mirror.
  * All 1,458 fit-allowed gap-fill rows from 17 Dec (RLP and Wikipedia) are found by date and score.
* **Gaps.**
  * The two single-match Women's State of Origin games of 2021 and 2022 are missing.
  * Box statistics (tries, goals and so on) are not on the results pages before 2021, so no model uses them.
  * No lineups or injuries are used.

## 2. Validation design

* **Test years.** 2016-2026, out of time.
* **Team state.** It is updated in whole-day batches, so a game only sees results from earlier days.
* **Refits each 1 January.** The rating settings, blend weights and distribution widths for year Y are chosen only on
  games from Y-6 to Y-1. The current approach is refitted each 1 January as well.
* **Same games for both models.** Every comparison uses the same 11,953 held-out games. Those are games where the
  current approach's kernel has an archive of at least 80 earlier games in the same competition group.
* **Thresholds.**
  * Margin: P(home margin > k) for k = -14.5, -8.5, -4.5, -1.5, 0 (home win), 1.5, 4.5, 8.5 and 14.5.
  * Total: P(total > k) at the competition's typical total (the median of the previous six years, rounded to x.5)
    plus -10, -6, -3, 0, +3, +6 and +10.

## 3. Models tried

1. **Current approach, reproduced.** This is `ml/sport_models/engine.py` (`design`, then ridge with alpha 120,
   refitted each 1 January) with `engine.distribution`, the paired empirical kernel over earlier out-of-sample
   (projection, outcome) pairs of the same group. Box fields are empty here because they do not exist before 2021.
2. **Online team ratings** (`model.rating_pass`):
   * a margin strength and a scoring pace per team;
   * a home edge and league scoring level per competition group;
   * tier offsets for cross-league UK cup games, and a newcomer prior;
   * inactivity decay, an early-games learning boost and a residual clip.
   160 random settings were tried. For each pool and year, the mean of the three settings with the lowest
   earlier-window MSE is used, chosen separately for margin and total.
3. **Time-decayed least-squares ("Massey") ratings** (`model.massey_pass`). Before each game day this solves a weighted
   ridge on all earlier games in the pool. 20 settings of half-life and shrinkage were tried, and the best is chosen
   per pool and year.
4. **Blend.** Convex weights over (2), (3) and the current approach's projection, chosen per pool on the earlier
   six-year window, refitted each year. This one was kept.
5. **Tried and dropped:**
   * Ridge stacking with rating features: slightly worse in the NRL.
   * Gradient boosting on the blend's residuals: better for UK totals but worse for NRL, NSW Cup, QLD Cup and the
     women's state leagues, so dropped as inconsistent.
   * Student-t kernels: worse on 2013-2015.
   * A spread that depends on team experience: neutral on 2013-2015.
   * An independent total distribution: replaced as described in section 4.
6. **Distributions (the winner).**
   * **Margin.** A discrete normal on whole points times "lump" weights estimated on earlier years. The lumps are the
     observed excess of margins of 2, 4, 6, 12 and so on over a smoothed curve.
   * **Total.** The distribution implied by the margin: given a margin m, the total is normal around
     mu_t + beta(|m| - E|m|), on whole numbers with the parity of m, and at least |m|. Blow-outs are high scoring
     (correlation 0.37 in the NRL and 0.64 in internationals). On the 2013-2015 selection years this beat an
     independent total distribution (log loss 0.6111 to 0.6087), and it was kept.
   * **Widths.** Per pool, from the six earlier years.

## 4. Walk-forward results (2016-2026, same games; `results/metrics_by_pool.csv`)

| pool | games | margin MAE current / new | total MAE current / new | margin log loss current / new | total log loss current / new | winner Brier current / new |
|---|---:|---|---|---|---|---|
| ALL | 11,953 | 15.26 / **14.83** | 10.98 / **10.95** | 0.5563 / **0.5285** | 0.6026 / **0.5936** | 0.2086 / **0.1976** |
| NRL | 2,223 | 13.66 / **13.56** | 10.37 / **10.25** | 0.5807 / **0.5704** | 0.6144 / **0.6095** | 0.2244 / **0.2185** |
| NRLW | 138 | 14.32 / **14.19** | 10.42 / **10.38** | 0.5978 / **0.4991** | 0.6171 / **0.5865** | 0.2248 / **0.1866** |
| UK | 5,351 | 15.93 / **15.27** | 11.67 / 11.67 | 0.5282 / **0.4910** | 0.5948 / **0.5875** | 0.1915 / **0.1772** |
| Internationals | 388 | 24.45 / **24.03** | 12.94 / 12.96 | 0.6115 / **0.5969** | 0.6267 / **0.6113** | 0.2207 / **0.2136** |
| QLD Cup | 1,575 | 13.76 / **13.60** | 10.13 / **10.05** | 0.5696 / **0.5616** | 0.6096 / **0.6015** | 0.2216 / **0.2195** |
| NSW Cup | 1,415 | 14.41 / **14.21** | 9.83 / **9.81** | 0.6047 / **0.6013** | 0.6066 / **0.6003** | 0.2377 / **0.2345** |
| NSW/QLD women's premierships | 558 | 13.61 / **13.14** | 9.01 / **8.97** | 0.5754 / **0.5116** | 0.5850 / **0.5472** | 0.2199 / **0.1937** |

**Log-loss gain** (new minus current). The 95% interval resamples whole weeks (`results/logloss_gain.csv`).

| pool | margin | total |
|---|---|---|
| ALL | -0.0278 (-0.0310 to -0.0247) | -0.0090 (-0.0114 to -0.0068) |
| NRL | -0.0104 (-0.0149 to -0.0057) | -0.0049 (-0.0091 to -0.0008) |
| UK | -0.0372 (-0.0424 to -0.0317) | -0.0072 (-0.0097 to -0.0048) |
| NRLW | -0.0986 (-0.1348 to -0.0589) | -0.0306 (-0.0564 to -0.0042) |
| Internationals | -0.0146 (-0.0383 to +0.0125) | -0.0154 (-0.0271 to -0.0036) |

* **NRL margin by year.** The new model is better in 8 of the 11 years and level (within 0.001) in the other 3
  (2018, 2024 and 2025).
* **Where the gain comes from.**
  * For the NRL, mostly the mean forecast is only slightly better (MAE 13.66 to 13.56); the clearer gain is in the
    distribution. The current approach's kernel is overconfident in the tails: its 0-10% decile shows 7.1%
    predicted against 3.6% observed.
  * For NRLW and the women's premierships, the kernel archive is small.
* **Calibration** (`results/calibration.csv`, pooled thresholds, deciles).
  * Margin: predicted probabilities sit within 2 points of the observed rate in every decile.
  * Total: the middle deciles predict about 2 points more overs than happen (0.450 predicted against 0.424 observed),
    because totals are right-skewed. The mean is not biased: the mean total residual is about 0 in the NRL, UK and
    QLD Cup.

## 5. Monte Carlo (`results/simulation.json`)

* **Draws.** 108,291,000 in total:
  * 9,000 joint (margin, total) draws for each of the 11,953 test games. The total is drawn given the margin, as in
    section 3, with whole-number home and away scores.
  * 714,000 bootstrap and permutation draws for the book-line test.
* **Agreement with the exact calculation.** The simulated threshold probabilities match it within 0.022 at worst.
  Margin log loss is 0.5285 exact against 0.5286 simulated; total log loss is 0.5936 against 0.5936.
* **Joint event "home win and over the typical total".** Simulated log loss is 0.5027, against 0.5037 for the product
  of the two separate probabilities. The simulated mean is 0.284 against 0.267 observed, so the simulation still
  slightly overstates that joint event.

## 6. Book-line test (final exam, never used for fitting or selection)

* **Rows.** 87 Rugby League rows of `BOOK_LINES.csv`: 62 NRL, 20 NRLW and 5 from the 2026 World Cup final. Every row
  matched a game in the table.
* **Probabilities.** p(side wins given no push) comes from the 2026 walk-forward fold. That fold uses settings chosen
  on 2020-2025 and team state from the day before. `predict.py` with `as_of` reproduces the same numbers.

| subset | rows | Brier (0.25 = coin) | sides with p > 0.5: hits / picks | hit rate | Wilson 95% |
|---|---:|---:|---:|---:|---|
| all | 87 | 0.2626 | 23 / 44 | 52.3% | 37.9% to 66.3% |
| handicap and winner | 43 | 0.2314 | 14 / 22 | 63.6% | 43.0% to 80.3% |
| totals | 44 | 0.2931 | 9 / 22 | 40.9% | 23.3% to 61.3% |

The same test restricted to sides whose p is at least some distance from 0.5:

| distance of p from 0.5 | all: hits / picks | all: hit rate (Wilson 95%) | handicap only: hit rate (Wilson 95%) |
|---:|---:|---|---|
| at least 0.03 | 19 / 37 | 51.4% (35.9 to 66.6) | |
| at least 0.05 | 19 / 32 | 59.4% (42.3 to 74.5) | 78.6% (52.4 to 92.4), 14 picks |
| at least 0.08 | 14 / 25 | 56.0% (37.1 to 73.3) | |

**Verdict.** The model does not beat the 52.38% break-even with an interval above it.
* The handicap hit rate looks good, but 22 picks leave the interval down at 43%. The card-bootstrap interval is 45% to
  81%, and a coin-flip null gives p = 0.14.
* The totals are worse than a coin on these rows. The book's total lines sat on average 2.2 points (median 3.1) above
  the model's expected totals, and the model's side lost more often than not.
* Rows are not independent: several cards list two lines of one game.

## 7. Using it

```python
from research.model_boost_2026_12_17.rugby_league.predict import predict
from ml.one_chat_ops import parse_message, contracts_for
game = parse_message(text); rows = predict(game, contracts_for(game))     # adds "p", "p_push", "basis"
```

* **Committed files.** Everything is in `params/` (all under 0.5 MB), and the committed path needs numpy only.
  * `params.json`: the per-year selections from 2016 to 2027. The 2027 entry is the deployment one, chosen on
    2021-2026. It also holds blend weights, distribution settings, lump weights and Elo league terms.
  * `state_elo.csv`, `state_massey.csv` and `state_engine.json`: team state after the last result. The last result is
    on 21 Nov 2026; the state is labelled 15 Dec 2026.
  * `teams.csv`: names used for matching teams.
* **Competition and team matching.** The competition text picks the pool. An unknown team falls back to the
  competition's newcomer prior, and the basis says so. World Club Challenge games (NRL against Super League) are
  refused.
* **Pushes.** Whole-number lines report `p_push`, and a draw is the push for WINNER. A request's two sides always add
  up to 1 - p_push.
* **`as_of` earlier than the state.** The state is rebuilt from the private table using only games before that date,
  with that year's walk-forward settings. This reproduces the validation fold exactly.
* **Tests.** `pytest research/model_boost_2026_12_17/rugby_league/tests/test_predict.py` covers the owner's example,
  whole-number pushes, an unknown team, and a leakage check with `as_of`.

**Rebuilding:**

```
python data.py fetch; python data.py build; python data.py report
python search.py grid 160; python search.py massey
python validate.py 9000; python export.py
```

## 8. Limits

* **Results only.** No lineups, injuries, Origin-period absences, travel distances or weather are used. Bookmaker
  lines carry that information, which is the main reason the book-line test shows no edge.
* **Internationals.** One margin spread (sd 31.5) covers all internationals, so close top-tier tests (Australia v New
  Zealand) get flatter probabilities than they deserve.
* **Neutral venues.** An NRL game at a neutral venue that is not a final or Magic Round (Las Vegas, for example) keeps
  the full home edge.
* **Women's competitions.** NRLW, women's Origin and women's internationals have few games. Their settings borrow from
  the pooled women's family.
* **Book-line set.** Very small (44 distinct picks), so any edge, positive or negative, is not established.

## 9. Closing-line test (18 December 2026)

The owner allowed historical closing lines and prices to be downloaded for evaluation only ("Sure", 18 Dec 2026).
Nothing here changes the model: the predictions are the walk-forward fold predictions from section 4, made before
this test was run. Code: `closing.py` (`python closing.py` downloads and tests; re-runnable). Tables:
`results/closing_line_test.csv` (hit rates, Brier scores and returns) and `results/closing_line_summary.csv` (MAE,
calibration, match rates, by season, run facts). The per-game join with prices is kept private in
`~/sports_private_data/model_boost_2026_12_17/rugby_league/closing/`.

**Sources.**
* aussportsbetting.com, the suggested first source, answers with a Cloudflare bot check (HTTP 403). It was not used,
  and no copy of its workbook was fetched from anywhere else.
* No public Super League closing-line archive was found that could be read: oddsportal's archive is disallowed in its
  robots file and served encoded, and betexplorer carries no rugby league. **So there is no Super League test.**
* The source used is Betfair's own free price files ("Sports and Racing CSV files", betfair-datascientists.github.io,
  no login): NRL 2021-2026 and NRLW 2021-2025, plus 3 NRLW 2026 games inside the NRL 2026 file. 12 files, 1.2 s
  apart, with receipts kept privately. These are exchange prices, not a bookmaker's, taken 1 minute before the start.
* **Line.** Each quote on the handicap and total ladders implies a market median. The fair line is the median of those
  values, and the closing line is the quoted half-point line nearest it. The fair-line spread agrees with the
  head-to-head price (correlation 0.99).
* **Price.** The price is the best back price 1 minute before the start, or the last traded price when the spread is
  wide. Returns are shown before and after 5% commission. At the average price of 1.94, the net break-even is about
  52.9%.

**Matching.**
* **Totals.** 1,448 Betfair events. 2 are Betfair test events (TestA v TestB). The other 1,446 all matched a game in
  the table (100%):
  * 1,423 on teams and date within 1 day;
  * 23 more where Betfair's date is the listing date, 2 to 9 days before kick-off. For these, the table game had to be
    the pair's only meeting in that window, and the margin had to agree.
* **Alias table.** The alias table is in `closing.py` (`ALIAS`).
* **Unmatched.** Nothing is unmatched by competition and season. The only thin spots are NRLW games with no handicap
  line: 119 of 206 NRLW games have one.
* **Settlement check.** Betfair's own settlement agrees with our outcome on 1,341 of 1,342 handicap closing lines and
  1,357 of 1,357 totals.
* **Out of time.** No fold prediction was missing. A replay of 3 random games with `predict.py` `as_of` gave the same
  expectations from results dated up to the day before.

**Hit rate of the model's side at the closing line** (Wilson 95% interval; break-even 52.38%).

| competition, family | picks | hit rate (95%) | at edge >= 0.03 | at >= 0.05 | at >= 0.08 |
|---|---:|---|---|---|---|
| All lines (NRL + NRLW) | 2,699 | 52.5% (50.6 to 54.4) | 52.5% (50.3 to 54.7), 2,034 | 52.0% (49.5 to 54.4), 1,612 | 51.1% (48.1 to 54.1), 1,088 |
| NRL handicap | 1,223 | 52.4% (49.6 to 55.2) | 51.7% (48.5 to 54.8) | 51.9% (48.4 to 55.4) | 50.6% (46.4 to 54.8) |
| NRL total | 1,222 | 52.5% (49.7 to 55.3) | 53.2% (50.0 to 56.5) | 52.3% (48.7 to 56.0) | 51.7% (47.2 to 56.3) |
| NRLW handicap | 119 | 47.9% (39.1 to 56.8) | 48.8% (38.6 to 59.2) | 48.4% (36.4 to 60.6) | 47.7% (33.8 to 62.1) |
| NRLW total | 135 | 57.0% (48.6 to 65.1) | 57.4% (47.4 to 67.0) | 52.9% (41.2 to 64.3) | 53.7% (38.7 to 67.9) |

* **Bigger edges do worse.** The hit rate falls as the model's edge over 50% grows. That is the opposite of what a
  real edge would show.
* **Brier score on the cover or over outcome at the closing line** (lower is better):

  | family | model | market's own fair probability | coin (0.5) |
  |---|---:|---:|---:|
  | handicap | 0.2603 | 0.2504 | 0.25 |
  | total | 0.2551 | 0.2495 | 0.25 |

  The model's probabilities at the market's line score worse than a coin.
* **The totals result is a lean, not skill.** In this period an under bet on every game won 52.9% of the time. The
  model picked the under 58% of the time, and its total sides won 53.0%, about the same as always betting under.
* **Seasons.** Totals hit 60.5% in 2021 and 57.7% in 2022, then 49% to 51% from 2023 to 2026.

**Return at the closing price** (flat stakes; 95% interval by game bootstrap, 20,000 resamples per cell).

| subset | priced picks | before commission | after 5% commission (95%) |
|---|---:|---:|---|
| All lines | 2,376 | +2.8% | +0.3% (-3.7% to +4.3%) |
| NRL handicap | 1,121 | +2.8% | +0.3% (-5.3% to +5.9%) |
| NRL total | 1,089 | +3.4% | +0.9% (-4.7% to +6.5%) |
| Head to head, NRL + NRLW | 1,360 | -2.4% | -4.0% (-7.9% to 0.0%) |

**Closing line as a forecast compared with the model** (same games; `closing_line_summary.csv`).

| | games | closing line MAE | model MAE (mean / median) | closing RMSE | model RMSE |
|---|---:|---:|---|---:|---:|
| NRL margin | 1,223 | **13.76** | 14.28 / 14.26 | **17.54** | 18.38 |
| NRL total | 1,222 | **10.55** | 10.73 / 10.73 | **13.07** | 13.36 |
| NRLW margin | 119 | **12.69** | 13.53 / 13.49 | **15.75** | 16.35 |
| NRLW total | 135 | **9.99** | 10.22 / 10.32 | **12.30** | 12.62 |

* **Head to head.** The market's head-to-head probability has a Brier score of 0.2062, against the model's 0.2170.
  Both are close to calibrated in the middle deciles. Both overrate the heaviest favourites: 0.84 predicted against
  0.78 observed for the market, and 0.84 against 0.78 for the model.
* **Draws.** The test ran 1,920,000 bootstrap draws, recorded in `closing_line_summary.csv`. `simulation.json` is
  unchanged.

**Verdict.** The model does not beat the closing line. Its margin and total forecasts are clearly worse than the
closing line's on the same games: NRL margin MAE is 14.28 against 13.76, and total MAE is 10.73 against 10.55. Its
probabilities at the market's own line score worse than a coin flip. Over 2,699 NRL and NRLW line picks its side wins
52.5% (50.6% to 54.4%). That interval includes the 52.38% break-even and sits below the 52.9% needed at real exchange
prices after commission. The return after commission is +0.3%, with an interval from -3.7% to +4.3%. The only
positive pocket, NRL and NRLW totals, comes from a lean towards the under in years when unders paid, and it
disappeared from 2023. Larger model edges win less often, not more. The closing line knows what the model does not
(team lists, injuries, rested players, weather), so this model should not be used to bet against closing prices. Its
use is as a prior where no market exists, and as a check on stale or opening lines.

**Limits of this test.**
* Only NRL and NRLW from 2021 are covered. No Super League, NSW Cup, QLD Cup, State of Origin or internationals.
* Exchange prices 1 minute before the start stand in for bookmaker closing lines.
* NRLW ladders are thin: many games have one line and few have tight prices.
* About 12% of the 2,699 picks (323) have no executable price and are left out of the return.
