# Forecasting and paired selections · 13 December 2026

**Keep the released selection model as the default.** The new ensemble estimated lower average binary probability error on 38 historical requests. The release picked one more successful pair. The sample covers just basketball, ice hockey, soccer and T20 cricket. No prospective performance claim follows.

## What happened on the supplied lines

| Selection policy | Both won | Predicted both-win rate | Observed | Binary Brier |
|---|---:|---:|---:|---:|
| Release | 13/38 | 42.99% | 34.21% | .22670 |
| Conditional distribution | 11/38 | 41.60% | 28.95% | .20457 |
| New projection ensemble | 12/38 | 41.41% | 31.58% | .21290 |

[Expanded comparison](expanded.csv) · [Original model study](../conditional_2026_12_13/README.md)

The table scores whether both of each model's chosen sides won. Different policies can pick different sides. A push fails the both-win target. The fixed-label nine-outcome scoring in the earlier study answers a different question. There is no evidence for near-certain picks. The outcomes were already observable during this research.

1. The [request register](requests.csv) preserves all 44 original requests. Matching USC Upstate with South Carolina Upstate on opponent, league and date added a 33rd comparable request. The historical replay accepts this alias only in the supplemental research path. We retained the archived evidence, prices, picks and grades unchanged.
2. The [five additional rows per policy](supplement.csv) use exact scores and event IDs. Two scores agreed with existing game history despite missing card grades. Three projections used a fresh January 2026 fit and team histories available before the fixture date. The Premier League inputs were up to 56 days stale because of missing half-time scores. Take that result with particular caution. These five events enter only the expanded table.
3. Source evidence comes from [Miami and Atlanta](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401910070), [Montreal and Tampa Bay](https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/summary?event=401892840), [Calgary and Washington](https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/summary?event=401892863), [Manchester United and Coventry](https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/summary?event=401879210) and the [Cricsheet WBBL archive](https://cricsheet.org/downloads/wbb_female_json.zip), match 1543986. Cricket Australia also [reported the final](https://www.cricket.com.au/news/4619259/wbbl-12-coin-toss-sydney-sixers-perth-scorchers-final-ash-gardner-beth-mooney-final-thrilling-finish). The WBBL score was 50 at six overs and 123 at twenty. Source responses are private and the report records their hashes.
4. Six requests still lack an eligible competition model. Three are AHL, one Japanese B league, one Israeli basketball and one Latvian hockey. None was silently mapped to another competition.

### Ranking and uncertainty on the 33 common requests

[All 152 candidate combinations](all_pairs.csv) include 140 with both grades available. Labels and directions remain attached. The rows include a loss/push/win matrix, both-win probability, deviation from the product of marginals, stress bounds, disagreement and rank stability. They cover the games reaching the scoring step, including incomplete grades. [Selected pairs](selected.csv) · [Policy comparison](policies.csv) · [Sport and competition detail](breakdown.csv)

The standard ranking maximises joint probability over distinct labels and score variables. The robust variant ranks by 75% nominal probability plus 25% of the minimum stressed probability minus a quarter of the component standard deviation. A third policy maximises the stressed minimum. Perturbations move each projected coordinate by half a historical projection standard deviation in both directions with a small floor. The prospective adaptive screen also tries each component's projection. Stress ranges describe these particular perturbations. They carry no statistical confidence level.

Neither robust policy improved the 10/33 conditional result. Excluding four conditional toss requests left the release and adaptive policy tied at 10/29. The adaptive stability filter alone retained 22/33 and won both on 8/22. At a 50% probability threshold 9/33 remained and 5/9 won both. No adaptive estimate reached 70%. Never choose a cutoff by maximising this table. [Screen and coverage trade-offs](screens.csv)

[Selection training](selection.csv) learns a convex blend from all fully graded supplied combinations. Each event gets one unit of weight regardless of the number of combinations. Four units of shrinkage favour the release. The first ten earlier complete matches are the minimum for this diagnostic. With 23 subsequent requests the learned policy changed no selections and tied the release on 10/23. Excluding the held competition from the selection fit left 19 requests and 8 both-wins for each. This checks transfer of the ranking model. The underlying score models still have competition histories.

[Calibration](calibration.csv) compares raw probabilities, Platt scaling, temperature, beta, isotonic and shrinkage after selection. For the adaptive model, shrinkage reduced average squared error from .24390 to .23515 on 23 later requests. Isotonic worsened it to .33655. These tiny samples cannot establish a reliable correction. Training used the next-day result convention and prior match dates, which are proxies for when results were available. [Reliability bins](reliability.csv) · [Calibration methods](https://scikit-learn.org/stable/modules/calibration.html)

## What changed in the ten models

The new projection fit combines ridge, a regularised additive model with piecewise-linear curves, CatBoost and LightGBM. Earlier team or player histories provide the inputs. Tennis orientation is mirrored. Competition-specific weights shrink toward the sport-level weights. Estimates use the sport weights below 80 validation rows. The existing joint score archive and six-component distribution remain fixed for this comparison. We also tested an online Gaussian state filter with decaying participant effects and a two-state Markov filter for high and low scoring. Both update after a result becomes eligible and remain separate diagnostics. [Projection errors](projection_errors.csv) · [Code](../../../ml/pair_lab/projections.py)

Annual rolling fits produce 84,109 eligible projections for 2024–25 weighting and 37,503 for 2026 score error. Probability testing requires at least 80 earlier projected games in each group and covers 37,059 games. Test outcomes were previously inspected. The supplied-line experiments are separate. [Rolling evaluation](https://otexts.com/fpp3/toolbox.html)

| Sport | Conditional Brier | New ensemble Brier | Change |
|---|---:|---:|---:|
| Basketball | .585006 | .584059 | −.000947 |
| American football | .595697 | .596736 | +.001039 |
| Ice hockey | .638433 | .638365 | −.000069 |
| Rugby league | .596682 | .596487 | −.000195 |
| Rugby union | .616343 | .616696 | +.000353 |
| Australian rules | .613726 | .613530 | −.000196 |
| Baseball | .646534 | .646494 | −.000040 |
| Soccer | .592615 | .592636 | +.000021 |
| Tennis | .620457 | .620609 | +.000153 |
| T20 cricket | .555320 | .554863 | −.000457 |
| All games | .610719 | .610611 | −.000108 |

Lower is better. This is a four-outcome score across nine historical threshold combinations per match. The new projections improved six sport averages and 48 of 90 tested groups. Only basketball improved with a weekly bootstrap interval wholly below zero. The American football interval was wholly above zero. Intervals do not account for model search or multiple comparisons. [Sport results](adaptive_sports.csv) · [Competition results](adaptive_groups.csv)

## Data repairs and context

[Weekly NFL team records](https://github.com/nflverse/nflverse-data/releases/tag/stats_team) for 2015–2026 were downloaded and hashed. The separate overlay matches game ID, team and opponent. Net yards per play includes negative sack yardage, with carries, pass attempts and sacks as plays. Opponent giveaways must equal takeaways in both directions. All 1,604 NFL matches gained paired yards per play and 1,591 gained turnover margins. Thirteen discrepancies remain missing. Rebuilding lagged features for 209 NFL test games reduced margin RMSE from 12.337 to 12.326 and total RMSE from 14.271 to 14.234. The NFL overlay was tested independently of the four-model ensemble. [Source receipts](nfl_sources.csv) · [NFL evaluation](nfl.csv)

The [coverage register](coverage.csv) counts 161,739 archived projection rows by competition group, year, season and recorded stage. It covers 117 groups including those below the probability test minimum. It measures available fields in these inputs. It cannot establish completeness against every official schedule. Stage labels include source-specific rounds. Unknown values stay unknown.

The [context fit](context_sensitivity.csv) estimates joint ridge associations with the baseline's score errors in 84 groups. It found lower error for 78 of 186 group-target combinations. In the NBA example both margin and total got worse. Use these coefficients only for hypothetical scenarios. Observed conditions, actual minutes, the goalie who played most and final team sheets can be known after a match. They were excluded from headline forecasts. Basketball uses participants with positive minutes, hockey the most-used goalies, cricket listed XI and soccer recorded starters. The both_lineups field means some player information for both sides. It does not assert completeness or pregame confirmation. Missing staff in this register does not imply the separate staff archive is empty.

The inputs also support exact venue or location, surface, roof, temperature, wind including an outdoor interaction, officials, coaches, starting quarterbacks and competition phase where recorded. Player indicators are side-specific. The coefficients describe associations and cannot establish a causal player value, expected minutes, or effect of an injury. The separate AFL source has no eligible context fields here. No unsupported competition, preseason, exhibition, cup or play-in inherits a bespoke fitted adjustment. News, injuries, appointments and forecasts still require time-stamped evidence. No automated news sentiment or inferred injury effect is applied.

## Event simulations

[Simulation checks](events.csv) cover 20,000 draws per sport with seed 771. These are population-level checks for one group per sport. They do not price supplied selections.

| Group | Mechanics | Main limitation |
|---|---|---|
| NBA | Paired shot opportunities, two-point, three-point and free throw conversion, five-minute overtime | No rotation or possession sequence |
| NFL | Scoring play counts and reconciled score increments | No unscored drives or field position |
| NHL | Period goal rates and empirical tie resolution | No shot clock, goalie or penalty states |
| AFL | Paired scoring shots and binomial goal conversion | 168.4 simulated points versus 178.6 observed |
| NRL | Paired tries, goal attempts and field goals | No tackle or interchange sequence |
| Premiership rugby | Tries, penalty tries, conversion draws, drop and penalty goals | No territory or card sequence |
| MLB | Historical plate outcomes and base-out simulation | 2015–21 rates, simplified baserunning, automatic runner and no starting pitcher effect |
| Premier League | Dixon–Coles low-score correction and goals split by half | No event-time tactics or cards |
| ATP hard court best of three | Exact serve-to-game-to-set recursion and draws from the match grid | Equal serve strength from charted matches |
| IPL | Over-level run and wicket transitions conditional on overs and wickets with fallback to the same over | Simulated SD 27.2 runs versus 36.7 observed |

The existing [additional simulation modules](../../../ml/sim/) include delivery-level cricket, goalie pulls, baseball and point-level tennis. Verified event inputs and further validation are required before attaching these to individual games.

## Running the private forecasts

The extra CatBoost and LightGBM packages were installed under the private models folder. The version list is [here](../../../ml/pair_lab/requirements.txt). The research fits and inputs stay outside the repository. Run from the repository root in PowerShell.

```powershell
$env:PYTHONPATH = "$HOME/sports_private_data/models/experiments_lib"
python -m ml.pair_lab.verify_decision
python -m ml.pair_lab.trial monitor
python -m ml.pair_lab.trial template requests.txt | Set-Content -Encoding utf8 context.json
python -m ml.pair_lab.trial freeze requests.txt context.json
python -m ml.pair_lab.trial settle result.json
```

Use an unused context file for the template. Fill one context per game using the existing research input format. Supply the exact group, participant IDs, event ID, venue and neutral flag. Confirm the fixture binding in the generated order and check every settlement tuple against the supplied terms. Every required fact includes status CONFIRMED, value, source URL, publication time and observation time with UTC offsets. The start check requires NOT_STARTED within 15 minutes. For T20 confirm HOME or AWAY batting first and FULL_20. Each fact can include a corroboration list of further confirmed observations with the same value. The program counts distinct hostnames. Independent reporting and source content still require verification.

Optional scenarios are a list of records with probability, values, basis, source, published and observed. The probabilities must sum to one. The values object accepts known fields from [the context module](../../../ml/pair_lab/context.py), including a_players and b_players as lists of exact IDs, wind_mph and temp_f. An empty values object represents the unchanged baseline. A T20 scenario uses the batting side first. The fitted associations are added to the ensemble for sensitivity only. An unknown factor fails the scenario. Record the source for assumptions and avoid using outcomes to set probabilities.

The output includes the four projections, each eligible pair, component disagreement, scenario contributions, selection flags, and a SHA-256 receipt. Missing evidence can produce a recorded pass. Each result file must contain receipt, event_id, actual_start, source, published, observed, start_evidence and grades. The start_evidence object needs its own source, published and observed. Grades are objects containing label, side and grade for every original direction. Use WIN, LOSS, PUSH or VOID. Actual start must follow the freeze, and both timestamps must use offsets. Conflicting or duplicate results fail. Results remain separate from live records. Content hashes detect modified files given their receipts. They cannot independently establish capture time or prevent deletion.

The monitor counts the first eligible snapshot per event even if a later forecast has a better result. It reports calibration gaps, rolling 50-game errors, both wins, pushes and competition outcomes. After ten earlier settled, non-void games in the same group and projection version, the next freeze adds a separate shrinkage estimate using the original prediction as a 20-game prior. This is a research setting. The workflow runs when invoked. No scheduled collector, live ledger change or automatic promotion is active. No genuine future results were available in this run.

## Reproduction and boundaries

The private fits live under `$HOME/sports_private_data/models` in `projection-research-20261213` and `context-20261213`. The source caches are `nfl_weekly_20261213` and `supplement_20261213`. The prospective records have their own `prospective-20261213` folder. The following commands rebuild the diagnostics using the installed models. Choose a fresh output directory.

```powershell
$out = Join-Path $env:TEMP ("sports-evaluation-" + [guid]::NewGuid())
python -m ml.pair_lab.actual $out
python -m ml.pair_lab.selection $out
python -m ml.pair_lab.recovery $out
python -m ml.pair_lab.nfl $out
python -m ml.pair_lab.events $out
python -m ml.pair_lab.adaptive $out
python -m ml.pair_lab.context $out --root "$HOME/sports_private_data/models/context-rebuild-01"
```

To train fresh projection candidates, run `python -m ml.pair_lab.projections --out "$HOME/sports_private_data/models/projection-rebuild-01"` and pass that directory to the adaptive evaluation with `--folder`. The trial and actual replay use the dated default fit. Keep future revisions separate. The verifier checks aggregate arithmetic, the coverage of requests, probability matrices, source digests, fitted files and the [manifest](manifest.csv). Use `--reports-only` without private inputs. No personal model choice should be promoted from these exposed outcomes. Additional independent games, complete market terms and dated evidence are still needed.
