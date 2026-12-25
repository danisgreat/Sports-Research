# Cricket improvement round: data (18 December 2026)

**Research only.** This doesn't change any card, rank, baseline or settlement. No bookmaker price is read or stored. Nothing is committed by this agent.

## Verdict

- **No new data source, on its own, makes the best model better at the standard the coordinator switches on.** Each group was tested out of time on 2018–2026 against the best model's own walk-forward probabilities. None improved log loss against the base with a 95% match-bootstrap interval entirely below zero.
- **The best lead is the announced XI's roles (`xi_roles`)** for T20 first-innings totals:
  - against an intercept-only correction: −0.0017 (−0.0032, −0.0001);
  - against the base: −0.0013 (−0.0029, +0.0002);
  - mean error: 25.52 → 25.39 runs.
  - The roles are bowling options, batting depth, top-order strike rate, new caps and changes from the last team sheet. They are known at the toss.
  - The MODEL agent should try them inside the mean model, which is a refit rather than this post-hoc correction.
- **A toss prior doesn't help pricing before the toss.** The lagged toss-tendency model predicts the toss winner's choice better than the competition rate: log loss −0.0080 (−0.0110, −0.0053). But P(side bats first) moves only −0.0012 (−0.0029, +0.0005) from 0.5. Mixing the batting-first and chasing prices with it instead of 0.5 changes nothing on four targets and is slightly worse on ODI over 10 (+0.00025). **Keep the 0.5/0.5 pre-toss mix.**
- **Weather (observed, from weather stations near the ground) didn't help** as a linear correction. It was neutral to slightly harmful on every target, including the chasing side's early overs, where dew should show. Two limits apply:
  - Cricsheet has no start times, so day and night games can't be told apart.
  - Weather is missing for 95% of 2026 games.
- **Venue and pitch history** (venue scoring relative to the level, recent-year scoring, volatility, wickets, chase ratio, pitch wear, bat-first win share) **adds nothing beyond the base model's own venue term.**
- **Afghanistan:** 387 men's matches (2009–2026, 352 settled first innings) now have totals, toss and venue from Wikipedia scorecards.
  - The same parser agrees with Cricsheet on 98.96% of 1,834 first-innings totals.
  - These rows have no ball-by-ball data, so powerplay lines on Afghanistan games still can't be settled or modelled. All 8 of the owner's logged Afghanistan lines are powerplay lines.

## Comparison numbers ([results/improve_compare.csv](results/improve_compare.csv))

All figures are log loss, out of time, 2018–2026. The 95% intervals are match-bootstrap. Negative means better.

**Toss and batting order** ([results/improve_data_toss.csv](results/improve_data_toss.csv)):

| Comparison | n | Base | New | Difference (95% interval) |
|---|---:|---:|---:|---|
| Toss winner chooses to bat: tendency model vs competition context | 15,069 tosses | 0.6427 | 0.6347 | **−0.0080 (−0.0110, −0.0053)** |
| P(named side bats first) vs 0.5 | 30,138 sides | 0.6931 | 0.6920 | −0.0012 (−0.0029, +0.0005) |
| Pre-toss price with q vs 0.5: T20 total | 20,540 contracts | 0.52012 | 0.52018 | +0.00006 (−0.00019, +0.00031) |
| T20 over 6 / Hundred 25 balls | 23,090 | 0.54675 | 0.54674 | −0.000003 (−0.00003, +0.00003) |
| ODI total | 4,360 | 0.54694 | 0.54696 | +0.00002 (−0.00039, +0.00043) |
| ODI over 10 | 5,766 | 0.58210 | 0.58236 | +0.00025 (+0.00003, +0.00049), worse |
| ODI over 5 | 5,828 | 0.50372 | 0.50369 | −0.00003 (−0.00024, +0.00016) |

**Feature groups as a walk-forward correction of the base mean** ([results/improve_data_groups.csv](results/improve_data_groups.csv)). For each year Y, a ridge regression of the base residual on the group's columns was fitted on earlier innings. It was applied only where all of the group's columns are present. The tables show the difference against the base, then against an intercept-only correction.

T20 targets:

| Group | T20 total (11,413) | T20 over 6 (11,962) | T20 over 6, chasing side (11,545) |
|---|---|---|---|
| xi_roles (at toss) | −0.0013 (−0.0029, +0.0002) / **−0.0017 (−0.0032, −0.0001)** | −0.0002 (−0.0013, +0.0009) / −0.0009 (−0.0020, +0.0001) | +0.0011 / −0.0002 |
| xi_roles_last (pre-toss) | +0.0001 / −0.0003 | +0.0005 / −0.0003 | +0.0014 / +0.0001 |
| venue history | −0.0000 / −0.0004 | +0.0011 / +0.0003 | +0.0006 / −0.0007 |
| toss known (won toss, chose bat) | +0.0000 / −0.0003 | +0.0006 / −0.0001 | +0.0010 / −0.0003 |
| weather | +0.0004 / +0.0001 | +0.0011 / +0.0004 | +0.0020 / +0.0007 |

ODI targets:

| Group | ODI total (2,708) | ODI over 10 (2,975) | ODI over 5 (2,982) |
|---|---|---|---|
| xi_roles (at toss) | +0.0020 / +0.0001 | +0.0005 / −0.0011 | −0.0002 / −0.0011 |
| xi_roles_last (pre-toss) | +0.0023 / +0.0004 | +0.0020 / +0.0005 | +0.0015 / +0.0006 |
| venue history | +0.0028 / +0.0009 | +0.0030 / +0.0014 | +0.0019 / +0.0010 |
| toss known (won toss, chose bat) | +0.0020 / +0.0001 | +0.0015 / −0.0001 | +0.0010 / +0.0001 |
| weather | +0.0032 / +0.0013 | +0.0031 / +0.0016 | +0.0023 / +0.0014 |

The intercept-only correction itself costs between +0.0004 (T20 total) and +0.0019 (ODI total), because the base is already centred. That is why most "vs base" figures are positive. The interval for every cell is in the CSV.

**Monte Carlo** ([results/simulation.json](results/simulation.json)). There were 1,368,968,000 draws, from seed 20261319: 2,000 chase draws per side for the pre-toss contracts, plus the match-bootstrap resamples.

## What was built

### Data (private, `~/sports_private_data/model_boost_2026_12_17/cricket/improve_data/`)

| Table | Rows | Source | Coverage |
|---|---:|---|---|
| `features_improve.parquet` | 40,502 innings (20,429 matches) | Cricsheet all_json (16 Dec 2026), plus the sources below | toss, venue history and XI roles for 100% of innings; last-sheet roles 95–99% |
| venue coordinates (`venue_geo.csv`) | 664 venue/city pairs | English Wikipedia articles (`/wiki/` only); 3 labelled hand-entered city fixes | 95.6% of matches |
| weather (`weather_matches.parquet`) | 16,337 matches | Meteostat bulk hourly (297 station files); NOAA ISD via the NCEI access service for 70 more 2025 games | 89.5% of 2012–2025 matches; **4.6% of 2026** (Meteostat and ISD stop around March 2026) |
| `afghanistan_innings.parquet` | 767 innings, 387 matches | English Wikipedia scorecard templates (89 articles) | ODI 211, T20I 176 matches, 2009–2026 |
| `wiki_daynight.parquet` | 1,834 Cricsheet internationals | start time and day/night fields of the same templates | 1,397 with a start time |

- **Receipts.** `receipts_weather.json` (SHA-256 per station file), `receipts_ncei.json` (URL and SHA-256 per station), `receipts_afghanistan.json`, and `venue_geo.csv` (SHA-256 per article).
- **Committed coverage tables.** [results/coverage_summary.csv](results/coverage_summary.csv) (share of first innings with each group, by format and year), [results/afghanistan_coverage.csv](results/afghanistan_coverage.csv) (counts only) and [results/wiki_crosscheck.csv](results/wiki_crosscheck.csv).

### Code (this folder)

- **[features.py](features.py)** is the module the MODEL agent imports. It has pure functions and no network calls.
  - Loaders: `load` / `attach` (feature table keyed by `match_id`, `inns`), `load_afghanistan` and `load_daynight`.
  - Column map: `COLUMNS`, `GROUPS` and `TIMING` (`pre_toss`, `at_toss` or `weather`).
  - Toss maths: `p_bats_first`, `mix_pre_toss`, and `toss_prior_for(team, opp, fmt, gender, comp, venue)` from the committed [params/toss_tendencies.json](params/toss_tendencies.json).
  - Venue: `venue_meta(venue)` from [params/venues_meta.json](params/venues_meta.json), and `venue_key`, which is identical to the base model's.
  - Weather: `dew_point_c`, `rel_humidity`, `dew_flag`, and `parse_weather_line`, which reads a request's `Weather:` line.
- **The build scripts:**
  - [build_features.py](build_features.py): toss, venue and XI roles. The toss settings were chosen on 2012–2017 decisions ([toss_tune.csv] private).
  - [geo.py](geo.py), [weather.py](weather.py), [ncei_fill.py](ncei_fill.py) and [afghanistan.py](afghanistan.py).
  - [wiki_crosscheck.py](wiki_crosscheck.py), [evaluate.py](evaluate.py) and [coverage.py](coverage.py).
- **Tests:** [tests/test_features.py](tests/test_features.py), 9 tests. They cover the pure functions, symmetry, that the lagged features use only earlier games (a venue's first game has no history), and that row order is kept.

Rebuild order (about 10 CPU minutes plus downloads; network steps run at 1 request a second or slower):

```
python build_features.py; python geo.py; python weather.py; python ncei_fill.py
python afghanistan.py; python wiki_crosscheck.py; python evaluate.py; python coverage.py
```

## Sources and access decisions

- **Open-Meteo wasn't used.** The repository's SOURCE_ACCESS_AUDIT.csv records `api.open-meteo.com` and `archive-api.open-meteo.com` as BLOCKED_FOR_AI by robots. Meteostat bulk (ALLOWED) serves the same station observations.
- **NASA POWER wasn't used.** Its robots file disallows `/api/` and names anthropic-ai. One probe request was made before the robots file was read, and its response wasn't kept.
- **NOAA NCEI:**
  - `/data*` is disallowed, so it wasn't used;
  - the `/access/services/data/v1` service is allowed and was used;
  - it has no 2026 observations either.
- **Statsguru (stats.cricinfo.com) wasn't used.** Its robots file disallows `template=results`, which is the innings-by-innings view.
- **ESPNcricinfo, Cricbuzz, CricketArchive and HowSTAT weren't used.** They are blocked or carry RULES_UNKNOWN in the audit.
- **Wikipedia:**
  - It answered HTTP 429 once, to geo.py at about venue 500 of 664. Geo.py stopped and built its table from cached pages.
  - After a pause, afghanistan.py fetched at 1 request every 2 seconds and got no 429.

## Limits and what would help

- **Weather is the observed weather, not a forecast.** 2026 is almost uncovered.
  - Without start times, the dew test couldn't isolate night games.
  - Only 1,834 internationals have a Wikipedia start time or day/night flag. Too few T20 leagues are covered to test dew properly.
  - Recording `Weather:` (with dew yes/no) and the start time in each request would start the right series.
- **Afghanistan rows are totals only.** They can feed Afghanistan's team-total history and toss/venue history. A model refit is needed to bring them into the base ratings. That is not done here; it is the MODEL agent's choice.
- **The group test is a post-hoc linear correction of the base mean.** A refit of the mean model with these columns, which is the MODEL agent's job, could find more. It could also find less, since the intervals above are wide.
