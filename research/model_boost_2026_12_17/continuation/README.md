# Ten-sport continuation · 18 December 2026

## Decision

Keep this model in research. On 415 games with decisive results for both selectors, both picks won on 157 games (37.83%) under joint ranking and 149 (35.90%) under independent ranking. The gain was 1.93 percentage points. A game-level paired bootstrap gave a 95% interval of −0.96 to +4.82 points. On those games the average conditional forecast was 44.40%, indicating overconfidence. Both methods used the same forecast distribution. This comparison measures selection, and cannot establish profitability or superiority to the previous release.

| Sport | Matched games | Both won using joint ranking | Both won using independent ranking |
|---|---:|---:|---:|
| American football | 11 | 1 | 1 |
| Australian rules | 21 | 4 | 3 |
| Baseball | 142 | 56 | 56 |
| Basketball | 85 | 31 | 31 |
| Cricket | 43 | 15 | 11 |
| Ice hockey | 37 | 13 | 10 |
| Rugby league | 18 | 5 | 6 |
| Rugby union | 2 | 2 | 1 |
| Soccer | 52 | 29 | 29 |
| Tennis | 4 | 1 | 1 |

[Comparison](comparison.csv) includes the November-onward subset, 23 versus 21 on 58 games. All outcomes had already been accessible during research. The intervals assume independent games and are exploratory, especially in small samples. An interval of zero width means the resampling had no variation. It does not prove equivalence.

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

The starting checkpoint was 57ca2e955702385f4e298dc88707f5816e2aceec. The later cloud-only best-model files were unavailable. The recovered ZIP's combined table has 708,779 rows across 141 scopes. It predates the 722,811-row table in the final cloud report. Of 36 input CSVs, 31 matched the manifest from the archive. One further 976-row source matched after recovery. Four partial sources stay outside the fit. Original captures and private histories stay outside Git.

[Refits](fits.csv) use the 16 December observations, including the source refresh, plus 187,718 eligible observations in uncovered competition-years. The 13 final fits total 636,211 training observations, with overlap between different score targets. These counts do not represent distinct games. Each output covers only its available seasons. The requested window starts 16 December 2011. The last permitted availability day is 15 December 2026 AEDT. Date-only scores enter from the next day and tournament-only tennis results retain a 21-day lag. Date-level records do not certify exact historical release times.

The sports engine updates ratings, recent scoring, rest and opponent histories after results become available. Each year gets a ridge model fitted on prior outcomes, with a two-year weighting half-life. The joint model weights intact past score pairs by recency and similarity of out-of-year forecasts. A sparse sample falls back to an empirical prior. Tennis outcomes are mirrored for neutral side order. The new score model does not retrain the separate legacy player or lineup modules.

[Score comparison](score_comparison.csv) covers annual historical tests from 2023 through June 2026. RMSE was lower than the preceding competition mean on 25 of 26 targets. The tennis margin reference is zero. The corners model missed that baseline. [A second experiment](blend_comparison.csv) used prior years' errors to blend forecasts with competition averages. Six targets improved, 16 worsened and four tied. Corner RMSE fell from 3.401 to 3.384, compared with 3.386 for the simple average. The blend stays separate from the tested selector. In the blend tables u is the first score target (margin, first-half goals, corners or early runs) and v the second (total or innings).

## Replay and numerical check

[Exam corrections](../book_lines/CORRECTIONS.md) leave 3,559 rows across 716 cards. [Replay](replay.csv) accounts for every row. Of 2,781 original sides, 2,755 have estimates and 26 are held for timing, endpoint or orientation. The 778 synthetic complements cannot be selected. The replay holds three most-corners contracts and five cricket match winners. Sevens uses its own scores. The reversed baseball cards P-228 and P-317 retain totals only. Results on tentative reporting dates or dates chosen via score agreement are excluded from primary pair selection. Where possible those rows receive a diagnostic prior frozen on 1 July 2026.

[Joint picks](pairs.csv) and [independent picks](independent_pairs.csv) use the same candidates. Row numbers refer to zero-based data positions in BOOK_LINES.csv. The 421 unique selected games include 265 team replays and 156 priors. Six games lack a matched decisive outcome. All 421 unconditional forecasts are included in the [simulation](simulation.json). The 1,000,000,000 seeded draws each sample one shared historical outcome for both legs. Maximum absolute error versus direct weighted summation was 0.08754 percentage points. This checks computation. It adds no newly observed games.

The report includes the names and hashes of required private inputs. The archived ZIP must remain in Downloads, with its gap_fill_data folder extracted under ~/sports_private_data/claude_20261218. The verified additional file lives at recovery/other_r7/matches.csv there. Source models require the 16 December private parquet observations. For an installation with a separate bulk cricket store, cache the 16 December improve.formats.history() table as refit/formats.parquet. The public coefficients require the corresponding private states and histories.

```powershell
python -m research.model_boost_2026_12_17.continuation.refit
python -m research.model_boost_2026_12_17.continuation.diagnostics
python -m research.model_boost_2026_12_17.continuation.blend
python -m research.model_boost_2026_12_17.continuation.evaluate
python -m research.model_boost_2026_12_17.continuation.simulate
python -m pytest -q research/model_boost_2026_12_17/continuation
```
