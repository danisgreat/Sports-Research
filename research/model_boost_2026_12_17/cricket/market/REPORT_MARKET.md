# Cricket: a model anchored to the market · 18 December 2026

**Research only.** Nothing here changes a card, rank, baseline or `predict.py`. This follows MARKET_SPEC: on 18 Dec the owner allowed bookmaker lines as model inputs. Raw lines and prices stay private. This folder holds aggregates and fitted parameters only.

## Verdict

- **The test against a market can't be run for cricket.** The owner's cricket requests price two things: a named side's first-innings runs, and its runs at the end of the powerplay. No public archive of historical lines exists for either market, with or without prices. The search was repeated on 18 Dec 2026, with the same result as the closing-line round:
  - Kaggle, GitHub and Hugging Face odds sets have none.
  - IEEE DataPort / Bet Better innings sets have scores only.
  - Betfair historic data needs a login.
  - OddsPapi and The Odds API sell historical data only on paid plans.
  - aussportsbetting refused this client (403).

  So no rule can be shown to beat the book on these markets, and none is claimed.
- **`predict_market.py` is built as the brief asks.** The request's own line is treated as the market's 50% point, and the model's view shifts it:

  `logit p = (1 − w)·logit(market) + w·logit(model) + c`

  The weight w and the lean c were calibrated on the owner's logged cricket lines only. That set is **112 contracts in 48 games** (Jul–Dec 2026). It is **tiny and in-sample to the logs**. It is a development set, not a test.
- **Result of that calibration.** The rule fixed in advance picks **w = 1, c = 0**. In other words, use the base model's probability at the line, clipped to [0.02, 0.98]. Under leave-one-game-out cross-validation this beat the following:
  - the line alone: log loss 0.674 against 0.693;
  - a fitted shrink weight w: 0.677;
  - an "always lean under" term: 0.696.

  The in-sample shrink estimate is w = 0.65, with a game-bootstrap 95% interval of 0.12 to 1.25. So the logs suggest the model carries some information beyond the line.
- **A warning the brief should weigh more than the fit.** Split the logs by date instead, fitting on the first 29 games and scoring the last 19:
  - The model's side won only **17 of 37 (46%)** of the later contracts.
  - Its log loss there, 0.789, is worse than simply taking the line (0.693).

  The model's whole advantage in the logs comes from the July–August games, chiefly The Hundred Women (72% on 29 contracts). From September to December it was at or below a coin flip, including 1 of 6 in the WBBL. Treat the 60.7% headline as unproven.
- **The closing match-winner probability doesn't help innings forecasts.** This is the only market data on disk: Bet Better, CC BY 4.0, 424 games from 2023 to 2026. Test games are those after 17 Sep 2025, and none of the four pre-registered uses lowered the runs error with an interval below zero. Nothing from it enters `predict_market.py`.

## Part A: calibrating the line as the market's 50% point

**The data.** These are the base model's walk-forward probabilities for each logged contract, from `../results/book_lines_cricket.csv`. Each uses only innings dated before the game.

- One row per contract, oriented to the over.
- Duplicates and the 8 rows whose recorded result contradicts Cricsheet were dropped.
- 55 are team totals and 57 are early-overs lines.
- The over won 42.9% of them.
- The logged lines are standard two-way lines (1.91 / −110), so the market's point is 0.5.

**What was tried.** There were five candidates, each run on two versions of the model probability:

- the model probability before the toss (the primary version, since the batting order isn't known when the line is quoted);
- the model probability using the actual batting order.

The selection rule was fixed in code before any results were read: take the lowest leave-one-game-out (LOGO) log loss on the pre-toss probability, and if another candidate within 0.002 has fewer free parameters, prefer it.

Results for the pre-toss probability ([results/market_dev_logged_lines.csv](results/market_dev_logged_lines.csv)):

| Candidate | w | c | In-sample log loss | LOGO-CV log loss | LOGO-CV Brier | LOGO-CV hit (n) | Later 40% by date: log loss / hit |
|---|---:|---:|---:|---:|---:|---|---|
| Line only (market) | 0 | 0 | 0.6931 | 0.6931 | 0.2500 | – | 0.693 / – |
| **Model as is (chosen)** | 1 | 0 | 0.6742 | **0.6742** | 0.2404 | 60.7% (112), Wilson 51.5–69.3% | 0.789 / 46% (37) |
| Shrink w | 0.65 | 0 | 0.6679 | 0.6765 | 0.2417 | 60.7% (112) | 0.829 / 46% |
| Lean c only (always under) | 0 | −0.29 | 0.6829 | 0.6961 | 0.2514 | 57.1% (112) | 0.684 / 57% |
| Shrink w + lean c | 0.56 | −0.15 | 0.6657 | 0.6871 | 0.2467 | 58.0% (112) | 0.826 / 49% |

**Game-bootstrap intervals** (2,000 resamples of the parameters):

- w alone: 0.12–1.25.
- w with c: w runs from −0.03 to 1.20, and c from −0.66 to 0.34.
- The cross-validated log-loss gain of the chosen model over the line: −0.042 to +0.075 (20,000 resamples), which includes zero.

**Using the actual batting order instead.** Cross-validated log loss is 0.667 against 0.693, the hit rate 58.9%, and the choice is the same.

**Hit rate of the chosen model's side** (cross-validated, which with no fitted parameters equals the raw model), against the 52.38% break-even at 1.91:

| \|p − 0.5\| ≥ | n | Hit | Wilson 95% |
|---|---:|---:|---|
| 0 | 112 | 60.7% | 51.5–69.3% |
| 0.03 | 97 | 63.9% | 54.0–72.8% |
| 0.05 | 85 | 62.4% | 51.7–71.9% |
| 0.08 | 75 | 62.7% | 51.4–72.7% |

**By family.**

- Team totals: 54.5% (41.5–67.0%). The over won 41.8%, and the model leaned over 22% of the time.
- Early overs: 66.7% (53.7–77.5%). The over won 43.9%, and the model leaned over 32% of the time.

**Bias rule** (literature: totals shaded toward the over). Always backing the under won 64 of 112, or 57.1% (47.9–65.9%). This isn't significant and was fitted in-sample.

**Why this isn't a market test.**

- These 112 contracts were already the final-exam set for the base model. Calibrating w and c on them makes any figure here in-sample.
- No later, untouched set of cricket lines exists.
- The returns can't be stated with a price interval, because no prices were logged beyond the standard 1.91.

**Selection count.** Fifteen rules and candidates were tried across Parts A and B ([results/market_rules_tried.csv](results/market_rules_tried.csv)).

## Part B: the closing match-winner chance as an input to innings forecasts

**The question.** Does the closing win probability of the side batting first, beyond the model's own, move:

- that side's first-innings total;
- its early-overs runs (6 overs in T20, 25 balls in the Hundred, 10 in an ODI)?

**The data.**

- Source: Bet Better "Cricket favourites 2023-2026", CC BY 4.0, already private, with all 424 games matched to Cricsheet.
- Predictions are the walk-forward base-model predictions (out-of-time) for the side batting first.
- 39 reduced-overs (DLS) games were left out.

**The split.**

- Development: the first 60% of games by date, to 17 Sep 2025 (226 settled games).
- Test: the remaining 159 games, touched once.

**The model.** The relative residual (y − μ)/μ is regressed on a + b·x, using one of two inputs:

- x_diff = logit(market P) − logit(model P);
- x_mkt = logit(market P).

On the test games this is compared with the model after removing only its development-years bias (a).

| Target | Input | Development slope b (95%) | Test MAE, bias removed | Test MAE, with market | Change (95%) |
|---|---|---|---:|---:|---|
| First-innings total | x_diff | +0.084 (+0.019 to +0.151) | 39.46 | 39.15 | −0.31 (−1.81 to +1.23) |
| First-innings total | x_mkt | +0.028 (−0.018 to +0.075) | 39.46 | 38.96 | −0.50 (−1.23 to +0.24) |
| Early overs | x_diff | +0.047 (−0.039 to +0.142) | 10.53 | 10.46 | −0.07 (−0.25 to +0.11) |
| Early overs | x_mkt | −0.024 (−0.079 to +0.031) | 10.53 | 10.63 | +0.10 (−0.03 to +0.23) |

- When the market rates the side batting first more highly than the model does, that side's total tends to be a few per cent higher. The effect is clear in development but not confirmed on test games.
- No interval is below zero, so the match-winner price isn't used.
- `predict_market.py` accepts `market["p_named_win"]`, but ignores it.

## Monte Carlo

40,000,000 bootstrap resamples × rows, from seed 20261218 ([results/simulation.json](results/simulation.json)). The base model's own simulations are in `../results/simulation.json`.

## Using it

```
python research/model_boost_2026_12_17/cricket/market/predict_market.py request.txt [--as-of 2026-12-13]
python -m pytest research/model_boost_2026_12_17/cricket/market/tests -q
```

The call is `predict(game, contracts, as_of=None, market=None)`.

**What `market` can carry (all optional):**

- `prices`: {label: {"OVER": decimal, "UNDER": decimal}}. These are de-margined proportionally. Without them, the market's point is 0.5.
- `named_bats_first`: True or False, once the toss is known. Without it, the model probability is the pre-toss one.

**Each row returns:**

- `p`: the side wins. For integer lines `p_push` is separate, and p + p_other + p_push = 1.
- `p_push`;
- `market_p`: the line's probability for the side, given no push;
- `p_model`: the base model's probability for the side, given no push;
- `basis`.

**Owner's example** (MI Emirates v Dubai Capitals, ILT20, replayed as of 13 Dec, pre-toss):

| Line | p | market_p |
|---|---:|---:|
| Over 176.5 | 0.347 | 0.5 |
| Over 54.5 | 0.328 | 0.5 |

The actual scores were 140/9 and 45 after 6, so both unders won.

**What w = 1 means in practice.** With w = 1, the market enters only through the line itself and through the [0.02, 0.98] clip. If prices are given, they're reported but don't move p.

**Re-running.** `market.py` re-runs everything in about one minute (`OMP_NUM_THREADS=1`). It writes private per-contract and per-game tables to `~/sports_private_data/model_boost_2026_12_17/cricket/market/`.

## Limits and what would settle it

- **The calibration set is small and in-sample.** It is 112 contracts in 48 games, mostly The Hundred and the European T20 Premier League. Its later months contradict its early months.
- **A real market test needs historical first-innings and powerplay lines with prices.** Possible sources are Betfair historic line markets (an account is needed) or the owner continuing to log lines. About 300 or more untouched contracts would give an interval tighter than ±6 points around a 55% hit rate.
- **Until then, the cricket market-anchored probability is the base model's, clipped.** It isn't evidence of an edge over the book.
