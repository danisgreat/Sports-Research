# Australian rules (AFL, AFLW): improve_data, 18 December 2026

Research only. Nothing here changes live picks, ranking rules or logs. Not committed.

## Verdict

- **Pre-game weather forecasts are the one new input that clearly helps.** These are Open-Meteo "previous runs", the model
  run made about 1 day before the game, for AFL and AFLW 2024-2026 (962 games with both values). The weather correction
  is fitted on archived "observed" weather in earlier years and then applied to the forecast. Out of time it lowers the
  score model's grid log loss by **-0.0047 (95% game-bootstrap -0.0070 to -0.0025)** and the total MAE by 0.45 points.
  - It helps in both competitions: AFL -0.0046 (-0.0074 to -0.0017); AFLW -0.0051 (-0.0091 to -0.0011).
  - On the same games, the archived weather gives -0.0027 (-0.0055 to 0.0000).
  - So the best model's weather correction (p_model_info) can be fed a forecast at bet time without losing its value.
- **Named Thursday selections (afl.com.au TEAMS articles, timestamped) help the score model a little, from 2023 on.**
  - Counts version (injury outs and number of changes, home minus away), both competitions, 2023-2026: -0.0014
    (-0.0028 to -0.0001), 1,258 games.
  - It was worse in 2021-2022, when the fit had only the shortened 2020 season (and 2021) to learn from.
  - Player-value version (AFL): -0.0005 (-0.0021 to +0.0010), nothing.
  - Against the Betfair close there is nothing in the AFL. AFLW has a weak same-sign hint in both periods: named changes
    t = -1.2 in development and -1.8 in the test, -2.1 over all years. It is not a rule and not a bet.
- **Venue, umpires and the AFLW venue history do not help.**
  - Umpires (AFL): +0.0001.
  - Venue total effects help the AFL a little (-0.0008, interval includes 0, 2016-2026). They hurt AFLW totals:
    +0.0037 (+0.0019 to +0.0057).
  - A same-competition AFLW venue effect does not fix this (+0.0041). **Do not apply venue total effects to AFLW.**
- **Bets:** none. No frozen rule was made or touched here. The DATA agent does not bet. The forecast-rain hint against the
  close is below and is a hypothesis only.

## Comparison numbers (results/improve_compare.csv)

Each row compares the out-of-time "boost" walk-forward projections with the same projections plus one linear correction
of the residual. The correction is refitted each 1 January on earlier years. Metrics: grid log loss of validate.prob_metrics
on the same games; the change has a 95% game-bootstrap interval. Negative means the input helps.

| Input | Games | Log loss change (95%) | Brier base -> with | MAE change |
|---|---|---|---|---|
| Weather FORECAST (run ~1 day before), both, 2024-2026 | 962 | **-0.0047 (-0.0070, -0.0025)** | 0.1882 -> 0.1862 | total -0.45 |
| ... AFL | 650 | -0.0046 (-0.0074, -0.0017) | 0.1912 -> 0.1893 | total -0.51 |
| ... AFLW | 312 | -0.0051 (-0.0091, -0.0011) | 0.1814 -> 0.1794 | total -0.33 |
| Weather archive ("observed"), same games | 962 | -0.0027 (-0.0055, 0.0000) | 0.1882 -> 0.1870 | total -0.27 |
| Named selections, counts, both, 2023-2026 | 1,258 | **-0.0014 (-0.0028, -0.0001)** | 0.1886 -> 0.1881 | margin -0.10 |
| ... AFL 2023-2026 | 837 | -0.0011 (-0.0028, +0.0005) | 0.1909 -> 0.1906 | margin -0.13 |
| ... AFLW 2023-2026 | 421 | -0.0020 (-0.0046, +0.0006) | 0.1834 -> 0.1826 | margin -0.04 |
| ... both, 2021-2026 (includes the 2021-22 fits on 2020) | 1,864 | +0.0038 (+0.0014, +0.0063) | 0.1847 -> 0.1863 | margin +0.33 |
| Named selections, AFLW "New" players + injury outs, 2023-2026 | 421 | -0.0025 (-0.0070, +0.0020) | 0.1834 -> 0.1824 | margin -0.04 |
| Named selections, player value of ins minus outs (AFL), 2023-2026 | 835 | -0.0005 (-0.0021, +0.0010) | 0.1910 -> 0.1909 | margin -0.02 |
| Venue total, AFL 2016-2026 | 2,270 | -0.0008 (-0.0017, +0.0001) | 0.1870 -> 0.1866 | total -0.08 |
| Venue total, AFLW 2016-2026 | 825 | +0.0037 (+0.0019, +0.0057) | 0.1791 -> 0.1798 | total +0.08 |
| Venue total, same competition only, AFLW 2016-2026 | 825 | +0.0041 (+0.0020, +0.0062) | 0.1791 -> 0.1798 | total +0.07 |
| Venue margin, both 2016-2026 | 3,095 | +0.0005 (-0.0005, +0.0015) | 0.1850 -> 0.1852 | margin +0.09 |
| Umpires (AFL), 2016-2026 | 2,268 | +0.0001 (-0.0003, +0.0005) | 0.1870 -> 0.1870 | total +0.01 |

Against the Betfair close (results/feature_vs_close.csv): OLS of (result - closing median) on the input. Development is
2021 to Aug 2024; the test is Sep 2024 to 2026.
- **Forecast rain, AFL totals:** slope -11.2 points per log(1+mm), s.e. 4.4, t = -2.5 in the test (442 games).
  - In development the slope is -4.0, s.e. 9.5 (207 games, 2024 only).
  - The close does move with the forecast: (close - model total) -11.7 per log(1+mm), t = -13. It may not move far enough.
  - This is a hypothesis for 2027 with recorded prices and bet-time forecasts. It is not a finding: the test years have
    already been looked at.
- Named selections, AFL: nothing. Value slope -0.004, t = -0.2. Injuries t = -0.7.
- Named selections, AFLW: changes t = -2.1 and injuries t = -1.9 over all years, with the same sign in both periods.
  - Few games (156 development, 187 test).
- Venue and umpires: nothing (|t| < 1).

## What was built

| Data | Source | Coverage | Private table |
|---|---|---|---|
| Named selections with publication time | aflapi.afl.com.au content API: the "TEAMS:" club-selections article (Wednesday/Thursday evening for AFL), with In/Out and reasons, "New", and full line-ups where printed; also "Final teams"/late-change articles | AFL 2020-2026: 134/162, 191, 190, 202, 212, 207, 214 games a year. AFLW 2021-2026: 58/68, 167/174, 95/99, 102/108, 116/117, 107/117. None usable before 2020 (articles were not linked to matches). | tables/selection_articles.csv (1,173 articles), selection_changes_raw.csv, selection_games.csv |
| Full named line-ups (B/HB/C/HF/F/Foll/I-C) | the same articles | mostly AFLW 2021-2022 (225 games); a few later games | columns named / n_named in selection_changes_raw.csv |
| Weather forecasts | previous-runs-api.open-meteo.com: hourly rain, wind, temperature, gusts as forecast by the runs about 1, 2 and 3 days before, and the latest ("day 0") | AFL 650 and AFLW 342 games, 2024 to Nov 2026 (all games with coordinates) | tables/weather_forecast_games.csv |
| Umpires | match_meta.csv (best model, afltables) | AFL 2012-2026 | in feature_table.csv |
| Venue history, AFLW included | results table | 2012-2026; AFLW suburban grounds added with approximate coordinates | in feature_table.csv |

Committed: features.py (the interface), build_features.py, fetch_selections.py, fetch_weather_fc.py, eval_features.py,
check_selections.py, common.py, params/feature_state.json (venue, same-competition venue and umpire effects as of 15 Dec
2026, 17 KB), results/*.csv, tests (7 pass). Private: ~/sports_private_data/model_boost_2026_12_17/australian_rules/improve_data/
(raw responses, gzipped, with raw/receipts.tsv: one line per request with time, URL, bytes and sha256).

### For the MODEL agent (features.py; the interface is unchanged, columns were only added)

- `load_feature_table()` gives one row per game (comp, date, home, away) with every column in `FEATURES`.
  - New this run: `venue_total_rel_comp`, `sel_n_new_h/a`, `sel_n_named_h/a`, `wxfc1_rain`, `wxfc1_wind`, `wxfc0_*`,
    `wxfc2_rain`.
- `game_features(game)` maps a request's `Weather:` line to `wxfc1_*`, as well as to `wx_*`, because a request's
  weather is a forecast.
- Recommended uses:
  1. The weather total correction, with coefficients fitted on `wx_rain`/`wx_wind` (archive) and applied to `wxfc1_*`:
     `log1p(rain) * mu_total/100` and `wind * mu_total/1000`, roof = 0. This is validated above.
  2. The named-selection counts on margins (`sel_n_out_inj_h - sel_n_out_inj_a`, `sel_n_changes_diff`). Fit them on
     2021 onward and leave out 2020: its 16-minute quarters change the residual scale.
  3. No venue total effect for AFLW.
- `wxfc0_*` is not a pre-game value. Open-Meteo's "day 0" series matches the archive in 99.9% of games (rain within
  0.05 mm), so it is the same near-observed series. It is kept only as a diagnostic.

## Checks and caveats

- **Timing.** Every TEAMS article used was published before the bounce. The median lead is 46 hours (AFL 2023-2026) and
  23-46 hours for AFLW (results/selection_checks.csv). Where a game has several TEAMS articles, the feature uses the
  earliest. Late-change articles are counted separately (`sel_late_changes`, 6-50 games a year).
- **Named vs played** (AFL, compared with afltables as-played line-ups, an independent source):
  - A named "Out" for injury or omission did not play in 98.5-99.1% of cases in 2020 and 2024-2026.
  - In 2021-2023 the figure is 83-87%. In those years the "Out" lists also name last week's medical sub (listed as
    "medi-sub", often the sub again) and use other wordings.
  - A named "In" played in 79-86% of cases. The gap is late changes and name matching (initial plus surname, from
    "C.Curnow"-style names).
- **Weather source and rules.** Open-Meteo's robots file disallows all agents, and the repository's source audit marks
  api.open-meteo.com as BLOCKED_FOR_AI.
  - The fetch was made under the owner's 17 December 2026 override for bulk historical data, as other sports' data agents
    did. It is labelled robots_overridden_by_owner_2026-12-17 in results/sources_improve_data.csv.
  - No 403, 429, challenge or login was got round. There were 352 month requests plus 128 earlier per-game requests (480 receipts):
    every one answered 200, and none failed or was refused.
  - Cross-check: day 0 matches the archive in 99.9% of 962 games. The forecast from 1 day before agrees with the archive
    on "wet (>3 mm) or not" in 97.6% of games. Correlations: log rain 0.69, wind 0.89.
- **afl.com.au / aflapi**: afl.com.au robots ALLOWED; aflapi has no rules file (source audit 8 Nov 2026).
  - Every request answered 200.
  - The AFL's tokenised line-up feed (api.afl.com.au matchRoster) was not used.
- **AFLW player values do not exist** (afltables has the AFL only), so AFLW selection features are counts: ins, outs by
  reason, "New" players, and named line-up size.
- **The selection test is short.** Named selections start in 2020, so out-of-time fits with at least two seasons exist
  only from 2023.
  - The 2023-2026 window was chosen as the "test" in the earlier run, before these numbers were seen. The 2021-2026 row
    is shown as well.
- Season 2020 (16-minute quarters) is in the base walk-forward as it was. It distorts any fit trained mainly on 2020.
