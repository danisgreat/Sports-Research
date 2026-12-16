# Reconciled sports research · 14 December 2026

**Research only. Decision PASS.** Keep the current ranking, card probabilities, baselines and settlement rules unchanged. This comparison uses four new fitted models and the unchanged December 14 fits in the other six sports. The [original release](../refresh_2026_12_14/README.md) remains reproducible.

## What changed in the replay

[Supplied requests](supplied.csv) preserves all 35 matched rows. One NBA and one NHL request have no gradable pair. Results below use the same 33 graded requests, then remove four toss-conditional cricket cases. Each model chooses its highest probability of two wins across eligible markets on the same game.

| Sample | Model | Both won | Mean forecast | Selected pair Brier | Joint Brier |
| --- | --- | ---: | ---: | ---: | ---: |
| Graded | Original baseline | 12/33 | 43.61% | 0.23493 | 0.73494 |
| Graded | December 14 refresh | 11/33 | 42.66% | 0.22280 | 0.73022 |
| Graded | Reconciled | 13/33 | 42.39% | 0.23368 | 0.71974 |
| Excluding conditional toss | Original baseline | 10/29 | 43.17% | 0.24015 | 0.75858 |
| Excluding conditional toss | December 14 refresh | 10/29 | 42.26% | 0.22693 | 0.73831 |
| Excluding conditional toss | Reconciled | 10/29 | 42.12% | 0.22841 | 0.74026 |

Lower Brier is better. The selected pair score is squared error on both winning. Joint Brier sums squared errors across nine combinations of loss, push and win, averaging eligible label pairs within a game first. A push prevents both winning. A void removes that pair from grading.

The two extra wins depend on the conditional cases. The selected pair Brier worsened versus the refresh. The corrected model still predicted 42.12% against 34.48% observed outside those cases. The outcomes were available during development. The comparison cannot establish future accuracy, a reliable calibration adjustment, profit or a promotion decision.

**Independent check, 14 December.** No difference in the table can be told apart from chance. If each model's stated chances were exactly right, it would still win this few pairs or fewer in 33 games 25% of the time (baseline), 18% (refresh) and 43% (reconciled). The reconciled and refresh models chose the same pair in 31 of 33 games, and their paired Brier differences are about 1.2 standard errors from zero in opposite directions for the two scores. On the 37,059-game [2026 historical grid](../refresh_2026_12_14/sports.csv) the pair each model ranked highest won 51.07% against 51.13% stated, so choosing the highest pair does not overstate by itself. Whether stated chances run high on supplied lines can only be measured on supplied lines, with more games than this.

## Data and scope

- [2021 inventory](inventory_2021.csv) joins 200 sport and rank entries. Original acquisition, dated records, scored records, phase coverage, injuries and awards remain separate. A maximum from one feed does not establish full unique coverage. [Adjudications](adjudications.csv) links the league decisions. The private rugby overlay contains 188 Top 14 and 119 Pro D2 results with four Top 14 disputes resolved. Rugby fits remain unchanged.
- **Soccer** recovers 3,104 dated half-time results by implication from scoreless regulation finals. It checks the 26 recovered Bundesliga rows and 798 supplement rows without counting them again. It excludes two unplayed UEFA fixtures and leaves 1,688 missing half-times unresolved in the dated played subset. All 23 fitted soccer archives include scoreless outcomes. The earlier 5,246 figure used a wider population including undated rows.
- **Baseball** replaces the 855 earlier NPB rows for 2021 with 874 official club games, preserving draws and excluding two all-star games. A tied outcome needs explicit settlement support before a winner market can be estimated.
- **Basketball** uses the [EuroLeague corrections](../data_audit_2021/euroleague_corrections.csv) for Zenit–ALBA (87–71) and ALBA–Valencia (2 April 2021), and excludes the undated duplicate. A missing NCAAB kit row now prompts an explicit coverage warning.
- **Cricket** separates domestic and international T20 training and mixture weights. Group archives stay competition specific. The fitted model is batting first only and needs full-length conditions. A named side that chases, or a request made before the toss, now uses the separate [batting order forecast](../batting_order_2026_12_14/README.md) instead of being refused. A [fit with added inputs](../t20_inputs_2026_12_14/README.md) (second-innings form and team-sheet player strength) is now the current T20 research fit, and this corrected fit is its comparison.
- [Group tests](groups.csv) reports archive size and historical grid scores. Projections train on prior years, with mixture weights estimated on 2024–25 and a 2026 retrospective check. Zero tests mean no qualifying evaluation for that archive. The grid differs from the requested lines. The model cutoff is 12 December, with the last fitted cricket observations on 4 December.

## Before a game

Run from the repository root with the research dependencies. The first command prints the original refresh's sport-level history ages. The second also attempts an incremental local [Cricsheet](https://cricsheet.org/downloads/) update for the specified leagues over the last 14 days, excluding the current UTC day.

```powershell
python -m ml.slate
python -m ml.slate --refresh BBL ILT20
```

The local update added 20 innings from 10 matches through 12 December, and a second run on 14 December added one WBBL match. Cricsheet held no BBL game after 12 December at that time. Later executions check for conflicting existing rows. These records feed history packs and one-chat preparation. They do not refit the models.

**T20 forecasts now use them.** The private comparison and the [batting order forecast](../batting_order_2026_12_14/README.md) carry each stored first innings played before the game into the fitted snapshot: team form, league form and one more reference path, in date order, by the fitted update rule ([roll.py](../../../ml/sport_models/roll.py)). Coefficients and mixture weights are not refitted and the stored snapshot is unchanged. Each output lists what was carried under `carried_forward`. Run the refresh before a T20 game so the latest completed games are included. Other sports require separate source refreshes. Schedule links for [BBL](https://www.cricket.com.au/matches/series/CA%3A4691/kfc-bbl-16) and [ILT20](https://www.ilt20.ae/) are starting points only. Confirm the actual fixture, competition, start and status independently.

One-chat preparation does not suggest request times: the standing owner rule is that requests are never asked for earlier, so the `RECHECK_WINDOWS.csv` output added earlier on 14 December was removed the same day. No background task is scheduled. Refresh status again before freezing if necessary. The existing status check allows at most 15 minutes since observation.

## Private comparison

From 15 December the forecast side of this comparison is the [opponent-adjusted fit](../ratings_2026_12_15/README.md) for nine sports and the [one-scale T20 fit](../t20_scale_2026_12_15/README.md) for internationals. `previous` is the fit before it.

Use one genuine request per text file. Keep the UTF-8 request, evidence and result files in a private folder. In PowerShell set `$work` to that folder and run these steps separately.

```powershell
python -m ml.sport_models log-template "$work/request.txt" | Set-Content -Encoding utf8 "$work/evidence.json"
# Complete the evidence before previewing or freezing.
python -m ml.sport_models.shadow preview "$work/request.txt" "$work/evidence.json"
$receipt = python -m ml.sport_models.shadow freeze "$work/request.txt" "$work/evidence.json" | ConvertFrom-Json
python -m ml.sport_models.shadow result-template $receipt | Set-Content -Encoding utf8 "$work/result.json"
# After the event, fill in all original grades and observed start and result evidence.
python -m ml.sport_models.shadow settle "$work/result.json"
python -m ml.sport_models.shadow monitor
```

1. For T20, the toss evidence is `HOME` or `AWAY` for the side batting first, or `NOT_YET_HELD` before the toss. Keep the template's single-element array and request hash. Resolve exact model names, fixture ID, competition, group, venue side, phase, format, scheduled and source start. Repeat the verified mapping in the fixture evidence. Check each settlement endpoint before recording it. Supply confirmed facts, source URLs, publication and observation times with UTC offsets. A delay requires fresh post-schedule status and an independently verified later start. Evidence fields are operator attestations. The code cannot verify page contents.
2. Review the latest group and team games. The three-day age flag and an absolute model-to-line gap above 0.4 standard deviations prompt review only. Neither threshold adjusts probabilities. Confirmed team news is evidence for review and is not automatically converted into point adjustments.
3. Freeze once before play. The receipt binds the request, model, evidence and probabilities. After final results, supply the actual start and supporting evidence, plus one WIN, LOSS, PUSH or VOID per original side. Review the original market terms independently. Local SHA-256 receipts detect content changes but cannot prove an independent timestamp or detect deletion of a complete record set.
4. Monitor reports frozen, pending, settled and graded counts. Matched deltas use current minus previous on common eligible games, with separate selected-pair and full distribution counts. The private store is under `~/sports_private_data/models/shadow-comparison-20261214`. It is separate from the earlier pair trial and the live registry. Rejected requests do not enter its denominator. No real events were registered during development.

## Verification and remaining experiments

```powershell
python -c "from ml import model_snapshot as m; from ml.sport_models.corrected import PORTABLE; print(m.verify(PORTABLE))"
python -m ml.sport_models.corrected --verify --export
python -m ml.sport_models.reconciled_audit
python -m ml.sport_models.corrected_replay
python -m ml.sport_models.t20_scenarios BBL 167 --target-sd 32.36
python -m ml.sport_models.t20_scenarios ILT20 165 --scale-sd 0.25 --target 151
```

The first command checks the four [portable files](../../training_releases/reconciled_2026_12_14/FILES.csv). The next three require private inputs and fitted snapshots. The [private snapshot digests](models.csv) identify the reviewed fits. Run `python -m ml.sport_models.corrected` to rebuild from the same inputs. A changed fit requires a fresh destination. The two scenario examples use pre-2026 league phase rates and illustrative means and spreads. The solver targets an uncensored mean. The chase stops on reaching the winning target, so its observed mean can be lower. Matching a historical spread does not validate a conditional game forecast.

The [live freeze](../../../CURRENT_STATE.md), [model separation](../../../ML_PIPELINE.md) and [benchmark protocol](../../../BENCHMARK_PROTOCOL.md) still apply. Keep prices outside the research pipeline. Further evaluation requires genuine pregame evidence and paired outcomes. Automatic shrinkage, market anchoring, fixed postseason offsets, player impact, regulation-only hockey, tennis date recovery and weather features need their own source and evaluation work. Restricted NFL weekly downloads were excluded. No league was dropped solely on the basis of this small replay.
