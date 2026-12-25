# Baseball without bookmaker numbers (22 December 2026)

**Verdict.** For MLB the 18 December run model does improve the score-only forecast, totals included. The gain is small, and the totals part depends on knowing
the weather at first pitch: without it the totals gain cannot be told from zero. The run line and winner gain comes from the named starters. In the winter
leagues a small correction for recent misses and grounds passed. In Triple-A, Mexico's summer league, NPB, KBO and CPBL **no improvement was found**, so they
keep main's model. No price, opener, closer or bookmaker line is read. No claim is made about beating bookmakers.

## Results: main's score-only layer against the new one
Log loss, lower is better. Totals at five half-point lines per game (main's 20% to 80% points), run lines +-1.5 and +-2.5 where main says 15% to 85%.
Brackets are 95% intervals over whole games. Slope below 1 means overconfident. "Exposed" years (2023 to 15 Dec 2026) had been looked at before.

| Group, bet | 2016-22 change (chooses) | Exposed: main -> new | Change | Brier | Slope | Games |
|---|---|---|---|---|---|---|
| MLB total | -0.0018 (-0.0026, -0.0010) | 0.5982 -> 0.5964 | -0.0018 (-0.0028, -0.0008) | 0.2052 -> 0.2045 | 0.98 -> 0.98 | 9,889 |
| MLB run line | -0.0014 (-0.0020, -0.0009) | 0.6086 -> 0.6075 | -0.0011 (-0.0019, -0.0005) | 0.2096 -> 0.2091 | 1.02 -> 1.00 | 9,889 |
| MLB winner | -0.0015 (-0.0022, -0.0008) | 0.6799 -> 0.6789 | -0.0010 (-0.0019, -0.0002) | 0.2435 -> 0.2430 | 1.22 -> 1.06 | 9,889 |
| Winter leagues, all three | -0.0004 (-0.0008, -0.0001) | 0.6164 -> 0.6161 | -0.0003 (-0.0009, +0.0002) | see csv | 0.97 -> 0.97 | see csv |
| Summer leagues, all three | 0 (unchanged) | 0.6119 -> 0.6119 | 0 | unchanged | 1.01 | see csv |

The winter gain is not proven on the exposed years (the interval includes zero). Competition by competition: results/by_competition.csv.

**What MLB really gets, by what is known before the game (all three bets together; totals alone)**

| Known | 2016-22, all | Exposed, all | Exposed, totals only |
|---|---|---|---|
| Starters and weather | -0.0016 (-0.0021, -0.0011) | -0.0014 (-0.0021, -0.0008) | -0.0018 (-0.0028, -0.0008) |
| Starters only | -0.0009 (-0.0013, -0.0004) | -0.0008 (-0.0014, -0.0002) | -0.0005 (-0.0013, +0.0003) |
| Weather only | -0.0008 (-0.0012, -0.0005) | -0.0007 (-0.0012, -0.0003) | -0.0014 (-0.0022, -0.0007) |
| Neither | -0.0001 (-0.0003, +0.0002) | -0.0001 (-0.0004, +0.0002) | -0.0001 (-0.0006, +0.0004) |

The weather rows are a little flattering: they use wind measured at first pitch, not a forecast.

## Faults found in the 17 December predict.py (handled in predict_free.py; main's file was not touched)
- A named starter kept his full rating from last season. The walk-forward model pulls it back by 35% each new season; now the served one does too.
- A surname alone could pick the wrong man (Clay Holmes was read as Grant Holmes). Now the first initial must match and the match must be unique.
- A bare "Triple-A" was always read as the Pacific Coast League. Now it is the league both clubs play in.
- Seven-inning doubleheader games were priced as nine innings (next table).

## Variants tried (7, plus the served combination)
B1 improved MLB run model: kept. B2 spread that depends on the expected total: rejected. B3 recent misses: rejected. B4 the same plus grounds: kept for winter leagues.
B5 and B6 final calibration of totals, run line and winner: rejected. B7 extra-innings table from last season only: no change.

## Schedule load
| Question | Answer |
|---|---|
| Seven-inning doubleheader games priced as nine (Triple-A, Mexico, winter) | **Matters.** Totals log loss 0.663 -> 0.593 when the length is known: -0.070 (-0.086, -0.053), 1,292 exposed games; run line -0.001, not proven |
| Day off, 3+ days off, games in 7 days, road trip length | **Tested, did not help.** MLB exposed 0.0000 (-0.0001, +0.0001); summer -0.0001 (-0.0002, 0.0000); winter -0.0002 (-0.0006, +0.0002) |
| Size, had they been used | A day off is about +0.1 runs for the side batting; the largest is -0.5 runs allowed after 3+ days off in winter leagues, not proven |
| Starter pitching after 8 to 29 days | In the model: about 0.1 runs and 0.7 points of win chance. Its own value is not proven: exposed 0.0000 (-0.0001, 0.0000) |
| Not modelled | Flights, time zones, bullpen use over the last days, a regular resting |

Team rest does not enter the baseball forecast, so an old last-game date cannot distort it. `home_last_played` / `away_last_played` are checked and shown only.
`home_starter_last_start` / `away_starter_last_start` replace the saved dates; without them a usual rest is assumed and listed as missing.

## Joint forecast
`joint()` returns every final score from 0-0 to 40-40 with its chance. It is the same table `predict()` uses, so they agree exactly. The link between covering -1.5 and
going over is weak: MLB saw both in 18.9% of games, the model says 18.9%, treating them as separate says 17.5%. The log-loss gain from it is not proven:
-0.0024 (-0.0052, +0.0004), 2,400 games (results/joint_check.csv).

## Not proven
- Games from 16 December on are in the last section. For now that means winter leagues only, as MLB is over.
- Winner forecasts are weak in the Dominican league and CPBL (slope 0.47 and 0.45: overconfident).
- Winter leagues have no starting pitchers in the data.

## Where the inputs came from
| Input | Google Drive bundle |
|---|---|
| Game table, pitchers, parks | model_boost_2026_12_17/baseball/work, .../_loose_files |
| 18 Dec run model and its walk-forward factors | model_boost_2026_12_17/baseball/improve_model |
| Ratings used when serving (../state) and the run model's parameters | the code copy already in the work folder |

No Git command was run and nothing was downloaded from the public internet.

## What would help most
1. For Triple-A, Mexico and winter leagues: whether the game is part of a doubleheader (`doubleheader` true/false, or `scheduled_innings` 7 or 9).
2. For MLB: the starters, and the temperature and wind forecast (`temp_f`, `wind_out_mph`, `wind_in_mph`, `roof_closed`). An archive of past forecasts would show the honest gain.
3. Starting pitchers for the winter leagues. 4. Results since 15 December.

## Fresh games, 16 to 22 December 2026
Log loss, lower is better; brackets: 95% interval, whole games resampled. Old = `python -m ml.boost`, new = `--free`.

| run | games | old model | new model | new minus old | verdict |
|---|---|---|---|---|---|
| First look, before any fix: **the clean result** | 99 | 0.6424 | 0.6397 | -0.0026 (-0.0109, +0.0063) | no difference shown |
| Final code, after fixes: not a clean test | 83 | 0.6419 | 0.6383 | -0.0035 (-0.0131, +0.0069) | no difference shown |

Winter leagues only. A side with no results on file now gets no number (16 of 99 games).

The years 2023-26 were also used to drop some variants during this work, so the gains shown for those years are slightly flattered.
