# Cricket without bookmaker numbers (22 December 2026)

**Update, 25 December 2026: final refit on the completed data.** `params/retrain.json` now also learns from 2,096 added T20 matches (1,660 added one-day matches made one-day men worse and
feed nothing). Against the 17 December release: log loss -0.00022 (95% interval -0.00067 to +0.00025), so no worse and not proven better. T20 innings totals are slightly worse than after
the retrain of 23 December, over-6 and over-10 lines slightly better. The CSA T20 Challenge failed its serving test and is refused. Figures: `results/final_refit_20261225.csv`; the full account is in `plan_20261223.md`.

**Update, 23 December 2026: fully retrained.** Games that start after the training cutoff (22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z) are now priced by
`params/retrain.json`: ratings, all 17 mean models, spreads, chase settings and the over-10 correction refitted on 21,618 matches. On 16,292 matches from 2016 to 15 Dec 2026
it is as good as the model described below, not better: log loss -0.00002 (95% interval -0.00018 to +0.00016). Three groups of derived stats failed and the Vijay Hazare
Trophy stays refused. Plan: `plan_20261223.md`. Figures: `results/retrain_20261223.csv`. Refit: `refit.py`. `CRICKET_RETRAIN=0` goes back. The text below describes the 22 December model.

**Verdict.** The biggest fault was not in the model but in what it was asked. Main's `p` always assumed the named side bats first. You send these
before the toss, so the side bats second about half the time. `predict_free.py` now averages the two cases, or uses the real order when it is given.
That is most of the gain on innings totals. Three modelling changes also passed: runs after over 10 (T20), and the chase model for T20
internationals and ODIs. **For the Big Bash and WBBL there is no proven gain beyond the batting-order fix**, and over 6 is where main already was.
No price, opener, closer or bookmaker line is read. No claim is made about beating bookmakers.

## Results: main's `p` against the new `p`, batting order unknown
Log loss at five half-point lines per innings (main's own 20% to 80% points), both sides of each match. Lower is better. Brackets are 95%
intervals over whole matches. Slope below 1 means overconfident. "Exposed" years (2023 to 15 Dec 2026) had been looked at before.

| Contract | 2016-22 change (chooses) | Exposed: main -> new | Change | Brier | Slope | Matches |
|---|---|---|---|---|---|---|
| T20 innings total | -0.0294 (-0.0334, -0.0254) | 0.6565 -> 0.6099 | -0.0466 (-0.0520, -0.0411) | 0.2240 -> 0.2105 | 0.74 -> 0.93 | 6,140 |
| T20 over 6 (Hundred: 25 balls) | +0.0003 (-0.0002, +0.0007) | 0.6034 -> 0.6012 | -0.0021 (-0.0026, -0.0016) | 0.2074 -> 0.2065 | 0.97 -> 0.98 | 6,638 |
| T20 over 10 | -0.0039 (-0.0056, -0.0021) | 0.6026 -> 0.5948 | -0.0078 (-0.0099, -0.0059) | 0.2071 -> 0.2038 | 0.98 -> 0.97 | 6,076 |
| ODI innings total | -0.0405 (-0.0498, -0.0314) | 0.6405 -> 0.6146 | -0.0260 (-0.0345, -0.0172) | 0.2228 -> 0.2125 | 0.86 -> 0.90 | 1,128 |
| ODI over 10 | -0.0070 (-0.0106, -0.0034) | 0.6081 -> 0.5976 | -0.0105 (-0.0140, -0.0073) | 0.2091 -> 0.2049 | 0.98 -> 1.00 | 1,647 |
| ODI over 5 | -0.0073 (-0.0110, -0.0037) | 0.6138 -> 0.6021 | -0.0116 (-0.0152, -0.0081) | 0.2117 -> 0.2070 | 0.95 -> 0.97 | 1,666 |

Main also returned a `p_pre_toss` that was not its headline number. Against that, the modelling part alone gives, on exposed years: T20 total -0.0050 (-0.0058, -0.0042), all of it from
internationals; T20 over 10 -0.0059 (-0.0077, -0.0041); ODI total -0.0012 (-0.0021, -0.0003); over 6, ODI over 5 and ODI over 10: zero.

**The request you send most: Big Bash and WBBL, before the toss (exposed years)**

| | Main -> new log loss | Change | 2016-22 change | Matches |
|---|---|---|---|---|
| Innings total | 0.5984 -> 0.5888 | -0.0096 (-0.0211, +0.0019) | -0.0218 (-0.0296, -0.0146) | 310 |
| Over 6 | 0.5795 -> 0.5770 | -0.0025 (-0.0048, -0.0002) | **+0.0022 (+0.0009, +0.0035), worse** | 339 |

Over 6 is mixed: averaging the two orders was worse in 2016-22 and better since. It is served because the bet is on the side's own innings, not
because the scores chose it. All groups are in results/by_group.csv.

## Variants tried (7 fitted, plus the served combination)
C1 the 18 Dec branch: kept for ODI total, and as a step for T20 total. C2 refitted chase: kept, internationals only. C3 residual level and C4 joint
ratings with phase strengths: kept for T20 over 10, rejected elsewhere. C5 residual shape by family, C6 boosted trees, C7 final calibration:
rejected. C6 just missed for over 6 (-0.0012; -0.0024 to +0.0001). The internationals-only split was made after seeing the group table (plan.md).

## Schedule load
| Question | Answer |
|---|---|
| Size in the served model, Big Bash | Total: under 0.1 runs, under 0.1 points of chance. Over 6: 7 days off instead of 3 is +0.3 runs, +1 point; 1 day instead of 3 is nothing |
| Real rest against a neutral rest, T20 total | 2016-22 +0.0005 (+0.0001, +0.0009), worse; exposed +0.0001 (0.0000, +0.0001) |
| Same, T20 over 6 | 2016-22 +0.0002 (-0.0002, +0.0006); exposed -0.0006 (-0.0008, -0.0005), a small help |
| Back-to-back, 3 days or less, games in 7 days, new city, long break, added as inputs | **Tested, did not help** in any of six contracts (over 6 exposed +0.0005, +0.0001 to +0.0008, worse) |
| Not modelled | Flight distance, time zones, player workload, rotation and rest of named players |

Rest used to be counted from the last game before 15 December, so every side looked rested. `home_last_played` / `away_last_played` now replace it. Without them the
competition's typical rest is used (3 days in the Big Bash) and "schedule since 15 Dec (last game dates)" is listed as missing.

## Joint forecast
`joint()` gives 16,384 simulated matches with both totals, runs after over 6 and 10 (ODI 5 and 10; Hundred 25 balls), who batted first and the first-innings
score. The largest gap to `predict()` in the tests is 0.0079 (limit 0.02). The link is real: over 6 and total both went over in 40.1% of innings;
the model says 37.7%, treating them as separate says 28.6%. Log loss -0.091 (-0.100, -0.082) on 6,036 innings (results/joint_check.csv).

## Not proven
- Scoring is rising faster than the model: in T20 leagues in 2026, over 6 went over the middle-of-range lines 55% of the time against 50% said.
- T20 league totals are still a little overconfident (slope 0.92). Shortened matches are outside the model.
- Games from 16 December on are in the last section. The Drive table also held 7 matches of 16 December. They slipped into
  my first parameter build, were cut out, and the parameters were rebuilt without them. Their results were never scored.
- Dates up to 15 December 2026 are refused, because the saved ratings already contain those results.

## Where the inputs came from
| Input | Google Drive bundle |
|---|---|
| Match and feature table | model_boost_2026_12_17/cricket/_loose_files |
| Year-by-year models | model_boost_2026_12_17/cricket/wf_models |
| 18 Dec branch, best | model_boost_2026_12_17/cricket/improve_model, .../best |
| Ratings used when serving (../params) | the code copy already in the work folder |

No Git command was run and nothing was downloaded from the public internet.

## What would help most
1. The toss: `batting_first` = home or away (or `toss_winner` and `toss_decision`). Knowing it is worth 0.036 of log loss on a T20 total overall and 0.011 in the Big Bash and WBBL.
2. The announced elevens. 3. Last-played dates for each side. 4. Results since 15 December.

## Leagues with no past results (added 22 December 2026)

No number is given for a domestic competition with no history on file. On fresh games from 16 December, an average scoring level was badly wrong there:
teams batting first in the Vijay Hazare Trophy averaged 288 and the forecast was 238. `info_missing` names the missing history.

## Fresh games, 16 to 22 December 2026
Log loss, lower is better; brackets: 95% interval, whole games resampled. Old = `python -m ml.boost`, new = `--free`.

| run | games | old model | new model | new minus old | verdict |
|---|---|---|---|---|---|
| First look, before any fix: **the clean result** | 122 | 0.6221 | 0.6643 | +0.0484 (+0.0244, +0.0711) | worse |
| Final code, after fixes: not a clean test | 40 | 0.6074 | 0.6243 | +0.0206 (-0.0118, +0.0536) | no difference shown |

There is still no gain on fresh games: the new model scored worse in all three markets, though the final interval includes zero.

The years 2023-26 were also used to drop some variants during this work, so the gains shown for those years are slightly flattered.
