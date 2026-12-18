# Baseball (MLB) beat-the-book round · 18 December 2026

## Verdict

**No baseball rule beats the book on the test years (2023-01-01 to 2026-12-15).** None of the four rules frozen in
development has a test return interval above 0. Nor does any of the 128 development cells re-scored on the test
years (`results/edge_test_all_cells.csv`).

There is one consistent but unproven lead: **MLB totals bet at the OPENING price.**
- The rule using information that is genuinely knowable at the opener (R1) returned **+1.8% per bet over 3,506 test bets** (95% interval −1.3% to +4.9%).
- After the bet, the total moved toward the model's side in **73% of the games where it moved** (CLV).

The same rule family made +2.7% in development (2014-2022, interval +0.5% to +4.9%). That holds only with first-pitch weather, which is not known at the open. At the CLOSING price every totals and moneyline rule loses (about −2% to −4%), as the 18 December closing-line test found. The closing market still forecasts better than every model version.

KBO and NPB totals cannot be tested as "softer markets". No public archive of their opening or closing prices was found, and the owner's own cards give only 90 KBO and 47 NPB totals sides. The model's side won 56.7% and 42.6% of those, intervals 46-66% and 30-57%.

The new pre-game factor does improve the model as a forecaster of runs, on both development and test years. It is added as `predict_v2.py` for the coordinator to decide on. `predict.py` is untouched.

## What was added (all knowable before the game; how each field's timing is known)

The new factors multiply the 17 December model's run means (walk-forward folds, `../work/folds_final.parquet`). Each multiplier comes from a Poisson GLM on regulation runs with offset log(v1 mean × exposure). The GLM was refitted every 1 January on 2011..Y−1 (2020 left out). Bookmaker lines never enter any feature or fit.

| Field | Source | Pre-game timing | Effect (fit 2011-2025, ± s.e.) |
|---|---|---|---|
| Temperature at first pitch | Retrosheet gameinfo (`temp`) | Recorded at first pitch. A forecast is close but not equal, so this is an upper bound. | +2.8% runs per +10°F (±0.18) |
| Wind out / in, by park orientation | Retrosheet `winddir`/`windspeed`, which are already park-relative (to/from CF, LF, RF) | Recorded at first pitch (same caveat) | out: +4.1% per 10 mph (±0.5); in: −1.0% (±0.7) |
| Day-before temperature forecast | Open-Meteo Previous Runs API (`temperature_2m_previous_day1`) at 41 park coordinates, local first-pitch hour, 2022-2026 | Issued the day before, so it is available at the opener | correlation with first pitch 0.91, mean abs. error 4.1°F |
| Roof closed / dome | Retrosheet `sky = dome` | Fixed domes are known. Retractable roofs are decided on game day (a small leak in R1). | +0.7% (±0.6) |
| Home-plate umpire | Retrosheet `umphome`: shrunk mean of (runs − out-of-time expectation) in his games on EARLIER dates (k = 300) | Crews and the plate rotation are public before the game | 0.39 (±0.14) per run/8.8: a +0.5-run umpire means about +2% runs |
| Bullpen fatigue | Retrosheet pitching lines: opponent relief outs in the previous 1 and 3 days, relievers used on both previous days | Finished box scores | **none**: +0.3% (±0.6), −2.0% (±1.0), −0.9% (±0.7), wrong sign or zero |
| Lineup strength vs the team's last 15 lineups | Retrosheet starting nine. Each player's wOBA-type rate uses only games on earlier dates (decay 365 days, shrunk with 220 PA). | Posted 2-4 hours before first pitch, so AFTER the opener | +4.0% runs per +0.010 lineup wOBA (±0.4) |
| Confirmed starters | already in v1 (Retrosheet actual starters stand in for announced probables) | Announced the day before. Late scratches leak a little into opening-price tests. | (v1) |

Model versions:
- **v1**: the 17 December model.
- **v1rot**: v1 with rotation-average starters, so no starter information at all.
- **v2 no-lineup**: weather + umpire + bullpen.
- **v2 all**: v2 no-lineup + lineups.
- **v2 open_safe**: temperature, roof, night, umpire and bullpen, with no wind and no lineups.
- **v2 open_safe_fc**: open_safe with the day-before forecast temperature in place of the first-pitch reading.
- **v2rot**: the v2 variants on top of v1rot.

A gradient-boosted residual (sklearn HistGB, Poisson) was also tried. It was worse than the GLM.

### Forecast quality (walk-forward Poisson deviance per team-game, regulation runs; lower is better)

| | v1 | v2 no-lineup | v2 all | GBM all | v2 open_safe |
|---|---:|---:|---:|---:|---:|
| Development 2016-2022 (31,492 team-games) | 2.3531 | 2.3483 | 2.3471 | 2.3497 | 2.3494 |
| Test 2023-2026 (19,778) | 2.3953 | 2.3904 | 2.3890 | 2.3916 | 2.3924 |

Brier on totals against the market's own no-vig probability (same games):

| | market | v1 | v2 no-lineup | v2 all | v2 open_safe_fc |
|---|---:|---:|---:|---:|---:|
| Test, open (9,219 games) | **0.2498** | 0.2512 | 0.2503 | 0.2502 | 0.2509 |
| Test, close (9,320 games) | **0.2497** | 0.2532 | 0.2523 | 0.2522 | 0.2528 |

v2 closes about two thirds of v1's totals gap to the market at the open and about a quarter at the close, but it never passes the market. On moneylines v2 equals v1: test Brier at the open is 0.24356 for v1, 0.24358 for v2 no-lineup and 0.24335 for v2 all, against 0.24283 for the market.

## Prices used (evaluation only; private, never committed per game)

| Source | Games joined | Opening and closing |
|---|---:|---|
| sportsbookreviewsonline MLB archive workbooks 2010-2021 | 27,955 | open + close moneyline; open + close total with prices |
| GitHub mirror ArnavSaraogi/mlb-odds-scraper (scraped from sportsbookreview.com), 2022 to 16 Aug 2025 | 9,090 | `openingLine` / `currentLine` of one book per game (DraftKings first) |
| ESPN core API odds, 17 Aug 2025 to 2026 (downloaded by the closing-line agent) | 3,096 | provider open + close |

Rows where the scraped "current" line looks in-play were dropped. These are moneylines that moved more than 0.15 in no-vig probability, or totals that moved more than 1.5 runs. Opening totals that differ from the close by more than 2 runs were also dropped as typos.

The opening and closing lines came from sportsbookreviewsonline and the ESPN API directly, and from the labelled mirror for 2022-2025. No blocked source was used.

## Development (games up to 31 Dec 2022 only; 2014-2022 scored)

Rule grid:
- 8 model versions;
- totals and moneyline;
- opening and closing price;
- bet the side whose expected return at that price is ≥ 0, 0.02, 0.04 or 0.06.

That makes **128 cells**, plus 5 residual-model specifications. Full tables: `results/edge_dev_rules.csv`, `edge_dev_by_season.csv`, `edge_dev_brier.csv`, `edge_dev_clv.csv`.

- Every closing-price cell lost money.
- Totals at the opening price were the only positive family.
  - v2 no-lineup at EV ≥ 0.06: 6,866 bets, 53.7% won, **+2.7% (+0.5 to +4.9)**.
  - v1: +0.9% (−1.4 to +3.1).
  - open_safe: +1.4% (−0.8 to +3.6).
- By season, totals at the opener were positive in 6 of 8 SBR seasons 2014-2021, and **negative in 2022 for every model (−5% to −9%)**. 2022 is the first year with the mirror's opener.
- A check on 2021, where both SBR and the mirror price the same games, gave similar results from either opener (`results/edge_dev_2021_open_source_check.csv`, `diag_2021.py`). So the SBR opener alone does not explain it.

**Frozen before the test** (`edge.py` FROZEN; four rules out of 128 cells):

| Rule | What it needs |
|---|---|
| R1: v2 open_safe with the day-before forecast temperature, totals, opening price, EV ≥ 0.06 | executable at the opener |
| R2: v2 with first-pitch weather, umpire and bullpen, totals, opening price, EV ≥ 0.06 | game-day weather, so an information upper bound |
| R3: v1 (scores and starters only), totals, opening price, EV ≥ 0.06 | baseline |
| R4: v2 with lineups and weather, totals, CLOSING price, EV ≥ 0.04 | the only rule that can use lineups |

## Test years 2023-01-01 .. 2026-12-15 (touched once)

The return is per 1-unit flat bet at the opening or closing price actually quoted, so the bookmaker margin is included. Intervals come from a game-level bootstrap with 4,000 resamples. Hit-rate intervals are Wilson. "Break-even" is the mean of 1/price. CLV is the share of games, among those whose line or no-vig price moved between open and close, where it moved toward the model's side.

| Rule | Bets | Won | Hit rate (Wilson 95%) | Break-even | Return (95%) | CLV toward model |
|---|---:|---:|---|---:|---|---:|
| R1 executable at open | 3,506 | 1,792 of 3,376 | 53.1% (51.4-54.8) | 52.1% | **+1.8% (−1.3 to +4.9)** | 72.6% |
| R2 info upper bound | 3,523 | 1,808 of 3,391 | 53.3% (51.6-55.0) | 52.1% | +2.2% (−0.9 to +5.4) | 73.2% |
| R3 baseline v1 | 3,309 | 1,684 of 3,201 | 52.6% (50.9-54.3) | 52.1% | +1.1% (−2.3 to +4.3) | 69.2% |
| R4 lineups at close | 4,056 | 2,017 of 3,924 | 51.4% (49.8-53.0) | 52.5% | −2.1% (−4.9 to +0.9) | 33.7% |

R1 by season (`results/edge_test_by_season.csv`):

| Season (source) | Return |
|---|---:|
| 2023 (mirror) | +3.4% |
| 2024 (mirror) | +4.1% |
| 2025 (mirror) | −0.6% |
| 2025 (ESPN) | +8.8% |
| 2026 (ESPN) | −2.4% |

Every season's interval includes 0.

CLV by the model's edge at the open is in `results/edge_test_clv.csv`. For totals with v2 no-lineup, the line moved toward the model in 54%, 57%, 64% and 74% of moved games in the edge bands <2%, 2-4%, 4-6% and ≥6%. Moneylines show the same pattern: 53%, 57%, 64% and 71%. The model does see where the market is going. With these sample sizes, though, the opening price is not soft enough to clear the bookmaker margin reliably. The moneyline rules at the opening price are about −1% to 0%.

**Multiple comparisons.** The development grid had 128 cells, 5 residual specifications and 4 frozen rules. None of the frozen rules or test cells clears 0, so no correction is needed to reach the verdict.

## KBO / NPB totals ("softer markets")

- No historical KBO, NPB or CPBL opening or closing price archive was found from an allowed public source. This repeats the closing-line agent's finding.
- No KBO or NPB weather was assembled. The Retrosheet fields are MLB only.
- The only lines are the owner's own logged cards: BOOK_LINES, July-October 2026, scored by the 17 December run and never tuned.
  - KBO totals: 51 of 90 logged sides, **56.7%** (Wilson 46.4-66.4%).
  - NPB totals: 20 of 47, **42.6%** (29.5-56.7%).

These say nothing either way (`results/edge_kbo_npb_book_lines.csv`).

## Proposal (not built; the owner rule forbids lines as model inputs)

A market-residual model would predict the open-to-close move, or the result, from the model's edge at the opener plus weather and lineups. The expected test is the same frozen-rule protocol on 2023-2026 with the opener as the price. The present CLV numbers suggest it could find signal, but it needs the opener as an input, which the owner rule does not allow.

A cleaner next step stays inside the rules: a **forward paper test**. Record the actual opening price and its timestamp for each 2027 MLB game, together with the day-before forecast. Apply R1 unchanged and judge it after one season, about 900 bets. At +2% with a standard error of about 3.3% per season, it would take several seasons to separate the edge from zero.

## Limits

- Opening prices may come with low limits, and the time each archive's "open" was posted is not documented.
- Actual starters stand in for the probables announced before the opener. A pitcher scratched after the open leaks a little information into the opening-price tests. The rotation-average versions (v2rot) are the no-starter lower bound: development +0.8% at the open.
- First-pitch weather overstates what a forecast gives. R1 replaces temperature with a real day-before forecast but has no wind. Open-Meteo's previous-day wind was empty in the 2023 sample checked, so wind forecasts were not used.
- Retractable-roof status for a game is known only on game day.

## Files

| File | Contents |
|---|---|
| `edge.py` | Re-runnable: `features`, `lines`, `forecasts`, `fit`, `probs`, `dev`, `test`, `kbo_npb`, `export_v2`. OMP_NUM_THREADS=1. |
| `diag_2021.py` | 2021 SBR-vs-mirror opener check (development years) |
| `predict_v2.py`, `params_v2.json`, `tests/test_predict_v2.py` | v2 = v1 × the pre-game conditions factor. Same signature as v1. All inputs optional (`temp_f`, `wind_out_mph`, `wind_in_mph`, `roof_closed`, `night`, `umpire_effect_runs`, bullpen outs); a missing input takes its average. Four tests pass. |
| `results/edge_*.csv`, `results/edge_simulation.json` | Aggregates only, plus 2,569,452,000 game-bootstrap draws |

Private files are in `~/sports_private_data/model_boost_2026_12_17/baseball/edge/`:
- `features.parquet`
- `lines_oc.parquet` (per-game prices)
- `forecast_temp.parquet` and `openmeteo/` (with `receipts.csv`)
- `multipliers.parquet`
- `probs.parquet`

**Why predict_v2 qualifies.** v2 beats v1 on walk-forward development deviance and also on the test years. It is not worse on test totals and is level on test moneylines (Brier difference 0.00002). The weather and umpire inputs it uses are the ones an owner can supply before a game. Lineups were left out of `predict_v2` on purpose, because they arrive after the opener.
