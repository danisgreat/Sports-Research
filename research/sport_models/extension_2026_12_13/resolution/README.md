# Calendar coverage and model checks, 14 December 2026

Of the [116 groups previously unresolved](../completion/unresolved.csv), 73 now have at least one dated result and 36 have evidence explaining why there was no matching edition in the calendar year. **Seven remain unresolved**. See the [source and next action for each](open_evidence.csv).

The [current register](coverage.csv) covers 2015–2021. Use `now_dated`, `status_now`, `candidate`, `still_unresolved` and `action_now`. Earlier columns preserve prior assessments. A group is a sport, inherited rank and calendar year. Some ranks contain multiple competitions. A cross-year season can span two groups. No schedule has been certified complete.

| Sport | Previously dated | Added | Dated now | No matching edition | Unresolved |
|---|---:|---:|---:|---:|---:|
| American football | 84 | 21 | 105 | 35 | 0 |
| Australian rules | 76 | 37 | 113 | 22 | 5 |
| Baseball | 118 | 0 | 118 | 22 | 0 |
| Basketball | 130 | 0 | 130 | 10 | 0 |
| Cricket | 115 | 0 | 115 | 25 | 0 |
| Ice hockey | 139 | 0 | 139 | 1 | 0 |
| Rugby league | 106 | 9 | 115 | 23 | 2 |
| Rugby union | 120 | 0 | 120 | 20 | 0 |
| Soccer | 132 | 0 | 132 | 8 | 0 |
| Tennis | 112 | 6 | 118 | 22 | 0 |
| **Total** | **1,132** | **73** | **1,205** | **188** | **7** |

**Coverage depth matters.** Fifty of the 73 gains have five or fewer observations. Youth championships include predecessor age categories and names, with separate lineage fields. [International Rugby League](https://www.internationalrugbyleague.com/competitions/mens-pacific-championship) identifies the 2019 Oceania Cup as the predecessor of the 2023 Pacific Championships. The [edition review](editions.csv) distinguishes format replacements, changes in prize tiers, cancellations, postponements and calendar gaps. A classification applies only to the defined event, such as the men's final tournament.

## Substitutes and open records

The [195 groups without dated results](remaining.csv) include seven requiring further research. Of the other 188, 24 have earlier substitute evidence and 13 have new candidates. **151 still lack a replacement.** For the new candidates, the [archive](https://bet-done.com/en/knowledge/databases) yielded [14,022 period-reconciled results](candidate_evidence.csv) across ten additional leagues. The mapping uses separate available leagues within sport and year ordered by sample count, excluding groups with prior substitutes. Rank 0 identifies candidate data. The mapping covers 3,787 observations. Neither the inherited list nor the replacements have independently verified historical popularity rankings.

- [Geelong grand finals](geelong_undated.csv) have verified totals for 2016–2019. A date cannot be established from the annual result alone. The 2017 report repeats interim scores, so quarter splits were withheld. The curtailed 2021 season still needs dated results.
- [Leeds Rhinos](https://www.therhinos.co.uk/article/20443/match-preview-womens-challenge-cup-final-2024) record Thatto Heath's 22–6 win in 2015. The date needs confirmation. In 2020 the [Women's Challenge Cup stopped after the first round](https://womeninrugbyleague.org.uk/the-story-so-far/2004-onwards/). The second-round draw is insufficient evidence of played matches.

## New observations and corrections

The [source breakdown](dated_evidence.csv) contains 977 observations, including 50 Sydney games in a group already covered. Retain the supplement separately to avoid duplicate counting. The [annual statistics](annual.csv) separate score bases, phases and feeds. Some sources list winners first. The [reviewed fixtures](reviewed.csv) identify manually checked results and links.

- [Sydney Premier Division](https://www.elitetograssroots.net/nsw/2017.htm) supplied 527 records. All [67 club-season checks](sydney_ladders.csv) agree on played, won, lost, drawn, points for and points against. One match on 12 August 2017 was abandoned at 6–23 and officially drawn. Its partial points count in the ladder. It is excluded from finished-game modelling.
- The [original youth rows](excluded_originals.csv) conflicted on winners or scoring arithmetic. [AFL Queensland](https://www.aflq.com.au/queensland-u18-vs-nt-results/) supports Queensland 141–54. The AFL supports [Tasmania by 12](https://www.afl.com.au/news/141209/sa-dominates-opening-of-u18-championships) and [Vic Metro 11.9 (75)](https://www.afl.com.au/news/81145/aflw-results-clean-sweep-for-vics).
- The NSW women's premiership sample has 59 games paired across both club tables and 201 arithmetically consistent player-season records. The [NSWRL](https://www.nswrl.com.au/news/2017/09/24/redfern-women-simply-the-best/) gives 26–16 for the 2017 final. [LeagueUnlimited](https://leagueunlimited.com/club/show/redfern-all-blacks/nswrl-womens-premiership/2017) gives 26–18. Keep underlying player figures separate from corrected team totals. A match page can contain a placeholder for its report.
- [Oceania Cup checks](cup_checks.csv) cover six matches. The [NRL](https://www.nrl.com/draw/internationals/2019/round-1/samoa-v-papua-new-guinea/) feed ends at 18–6. The [scorers](https://leagueunlimited.com/live-update/show/2353/15000/Scorers) and [contemporary account](https://news.pngfacts.com/2019/06/spirited-png-kumuls-fall-short.html) support 24–6. The selected 204 roster entries use the NRL numbers, with scoring corrections in that game. Detailed stats for 170 players and 445 timeline entries from the other five games remain research data. [Officials and coaches](oceania_staff.csv) include a shared gate at Eden Park. Count it once. Attendance at Leichhardt remains disputed. Conditions are observations without forecast issue times.
- [Geelong senior coaching entries](geelong_staff.csv) cover 12 clubs in six seasons. Entries preserve yearbook spellings, joint roles and initials. A handbook fills three missing entries. These are season snapshots. [32 honours and coaching records](australian_honours.csv) include six Mathieson Medal recipients checked against a second published list. Source independence is unconfirmed.

## Historical model checks

The [fixed comparison](simulations.csv) trained through 2020 and evaluated 2,172 games in 2021 across Sydney and ten candidate leagues. Each series used at least 80 training and ten test results. Each match drew 2,000 paired score paths. Win Brier improved against an unweighted prior in 9 of 11 series, total CRPS in 2 of 11 and period CRPS in 4 of 10. Lower scores are better.

The [rolling comparison](recent_checks.csv) uses only earlier calendar dates. It decays observations with a 180-day half-life, estimates attack and points allowed with 12 games of shrinkage and uses a regularised covariance matrix to adjust the joint score distribution. Its comparator uses the same recency weights without team effects. Win Brier improved in 11 of 11 series and total CRPS in 10 of 11. Poland's hockey totals worsened. Across games, win Brier averaged 0.2239 versus 0.2467. The rolling method was developed after inspecting historical outcomes and can use earlier 2021 results. These exploratory comparisons do not establish prospective performance.

The live monitor found zero eligible or settled events. No production model was promoted. The six historical requests remain retrospective. Full schedules, independent ranking, player availability and replacement minutes, pregame forecast archives, staff and injury news timelines, awards, match reports and event or special-format simulations still require evidence across the wider portfolio.

## Reproduction

The code is in `ml/pair_lab/extension/resolution`. With the prepared cache and prior audit, run `python -m ml.pair_lab.extension.resolution.build --write`, followed by `honours`, `clubs`, `cup`, `replay`, `recent` and `verify` under the same package. Outputs are checked for byte equality on repeat. The [manifest](manifest.csv) covers the new code, input tables and data products. The [188 receipts](receipts.csv) cover selected cached evidence. Manual web references are separate. Hashes verify stored bytes, not sporting facts.

Private data lives under `~/sports_private_data/expansion_20261213/resolution`. Use `samples.csv.gz` for dated observations and `candidates.csv.gz` for the separate pool. Model row references use their concatenation in that order. Original archives and earlier assessments are preserved.
