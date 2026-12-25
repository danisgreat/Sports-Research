# American football: DATA improvement round, 18 December 2026

## Verdict

**Three new pre-game information blocks improve the score model out of time, and two long-standing line gaps are closed.
None of the new blocks beats the closing line, so nothing here changes "never BET".**

- **College starting quarterbacks (new, 2014-2026).** No free starter history existed. The starter is now taken from
  the cfbfastR-data play-by-play passer identities. On FBS games in the test years 2023-2026, a residual block built
  from the starters cut margin MAE by 0.057 points (95% interval −0.093 to −0.020). It also cut margin log loss by
  0.0028 (−0.0044 to −0.0011) and winner Brier by 0.0011 (−0.0017 to −0.0004). The development years 2016-2022 point
  the same way.
- **NFL injury reports (new).** The nflverse weekly final reports for 2009-2026 are weighted by each player's usual snap
  share. On top of the edge round's v2 model, which already has QB, weather and travel, NFL test-year margin MAE fell by
  0.028 (−0.054 to −0.002). Margin log loss fell by 0.0019 (−0.0033 to −0.0005) and winner Brier by 0.0011
  (−0.0018 to −0.0004). On the development years the gain is smaller and its interval includes 0.
- **College "key player absent" proxy (new, 2014-2026).** This block is computed after the game. On the test years it
  cut FBS total MAE by 0.020 (−0.035 to −0.005). It is small, and it can only stand in for an availability report.
- **At the lines (final run; this check was run three times as the opener data grew, see below):**
  - The college starting-QB block still helps against the **opening** spread: test log loss −0.0012 (−0.0020 to
    −0.0004) against the line's 0.5, a 51.7% side hit over 3,496 games.
  - Against the **closing** spread it adds nothing (−0.0001, −0.0003 to +0.0000).
  - The NFL injury block helps against **NFL openers**: −0.0041 (−0.0076 to −0.0005), a 54.6% side hit over 1,081
    games.
  - It adds nothing at the close (+0.0003, −0.0001 to +0.0006).
  - Neither is a bet: the starter and the injury report are known only after the opener is posted, and by then the
    line has moved.
- **NFL openers 2022-2026 (closed):**
  - 2022 has timestamped line movement for all 284 games (ESPN core API, teamrankings history). It gives the look-ahead
    line, the weekly opener and the close, each with its time and price.
  - 2023-2026 openers with prices come from the public greerreNFL/nfelo repository: spreads in every season, totals
    from 2024.
  - 2024-2026 per-book open and close lines with prices, regular season and preseason, come from the ESPN core API:
    99-100% of games.
  - Together, every NFL game from 2009 to 2026 now has an opener.
- **College opening prices (new):** DraftKings open and close lines **with prices** come from the ESPN core API.
  They cover 100% of 2026 FBS games and 91% of 2026 FCS games; 2026 previously had no college line source at all.
  A 250-game 2025 sample (ESPN BET) was also fetched for the cross-check. College 2023-2024 and the rest of 2025 were
  not fetched; `python3 fetch.py espn_odds` resumes from the cache.
- **Weather forecasts instead of observations:**
  - Archived NOAA GFS MOS forecasts, issued at least 24 h before kick-off, track the observed kick-off weather closely:
    temperature r = 0.976 (MAE 2.6 °F) and wind r = 0.77 (MAE 2.5 mph, +1.0 mph bias), over 348 NFL games.
  - So the observed values the edge round used are a fair stand-in for a forecast. Weather was already worth little.
  - Coverage is partial: Iowa Mesonet and Open-Meteo both answered 429 and were not retried.
- **Venue and neutral site, college:** the ESPN and CFBD neutral flags agree on 99.37% of 30,371 games (99.9% or more
  from 2021). A per-game venue table is in `features.venue`.
- **CFL playoffs:** the 2023-2026 play-offs (20 games) were added from the official cfl.ca schedule API. It agrees with
  the games table on 789 of 790 shared regular-season games. **The 2021 and 2022 play-offs are still missing:** cfl.ca
  has no scores for them and Wikipedia answered 429.

## Comparison numbers (`results/data_value_compare.csv`, `results/value_at_line.csv`)

Protocol: the same stage-4 residual ridge as the edge round, fitted walk-forward (for test year Y, on 2014..Y-1, with a
4-year half-life). The penalty, and whether to use the block at all, were chosen on 2016-2022 only. 2023-2026 was scored
once. The v1 stage-3 distributions are unchanged. Intervals are game-bootstrap 95% (2,000 draws). Log loss is the mean
over the five thresholds centred on the base model, as in `experiments.prob_metrics`.

| Block | Base | Period | Games | Margin MAE | Margin log loss | Winner Brier | Total MAE |
|---|---|---|---:|---|---|---|---|
| College starting QB | v1 | dev 2016-22 | 5,877 FBS | −0.032 (−0.063, +0.001) | −0.0017 (−0.0031, −0.0002) | −0.0008 (−0.0014, −0.0003) | not selected |
| College starting QB | v1 | **test 2023-26** | 3,672 FBS | **−0.057 (−0.093, −0.020)** | **−0.0028 (−0.0044, −0.0011)** | **−0.0011 (−0.0017, −0.0004)** | not selected |
| NFL injury report | v2close | dev | 1,890 | −0.007 (−0.022, +0.007) | −0.0005 (−0.0012, +0.0003) | −0.0003 (−0.0007, +0.0001) | not selected |
| NFL injury report | v2close | **test** | 1,106 | **−0.028 (−0.054, −0.002)** | **−0.0019 (−0.0033, −0.0005)** | **−0.0011 (−0.0018, −0.0004)** | not selected |
| College absent proxy | v1 | test | 3,672 FBS | −0.009 (−0.018, −0.000) | −0.0004 (−0.0009, −0.0000) | −0.0001 | **−0.020 (−0.035, −0.005)** |

- Fitted effects, 2026 refit:
  - A new home QB (fewer than 3 starts) costs 1.8 points of college margin.
  - Each unit of QB value above the team's recent starters is worth 0.76 points.
  - In the NFL, each 1.0 of usual offensive snap share listed Out or Doubtful costs 0.40 points of margin, and the same
    on defence costs 0.29.
- FCS was not selected: its play-by-play passer data begin in 2022, so the development years carry no signal.

At the line: a logistic slope on the block's walk-forward adjustment, with the line's 0.5 as offset, fitted on
2016-2022 and scored on 2023-2026.

- **Disclosure:** this diagnostic was scored on the test years three times, and the slope (fitted on 2016-2022) never
  changed between runs. Only the set of test games with an opener grew:
  1. Run 1, before the ESPN 2024-2026 openers existed: `results/value_at_line_run1.csv`.
  2. Run 2, before the nfelo join handled relocated-team codes: `results/value_at_line_run2.csv`.
  3. The final run, below.
- It is a diagnostic, not a betting rule. Nothing here was frozen as a rule.

| Block | Line | Test games | Log loss vs 0.5 (95%) | Side hit | Run 1 |
|---|---|---:|---|---:|---|
| College starting QB, spread | opening | 3,496 | **−0.0012 (−0.0020, −0.0004)** | 51.7% | −0.0011 (−0.0020, −0.0001), 2,601 |
| College starting QB, spread | closing | 3,573 | −0.0001 (−0.0003, +0.0000) | 50.5% | same |
| NFL injury report, spread | opening | 1,081 | **−0.0041 (−0.0076, −0.0005)** | 54.6% | −0.0025 (−0.0063, +0.0013), 950 |
| NFL injury report, spread | closing | 1,070 | +0.0003 (−0.0001, +0.0006) | 48.1% | same |
| College absent proxy, spread | opening | 1,465 | −0.0010 (−0.0035, +0.0016) | 51.9% | |
| NFL v2close (QB + weather + travel), total | opening | 819 | −0.0029 (−0.0079, +0.0022) | 53.4% | −0.0012, 714 |
| NFL v2close, spread | opening | 1,088 | +0.0002 (−0.0002, +0.0007) | 47.4% | |

**Timing caveat (QB and absences).** The starter used is the one who actually started, which is known only once the
starter is announced or the inactives are out. A bet at the opener does not know this. The opener gain therefore
measures what the opening line misses, not a bet that could be placed when the line is posted. The same caveat applies
to the NFL v2 model.

## What was built

Private tables: `~/sports_private_data/model_boost_2026_12_17/american_football/improve_data/tables/`.

| Table | Rows | What |
|---|---:|---|
| `cfb_qb_starts.parquet` | 27,786 team-games (13,991 games, 2014-2026) | De-facto starting QB (the team's first dropback by a player rostered at QB, else by a player with ≥ 25% of the dropbacks), the primary passer, and passing totals. On NFL 2023-24 the same rule picks the official starter on 96.8% of 1,140 team-games. |
| `cfb_absent.parquet` | 28,076 team-games | Players with ≥ 10% of the team's touches over its previous 3 games who had no touch in this game. |
| `nfl_injury_games.parquet` | 15,096 team-games (reports 2009-2026; snap roles 2013+) | Snap-weighted Out/Doubtful and Questionable for offence and defence, starters out, QB out. |
| `openers.parquet` | 1,825 college and 971 NFL/preseason book opens; 284 NFL 2022 movement games | ESPN core API open and close lines with prices, and the NFL 2022 timestamped movement (look-ahead, weekly opener and close, with times). |
| `nfl_nfelo_lines.parquet` | 4,854 NFL games 2009-2026 | nfelo opening and closing lines with prices. |
| `weather_forecast.parquet` | 2,624 outdoor NFL games | GFS MOS day-before and pre-kick forecasts, plus Open-Meteo d1/d2 where fetched. |
| `venue.parquet` | 37,515 college games | ESPN and CFBD neutral flags, venue, the usual home venue. |
| `cfl_playoffs.csv` | 20 games (2023-2026) | In the games-table format, ready to append (`source=cfl_ca_api`). |

The code in this folder (committed files, each under 5 MB) is listed below. Raw responses and receipts (URL, status, bytes, sha256, UTC time) are in `raw/receipts.csv` (private).

- `fetch.py`: every download, cached. At most 1 request per 1.1-2 s per host. A 403 or 429 stops that host.
- `build.py`: the clean tables, the cross-checks and the coverage summary.
- `features.py`: **the module for the MODEL agent**: pure functions, no network.
  - `college_qb(games)` and `college_qb_live(team_id, qb_name, as_of)` (for a live `QB:` line)
  - `college_absent`, `nfl_injuries`
  - `openers(games, market=edge/market.csv)`, with the chain ESPN movement > ESPN book > edge market table > nfelo
  - `weather_forecast`, `venue`, `build_all`
  - `FEATURES` (meaning and when knowable)

  Pass `model.load()` as `games` to align with the fold arrays.
- `value.py`: the comparison numbers above.
- `tests/test_features.py`: 4 tests, which cover alignment, leakage, the live lookup and the mappings.

## Coverage (`results/coverage_improve_data.csv`; cross-checks in `results/openers_crosscheck.csv`, `results/cfl_crosscheck.csv`, `results/weather_forecast_vs_observed.csv`)

- **College starting QB (both sides identified):**
  - FBS 2014-2022: 90-95% of games.
  - FBS 2023-2026: 99-100%.
  - FCS 2022-2026: 66-93%.
  - No data before 2014 (the player_stats files start there).
- **NFL injury reports:** every NFL game 2009-2026. Snap-share weights exist from 2013.
- **NFL openers (100% of games, 2009-2026):**

  | Years | Opener source |
  |---|---|
  | 2015-2021 | sportsbookreviewsonline (edge table) |
  | 2022 | ESPN timestamped movement |
  | 2024-2026 | ESPN book opens with prices |
  | 2023 and 2009-2014 | nfelo |

  The chain is ESPN movement > ESPN book > edge table > nfelo.
- **How well the line sources agree:**
  - Openers differ by book and by time: different books open at different numbers.
    - nfelo against sportsbookreviewsonline is within 0.5 points on 62% of 1,884 games and within 1.5 on 86%. That is
      the same level as the cfbfastR-vs-SBR college opener check (62%).
    - The ESPN college opener (ESPN BET) equals the mirror's ESPN Bet opener on 4 of 4 games. Against other books'
      openers it is within 0.5 on 34-51%.
  - Closing lines agree well, which confirms the parsing and the sign:
    - nfelo against nflverse: spread within 0.5 on 93% of 4,037 games, total on 98%.
    - ESPN book closes against nflverse: within 0.5 on 86% of 774 NFL games, and within 1.5 on 99%.
    - ESPN 2022 movement closes against nflverse: within 0.5 on 86%, and within 1.5 on 97%.
    - ESPN college closes against the cfbfastR mirror: within 0.5 on 85% of 240 games, and within 1.5 on 96%.
- **Opening prices:**
  - NFL: 85-100% of games from 2022.
  - College: 2026 FBS 100%, 2026 FCS 91%, and the 2025 sample.
  - Earlier college openers have no price, so the −110 assumption stays for 2016-2025.
- **Weather forecasts:** MOS day-before forecasts exist for about 10% of outdoor NFL games, at 4 stadiums
  (Baltimore, Foxborough, Buffalo, Atlanta open-roof), in 2012-2026.

## Sources and refusals (`results/sources_improve_data.csv`)

| Host | Status |
|---|---|
| raw.githubusercontent.com: cfbfastR-data, nfelo, armstjc | all 200 |
| nflverse-data releases | all 200 |
| sports.core.api.espn.com | 3,835 requests, all 200. Its robots.txt answers 403, so it was used under the owner's 17 Dec override, with the measured cross-checks above. |
| cfl.ca API | robots allows all |
| mesonet.agron.iastate.edu | **429 after 50 requests: stopped** |
| previous-runs-api.open-meteo.com | **429 after 5: stopped** |
| en.wikipedia.org | **429 after 1: stopped** |
| thesportsdb | **403: not used** |

None of these refusals was retried or worked round. Several other agents share this network.

## Still open

- **College injuries.** No free pre-game history exists. The absence proxy is computed after the game. Record `Out:`
  lines in college requests.
- **College starters before 2014, and FCS before 2022.**
- **CFL 2021-2022 play-offs.**
- **CFL lines.**
- **Weather forecasts for the other outdoor stadiums.** Mesonet and Open-Meteo could be resumed on a later day without
  code changes: the fetch is cached and resumable.
- **NFL 2023 per-book openers with posted times.** nfelo gives a single opener per game, without the book or the time.
