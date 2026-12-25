# Rugby union without bookmaker numbers (22 December 2026)

**Changed on 23 December 2026.** The fifteen-a-side model was fully retrained on results known by 22 December 2026, 12:00 AM AEDT (21 December, 13:00 UTC); sevens keep the settings described below. The English Championship is now served
from its own small model. `refit.py` rebuilds everything. Numbers: `plan_20261223.md`, section K, and `results/round_two/`. The tables below describe the version of 22 December.

**Changed on 25 December 2026.** Sevens (men and women), the English Championship, Premiership Women's Rugby and women's internationals are now fitted on the completed table `params/results.csv.gz` (`table.py`). The men's fifteens keep the files of 23 December: the refit on that table failed its test. Numbers:
`plan_20261223.md`, section on the final refit, and `results/final_refit/`. Later that day Italy's Serie A Elite and Portugal's Divisao de Honra (Super XV) were added with ratings of their own: `plan_20261223.md`, last section, and `results/round_three/`.

**Verdict.** Two additions help. Ground altitude makes totals better, and the two named fifteens make handicaps and winners better. Without line-ups the
handicap and winner are the same as before. Refitted spreads and home edges did not help. Nothing here shows that the model beats bookmakers.

`predict_free.py` never reads a price, odds, opener, closer, book name or note. The contract line is only the threshold. The winner row gives the chance of winning
in 80 minutes with the draw as a push; the current model gives it "if not drawn".

## Current model against the new one
Log loss, lower is better. Lines are half points at the current model's centre and 4 and 8 points either side. Brackets are 95% intervals (games resampled).
"Chosen on" = 2016-2022. "Seen before" = 2023 to 2026; earlier rounds looked at those years, so they confirm but are not a clean test.

| Contract | Period | Games | Current | New | Difference | Brier current / new | Slope current / new |
|---|---|---|---|---|---|---|---|
| Handicap, both line-ups known | chosen on | 5,081 | 0.6389 | 0.6314 | -0.0074 (-0.0098, -0.0052) | 0.2238 / 0.2204 | 1.08 / 1.12 |
| | seen before | 2,779 | 0.6483 | 0.6409 | -0.0073 (-0.0106, -0.0040) | 0.2282 / 0.2248 | 1.05 / 1.07 |
| Winner, both line-ups known | chosen on | 4,967 | 0.5330 | 0.5255 | -0.0075 (-0.0099, -0.0049) | 0.1786 / 0.1757 | 1.08 / 1.10 |
| | seen before | 2,740 | 0.5290 | 0.5209 | -0.0081 (-0.0113, -0.0047) | 0.1763 / 0.1727 | 1.14 / 1.19 |
| Total, all games | chosen on | 7,908 | 0.6473 | 0.6456 | -0.0018 (-0.0029, -0.0006) | 0.2277 / 0.2269 | 1.02 / 1.01 |
| | seen before | 4,238 | 0.6534 | 0.6509 | -0.0025 (-0.0043, -0.0006) | 0.2306 / 0.2294 | 1.01 / 1.01 |
| Total, Super Rugby, URC, Currie Cup | chosen on | 1,951 | 0.6531 | 0.6465 | -0.0066 (-0.0110, -0.0021) | 0.2304 / 0.2273 | 0.95 / 0.96 |
| | seen before | 1,078 | 0.6531 | 0.6452 | -0.0079 (-0.0135, -0.0020) | 0.2304 / 0.2268 | 0.99 / 1.01 |
| Handicap, line-ups not known | seen before | 1,459 | 0.6554 | 0.6568 | +0.0014 (-0.0007, +0.0038) | 0.2316 / 0.2322 | 1.03 / 1.00 |
| Winner, line-ups not known | seen before | 1,429 | 0.5510 | 0.5531 | +0.0022 (+0.0002, +0.0044) | 0.1853 / 0.1862 | 1.00 / 1.00 |

The last row is slightly worse. It comes from adding 1,531 results (Pro D2 2020-2026, League One 2022). They are kept because the current model stopped following
Pro D2 in 2020: on those 1,474 Pro D2 games the new winner log loss is 0.540, against 0.578 for the home-win rate alone.

## Ground altitude (total)
+5.3 points per 1,000 m, fitted walk-forward on this model's own errors with a level for each South African competition: in the URC that is +6.9 at Pretoria and +9.2 at Johannesburg.
On grounds above 1,000 m: -0.0466 (-0.0733, -0.0186), then -0.0372 (-0.0686, -0.0051). The average error there falls from +7.6 to +0.6 points in Super Rugby and from
+10.0 to +2.1 in the URC. Test matches were not used in the fit and show the same: South Africa at home above 1,000 m ran 6.0 points over (37 games), at the
coast 0.3 under (61). The model had no venue term, so nothing is counted twice. A typed venue wins over the home club's base; a neutral game needs the venue typed.

## Variants tried (6: five planned, altitude added by instruction)
| | What | Result |
|---|---|---|
| R1 | more results | kept for coverage only; no gain on the current model's own games |
| R2 | home edge and total level per competition from recent errors | worse: handicap +0.0037 (+0.0020, +0.0052) |
| R3 | refitted spread, fat tails, recent key numbers | no gain; handicap worse on 2023-26: +0.0012 (+0.0005, +0.0020) |
| R4 | table of final scores | handicap no gain; winner -0.0010 (-0.0021, +0.00003) just misses the rule: not kept |
| R5 | share of regular starters in the named fifteens | **served** |
| R6 | ground altitude in the total | **served** |

R5 was first scored with a coding error (one side's share only) and looked useless. The table shows the corrected run.

## Schedule load
| Effect in the served model | Size (home margin; home win chance) | Evidence |
|---|---|---|
| 5 days' rest against 7 | +0.2 points; under half a point of win chance | with rest inputs against without, handicap: -0.0010 (-0.0017, -0.0004), then 0.0000 (-0.0008, +0.0007): helped once, not since |
| 14 days against 7 | home +0.2, away -0.2 points; half a point of win chance | the same test |
| 14 days, total | +0.5 points | total: 0.0000, then -0.0005 (-0.0009, 0.0000) |
| Distance, time zones | not added | no gain in the travel agent's tests of other sports; not tested here |

A given last game date replaces the saved one. After the saved state with no date given, both sides get 7 days (the median) and the gap is listed as missing.

## Which side is meant, and sides without results (added after the first check on new games)
- **Women's, under-age and second sides no longer get the men's results.** The kind is read from the side's name and the competition, for the request and for the stored
  sides, and only like meets like. No women's club results are stored, so those games are refused.
- **70 more spellings**, each backed by stored games with the same date and score under both names (3 of them only by this season's league pages): Kobe Steel, Canon Eagles, Honda HEAT, Stade Rochelais, USA Perpignan
  and others (`results/alias_check.csv`). Black Rams v Kobe Steel moves from +27.0 (91% home) to -8.1 (32%).
- **A side with fewer than 3 stored games in the last three years is refused by name.** With none, the model did not beat a forecast that knows nothing about the sides (winner gain
  +0.005 (-0.147, +0.143) on 66 games to 2022) and its 80% range held 53% of the 55 results since. With 1-2, the total did not gain (-0.007). From 3 on, all three gained. A wider spread did not help
  (`results/few_games.csv`). The tables above still include about 320 such games.
- Refused for lack of current results: English Championship, Serie A Elite, Super Rygbi Cymru, Scottish Premiership, Spain, Portugal, French Nationale. **These leagues' results would help.**
- Nissa has 38 games of its own since August 2024. No Nice or Nicois side is in the stored tables, so nothing was joined.
- Forecasts for games both versions read the same way are unchanged (`results/names_check.csv`). Replays of past dates move by up to 0.005: eleven French clubs had been split in two there.

## Known fault, not fixed here
**Test matches share one margin spread.** In 2023-26 the top fifteen nations' games among themselves had errors with a spread of 15 points, and the model used 21; all other
test matches had 30, and the model used 20. The slopes were 1.53 and 0.63. A separate spread for the two groups is the clearest next step. It would have been a seventh variant.

## Joint scores
`joint()` matches `predict()`; largest gap in the tests 0.0001 (limit 0.02). High totals and one-sided games go together: log likelihood +0.031 a game (plus or minus 0.007).

## Where the inputs came from
| Input | Drive bundle |
|---|---|
| Results, added results, line-ups, earlier predictions | model_boost_2026_12_17__rugby_union___loose_files, __improve_data |
| Model with and without rest | ...__rugby_union__best |
| Ground altitudes | not on Drive: `ml/boost/travel.py` (coordinator's table); test venues typed in `predict_free.py` |

No public download. No package installed. Clean test: games from 16 December 2026 on (last section).
**Data that would help most:** both line-ups as soon as they are named (about 48 hours before), and the ground of every match. `ml/boost/context.py` must pass them on.

## Fresh games, 16 to 22 December 2026
Log loss, lower is better; brackets: 95% interval, whole games resampled. Old = `python -m ml.boost`, new = `--free`.

| run | games | old model | new model | new minus old | verdict |
|---|---|---|---|---|---|
| First look, before any fix: **the clean result** | 51 | 0.7006 | 0.6736 | -0.0270 (-0.0685, +0.0100) | no difference shown |
| Final code, after fixes: not a clean test | 34 | 0.7034 | 0.6505 | -0.0529 (-0.1537, +0.0331) | no difference shown |

34 games is far too few to tell; the first look was hurt in both models by women's and under-age sides getting the senior men's ratings.

The years 2023-26 were also used to drop some variants during this work, so the gains shown for those years are slightly flattered.
