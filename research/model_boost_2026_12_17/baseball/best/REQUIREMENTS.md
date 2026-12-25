# Baseball: information requirements for the best model · 18 December 2026

## What to put in a request for this sport

1. **Starting pitchers** (required): `Starting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet`. This is the most valuable input.
2. **Price** (required): the price you would take for each side, e.g. `Price: Yankees @ 1.80; Red Sox @ 2.05; Over 8.5 @ 1.91; Under 8.5 @ 1.91`. Without a price the model is only a forecast. It is clearly worse than the market on moneylines and run lines.
3. **Weather** (recommended, MLB): `Weather: 12C, wind 15 km/h out to centre`. For a closed roof write `roof closed`.
4. **Opening** (optional, MLB totals): `Opening: Over 8.5 @ 1.95; Under 8.5 @ 1.87 (posted 4 April 2027 10:00 AEDT)`, plus `Bet time:`. These switch on the opening-time model and the F3 watch report.
5. Umpire, Lineups, Out, Rest, Book and Notes are kept with the request but do **not** change the probability.

`predict_best.py` gives `quality` FULL when starters, price and weather are all present. It gives PARTIAL when only the required lines are present, and MINIMAL when either required line is missing. With MINIMAL, the probability should not be used for a bet. Outside MLB, only the starting pitchers change p. Starters count only in competitions that have starter ratings: KBO, Triple-A, the Mexican League, the AFL and the WBC. NPB and CPBL have none. A price is recorded as `market_p` but not used in p, because no non-MLB odds archive exists to validate it.

## The levels

| Level | Meaning |
|---|---|
| REQUIRED | Without it, do not use the probability for a bet (quality MINIMAL). |
| RECOMMENDED | Improves out-of-time accuracy; without it quality is PARTIAL. |
| OPTIONAL | Used only in specific cases, or recorded without changing p. |

An input changes p only where removing it made the out-of-time score worse on both development years (2016-2022) and test years (2023 to 15 Dec 2026). This rule was declared in `validate_best.py` before scoring. The intervals below are 95% game-level bootstraps with 20,000 resamples each. Log-loss and deviance changes are "removed minus kept", so a positive number means the input helps.

## Requirements by key (MLB unless stated)

| Key | Format | Level | Changes p | Known before the game | Measured value (out of time) | If missing | Best free source |
|---|---|---|---|---|---|---|---|
| Starting pitchers | `Starting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet` | REQUIRED (where rated) | yes | Probables 1-3 days before; confirmed on game day | Runs deviance per team-game: +0.0118 (+0.0087 to +0.0149) dev, +0.0100 (+0.0063 to +0.0137) test. Moneyline log loss without a price: +0.0017 (+0.0007 to +0.0026) test. Once a price is known it adds little: totals at the opener +0.0002 (−0.00002 to +0.0004). KBO deviance 1.2842 vs 1.2885 (17 Dec report). | Rotation average of the last five starters; MINIMAL | statsapi.mlb.com schedule `hydrate=probablePitcher`; MLB.com probables |
| Price | `Price: Yankees @ 1.80; Red Sox @ 2.05; Over 8.5 @ 1.91; Under 8.5 @ 1.91` (decimal or American) | REQUIRED | yes (MLB) | Any time | Moneyline log loss with the price vs the score model: −0.0026 (−0.0044 to −0.0008). Run line: −0.0038 (−0.0057 to −0.0019). Totals at the close: −0.0005 (−0.0012 to +0.0002) vs the no-price rule, and −0.0060 vs the raw score model. | market_p = 0.5 at the request's line (`market_p_assumed`). Moneyline and run line: score model alone. Totals: score model recalibrated toward the line. MINIMAL | The owner's bookmaker at bet time |
| Weather | `Weather: 12C, wind 15 km/h out to centre` / `wind 10 mph in from left` / `left to right` / `roof closed` | RECOMMENDED | yes (temperature, wind) | Forecast any time; best within ~6 h | Temperature: deviance +0.0040 (+0.0020 to +0.0060) dev, +0.0023 (−0.0003 to +0.0050) test. Wind: +0.0011 (−0.0001 to +0.0022) dev, +0.0021 (+0.0007 to +0.0035) test. Together: +0.0049 dev, +0.0042 (+0.0012 to +0.0072) test. Totals log loss without a price: +0.0014 (+0.0004 to +0.0025) test. | 2011-2025 averages (about 73F, light wind); PARTIAL | statsapi game feed `weather` on game day; Open-Meteo forecast before that |
| Opening | `Opening: Over 8.5 @ 1.95; Under 8.5 @ 1.87 (posted 4 April 2027 10:00 AEDT)` | OPTIONAL | yes (opening-time model) | When first posted | At the opener the best model beats the opening price on totals: log loss −0.0014 (−0.0026 to −0.0002), 9,219 test games. F3 recheck: 660 bets, 55.0% (51.2-58.8), **+7.9% (+0.4 to +15.4)**, 2026 −7.0% (136 bets). | No opening-time model and no F3 report | Owner's book when first listed (note the time); ESPN core odds (open) afterwards |
| Close | `Close: Over 9.0 @ 1.87; Under 9.0 @ 1.95` | OPTIONAL | yes | At first pitch | Anchors p when given (it is the latest price). At the close the moneyline and run line are the market price. The totals blend vs the close: −0.0001 (−0.0006 to +0.0004). | p anchors on Price, then Opening | ESPN core odds API (close) |
| Bet time | `Bet time: 4 April 2027 18:30 AEDT` | OPTIONAL | selects the model | Owner | A Price taken 12 h or more before first pitch uses the opening-time model. F3 is not reported more than 12 h after the Opening was posted. | Price treated as a closing-time price | Owner |
| Umpire | `Umpire: Pat Hoberg` (home plate) | OPTIONAL | **no** | Game day | Adding it: deviance +0.00002 (worse) dev, −0.0002 (−0.0006 to +0.0002) test. Totals log loss at the opener with a price: −0.00003 (−0.00009 to +0.00003). This is noise, so it is not used in p. It is passed to the frozen F3 rule exactly as tested. | F3 uses the average umpire | statsapi game feed `hydrate=officials` |
| Venue | `Venue: Tokyo Dome (neutral)` | OPTIONAL | `(neutral)` only | Schedule | `(neutral)` removes the home edge and park effect. This is structural; there are too few MLB neutral games to measure it. `dome`/`roof closed` is read as in Weather. | Home park | MLB schedule |
| Book | `Book: Pinnacle` | OPTIONAL | no | Owner | Recorded only. The archives were consensus/DraftKings/ESPN BET, so a book effect is not measurable. | — | Owner |
| Lineups | `Lineups: Yankees: Volpe, Judge, ...; Red Sox: ...` | OPTIONAL | no | 2-4 h before first pitch | Edge round: test deviance 2.3890 with lineups vs 2.3904 without, but rule R4 (lineups, at the close) returned −2.1% (−4.9 to +0.9). Using it would need a committed player table. | — | statsapi game feed `battingOrder` |
| Out / Injuries | `Out: Yankees: Giancarlo Stanton; Red Sox: none` | OPTIONAL | no | Any time | No free timestamped history, so it cannot be validated | — | statsapi transactions / injured list |
| Rest | `Rest: Yankees 1; Red Sox 0` | OPTIONAL | no | Schedule | Team rest was in the rejected 17 Dec stage-2 GBM; the score history already carries the schedule | — | Schedule |
| Notes | `Notes: ...` | OPTIONAL | no | — | Ignored | — | — |

Derived without a request line:
- **Night/day** comes from the start time and the park's time zone. In the score model it adds nothing (+0.00003 deviance dev and +0.00004 test when added), so it is not used there. In the opening-time totals market model it is kept, as in the frozen spec: removing it costs +0.00019 (−0.00004 to +0.00041) on test, and its development coefficient is +0.046 (z 1.5).
- **The roof flag** itself does not help (added: +0.00003 dev and +0.00013 test deviance), so it is not used. `roof closed` still sets the indoor reading, 72F and no wind, as Retrosheet records closed-roof games.
- **Bullpen use** has no request line. In the edge round it had no effect (wrong sign or zero), so it always takes its average.

## Ablation: the best model against each component (test years 2023-2026, MLB; log loss, lower is better)

| Family / price time | Best (deployed) | Market price alone | `predict_market` as committed | Score model alone (edge v2) | Base `predict.py` with starters |
|---|---:|---:|---:|---:|---:|
| Totals at the close (9,320 games) | **0.69237** | 0.69247 | 0.69235 | 0.69835 | 0.69985 |
| Totals at the opener (9,219) | **0.69134** | 0.69273 | 0.69137 | 0.69509 | — |
| Moneyline at the close (9,607) | **0.67746** (= market) | 0.67746 | 0.67746 | 0.68006 | 0.68006 |
| Moneyline at the opener (9,613) | **0.67829** | 0.67854 | 0.67829 | 0.68008 | — |
| Run line at the close (9,479) | **0.67484** (= market) | 0.67484 | 0.67484 | 0.67859 | 0.67847 |
| Totals, no price (closing line as the request's line) | **0.69287** (recalibrated) | — | — | 0.69835 | 0.69985 |

The best model is at least as good as every component in every family. It ties the committed `predict_market` within ±0.00004, because both use the same frozen market fits. With a price it adds nothing beyond the market at the close. At the opener it beats the opening price on totals, and the interval is above 0.

Without a price:
- **Totals.** The no-price recalibration, logit p = −0.034 + 0.197·logit(p_model) at the request's line, was chosen on development years (−0.0045, interval −0.0061 to −0.0030) and confirmed on test (0.69287 vs 0.69841). It is nearly as good as the closing price itself, because the request's line already carries the market's median.
- **Moneyline.** The same recalibration was worse on development years (slope 1.27, +0.0015), so the score model is used unchanged.

Full tables:
- `results/best_ablation_score_layer.csv`: every variant, dev and test, runs deviance and log loss at the market lines;
- `results/best_ablation_market_layer.csv`;
- `results/best_noprice_recalibration.csv`;
- `results/best_rules_recheck.csv`;
- `results/best_simulation.json`: 7.6 million bootstrap resamples, 87.8 billion game draws.

## Bet field

The only rule with a test-years return interval above 0 is market-round **F3**: MLB totals at the opening price, betting when the predicted-close expected return is at least 2%.

| | Bets | Return | 95% interval |
|---|---:|---:|---|
| Frozen market-round result | 682 | +7.7% | +0.5 to +14.9 |
| Rerun with `predict_best`'s inputs | 660 | +7.9% | +0.4 to +15.4 |

F3 is not robust:
- With Bonferroni over the three frozen rules, the interval is −1.1 to +16.5.
- In 2026 it returned −7.0% on 136 bets.
- All of its profit is the move from open to close, at prices of unknown size and timing.

`predict_best` therefore reports it only as `WATCH: F3 ...`, never `BET`. Every other row says `NO BET`. No other baseball rule passed its frozen test (edge R1-R4, market F1-F2, the 12 bias hypotheses).

## Information that would help but has no free history (and how to start recording it)

| Information | Why there is no history | Start recording |
|---|---|---|
| Posted lineups with their time | Retrosheet has the lineups that played, not when they were known | Add `Lineups:` to every MLB request; the request text keeps its timestamp |
| Late pitcher scratches | Probable vs actual starter is not archived with times | Re-send the request with the new `Starting pitchers:` line |
| Opening price time and stake limit | No archive says when the "opener" appeared or what it accepted; F3 depends on it | Always add `(posted <time>)` to `Opening:` and give `Book:`; note the stake accepted in `Notes:` |
| Wind forecast | Open-Meteo's previous-day wind archive was empty in the checked sample | Give the forecast wind in `Weather:` |
| Retractable-roof decision | Decided on game day | Write `roof closed` / `roof open` in `Weather:` |
| Position-player injuries | No free timestamped source | Add `Out:` |
| KBO, NPB, CPBL, Triple-A and winter-league odds | No allowed public archive | Add `Price:`/`Opening:` to every non-MLB request; after a season the market layer can be tested there |
| NPB and CPBL starters | About 860 pages a season, not collected | Give `Starting pitchers:`; they are recorded for a future rating table |

Machine-readable copy: `requirements.json`.
