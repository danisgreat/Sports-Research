# At least one win from two supplied picks · 18 December 2026

A [subsequent training study](training/README.md) adds the `--trained` option, using the same data cutoff and a new score ensemble.

## Research decision

Use `python -m ml.boost request.txt --refit` for the new research ranking. The [selector](selection.py) maximizes the weighted chance of at least one win on shared score paths. Ties favor the chance of both winning. Quotes, ranks and grades are excluded from selection. Each game contributes at most one pair. Both picks must be supplied, use distinct score measures and share a compatible historical distribution. The default base route is unchanged.

| Ranking | At least one win, 420 settled | Both win | At least one, last 58 | Both, last 58 |
|---|---:|---:|---:|---:|
| [New objective](either_pairs.csv) | 351 (83.57%) | 139 (33.10%) | 47 | 19 |
| [Both wins, refitted](pairs.csv) | 337 (80.24%) | 156 (37.14%) | 48 | 22 |
| [Product of marginal probabilities](independent_pairs.csv) | 344 (81.90%) | 152 (36.19%) | 49 | 21 |
| Saved both-win picks before this refit, commit 622977bc4 | 338 (80.48%) | 157 (37.38%) | 48 | 23 |

[Results by sport](either_comparison.csv) include 212 single wins, 139 double wins and 69 pairs without a win for the new ranking. A push counts as a nonwin. One void game is excluded. Removing push games too gives 349 hits on 416 games. The same-refit comparison gained 42 hits and lost 28, a net 3.33 percentage points. The exploratory 95% game bootstrap interval spans −0.48 to +7.38 points. It assumes independent games. The later sample from 1 November was one hit behind both-win ranking. A pick winning does not ensure a profit across the two picks.

## Calibration

Raw probabilities remain available. The displayed pair estimates mix 1% weight on two independent even chances to avoid absolute certainty from finite histories. Two ridge-regularized log-odds offsets adjust the chance of any win, then the conditional chance of both given a win. Multiplying gives a coherent probability of both winning. The same monotone adjustment applies to each candidate for the primary objective. Single-line estimates remain raw.

Each month's [offsets](offsets.json) use settled games dated at least 21 days before the first of that month. The 1 November fit is frozen through the cutoff and uses 330 games dated through 11 October. Scores enter on a date-based lag because the archive lacks exact grade receipt timestamps. The score fits never use exam grades as features. This separate calibration experiment reuses earlier exam outcomes. The historical archive had already been seen in research, including before the smoothing change. This is retrospective evidence only.

| At least one win | Observed | Raw forecast | Adjusted forecast | Raw Brier | Adjusted Brier |
|---|---:|---:|---:|---:|---:|
| All 420 settled games | 83.57% | 87.66% | 87.19% | 0.13627 | 0.13558 |
| November onward, 58 games | 81.03% | 87.35% | 85.27% | 0.15397 | 0.15173 |

Overconfidence remains. Lower Brier is better. On the same 58 games, both-win Brier went from 0.22100 to 0.22103. Keep this research-only pending new pregame evidence.

## How to run

Use the repository root, with the research dependencies and local histories installed.

```powershell
python -m ml.boost request.txt --refit --json
python -m ml.boost request.txt --refit --as-of 2026-10-01
python -m ml.boost.opening_log --help
```

The default route uses the recovered base predictors. A past event uses an as-of day capped by its schedule. If a private replay is unavailable, the interface can use the local refit and labels it refit_replay. Explicit --refit requests use the joint model. Team names have to resolve against the history for a team estimate. Otherwise the output labels competition, format or sport priors. Some tennis events require Best of. Unsupported endpoints stay unpriced. For a first-innings cricket line the forecast is conditional on the named side batting first. The replay uses priors to avoid learning the batting order from a result.

The refit reports raw win probability with pushes separate. It selects two distinct score measures from the same set of historical paths, excluding automatically generated opposing team sides. A three-way soccer winner loses on a draw. Half-time and corner probabilities from separate samples cannot form a joint pair. The recovered base modules have their own push definitions. See each sport's predict.py.

The [input adapter](../../../ml/boost/context.py) separates optional model fields from manual checks. A routed field can still be unresolved by an individual model. Price and closing quotes stay outside prediction. Starting pitchers can enter the recovered baseball model. A listed injury, goalie or quarterback does not imply a trained adjustment. The separate [paper ledger](../../../ml/boost/opening_log.py) retains time-stamped NBA and MLB opening-total evidence, including stake limit, price, closing quote and later grade. It cannot prove the authenticity of a quote. Retain its receipt hashes independently. No live wagers or promotions occurred.

## Evidence and training

The starting checkpoint was 57ca2e955702385f4e298dc88707f5816e2aceec. The later cloud-only best-model files were unavailable. The recovered ZIP's combined table has 708,779 rows across 141 scopes. It predates the 722,811-row table in the final cloud report. Of 36 input CSVs, 31 matched the manifest from the archive. One further 976-row source matched after recovery. The four remaining sources have separately hashed [replacement files](replacements.csv). Exact recovery of the originals is unverified. Original captures and private histories stay outside Git.

| Recovery | Rebuilt rows | Previous reference | Admitted observations |
|---|---:|---:|---:|
| [Finnish basketball and U20 hockey](recovery/basketball_r7/README.md) | 1,046 | 1,052 | 1,046 |
| [Additional competitions](recovery/sikkim/README.md) | 12,435 | 12,454 | 7,574 |
| [Argentina reserves](recovery/soccer_r7a/README.md) | 43 | 42 | 43 |
| [Sikkim and Cambodia](recovery/sikkim/README.md) | 30 | 32 | 28 |

See [year and endpoint counts](source_coverage.csv) and admission ledgers for [basketball](admitted_basketball.csv), [hockey](admitted_ice_hockey.csv) and [soccer](admitted_soccer_ft.csv). The 8,691 admitted observations precede model warm-up and include two previously recorded Sikkim results once each. The screen excludes 524 early rows, six ambiguous hockey rows, a 2014 annotation and an inferred Cambodian group match. Existing histories take priority for covered years. The Argentine reconstruction has one more row than the earlier export and uncertain exact overlap. Six Finnish basketball fixtures and 21 Sikkim results remain unidentified. Some U20 team totals disagree with the archive. See source notes for limitations and rights.

A hockey feed labels the way a game ended. All decisive regulation, overtime and shootout finals are now eligible. Restricting this feed to shootout-labelled rows had biased the added sample toward narrow margins. Unknown endings, awards and tied finals are excluded.

[Refits](fits.csv) use the 16 December observations, including the source refresh, plus 222,934 eligible observations in uncovered competition-years. The 13 final fits total 670,818 training observations, with overlap between different score targets. These counts do not represent distinct games. Each output covers only its available seasons. The requested window starts 16 December 2011. The last permitted availability day is 15 December 2026 AEDT. Date-only scores enter from the next day and tournament-only tennis results retain a 21-day lag. Date-level records do not certify exact historical release times.

The sports engine updates ratings, recent scoring, rest and opponent histories after results become available. Each year gets a ridge model fitted on prior outcomes, with a two-year weighting half-life. The joint model weights intact past score pairs by recency and similarity of out-of-year forecasts. A sparse sample falls back to an empirical prior. Tennis outcomes are mirrored for neutral side order. The new score model does not retrain the separate legacy player or lineup modules.

[Score comparison](score_comparison.csv) covers annual historical tests from 2023 through June 2026. RMSE was lower than the preceding competition mean on 25 of 26 targets. The tennis margin reference is zero. The corners model missed that baseline. [A second experiment](blend_comparison.csv) used prior years' errors to blend forecasts with competition averages. Six targets improved, 16 worsened and four tied. Corner RMSE fell from 3.401 to 3.384, compared with 3.386 for the simple average. The blend stays separate from the tested selector. In the blend tables u is the first score target (margin, first-half goals, corners or early runs) and v the second (total or innings).

## Replay and numerical check

[Exam corrections](../book_lines/CORRECTIONS.md) leave 3,559 rows across 716 cards. [Replay](replay.csv) accounts for every row. Of 2,781 original sides, 2,755 have estimates and 26 are held for timing, endpoint or orientation. The 778 synthetic complements cannot be selected. The replay holds three most-corners contracts and five cricket match winners. Sevens uses its own scores. The reversed baseball cards P-228 and P-317 retain totals only. Results on tentative reporting dates or dates chosen via score agreement are excluded from primary pair selection. Where possible those rows receive a diagnostic prior frozen on 1 July 2026.

Row numbers refer to zero-based data positions in BOOK_LINES.csv. The 421 unique selected games include 265 team replays and 156 priors. [Simulation](simulation.json) checks the raw probabilities using 1,000,000,000 seeded draws across all 421 games, each with one shared historical outcome for both legs. Maximum absolute error against direct summation was 0.07532 percentage points for at least one win and 0.08754 for both. Simulations add no observed games. [Legacy comparison](comparison.csv) uses a different denominator, requiring decisive grades for the both-win and product selectors.

The report includes the names and hashes of required private inputs. The archived ZIP must remain in Downloads, with its gap_fill_data folder extracted under ~/sports_private_data/claude_20261218. The four replacement files must match replacements.csv and live in round8/<folder>/matches.csv under the same private root. The verified additional file lives at recovery/other_r7/matches.csv there. Source models require the 16 December private parquet observations. For an installation with a separate bulk cricket store, cache the 16 December improve.formats.history() table as refit/formats.parquet. The public coefficients require the corresponding private states and histories.

```powershell
python -m research.model_boost_2026_12_17.continuation.refit
python -m research.model_boost_2026_12_17.continuation.diagnostics
python -m research.model_boost_2026_12_17.continuation.blend
python -m research.model_boost_2026_12_17.continuation.evaluate
python -m research.model_boost_2026_12_17.continuation.simulate
python -m pytest -q research/model_boost_2026_12_17/continuation
```
