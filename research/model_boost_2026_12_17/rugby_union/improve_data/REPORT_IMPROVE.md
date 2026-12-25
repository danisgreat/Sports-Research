# Rugby union improvement round: DATA agent (18 December 2026)

## Verdict

**The five data gaps are now filled, but none of the new inputs improves the predictions on the held-out years. Do not
switch `best/predict_best.py` on account of this data.**

All coefficients were fitted on development games up to 31 Dec 2022, or taken frozen from the best model. They were
tested once on 1 Jan 2023 to 15 Dec 2026. Each figure is "with" minus "without", with a 95% game-bootstrap interval,
so negative means better. No figure has an interval wholly below 0. 9 cells were tried, giving 14 test comparisons
(`results/improve_compare.csv`). The score model's own walk-forward was also re-run with the new rows and flags in
place (`results/improve_rerun.csv`). Its base run reproduces `fold_predictions.npz` exactly (max abs difference 0.0).

- **Pro D2 2020-21 onward: 1,528 games added**, plus 10 League One 2021-22 games.
  - Source: the Kaggle archangel0x01 v4 games table (MIT).
  - Cross-check: it agrees with games.csv's Wikipedia Pro D2 scores on 99.0% of 1,219 games.
  - New coverage: 913 Pro D2 / League One test games that the model could not predict before. 705 of them have a
    closing handicap and 711 a closing total in the market table, against 2,984 handicap test games before (+24%).
  - Re-run with these rows, on the 4,238 test games the model already had:
    - margin MAE +0.009 [-0.010, +0.030];
    - total MAE -0.0095 [-0.024, +0.003].
    - Neither moves.
  - On the new Pro D2 test games the closing line beats the model, as it does in every other competition:
    - handicap: margin MAE 11.81 for the model, 11.25 for the line;
    - total: 11.60 for the model, 11.48 for the line.
- **Neutral venues: now flagged in 2016-26.**
  - Source: the World Rugby match API gives the ground's country for 6,034 joined games.
  - 2016-26 internationals: 159 are now neutral (games.csv had 0) and 15 had the host listed as the away side, out of
    1,137 with a known venue.
  - 2005-15: the new flag matches the old flag on 99.8% of 1,566 games, and on all 148 old neutral games.
  - Effect, all on test games:
    - Re-run with the corrected flags: margin MAE +0.006 [-0.005, +0.017] over all test games, and +0.054
      [-0.014, +0.122] on internationals.
    - Dev-fitted margin term, winner log loss on the 116 changed games: **+0.018 [+0.002, +0.035] (worse)**.
    - On top of prices: WINNER +0.0009 [-0.0001, +0.0020]; HANDICAP +0.0005 [-0.0011, +0.0023].
  - Why it does not help: the model's per-competition home edge for World Cup and Test games is already small. On
    dev, the first-named side at a neutral ground did *better* than the model expected (+1.9 points).
- **Referees: 1,880 games, 227 referees** (World Rugby match officials).
  - The feature is the referee's shrunk mean residual from earlier games (K = 20).
  - Score model: total MAE +0.005 [-0.052, +0.062] and margin MAE -0.001 [-0.053, +0.048], on 658 test games.
  - On top of prices: TOTAL +0.0009 [-0.0004, +0.0024] on 362 games; HANDICAP +0.0021 [-0.0017, +0.0060] on 359.
  - Coverage is in practice international games only. World Rugby's club-match summaries list a referee for only
    about 15% of URC/EPCR games and for no Top 14, Premiership, Pro D2, Super Rugby or League One game.
- **Lineups refreshed to 13 Dec 2026** (the Kaggle table ended on 18 Oct 2026 and has no newer version).
  - Sources:
    - ESPN match rosters for club games. These are the Kaggle table's upstream source and use the same player ids.
      On 150 shared games, 99.98% of starters agree.
    - World Rugby team lists for internationals: 1,766 games, which is 97-100% of each year since 2005.
  - Effect, using the best model's frozen C4/C3 terms:
    - The 121 games after 18 Oct 2026, scored with up-to-date regulars instead of regulars frozen at 18 Oct (as the
      committed table does now): margin MAE +0.013 [-0.124, +0.150].
    - The 440 test games that have a selection index only after the refresh: +0.10 [-0.18, +0.36].
    - The WINNER blend: +0.0001 [-0.0006, +0.0009].
  - So there is no measurable gain. The refresh is operational: December requests now compare a team sheet with the
    side's current regulars.
- **League One 2022**: 83 games instead of 73. The rest of that gap is the season's COVID cancellations.

The acceptance rule needs an improvement in at least one family, so nothing here qualifies. `params/coefs.json` records
`recommended: false` for every cell.

## What was built

| Table (private, `improve_data/tables/`) | Games | Source | Dates |
|---|---:|---|---|
| extra_games.csv (games.csv schema) | 1,538 (1,528 Pro D2, 10 League One) | Kaggle archangel0x01 v4 games.parquet (MIT) | Sep 2020 - 17 Oct 2026 |
| wr_list.parquet (men's 15s listings: ground, city, country, competition) | 11,681 | World Rugby match API | Feb 2005 - Dec 2026 |
| wr_join.parquet (World Rugby match joined to games.csv `source_ref`) | 6,034 | | |
| referees.parquet (referee id, name, country) | 1,880 | World Rugby match summaries | 2005 - 2026 |
| lineups.parquet (match-day 23 rows; starters = shirts 1-15) | 14,392 | Kaggle v4 12,510 club games; ESPN rosters 116 club games; World Rugby team lists 1,766 internationals | 2005 - 13 Dec 2026 |
| selection.parquet (the best model's selection index on the refreshed lineups) | 13,827 (13,107 with both sides) | | |
| game_features.parquet (`features.FEATURES` per games.csv game) | 23,100 | all of the above | |

Joins:
- **Kaggle to games.csv.** 16,900 of the 19,906 union games are matched on date (+-1 day) and the team pair.
  - Team names are mapped by votes over the market round's 10,265 matched pairs, with a token-overlap fallback.
  - The scores agree on 99.7% of matched games.
  - Unmatched games are competitions games.csv does not carry (Pro D2 2020+, the English Championship, URBA, women's
    competitions).
- **World Rugby to games.csv.** Matched on day and both teams.
  - International scores agree on 99.7% of 1,786 games.
  - World Rugby's club scores are often partial or 0-0, so they are used only to confirm the join, never as results.
  - Coverage of 2016-26 games: Tests 99%, World Cup, Six Nations and Rugby Championship 100%, club competitions 25-50% of 2016-26 games
    (World Rugby lists clubs only from 2021).

Neutral flag (`neutral_wr`):
- It is 0 if the ground's country is either side's country, 1 if both countries are known and neither is the
  ground's, and NaN otherwise.
- A team's country is its own name for national sides. Every other team gets the most common ground country of its
  World Rugby home games (at least 3 games, at least a 60% share).
- Northern Ireland counts as Ireland. Ground names are used only for internationals, and only when World Rugby gives
  the name with one country.
- Club flags are country-level and cover 2021 onward only. Examples now flagged: Super Round in Melbourne, the 2023
  Top 14 final in Barcelona, Bristol at the Principality Stadium.

Checks are in `results/checks.csv`. Coverage by competition and year is in `results/coverage_by_comp_year.csv`.

## Comparison (test 2023-01-01 .. 2026-12-15)

| Cell | Family | Metric | n | Without | With | Diff [95%] |
|---|---|---|---:|---:|---:|---|
| N1 | score model | margin MAE, all test games | 4,238 | 13.211 | 13.209 | -0.002 [-0.011, +0.008] |
| N1 | score model | margin MAE, games whose flag changed | 118 | 15.861 | 15.796 | -0.065 [-0.381, +0.258] |
| N1 | score model | winner log loss (normal), flag changed | 116 | 0.5074 | 0.5254 | **+0.018 [+0.002, +0.035]** |
| N2 | WINNER | log loss, market 2-way + neutral terms | 3,312 | 0.49359 | 0.49450 | +0.0009 [-0.0001, +0.0020] |
| N3 | HANDICAP | log loss at the consensus line + neutral terms | 2,984 | 0.69226 | 0.69276 | +0.0005 [-0.0011, +0.0023] |
| R1 | score model | total MAE, games with a referee | 658 | 12.549 | 12.553 | +0.005 [-0.052, +0.062] |
| R2 | score model | margin MAE, games with a referee | 658 | 16.576 | 16.575 | -0.001 [-0.053, +0.048] |
| R3 | TOTAL | log loss at the consensus line + referee | 362 | 0.69282 | 0.69374 | +0.0009 [-0.0004, +0.0024] |
| R4 | HANDICAP | log loss at the consensus line + referee | 359 | 0.69237 | 0.69442 | +0.0021 [-0.0017, +0.0060] |
| L1 | score model | margin MAE, C4 refreshed vs Kaggle-only lineups | 2,779 | 12.539 | 12.556 | +0.017 [-0.026, +0.060] |
| L1 | score model | margin MAE, index only after the refresh | 440 | 13.190 | 13.292 | +0.102 [-0.177, +0.364] |
| L1 | score model | winner log loss, index only after the refresh | 434 | 0.4939 | 0.4966 | +0.003 [-0.009, +0.014] |
| L1 | score model | margin MAE after 18 Oct: regulars refreshed vs frozen | 121 | 12.562 | 12.575 | +0.013 [-0.124, +0.150] |
| L2 | WINNER | log loss, market + C3 refreshed vs Kaggle-only | 2,566 | 0.48743 | 0.48757 | +0.0001 [-0.0006, +0.0009] |

Re-run of the score model's walk-forward (`results/improve_rerun.csv`; 4,238 common test games):

| Variant | Margin MAE diff | Total MAE diff | Internationals margin (566) |
|---|---|---|---|
| neutral := neutral_fix | +0.006 [-0.005, +0.017] | -0.0004 [-0.010, +0.009] | +0.054 [-0.014, +0.122] |
| + Pro D2 / League One rows | +0.009 [-0.010, +0.030] | -0.0095 [-0.024, +0.003] | -0.001 [-0.025, +0.022] |
| both | +0.015 [-0.008, +0.038] | -0.0095 [-0.028, +0.007] | +0.047 [-0.028, +0.116] |

## For the MODEL agent (`features.py`, pure functions, no network)

- **Batch features.**
  - `F.load_game_features()` gives one row per `source_ref`; `F.align(GF, d)` re-indexes it to `model.load_games()`.
  - Columns are `F.FEATURES`: venue_country, neutral_old, neutral_wr, neutral_fix, away_is_host, ref_n, ref_res_m,
    ref_res_t, sel_h, sel_a, dsel, lu_src.
- **Extra rows.** `F.load_extra_games()` returns rows in games.csv schema.
  - Concatenating them with games.csv and calling `model.load_games(path)` works; see `eval_rerun.py`.
  - Pro D2 knock-outs decided by 0-3 points have fit_ok=0, because Kaggle scores include extra time.
- **Live requests.**
  - `F.live_features(game, F.load_state())` reads `game["info"]` in parse_message's form (lower-case key, list of
    values) or as plain strings, for Venue, Referee and Lineups. A Venue containing "neutral" gives neutral_wr=1.
  - The state is committed in `params/`:
    - `recent_starters_refreshed.csv.gz`: 400 days to 13 Dec 2026. It replaces the best model's table, which ends
      18 Oct.
    - `team_countries.csv`
    - `venues.csv`: ground and city name to country.
    - `referees_state.csv`
- **Adjustment terms.**
  - `F.apply_margin(pm, X)` applies only the best model's frozen C4 lineup term, on the refreshed index, by default.
  - The neutral, referee and `apply_total` terms are dev-fitted but were not better on test.
  - `F.COEFS["recommended"]` is false for every cell.

## Sources, receipts, rules

| Host | Requests | Basis |
|---|---:|---|
| api.wr-rims-prod.pulselive.com (World Rugby match API) | 4,234 (all 200) | No robots file (SOURCE_ACCESS_AUDIT: NO_RULES_FILE); original source |
| site.api.espn.com (match summaries) | 1,510 (1,508 200) | RULES_UNKNOWN. Used under the owner's typed override of 17 Dec 2026 ("If the stats are good and accurate then include them"), with the measured cross-check (99.98% starters agree, n=150). At least 1.1 s between requests |
| Kaggle archangel0x01 v4 (MIT) | 0 new (re-used files) | Latest version checked 18 Dec 2026 (lastUpdated 2026-10-22); no refresh exists |

- Every request was logged to `~/sports_private_data/model_boost_2026_12_17/rugby_union/improve_data/raw/receipts.csv`
  with URL, file, bytes, sha256, status and time. `results/sources.csv` summarises them.
- There were no 403, 429 or challenge responses. Nothing was routed round a block.
- No prices were read except through the market round's existing private table, and none are committed.

## Still missing

- **Club referees.** No free bulk source was found: World Rugby, ESPN and Kaggle do not carry them. Competition
  sites (EPCR, URC, Premiership Rugby, LNR) publish officials per match. They would have to be scraped per game after
  a source audit.
- **Pro D2 after 17 Oct 2026.** World Rugby lists the fixtures but its club scores are not reliable. A results page,
  such as LNR or Wikipedia's 2026-27 article, is needed before December Pro D2 games can be priced with up-to-date
  form.
- **Older ESPN rosters.** Before about 2022, ESPN summaries for Tests and for club games missing from Kaggle have no
  rosters (0 of 300 sampled). MLR has none at all.
- **Weather and injuries.** As before, there is no allowed free history.

## Files and rebuild

From this folder, with `OMP_NUM_THREADS=1` and at most 2 processes:

1. `join_kaggle.py`
2. `build_extra.py`
3. `fetch_wr.py list`
4. `build_wr.py`
5. `fetch_wr.py summary <ids>`
6. `fetch_espn.py <refs>`
7. `build_lineups.py`
8. `build_features.py`
9. `eval_features.py`
10. `eval_rerun.py`
11. `export_state.py`
12. `coverage.py`

Tests: `python3 -m pytest -q tests` (5 tests). Nothing was committed.
