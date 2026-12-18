# Gap fill — soccer domestic leagues (agent `soccer_leagues`), 17 Dec 2026

Scope list and gap years: `scope_gaps.csv` (39 league scopes, 469 scope-years, copied from GAPS.csv).
Result: **257 scope-years have dated rows, 212 remain open** (`still_open.csv`). 132,437 rows in the private
`matches.csv`. Only rows whose calendar year is a gap year for that scope were written.
Nothing was committed. Only GitHub hosts were contacted (`capture.py`).

## How to re-run
    python3 capture.py          # downloads to ~/sports_private_data/audit_20261217/gap_fill/soccer_leagues/raw/
    python3 -I normalize.py     # writes matches.csv (private) and the csv files in this folder
`normalize.py` is deterministic (run twice, identical sha256 of every output). It needs pandas+pyarrow for one
parquet file; `rds_min.py` is a small standard-library reader for the R `.rds` release files.

## Sources (details and hashes in `sources.csv`)
| source_id | what it is | licence | type |
|---|---|---|---|
| schochastics | D. Schoch's own compiled results file, top tiers, to Sep 2025 | ODC-BY 1.0 | original (compiler's own repo, not a league body) |
| wfr_fbref | worldfootballR_data release files scraped from FBref, to Sep 2025 | none stated | workaround |
| of_world / of_europe / of_southamerica / of_json | openfootball public-domain text files | CC0 | original (community data) |
| engsoccerdata | J. Curley's compiled csv files | GPL >= 2 | original (compiler's own repo) |
| fdcouk_mirror | third-party mirror of football-data.co.uk | none stated; upstream asks personal, non-commercial use with credit | workaround |
| open_matchday | daily compilation of ESPN / Soccerway / fixturedownload, 2026/27 files only | non-commercial with attribution (README) | workaround |
| swe_tm | Allsvenskan 2011-2025 taken from Transfermarkt pages | CC BY 4.0 | workaround |
| nwslfan_espn | 2026 NWSL results of a fan site, read from ESPN | none stated | workaround |

Licence points the owner should know: `open_matchday` allows only non-commercial use with attribution;
`fdcouk_mirror` passes on football-data.co.uk's personal/non-commercial terms; `wfr_fbref` and `nwslfan_espn`
state no licence. No README forbids reuse outright. All raw files stay in the private folder.

**Betting odds:** the football-data.co.uk mirror files contain odds columns. `normalize.py` reads only
date, teams and full-time goals from them; no odds value is written anywhere. The unused nwsl-predictions
repository (it holds money-line odds) was looked at and not captured.

## What the score means (`endpoint`)
- `FT_90` 90-minute result. `AET` score after extra time. `AET;PENS_SEPARATE` / `FT_90;PENS_SEPARATE` the
  shoot-out is not in the score (it is quoted in `source_ref`).
- `UNKNOWN_ET`: schochastics rows flagged "P" (shoot-out) — its README says goals include extra time and
  penalties, the rows checked show the after-extra-time score; open_matchday rows for leagues with play-offs
  (Argentina, Liga MX, ISL) and all nwslfan rows, because those files carry no stage or extra-time flag.
- football-data.co.uk gives the 90-minute score for MLS play-off matches, the other sources give the
  after-extra-time score: those 45 pairs are listed in `conflicts.csv` as `SCORE_ENDPOINT_DIFFERS` (not errors).
- `stage` is blank where the source has none (schochastics, football-data, open_matchday, nwslfan, engsoccerdata
  leagues). It is therefore not possible to separate play-off rows from regular-season rows in those sources.

## Dates
Dates are written as each source gives them. schochastics, open_matchday and nwslfan use UTC dates and
football-data.co.uk extra-league files use UK time, so evening matches in the Americas are one day later than the
local date in those sources (about 17,700 matched pairs differ by exactly one day; they agree on teams and score).

## Checks run
1. Duplicate key (scope,date,home,away,source_id): none (22 exact duplicates inside schochastics removed, kept once).
2. All dates inside 2011-12-16..2026-12-15: yes. 3. Scores integer and non-negative: yes. 0 undated rows.
4. Row counts per year: `coverage.csv`, and `coverage_assessment.csv` compares each year with the scope's
   median year. "BELOW_USUAL" there is a row-count flag only. Known from the files:
   - 2025 is partial wherever only schochastics / wfr_fbref cover it (both stop in Sep 2025).
   - 2026 is partial for every scope filled from open_matchday (files start Jul/Aug 2026, or Jan-Feb for
     calendar-year leagues): Belgium (Jan-May from football-data, Aug-Dec from open_matchday), Czech, Egypt,
     K League 1 (Aug-Dec only), Kazakhstan (Jul-Oct only), Liga MX (Jul-Dec only), Saudi, UAE, ISL, Ligue 3.
     Uganda 2026 is Jan-May only. Allsvenskan, Denmark, Argentina, China 2026 and NWSL 2026 look like full seasons.
   - Egypt 2012 and 2013 are small in the source (seasons were abandoned/disrupted); Uganda 2012 starts 25 Sep.
   - 2011 means 16-31 Dec 2011 only (a handful of rounds for the European winter leagues).
5. Spot checks from memory, 42 well-known results across every pre-2026 source (title deciders, cup finals,
   derbies; e.g. Sevilla 2-6 Real Madrid 17 Dec 2011, Auxerre 1-2 Montpellier 20 May 2012, MLS Cups 2012-2019,
   Malmo 0-2 Norrkoping 31 Oct 2015, Ulsan 0-1 Pohang 1 Dec 2013, NWSL finals 2013-2024, ISL finals 2015 and 2021):
   **no mismatch found**. open_matchday, nwslfan_espn and the 2026 parts of football-data / openfootball could
   not be spot-checked from knowledge (the results are too recent) — they are checked only against each other.
6. Cross-source check (`crosscheck_summary.csv`, `conflicts.csv`): rows are paired per scope and year on
   date (+-1 day), teams and score; team spellings are matched automatically (private `team_name_maps.csv`).
   About 118,900 pair comparisons agree. Disagreements (124 lines, nothing removed, no winner picked):
   - 25 `SCORE` lines = 11 distinct matches. On 22 lines a third source agrees with one side (shown in the
     `resolution` column; no row was changed or removed). Two look like awarded result vs on-field score
     (Jonkoping-Ostersund 15 Aug 2016, 1-1 vs 0-3; Hobro-AGF 11 Sep 2015, 2-1 vs 0-3). 3 engsoccerdata MLS
     scores disagree with four other sources each. 3 lines stay unresolved (Zulia-La Guaira 30 Jul 2016,
     Jeonbuk 19 Jul 2017, one Guadalajara-Tijuana 26 Oct 2014 pairing).
   - 51 `HOME_AWAY_SWAPPED`, mostly Chinese Super League 2021-2023 (matches in neutral "bubble" venues) and Egypt.
   - 2 `INTRA_SOURCE_CLUB_TWICE_SAME_DAY` (openfootball Liga MX, 29 Nov 2015: one of two leg dates is wrong).
   "only_in_a / only_in_b" counts in the summary are mostly different coverage (one source has half a season)
   or team names the automatic matcher could not pair; they are not listed as conflicts.

## Things that look wrong in the sources (rows kept out of matches.csv; listed in private `excluded.csv`)
- **schochastics, Mexico:** the name "Tigres UANL" is also used for Pumas UNAM and "Guadalajara" also for Atlas
  (the same name plays two matches on one day ~250 times). 816 rows with either name were not used.
  Liga MX 2012-2017 is fully covered by openfootball instead.
- **schochastics:** 349 rows with an empty team name (Argentina 163, Uganda 88, Venezuela 73, ...) not used.
- **schochastics, India:** I-League and ISL share one label, so it was not used for Indian Super League.
- **schochastics, Bhutan:** rows do not match Bhutan Premier League seasons (short Feb-Jul blocks, youth sides);
  not used, scope left open.
- **openfootball Egypt 2019-20 file:** second half of the season carries 2019 dates (clubs twice on one day,
  header range ends Mar 2020 for 306 matches). Whole file skipped; schochastics covers those years.
- **worldfootballR (FBref):** 31 shoot-out matches not used (the package mis-reads FBref's shoot-out notation
  in at least one checked case), 46 cancelled and 14 awarded matches not used. NWSL final 2016 and one 2024
  semi-final are therefore missing (single-source scope).
- openfootball Uganda 2023-24: 16 abandoned/awarded lines have no score and were skipped.

## Single-source scope-years (no cross-check possible)
Guatemala (all years), UAE 2011-2025, Algeria 2011-2022, Kazakhstan 2012-2022, Uganda 2012-2022 and 2026,
K League 1 2012-2013, Chinese Super League 2012-2013, Czech 2012-2013, Argentina 2012-2014, Venezuela 2011-2013
and 2024 (all schochastics); NWSL 2013-2025 and ISL (wfr_fbref); NWSL 2026 (nwslfan); every open_matchday-only
2026 year; France Ligue 3 2026.

## Scope naming decisions
Renamed competitions are treated as the same scope (Czech First League -> Chance Liga, Argentine Primera
Division -> Liga Profesional, Belgian Pro League = First Division A, K League Classic -> K League 1).
Top-tier files were not used for second-tier scopes (Uzbekistan Pro Liga, Lithuania I Lyga, Prva Liga Republike
Srpske). Play-off and relegation play-off matches that the source files list under the league are included
(Belgium, Netherlands, Sweden, MLS, Liga MX, NWSL); `stage` says so only where the source does.

## Not found on GitHub (see `still_open.csv`)
Argentina Primera C Reserves, China League One, France third tier before 2026/27, Israel U19 Elite Division,
Liga MX Femenil, Lithuania I Lyga, MLS NEXT Pro, Mexico Liga Premier Serie A, Prva Liga Republike Srpske,
Sikkim S-League, Uzbekistan Pro Liga, Bhutan Premier League; and late 2025-2026 for Algeria, Guatemala, Venezuela.
Searches were by repository name/description through the GitHub search API; data sitting inside unrelated
repositories could have been missed.
