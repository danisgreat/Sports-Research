# Review of 66 missed pairs

Replaying the saved joint model reproduced the selected IDs and probabilities in all 421 games. Of 420 settled selections, 354 won at least one leg (84.29%) and 138 won both (32.86%). P-540 was void. The 58 games from November onward returned 47 either wins and 20 double wins. This historical assessment cannot certify future performance.

## Cases worth reviewing

- 64 double losses and two push plus loss results accounted for all misses. P-616 Converge -2 pushed at full time, although regulation alone would have lost. The other leg was under 221.5. P-587 over six goals pushed while Ducks ML lost. A push does not count as a win.
- In 65 misses another eligible settled pair hit at least once, and in 62 one could have won both. In 22 misses the best successful alternative was within two percentage points of the selection after calibration. P-426 had no successful alternative. Its first-half under 1.5 won outside the eligible full-time pool. Synthetic complements were excluded.
- Among 354 hits, 338 had another either winner and 241 had another double winner. Hindsight availability alone says little about which alternative to choose. Seventeen settled selections differed from the raw top pair, including three misses. P-215 and P-280 had successful alternatives that ranked higher before calibration.
- Five misses carried at least 90% confidence. P-027 and P-280 matched saved scores. P-452 was the sole miss above 95%. India scored 100/0 through six overs and 221/7 in the innings, beating both unders (combined log 4, lines 1792 and 1794). P-379 paired a five-over over with an innings under. P-323 paired first-half over 0.5 and full-time under 2.5. The last two rely on source grades in this check.

## Where confidence differed from outcomes

The mean calibrated chance of at least one win was 83.00% across misses and 85.21% across hits. Overall the forecast was 84.86%. The either-win Brier score improved from 0.131895 to 0.130121 on the same selections. Both-win Brier worsened from 0.209480 to 0.211480 despite the mean forecast of 32.75% tracking the aggregate rate closely.

| Sport | Either wins / games | Forecast | Both wins |
|---|---:|---:|---:|
| Baseball | 124/144 | 83.2% | 51 |
| Basketball | 76/86 | 84.4% | 31 |
| Soccer | 50/52 | 90.6% | 20 |
| Cricket | 33/43 | 88.0% | 10 |
| Ice hockey | 28/38 | 80.5% | 11 |
| Australian rules | 16/21 | 86.0% | 5 |
| Rugby league | 12/18 | 86.6% | 6 |
| American football | 8/11 | 81.1% | 1 |
| Tennis | 5/5 | 85.7% | 2 |
| Rugby union | 2/2 | 82.2% | 1 |

Rugby league, cricket and Australian rules warrant fresh calibration checks. Small sport samples limit conclusions. Team replay missed 42/265, competition priors 19/126, format priors 4/16 and sport priors 1/13. In 46 misses the saved calibration count was below 30.

At an either-win threshold of 90%, 82/87 hit and 36/87 won both. At 95%, 29/30 hit and 19/30 won both. A both-win threshold of 50% produced 19/31 double winners. These overlapping subsets are descriptive. Filtering to 95% retains only 30 of 420 games.

## Evidence and reproduction

The 132 missed legs include 104 textual contract and grade matches and 18 exact OneChat card, label, side and outcome matches. Eight archive references for P-215, P-220, P-231 and P-229 could not be opened as local files. P-163 used an abbreviated grade list but the logged 60–43 result implies a 17-point margin and total of 103, confirming both losses. All five of these cases also matched saved scores.

The separate arithmetic check agreed on 982 eligible settled full-game line IDs across 251 games, including both selections in 41 misses. For the remaining 25 misses this check lacks complete score proof. The check requires a unique ordered team, date and group match in a supported saved table. It skips segment and innings grades and does not establish independent source custody. Source text checks match a contract and following grade token after formatting normalization. GRADES_ONLY describes missing numeric fields in BOOK_LINES before the separate score check.

Run from the repository root with the private review export.

~~~powershell
python -m research.model_boost_2026_12_17.continuation.training.review.specific.diagnose
python -m pytest research/model_boost_2026_12_17/continuation/training/review/specific/test_diagnose.py -q
~~~

The script checks the immutable candidate SHA-256, scores monthly blocks with review/joint.json and freezes from November. It never applies the 15 December 2026 fit to earlier games. diagnosis.csv covers misses and diagnosis_all.csv adds all hits. IDs index zero-based BOOK_LINES data rows. Use the side column for two-sided labels. Best fields select the highest calibrated either winner among other settled pairs with calibrated both as tie-breaker and stable input order. Gap is selected minus that alternative. Raw fields provide the same comparison before adjustment. Empty best fields indicate no eligible hitting alternative. diagnosis_summary.csv reports confidence bins, cumulative thresholds, basis, timing and sport. Push games count games with any eligible push.
