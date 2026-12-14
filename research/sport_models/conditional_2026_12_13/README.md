# Conditional score distributions and simulations · 13 December 2026

The conditional model reduced historical probability error in each of the ten sports. It also picked fewer successful pairs on the small supplied-line replay. The release stays the default for research forecasts. Use `--conditional` for a side-by-side estimate or `--draws` for seeded simulation. The new estimates are research-only and carry a PASS decision.

## What changed

The existing regressions turn earlier team or player histories into score projections. This fit learns how to turn those projections into **a joint probability distribution**. It reuses the verified projections by year, released fitted regressions, and historical results. It fits each sport separately and estimates each competition's spread and dependence from its own earlier games. A match with an extreme total and a small margin stays one observation. Each simulation draws one full result, preserving the relationship between both supplied lines and any pushes.

Validation used 82,014 games in 2024 and 2025. The 2026 comparison used 37,059 games across 90 tested competition, tour, surface or format groups. All six candidate distributions saw the same reference archive. On each game the comparison used the nine pairs of half-point thresholds formed from earlier marginal quartiles. The reported Brier score sums squared errors over the four possible joint outcomes and averages over grids and games. Lower is better. The earlier annual audit used a different cumulative-event score. [Sport-level scores](sports.csv) · [All 90 groups](competitions.csv) · [Fitted weights](weights.csv) · [Individual candidate results](components.csv)

| Sport | Games | Released | Earlier mixture | New mixture | New minus release, 95% weekly interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Basketball | 7,273 | .59279 | .58590 | .58501 | −.01113 to −.00557 |
| American football | 1,848 | .60654 | .59611 | .59570 | −.01403 to −.00747 |
| Ice hockey | 3,888 | .64193 | .63907 | .63843 | −.00501 to −.00202 |
| Rugby league | 1,114 | .63000 | .60131 | .59668 | −.04235 to −.02353 |
| Rugby union | 493 | .63986 | .61753 | .61634 | −.03227 to −.01508 |
| Australian rules | 845 | .64287 | .61435 | .61373 | −.03995 to −.01890 |
| Baseball | 3,339 | .64798 | .64642 | .64653 | −.00252 to −.00036 |
| Soccer | 3,774 | .59438 | .59271 | .59261 | −.00294 to −.00047 |
| Tennis | 13,334 | .62249 | .62123 | .62046 | −.00272 to −.00135 |
| T20 cricket | 1,151 | .56854 | .55676 | .55532 | −.01827 to −.00808 |
| All games | 37,059 | .61658 | .61147 | .61072 | |

The new model beat the release in 80 groups and the earlier mixture in 69. Baseball slightly favoured the earlier mixture. Of the ten groups that worsened versus release, five were cricket competitions, including the IPL and WBBL. The others were DEL, NRL, Primeira Liga, Champions League and ATP best-of-five clay. Strong T20 international results can mask weak domestic results. The grid's average log loss fell from 1.11803 to 1.10629 using a probability floor of 10⁻¹². Its modal pair hit rate rose from 50.51% to 51.03%. One game can generate several overlapping threshold pairs.

## What happened on real requests

Of 44 original requests, 32 had comparable graded model picks. Six competitions were unsupported, four games lacked a unique history match, and two cards lacked consistent grades. Across the 32, the two leading picks both won on 10 under the new model and 12 under the release. Six leading pairs changed. Basketball went from 5/15 to 3/15, hockey from 2/7 to 3/7, soccer stayed at 3/5 and T20 went from 2/5 to 1/5. Removing the four cases with conditional batting order leaves 9/28 versus 10/28. The highest new probability for a graded card was 69.43%. No graded pair reached the 90% threshold. [Release replay](release_replay.csv) · [Conditional replay](conditional_replay.csv)

For a like-for-like probability comparison, each eligible pair of supplied labels yields nine joint win, push or loss states using one graded side per label. Both predictions are scored against that same state. We average within each card first. Across 34 pairs on the 32 cards, Brier fell from .72859 to .72366. The median card's error rose by .01123. The mean gain is sensitive to individual cards. Earlier studies already examined these outcomes. The small sample, incomplete pregame evidence and reuse of 2026 data limit any inference about future picks. Historical screen rates are available by sport and probability cutoff. [Screen results](screens.csv)

## Distribution choices by sport

Each row describes a candidate that was implemented and evaluated. The published work motivates the choice of scoring process. The data transformations, constraints, priors and mixture are specific to this repository. The last column records what would be needed for finer simulations.

| Sport | Candidate and retained information | Limits and research |
| --- | --- | --- |
| Basketball | A bivariate Gaussian density ratio conditions margin and total on projected pace and efficiency through the existing form regression. The selected mixture put 40.1% on heavy-tailed residuals and 59.9% on the locally tilted archive. | Possession-by-possession simulation would require reliable possession sequences, rotations and late-game foul states. [Basketball Markov simulation](https://www.sciencedirect.com/science/article/pii/S0169207011000458) |
| American football | A compound Poisson model estimates the frequencies of 2, 3, 6, 7 and 8 point scoring events from team totals. The empirical paths preserve key margins and rare scores. | These are latent scoring marks. Drive-level estimates need starting field position, down, distance, play calls and quarterback availability. [Exact NFL score forecasting](https://www.sciencedirect.com/science/article/abs/pii/S0169207012001070) |
| Ice hockey | Per-team Poisson goal likelihood ratios reweight final scores with the overtime or shootout result intact. Earlier regulation goals and shot quality inform the underlying fit. | Manpower hazards would require full strength-state exposure, empty-net time and starting goalies. [NHL scoring rates](https://faculty.nps.edu/awashburn/docs/EstimatingNHLScoringRates.pdf#page=2) |
| Rugby league | Separate negative binomial scoring terms permit extra variance. Reweighting the paired results retains within-match dependence. | A directly fitted bivariate count model would need richer team histories. [Bivariate negative binomial rugby league research](https://onlinelibrary.wiley.com/doi/10.1111/1467-842X.00070) |
| Rugby union | The compound process uses 3, 5 and 7 points, folding successful conversions into the converted try. The underlying dataset excludes known extra-time results and imprecise dates. | Penalty opportunities, cards and territory would support state-specific event rates. [International rugby scoring rates](https://www.sciencedirect.com/science/article/pii/S0377221718307161) |
| Australian rules | A compound scoring law uses one-point behinds and six-point goals. Validation assigned this component zero weight. Lagged scoring shots and accuracy remain in the regression. | The fitted scoring mixture is a simplified approximation. Ground, pressure and shot location could refine conversion estimates. The base fit stays private. [AFL scoring patterns](https://www.uvm.edu/pdodds/research/papers/others/2015/kiley2015a.pdf#page=3) · [AFL dynamic forecasting](https://onlinelibrary.wiley.com/doi/10.1111/anzs.12225) |
| Baseball | Negative binomial terms allow run variance above the mean, with a Poisson limit. The empirical final-score archive retains extra innings. | Inning-level models need starting pitchers, bullpen state, park, lineup, base occupancy and outs. [Run distribution study](https://journals.sagepub.com/doi/10.3233/JSA-140001) |
| Soccer | Poisson terms apply to first-half and second-half goal counts. The empirical path guarantees first-half goals cannot exceed the final total. | A team-level Dixon–Coles low-score adjustment targets a different pair of scores. Dynamic goal hazards would need verified event clocks and match states. [Dynamic score modelling](https://www.sciencedirect.com/science/article/pii/S0169207018302048) · [In-play football models](https://www.mdpi.com/2076-3417/10/8/2904) |
| Tennis | A symmetric logistic model weights actual match winners within mirrored, completed score paths by tour, format and surface. A player can win the match despite winning fewer games. | A point-to-game-to-set Markov chain requires reconciled serve and return histories, tiebreak rules and match timing. Tournament dates retain a 21-day delay. [Serve-performance forecasting](https://journals.sagepub.com/doi/10.3233/JSA-200345) |
| T20 cricket | Four-dimensional residuals condition six-over runs, wickets, middle and death runs together. A negative binomial run and bounded binomial wicket candidate received effectively zero weight. Early all-outs retain their actual final score. | The fit covers full first innings or all out. Delivery-level transitions need validated batter, bowler, wicket and legal-ball states. Venue and XI sensitivity remain separate. [Twenty20 simulation](https://onlinelibrary.wiley.com/doi/10.1111/anzs.12109) |

### Separate historical test for Brazilian corners

The Brazilian Série A model predicts full-game corners and goals together. We tested negative binomial counts with separate dispersion estimates on the paired archive. The first 185 eligible games in 2022 supplied the reference distribution. The remaining 181 from August onward selected 91.4% released kernel and 8.6% flat history. All other components received zero weight. Across 372 eligible games in 2023 the Brier scores were .66526 for the released model, .66499 for the new mixture and .66247 for flat history. Flat history performed best. Usable data ended in 2023, so this diagnostic stays separate from the ten-sport 2026 comparison and current forecasts. Reproduce it with `python -m ml.pair_lab.historical_corners` using the private data. [Results and weights](historical_corners.csv)

## Estimation and validation

The first four components reuse the released adaptive kernel, flat history, a covariance-adjusted exponential tilt and a local correction to that tilt. The fifth estimates a multivariate Student t conditional-to-marginal density ratio with seven degrees of freedom. It uses a ridge slope towards the identity and competition-level bias correction. The sixth uses the sport law above. Compound scoring mark rates use 24 expectation-maximisation steps with a weak prior, followed by numerical inversion of the tilted expected score. Scores outside the simplified mark process remain available in the empirical support. Negative binomial dispersion uses the earlier score variance and mean. The conditional model centres and bounds log weights to limit single-event influence. It can only sample outcomes represented in that group's history. [Implementation](../../../ml/pair_lab/conditional.py)

Nonnegative weights sum to one and minimise historical four-way Brier error with a small penalty towards the released kernel. Fit boundaries use prior known dates. The minimum group archive is 80 earlier forecasts. Forecasts after the cutoff use the finished archive, including 2026 observations. No 2026 outcome enters mixture-weight selection. We resampled calendar weeks 2,500 times per sport, keeping the nine threshold outcomes from each game together. Intervals describe sensitivity within this replay. They omit between-season drift, model search and multiple comparisons. [Proper scoring rules](https://stat.uw.edu/research/tech-reports/strictly-proper-scoring-rules-prediction-and-estimation-revised) · [Predictive distribution stacking](https://sites.stat.columbia.edu/gelman/research/published/stacking.pdf) · [Fit code](../../../ml/pair_lab/fit_conditional.py)

## What the new historical data changes

The phase scenario applies only to the NBA, MLB, NFL and NHL. The 2015–2021 postseason prior uses one source per league and same-calendar-year regular-season averages, capped at 30 equivalent playoff games. The NBA, MLB and NFL contributed 578, 269 and 79 postseason observations. The historical NHL scores omit the deciding shootout goal, so the NHL calculation uses the compatible recent results alone. Recent fixtures join by competition, game ID and date. The model shrinks the postseason difference in projection errors, centres the shift by historical phase frequency and learns the adjustment strength on 2024–25. It excludes play-ins from this comparison. [Phase data audit](../data_audit_2021/ANNUAL_TRENDS_AND_AWARDS_2015_2021.md) · [Phase code](../../../ml/pair_lab/phase.py)

| League | 2026 playoff games | Shift in projected total | Playoff total RMSE before → after |
| --- | ---: | ---: | ---: |
| NBA | 85 | −8.041 | 20.052 → 17.202 |
| MLB | 40 | −0.084 | 3.136 → 3.105 |
| NFL | 13 | +1.171 | 14.633 → 14.776 |
| NHL | 82 | 0 | 2.246 → 2.246 |

The adjustment worsened NBA regular-season RMSE from 18.782 to 18.840. Phase results measure the projected total before sampling. The overall probability table and supplied-line replay use pooled projections. Preseason, exhibitions, All-Star fixtures, cups and play-ins have no dedicated fitted adjustment. The NBA Cup falls outside the 2015–2021 archive. The phase audit covers All-Star records separately. End-of-year awards, post-match reports and observed game-time conditions lack consistent evidence of pregame availability. Those fields have no fitted effect. [Phase results](phases.csv) · [Known data gaps](../validation_2026_12_12/README.md)

## Running the research models

These are hypothetical calculations. For supplied requests use `research` with the existing context format and `--conditional`. The extra estimate runs when the evidence checks pass. For an eligible competition a context may include `phase` set to `regular_season` or `postseason`. Omit it for the pooled model.

```powershell
python -m ml.sport_models verify --conditional
python -m ml.sport_models pair basketball "Basketball/NBA" BOS LAL 2026-12-15 -2.5 221.5 --phase postseason --draws 50000 --seed 771
python -m ml.sport_models t20 "Cricket/Men's T20I" Australia England 2026-12-15 --six 58.5 --twenty 192.5 --conditional --draws 50000
python -m ml.sport_models --folder "$HOME/sports_private_data/models/joint-2026-12-12" replay --conditional
python -m ml.pair_lab.fit_conditional --out "$HOME/sports_private_data/models/conditional-rebuild-01"
```

Read `conditional` or `conditional_form` for the new results. Exact probabilities sum the weight of every supporting path. Simulations report sample means, 5th, 50th and 95th percentiles, either-leg pushes, both wins and Monte Carlo standard error. That error measures randomness in the simulated estimate. Model uncertainty also depends on data coverage and whether the historical relationships persist.

The verification command checks the six fitted report tables and the exact base-model bindings. The portable release includes nine base fits. Supply the private folder for AFL and for original card replay. Rebuilding requires the local projected histories, phase archive and source schedules. Fit into a fresh directory. The two replay exports are separate historical diagnostics.

