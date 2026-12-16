# Actual-line replay after fixture recovery

[Competition calibration and joint forecast follow-up](competition_fit/README.md)

**Decision** — Keep the previous joint model available. The retrained research model improves coverage but does not beat its predecessor on the same logged lines. No deployed model, original forecast or original grade was overwritten.

[All 432 decisions](resolved.csv) · [Selected pairs](top_two.csv) · [Comparisons](paired.csv) · [By sport and method](summary.csv) · [Prices after selection](market.csv) · [Model fits](fits.csv)

## How often both picks won

| Historical test | Both won | Rate |
|---|---:|---:|
| Calibrated joint choice with two binary grades | 242/684 | 35.4% |
| Individual ranking on those same cards | 232/684 | 33.9% |
| Raw joint choice | 242/684 | 35.4% |
| November onward, withheld from joint calibration | 37/127 | 29.1% |
| Individual ranking on that later sample | 35/127 | 27.6% |
| Previous joint model on the original lines | 102/281 | 36.3% |
| Retrained raw joint model on the original lines | 99/281 | 35.2% |
| Retrained calibrated joint model on the original lines | 98/281 | 34.9% |

The calibrated rule gained 41 both-wins and lost 31 versus individual ranking on the matched sample. Its two-sided paired exact p-value was 0.289. Repeated teams, related fixtures and previous exposure to the archive limit inference. This is historical research. No newly issued prospective outcome is counted.

Among 692 unique replay cards, 242 had two wins, 303 split, 139 lost twice, five had a push, two were void and one had an unattainable grade. With pushes counted as missed both-wins, 242/689 settled pairs hit (35.1%). Mean predicted probability was 39.7%, down from 42.9% before correction. The Brier score fell from 0.2262 to 0.2232. The correction changed four binary results, with two gains and two losses. Individual ranking had one additional binary card and went 233/685 on its own sample. The supplied ZIP subset returned 7/31, OneChat returned 17/44 and historical register cards returned 218/609.

## What was recovered

Of the original 432 entries, 163 have an observation ID, 260 have schedule evidence only and nine are administrative entries without a forecast. Schedule evidence includes a small number of disputed times or live entries held from replay. A dated schedule supplies identity only. See [early evidence](early/README.md), [supplementary identities](early/more_status.csv), [late evidence](late/joins.csv), [original listed order](late/forecast_order.csv) and [corrections](revisions.csv). The later register settlement explicitly corrects P-634 to MLB 849817 on October 18. Its old features were discarded. P-228 is totals only because home order conflicts. The P-445 chase did not activate the first-innings contracts.

382 rows supplied pairs directly. Three further references, P-703, P-705 and P-709, link to richer OneChat records. Of the 385 covered, 133/381 binary pairs hit. The remaining 47 comprise 18 with only one measure, 14 without a compatible contract, nine administrative entries, five timing holds and one no-action case. Every row retains its direct parsing status and a canonical card reference. The full replay prioritises OneChat for duplicate register references. The previous [source inventory](../actual/index.csv) remains the authority for ZIP identity holds, repeated archives and post-start exclusions.

Independent result checks covered 1,566 lines. The only disagreement was P-040 R00191, an archived void that would be a loss on the score alone. The void stands. [Check file](check.csv). Other grades come from the supplied records. Game-level coverage does not imply every individual contract has an independent result.

## Models and limits

The research window starts 16 December 2011 where data exist. The 15 December 2026 AEDT cutoff uses the existing conservative date rule. Only rows whose availability day falls by the cutoff enter training. The last played date is December 14. The score fits use 13 lanes, 12 month starts and a final cutoff fit. The final training counts sum to 443,104 lane observations with some fixtures represented across targets. Coverage varies by source. Training files are under ~/sports_private_data/audit_20261216/improved.

Pre-event team states and historical score paths feed regularised score regressions. The player features summarise earlier rotations, continuity and scoring concentration in KBL, NBL, NBA, WNBA and J1. They are proxies. Confirmed game-day lineups and projected injury statuses are absent. [Player coverage](players/coverage.csv). Tennis uses tournament-week anchors with delayed results. Cricket uses the named batting team's first-innings scenario. Hundred and ODI estimates use [format-specific earlier innings](format_counts.csv). The full-time soccer lane estimates first-half goals conditional on full-time goals from earlier soccer matches. Donor competitions can differ materially from target leagues. Of the 692 cards, 466 used fitted team projections and 226 relied on league, format or sport distributions. Binary performance was 161/463 fitted and 81/221 on priors.

The selector evaluates different measures from the same empirical score paths. It estimates the probability of both wins directly. The regularised logistic adjustment weights each earlier card equally across its settled candidate pairs. A further intercept corrects overconfidence using earlier selected pairs. Months before November use previous results with assumed availability delays of three days or 21 days for tennis. From November onward the adjustment is frozen using 561 earlier historical cards. The underlying score models still roll forward. Grade availability is estimated from game dates because contemporaneous receipt timestamps are incomplete. The archive often supplies a subset of markets selected by earlier analysts. Line availability and recorded ranks can reflect their choices. No bookmaker prices enter the new scores or selection. Forecast generation precedes the grade and price joins.

The only timestamped bookmaker comparisons were four NHL singles. Model and bookmaker favourites each won one. No complete pair had timestamped prices for both markets. On ten untimed two-market comparisons, the model went 4/10 and bookmaker favourites 5/10. This cannot establish a profitable advantage.

## Reproduction

Run from repository root with the existing private observations, design arrays, player sources and reviewed identity lists installed.

~~~powershell
$prefix = 'research.audit_2026_12_16.improve'
foreach ($step in 'train','intake','joint','check','compare','report') {
    python -m "$prefix.$step"
    if ($LASTEXITCODE -ne 0) { throw $step }
}
python -m pytest research/audit_2026_12_16/improve -q
~~~

[Journal](journal.py) provides freeze, grade and verify commands for separate prospective research. Freeze takes a JSON object containing card, lane, group, a, b, date, start with timezone offset, and lines. Each line is an array of label, measure, side, signed numeric threshold and description. For tennis MATCH, OVER 0.5 means the first listed player wins. Store each returned head separately. Grade requires the forecast hash, a final timestamp, a source URL and ordered label, side and grade records. The supplied schedule and external result still need independent verification. The local hash chain alone cannot prove first play, independently timestamp issuance or detect a removed tail without a saved head.

The [coefficient snapshot](coefficients/) includes all 169 score fits and the joint correction. Run the archived selection checks with the supplied candidates. Full score regeneration and new forecasts also require the private history and player tables. Original conversation ZIPs are retained locally.
