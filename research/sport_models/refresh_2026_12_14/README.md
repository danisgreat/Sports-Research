# Ten-sport probability update · 14 December 2026

Use the [example logs](examples.md) to see all ten formats. They use hypothetical fixtures and test evidence. For the next genuine game, send the usual Upcoming Game or Match block with competition, time zone, sides and lines. The analyst resolves event identity, official status and settlement. No extra fields are needed in the user's message.

**Decision.** Run the updated model alongside the existing forecast. Keep the existing live ranking and settlement rules. The new research output always says PASS. None of these historical results qualifies the model prospectively.

## What changed

The local fit uses 348,570 historical rows and 317,758 eligible training observations through the 12 December snapshot. Another 88,347 earlier results were added across eight sports. Rugby union and T20 were refitted with their original eligible histories. A separate recency-weighted ridge regression for each sport gives earlier results a two-year half-life. Team strength, team statistics, rest, surface and competition state use available prior records. A seven-component mixture combines nearby projections, flat history, two mean adjustments, a heavy-tailed residual model, a sport-specific distribution and a residual component with a one-year half-life. The half-lives and ridge penalty of 120 are research choices.

The [training weights](weights.csv) were fitted to 2024–25 forecasts using a constrained four-outcome Brier objective. Forecasts for each annual fold use model coefficients fitted before the year and team histories updated within it. Results become available on the next day, or after 21 days for tournament-dated tennis. These conventions are proxies for publication time. The [training inputs and exclusions](../extension_2026_12_13/followup/README.md) explain why injuries, historical forecasts, postgame reports, roster experiments and season-level personnel do not automatically become predictive adjustments. First-half and game scores, or checkpoints within one innings, must stay together.

### Historical probability error

Lower is better. The original model, previous conditional mixture and update are compared on the same game populations using the joint four-outcome Brier score averaged over nine historical threshold pairs per game.

| Sport | Earlier rows added | 2026 tests | Original | Previous conditional | Updated |
|---|---:|---:|---:|---:|---:|
| Basketball | 7,221 | 7,273 | .59279 | .58501 | .58455 |
| Soccer | 1,942 | 3,774 | .59438 | .59261 | .59294 |
| Cricket | 0 | 1,151 | .56854 | .55532 | .55563 |
| Tennis | 52,929 | 13,334 | .62249 | .62046 | .62021 |
| Ice hockey | 7,326 | 3,888 | .64193 | .63843 | .63832 |
| Rugby league | 1,174 | 1,114 | .63000 | .59668 | .59740 |
| Rugby union | 0 | 493 | .63986 | .61634 | .61623 |
| American football | 3,637 | 1,848 | .60654 | .59570 | .59495 |
| Baseball | 12,922 | 3,339 | .64798 | .64653 | .64667 |
| Australian rules | 1,196 | 845 | .64287 | .61373 | .61358 |
| All games | 88,347 | 37,059 | .61658 | .61072 | .61056 |

[Full metrics](sports.csv) · [Comparison](comparison.csv) · [Competition results](groups.csv) · [Fitted model digests](models.csv)

The update beat the original on 80 of 90 competition/format groups and the previous conditional model on six sports. The interval columns compare to the original only, using 2,500 paired resamples of weekly blocks. The difference from the previous mixture is small and could reflect sampling variability. The data have already informed prior research. These results are retrospective. There are 102 groups with at least 80 paired records for inference. The other 12 groups, including ILT20 and rugby league internationals, lack a separate 2026 benchmark. This is not a verification of top-20 coverage.

### Archived requests

The [supplied-line replay](supplied.csv) checks cross-fitted predictions against original labels and grades. Of 35 matched requests, 33 had common scores and decisions. The other two retain their missing grades. The earlier [38-event study](../decision_2026_12_13/README.md) also included five supplemental events outside the standard matching path.

| Model | Joint Brier including pushes | Mean probability of top combination | Both won | Binary Brier on top combination |
|---|---:|---:|---:|---:|
| Original | .73494 | 43.61% | 12/33 | .23493 |
| Previous conditional | .73003 | 42.30% | 10/33 | .21173 |
| Updated | .73022 | 42.66% | 11/33 | .22280 |

These games cover basketball, soccer, cricket and hockey. The supplied-line Brier score includes loss, push and win on each market. It cannot be compared directly to the half-line grid score. Four T20 cases had conditional toss information. Excluding these gives 10/29 both wins for the update. The selected combination's 42.66% average probability exceeded its 33.33% observed frequency on the full small sample. Treat this as a calibration warning. Report the full distribution even when no pick qualifies.

## Sport-specific research and checks

The design follows [proper scoring rules](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf), [rolling time-series evaluation](https://otexts.com/fpptr/tscv.html) and [probability calibration diagnostics](https://scikit-learn.org/stable/modules/calibration.html). The publications below inform the checks and candidate model families. Their numerical findings are not performance estimates for this code.

| Sport | Model and scope | Before a game |
|---|---|---|
| Basketball | Margin and total through OT with lagged possession, shooting and rebound features. [Time-varying team strength](https://link.springer.com/article/10.1186/s40537-026-01626-y). Earlier NBA boxes require team points to reconcile with player points. | Confirm rotation, starters and minutes limits. |
| Soccer | Disjoint first- and second-half counts with linked observed goals. [Dixon and Coles](https://www.ajbuckeconbikesail.net/wkpapers/Airports/MVPoisson/soccer_betting.pdf). Earlier Premier League records require both half scores. | Confirm starting XI, stoppage time and regulation rules. Corners remain unavailable. |
| Cricket | [Cricsheet](https://cricsheet.org/matches/) full T20 first innings. Six-over runs and wickets, middle and death runs remain on the same path. [T20 simulation research](https://onlinelibrary.wiley.com/doi/epdf/10.1111/anzs.12109). | Verify toss, named batting side, XI and full allocation. Exclude chases, shortened games and super overs. |
| Tennis | [Overall and surface strength](https://www.ntu.ac.uk/media/documents/research-documents/how-well-do-elo-based-ratings-predict-professional-tennis-matches.pdf), mirrored orientation, match winner separate from games margin. Earlier scores require conventional completed sets. | Confirm players, surface, best-of and retirement rules. |
| Ice hockey | [MoneyPuck.com](https://moneypuck.com/data.htm) historical results and [goal modelling](https://digitalcommons.ncf.edu/theses_etds/6644/). All 1,445 overlapping NHL results agree. Final score includes OT and a shootout decision goal. | Confirm each endpoint and starters. Two −0.5 sides keep their signs. Regulation alone needs another model. |
| Rugby league | Overdispersed score shifts on observed finals, with prior tries, goals and discipline. [Margin distributions](https://mathsportinternational.com/anziam/Mathsport%2013.pdf#page=156). | Confirm final teams, neutral venue and golden point. |
| Rugby union | Compound scoring and heavy-tailed residuals for 80 minutes. [Alternative margin model](https://hull-repository.worktribe.com/output/3921056/a-variance-gamma-model-for-rugby-union-matches). | Verify final XV, kicker, conditions and extra-time exclusion. |
| American football | Compound scoring for 2, 3, 6, 7 and 8 point sequences. [Exact score research](https://www.sciencedirect.com/science/article/pii/S0169207012001070). Earlier FBS school names require repeated, unambiguous score and date matches. | Confirm quarterback, absences, wind and overtime. Away @ Home reverses the input order. |
| Baseball | Final including extras, overdispersed count adjustment on observed scores. Earlier MLB rows require reconciled scores and exclude doubleheaders, All-Star games and failed first-five checks. [Inning simulation reference](https://support.sas.com/resources/papers/proceedings18/2875-2018.pdf). | Verify pitchers, order, roof, wind, shortened-game and action rules. |
| Australian rules | Separate one- and six-point scoring increments on observed final paths. [AFL scoring model](https://www.repository.cam.ac.uk/items/3486ad75-f034-4adf-a0e9-1a1b2feeb605). | Confirm final changes, venue and extra-time terms. |

The score models use complete observed paths with distribution-based weights. The simulation samples joint outcomes from those paths. They do not generate every possession or price a specific player's injury. There is no assumption that a regulation NHL forecast settles a full-game Liiga contract. The new data were added only before the original start of the corresponding group. Competition aliases, neutral-site assumptions and accepted set formats are explicit in [intake.py](../../../ml/sport_models/refresh/intake.py). Some unreviewed alternate names and historical neutral venues can still be missing.

## Next real game

Use a future NBL regular-season game with two opposite half-point handicaps and a half-point total. This tests the user's standard format, avoids pushes and has a 153-game historical comparison. Use the exact offered lines and verify the home venue and whether overtime counts. A live test can begin with the next message without changing the user's request format.

1. Verify the specific event, current pregame status and evidence with public sources. Check availability, news, conditions and the sport-specific item. If scheduled time passed, require a fresh unstarted observation plus a confirmed revised start later than the check. Hold after first play or when status cannot be verified.
2. Run the research log alongside the current workflow. Show each side's win, push and loss probability. Separately show all four combinations for every supported pair of distinct endpoints. Never multiply the individual probabilities. Present any push mass separately. Unsupported markets remain visible. [Ten synthetic checks](synthetic_checks.csv) used 100,000 draws each. Maximum observed cell discrepancy from the exact weighted probability was 0.26 percentage points. This measures simulation noise only.
3. Keep the timestamp, versions, sources, competing forecasts, all probabilities and PASS decision before play. Grade every supported market after official results. Record changes in calibration, joint Brier and both-win coverage across future events. One match tests the workflow. The existing prospective cohort still needs 400 settled pairs across at least 20 weeks and the decision checks. The new research model would need its own predeclared comparison.

## Local execution

The analyst prepares evidence, so the person requesting a game can keep pasting the compact text. The original portable model commands stay available. Nine [portable fits](../../training_releases/models_2026_12_14/sport/) include fitted coefficients, team state and anonymous paired score paths. The original local fits under `~/sports_private_data/models/research-20261214` take precedence where present. AFL remains local only. Install the dependencies in `ml/sport_models/requirements.txt` and check a clean checkout with `python -m ml.sport_models.refresh.portable`. Full training, source verification and the historical replay require the original archives. The CLI is read-only. It validates structured evidence supplied by the analyst. It does not browse, establish source truth, freeze a prediction or issue a live card.

```powershell
python -m ml.sport_models log-template request.txt
python -m ml.sport_models log request.txt evidence.json --compare --draws 100000 --seed 771
python -m ml.sport_models log request.txt evidence.json --json
python -m ml.sport_models.refresh.verify
python -m ml.sport_models.refresh.supplied
```

Use one context per block. Resolve the canonical group and participant names in parsed order, the event ID, actual home (HOME, AWAY or NEUTRAL), phase (regular_season, postseason or tournament) and revised ISO start if delayed. Enter `source_start` with the competition's local UTC offset so the model uses the correct calendar date. It must describe the same instant as the current scheduled or revised start. The reviewed fixture object must match these fields. For each evidence item record CONFIRMED, source URL, value and timezone-aware publication and observation times. Use NOT_STARTED for status within 15 minutes of analysis and verify each expected settlement endpoint in the settlement value object. Cricket requires format T20, FULL_20 conditions and HOME or AWAY for the first batting side. Tennis requires format 3 or 5 and the matching surface. Current facts gate use. They do not numerically adjust the fitted historical form.

The [comparison view](comparison_examples.md) aligns combinations by market labels, resolved names, sides and thresholds across all three models. It leaves the updated forecast untouched when a prior comparison is unavailable. The comparison uses the 12 December fits and 13 December conditional weights. It can use the earlier portable release.

Use the existing local research environment. Rebuild with `python -m ml.sport_models.refresh.fit` then `python -m ml.sport_models.refresh.fit publish`. Existing snapshots refuse changed payloads. Use a new version directory for changed data. The [manifest](manifest.csv) covers the refresh code, command entry point, tests and reports. For a new snapshot, run the supplied replay and then `python -m ml.sport_models.refresh.verify --write` to initialize the manifest. Subsequent checks compare file hashes, local inputs and original cross-fitted event order. [Model implementation](../../../ml/sport_models/refresh/) · [Regression tests](../../../ml/tests/test_refresh.py)

MoneyPuck.com data is used for non-commercial research. The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".
