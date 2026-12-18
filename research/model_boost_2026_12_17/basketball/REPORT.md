# Basketball model boost · 17 December 2026

**Research only.** This report covers handicap, winner and total for the full game including overtime. Every number below comes from tests on games the model had not seen (walk-forward, out of time). No bookmaker price, odds or closing line was read, stored or used. The owner's own logged lines were used only for the final book-line test, and only after the model was fixed.

**Bottom line.** The new model beats the repository's current approach on every summary measure, across about 105,000 held-out games from 2016 to 2026. Against the owner's logged lines it won 55.9% of decided picks (193 of 345). The 95% interval is 50.7% to 61.1%, and its lower end is below the 52.38% break-even. **This does not show that the model beats the sportsbooks.**

## Data used

The table has 216,598 games from 2002 to 15 December 2026. Of these, 150,761 fall in the 15-year window from 16 December 2011 to 15 December 2026. Earlier seasons only warm up the ratings. Built by `data.py`, with a receipt (URL, SHA-256, size, time) for each of the 380 downloads. Full table: [results/data_rows.csv](results/data_rows.csv).

| Source | Competitions | Games (window) |
| --- | --- | ---: |
| sportsdataverse-data GitHub releases (ESPN-derived schedules and team boxes) | NBA, NCAA Division I men, WNBA | 112,192 |
| ESPN site API month scoreboards (owner override) | NBL Australia from October 2022 | 788 |
| api-live.euroleague.net v2 | EuroLeague, EuroCup | 7,500 |
| Gap-fill rows (`combined.csv`, fit_allowed = 1, one source per competition-year) | 27 others: NBL to 2020, LKL, NKL, ABA, Israel, Korisliiga, China NBL, LNBP, WNBL, FIBA qualifiers, EuroLeague Women and more | 30,281 |

NBA Cup games stay in the NBA, flagged by stage. The gap-fill "NBA Cup" rows were dropped because they duplicate those games. Team box scores (possessions and 3-point attempt rate) cover only the NBA, NCAA and WNBA, and enter a game's inputs only after the day of that game.

**Gaps:**
- NBL Australia for 2020-21 and 2021-22: ESPN starts in October 2022 and the gap-fill rows stop in 2020.
- Liga ACB after 2019, and LBA and the Greek league after 2020.
- NBA preseason after 2024.
- No B.LEAGUE or KBL history at all. The B.LEAGUE site serves one day per page with Japanese short names, which was too slow to collect in this run.

## Models tried (walk-forward only)

1. **Baseline: the current approach, rebuilt on this data.** These are the engine.py features: rolling 18-game means of points for and against, margin, absolute margin and wins, a logistic Elo step of 0.20, rest counts and league means. A ridge regression (alpha 120) is refit each 1 January. Box fields are left out because they don't exist for most competitions, and the distribution is a normal with the earlier-year residual spread for each competition. Both changes are simplifications of the original, so this is a close reproduction, not an exact copy.
2. **Score ratings** (`model.py: ScoreRater`). Each team has an attack and a defence rating in points within its competition pool, and each competition has its own scoring level and home edge. The update step is large early in a season and shrinks as games are played. Part of each rating carries into the next season, and new teams start from a prior learned for each pool. NBA preseason updates the NBA ratings at a quarter weight. Hyper-parameters were chosen separately for the NBA, NCAA, WNBA and other leagues by coordinate search on games **before 2016 only** ([log](results/tuning_log.csv)).
3. **Context and gradient boosting.** All inputs are lagged:
   - the rating forecast, from three update speeds (×1, ×2.5, ×0.4)
   - rest days, back-to-backs, games in the last 7 days and consecutive road games
   - games played this season and in total
   - form (the residual trend)
   - average pace and 3-point rate from earlier box scores
   - the competition's scoring level, home edge and size, plus a playoff flag and the month

   HistGradientBoosting is fitted on the rating model's errors, for margin and for total, and refit each 1 January on the 12 previous years.
4. **Tested and rejected:**
   - Adding the fast and slow rating speeds changed little: −0.002 points of margin error, which is noise. They are kept because they cost nothing.
   - A blend with the baseline gained only 0.004 MAE.
   - Platt recalibration on earlier years gave a −0.0004 log loss gain near a line but worsened the threshold grid, so it was dropped.

**Winner:** the ratings plus gradient boosting (3). Margin and total come from a Monte Carlo of earlier-year standardised errors, kept as joint pairs (described below).

## Walk-forward results, 2016–2026, same 105,517 games ([point metrics](results/point_metrics.csv), [by year](results/point_metrics_by_year.csv))

| Group | Games | Margin MAE: current → new | Total MAE: current → new | Margin RMSE: current → new |
| --- | ---: | --- | --- | --- |
| All | 105,517 | 9.92 → **9.74** | 13.93 → **13.68** | 12.69 → **12.46** |
| NBA (incl. preseason) | 14,597 | 10.75 → **10.67** | 14.89 → **14.68** | 13.72 → **13.62** |
| NCAA D-I men | 63,052 | 9.40 → **9.20** | 13.73 → **13.42** | 11.98 → **11.70** |
| Other leagues | 25,223 | 10.71 → **10.55** | 13.94 → **13.77** | 13.74 → **13.52** |
| WNBA | 2,645 | 10.03 → **9.94** | 13.43 → 13.59 (worse) | 12.77 → **12.59** |

The new model's margin error and its total error were both lower in all 11 test years. Of the 20 competitions with at least 300 test games, margin error was lower in 18 and total error in 18. Margin error was higher in Korisliiga and the women's international friendlies. Total error was higher in the WNBA and the Czech women's league.

Probability scores were measured on the same games, with lower being better ([prob_metrics.csv](results/prob_metrics.csv)):

| Event set | Log loss: current → new | Brier: current → new |
| --- | --- | --- |
| Margin, fixed grid (−9.5 … +9.5 and winner) | 0.5181 → **0.5107** | 0.1742 → **0.1715** |
| Total, grid (competition mean ±0.5, ±5.5, ±10.5) | 0.5866 → **0.5763** | 0.2010 → **0.1968** |
| Margin, at a line set from the current model's own forecast | 0.6928 → **0.6818** | 0.2498 → **0.2444** |
| Total, at a line set from the current model's own forecast | 0.6931 → **0.6819** | 0.2500 → **0.2444** |

**Calibration** ([calibration.csv](results/calibration.csv)):
- On the grid, each decile's observed rate is within 1 percentage point of its stated probability, except the top total deciles (0.937 stated, 0.910 observed).
- At a line set from the current model's own forecast, the new model is **over-confident**: 0.636 stated, 0.609 observed; 0.831 stated, 0.780 observed. When the line already holds information, the model's departures from 0.5 should be shrunk by about 0.82. Real book lines hold more information than the current model, so the over-confidence against them is larger. The book-line Brier of 0.265, above the coin's 0.25, shows this.

## Monte Carlo

For every held-out game, 1,024 draws were taken of standardised (margin, total) errors from earlier years of the same class of competition, kept as joint pairs. Each draw was scaled by that game's spread and rounded to whole points. The spread is set by competition, shrunk toward the class, and widened early in a season. That is **108,049,408 simulated games** ([simulation.json](results/simulation.json)). The simulated probabilities agree with the exact empirical-CDF probabilities to within 0.0007 log loss. The book-line result adds a game-cluster bootstrap of 100,000 resamples and a 20,000-shuffle permutation test.

## Book-line test (final exam, never tuned on) ([book_line_test.csv](results/book_line_test.csv), [rows](results/book_line_predictions.csv))

There are 710 basketball rows in BOOK_LINES.csv. Of these, 686 are full-game handicap, winner or total rows with a WIN or LOSS result, from 155 games between 31 July and 16 December 2026. Each probability uses only games dated before that game, with the GBM and spread tables fitted before 1 January 2026.

| Subset | Picks with p > 0.5 | Hit rate | Wilson 95% | Picks with p − 0.5 ≥ 0.05 | Hit rate | Wilson 95% |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| All rows | 345 | 55.9% | 50.7–61.1% | 269 | 56.9% | 50.9–62.7% |
| Both teams and competition known | 261 | 57.5% | 51.4–63.3% | 198 | 59.1% | 52.1–65.7% |
| Handicap | 156 | 57.1% | 49.2–64.6% | 120 | 57.5% | 48.6–66.0% |
| Total | 173 | 54.9% | 47.5–62.1% | 133 | 56.4% | 47.9–64.5% |
| NBA | 66 | 53.0% | 41.2–64.6% | | | |

- **Brier against the result:** 0.2646, worse than a coin's 0.25. The probabilities are too far from 0.5 against real lines.
- **Uncertainty:** the game-cluster bootstrap interval for the all-rows hit rate is 49.9% to 61.9%. 87% of resamples sit above 52.38%.
- **Permutation test** (shuffled probabilities): p = 0.002. The model's side choices carry some information, but that is a test against 50%, not against the 52.38% break-even.
- **Where the hits come from:**
  - 37 of 47 NBL picks won (78.7%). This is a small, clustered sample with several lines per game.
  - NBA 53.0%, WNBA 51.5% and NCAA 44% are at or below break-even.
  - 63 rows from competitions with no history (B.LEAGUE, KBL) used a generic prior and won 50.8%.
- **Verdict:** no subset has a Wilson lower bound above 52.38%. The closest is known teams with p − 0.5 ≥ 0.05, at 52.1%. The edge rests on one small league. **Not shown to beat the books.**

## Using it

`predict.py` reads only the committed files in `params/`:
- `models.json.gz`: the GBM trees as plain arrays, the spread tables and the error quantile tables
- `state_final.json.gz`: ratings as of 15 December 2026
- `state_snapshot.json.gz` plus `recent_games.csv.gz`: these replay the ratings from 1 July 2025, and `as_of` dates from 1 January 2026 use the GBM fitted before 2026
- `team_ratings_2026-12-15.csv`: the ratings in readable form

```python
from predict import predict          # run from this folder, or add it to sys.path
from ml.one_chat_ops import parse_message, contracts_for
g = parse_message(text); rows = predict(g, contracts_for(g))      # p, p_push, basis per contract row
```

`python predict.py request.txt [as_of]` prints the rows for the first basketball block. On the owner's example (Spurs @ Raptors, 17 Dec) it gives Spurs by 5.1 (sd 14.3) and a total of 223.7 (sd 18.5). That makes Spurs −2.5 0.577 and Over 217.5 0.634.

Integer lines report `p_push` separately. Winner rows are conditional on a decision, since overtime leaves no ties. An unknown team or competition falls back to the competition or generic prior with a wider spread, and the basis says so.

Run the tests with `python -m pytest research/model_boost_2026_12_17/basketball/tests -q` (5 pass). They check the owner example, the integer and winner lines, the fallback, a leakage check and a replay check. The leakage check changes every game on or after `as_of` and confirms the prediction does not move. The replay check confirms that the snapshot plus replay reproduces the committed state.

Rebuild with `python data.py` (private raw/tables), then `python validate.py tune | fit ext | eval ext | export ext | book ext`.

## Limits and honesty notes

- **No lineup, injury or rest-decision information.** This is the main reason the NBA error (10.67) is still well above what market lines achieve. None was invented.
- **One choice used test-period information.** The WNBA scoring-level step (`a_mu`) was reset to the NBA value after the first fit showed WNBA totals were poor. That uses 2016+ information for one parameter in a small league. WNBA totals are still worse than the current approach.
- **Gap-fill data quality varies.** Gap-fill competitions come from many sources (Wikipedia, news, national federations). Neutral-site flags are often missing, so the default home edge applies.
- **Team names and leakage in the book test.** Team-name matching for the book test used the final team list. This affects only which entity is picked, never any result.
- **Reproduction is approximate.** The baseline here is a reproduction on this data, not the repository's exact fit, which used box fields and a nearest-neighbour outcome archive.

## Closing-line test (18 December 2026)

**Research only. Evaluation only.** On 18 December 2026 the owner allowed historical closing lines and their prices to be downloaded for testing ("Sure"). The model, its parameters and every result above are unchanged: the test reads the walk-forward fold predictions already made by `validate.py fit ext`, and no line entered any fit, prior or choice. Raw line files stay private in `~/sports_private_data/model_boost_2026_12_17/basketball/closing/`. Only summary tables are in this folder. Code: [closing.py](closing.py) (`python closing.py download`, then `python closing.py test`).

**Bottom line.** Against bookmaker closing lines the model does not win. Over 41,886 games from January 2016 to 15 December 2026, its side won 50.4% of decided handicap and total bets (95% interval 50.1% to 50.8%), well below the 52.38% break-even. Flat betting at the closing prices lost 3.7% per bet (interval −4.4% to −3.1%). The closing line is also the better forecast. Its margin error is 9.27 points against the model's 9.55, and its total error is 13.62 against 13.90.

### What was tested

- **Predictions.** Each game uses its own year's fold prediction: ratings use only earlier games, and the GBM was refit each 1 January on earlier years. The error spread and shape come from out-of-time errors in the six earlier years, as in `validate.evaluate`. Pushes on whole-number lines are separated out, and probabilities are conditional on a decision. A fold prediction existed for every 2016–2026 game, so no re-run was needed.
- **Monte Carlo check.** 167,684,000 simulated scores (2,000 per game and market) agree with the exact probabilities to within 0.009 on average. That gap is the expected sampling noise. The draw count is in [closing_line_summary.csv](results/closing_line_summary.csv), section `monte_carlo`. `simulation.json` was left unchanged.
- **Uncertainty.** Return intervals come from a game-level bootstrap with 20,000 resamples.

**Sources** (precedence when a game has two: SBR, then ESPN, then the GitHub mirror):

| Source | What it holds | Prices | Games matched |
| --- | --- | --- | ---: |
| sportsbookreviewsonline.com archive (original) | NBA closing spread, total and moneyline, Jan 2016 – 16 Jan 2023; NCAA D-I men to Apr 2021 | Moneylines only; spread and total priced at −110 | NBA 9,061; NCAA 25,614 |
| ESPN site API pickcenter (owner override of robots) | DraftKings open and close with prices, from late Nov 2025 to 15 Dec 2026 | Yes | NBA 1,454; WNBA 354; NCAA 1,957 (seeded random sample of 2,500 games, to keep to 1 request/second) |
| GitHub mirror kyleskom/NBA-Machine-Learning-Sports-Betting `OddsData.sqlite` (**workaround**) | NBA lines Jan 2023 – 7 Jan 2026, FanDuel lines collected from the SBR scoreboard | Moneylines only; −110 assumed | NBA 3,481 |

aussportsbetting.com (NBA, NBL) answered with a Cloudflare challenge. It was not used, and no way round it was tried.

### Matching

Games were matched on competition and date (±1 day). Team names were matched through an explicit alias table:
- **NBA:** a hand-written franchise table in `closing.py`.
- **NCAA:** a table of 413 names, derived only from games whose date and both final scores agree.
- **ESPN rows:** matched directly on the ESPN game id.

Match rates:
- SBR NBA: 100% in every season.
- SBR NCAA: 99.2% to 100% by season. The 16 unmatched games in 2016-17 and 46 in 2018-19 are mostly against non-D-I teams.
- Mirror: 99.6% to 100%.
- ESPN: 100%.
- Source scores agree with the model table's scores in 99.9% of matched games.

One source check, which uses neither the model nor the results, removed 282 SBR spreads whose favourite contradicted their own moneylines. These include all NCAA spreads from 22 and 29 February 2020, whose signs are swapped in the workbook.

| Competition | Games matched | Model games with a line |
| --- | ---: | --- |
| NBA | 13,991 | 99.8% from Jan 2016 to 15 Dec 2026, except 2023-24 at 94.9% (its late playoffs are missing) |
| NCAA D-I men | 27,541 | 67–92% of 2015-16 to 2020-21; about 23% of 2025-26 and of 2026-27 so far (sample); 0% for 2021-22 to 2024-25 |
| WNBA | 354 | 2026 only |

**Not tested (no closing source found or allowed):**
- NCAA 2021-22 to 2024-25
- WNBA before 2026
- NBA preseason
- NBL Australia (aussportsbetting blocked; ESPN carries no NBL odds)
- EuroLeague, EuroCup and all gap-fill leagues

**Source agreement.** The sources agree only loosely on the same games:
- SBR and the mirror, 660 games: identical spread 54%, within one point 91%.
- ESPN and the mirror, 302 games: identical spread 41%, within one point 71%.

The mirror is therefore a different book or a different time, not a certified close, and its results are also shown separately in [closing_line_test.csv](results/closing_line_test.csv).

### Hit rate of the model's side against the close (decided bets; Wilson 95% interval; break-even 52.38%)

| Competition and market | All picks (p > 0.5) | p − 0.5 ≥ 0.03 | p − 0.5 ≥ 0.05 | p − 0.5 ≥ 0.08 |
| --- | --- | --- | --- | --- |
| All, handicap | 40,927: 50.3% (49.8–50.7) | 50.2% (49.7–50.8) | 50.4% (49.8–51.1) | 50.6% (49.9–51.4) |
| All, total | 41,383: 50.6% (50.1–51.0) | 50.9% (50.3–51.5) | 51.3% (50.7–52.0) | 51.1% (50.3–52.0) |
| NBA, handicap | 13,771: 49.9% (49.1–50.7) | 49.8% (48.8–50.7) | 49.6% (48.6–50.7) | 50.3% (49.0–51.5) |
| NBA, total | 13,833: 49.2% (48.4–50.1) | 49.0% (48.1–50.0) | 49.3% (48.2–50.4) | 49.3% (47.9–50.6) |
| NCAA, handicap | 26,802: 50.5% (49.9–51.1) | 50.5% (49.8–51.2) | 50.9% (50.1–51.7) | 50.9% (49.9–51.9) |
| NCAA, total | 27,196: 51.2% (50.6–51.8) | 51.9% (51.2–52.6) | **52.6% (51.7–53.4)** | 52.4% (51.2–53.5) |
| WNBA, handicap | 354: 49.7% (44.5–54.9) | 50.2% (44.2–56.2) | 50.0% (43.3–56.7) | 50.3% (42.4–58.2) |
| WNBA, total | 354: 52.8% (47.6–58.0) | 50.3% (44.7–56.0) | 50.4% (44.3–56.5) | 53.3% (46.3–60.1) |

- **No row has a lower bound above 52.38%.** The only row whose point estimate is above break-even is NCAA totals at p − 0.5 ≥ 0.05: 52.6%, with a lower bound of 51.7%. That row is one of many looked at. On the 1,095 real-priced ESPN NCAA totals in 2025–26 the same rule won 52.1% and lost 0.7%.
- **Brier against the result:** 0.257 overall, against the coin's 0.25 (NBA 0.261, NCAA 0.256, WNBA 0.266). The probabilities are still too far from 0.5 against market lines.

### Return at closing prices (flat 1-unit stakes; game-bootstrap 95% interval)

Spread and total bets from SBR and the mirror are priced at −110, because those sources give no prices. ESPN bets use DraftKings' own closing prices.

| Bets | Return per bet |
| --- | --- |
| All handicap and total bets, p > 0.5 (83,468) | **−3.7%** (−4.4% to −3.1%) |
| NBA, all | −5.3% (−6.4% to −4.2%) |
| NCAA, all | −2.9% (−3.7% to −2.1%) |
| NCAA totals, p − 0.5 ≥ 0.05 | +0.4% (−1.2% to +1.9%) |
| ESPN only (real prices), NBA handicap / total | −6.5% (−11.4% to −1.5%) / −4.7% (−9.6% to +0.2%) |
| Moneyline where model beats no-vig close, all (41,352) | −3.7% (−4.9% to −2.4%) |
| Moneyline, NBA | −2.4% (−4.9% to +0.1%) |
| Moneyline, NCAA | −4.3% (−5.8% to −2.8%) |

### The closing line as a forecast (same games)

| Competition | Margin MAE: close vs model | Total MAE: close vs model | Winner Brier: no-vig close vs model |
| --- | --- | --- | --- |
| All (41.6k / 41.9k games) | **9.27** vs 9.55 | **13.62** vs 13.90 | **0.189** vs 0.195 |
| NBA | **10.22** vs 10.60 | **14.23** vs 14.66 | **0.206** vs 0.215 |
| NCAA D-I men | **8.77** vs 9.00 | **13.30** vs 13.48 | **0.180** vs 0.184 |
| WNBA 2026 | **9.85** vs 10.14 | **14.78** vs 16.79 | **0.199** vs 0.209 |

**Does the model add anything to the line?** This was tested by regressing the line's error (result minus line) on the model's distance from the line, game by game:
- NBA margin: slope 0.03 (se 0.03). NBA total: −0.09 (se 0.04). The model adds nothing to the NBA close.
- NCAA margin: 0.09 (se 0.03). NCAA total: 0.19 (se 0.03). This is a small but measurable amount of extra information, mostly in totals. After the vig it does not reach the break-even.

**The market as reference:**
- Home teams covered 50.0% of closing spreads, favourites 50.1%, and overs 50.0%.
- On the moneyline, the no-vig closing probabilities track the results by decile ([closing_line_summary.csv](results/closing_line_summary.csv), section `market_calibration_winner`).

### Verdict

Measured against real closing lines over eleven years and about 42,000 games, the model does not beat the sportsbooks:
- In the NBA its picks win less than half the time, and in all leagues it loses between 2% and 6% per bet at closing prices.
- The closing line forecasts margins, totals and winners better than the model in every competition tested.
- The only trace of an edge is in NCAA totals, where the model's view adds a little information beyond the close. Even there the hit rate (52.6% at the stronger picks) does not clear the 52.38% break-even with any confidence, and the same rule was flat on 2025–26 real prices.

The earlier 55.9% on the owner's logged lines does not hold up on this much larger and harder test.

### Limits

- **Assumed prices.** SBR and mirror spreads and totals are priced at −110, because those sources carry no prices. Real closing prices are often −105 to −115.
- **The mirror is not a certified close.** Its lines are FanDuel lines collected from a scoreboard.
- **ESPN coverage is short.** ESPN closes begin only in late November 2025.
- **The NCAA 2025–26 part is a sample.** It is a seeded random 2,500-game sample of the season.
- **NCAA name matching was derived from the results.** The NCAA alias table came from score-matched games, which uses results, but only to identify teams. Spread signs never depended on the model.
