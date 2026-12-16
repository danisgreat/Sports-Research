# Source backfill through 15 December 2026 AEDT

The refresh admitted 25,977 source score records or completed Test innings across seven competitions. After reconciliation with the previous snapshot, 28,201 lane observations were added. Some soccer fixtures supply several targets. Five score lanes were refitted at 13 cut dates, and 27,531 added lane observations entered the final fits. Availability is conservative. Date-only final scores and concluded Test matches enter history on the day after completion. The source refresh requires no prices.

| Source coverage | Records | Available detail |
|---|---:|---|
| KBO | 10,541 | Final scores, 2012–2026. Workbook also has first-five innings for newer games |
| WNBA | 3,558 | Complete quarter scores and final scores, 2012–2026 |
| Belgian Pro League | 3,995 | Final scores, 3,990 half-time scores and 2,685 corner records |
| Chinese Super League | 3,528 | Final scores, 2012–2026 |
| Danish Superliga | 3,054 | Final scores, 2012–2026 |
| France Ligue 3 | 117 | Available 2026 results from the inaugural season |
| Men's Test cricket | 1,184 | Completed first batting innings with five-over scores |

[Capture receipts](sources.csv) · [Source checks](review_notes.csv) · [Normalized coverage](normalized.csv) · [Fit admissions](admission.csv) · [Coefficients](coefficients/) · [All competition gaps](coverage_inventory.csv)

KBO's workbook and JSON archive agreed on all 4,320 overlapping regular-season results. These are parallel captures of the league's scores. The earlier CSV and an independent results page agree on the targeted 2012 opening-day scores. The KBO archive resolved 47 of 49 reviewed register identities. The other two were documented postponements or cancellations. [KBO fixture keys](kbo_fixture_links.csv)

The WNBA schedules reconcile quarter sums to the final score, including overtime. The direct ESPN scoreboard verified all 11 sampled games. Across the Timeline separately confirmed the finals on all five sampled games for which the comparison was performed. The June 2023 Las Vegas–New York result was corrected in the new fit to the league's 98–81 score. The original snapshot is preserved. The Belgian, Chinese and Danish date-and-team checks returned 29, 240 and 102 comparable matches with one Chinese score disagreement. The reported 3–2 final was confirmed and admitted. [Score corrections](score_corrections.csv) The Ligue 3 league results were admitted as a partial season. [WNBA checks](wnba_corroboration.csv)

## Retrained results

| Actual-line test | Previous | Source refresh |
|---|---:|---:|
| Both picks won on 684 matched binary cards | 242 (35.4%) | 245 (35.8%) |
| Both picks won from November onward | 37/127 | 37/127 |
| Joint Brier on 689 matched settled cards | 0.22317 | 0.22226 |

The new paths independently verified 22 archived lines. Five formerly unreplayable cards supplied two grades each. Both picks won on three of those five. Across all 697 cards, 248 of 689 binary pairs achieved two wins. The eight gains and five losses on the original matched sample give a two-sided paired exact p-value of 0.581. This historical comparison leaves the choice of default model unchanged. [Matched comparison](comparison.csv) · [Newly replayable pairs](new_pairs.csv) · [Game register](register_status.csv) · [Selected pairs](top_two.csv)

On rolling 2026 score tests, the fitted Ligue 3 margin RMSE was 1.36 goals against 1.50 for the earlier competition average over the 63 games with enough prior training. WNBA margin and total errors remained close to the previous model on 345 common games. KBO comparisons directly against the older fitted model are based on 13 overlapping ready games. The larger KBO test uses an earlier league average as the reference. [Score validation](score_validation.csv)

Quarter and half-time outcomes use the observed distributions and their relationship to the pregame full-score projection. Test estimates use a pregame matchup-weighted format prior on each team's first innings. French, Danish and Chinese half-time outcomes use a conditional score distribution when no league half-time record is available. Historical rotations remain as in the previous audit. Current player availability and confirmed lineups still require separate sources. New KBO first-five records are retained for further validation. They do not enter the current selector.

## Reproduce

Install the repository research requirements and the [two acquisition dependencies](requirements.txt). The source scripts retain downloaded files and normalized observations in ~/sports_private_data/audit_20261216/source_refresh. The Git release includes source hashes, validation outputs and model coefficients. The previous private score snapshot and player histories are needed for training and scoring.

~~~powershell
$prefix = 'research.audit_2026_12_16.source_refresh'
foreach ($step in 'capture','normalize','retrain','validate','validate_scores','inventory') {
    python -m "$prefix.$step"
    if ($LASTEXITCODE -ne 0) { throw $step }
}
python -m pytest research/audit_2026_12_16/source_refresh research/audit_2026_12_16/improve -q
~~~

Use the existing prospective journal with the optional model selection.

~~~powershell
python -m research.audit_2026_12_16.improve.journal freeze card.json --model source-refresh
~~~
