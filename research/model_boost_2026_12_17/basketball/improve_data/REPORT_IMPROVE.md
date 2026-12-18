# Basketball improvement round: DATA agent (18 December 2026)

**Research only.** This folder holds no model switch. It adds inputs the MODEL agent (`../improve_model/`) can import from
`features.py`, which is pure functions with no network. The coordinator's switch test applies to `predict_improved.py`,
not here.

## Verdict

**The NBA availability correction now works at prediction time with no live call. Replayed exactly as it would have run,
it is at least as accurate as the edge round's validated numbers.** Every other gap on the list is filled or partly
filled.

- **NBA availability at prediction time.** `features.nba_availability` reads three sources, in this order:
  1. the request's `Out:` line;
  2. the newest cached official injury-report PDF for that day;
  3. the played-last-game rule, from a player state that `refresh_daily.py` moves forward box score by box score.

  The cached report is used only if it was issued before `as_of`. Times with a UTC offset are converted to US Eastern,
  the report's own clock.

  **Replay test.** I rebuilt the state day by day for every NBA game from 1 Oct 2025 to 15 Dec 2026 (1,708 games). On
  each day, `features.py` got only what it would have had then. I compared the result with the boost GBM forecast on
  the out-of-time games (1 Jan to 15 Dec 2026, 1,205 games):
  - **Report path or `Out:` line: margin MAE −0.157 (95% −0.281 to −0.036).** The edge table gave −0.143 on the same
    games.
  - **Lag rule: margin MAE −0.086 (−0.166 to −0.005).**
  - Totals: −0.093 and −0.047. Both intervals include 0.

  The lag deltas match the edge table to 1e-4 on 99.4% of team-games. The report deltas match on 92–93%. Most of the
  rest are look-ahead in the edge table: it matched report names to players using boxes from later in the season (for
  example, Jalen Green, injured with Phoenix, was counted as "back" for Houston). Some were a bug here, now fixed: when
  the named player was not on the roster, a surname-only match could pick his brother ("Moritz Wagner" became Franz
  Wagner; "Dorian Finney-Smith" became Jabari Smith).
- **Daily cache.** `refresh_daily.py` was run today:
  - NBA player state through 17 Dec;
  - official reports for 15, 16 and 17 Dec (the last report of each day, which keeps "back from injury" current);
  - today's newest report (10:45 AM ET, 126 rows).
- **NCAA lines 2021-22 to 2024-25.** These come from ESPN core odds, about 24,000 games, at one request per second.
  - At hand-off, 2024-25 was being fetched: 4,526 of 6,292 games so far. 3,999 of them have closing and opening spread
    and total with real prices (the rest have no odds on ESPN). It is sane against results: closing margin MAE 8.94,
    home cover 49.4%, over 50.1%, mean open-to-close move 1.2 points.
  - Earlier seasons come next, in this order: 2023-24 (open and close), the first three weeks of 2025-26, then 2022-23
    and 2021-22. The last two have each book's last pre-tip line only, from 10–14 books; there is no opener.
  - The fetch keeps running (resumable). Rebuild with `python lines_tables.py ncaa`.
- **NBL 2026-27 lines.** 92 matches from betexplorer.com, with one book's (BetMGM US) main handicap, total and moneyline
  as listed before tip. 13 from late 2025-26 are also included. 103 of 105 join to the boost table's game ids. Closing
  margin MAE is 10.8 and home cover is 51%.
- **B.LEAGUE and KBL results, missing entirely before.**
  - B.LEAGUE: 6,538 top-tier games, 2016-17 to 17 Dec 2026, with play-offs; finals are marked neutral.
  - KBL: 4,156 games, 2012-13 to 17 Dec 2026.
  - New ratings fitted on them (`league_rating`) beat a league-only prior on the untouched 2023-2026 years:
    - B.LEAGUE margin MAE 10.36 against 12.33 (−1.97, interval −2.20 to −1.73).
    - KBL margin MAE 9.78 against 10.35 (−0.56, −0.80 to −0.30).
    - Winner log loss −0.108 (B.LEAGUE) and −0.038 (KBL) per game.
  - B.LEAGUE second tier results are in the table but not in the ratings: B2 has 4,682 games (2016-17 to 2025-26) and
    B.ONE 317 (2026-27).
- **NCAA travel and rest.** These cover 139,169 games. Since 2016 every venue site is geocoded, 99.9% of them to the
  exact city.
  - As a walk-forward correction to the boost GBM, the margin gain on test years 2023-2026 is small but real: −0.0053
    MAE (−0.0095 to −0.0010) on 24,215 games.
  - The total correction hurts slightly (+0.0032), so `features.py` corrects only the margin.
  - At prediction time, `ncaa_rest_travel_recent` uses the committed recent schedule and each team's last game site.

## Comparison numbers (results/improve_compare.csv)

Δ is the MAE change, or the log-loss change per game, with the input minus without it. Negative is better. The 95%
interval is a game bootstrap.

| Input | Comp | Family | Test period | Games | Δ | 95% interval |
| --- | --- | --- | --- | ---: | ---: | --- |
| `features.py` cached report / `Out:` line (replayed) | NBA | margin MAE | 2026-01-01..12-15 | 1,205 | **−0.157** | −0.281 to −0.036 |
| `features.py` cached report / `Out:` line (replayed) | NBA | total MAE | 2026-01-01..12-15 | 1,205 | −0.093 | −0.209 to +0.029 |
| `features.py` lag rule (replayed) | NBA | margin MAE | 2026-01-01..12-15 | 1,205 | **−0.086** | −0.166 to −0.005 |
| `features.py` lag rule (replayed) | NBA | total MAE | 2026-01-01..12-15 | 1,205 | −0.047 | −0.130 to +0.038 |
| edge table report (reference, has name look-ahead) | NBA | margin MAE | same | 1,205 | −0.143 | −0.270 to −0.020 |
| NCAA travel / time zone / altitude / distance from home | NCAA | margin MAE | 2023-2026 | 24,215 | **−0.0053** | −0.0095 to −0.0010 |
| same | NCAA | total MAE | 2023-2026 | 24,215 | +0.0032 | +0.0006 to +0.0057 (not used) |
| league ratings | B.LEAGUE | margin MAE | 2023-2026 | 2,991 | **−1.971** | −2.205 to −1.732 |
| league ratings | B.LEAGUE | total MAE | 2023-2026 | 2,991 | **−1.055** | −1.279 to −0.828 |
| league ratings | B.LEAGUE | winner log loss | 2023-2026 | 2,991 | **−0.108** | −0.121 to −0.094 |
| league ratings | KBL | margin MAE | 2023-2026 | 1,133 | **−0.564** | −0.800 to −0.305 |
| league ratings | KBL | total MAE | 2023-2026 | 1,133 | **−0.816** | −1.130 to −0.504 |
| league ratings | KBL | winner log loss | 2023-2026 | 1,133 | **−0.038** | −0.057 to −0.020 |

These are score-model accuracy gains. None of them is a log loss at the market's lines. Whether they survive the market
blend is the MODEL agent's test.

The baselines are:
- NBA and NCAA: the boost round's walk-forward GBM forecast (`oot_ext.parquet`).
- B.LEAGUE and KBL: a league-only prior. This is what `predict.py` can do for a competition it does not know, made fair:
  the league's running home edge and mean total.

The availability coefficients are the 1 January 2026 refit, so only games from 2026 are out of time. On all 1,702
replayed games the report path gives −0.089 (−0.191 to +0.008).

## What `features.py` offers (FEATURES_VERSION "2"; version 1 calls unchanged)

| Function | Use | Needs |
| --- | --- | --- |
| `nba_availability(home, away, game_date, out_values=None, as_of=None, cache_dir=None)` and `nba_availability_from_game(game, home, away, as_of)` | `adj_margin` and `adj_total` (points added to the score model's means), `variant` (rep_day / rep_eve / lag), `lag_adj_*` | The cache from `refresh_daily.py`, else the committed seed state (15 Dec). Refuses a state that is not before the game day. |
| `latest_injury_report(game_date, as_of)`, `latest_player_state(as_of, before)` | The pieces above | Same |
| `ncaa_rest_travel(home, away, game_date, neutral, venue, history)` and `ncaa_rest_travel_recent(...)` | Rest, back-to-back, games in 7 days, travel km, time-zone shift, distance from home, altitude edge, `travel_adj_margin` | `params/ncaa_venues.csv`, `params/ncaa_last_site.csv`, `../params/recent_games.csv.gz` |
| `league_rating(competition, home, away, game_date, neutral)` and `league_of(text)` | B.LEAGUE and KBL `mu_margin`, `mu_total`, `sd_*`, `p_home_win` | `params/league_ratings.json` (state 16/17 Dec 2026) |
| `load_table(name)` | Private training tables: `nba_availability`, `ncaa_rest_travel`, `ncaa_lines`, `nbl_lines`, `bleague_results`, `kbl_results` | `~/sports_private_data/.../improve_data/tables/` |

`ncaa_lines` and `nbl_lines` use the market round's `mk_games` column names: `spread_home`, `total`, `spread_open`,
`total_open`, `dec_*`, and `*_price_assumed`. That lets them be stacked under `mk_games.parquet`. `ncaa_lines` also
carries a cross-book consensus (`cons_spread_home`, `cons_total`, `n_books`) and `close_from` ("close" or "current").

## Daily operation (no live call at prediction time)

```
python improve_data/refresh_daily.py        # NBA boxes through yesterday (ET), last report of the 3 previous days, today's newest report
python improve_data/leagues.py refresh      # KBL / B.LEAGUE new results -> tables -> params/league_ratings.json
```

Run `refresh_daily.py` again close to tip-off to pick up the newest report. The cache lives in
`~/sports_private_data/model_boost_2026_12_17/basketball/improve_data/cache/`, or `$BB_IMPROVE_CACHE`.

## Sources, rules and leakage

- **NBA boxes:** the sportsdataverse release, and the ESPN site API for days the release lacks (owner override of ESPN
  robots, BOOST_SPEC.md).
- **NBA injury reports:** `ak-static.cms.nba.com` PDFs, one every 15 minutes. A not-yet-issued slot answers 403 "no such
  key", which counts as not found, as in the edge round.
- **NCAA lines:** ESPN core odds, one request per game, under the same override.
- **NBL lines:** betexplorer.com, plain HTML/JSON with no login and no robots.txt.
- **KBL:** the public JSON the official site itself calls (`api.kbl.or.kr`), with no token.
- **B.LEAGUE:** the official schedule pages (robots.txt disallows only named SEO bots).
- **Geocoding:** the US Census 2023 Gazetteer, plus a short manual table.

All fetches run at most one request per second per host and stop on any 403 or 429. No challenge or login was used.
Every fetched body has a sha256 receipt in the private `receipts.csv`. Raw files, prices and tables are private; only
aggregates are committed.

Leakage rules:
- A player state is used only if dated before the game day and before `as_of`.
- A report is used only if issued before `as_of`, and only for its own or the next day's games.
- Rest and travel use only the schedule and venue, which are known in advance.
- League ratings are a single time-ordered pass.
- Tuning choices use only development years: 2012–2022 for travel and before Aug 2022 for the league ratings.

## Limits

- **NCAA lines are incomplete at hand-off.** The fetch runs at the polite rate of about 0.95 requests per second, so it
  needs about 7 hours in total. 2024-25 comes first; 2021-22 and 2022-23 have no openers at all.
- **NBL lines** are one book's line as shown before tip, with no timestamp of the opener. 2025-26 has only 13 late
  matches, so they are not a history to fit on.
- **The `Out:` line and the cached report give identical numbers in the replay** because they were built from the same
  rows. A real request's list can differ from the official report.
- **Rest in `ncaa_rest_travel_recent`** is exact only while `../params/recent_games.csv.gz` reaches the day before the
  game (it ends 15 Dec 2026). `history_through` reports how far it goes.
- **Newly promoted B.LEAGUE clubs** start at rating 0 (average). A B2 rating link is not built yet.

## Files

- Code: `features.py`, `nba_state.py`, `refresh_daily.py`, `build_state.py`, `build_tables.py`, `validate_data.py`,
  `fetch_lines.py`, `lines_tables.py`, `leagues.py`, `league_ratings.py`, `ncaa_travel.py`, `coverage.py`,
  `tests/test_features.py`.
- Committed parameters: `params/nba_acc_state_2026-12-15.json.gz`, `params/ncaa_venues.csv`,
  `params/ncaa_last_site.csv`, `params/league_ratings.json`, `params/league_ratings_choice.json`.
- Results: `results/improve_compare.csv`, `coverage_summary.csv`, `lines_check.csv`, `availability_replay_check.csv`,
  `availability_replay_accuracy.csv`, `ncaa_travel_value.csv`, `ncaa_travel_coefficients.csv`,
  `league_ratings_value.csv`.
