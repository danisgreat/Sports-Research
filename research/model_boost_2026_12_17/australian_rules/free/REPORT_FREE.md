# Australian rules without bookmaker numbers (22 December 2026)

**Verdict.** Totals are better when the match weather is given. AFLW margins are slightly better. AFL margins and winners are unchanged: nothing tested beat
the current model there. The overconfidence against real closing lines is **not** fixed, and a model that may not see lines cannot learn to fix it (see below).
Nothing here shows that the model beats bookmakers.

`predict_free.py` never reads a price, odds, opener, closer, book name or note. The contract line is only the threshold.

## Current model against the new one
Log loss, lower is better. Lines are half points at the current model's centre and 9 and 18 points either side. Brackets are 95% intervals (games resampled).
"Chosen on" = 2016-2022. "Seen before" = 2023 to 2026; earlier rounds looked at those years, so they confirm but are not a clean test.

| Contract | Period | Games | Current | New | Difference | Brier current / new | Slope current / new |
|---|---|---|---|---|---|---|---|
| Total, weather given | chosen on | 1,788 | 0.6383 | 0.6263 | -0.0120 (-0.0173, -0.0070) | 0.2234 / 0.2181 | 0.98 / 1.04 |
| Total, weather given | seen before | 1,307 | 0.6461 | 0.6400 | -0.0061 (-0.0104, -0.0018) | 0.2272 / 0.2245 | 0.99 / 0.99 |
| Total, no weather | chosen on | 1,788 | 0.6383 | 0.6374 | -0.0008 (-0.0018, +0.0002) | 0.2234 / 0.2231 | 0.98 / 1.02 |
| Total, no weather | seen before | 1,307 | 0.6461 | 0.6453 | -0.0008 (-0.0016, +0.0001) | 0.2272 / 0.2268 | 0.99 / 0.99 |
| AFLW handicap | chosen on | 384 | 0.6723 | 0.6665 | -0.0058 (-0.0103, -0.0017) | 0.2395 / 0.2367 | 0.83 / 0.90 |
| AFLW handicap | seen before | 441 | 0.6729 | 0.6708 | -0.0021 (-0.0062, +0.0017) | 0.2400 / 0.2390 | 1.00 / 1.01 |
| AFLW winner | seen before | 437 | 0.5438 | 0.5411 | -0.0027 (-0.0070, +0.0017) | 0.1850 / 0.1836 | 0.96 / 0.95 |
| AFL handicap, winner | both | 1,404 + 866 | 0.6489 / 0.6422 | same | 0 | same | 1.03 / 1.08 |

A slope below 1 means overconfident. The weather rows use the weather that was observed, so they are the best case; a forecast will gain less. The saved
"forecast" columns turned out to be copies of the observed values, so the loss from using a forecast could not be measured.

## Overconfidence at real lines (evaluation only; no choice was made from it)
At closing lines, 2023-2026: handicaps (1,117) expected 57.3% on the picked side and hit 49.9%; totals (1,040) expected 57.9% and hit 49.2%. The current model
gives 57.4% / 50.4% and 58.3% / 48.8%. Around its own centre the model is calibrated. At a closing line, a disagreement mostly means that the line knows
something the model does not. A price-free recalibration (F2) made handicaps worse. **Treat a gap between this model and a closing line as no edge.**

## Variants tried (5, plus one repair)
| | What | Result |
|---|---|---|
| F1 | improvement round's AFLW rating, player values, weather | total better only with weather; handicap -0.0012 (-0.0047, +0.0021): player values not kept |
| F2 | recalibrated margins and totals | worse on handicap: +0.0092 (+0.0037, +0.0154) |
| F3 | refitted spread | kept for totals: -0.0016 (-0.0030, -0.0003), then -0.0013 (-0.0021, -0.0005) |
| F4 | weather measured against that place's and month's normal | **served**, with F3 for totals and the AFLW rating for AFLW margins |
| F5 | rest and interstate travel fitted again | no proven gain: -0.0004 (-0.0020, +0.0012) |

Defect repaired: the improvement round's weather correction was negative in every game, so its totals were 2 to 5 points too low. F4 was designed after seeing
the scores of F1 to F3 and F5 on the same years, so its gain needs the clean games after 15 December.

## Schedule load
| Effect in the served model (AFL, points of home margin; win chance) | Size | Evidence |
|---|---|---|
| Rest: 5 days against 7 | about -0.3 to +0.4 points, under 1 point of win chance | no gain from fitting it again (F5 above) |
| Long rest: 14 days against 7 | about -1 to +1.4 points, 1 to 2 points of win chance, wrong sign | noise in the tree part; treat as nothing |
| Interstate visitor (Adelaide at the MCG against Adelaide Oval) | 15.7 points between the two grounds, win chance 61% against 42% | already in the current model, kept |
| Distance flown, time zones | not added | tested by the travel agent: no gain |

If a last game date is given it replaces the saved one. If the game is after the saved state and no date is given, both sides get 7 days (the median) and
"schedule since 15 Dec (last game dates)" is listed as missing. A date on or after the game day is refused.

## Joint scores
`joint()` gives final scores whose margin and total equal `predict()`; the largest gap in the tests is 0.0006 (limit 0.02). High totals and
one-sided games go together only weakly (gain in log likelihood 2023-2026: +0.026 per game, plus or minus 0.012).

## Where the inputs came from
| Input | Drive bundle |
|---|---|
| Games, team statistics | model_boost_2026_12_17__australian_rules__tables |
| Weather, player games | ...__australian_rules__best |
| AFLW ratings, weather coefficients | ...__australian_rules__improve_model |
| Out-of-time predictions of the current model | ...__australian_rules__folds |

No public download. No package installed.

## Which side is meant (added after the first check on new games)
- "Collingwood W" or "AFL W" now means the AFLW side; it had got the men's results. Under-18, reserve, VFL, SANFL and other state-league games are refused; they had been read as AFL.
- Every word of a name must belong to the club ("Box Hill Hawks" is not Hawthorn). A club without results in the competition in the last three years is refused by name. All 18 clubs of both leagues have results.
- Only 13 stored games had a newcomer (AFLW), too few to set a better limit (`results/few_games.csv`). 246 checked games that were read correctly are unchanged (`results/names_check.csv`).

## Not proven, and what would help most
- Forecast weather (rain, wind, temperature) saved a day before each game: the only input with a clear gain, tested so far only with hindsight.
- Named teams at selection time for AFLW, where margins are weakest.
- Games after 15 December 2026: the only clean test.
Files: `predict_free.py`, `params/free_params.json`, `results/*.csv`, `tests/test_free.py` (7 checks pass), `plan.md`.

## Fresh games, 16 to 22 December 2026
None to score: no match was played.

The years 2023-26 were also used to drop some variants during this work, so the gains shown for those years are slightly flattered.
