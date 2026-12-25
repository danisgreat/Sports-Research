# Basketball without bookmaker numbers: result, 22 December 2026

**Refitted on the completed data on 25 December 2026 with the same settings: see `reports/basketball.md`. The tables below are the tests of the first release.**

**Verdict: a clear gain for the NBA and college, a small one for the other men's and women's leagues, none for the WNBA (main model kept).**
Chosen on 2016-2022, then checked once on 2023 to 15 December 2026. Nothing here says the model beats bookmakers, and no line, price, opener or
closer is an input anywhere. **Limit: most of the NBA handicap and winner gain needs last night's box scores,
and the saved ones end on 15 December.**

## Main model against this model
Log loss, lower is better, at half-point lines (margin 0, ±3, ±6 and total 0, ±4, ±9 around the midpoint of the two forecasts). Brackets: 95% interval,
games resampled. Slope below 1 means overconfident. The years 2023-26 are "exposed": earlier rounds had already looked at them.

| 2023-2026 | Games | Main | New | Difference | Brier main / new | Slope main / new | Difference 2016-22 |
|---|---|---|---|---|---|---|---|
| NBA handicap | 5,249 | 0.6641 | 0.6605 | -0.0037 (-0.0061, -0.0013) | 0.2357 / 0.2340 | 0.92 / 0.97 | -0.0044 (-0.0064, -0.0024) |
| NBA total | 5,249 | 0.6613 | 0.6553 | -0.0060 (-0.0086, -0.0033) | 0.2343 / 0.2315 | 0.92 / 0.99 | -0.0068 (-0.0089, -0.0047) |
| NBA winner | 4,658 | 0.6402 | 0.6356 | -0.0046 (-0.0075, -0.0016) | 0.2246 / 0.2224 | 1.06 / 1.08 | -0.0039 (-0.0063, -0.0016) |
| College handicap | 24,215 | 0.6554 | 0.6501 | -0.0052 (-0.0064, -0.0039) | 0.2314 / 0.2291 | 0.92 / 0.98 | -0.0049 (-0.0059, -0.0039) |
| College total | 24,215 | 0.6538 | 0.6486 | -0.0052 (-0.0065, -0.0041) | 0.2307 / 0.2283 | 0.95 / 1.00 | -0.0038 (-0.0047, -0.0030) |
| College winner | 15,379 | 0.6437 | 0.6389 | -0.0047 (-0.0064, -0.0032) | 0.2259 / 0.2238 | 0.92 / 0.93 | -0.0045 (-0.0057, -0.0031) |
| Other handicap | 11,777 | 0.6600 | 0.6593 | -0.0006 (-0.0012, -0.0000) | 0.2337 / 0.2334 | 0.99 / 1.00 | -0.0008 (-0.0013, -0.0003) |
| Other total | 11,777 | 0.6549 | 0.6538 | -0.0011 (-0.0017, -0.0006) | 0.2313 / 0.2308 | 0.99 / 1.00 | -0.0015 (-0.0021, -0.0009) |
| Other winner | 9,534 | 0.6376 | 0.6371 | -0.0006 (-0.0013, +0.0001) | 0.2232 / 0.2230 | 0.99 / 0.98 | -0.0012 (-0.0018, -0.0006) |

NBA in 2023-26 when it is not known who played last game (**the case for live games now**): handicap -0.0008 (-0.0024, +0.0008), total -0.0045 (-0.0067, -0.0022),
winner -0.0017 (-0.0037, +0.0003). Only the total gain is then beyond doubt. WNBA totals stay overconfident (slope 0.85 in 2023-26). Tables: `results/`.

## What changed
- Five team ratings instead of three. New: a whole-season rating, and the same per possession with part of the 3-point and free-throw luck taken out.
- NBA: who played in each side's last game, while the saved box scores are current. College: tree model on top, travel in the margin.
- Spread depends on the match-up (NBA margin, college margin and total). `predict()` and `joint()` use the same 8,000 final scores, so they agree exactly.

## Schedule: rest, back-to-backs, travel
| Case (2016-26, one side played yesterday) | Games | Model: points | Seen: points | Model: win chance | Seen: win chance |
|---|---|---|---|---|---|
| NBA, home side | 1,324 | -2.1 | -2.5 ± 0.7 | -5.8 points | -6.5 ± 2.5 |
| NBA, away side | 2,123 | +1.7 | +2.0 ± 0.6 | +4.5 points | +5.3 ± 1.9 |
| College, home side / away side | 249 / 1,242 | -2.0 / +1.6 | -1.2 ± 1.5 / +1.7 ± 0.6 | -3.6 / +3.6 | -1.6 ± 4.6 / +7.1 ± 2.2 |
| Other leagues, home / away | 154 / 194 | -1.2 / +1.2 | -1.7 ± 2.4 / +0.4 ± 2.3 | -2.8 / +2.6 | -4.5 ± 6.5 / +1.4 ± 5.6 |

- With against without rest inputs, handicap, NBA games with one tired side: -0.0073 (-0.0112, -0.0030) in 2016-22, -0.0127 (-0.0202, -0.0061) in 2023-26.
  College, all games: -0.0007 (-0.0012, -0.0003), then -0.0005 (-0.0011, +0.0001). Other leagues, and totals in every league: tested, no gain.
- College travel, margin: squared error -0.14% (±0.09) and -0.15% (±0.11). Small. For totals it did nothing and was left out. Not used in the NBA, WNBA or NBL,
  where the travel round found no gain. Third game in four nights and exact arrival times are not modelled.
- Live games after 15 December use the league's usual rest and say so, unless `home_last_played` and `away_last_played` are given. Dates are league-local.

## Bugs found
1. **Main model: 'LA Lakers' and 'Lakers' are read as the LA Clippers, 'Duke' as the Duquesne Dukes, 'Alabama' as North Alabama.** Fixed here, still open in main.
   A test over all current clubs without their first word: main names a wrong club in 195 of 1,154 cases, this model in 37 (it says "unknown" more often).
2. Main reads the Australian date, so US evening games get a day too much rest, and a replay can include the game's own result. Fixed here.
3. Women's, junior, reserve, second-division and foreign leagues took men's first-team ratings. Fixed here: kinds never mix, and a side or league without results of its own gets no number (named in `info_missing`).
   Clubs whose women's side is not marked in either the side or the league name cannot be told apart.
4. **A side without rated games gets no number** (22 December, after the independent check; before, it counted as average, so a misspelt name got a confident-looking forecast).
   For colleges an average was plainly wrong: 813 such sides since 2012 lost by 37 on average and won 1.7%.
5. 'Los Angeles Clippers' is a stale second rating in the saved history (last game October 2024). It now reads the current 'LA Clippers' rating.

## Tried
Nine forecasts, one more than planned: line-up, the five-rating stack, trees on top (all or half), blend with main, spread, fat tails, spread with fat tails, and college
travel (it replaced a planned shrink step). The whole-season and luck-adjusted ratings were not judged one by one. Rejected: fat tails (totals worse), spread for other leagues and WNBA (WNBA winner worse in 2023-26), every WNBA mean change.
Rating settings were tuned on games before 2016.

## Not proven
- 2023-26 is not a clean test. The clean one is the coordinator's games from 16 December. A replay matches the walk-forward forecast (within 0.001 points, 0.05 for college totals,
  and up to 1.4 points for college margins at neutral sites, because the previous site is only known when it is given).
- Single leagues are too small to judge: the ABA League, NBL and Finland's second division look no better (`results/other_leagues_2023_2026.csv`).
- A club with a new sponsor name (Fenerbahce) starts a new rating in the saved tables. WNBA first-half lines are not supported: no half scores in the Drive tables.

## Data that would help most
1. NBA box scores every morning. 2. Confirmed NBA and college line-ups with a time stamp. 3. Results of all leagues every day. 4. Half scores for the WNBA.

## Where the inputs came from
| Input | Drive bundle |
|---|---|
| Results, team box scores, main model's stored forecasts | `basketball__tables` |
| NBA last-game line-ups, college travel, B.LEAGUE and KBL ratings | `basketball__improve_data` |
| Main model's settings and code; travel findings | code copy already in the work folder |

No extra downloads. No pip installs. Files: `predict_free.py`, `params/` (0.9 MB), `tests/test_free.py` (11 tests, all pass), `results/`, `plan.md`.

## Leagues with no past results (added 22 December 2026)

No number is given for a league with no history on file. On fresh games from 16 December, an average scoring level was badly wrong there:
the NBA G League averages about 224 points and the forecast was 161. `info_missing` names the missing history.

## Fresh games, 16 to 22 December 2026
Log loss, lower is better; brackets: 95% interval, whole games resampled. Old = `python -m ml.boost`, new = `--free`.

| run | games | old model | new model | new minus old | verdict |
|---|---|---|---|---|---|
| First look, before any fix: **the clean result** | 1,040 | 0.6320 | 0.6521 | +0.0200 (+0.0071, +0.0330) | worse |
| Final code, after fixes: not a clean test | 536 | 0.6307 | 0.6214 | -0.0094 (-0.0158, -0.0029) | better |

The first look was worse because leagues with no history got an average scoring level (NBA G League about 64 points too low). Those leagues now get no number.

The years 2023-26 were also used to drop some variants during this work, so the gains shown for those years are slightly flattered.

## 23 December 2026: names, three leagues, and a refit that is not served
**Training cutoff: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00:00Z.** The sections above describe the release of 22 December. Its ratings, trees and spreads are still the ones in `params/`.

**The full refit missed its rule, so it is not used.** Log loss, games of 2 January to 15 December 2026, lower is better, 95% interval:

| Group | Games | Refit minus release | Result |
|---|---|---|---|
| All | 10,720 | -0.0012 (-0.0019, -0.0004) | pass |
| NBA | 1,203 | -0.0004 (-0.0015, +0.0007) | pass |
| WNBA | 351 | +0.0004 (-0.0019, +0.0029) | pass |
| Colleges | 5,842 | -0.0019 (-0.0031, -0.0006) | pass |
| NBL | 179 | -0.0025 (-0.0047, -0.0004) | pass |
| EuroLeague-type | 685 | +0.0007 (-0.0017, +0.0030) | fail |
| Other leagues | 2,460 | -0.0006 (-0.0013, +0.0002) | pass |

The rule, written before scoring: in every group the interval may not lie above zero and the change may be at most +0.0005. EuroLeague, EuroCup and EuroLeague Women together came to +0.0007.
Tables: `results/refit_compare.csv`, `results/refit_derived.csv`. Three groups of derived stats (form and schedule strength, home edge, load and swings) gained nothing either.

**What did change**
- **Liga ACB, Serie A and Israel** are rated from the results on the leagues' own sites (`extra.py`, `extra_build.py`): -0.0724 (-0.0951, -0.0498) on 530 games against the release. Ratings go to 20 December.
- **Names given up years ago** no longer find an old rating. "Olympiacos" was priced with its rating of April 2008: 47.9% at home to Real Madrid, against 70.9% as "Olympiacos Piraeus". "Zalgiris", "Panathinaikos", "Partizan" and "Alba Berlin" had the same fault. Also fixed in `../predict.py`.
- **College names** follow one strict rule (`../colleges.py`), and 180 clubs renamed since July 2025 keep their history.
- **A league without a result in three years gets no number.** Only the Greek league is affected (last result December 2020).
- New results: `refresh.py` reads the three official sites only. No other league has a source we may use.

## 25 December 2026: 12 leagues added from the third data round
Each has its own ratings (`extra.py`), built from its own proven results. Settings are copied, nothing was tuned. The rule was written before scoring: `plan_20261225_leagues.md`.
Games of 1 July 2025 to 15 December 2026, forecast from earlier days only. Log loss against the league's own average, lower is better, 95% interval.

| League | Games since July 2025 / this season | Tested | Against its own average | Totals alone | Total off by | Spread, margin / total | Answer |
|---|---|---|---|---|---|---|---|
| Italy Serie A1 Women | 149 / 48 | 80 | -0.207 [-0.270, -0.146] | -0.079 [-0.134, -0.028] | -1.1 (se 1.5) | 0.92 / 0.83 | served, total proven |
| Denmark Basketligaen | 286 / 81 | 222 | -0.170 [-0.218, -0.123] | -0.046 [-0.095, +0.002] | -0.6 (se 1.2) | 0.98 / 1.07 | served, total labelled |
| Bulgaria NBL | 258 / 69 | 97 | -0.155 [-0.212, -0.099] | -0.058 [-0.116, -0.006] | +3.3 (se 1.9) | 1.04 / 1.21 | served, total proven |
| Sweden Basketligan Women | 242 / 67 | 174 | -0.141 [-0.187, -0.096] | -0.014 [-0.046, +0.020] | -1.1 (se 1.4) | 0.93 / 1.07 | served, total labelled |
| Sweden Basketligan | 291 / 94 | 225 | -0.124 [-0.167, -0.081] | -0.088 [-0.141, -0.035] | +2.2 (se 1.2) | 1.07 / 1.03 | served, total proven |
| Spain Liga Femenina | 317 / 71 | 173 | -0.110 [-0.160, -0.064] | -0.037 [-0.076, +0.002] | +0.9 (se 1.2) | 1.09 / 0.94 | served, total labelled |
| Romania Liga Nationala | 294 / 75 | 223 | -0.099 [-0.134, -0.066] | -0.045 [-0.090, +0.001] | +2.4 (se 1.1) | 0.90 / 0.98 | served, total labelled |
| Portugal LPB | 218 / 66 | 148 | -0.096 [-0.146, -0.042] | -0.033 [-0.083, +0.016] | +0.0 (se 1.4) | 1.07 / 1.04 | served, total labelled |
| Chile LNB | 288 / 148 | 193 | -0.087 [-0.123, -0.049] | -0.025 [-0.059, +0.011] | +0.5 (se 1.1) | 0.96 / 0.85 | served, total labelled |
| Hungary NB I. A | 302 / 91 | 229 | -0.079 [-0.111, -0.048] | -0.067 [-0.115, -0.020] | +1.4 (se 1.2) | 1.04 / 1.10 | served, total proven |
| Serbia KLS | 295 / 62 | 223 | -0.074 [-0.101, -0.046] | -0.084 [-0.128, -0.040] | +2.4 (se 1.2) | 1.00 / 1.02 | served, total proven |
| FIBA Europe Cup | 416 / 221 | 186 | -0.070 [-0.098, -0.042] | -0.005 [-0.030, +0.020] | +1.4 (se 1.2) | 1.02 / 0.97 | served, total labelled |
| Turkish Super League | 239 / 0 | 119 | -0.053 [-0.086, -0.021] | -0.006 [-0.034, +0.020] | +0.8 (se 1.5) | 0.95 / 0.98 | refused: 0 dated games this season, 30 needed |
| Taiwan TPBL | 149 / 19 | 99 | -0.028 [-0.061, +0.006] | +0.006 [-0.044, +0.056] | -0.6 (se 1.9) | 0.93 / 0.96 | refused: 19 dated games this season, 30 needed |

- **"Total labelled":** the answer says "its total is not proven better than the league average".
- **Hungary:** home sides won by 2.7 points more than forecast (se 0.9). The rule sets no limit for that; read its handicaps with care.
- **Old results:** Spain women and Italy women end on 29 November, Serbia on 23 November, Chile on 1 November. More than 7 days after the last result the answer gives its day and age. More than 45 days after it, no number: Chile is refused from 17 December 2026.
- **Rows without a day** (Spain women 486, Bulgaria 279, Serbia 36) move a rating only after their last possible day. With v without: -0.017 [-0.030, -0.005], -0.018 [-0.030, -0.007], -0.002 [-0.004, +0.001]. Table: `results/extra_undated.csv`.
- **Women and men** of one league name are kept apart; women's sides under the men's name ("Sweden Basketligan", "Lulea (W)") get the women's league, or no number when there is none.
- No number of a league served before changed: 386 requests, 33 competitions, complete answers compared byte by byte.
