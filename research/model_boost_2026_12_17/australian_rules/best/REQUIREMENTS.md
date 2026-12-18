# Australian rules (AFL, AFLW): what a request needs, and the best model (18 December 2026)

Research only. Nothing here changes live picks, ranking rules or logs.

## What to put in a request for this sport

1. **Price** for every line you want priced, from the book you would use, e.g. `Price: Collingwood -12.5 @ 1.87; Carlton +12.5 @ 1.95; Over 165.5 @ 1.90; Under 165.5 @ 1.90`. It is required for any bet: it sets the break-even.
2. **Bet time**, e.g. `Bet time: 20 March 2027 18:30 AEDT`. It is required. A line taken before the teams are named (Thursday about 6:20 pm AEDT for Friday-Sunday games) or before the weather is clear is stale, because the market moves on both.
3. **Out** (or **Lineups**) once the teams are named, e.g. `Out: Collingwood: Nick Daicos; Carlton: none`. Also **Venue** (`Venue: MCG`, plus `(neutral)` if neither side is at home) and **Weather** (`Weather: 14C, wind 25 km/h, rain 4 mm`).
4. Optional: `Close:` after the game (for checking), `Opening:`, `Book:`, `Rest:`, `Umpire:`.

**Honest bottom line.** None of these lines produces a bet. No AFL or AFLW rule has passed a frozen test against the market. Every row says "NO BET". The AFLW home handicap side shows "WATCH" (see below).

## What the best model combines ([predict_best.py](predict_best.py))

`predict(game, contracts, as_of=None)` reads `game["info"]` and returns, for each contract, these fields:
- `p`, `p_push`;
- `p_model`: the score model alone;
- `p_model_info`: the score model plus validated information (weather);
- `market_p`, `market_p_assumed`;
- `info_used`, `info_missing`, `quality`, `bet`, `basis`.

1. **Score model** ([../predict.py](../predict.py), "boost"):
   - It combines attack/defence ratings, a ridge and a gradient-boosted correction, and simulates integer scores.
   - A `Venue` line sets the ground. The travel and ground-familiarity home edge is validated in the base walk-forward.
   - Weather corrects the score model's expected total (`p_model_info`). This correction is validated out of time, below.
2. **Market anchor.** The market's own probability at the request's line is the centre of a logistic ladder with the Betfair slope (../market).
   - The centre comes from the first source available, in this order: `Close`, then `Price`, then `Opening`.
   - With none of them, the request's line is read as the market's 50% point, flagged `market_p_assumed=True`.
3. **Residual.** It is chosen per competition and market on the development years (Betfair 2021 to 31 Aug 2024), and kept only if it is not worse on the untouched test years (Sep 2024 to Dec 2026). The choices are in [results/best_choice.csv](results/best_choice.csv):

| Competition, market | Dev log loss: market / R1p / score model | Test log loss: market / R1p | Used |
|---|---|---|---|
| AFL handicap | 0.6936 / 0.6928 / 0.6997 | 0.6930 / 0.6931 | R1p (shift = 0.29 × (model − market median)) |
| AFLW handicap | 0.6926 / 0.6903 / 0.7072 | 0.6936 / 0.6990 | market alone. R1p won on development but lost on the untouched years, so it was dropped. This is a post-hoc, conservative reversal. |
| AFL total | 0.6929 / – / 0.7149 | 0.6932 | market alone |
| AFLW total | 0.6936 / – / 0.7048 | 0.6925 | market alone |

4. **Information that did not improve out-of-time accuracy never changes `p`.** It is read and reported in `basis`:
   - team selection: an unvalidated estimate of how far the line should move is shown;
   - weather, for `p` (it is applied only to `p_model_info`);
   - rest;
   - umpires.
5. **Quality.**
   - FULL: Price, Bet time, Venue, Out/Lineups and Weather are all present. Weather counts as present at a roofed ground.
   - PARTIAL: the required keys are present, or at least two information lines are.
   - MINIMAL: anything less.

**Held-out check ([results/best_components.csv](results/best_components.csv), log loss of the side at the Betfair closing line).** Best minus component, with a 95% game-bootstrap interval, on the test years Sep 2024 to 2026:

| | Handicap (648) | Total (591) |
|---|---|---|
| vs score model alone | −0.0205 (−0.0348 to −0.0069) | −0.0496 (−0.0704 to −0.0288) |
| vs market alone | +0.0001 (−0.0044 to +0.0048) | 0.0000 |
| vs R1p everywhere | −0.0017 (−0.0062 to +0.0028) | 0.0000 |

- The best model is much better than the score model alone.
- It ties the market. Nothing in it beats the market.

## Ablation (with and without each information key)

From [results/best_ablation.csv](results/best_ablation.csv). A negative log-loss change means the key helps. Each change below is "without the key → with it", followed by the 95% interval where one was computed.

| Key | Test bed | Log-loss change (95% interval) | Other effect | Used for p? |
|---|---|---|---|---|
| Price | best at Betfair close lines (dev / test) | Handicap: +0.0002 / +0.0001. Total: −0.0001 / −0.0001 | The test lines sit at the market's 50% point, so the price cannot show its value here. Its value is the break-even and lines away from the median. | yes (market centre) |
| Close (later price) | early 60-minute line priced from the close (dev / test) | Handicap: −0.0007 / −0.0061. Total: −0.0034 / −0.0032 | The late move is informative. | yes (centre, priority 1) |
| Venue | score model, AFL 2023-2026 | −0.0007 (−0.0025 to +0.0012) | Margin MAE −0.10. The ground differs from the usual one in 19-31% of games. | yes (base model) |
| Venue | score model at the close line, handicap, test | −0.0027 | | |
| Venue | best, handicap, test | −0.0004 | | |
| Weather (observed rain and wind) | score model, 2016-2026 | −0.0031 (−0.0052 to −0.0013) | Total MAE −0.25. Wet games over 3 mm: AFL −23 pts, AFLW −9 pts against the projection. | p_model_info only |
| Weather | score model, 2023-2026 | −0.0027 (−0.0050 to −0.0004) | | |
| Weather | beyond the Betfair close, AFL 2021-2026 | slope −1.7 pts per log(1+mm) (s.e. 2.4): nothing | The close itself moves −9.7 pts per log(1+mm) (t = −18). | no |
| Lineups/Out (selection strength) | score model, 2016-2026 | +0.0002 (−0.0011 to +0.0015) | Margin MAE +0.03 | no |
| Lineups/Out, with level | score model, 2023-2026 | −0.0008 (−0.0026 to +0.0011) | Margin MAE −0.05 | no |
| Lineups/Out | beyond the Betfair close, AFL | slope −0.03 pts/unit (s.e. 0.016): nothing | The close itself moves +0.054 pts per value unit (t = 15.8). A 112-value player out is about 3 pts. | no |
| Rest, Umpire, Book, Opening, Notes | – | not measured, or no history | – | no (Book sets the de-margining) |

How the inputs were measured:
- **Weather** is the Open-Meteo archive (ERA5), rain and wind over the 3 hours from the bounce, at 3,034 games in 2016-2026. Its effect enters as a linear correction of the total residual, refitted each 1 January on earlier years. An intercept-only correction did nothing (+0.0004), so the gain is the weather's own.
  - Observed weather is an upper bound on what a forecast gives.
  - Open-Meteo's "historical forecast" series was fetched as well. Here it is identical, hour for hour, to the archive, so a true pre-game forecast could not be tested.
- **Selection** is measured on afltables played lineups, 2,709 AFL games from 2013 to 2026.
  - Player value is a shrunk, decayed mean of a fantasy-style score per full game, using earlier games only.
  - The team feature is the sum of the best 22 values, minus that sum averaged over the team's previous 5 games.
  - The played 22/23 stands in for the named team; late changes are a small look-ahead.
  - Three variants were tried, and none helped.

## Requirements by key (also in [requirements.json](requirements.json))

| Key | Level | Format | Available before the game | If missing | Best free source |
|---|---|---|---|---|---|
| Price | REQUIRED | `Price: Collingwood -12.5 @ 1.87; Carlton +12.5 @ 1.95` (decimal or American) | at bet time | market_p = 0.5 at the line (`market_p_assumed`); not for a bet | the book itself |
| Bet time | REQUIRED | `Bet time: 20 March 2027 18:30 AEDT` | always | cannot tell whether the line predates teams/weather; not for a bet | the owner |
| Out / Injuries / Lineups | RECOMMENDED | `Out: Team: player, player; Team: none` | teams Thursday ~6:20 pm AEDT; late changes 60-90 min before | p unchanged; quality not FULL | afl.com.au team selections, AFL app; history: afltables match pages |
| Venue | RECOMMENDED | `Venue: MCG` / `Venue: Marvel Stadium (neutral)` | fixture release | home club's usual ground assumed | afl.com.au fixture; AFL API for AFLW |
| Weather | RECOMMENDED | `Weather: 14C, wind 25 km/h, rain 4 mm` | forecast hours before; roof at Marvel Stadium | p_model_info = p_model | Open-Meteo, BOM |
| Close | OPTIONAL | as Price | at the bounce | Price, then Opening, is the centre | the book; Betfair Data Scientists CSVs |
| Opening | OPTIONAL | as Price + `(posted ...)` | market open | nothing | record it yourself |
| Book | OPTIONAL | `Book: Sportsbet` | always | a one-sided quote is assumed to carry a 4.5% margin | the owner |
| Rest | OPTIONAL | `Rest: Collingwood 7; Carlton 6` | fixture | schedule rest from the state | fixture |
| Umpire / Referee | OPTIONAL | `Umpire: name` | Thursday | nothing | afl.com.au appointments |
| Notes | OPTIONAL | free text | – | ignored | – |

**Information with no free history. Start recording it, using the request lines above:**
- **Your Price and Bet time on every request, and the Close after the game.** AFL opening and early-price history is behind a Cloudflare challenge at aussportsbetting.com and a CAPTCHA at footywire, and neither was got round. Your own records are the only way to test a pre-selection or early-week edge.
- **Selections and late changes, with the time you saw them.** Record Thursday's teams and the final teams 60-90 minutes before the bounce. The market moves about 0.054 points per value unit, so an edge on selection could only exist before the line moves.
- **The weather forecast at bet time, not the observed weather.** Open-Meteo kept no distinct pre-game forecast for these years. Its "previous runs" API could be tried for 2024 onward when its daily quota allows. This run hit the free-tier limit (HTTP 429) and stopped asking.
- **AFLW prices and selections.** 42% of AFLW Betfair handicap closes had no price one could take.

## Bet field

- "NO BET" on every row. All six frozen market rules lost on the test years (../market/REPORT_MARKET.md), and no information key passed a frozen bet test.
- "WATCH: AFLW home handicap" appears on the AFLW home handicap side only.
  - This is a post-hoc hypothesis. The table-home side covered the Betfair close 55.7% of the time in development (174 games) and 54.9% in the test (206 games). The test return was +7.5% (−10.7% to +25.4%).
  - It looked at the test years, so it is not a finding. It can only be confirmed on AFLW 2027 with recorded prices.
  - It is never a bet.

## Files

- [build_inputs.py](build_inputs.py): builds the player-game table and the venue weather, from private outputs.
- [info_experiments.py](info_experiments.py): measures selection and weather against the score model and against the close. Results are in `results/info_*.csv`.
- [validate_best.py](validate_best.py):
  - `run` checks the components, makes the development-years choice and runs the ablation (`results/best_*.csv`);
  - `export` writes `params/best_params.json` and `params/player_values_2026_12_15.csv`. That file holds 782 players who played in 2025-2026; it is diagnostic only.
- [tests/test_best.py](tests/test_best.py): 7 tests, covering:
  - the owner example, plain and with every information line;
  - sides summing to 1 − p_push;
  - missing-information flags;
  - uninformative inputs leaving `p` unchanged;
  - the close beating the price;
  - AFLW WATCH and American odds;
  - parameter size;
  - leakage (`as_of`).
- Private data is in `~/sports_private_data/model_boost_2026_12_17/australian_rules/best/`. It holds the Open-Meteo raw files with receipts, `player_games.csv`, `weather_games.csv` and `selection_features.csv`.

## Limits

- validate_best re-computes predict_best's formula on the walk-forward projections and the Betfair ladders. It does not call predict_best once per historical game. Both read the same parameter files: `../market/params/market_params.json` through predict_market, and `params/best_params.json`.
- The market test bed has 1,010 + 648 handicap rows and 947 + 591 total rows. An edge smaller than a few percent cannot be seen in it.
- Weather was measured with observed, not forecast, values. Selection was measured with played, not named, teams.
- AFLW has no player lineups in this data (afltables covers the AFL only), so selection was measured on the AFL only.
