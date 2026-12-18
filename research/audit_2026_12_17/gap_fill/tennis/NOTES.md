# Tennis gap fill, 17 December 2026

Run order: `python3 -I capture.py` then `python3 -I normalize.py`. Raw files and `matches.csv`
(181,980 rows, sha256 `eae3b60c…316f7d`) are in `~/sports_private_data/audit_20261217/gap_fill/tennis/`, not in Git.
`rejects.csv` there lists every source row that was left out and why.

## Result

GAPS.csv lists 165 missing scope-years across 15 tennis scopes. 85 now have rows; 80 stay open
([still_open.csv](still_open.csv)). Only 595 rows (19 scope-years of Winston-Salem, Stockholm, Korea Open) carry a real
match date. All other rows carry the tournament start date only (`endpoint` starts with `TOURNEY_DATE`), so the
repository's 21-day delay applies to them.

## Sources

| source_id | What it is | Limits |
|---|---|---|
| `sackmann_atp_fork` | Jeff Sackmann / Tennis Abstract men's files (tour, qualifying and Challenger, Futures/ITF), CC BY-NC-SA 4.0. | Tournament start date only. Ends 8 Jun 2026. |
| `sackmann_wta_fork` | Jeff Sackmann / Tennis Abstract women's files (tour, qualifying, 125 and ITF), CC BY-NC-SA 4.0. | Tournament start date only. Ends 6 May 2026. |
| `tml_atp` | TennisMyLife ATP tour-level files from the owner's repository. | Tournament start date only. No Challenger or ITF. GitHub copy stops Jan 2026. |
| `tdcouk_dagbolade` | Per-tournament tennis-data.co.uk result files copied in a third party's repository. | Tour main draws only, through 2023. Match dates. Names as "Surname F.". |

- The original JeffSackmann/tennis_atp and tennis_wta repositories answered 404 on 17 December 2026 (only his
  Match Charting repository was listed). Unmodified forks were used and labelled `workaround`. The fork head commits
  are authored by Jeff Sackmann ("thru 8 jun 2026", "6 may 2026"), and the same commit id was confirmed as the head
  of a second fork of each (toninieto/tennis_atp, chestnutforty/tennis_wta). The licence is attribution, non-commercial, share-alike: credit
  "Jeff Sackmann / Tennis Abstract" wherever rows are used and do not use them commercially.
- TennisMyLife has no licence file. Its README allows educational, analytical and research use and says commercial
  use needs written permission. The repository owner's earlier note (memory, 12 Dec 2026) is that TML terms bar
  redistribution, so these rows stay in the private folder.
- The tennis-data.co.uk copies hold betting-odds columns. `normalize.py` reads only the result columns
  (date, round, winner, loser, set scores, sets, comment); no odds reach `matches.csv`. The copying repository's MIT
  licence covers its owner's code; no data terms are stated there.
- Sources are kept apart by `source_id`. Where two or three cover one scope-year, all are in `matches.csv`
  (the same match then appears once per source). Count one source per scope-year, not the sum.

## Scope rules used

- `ATP Challenger Tour`: level C, main draw only. Challenger qualifying rounds (Q1-Q3) are left out.
- `ITF M15` / `ITF M25`: level 15 / 25 (2020 on) and, for the 2019 season, level S rows named "M15 …" / "M25 …".
  2011-2018 ITF Futures rows have no prize-tier field and were not mapped. The 2018 rows (31 and 60) are the
  2019-season events that started on 31 December 2018; treat 2018 as not really filled.
- `US Open Men's Qualifying`: level G, tournament "US Open", rounds Q1-Q3. 112 rows each year, which is a full
  128-player qualifying draw.
- `WTA 125`: level C main draw. The source labels Limoges 2019 as level I, so it is not in this scope.
- `WTA Korea Open`: tournament "Seoul". The 2021 rows (24) are the December 2021 edition, which the source labels
  level C (125 level); the same 24 matches are also in `WTA 125`.
- `WTA Limoges (date conflict)`: tournament "Limoges", 2014 on. These are the same matches as the Limoges rows in
  `WTA 125` (except 2019) and carry the tournament start date only. They do not settle the disputed match date.
- `WTA Singapore`: 2025 tour event only. The 2014-2018 WTA Finals in Singapore are a different competition.
- `ATP Almaty`: 2024 only. The 2020-2023 Nur-Sultan/Astana event was not mapped.
- Walkovers are left out (693). Retirements and defaults are kept with endpoint `…_RET`; sets are counted only
  for finished sets. A score that stops early with no retirement mark is kept as `TOURNEY_DATE_INCOMPLETE`
  (670 rows, almost all 2025-26 ITF, where the source seems to have stopped marking retirements).

## Checks

1. Duplicate key (scope, date, home, away, source_id): none in `matches.csv`. Four Challenger source rows that
   repeat a key went to `rejects.csv`.
2. All dates are inside 2011-12-16 to 2026-12-15. 4,861 rows of gap scopes dated before the window were left out.
3. All scores are non-negative whole numbers (sets won).
4. Completeness by row count:
   - Winston-Salem 46-47, Stockholm 26-27, Almaty 27, Korea Open 30-31, Singapore 31, Limoges 28-31 per year:
     complete draws less walkovers (48-, 28- and 32-player draws).
   - Challenger: 147 to 214 tournaments a year, 59 in 2020; looks complete for 2015-2025. 2026 is partial
     (110 tournaments, starts to 1 June).
   - ITF M15: 278 to 378 tournaments a year, 116 in 2020; M25: 108 to 254, 35 in 2020. Look complete for
     2019-2025; no official count was available to compare. 2026 is partial.
   - WTA 125: 2 tournaments in 2012 rising to 51 in 2025; matches the growth of the series. 2026 partial (18).
5. Cross-source check ([crosscheck_summary.csv](crosscheck_summary.csv), [conflicts.csv](conflicts.csv)):
   8 scope-years Sackmann v TML and 15 scope-years Sackmann v tennis-data copies. No result, set-count or date
   disagreement. The 29 rows in `conflicts.csv` are name differences only (for example Klara Koukalova /
   Zakopalova K., Albert Ramos / Ramos-Vinolas A.). Sackmann and TML are probably not independent of each other.
6. Spot checks against results I know, all matched: Stockholm 2013 final Dimitrov d. Ferrer 2-6 6-3 6-4 (20 Oct);
   Stockholm 2023 final Monfils d. Kotov; Winston-Salem finals 2012 Isner d. Berdych 3-6 6-4 7-6(9), 2016
   Carreno Busta d. Bautista Agut, 2021 Ivashka d. Ymer 6-0 6-2; Almaty 2024 final Khachanov d. Diallo;
   Korea Open finals 2017 Ostapenko d. Haddad Maia, 2023 Pegula d. Yuan, 2021 Zhu d. Mladenovic; Singapore 2025
   final Mertens d. Li; Limoges finals 2014, 2019, 2023, 2024; Newport Beach 2019 final Andreescu d. Pegula;
   Phoenix Challenger 2023 final Borges d. Shevchenko; US Open qualifying 2018 Auger-Aliassime d. G. Melzer.

## Things to know

- The tournament start date in Sackmann and TML can be a day after play began: Winston-Salem 2016, 2017, 2018
  and 2021 show a Monday while the tennis-data copies have first-round matches on the Sunday.
- 2011 can not be filled for any scope: only 16-31 December 2011 is in the window.
- UTR PTT Clemson Men: no dataset found. One live-score app repository (elfcrzgr/macsaati-backend) holds a
  single day (25 April 2026) of scores naming this event; it has no licence and its own scripts are written to
  get round the provider's blocks, so it was not used.
- Later 2026 (June to December) is open for Challenger, ITF, WTA 125, Stockholm and Korea Open: no
  GitHub-hosted source found that goes past the Sackmann cut-off.
