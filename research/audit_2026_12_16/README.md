# 16 December 2026 research audit

[Online source backfill and retraining](source_refresh/README.md)

[Updated fixture recovery and joint validation](improve/README.md) · [432 decisions](improve/resolved.csv) · [Selected pairs](improve/top_two.csv)

[Actual-line replay and market comparisons](actual/README.md) · [Every replayed pair](actual/top_two_unique.csv)

[Latest 68-competition review and retraining](gaps/README.md) · [Validation](gaps/validation.csv)

[Updated settlement and expanded coverage](settlement/README.md) · [All references](settlement/records.csv) · [Combined competition gaps](settlement/coverage.csv)

[Game register](logs/README.md) · [Past log inventory](history/README.md) · [Competition coverage](coverage.csv) · [Provider totals](source_coverage.csv) · [Seasons](supplement.csv) · [Request replay](routing.csv) · [Lineup evidence](lineups.csv)

The 15-year window starts on 16 December 2011 and ends before 16 December 2026 at midnight AEDT. The exclusive upper bound is 2026-12-15T13:00:00Z. Records use provider calendar dates where no event timestamp exists. These cannot establish the exact instant a game finished or a fact became known. KBL games on the closing date require a recorded end before 22:00 Korea time. Japanese rows on that date without end times are excluded. No archive forecast, later observation or lineup is added to a historical fit. Older releases stay unchanged.

## Results

The register retains 33 distinct requests across five unique archive versions. All 12 original games have official final results. The two unresolved requests in the additional 21 are the November tennis date conflict and the India vs Sri Lanka line naming Strikers. In total 128 of 136 primary sporting sides were resolved. This includes both sides of the same line. It is not a hit rate. The later archive has 11 diagnostic selections, with five both correct. None qualifies as prospective evidence. Keep this register separate from the canonical P sequence.

The [replay](replay.py) executes the current research route with a fixed test clock to check parsing and model availability only. It preserves the original text separately and records two spelling corrections supported by the archive. There are 17 fitted requests, 12 using competition frequencies and two using sport frequencies. The 12 formerly uncovered requests include both J1 games with three markets each. No forecast was retroactively issued. [Model usage](../../MODEL_QUICKSTART.md) describes the fallback and limits.

The [historical audit](history/README.md) identified 173 competition scopes. The supplement matches 33. The selected inputs have some calendar evidence for 66 scopes, including eight with evidence in each of the 16 calendar slices. Some years predate a league or fall in the off-season. Missing evidence for 107 scopes warrants further source work. Presence in a year establishes neither complete schedules nor full player coverage. The year and source counts are separate from fitted-group counts. The 2011 and 2026 slices are partial. TennisMyLife dates describe tournaments. Provider schedules may overlap across sources. Do not sum rows into a unique-game claim.

## Lineups and timing

[Official records](lineups.csv) distinguish published projections, actual starters retrieved later and unavailable sources. The eight NHL previews carry publication and modification times before scheduled play. Their lists use away then home order. Playing rosters identify actual starters in bold. The two J1 XIs and KBL starting fives use home then away order. [Archive reports](reported_lineups.csv) retain reported goalie and toss information separately. The archive summaries alone cannot reproduce the two full cricket XIs. Source-access refusals and pages without player data leave other fields open. The separate retrospective store is excluded from training. A historical list does not show that the original analyst used it. The competition fallback has no player adjustment.

## Reproduction and boundaries

Use the repository root. The private data folder is ~/sports_private_data/audit_20261216. Raw receipts, full tables and player data stay outside the repository. Sources include official J.League, B.LEAGUE and KBL records, openfootball, Cricsheet, TennisMyLife, NocturneBear, MoneyPuck, nflverse and Retrosheet. The Retrosheet data used here was obtained free of charge from and is copyrighted by Retrosheet. See [historical source acknowledgments](../sport_models/data_audit_2021/HISTORICAL_BACKFILL_2015_2021.md).

- Run python -m ml.bulk.audit_capture for base sources. The functions deep and one_schedule capture the two Japanese basketball schedules. The iterators cards and details provide URLs for the checked parallel downloader. Failed requests remain missing. The private cards.log and details.log record attempts. No access controls are bypassed.
- Run python -m ml.bulk.audit_early and python -m ml.bulk.audit_extra for earlier history. These require previously held private archives. The season extension in early/nhl_extension duplicates the NHL team index for joins. Count it once.
- Run python -m ml.bulk.audit_refresh to stage local tables, reconcile, replay and install the checked snapshot with the previous copy retained. The basketball and soccer exports use v30.1 columns plus hashes and observed J1 corners. The feature generator uses the repository default home convention where neutral status is unknown. Player boxes and lineups are postgame observations. The report does not certify all identities across seasons.
- Run python -m ml.bulk.audit_check for offline verification. It checks file hashes, date ranges, MLB and NBA scoring sums, paired team rows and earlier-date game counts. Run python -m research.audit_2026_12_16.lineups for a separate retrospective lineup pass. Only explicitly reviewed inputs should enter future pregame features.
- For future evaluation, freeze each probability before play, including the endpoint, matched competitors, sources, lineup status and timestamp. Grade all requests and compare calibration and joint scores on subsequent games. Bookmaker prices are optional for a likelihood ranking. Retain timestamped offers separately for a market comparison or return calculation.



