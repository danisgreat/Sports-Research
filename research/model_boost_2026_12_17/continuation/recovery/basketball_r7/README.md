# Finnish second division and U20 hockey recovery

The privately rebuilt matches.csv has 1,046 rows. SHA-256 is `422478185495086a0e921daa8aca97c6fec1a2dbbb8406cffb880b1dea7f70f2`. This is an alternate-source reconstruction, not the original 1,052-row federation-based file. Six regular-season basketball games remain missing. There are no records outside 16 December 2011 to 15 December 2026 AEDT.

## Basketball

The original federation REST endpoint failed the repository's source-access check with BLOCKED_FOR_AI. No access override was used. The [Eurobasket Finland schedule](https://www.eurobasket.com/Finland/games-schedule.aspx?SectionID=70&League=2&Season=2018-2019&LName=Finland) gave 1,034 dated results from eight seasons through December 2019. Its site warns against copying, redistribution and exploitation. Keep captures and normalized records private. Obtain appropriate rights before sharing, deployment or commercial use. A successful technical access check does not confer a license.

The schedule mixes A and B and sometimes drops or misplaces group labels. Each year's A club list was checked against the regular-season groups and pair frequencies. Both sides must be A clubs. Names follow Eurobasket and may differ from federation spellings. Dates follow the source's local calendar. Scores are finals including overtime. An absent OT marker does not guarantee regulation. The March 17, 2016 HBA–FoKoPo game is classified as regular season despite the heading because it supplies the fourth regular meeting, precedes the last regular matchday and is outside the two semifinal series. The [Torpan Pojat club report](https://www.topo.fi/news/topo-palasi-voittojen-tielle-juuso/) supplies one additional result, explicitly identifying JBA as visitors on the Saturday before Sunday 19 November 2017. Its manually reviewed annotation is private.

| Calendar year | Recovered | Original count |
|---|---:|---:|
|2012|56|56|
|2013|119|121|
|2014|134|135|
|2015|139|140|
|2016|131|131|
|2017|151|152|
|2018|152|153|
|2019|153|153|

The six missing pairings are FoKoPo–Järvenpää, Helsinki Seagulls–Kerava ET and Helsinki Seagulls–Pyrintö II in 2013–14, FoKoPo–UU-Korihait in 2014–15, Espoo United–Järvenpää in 2016–17 and FoKoPo–Oulun NMKY in 2017–18. No dates or scores were inferred from aggregates. Matching row counts in other years cannot prove fixture-level agreement.

## Hockey

The script verifies all 14 private UrheiluSuomi page receipts and reruns the original parser and both U20 reconciliation checks against the supplied round-six evidence. All 11 December 2011 rows reproduced exactly. All 37 playoff comparisons agreed. Only five of 14 complete team records agreed with the published regular-season totals. Three mutual Sport–SaiPa games are missing across the full season. This does not establish which individual results were wrong. The original archived corroboration references are preserved, without a fresh archive fetch.

## Rebuild

From the worktree root run `python -m research.model_boost_2026_12_17.continuation.recovery.basketball_r7.recover`. The private inputs live under `~/sports_private_data/claude_20261218/` in recovery/basketball_r7, gap_fill_data/ice_hockey_r6 and round8/basketball_r7. The latter contains club.csv, the season HTML files and receipts.jsonl. The optional `--fetch` checks missing schedule files through ml.source_access, including redirect destinations. Rebuilding locally uses the verified cache by default. Only the script and this report belong in version control.
