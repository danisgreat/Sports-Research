# Soccer: best model and information requirements (18 December 2026)

## What to put in a request for this sport

1. **The price of every line, both sides, with family words** (REQUIRED for any bet statement), for example
   `Price: Over 2.5 goals @ 1.95; Under 2.5 goals @ 1.87; First half over 0.5 @ 1.33; First half under 0.5 @ 3.25; Corners over 10.5 @ 1.90; Corners under 10.5 @ 1.90`.
   For 90-minute goals this is the input that matters most: it cuts log loss by 0.0041 per game.
2. **Book and Bet time** (`Book: Bet365`, `Bet time: 5 December 2026 20:00 AEDT`). They do not change p. They show whether a
   price could really be taken, and they make closing-line value measurable.
3. **Close after kick-off** (`Close: Over 2.5 goals @ 1.88; Under 2.5 goals @ 1.94`). It is the best forecast there is, and
   it is the only quick way to test the first-half and corner lines, which have no price history anywhere free.
4. Lineups, Out, Weather, Referee, Rest and Venue are accepted and recorded. None of them changes p: referee and rest
   were measured and add nothing, and the others have no historical source here.

## What the best model is

`predict_best.predict(game, contracts, as_of=None)` combines:

| Piece | Where from | Used when | What it does to p |
|---|---|---|---|
| Score model (first-half goals, 90-minute goals, corners) | ../predict.py, walk-forward 2016-2026 | always | p_model; this is p when no price is given |
| Market blend, 90-minute goals | ../market/params/market_params.json `blend_ou25.all`, fitted on games to 31 Dec 2022 | Price (or Opening) given for a TOTAL line | logit p = 0.003 + 1.05 logit(q) + 0.05 logit(p_model). q is the de-margined price, so p stays close to it |
| Closing price, 90-minute goals | request `Close:` line | Close given for a TOTAL line | p = de-margined close. Adding the model to the close was not validated (interval includes 0) |
| First-half and corner prices | request `Price:` line | any | market_p and ev_at_price only. **p is not changed**, because no price history exists to validate a blend |

Every row also carries:

- p_push, for integer lines;
- market_p, which is 0.5 with market_p_assumed=True when no price is given;
- market_source, info_used and info_missing;
- quality:
  - FULL: a price, a TOTAL line, and both teams and the competition known;
  - PARTIAL: a price or known teams, but not both;
  - MINIMAL: neither;
- bet, which is always "NO BET" or "WATCH: rule". No rule passed at a price a bettor could take, so "BET" never appears.

## Ablation (results/best_ablation.csv; game bootstrap, 2,000 resamples; difference = with minus without)

The market inputs are scored on 90-minute over/under 2.5, the only soccer market with price history. The test years are
1 Jan 2023 to 15 Dec 2026, and the blend was fitted to 2022.

| Input | Games | Log loss | Difference vs score model (95%) | Difference vs the price alone (95%) | Brier difference vs model |
|---|---:|---:|---|---|---|
| none (score model only) | 30,546 | 0.67935 | - | - | - |
| Price = early price, Pinnacle first | 30,502 | 0.67537 | **-0.00412 (-0.00516 to -0.00313)** | **-0.00021 (-0.00039 to -0.00004)** | -0.00199 |
| Price = early market average | 30,502 | 0.67539 | -0.00409 (-0.00506 to -0.00309) | -0.00026 (-0.00043 to -0.00008) | -0.00198 |
| Price = early Pinnacle | 22,415 | 0.67603 | -0.00376 (-0.00490 to -0.00261) | -0.00019 (-0.00039 to +0.00001) | -0.00182 |
| Price = early Bet365 | 30,471 | 0.67556 | -0.00398 (-0.00496 to -0.00296) | -0.00024 (-0.00042 to -0.00006) | -0.00193 |
| Opening only (football-data early price) | 30,502 | 0.67537 | -0.00412 (-0.00517 to -0.00309) | -0.00021 | -0.00199 |
| Price + Close (p = close) | 30,517 | **0.67328** | **-0.00621 (-0.00734 to -0.00509)** | 0 (p is the close) | -0.00300 |
| (rejected) blend on the close | 30,517 | 0.67312 | -0.00637 | -0.00016 (-0.00034 to +0.00002) | -0.00307 |
| (rejected) no price, anchor to an assumed 0.5 price, model within 0.12 of 0.5 | 27,320 | 0.69178 | **+0.00647 (+0.00518 to +0.00776)**: worse | - | - |
| Book: Pinnacle vs average early price | 22,415 | 0.67623 | -0.00009 (-0.00026 to +0.00008) vs average | - | - |
| Lower divisions, Price (early) | 11,940 | 0.68078 | -0.00371 (-0.00533 to -0.00206) | -0.00015 (-0.00037 to +0.00009) | -0.00182 |
| Lower divisions, Price + Close | 11,954 | 0.67975 | -0.00474 (-0.00651 to -0.00295) | 0 | -0.00233 |

Score-model side, log loss per line on the years each piece was tested:

| Input | Set | Games | Difference with the input (95%) | Decision |
|---|---|---:|---|---|
| Referee (walk-forward shrunk referee residual, k=20) | English + Scottish divisions, 90-minute goals | 13,216 | -0.00003 (-0.00009 to +0.00003) | not used |
| Referee | same, first-half goals | 13,216 | +0.00001 (-0.00003 to +0.00006) | not used |
| Referee | same, corners | 11,273 | +0.00015 (-0.00017 to +0.00049) | not used |
| Rest + congestion (edge-round schedule variant) | all, 90-minute goals | 154,242 | -0.00003 (-0.00014 to +0.00008) | not used |
| Rest + congestion | all, first-half goals | 57,071 | +0.00006 (-0.00004 to +0.00016) | not used |
| Rest + congestion | all, corners | 48,588 | -0.00006 (-0.00017 to +0.00004) | not used |
| Venue: neutral flag on vs home edge restored (stage-1 approximation) | 1,863 neutral games 2016-2026, 90-minute goals | 1,863 | +0.00430 (-0.00316 to +0.01175) | not used for the Venue line |

- With no information lines, predict_best equals the base model on every family and line, 2016-2025 and 2026 (checked
  on 20,000 rows per line; results/best_components.csv). It is therefore never worse than the base model.
- With a price, the 90-minute p beats both the score model and the price alone (all 22 divisions).
- Six referee variants were tried (2 shrinkage constants x 3 families).

## Requirements by key (requirements.json has the same in machine form)

| Key | Level | Format (as in REQUEST_INFO.md) | Available | Measured value | If missing | Best free source |
|---|---|---|---|---|---|---|
| Price | **REQUIRED** | `Price: Over 2.5 goals @ 1.95; Under 2.5 goals @ 1.87; First half over 0.5 @ 1.33; Corners over 10.5 @ 1.90` (decimal or American odds; family words needed when a line value fits more than one family) | any time before kick-off | 90-min goals: log loss -0.00412 (-0.00516 to -0.00313) vs the model; first half and corners: not measurable | p = score model, market_p 0.5 assumed, NO BET | the bookmaker; football-data.co.uk has over/under 2.5 only |
| Close | RECOMMENDED | same as Price | at kick-off | -0.00621 (-0.00734 to -0.00509) vs the model; best forecast | p uses Price; no closing-line value | bookmaker at kick-off; football-data.co.uk closing columns (2.5 only, 2019-20 on) |
| Book | RECOMMENDED | `Book: Pinnacle` | bet time | Pinnacle vs average: -0.00009 (-0.00026 to +0.00008); does not change p | flagged | owner's record |
| Bet time | RECOMMENDED | `Bet time: 5 December 2026 20:00 AEDT` | bet time | not measurable | flagged; closing-line value cannot be timed | owner's record |
| Opening | OPTIONAL | `Opening: Over 2.5 @ 1.85; Under 2.5 @ 1.95 (posted 2 December 2026 09:00 AEDT)` | days before | same as Price when Price is missing (-0.00412) | nothing if Price given | none beyond football-data early prices |
| Venue | OPTIONAL | `Venue: Wembley (neutral)` | fixture list | neutral flag +0.0043 (-0.0032 to +0.0118): no gain | nothing | fixture page |
| Referee | OPTIONAL | `Referee: Michael Oliver` | 2-5 days before | no gain in any family (above) | nothing | football-data.co.uk (England/Scotland) |
| Rest | OPTIONAL | `Rest: Man United 3; Coventry 4` | fixture list | no gain; the model computes rest from results | nothing | results |
| Lineups | OPTIONAL | `Lineups: Man United: Onana, Dalot, ...; Coventry: ...` | 60 min before | not measurable: no historical lineups here | nothing | club/league match centre |
| Out / Injuries | OPTIONAL | `Out: Man United: Lisandro Martinez; Coventry: none` | 1-2 days before | not measurable | nothing | club team news |
| Weather | OPTIONAL | `Weather: 7C, wind 20 km/h, light rain` | forecast | not measured (no stadium-coordinate table) | nothing | Open-Meteo |
| Notes | OPTIONAL | free text | - | ignored | nothing | - |

REQUIRED means that without it the probability should not be used for a bet. Without a price, p is the score model. The
closing-line test showed that the score model is worse than the market (Brier 0.2436 vs 0.2407). Its high hit rates at
fixed lines also lose money at real prices.

## Information that would help but has no free historical source

- **First-half goals and corner prices** (opening, bet-time and closing). No free archive carries them. Betfair's
  historical data needs a login, and paid feeds were not used. How to start:
  - On every card, put both sides' Price, the Book and the Bet time, and add the Close after kick-off.
  - Closing-line value (Price vs Close) gives a first read after about 100 priced lines per family. Mean moves have a
    standard deviation of about 2.4 probability points, so 100 lines resolve a 0.5-point move.
  - A validated blend for these families needs thousands of priced games. The 90-minute blend used 53,158.
  - At the current pace (about 216 first-half and corner lines, July to December 2026), that is years away. Until
    then, p for these lines stays the score model's.
- **Lineups.** No historical lineup table exists in this repository, and none was built. Lineups are public about 60
  minutes before kick-off.
  - A free candidate source is the ESPN site API match summary (rosters with starter flags). It was not fetched or
    tested here.
  - Using lineups would also need a player-strength table.
  - Until then, record the XI on each card with the Bet time.
- **Injuries / absences with timestamps.** No free archive. Record the `Out:` line on each card.
- **Other total-goals lines** (1.5, 3.5, Asian totals). Only over/under 2.5 has free price history. The blend is
  validated at 2.5 and transferred to other TOTAL lines, so record prices on every line.
- **Weather.** There is a free source (Open-Meteo historical), but it needs a stadium latitude/longitude table, which
  this repository does not have. Not built.

## Bet rules

- **Passed** (test-years return interval above 0 at a takeable price): **none**. "BET" is never returned.
- **WATCH: ou_resid_close.** Fires on a TOTAL line when Price and Close are both given and the Price is at least 4% above
  the de-margined close.
  - The frozen test returned +7.3% (95% +2.3 to +12.2), but only at best-of-many-books prices that were not takeable.
  - Replayed at single-book prices (results/best_watch_replay.csv), test years:
    - Bet365 close: +0.1% (-18.7 to +19.2), 179 bets;
    - Betfair exchange after 5% commission: +7.4% (-10.8 to +28.0), 206 bets;
    - market-average close: -10.8% (-43.0 to +21.0), 72 bets.
- **WATCH: sc3_forward_test.** Scottish League Two over/under 2.5, when the model is at least 0.04 from the de-margined
  price, on the model's side.
  - Post-hoc find: development 2016-2022 returned -2.0% (-10.4 to +6.6), 550 bets; test 2023-2026 returned +12.7%
    (+1.0 to +23.9), 278 bets.
  - The pre-registered retest on 2010-2015 returned +1.9% (-9.0 to +12.5): not confirmed.
  - Forward test only, recording the price taken.
- **Dropped: ou_resid_open.** It was a WATCH candidate from the market round, but at one bookmaker's price (Price vs an
  Opening reference) it lost 8.5% on the test years (-12.8 to -4.1, 2,527 bets). This was decided after seeing the
  test-year replay, so it only removes a rule and never adds one.

## Files

- predict_best.py: the model (committed files only: ../params, ../market/params/market_params.json).
- validate_best.py: every number above. It needs the private folder. It writes:
  - results/best_components.csv, best_ablation.csv and best_watch_replay.csv;
  - results/best_simulation.json: 2,714,130,000 game-bootstrap draws.
- tests/test_best.py: 9 tests:
  - the owner example with no information and with all information lines;
  - sides sum to 1 - p_push;
  - missing-information flags;
  - price parsing, including American odds and unmatched prices;
  - integer-line push;
  - bet never "BET";
  - the SC3 WATCH, and an unknown team giving MINIMAL;
  - leakage: as_of is passed through, every fitted parameter ends by 2022, and the as_of rebuild matches the base
    model.
- Private: ~/sports_private_data/model_boost_2026_12_17/soccer/best/ (validate.log, referee_join.parquet).

## Limits

- Market inputs are validated only on 90-minute over/under 2.5 in the 22 football-data.co.uk divisions. Other leagues
  and lines get the same blend, untested.
- The Venue check is an approximation: stage-1 means, with the home edges of 15 Dec 2026. Neutral games have no
  half-time or corner data.
- The base model's as_of rebuild fails at as_of 2026-06-01 (2024-03-01 works): 45 national teams have an empty name in
  the rebuilt state table, and the Resolver raises AttributeError. The committed state (15 Dec 2026) is unaffected. This
  is a fault in ../predict.py / ../export.py, outside this folder, and is not fixed here.
