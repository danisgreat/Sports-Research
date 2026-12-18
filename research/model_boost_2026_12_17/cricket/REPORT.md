# Cricket model boost · 17 December 2026

**Research only.** This report doesn't change any card, rank, baseline or settlement. No bookmaker price is read or stored. The only lines used are the owner's own logged lines, and they are used to evaluate the model, never to fit or select it.

## The short answer

- The new model beats the repository's current approach on every cricket target in out-of-time testing. For a T20 first innings at 20 overs, the mean error falls from 26.0 to 24.8 runs. The Brier score on lines near the typical score falls from 0.181 to 0.169.
- The probabilities are well calibrated: every T20 decile is within about one point.
- **The test against book lines is not proven.** On 112 of the owner's logged cricket lines (48 games), the side the model favoured won 68 times (60.7%). The 95% interval is 51.5–69.3%, and its lower end is below the 52.38% needed to break even at 1.91. Always taking the under would have won 57.1% of the same contracts. With the evidence so far, the model can't be said to beat the book.

## Data

- **Source.** [Cricsheet](https://cricsheet.org/) `all_json.zip` (Open Data Commons Attribution License), with Last-Modified 16 Dec 2026 20:59 GMT. The SHA-256 is in the private `receipts.json`. Ball-by-ball data gives every settlement directly: runs at the end of any over, and the full innings at 20 or 50 overs or all out.
- **Size.** 23,621 matches gave 40,502 innings in T20 (T20Is and leagues), the Hundred, ODI and domestic one-day cricket. Of these, 19,154 are settled first innings, and 17,767 of them fall between 2012 and 2026. There are 39,962 early-overs rows from both innings and 426,313 player-match lines.
- **Rows by competition and year** are in [results/data_rows.csv](results/data_rows.csv). The largest competitions in 2012–2026, counted as first innings:

  | Competition | Innings | Competition | Innings |
  |---|---:|---|---:|
  | Men's T20I | 3,519 | Women's T20I | 2,209 |
  | Men's ODI | 1,529 | T20 Blast | 1,481 |
  | IPL | 977 | SMAT | 808 |
  | BBL | 620 | WBBL | 517 |
  | CPL | 453 | PSL | 345 |
  | Hundred Men / Women | 191 / 183 | ILT20 | 163 |
  | SA20 | 123 | MLC | 104 |

- **Which innings count.** A first innings counts if it ran the full allocation or ended all out in a match that wasn't reduced. An early-overs score counts if the over was reached, or the side was all out before it, which settles at the final score.
- **What is missing.** Cricsheet withholds matches involving the Afghanistan men's team and the Afghanistan Premier League. Those games can't be priced from this source.

## Model ([model.py](model.py))

One pass through the innings in date order builds the inputs. A game on day D sees only innings dated before D. Every input is relative to the competition's current scoring level, so it carries across eras of rising scores:

- **Scoring level.** The competition's weighted first-innings total and early-overs runs, the same for its format-and-gender family, and a fast-minus-slow trend that tracks inflation.
- **Venue.** A shrunk relative residual at the ground.
- **Team ratings.** Opponent-adjusted batting and bowling ratings for the total and for the early overs. These update like Elo. Early overs from the second innings also update the early-overs ratings. Second-innings scoring pace is a further input.
- **Players.** Strength of each side's last known team sheet, never the game's own XI:
  - batting runs and dismissals per ball, relative to the competition the runs came in;
  - bowling economy and wickets per ball;
  - the usual top three's early-overs strike rate, and the main early-overs bowlers' economy.
- **Context.** How familiar each side is with the city, as a home proxy, plus rest days.
- **Renamed franchises keep one history.** Examples are Manchester Originals to Manchester Super Giants and Kings XI Punjab to Punjab Kings.

The online settings, such as half-lives and shrinkage, were chosen on 2012–2017 only (`tune_online.json`, private).

**Mean models.** These were refitted every 1 January from 2012 to 2026 and choose between five candidates on 2012–2017:

- ridge;
- ridge on the target relative to the competition level;
- gradient boosting on the residual of the multiplicative naive estimate;
- two averages of ridge and gradient boosting.

| Target | Winner | Rows in final fit |
|---|---|---:|
| T20 / Hundred 20-over total | ridge + gradient boosting average, relative to level | 14,284 |
| T20 runs after over 6 (Hundred: 25 balls) | same | 29,446 |
| ODI total | same | 4,857 |
| ODI after over 10 / 5 | ridge | about 10,500 each |
| T20 overs 4, 5, 8, 10, 12, 15; ODI overs 15–40 | relative ridge (not compared) | |

The early-overs models are fitted on both innings, with a flag for the chasing side. In 2012–2017 that beat a fit on first innings only: 9.12 against 9.17 runs for T20, and 9.62 against 9.73 for ODI.

**Distribution.** Residuals of earlier years' out-of-time predictions, scaled by sd = a + b·mean, keep their empirical shape. They are smoothed, and integer lines push.

**Named side bats second** ([simulate.py](simulate.py)):

- The defending total is drawn from the batting-first model of the other side.
- The chaser's unconstrained innings is drawn from the batting-first model plus a chase shift, with a correlation ρ between the two.
- If the chaser passes the target, its innings ends at the target plus the empirical overshoot.
- The shift and ρ were chosen on 2012–2017. The result was +10 runs; ρ is 0 for T20 and 0.15 for ODI.

## Walk-forward results compared with the current approach

**What the baseline is.** [baseline.py](baseline.py) reproduces `ml/sport_models/engine.py` for cricket on the same innings:

- window-12 batting and bowling histories within each competition and window-200 league means;
- ridge with alpha 120;
- engine.distribution's kernel archive of earlier (projection, outcome) pairs.

The repository's dedicated `t20_scale` fit needs its private `ml.sport_models` tables and wasn't re-run. Its published four-way Brier uses a different event grid and isn't comparable to these numbers.

**How the lines were set.** Brier and log loss are for P(Y > line) at five lines per innings. The lines are the competition's mean over its previous 100 innings (lagged), plus 0, ±0.5 and ±1 typical sd.

| Target, 2016–2026 | Innings | MAE baseline → new | Brier baseline → new | Log loss baseline → new |
|---|---:|---|---|---|
| T20 total | 9,889 | 26.00 → **24.77** | 0.1811 → **0.1691** | 0.5415 → **0.5097** |
| T20 after 6 overs | 10,378 | 9.67 → **9.41** | 0.1929 → **0.1822** | 0.5698 → **0.5421** |
| ODI total | 2,717 | 50.62 → **49.79** | 0.1834 → **0.1767** | 0.5467 → **0.5294** |
| ODI after 10 overs | 2,982 | 10.55 → **10.34** | 0.2052 → **0.1976** | 0.5983 → **0.5798** |
| ODI after 5 overs | 2,991 | 6.62 → **6.54** | 0.1679 → **0.1631** | 0.5099 → **0.4962** |

- **Years untouched by any choice.** For 2018–2026, the T20 total goes from 26.22 to 24.94 runs and from a Brier of 0.1816 to 0.1692. The gains hold.
- **Biggest gains.** These are in internationals. For the Men's T20I total, Brier goes from 0.1826 to 0.1652. For the Women's T20I total, it goes from 0.1707 to 0.1445. SMAT and CPL also gain clearly ([results/by_competition.csv](results/by_competition.csv)).
- **Domestic leagues.** In the T20 Blast, BBL, PSL, Super Smash and the Hundred, the result is a tie or a small gain. This matches the repository's own T20 work.
- **Calibration** ([results/calibration.csv](results/calibration.csv)). Each T20 decile is within about one point. For example, a predicted 0.751 came in at 0.747, and 0.150 at 0.154. In the ODI over-10 lowest decile, the model under-forecast: a predicted 0.07 came in at 0.10.
- **Named side chases** ([results/chase.csv](results/chase.csv)). Over 11,232 T20 innings, Brier is 0.153. Treating the chaser as if it batted first gives 0.195.
- **Small effects tested and kept.** Each part's settled effect was small in 2012–2017: venue, team ratings, last team sheet, early-overs player rates, and city familiarity.
- **Tested and dropped.** A per-competition bias correction based on recent residuals didn't help.

## Monte Carlo ([results/simulation.json](results/simulation.json))

There were **368,238,000 draws** in total, from seed 20261217:

- **Joint draws: 251.8 million.** Every 2016–2026 first innings got 8,000 paired draws of early overs and full innings. The Monte Carlo agrees with the analytic P: the Brier scores were 0.21823 and 0.21822. Drawing the early overs and the full innings together beats drawing them independently: the four-way Brier is 0.635 against 0.669 for T20, and 0.679 against 0.694 for ODI.
- **Chase simulation: 92.0 million.**
- **Book-line work: 24.4 million.** This covers 20,000 chase draws per contract and a 20,000-resample bootstrap over cards.

## Book-line test ([bookline.py](bookline.py), [results/book_lines_summary.json](results/book_lines_summary.json))

**How rows were covered.**

- BOOK_LINES.csv has 307 cricket rows.
- These were left out:

  | Rows | Reason |
  |---:|---|
  | 16 | Test matches |
  | 5 | Match-winner rows |
  | 54 | Game not found unambiguously in Cricsheet: Afghanistan matches are withheld, plus some European T20 Premier League and same-day double-headers |
  | 8 | The card's recorded result contradicts the Cricsheet innings, so it is probably a different meeting of the same sides |

- After removing duplicates, **112 contracts in 48 games** remain: 55 team totals and 57 early-overs lines.
- Each probability uses only the walk-forward model of that year and innings dated before the game.

**The primary measure is the pre-toss probability.** The batting order is unknown when a line is set, so this is the average of the named side batting first and chasing.

| Side the model favours | Won / n | Hit | Wilson 95% | Card bootstrap 95% |
|---|---:|---:|---|---|
| All contracts | 68 / 112 | 60.7% | 51.5–69.3% | 52.0–68.9% |
| \|p − 0.5\| ≥ 0.03 | 62 / 97 | 63.9% | 54.0–72.8% | 54.6–72.7% |
| \|p − 0.5\| ≥ 0.05 | 53 / 85 | 62.4% | 51.7–71.9% | 52.4–71.8% |
| \|p − 0.5\| ≥ 0.08 | 47 / 75 | 62.7% | 51.4–72.7% | 52.0–72.5% |
| Team totals only | 30 / 55 | 54.5% | 41.5–67.0% | |
| Early overs only | 38 / 57 | 66.7% | 53.7–77.5% | |

- **Brier.** The pre-toss Brier is 0.2405, against 0.25 for a coin flip.
- **Using the request's convention.** If the named side is assumed to bat first, the model hits 66 of 112 (58.9%), with an interval of 49.7–67.6%.
- **Using the actual batting order.** This also hits 66 of 112.

**What this means.**

- In the main row, the interval's lower end is below 52.38%. The book is not shown to be beaten.
- The ≥0.03 row clears 52.38%, but it is one of 12 rows tested across three probability types and four thresholds. The test is clustered in 48 games, mostly the Hundred and the 2026 European T20 Premier League.
- The under won 57.1% of these contracts, and the model favoured the under 73% of the time. Much of the hit rate may be that lean rather than skill.
- This test was never used to tune anything. It needs many more logged lines before a claim can be made.

## Use

From the repository root, use PowerShell or any shell:

```
python research/model_boost_2026_12_17/cricket/predict.py request.txt [--venue "Sheikh Zayed Stadium, Abu Dhabi"] [--as-of 2026-12-13]
python -m pytest research/model_boost_2026_12_17/cricket/tests -q
```

**What `predict(game, contracts, as_of=None)` returns.** It takes the dicts from `ml.one_chat_ops.parse_message` / `contracts_for`. Each contract gets these fields:

- `p` is **conditional on the named side batting first**.
- `p_if_chasing` and `p_pre_toss` (a coin-toss order) are also given.
- `p_push` and `p_push_if_chasing` are given for integer lines.
- `basis` says what was used, including any unknown team or competition. An unknown team gets a competition-level prior.

**Owner's example** (MI Emirates v Dubai Capitals, ILT20, 13 Dec 2026, Abu Dhabi), replayed with `--as-of 2026-12-13`, so the state is built from innings to 12 Dec only:

| Line | Batting first | Chasing | Pre-toss |
|---|---:|---:|---:|
| Over 176.5 at 20 overs | 0.469 | 0.240 | 0.355 |
| Over 54.5 at 6 overs | 0.302 | 0.350 | 0.326 |

MI Emirates batted first and made 45 after 6 and 140/9. Both unders won.

**Files.**

- The committed files run on their own: [params/model_params.json](params/model_params.json) (0.4 MB) and [params/state.json](params/state.json) (1.5 MB, ratings to 15 Dec 2026).
- A replay with `as_of` before 16 Dec 2026 also needs the private tables from `data.py` and `validate.py`. With them it rebuilds a leak-free state and uses that year's walk-forward model. The test changes every later result by 77 runs and checks that features don't move.
- To rebuild everything: `python data.py`, then `python validate.py --rebuild --refit` (about 15 CPU minutes on two processes), then `python bookline.py`.

## Limits

- **Not modelled:**
  - team news and the confirmed XI (the last team sheet stands in);
  - pitch reports, weather and dew;
  - the toss;
  - reduced-overs games, which aren't forecast;
  - super overs, which are excluded.
- **The Hundred.** Early runs are modelled at 25 balls. Other ball counts are scaled.
- **Other overs.** Overs outside the fitted list use the nearest fitted over, scaled, and the basis says so.
- **Venue.** The owner's message has no venue, so the venue effect is zero unless `--venue` is given.
- **Competition quality.** Player strength is relative to each competition's own rates. Players from weak competitions may be rated too high. The repository's `t20_scale` work solves this jointly and found it helps internationals.
- **Calendar 2026 is partly in sample.** The 2026 walk-forward model was fitted through 2025, and 2026 innings enter only through lagged inputs. The final parameters use everything to 15 Dec 2026.

## Closing-line test (18 December 2026)

**Research only, evaluation only.** On 18 December 2026 the owner allowed historical closing lines and prices to be downloaded for testing. Nothing below changed the model, its parameters or the results above. The model was chosen before this test was run. Raw files and the per-game joined table are private, in `~/sports_private_data/model_boost_2026_12_17/cricket/closing/`. Only summary tables are in this folder. Code: [closing.py](closing.py). It is re-runnable: it downloads the file if it is missing, then joins and tests.

### What could and could not be tested

- **The markets this model prices could not be tested.** These are a side's first-innings runs and runs after over 6 (or 10, or 25 balls). No public archive of closing lines for them was found. What was checked, on 18 December 2026:
  - aussportsbetting.com: refused this client with a 403.
  - Betfair historical data: login only.
  - Kaggle, GitHub and Hugging Face odds sets: none carry innings or powerplay lines.
  - OddsPortal, through the OddsHarvester scraper: no cricket odds table.
  - The Odds API and OddsPapi: historical data is paid only.

  So there is no closing first-innings or powerplay line to measure the model against. The closing line's own error (MAE) can't be compared with the model's error for these markets.
- **What was available is match-winner closing probabilities.**
  - Source: [Bet Better, "Cricket favourites 2023-2026"](https://betbetter.world/studies/cricket-favourites-2023-2026), CC BY 4.0, credit Bet Better (betbetter.world). The SHA-256 of the file is `488ceb1d…7f66`. The same file is on Mendeley Data (doi 10.17632/5mygfmbjsj.1), but that download sits behind a Cloudflare challenge and wasn't pursued.
  - Contents: 424 matches from 9 Jan 2023 to 27 Oct 2026, covering 250 men's ODIs, 22 men's T20Is (Sep–Oct 2026), 94 CPL games, 34 Hundred men's games and 24 Hundred women's games.
  - Each row gives the margin-free closing chance averaged over at least 3 bookmakers (about 8 on average). The **prices themselves are not given**. The source states an average bookmaker margin of 5.35%.
- **This test is NOT like-for-like.** The model isn't a match-winner model. Its implied P(win) comes from its own innings simulation (the chase model in simulate.py):
  - the side batting first posts T, drawn from its walk-forward total model;
  - the chaser's unconstrained innings U is drawn from its batting-first model plus the +10 chase shift, with correlation ρ (0 for T20, 0.15 for ODI);
  - the chaser wins if U > T. Ties (about 0.6% of draws) are excluded, as the data excludes ties.

  The model knows nothing about the toss result itself, team news, weather or Duckworth-Lewis-Stern (DLS) reductions.

### Join and out-of-time rules

- **Matching rule.** Each source row was matched on:
  - competition and gender;
  - date within ±1 day;
  - both team names, using an explicit alias table. The aliases are Antigua & Barbuda → Antigua and Barbuda Falcons, St Kitts & Nevis → St Kitts and Nevis Patriots, and Saint Lucia Kings → St Lucia Kings.
- **Match rate: 424 of 424 (100%).** Every competition-season matched in full, so there are no unmatched competition-seasons. All matches fell on the same date.
- **Checks.** The source's toss winner agreed with Cricsheet in 424 of 424 games, and its result in 424 of 424.
- **First version fixed before any result was read.** The first version didn't filter on gender, which left 4 CPL games ambiguous with the women's CPL double-header. It was fixed before any result was read.
- **Out of time.** Every probability uses:
  - the walk-forward total model of the game's year, fitted on earlier years only;
  - that year's residual distribution, built from earlier years' out-of-time residuals;
  - features from innings dated before the game day.

  No fold was missing, so nothing was re-run.
- **Which probability is primary.** The primary probability uses the actual batting order. The toss comes before the close, and the source says closing prices are usually set after the toss. A pre-toss version averages the two batting orders.
- **Monte Carlo.** There were 539,068,000 draws (seed 20262435):
  - 169.6 million for the win simulation, at 100,000 per game per batting order;
  - 369.5 million for the game bootstraps.

  `results/simulation.json` was left unchanged, as asked. The count is in `closing_line_summary.csv`.

### Results ([results/closing_line_summary.csv](results/closing_line_summary.csv), [results/closing_line_test.csv](results/closing_line_test.csv))

**Games used, by competition:** 250 ODI, 94 CPL, 34 Hundred men, 24 Hundred women and 22 T20I, for 424 in total.

**Accuracy.** Brier score: lower is better, and a coin flip scores 0.25. The last column is the model's Brier minus the closing line's, with a game-bootstrap 95% interval.

| Games | n | Model | Model, pre-toss | Closing line | Model − close (95%) |
|---|---:|---:|---:|---:|---|
| All | 424 | 0.2299 | 0.2334 | **0.2262** | +0.0037 (−0.0067 to +0.0140) |
| ODI | 250 | 0.2419 | 0.2409 | **0.2320** | +0.0099 (−0.0043 to +0.0237) |
| CPL | 94 | **0.2305** | 0.2373 | 0.2368 | −0.0062 (−0.0305 to +0.0186) |
| T20I | 22 | **0.1340** | 0.1414 | 0.1378 | −0.0038 |
| Hundred men | 34 | 0.2276 | 0.2407 | **0.2225** | +0.0051 |
| Hundred women | 24 | **0.1938** | 0.2144 | 0.2102 | −0.0164 |
| All except DLS-reduced games | 385 | 0.2266 | 0.2314 | **0.2252** | +0.0015 (−0.0095 to +0.0125) |

- **Log loss.** The model scores 0.650 and the close 0.642.
- **Favourites.** The closing favourite won 63.4% of games, and the model's favourite 58.7%.
- **How the two compare.** The model and the close correlate at 0.72, with a mean absolute gap of 0.094.
- **Does the model add information? Weakly.** A logistic regression of the result on both forecasts gives the close a weight of 0.61 (95% interval 0.22–1.05) and the model 0.50 (0.08–0.98). In this small sample, the model carries some information the close doesn't.

**Hit rates and returns.**

- No actual prices exist. "Fair" returns are at the margin-free closing chance (price = 1/p).
- "Avg book" is an approximate average bookmaker price: 1/(p × 1.0535).
- 95% intervals for returns are game bootstraps with 20,000 resamples.
- The 52.38% break-even belongs to a 1.91 line and doesn't apply to match-winner prices. It is shown only because the test format asks for it.

| Bet | Threshold | n | Hit | Wilson 95% | Market-expected hit | Return at fair price (95%) | Return at avg book (95%) |
|---|---|---:|---:|---|---:|---|---|
| Model's favourite | \|p−0.5\| ≥ 0 | 424 | 58.7% | 54.0–63.3% | 59.2% | −0.7% (−9.3 to +7.6) | −5.8% (−13.7 to +2.3) |
| Model's favourite | ≥ 0.03 | 362 | 61.3% | 56.2–66.2% | 60.1% | +2.4% (−6.5 to +11.3) | −2.8% (−11.3 to +5.6) |
| Model's favourite | ≥ 0.05 | 328 | 63.4% | 58.1–68.4% | 61.4% | +4.1% (−5.0 to +13.2) | −1.2% (−9.7 to +7.5) |
| Model's favourite | ≥ 0.08 | 258 | 64.7% | 58.7–70.3% | 63.3% | +2.8% (−7.0 to +12.4) | −2.4% (−11.7 to +6.9) |
| Model's side vs the close | edge ≥ 0 | 424 | 48.8% | 44.1–53.6% | 43.7% | +10.7% (−1.4 to +22.9) | +5.1% (−6.3 to +16.7) |
| Model's side vs the close | edge ≥ 0.03 | 342 | 47.7% | 42.4–53.0% | 42.5% | +10.7% (−2.9 to +24.4) | +5.1% (−8.0 to +18.3) |
| Model's side vs the close | edge ≥ 0.05 | 296 | 46.0% | 40.4–51.6% | 41.7% | +8.3% (−6.5 to +23.4) | +2.8% (−11.3 to +17.2) |
| Model's side vs the close | edge ≥ 0.08 | 221 | 45.2% | 38.8–51.8% | 40.6% | +10.2% (−7.3 to +28.2) | +4.6% (−12.1 to +21.6) |

- **Every return interval includes zero.**
- **Pre-toss, the returns shrink.** Taking the model's side against the close with batting order unknown returns +1.1% at the fair price (−11.1 to +13.6). So most of the apparent edge comes from knowing who bats first, which the close should also know.
- **By competition** (rows in the CSV), the pattern follows a known market bias rather than the model:
  - ODI favourites under-performed their price in this sample. Always backing the ODI underdog returns +15.6% at the fair price (−2.5 to +34.1), with no model.
  - The model's ODI favourites lose 12.2% (−22.7 to −1.4).
  - The model's CPL favourites return +13.7% (−5.4 to +33.0). However, always backing the CPL favourite returns a similar +13.6%.
- **Market calibration** is reasonable. Closing favourites priced 50–55% won 57%, 55–60% won 56%, 60–65% won 67%, 65–70% won 65%, 70–80% won 68%, and 80%+ won 93%. Across all games the price was 63.0% and the win rate 63.4%.
- **Closing-line MAE against model MAE.** This can't be computed: no closing first-innings or powerplay line exists. The model's first-innings total MAE on these 406 settled games is 42.0 runs, and there is no market figure to set against it.

### Verdict

- **The like-for-like test can't be run.** No public source holds closing lines for the first-innings runs or powerplay markets this model prices.
- **The only closing data found is match-winner.** It covers 424 ODI, T20I, CPL and Hundred games from 2023 to 2026, and all 424 were matched.
- **On that set, the closing price is the better forecaster.** Its Brier score is 0.226 against the model's 0.230, though the difference is within noise.
- **The model is not shown to beat the market.**
  - Its side against the close shows a positive return: about +11% at the margin-free price and about +5% after a typical bookmaker margin. The intervals run well below zero.
  - The return mostly disappears when the batting order is treated as unknown.
  - Much of it follows the ODI favourite-longshot pattern rather than anything specific to the model.
- **There is a weak sign of value as a second opinion.** The model carries some information the close doesn't, with a regression weight of about 0.5.
- **What a real test needs.** It needs closing first-innings and powerplay lines with prices, for example Betfair historical line markets, which need an account.
