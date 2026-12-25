# American football: best model and the information it needs (18 December 2026)

## What to put in a request for this sport

1. **Price** for every side you might bet, at the moment you would bet: `Price: Alabama -14.5 @ 1.91; Vanderbilt +14.5 @ 1.91; Over 48.5 @ 1.87; Under 48.5 @ 1.95`. Without it the model can only assume 0.5, and no WATCH check that needs a price can run.
2. **NFL: the starting quarterbacks**, once the inactive list is out (90 minutes before kick-off): `QB: Rams = Matthew Stafford; 49ers = Brock Purdy`. This is the input that most improves the NFL score model.
3. **College: the opening line with its posted time, and your Bet time**: `Opening: Alabama -13.5 @ 1.91 (posted 9 November 2026 10:00 AEDT)` and `Bet time: 9 November 2026 11:00 AEDT`. The only near-edges found in American football are bets placed at the college opener.
4. **NFL outdoor games: Weather** (`Weather: 2C, wind 30 km/h`). **Any game at a neutral ground: Venue** with `(neutral)` (bowls, CFP, international games).
5. Optional: `Close`, `Book`, and `Out` (an Out line that names an NFL team's usual starting QB counts as a QB change).

Plainly: **no rule passed its frozen test, so this model never says BET.** The best it says is "WATCH: <rule>" for the rules that came close on the 2023-2026 test years.

## What the best model combines (`predict_best.py`)

| Output | What it is | Why |
|---|---|---|
| `p_model` | Score-only probability. College, preseason and CFL: the 17 Dec model (`../predict.py`). NFL: the edge round's v2 (`../edge/predict_v2.py`), fed with the request's QB and Weather lines. | v2 beats v1 out of time on development (2016-2022) and test (2023-2026) years. QB and Weather each lower test-year error (ablation below). |
| `p` (HANDICAP, TOTAL) | The market's de-margined probability at the request's line (Price, else Close, else Opening at the same line, else 0.5 at a standard price, `market_p_assumed=True`). **Exception: college totals**, where `p` comes from the frozen market-residual model (`../market/params/market_params.json`). **NFL preseason:** `p = p_model`. | Out of time, the score model alone loses to the line by 0.007 to 0.029 log loss in every segment. The market-residual model is used only where it beat the market both on the test years and pooled with the development folds. That is true only for college totals (test −0.0012, −0.0022 to −0.0002). In the 2016-2022 closing-line test, the preseason model beat the 0.5 line (Brier 0.2471 against 0.25, 682 bets). No preseason lines exist after that. |
| `p` (WINNER) | De-margined moneyline if a Price is given, else `p_model`. | NFL test years: the moneyline's log loss is 0.6038, against 0.6289 for the score model. The frozen blend scored 0.6030 (−0.0008, −0.0026 to +0.0011), but it lost on the development folds (+0.0010), so the plain market is used. |
| `p_push` | P(push) on whole-number lines, from the score model's distribution (key numbers 3, 7, 10, 14). | The sides add up to 1 − p_push. |
| `bet` | `NO BET`, or `WATCH: <rule>` for the rules below. Never `BET`, because `PASSED_RULES` is empty. | See the WATCH table. |
| `quality` | FULL: every REQUIRED and RECOMMENDED key was given. PARTIAL: every REQUIRED key was given. MINIMAL: a REQUIRED key is missing. | |
| `info_used`, `info_missing` | The keys that were read and used, and the REQUIRED or RECOMMENDED keys that were absent. | |

The CFL has no line test at all, so `p` is the market's probability there.

### WATCH rules (`results/best_watch_rules.csv`)

These are frozen rules whose test-year return was positive with a Monte Carlo null p below 0.05, but whose return interval includes 0. None passed. All college returns assume a −110 price.

| WATCH | Fires when | Test years: bets, hit, return (95%) |
|---|---|---|
| W1 college opening spread, predicted move ≥ 1.5 | The request's line is the Opening number, and the opening-line model predicts the line will move ≥ 1.5 points towards this side. | 378 bets, 56.3%, +7.4% (−2.1 to +16.8); MC p 0.009, Bonferroni 0.16 |
| W2 college opening total, predicted move ≥ 1.5 | As W1, for totals. | 44 bets, 65.9%, +25.8% (−0.2 to +51.9); MC p 0.024 |
| W3 college opener, model side ≥ 0.58 (edge H4) | The request's line is the Opening number, and p_model for the side is ≥ 0.58. | 2,091 bets, 54.5%, +3.9% (−0.3 to +8.2) |
| W4 college totals residual, EV ≥ 0 | Expected value of the college totals p at the price (−110 if no Price) is ≥ 0. | 704 bets, 56.5%, +7.7% (+0.7 to +14.6). **The interval is above 0, but EV ≥ 0 was a pre-declared reference threshold, not the frozen one.** At the frozen EV ≥ 0.05: 27 bets, +20% (−15 to +56). So WATCH. |
| W5 NFL totals residual, EV ≥ 0.02 | A Price line for the total is given. The residual model (QB, weather and price, exactly as tested) has EV ≥ 0.02 at that price. | 254 bets, 55.4%, +6.3% (−5.4 to +17.9); MC p 0.037 |

Limits on W1 and W2: the previous-game cover inputs of the opening-line model are not known live and are set to 0, their development mean. W1 was +9.9% on DraftKings openers (293 bets) and −3.1% on Bovada openers (71 bets). The same bets placed at the closing line returned −8.3%.

## Ablation (`validate_best.py`, `results/best_*.csv`; game-bootstrap 95% intervals, 10,000 resamples)

### A. Score model (`p_model`), NFL, with and without each key

| NFL | Games | Margin MAE | Total MAE | Margin log loss | Total log loss | Winner Brier |
|---|---:|---:|---:|---:|---:|---:|
| Development 2016-2022: v1 (scores only) | 1,890 | 10.114 | 10.910 | 0.6427 | 0.6541 | 0.2225 |
| v2, travel only | 1,890 | 10.107 | 10.910 | 0.6426 | 0.6541 | 0.2222 |
| **v2, QB + Weather (best)** | 1,890 | **10.084** | **10.812** | **0.6409** | **0.6487** | **0.2212** |
| v2 without QB | 1,890 | 10.106 | 10.883 | 0.6424 | 0.6524 | 0.2222 |
| v2 without Weather | 1,890 | 10.084 | 10.820 | 0.6409 | 0.6490 | 0.2212 |
| v2 without QB or Weather | 1,890 | 10.106 | 10.888 | 0.6424 | 0.6527 | 0.2222 |
| Test 2023-2026: v1 (scores only) | 1,106 | 10.197 | 10.563 | 0.6417 | 0.6504 | 0.2214 |
| v2, travel only | 1,106 | 10.188 | 10.563 | 0.6415 | 0.6504 | 0.2210 |
| **v2, QB + Weather (best)** | 1,106 | **10.160** | **10.436** | **0.6393** | **0.6439** | **0.2197** |
| v2 without QB | 1,106 | 10.174 | 10.493 | 0.6406 | 0.6457 | 0.2205 |
| v2 without Weather | 1,106 | 10.160 | 10.442 | 0.6393 | 0.6452 | 0.2197 |
| v2 without QB or Weather | 1,106 | 10.174 | 10.491 | 0.6406 | 0.6468 | 0.2205 |

Test-year differences (best minus ablated):
- **QB:** total MAE −0.057 (−0.109 to −0.005) and total log loss −0.0018 (−0.0045 to +0.0009).
- **Weather:** total MAE −0.006 (−0.060 to +0.046).
- **Best against v1:** total MAE −0.127 (−0.231 to −0.023), margin log loss −0.0023 (−0.0045 to −0.0002) and winner Brier −0.0017 (−0.0028 to −0.0005).

How a missing key was filled, which is also how predict_best fills it live:
- **QB:** the usual starter.
- **Weather:** the stadium's average for that month.

### B. Probability at the line (`p`), test years 2023-2026, against the result at the closing line

| Segment | Games | Score model v1 | Score model v2 | Market | Market at 0.5 (no Price) | Market-residual | **Best `p`** | Best − market (95%) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| NFL spreads | 1,079 | 0.7217 | 0.7199 | 0.69273 | 0.69315 | 0.69347 | **0.69273** (market) | 0 |
| NFL totals | 1,099 | 0.7107 | 0.7047 | 0.69307 | 0.69315 | 0.69342 | **0.69307** (market) | 0 |
| College spreads | 2,720 | 0.7189 | = v1 | 0.69315 | 0.69315 | 0.69358 | **0.69315** (market) | 0 |
| College totals | 4,511 | 0.7002 | = v1 | 0.69315 | 0.69315 | 0.69193 | **0.69193** (residual) | −0.0012 (−0.0022 to −0.0002) |
| NFL moneyline (WINNER) | 1,104 | 0.6324 | 0.6289 | 0.60380 | n/a | 0.60302 (blend) | **0.60380** (market) | 0 |

- **Best `p` against each component it uses:** it is never worse than the market, and it beats each score model by 0.007 to 0.029 log loss. The exception is the NFL moneyline blend, which is not used: on the test years the blend was 0.0008 better (−0.0011 to +0.0026), but on the development folds it was 0.0010 worse.
- **Ablations of the market-residual inputs, in log loss:**
  - NFL totals, Price missing: +0.00007.
  - NFL totals, QB missing: +0.00009.
  - NFL totals, Weather missing: −0.00015, so weather makes this model worse and is kept out of `p`.
  - Venue missing: NFL totals +0.00020; college totals +0.00025 (−0.00018 to +0.00066).
- **How the source of `p` was chosen** (`results/best_p_source_selection.csv`): the residual model is used where it beats the market both on the test years and on the development forward folds (2017-2022) pooled with the test years.
  - This choice was made after the market round's single test run. It is a deployment choice, not a betting claim.
  - All differences are below 0.0015 log loss. That is a few hundredths of a percentage point of probability.
- **Check that predict_best does what was validated** (`results/best_consistency.csv`):
  - It was replayed as of the game date on 24 sampled test-year games.
  - It matches the validated composite `p` to within 3e-9.
  - It matches the stored walk-forward `p_model`.

### C. Which keys change `p` (validated out of time)

- **Price:** for every family, through `market_p`. NFL spreads: −0.0004 log loss compared with an assumed 0.5. Moneylines: −0.025 compared with the score model.
- **Venue (neutral):** college totals, −0.00025.
- **QB, Weather, Out:** change `p_model` only.
- **Opening, Bet time:** only decide whether the WATCH rules apply.
- **Close:** sets `market_p` only when no Price is given.

## Requirements by key (full detail in `requirements.json`)

| Key | NFL | College | Preseason | CFL | When available | Measured value | If missing | Best free source |
|---|---|---|---|---|---|---|---|---|
| Price | REQUIRED | REQUIRED | REQUIRED | REQUIRED | Any time; give the price at Bet time | NFL spreads −0.0004 log loss against 0.5. NFL moneyline −0.025 against the score model. | 0.5 assumed, flagged. WINNER uses the score model. W5 cannot run. MINIMAL. | Your book. ESPN site API odds. History: nflverse. |
| QB | REQUIRED | not used | not used | not used | Injury reports Wed-Fri; inactives 90 min before kick-off | NFL test total MAE −0.057 (−0.109 to −0.005). Development margin log loss −0.0015 (−0.0026 to −0.0004). | Usual starter as of 15 Dec 2026 assumed. MINIMAL. | NFL injury report and inactives. History: nflverse. |
| Weather | RECOMMENDED | not used | not used | not used | Forecast, about 2 days to a few hours before kick-off | NFL test total MAE −0.006 (−0.060 to +0.046). Small. | Stadium-month average. PARTIAL. | Open-Meteo forecast API. History: nflverse, Open-Meteo archive. |
| Venue | RECOMMENDED | RECOMMENDED | OPTIONAL | OPTIONAL | Schedule | Turns off the home edge at neutral sites. College totals −0.00025. | Home game assumed. | ESPN scoreboard neutralSite. |
| Opening (with posted time) | OPTIONAL | RECOMMENDED | RECOMMENDED | OPTIONAL | When the book first posts | W1 +7.4% (−2.1 to +16.8); W2 +25.8% (−0.2 to +51.9); W3 +3.9% (−0.3 to +8.2) | Opener WATCH rules do not run | Your book; cfbfastR-data betting mirror (history) |
| Bet time | OPTIONAL | RECOMMENDED | OPTIONAL | OPTIONAL | You | The same opener bets at the close returned −8.3%, so timing matters | No timing check | You |
| Close | OPTIONAL | OPTIONAL | OPTIONAL | OPTIONAL | At kick-off | The best forecast found: NFL winner Brier 0.2084 against 0.2197 | Nothing changes | Your book; nflverse |
| Out / Injuries | OPTIONAL | OPTIONAL | OPTIONAL | OPTIONAL | Reports Wed-Fri, inactives | Only when it names the usual NFL QB, which then counts as a QB change | Nothing changes | NFL injury report |
| Rest | OPTIONAL | OPTIONAL | OPTIONAL | OPTIONAL | Schedule | Not read: the model computes rest itself | Nothing changes | Schedule |
| Book, Referee, Notes | OPTIONAL | OPTIONAL | OPTIONAL | OPTIONAL | Any time | Not inputs. Book goes into the basis text. | Nothing changes | You; nflverse `referee` (untested) |

### Information that would help but has no free historical source (start recording it)

- **College starting QBs and injuries.** Add QB and Out lines to every college request and keep the requests. After a season, the starter effect can be tested the same way as the NFL one.
- **Opening prices and posted times, college and NFL.** Every opener test so far assumed −110. Write the opener's price and time in the Opening line.
- **NFL and NFL preseason openers from 2023 on.** No source exists. The preseason opener lead (255 development bets, +26.6%) cannot be tested until they are recorded.
- **The line at the moment of the bet.** Price plus Bet time in each request is that record, so keep the requests.
- **CFL lines.** No reachable historical source exists: aussportsbetting is behind a bot challenge and was not used. Record Price and Opening for CFL requests.

## Files

- `predict_best.py`: `predict(game, contracts, as_of=None)`. It uses only numpy and committed files: `../params`, `../edge/params_v2` and `../market/params`.
- `validate_best.py`: writes `results/best_score_model_ablation.csv`, `best_line_ablation.csv`, `best_p_source_selection.csv`, `best_watch_rules.csv`, `best_consistency.csv` and `best_simulation.json` (2,046,500,000 bootstrap draws). Its inputs are private tables; nothing is downloaded.
- `tests/test_best.py`: 8 tests. They cover the owner's example, the same example with every info line, NFL info, missing-info flags, the Out→QB rule, the moneyline, never BET, and leakage (as_of).
- `requirements.json`: the same requirements, machine-readable.
