# Tennis repair and schedule challenger

The data cutoff is 15 December 2026 AEDT. This repair leaves the legacy parameters, source snapshots and historical evaluation tables unchanged. The previous reports describe earlier code. The new option is experimental.

## Round identity

Only Q1 through Q4 denote numbered qualifying rounds. QF and spelled-out quarterfinals retain the main draw, including a men's Slam best-of-five when the request has no explicit format override. Both the source reader and request resolver apply that distinction. Tournament offsets for a Slam QF now use nine days instead of four. Explicit R128 errors in the TML qualifying file still receive the existing Q1 repair.

The recovered partial gap-fill export contains 23,818 fit-allowed tennis rows coded QF dated through 14 December. That is an inventory count across all scopes, including ITF. It does not measure the number of wrong tier labels in the separate boosted fit. The recovered data lack the full TML, Sackmann and ESPN caches, the merged boost table and walk-forward features. There has been **no refit** of those parameters. A complete rebuild needs the original inputs and a new run of the pipeline in REPORT.md before edge development, freeze, test and export. Existing fits must not be described as trained with repaired QF labels.

## Time and model choice

- The scheduled day and any earlier explicit as-of date limit rating snapshot selection. The original December 15 live snapshot shortened the 21-day reporting delay for tournament-only dates. The latest qualifying committed snapshot is December 1. A new December 15 snapshot must retain the original known dates. Date-only source records do not establish match completion times on the cutoff day.
- The prior correction used estimated match order even for results whose known dates had not arrived. The shared schedule function now requires a prior played day, an available known date and no same-pair duplicate in the last three days. Retirements use the same gate. No unreported result residual is used. Development and freeze require known outcomes at their respective training boundaries.
- In `predict.py`, call `predict(game, contracts, as_of=day, variant="schedule")` to request the price-independent challenger. The base variant stays the default. The challenger reuses the archived fatigue-only coefficients from the development fold evaluated in 2022. Those coefficients were originally estimated using the old schedule definition. Until a strict refit, the option is a sensitivity check. It retains base probabilities for match winners, unknown players, stale coverage, incomplete calendar lookback and extreme lines. Integer pushes remain separate. No odds, prices or market-blend files enter the calculation.
- The corrections act on individual decided probabilities. They do not provide a new joint score distribution or joint pair probability.

## Diagnostic replay

Run `python -I audit_schedule.py` from this directory. It compares the two variants on 166 original decided games-handicap or total-games contract rows from 48 matches. Synthetic sides, voids, pushes and winner markets are excluded. Evaluation uses the earlier of the logged calendar date and archived evaluation date. The input game contains competition and player names. Only contract side, family and line reach the predictor.

| Variant | Conditional log loss | Conditional Brier |
| --- | ---: | ---: |
| Base | 0.68096 | 0.24349 |
| Schedule | 0.67416 | 0.24020 |

Only 52 rows from 14 matches changed. These are dependent, previously inspected observations. The fitted base coefficients postdate the events, tournament surface lookups are not fully timestamped, and some logged dates are disputed. This is an exposed diagnostic, with no claim of prospective advantage or return. The machine-readable result is in [schedule_diagnostic.json](results/schedule_diagnostic.json).

The test command is `python -m pytest -q tests edge/tests`. Tests cover round labels, availability dates, duplicate rows, retirement timing, push mass, the snapshot boundary and price invariance.
