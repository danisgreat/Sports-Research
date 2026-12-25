# American football without bookmaker numbers (22 December 2026)

**Verdict.** Better than the current model for the NFL (all three contracts) and for the top college division (all three). Lower college division: handicap
and total slightly better. CFL and NFL preseason: no improvement found, so they are served as they were. The gains are small (0.001 to 0.008 in log loss) and
part of the NFL and college gain needs the starting quarterbacks and the weather in the request. Nothing here shows that the model beats bookmakers.

`predict_free.py` never reads a price, odds, opener, closer, book name or note. The contract line is only the threshold. The winner comes from the same score
distribution as the handicap. It no longer returns 0.5 at the line, and it does not take the winner from the spread, as best/ and improve_model/ did.

## Current model against the new one
Log loss, lower is better. Lines are half points at the current model's centre and 3 and 7 points either side. Brackets are 95% intervals (games resampled).
"Chosen on" = 2017-2022. "Seen before" = 2023 to 2026; earlier rounds looked at those years, so they confirm but are not a clean test.

| Contract | Period | Games | Current | New | Difference | Brier current / new | Slope current / new |
|---|---|---|---|---|---|---|---|
| NFL handicap | chosen on | 1,623 | 0.6442 | 0.6423 | -0.0020 (-0.0037, -0.0002) | 0.2263 / 0.2254 | 0.99 / 1.00 |
| | seen before | 1,106 | 0.6417 | 0.6393 | -0.0024 (-0.0044, -0.0003) | 0.2251 / 0.2241 | 1.00 / 1.02 |
| NFL total | chosen on | 1,623 | 0.6553 | 0.6476 | -0.0077 (-0.0121, -0.0034) | 0.2315 / 0.2280 | 0.96 / 1.00 |
| | seen before | 1,106 | 0.6504 | 0.6439 | -0.0065 (-0.0116, -0.0009) | 0.2292 / 0.2262 | 1.02 / 1.04 |
| NFL winner | chosen on | 1,616 | 0.6342 | 0.6309 | -0.0034 (-0.0057, -0.0012) | 0.2216 / 0.2201 | 0.97 / 0.99 |
| | seen before | 1,104 | 0.6324 | 0.6289 | -0.0035 (-0.0061, -0.0009) | 0.2214 / 0.2197 | 1.06 / 1.08 |
| FBS handicap | chosen on | 4,999 | 0.6639 | 0.6617 | -0.0022 (-0.0037, -0.0007) | 0.2356 / 0.2346 | 0.96 / 1.00 |
| | seen before | 3,672 | 0.6620 | 0.6590 | -0.0030 (-0.0046, -0.0013) | 0.2347 / 0.2333 | 0.98 / 1.03 |
| FBS total | chosen on | 4,999 | 0.6663 | 0.6653 | -0.0010 (-0.0020, -0.0001) | 0.2368 / 0.2363 | 1.00 / 1.06 |
| | seen before | 3,672 | 0.6633 | 0.6627 | -0.0006 (-0.0018, +0.0006) | 0.2353 / 0.2351 | 1.02 / 1.04 |
| FBS winner | chosen on | 4,999 | 0.4934 | 0.4908 | -0.0026 (-0.0041, -0.0011) | 0.1652 / 0.1642 | 1.00 / 1.00 |
| | seen before | 3,672 | 0.4838 | 0.4808 | -0.0030 (-0.0046, -0.0013) | 0.1618 / 0.1609 | 1.09 / 1.10 |
| FCS total | chosen on | 3,794 | 0.6671 | 0.6657 | -0.0013 (-0.0025, -0.0001) | 0.2372 / 0.2365 | 0.96 / 1.02 |

FCS handicap: -0.0004 (-0.0006, -0.0001), then -0.0002 (-0.0006, +0.0002). A slope below 1 means overconfident. These tests use the quarterbacks who really
started and the weather that was observed, so they are the best case. At bookmaker lines the slope will be lower, because the line knows things the model does not.

**The open question about the NFL total** (0.515 or 0.579 for the same game): the price-free total with quarterbacks, weather and roof is the better one out of
time, by 0.0077 and 0.0065. That is what is served.

## Variants tried (5)
| | What | Result |
|---|---|---|
| A1 | NFL quarterback, weather, roof and travel; FBS starting quarterback | kept: NFL and FBS rows above |
| A2 | spread refitted with rating uncertainty and early season | kept for college margins: -0.0003 (-0.0005, -0.0001); nothing for the NFL or CFL |
| A3 | table of final scores with learned weights for common scores and margins (3, 7, 10 ...) | kept for college totals; nothing for the NFL |
| A4 | margins and totals recalibrated on recent errors | no gain anywhere |
| A5 | the parts that passed, together | **served** |

## Schedule load
Sizes are points of home margin and home win chance for one test game each (Chiefs v Raiders; Ohio State v Oregon).

| Effect in the served model | Size | Evidence |
|---|---|---|
| NFL home side off a bye (14 days v 7) | +1.0 point, +1.7 points of win chance | with rest inputs against without, NFL: +0.0003 (-0.0007, +0.0014), then -0.0007 (-0.0020, +0.0007): **not proven** |
| NFL away side off a bye | -1.1 points, -2.0 | past games, 2017-2026: -2.3 (plus or minus 2.1) for the home side, 145 games |
| NFL short week, home 4 days v 7 | -0.3 points, -0.5 | almost always both sides are short; only 10 unequal games, so nothing can be shown |
| FBS home off a bye | +1.3 points, +2.7 | past games +2.0 (plus or minus 1.2), 770 games; log loss -0.0002 (-0.0008, +0.0005): not proven |
| FBS away off a bye | -0.7 points, -1.4 | past games -0.6 (plus or minus 1.2), 745 games |
| NFL travel (small term from the edge round, kept as it was) | -0.6 points for the home side when the visitor flies 4,000 km over three time zones: close to nothing, and the wrong sign | current model's errors: -0.34 per 1,000 km (plus or minus 0.45); no travel term added |

Before this round a team that played on Sunday was read as off a bye. Now a given last game date replaces the saved one. If the game is after the saved state and
no date is given, both sides get the median (7 days; 28 for bowl games) and "schedule since 15 Dec (last game dates)" is listed as missing.
Not modelled: consecutive road games, time zones for college teams, overtime played last week.

## Joint scores
`joint()` gives final scores whose margin and total match `predict()`; largest gap in the tests 0.0017 (limit 0.02).

## Where the inputs came from
| Input | Drive bundle |
|---|---|
| Games and ratings | model_boost_2026_12_17__american_football__tables, ...__raw |
| Quarterbacks, weather, NFL and college adjustments | ...__american_football__improve_data, __improve_model |
| Current model's settings | ...__american_football__best and the committed params |

No public download. No package installed.

## Which side is meant (added after the first check on new games)
- A college that only shares a place name is no longer read as the bigger one (Montana Tech as Montana, Kansas Wesleyan as Kansas, Penn State Behrend as Penn State). Junior-varsity and women's sides are refused.
- "Kansas City", "Denver" or "Las Vegas" now find the NFL side; "New York" and "Los Angeles" alone are refused, as two teams fit.
- A college with fewer than 3 stored games, or none in the last 800 days, is refused by name. With none, the 80% range held 61% of results since 2023; with 1-2 the total did not gain (+0.006 (-0.013, +0.027)
  to 2022); from 3 on all three gained (`results/few_games.csv`).
- 378 checked games that were read correctly are unchanged (`results/names_check.csv`).

## Not proven, and what would help most
- The clean test is games from 16 December 2026 on.
- Confirmed starting quarterbacks and a weather forecast on game day. `ml/boost/context.py` must pass the request's `info` on, or both are lost.
- Injury reports for other positions: not modelled at all.
Files: `predict_free.py`, `params/free_params.json`, `results/`, `tests/test_free.py` (7 checks pass), `plan.md`.

## Fresh games, 16 to 22 December 2026
Log loss, lower is better; brackets: 95% interval, whole games resampled. Old = `python -m ml.boost`, new = `--free`.

| run | games | old model | new model | new minus old | verdict |
|---|---|---|---|---|---|
| First look, before any fix: **the clean result** | 27 | 0.6013 | 0.6041 | +0.0028 (-0.0090, +0.0151) | no difference shown |
| Final code, after fixes: not a clean test | 27 | 0.6013 | 0.6041 | +0.0028 (-0.0090, +0.0151) | no difference shown |

27 games is far too few to tell.

The years 2023-26 were also used to drop some variants during this work, so the gains shown for those years are slightly flattered.
