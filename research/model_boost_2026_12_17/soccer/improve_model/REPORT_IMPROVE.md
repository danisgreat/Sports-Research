# Soccer improvement round, MODEL agent (18 December 2026)

## Verdict

**predict_improved.py passes the acceptance rule. It can replace best/predict_best.py.**

- It was tested once on the held-out games of 1 Jan 2023 to 15 Dec 2026, the same games predict_best was scored on.
- Log loss and Brier at the served lines are better in **all three families**. Every game-bootstrap interval of the
  difference is below 0.
- It is not worse in any family, at any line, or with any information line.
- The gains are small, 0.0003 to 0.0007 log loss per line. They are steady from year to year: 90-minute goals improve
  in all 11 years from 2016 to 2026.
- With a price, it is no better than predict_best. The market blend gives the same p, within +0.00001, interval
  includes 0.
- No betting rule changes. "BET" never appears; the bet field is still "NO BET" or "WATCH". No new rule was tried in
  this round.

| Family (lines served) | Test games | Log loss, improved vs best | Difference (95%) | Brier difference (95%) |
|---|---:|---|---|---|
| TOTAL, 90-minute goals (1.5 / 2.5 / 3.5 / 4.5) | 154,242 | 0.54761 vs 0.54801 | **-0.00041 (-0.00051 to -0.00030)** | -0.00014 (-0.00019 to -0.00010) |
| PERIOD, first-half goals (0.5 / 1.5 / 2.5) | 57,071 | 0.53759 vs 0.53833 | **-0.00074 (-0.00103 to -0.00044)** | -0.00028 (-0.00037 to -0.00019) |
| CORNERS (7.5 to 12.5) | 48,588 | 0.60926 vs 0.60953 | **-0.00026 (-0.00048 to -0.00004)** | -0.00011 (-0.00021 to -0.00002) |

How the figures were computed:

- Each figure is the mean over the served lines, per game: improved minus best.
- Intervals come from a game bootstrap with 2,000 resamples.
- The full table, including every single line, is in results/improve_compare.csv.

## What changed

predict_improved keeps the whole best model and changes only p_model, the score model:

1. **A walk-forward GLM layer for each family**, on top of the base model's two means.
   - For test year Y it is a Poisson GLM fitted on years Y-6 to Y-1 only.
   - Its inputs:
     - log m1 and log m2, the base model's ratings mean and tree mean;
     - a **competition "over/under the model" offset**. This is a hierarchical shrinkage term: log((Σy + K·ḡ)/(Σm + K·ḡ)),
       over the competition's earlier games, time-decayed (τ = 4 years) and shrunk toward 0 with K pseudo-games. Small
       leagues stay near 0; big leagues learn their own level;
     - the **sum of both teams' offsets**, built the same way, with team decay of 90 to 730 days by family;
     - for first half and corners, the **other families' means** ("cross"). This is how the first-half share and the
       corner/goal game-state link enter;
     - for corners, an offset × log(sample size) interaction.
   - The count distribution is negative binomial with a per-line Platt recalibration, as in the base model. It is
     refitted inside each training window.
2. **Data-agent inputs** (../improve_data/features.py, imported at run time; frozen development-year coefficients),
   applied as a logit shift:
   - 90-minute goals: xG form vs model, used automatically when both teams have recent xG form. With a `Lineups:`
     line, the starting-XI terms are added as well.
   - First half and corners: the starting-XI attacking term, only with a `Lineups:` line.
   - If the module or its state is missing, these inputs are skipped and named in info_missing.
3. **Everything else is predict_best's own code**, run on the improved p_model: price parsing, the over/under 2.5
   market blend, Close, quality, info_used/info_missing, and the bet field. The outputs and the signature are
   identical. One addition: when the Lineups line is used, it appears in info_used and the basis says so.

The frozen settings are in results/improve_frozen.json. They were written at 08:05 UTC, before validate_improved.py
first ran at 08:09.

| Family | Competition decay / shrinkage | Team decay / shrinkage | Other terms |
|---|---|---|---|
| 90-minute goals | 1,460 d / 60 games | 365 d / 60 games | - |
| First half | 1,460 d / 1 game | 730 d / 25 games | cross-family means |
| Corners | 1,460 d / 150 games | 90 d / 25 games | cross-family means; offset × log n |

## Information lines (test years 2023-2026)

| Input | Family | Games | Difference (95%) | Development 2016-2022 |
|---|---|---:|---|---|
| Layer only (no data-agent inputs) vs best | 90-minute goals | 154,242 | -0.00036 (-0.00046 to -0.00026) | -0.00031 (-0.00039 to -0.00025) |
| same | first half | 57,071 | -0.00074 (-0.00103 to -0.00044) | -0.00102 (-0.00120 to -0.00084) |
| same | corners | 48,588 | -0.00026 (-0.00049 to -0.00004) | -0.00042 (-0.00064 to -0.00022) |
| xG form, no request line needed (vs layer only) | 90-minute goals | 9,422 | -0.00069 (-0.00128 to -0.00009) | -0.00047 (-0.00104 to +0.00011), no difference |
| Lineups line (vs improved without it) | 90-minute goals | 26,955 | -0.00036 (-0.00065 to -0.00007) | -0.00074 (-0.00130 to -0.00019) |
| Lineups line | first half | 22,190 | -0.00018 (-0.00031 to -0.00007) | -0.00012 (-0.00034 to +0.00009) |
| Lineups line | corners | 20,988 | -0.00004 (-0.00006 to -0.00001) | 0.00000 (-0.00005 to +0.00005) |
| Lineups line (vs predict_best) | 90-minute goals | 26,955 | -0.00095 (-0.00136 to -0.00051) | -0.00083 |
| Price (early), blend on the improved p_model vs predict_best with Price | over/under 2.5, 22 divisions | 30,502 | +0.00001 (-0.00001 to +0.00003), no difference | - |
| Close | over/under 2.5 | 30,517 | identical (p = de-margined close) | - |

**Note on protocol.** The layer settings were chosen on development years only. The data-agent groups were not: the
"recommended" flags behind them were set by the data agent from its own test-year results. So adding them is a
test-informed choice.

- The **layer-only rows are the clean test**, and they pass on their own in all three families.
- The data-agent inputs are a small extra on top. On development years:
  - xG form shows no difference;
  - the first-half and corner Lineups terms show no difference.
- The coordinator may prefer to switch on the layer alone. To do that, set "feature_groups" to {} in params/layer.json.

## Calibration (test years, deciles at every served line; results/improve_calibration.csv)

Mean absolute gap between predicted and observed, weighted by decile size:

| Family | Improved | Best |
|---|---|---|
| 90-minute goals | 0.0063 | 0.0071 |
| First half | 0.0042 | 0.0050 |
| Corners | 0.0060 | 0.0054 |

Corners calibration is slightly worse, even though their log loss and Brier are better. The largest single gap is
0.021, at 10.5 corners in the top decile. Per-line Platt calibration is still fitted on earlier years only.

## By year (results/improve_by_year.csv), log loss improved minus best

- **90-minute goals:** below 0 in every year from 2016 to 2026, between -0.00024 and -0.00045.
- **First half:** below 0 in 9 of 11 years. It is above 0 in 2017 (+0.00022) and 2026 (+0.00011); both intervals
  include 0.
- **Corners:** below 0 in 9 of 11 years. It is above 0 in 2023 (+0.00004) and 2025 (+0.00001); both intervals
  include 0.

## Variants tried (all chosen on development years 2016-2022; 44 in total)

Development-year log loss per line, base model first:

| Variant | 90-minute goals | First half | Corners |
|---|---|---|---|
| base model (= predict_best, no information lines) | 0.544649 | 0.529737 | 0.611090 |
| glm: means only | 0.544488 | 0.529718 | 0.611101 |
| glm_off: means + competition/team offsets (start settings) | 0.544349 | 0.529574 | 0.610940 |
| hgb: gradient-boosted Poisson mean + 30 features | 0.544466 | 0.529825 | 0.612106 |
| clf: gradient-boosted classifier per line | 0.544427 | 0.530087 | 0.611824 |
| frozen glm_off after tuning (13 coordinate-search and 24 extra settings) | 0.544335 | 0.528715 | 0.610664 |

Three ensembles were also tried: glm_off+clf, glm_off+base and glm_off+hgb (listed in improve_frozen.json). None was
chosen. The keep-threshold for any change was a development log-loss gain of more than 1e-5.

Not built this round, and why:

- **Dixon-Coles / bivariate Poisson.** Soccer requests carry totals only: first half, 90 minutes and corners. A
  home-away goal correlation changes the total's distribution only through its dispersion. The negative binomial and
  per-line Platt already fit that dispersion, and the layer refits it.
- **Corners in-play game state.** There is no historical in-play data. The goal mean enters the corners layer as a
  pre-game proxy.

## Files

- `improve.py`:
  - frame: online offsets → private frame.parquet;
  - dev: the layer kinds;
  - export: the walk-forward fits and committed params.
- `tune_glm.py`: development-only coordinate search. It writes results/improve_tuning_log.csv and
  improve_tuning_extra.csv.
- `layer.py`: pure-Python pieces shared by the export and the predictor.
- `predict_improved.py`: `predict(game, contracts, as_of=None)`, with the same outputs as predict_best. It uses
  committed files only (params/layer.json, params/online_state.csv.gz, ../params, ../market/params, and
  ../improve_data params).
  - With `as_of` before 15 Dec 2026, it rebuilds the online states from the private frame using games before as_of, and
    uses the fit for that year.
- `validate_improved.py` writes:
  - results/improve_compare.csv;
  - improve_by_year.csv;
  - improve_calibration.csv;
  - improve_simulation.json: 19,241,986,000 game-bootstrap draws.
- `tests/test_improved.py`: 7 tests, all passing:
  - the owner example with and without all information lines;
  - sides sum to 1 - p_push;
  - the price blend;
  - bet is never "BET";
  - push and unknown team;
  - frozen fits use earlier years only;
  - as_of rebuild leakage.
- Private: ~/sports_private_data/model_boost_2026_12_17/soccer/improve_model/:
  - frame.parquet, improved_probs.parquet and the variant probabilities;
  - fits.json and logs.

## Limits

- The gains are real but small. The score model still loses to the market: closing-line Brier 0.2407 vs the model's
  0.2436. With a price, the improved p_model adds nothing over predict_best.
- First-half and corner p is the score model's even when a price is given, as in predict_best.
- Lineups cover 2021-2026 and xG covers mostly Aug 2024 onwards (data agent). Other games get the layer only.
- The inherited WATCH rule sc3_forward_test compares the price with p_model, which has changed slightly. It stays a
  forward test only.
