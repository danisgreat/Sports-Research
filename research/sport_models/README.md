# Sport-specific prediction models · 12 December 2026

[Opponent-adjusted ratings for all ten sports, and a command for pasted requests](ratings_2026_12_15/README.md) is the newest research fit.

[14 December update for all ten sports](refresh_2026_12_14/README.md) includes refitted local models, [supplied-line replay](refresh_2026_12_14/supplied.csv) and [example game logs](refresh_2026_12_14/examples.md). Use `python -m ml.sport_models log` with reviewed evidence for the separate individual and joint probability tables.

[Projection ensembles, actual pair selection and prospective evaluation](decision_2026_12_13/README.md) covers the 38-request comparison, event simulations, new data and limitations.

[Data gaps and model comparison](validation_2026_12_12/README.md) covers the ten sports, the supplied-line replay and optional `--compare` forecasts.

[Conditional distributions, simulation and playoff effects](conditional_2026_12_13/README.md) covers the 13 December research fit for ten sports. Use `--conditional` to compare it on paired lines or `--draws 50000` to sample complete outcomes.

**Research only.** The trained T20 model estimates all four combinations of over and under for one team's first innings. The current evidence does not support promising near-certain pairs. Live picks, ranking rules and original logs are unchanged.

[Cricket results](../training_releases/models_2026_12_12/sport/t20_report.csv) · [All T20 tests](t20_tests.csv) · [Actual request replay](replay.csv) · [Sport results](sports.csv) · [Competition results](competitions.csv) · [Code](../../ml/sport_models/)

## Cricket first

From the repository root in PowerShell, run the following commands. The first reproduces the historical Australia–England case. The last is a hypothetical conditional calculation for demonstrating the syntax. No fixture is implied.

```powershell
python -m ml.sport_models example
python -m ml.sport_models groups cricket
python -m ml.sport_models t20 "Cricket/Men's T20I" Australia England 2026-12-15 --six 58.5 --twenty 192.5 --venue "Brisbane Cricket Ground"
```

The first team must bat first. For a side that chases, or before the toss, use the batting order forecast with the [added inputs fit](t20_inputs_2026_12_14/README.md). Use exact Cricsheet names and a date after the training cutoff. Check the last observed games in the result. The model covers a full T20 allocation or all out. A chase, reduced allocation, ODI, Hundred or ambiguous innings is outside this model. Six overs means overs 1–6 even where local powerplay rules differ. Early all-outs finish at the recorded total. Runs from a super over are excluded.

**Training.** The local [Cricsheet](https://cricsheet.org/) archive provided 6,981 reconciled first innings with component scores. Of those, 5,112 met prior-history requirements. Separate team histories capture batting first and bowling first. Recent early runs, wickets, boundary runs, dot balls, rest and prior competition scoring inform ridge regressions for six-over runs, wickets, middle runs and death runs. All observations update after their date. The estimated quantities locate similar earlier innings. Each sampled path keeps all four actual outcomes together. Exact equality is a push and never counts as a win.

**What was tested.** The 2025 validation chose form alone over form plus venue by a small margin. A third experimental variant conditions on listed XIs and prior player batting and bowling records. The lineup lists come from retrospective files with no proof of pregame availability. They are sensitivity checks only. A supplied venue requires an exact match. Optional `--squads FILE` takes a JSON object with `bat` and `bowl` arrays of 11 distinct Cricsheet player IDs each and requires a venue. At least five players on each side must have prior history in the relevant role. The model prices no numerical effect for news or rain.

| 2026 test | Games | Joint Brier | Flat history | Mean absolute error after 6 / 20 |
|---|---:|---:|---:|---:|
| Men's T20I | 480 | 0.16595 | 0.20996 | 10.65 / 32.99 runs |
| Women's T20I | 369 | 0.14526 | 0.18662 | 8.92 / 24.06 runs |
| IPL | 71 | 0.19509 | 0.19867 | 13.50 / 31.22 runs |
| WBBL | 39 | 0.19029 | 0.19268 | 8.43 / 25.01 runs |
| BBL | 25 | 0.21312 | 0.21189 | 10.29 / 29.98 runs |

Lower Brier means lower squared probability error. This test averages nine joint cumulative probabilities at pairs of prior score quartiles, compared with the same archive without matchup weighting. Flat history won in the BBL, CPL and PSL. Results are retrospective. Tests use previous-year fits and earlier-game updates. Saved future models are refitted through 12 December with T20 data through 4 December.

**What the pairs did.** On the 27 November Australia–England example the model favoured under 58.5 and under 192.5 together at 68.25%. Australia made 64 after six overs and 108 all out. One won, one lost. The 90% screen would pass. Of six cricket requests in the 6 December intake, five could be replayed with matched scores and grades, with two both-wins. Four of five used first-batting information that was missing or provisional in the original record. None reached 90%. Only the Australia example had a confirmed first-batting record among the five.

Applying the same 58.5 and 192.5 thresholds to all 480 test innings selected both unders every time. Both won 348 times, identical to always picking the two unders. The 90% screen kept 52 of 480 and both won on 50. No games involving Australia or England met that screen in 34 attempts. The fixed thresholds were supplied for one fixture. These are hypothetical results across other games and do not represent a demonstrated success rate on future requests.

## Pasted requests and evidence

Use the original [message format](../form_model/example_requests.txt). The capture step is optional and contacts listed sources. Use a new private directory for each run.

```powershell
python -m ml.sport_models context upcoming.txt | Set-Content -Encoding utf8 context.json
python -m ml.sport_models capture upcoming.txt --out "$HOME/sports_private_data/captures/run01"
python -m ml.sport_models research upcoming.txt context.json
```

Check the official fixture and final status, read the original source pages and use the [pregame checklist](../form_model/PREGAME.md). Fill the exact model group, participant names, venue and neutral flag in the context. Preserve the request hash. Each confirmed observation needs status `CONFIRMED`, a value, a source URL, publication and observation timestamps with UTC offsets. Use `NOT_STARTED` for the status check within 15 minutes before evaluation. For cricket, `toss` means the side batting first, `HOME` or `AWAY` in the parsed game, and conditions must confirm `FULL_20`. Record unknowns as unavailable. Missing evidence forces a pass. Historical requests stay closed. If delayed, independently verify the revised fixture before preparing a new request.

The capture command uses the repository's source access checks. A retrieved page still needs human or researcher review. The evidence checker checks presence, timing and request identity. It cannot authenticate the content of an observation. Research candidates never publish a pick. The 90% screen is an experimental target. Conflicting scenarios, sparse histories and unavailable information warrant a pass.

## Other sports

```powershell
python -m ml.sport_models groups tennis
python -m ml.sport_models pair basketball "Basketball/NBL" "Adelaide 36ers" "Tasmania JackJumpers" 2026-12-15 -2.5 181.5
```

The pair command takes home or first-listed side, opponent, date, signed first-side handicap and total. Soccer takes first-half goals and full-time goals instead. Use `--neutral` when applicable. The date above demonstrates syntax only. Direct calculations assume the information supplied and bypass evidence collection.

- Basketball uses lagged possession and efficiency data. Hockey uses regulation form, shot share, finishing, goaltending and special teams when present. Its scores include OT and the shootout goal.
- American football uses prior yards per play, passing, rushing, sacks and turnovers. Rugby league and union use separate try and kicking histories. Union excludes imprecise dates and known extra-time games.
- Baseball uses run distributions, shutouts, six-run games and one-run history. Australian rules uses scoring shots, accuracy, territory and clearances.
- Tennis preserves match length, format and surface, with mirrored neutral orientation and a 21-day results delay. Only completed matches qualify. Soccer estimates first-half and full-time goals. The separate Brazilian corners study lost to its baseline on 372 games in 2023 and stays historical only. No EPL corners estimate.
- These fits use the same regression and weighted historical sampling method with different targets, sport features and independent parameters. Missing box statistics fall back to training means. A group needs at least 80 earlier projected scores and a test sample. Historical field availability, stale fixtures and team naming remain limitations.

Across 44 intake cards, 32 model pairs could be graded. Only 20 also had comparable original pairs. The model won both on six versus five for the originals, with the one additional both-win coming from a conditional cricket replay. This is a comparison of leading candidates before abstention, with no demonstrated prospective advantage.

## Reproduction

Start with the [portable model guide](../../MODEL_QUICKSTART.md). By default the CLI reads the committed tables and checks their hashes. The public release includes historical AFL metrics for comparison. The fitted AFL model and its source files remain private. The general two-score cricket fit in sports.csv is a benchmark. The T20 command uses the dedicated four-component model in t20_tests.csv.

For training, use the [pinned dependencies](../../ml/form_model/requirements.txt) and local bulk data including private AFL inputs. The full request archive is also needed for replay. Use a new output directory outside the repository. To check the source, code and output hashes for that local fit, pass the same folder to verify.

```powershell
python -m ml.sport_models --folder "$HOME/sports_private_data/models/rebuild01" train
python -m ml.sport_models --folder "$HOME/sports_private_data/models/rebuild01" verify
```
