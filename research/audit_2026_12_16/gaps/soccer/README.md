# Soccer supplement

The 38 soccer scopes in the parent settlement coverage table with no dated slice, standalone final or undated team box were checked against [RSSSF domestic archives](https://www.rsssf.org/resultsp2020.html) and available structured feeds. [Status by competition](status.csv) records 22,109 rows across 20 scopes and 199 competition-year combinations, spanning 10 January 2012 through 9 November 2025. The other 18 remain open. No competition is certified complete. The OpenFootball JSON collection lacked the targeted leagues. SPI downloads were unavailable and ESPN access was refused. No denied responses were used.

## Source rules

[RSSSF](https://www.rsssf.org/) and the authors credited on the individual season pages supply the results. [Receipts](receipts.csv) identify 264 inspected season documents. Of those, 180 contributed scores. The private score file links each row to its season page and section. Only dated blocks in a selected section were accepted. The parser discards annotated results including marked extra time and shootouts, mismatched team pairs and same-day team conflicts. Plain scores are treated as regulation based on the archive notation. Some cup rounds may be neutral or have incomplete annotations. Verify individual exceptions before using them for formal settlement.

Single-year leagues use the page year. For split-year competitions July through December refer to the previous calendar year unless a date explicitly supplies the year. July and August were omitted on split-year pages ending in 2020 or 2021 because of possible pandemic delays. Uganda's rival 2012/13 league records were omitted. Historical names and league sponsorships change. The competition keys describe the reviewed series, and provider team names remain as printed.

## Reproduction

Run archive.py then build.py with the repository Python environment. The optional capture.py command probes structured alternatives. Every new request goes through ml.source_access.fetch, which checks the target and redirect destinations. Capture bytes stay in ~/sports_private_data/audit_20261216/gaps/soccer and build.py verifies their hashes. The private matches.csv contains seven columns. The standard ml.bulk.derived.features soccer calculation generated 44,218 team rows in SOCCER_TEAM_GAME_FEATURES.csv, two per unique game. Team history uses earlier dates within the same source season and competition. The first listed side is treated as home. No reliable player boxes were extracted from these pages.
