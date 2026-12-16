# Competition inventory and sport corrections

Run `python research/audit_2026_12_16/history/build.py` from the repository root with local bulk tables, the private data directory under the home folder and the sibling audit logs present. This is a research snapshot. It adds no forecasts or outcomes to training.

## What was counted

- `combined_sources.csv` pins the bytes of all 11 combined logs. `reviewed.ini` is the manually reviewed lookup by record ID. Its 714 entries include the five provisional ledger entries P-518 through P-522. P-372 and P-490 are unused. P-638 is the Geelong–Carlton event originally using a colliding P-272. The ledger supplies titles through P-522. Later titles come from combined log headings. The mention column records every combined file referring to the ID, including cross-references.
- `records.csv` has 849 unique record keys. There are 709 populated register or combined log slots, five provisional slots, two unused slots, 56 intake or archive request keys, 43 parallel draft entries from four November indexes, one research game with four paired views and 33 supplied audit requests. Source line means the CSV record number including the header or the Markdown line. Keys can refer to the same event. Counts include abstentions, cancelled matches, repeated views and superseded entries.
- `competition_gaps.csv` groups those references into 173 scopes over ten sports. Of these, 168 appear in the populated register or combined log slots. ILT20 and Latvia Premjerliga appear in other intake records. China NBL, WTA Limoges and BBL add three scopes from the incoming audit. The Limoges request has an unresolved date. ODI is catalogued as India–Sri Lanka men's ODI without resolving the conflicting market participant.
- Scopes separate some phases, qualifiers and named tournaments, while grouping other editions by league, tour, sex or format. The source titles and references preserve the finer detail where supplied. Scope names are historical classifications, including tentative provider labels such as P-070. They are unsuitable as automatic fixture joins.

## Coverage boundaries

The target runs from 16 December 2011 through 15 December 2026 AEDT, including two partial calendar years. The baseline counts distinct date and event ID pairs from bulk_history v30.1 GAMES and MATCHES files, plus private AFL team game rows deduplicated on that pair. The private basketball column includes basketball/tables/GAMES and missing_comps Greek games. Annual evidence also includes the private 2015–2021 COMPETITION_YEAR_TRENDS table when it reports positive dated fixtures. No cross-provider totals are added. For the 173 scopes, 55 have some date evidence in these tables, 118 have none and none have date evidence for every calendar slice. This is a baseline before additional acquisitions. Other private sources, bulk_stats and later backfill outputs are outside this count. Seasons before a competition existed, off-seasons, missing dates and differently named feeds all require separate checks.

The derived column counts strictly dated rows from bulk_history/derived/v30.1 game, match and innings tables, excluding season aggregates and TEAM_GAME_FEATURES. It can omit valid rows that lack a date. Date-only source labels lack exact availability times. Neither these counts nor the post-cutoff audit requests establish eligibility at the forecast cutoff. They provide no assurance of fixture completeness, final scores or field accuracy.

The portable sport model group check uses dictionary keys in training_releases/models_2026_12_14/sport, folding tennis surface and set subdivisions. There are 47 direct scope matches, two additional private AFL state groups and 18 separately indicated related groups. A related group is a research lead. A release key alone says nothing about market endpoints, roster coverage or predictive skill.

## Historical training view

`sport_review.csv` records 35 sport corrections against card_training/2026-12-01-1/ROWS.csv, including 27 conflicting labels and eight unclassified cards. `reviewed_training_rows.csv` applies the corrections to a separate copy. The comparison checked all 3,280 rows and found 133 changed sport values and no other changes. Admission, chronology, outcomes, missing probabilities and frozen training receipts stay intact. Existing model releases have not been refitted from this view.
