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
