# soccer_cups_intl gap fill — notes (17 Dec 2026)

Scopes: soccer cups, continental and international competitions from GAPS.csv (27 scopes, 365 scope-years).
Result: 16,515 rows in `matches.csv`; 93 scope-years now have dated rows; 272 are still open (see `still_open.csv`).
Nothing was committed. All data came from github.com / raw.githubusercontent.com / GitHub release assets.

Files
- `capture.py` downloads 55 raw files (commit-pinned) into `~/sports_private_data/audit_20261217/gap_fill/soccer_cups_intl/raw/` and writes `sources.csv`.
- `normalize.py` (`python3 -I`, needs pandas, pyarrow, pyreadr) writes `matches.csv`, `undated.csv` (header only) and
  `normalize_log.txt` in the private folder, and `coverage.csv`, `conflicts.csv`, `still_open.csv` here. Two runs gave an identical `matches.csv` (sha256 4f0f434f…f812eb).

## Sources

| source_id | what it is | licence | type | used for |
|---|---|---|---|---|
| openfootball_south_america / _england / _italy / _europe / _world | openfootball football.txt files (community-maintained open data) | CC0-1.0 | original | Copa Libertadores 2012-2019; EFL Cup 2018-19..2024-25; Coppa Italia 2020-21..2024-25; Czech, Danish, Israeli cup 2024-25 |
| schochastics_football_data | David Schoch's `games.parquet` (club results, worldclubratings.com) | ODC-BY-1.0 (attribution required) | original | AFC Champions League, AFC Cup, Copa Libertadores, UEFA Europa League + its qualifying, Conference League qualifying, FIFA Intercontinental Cup |
| worldfootballr_fbref | JaseZiv/worldfootballR_data release `match_results_cups` (.rds), a third-party scrape of fbref.com; project is archived | NONE_STATED | workaround | UEFA Europa League 2012-2019, Copa Libertadores 2014-2019, Coppa Italia 2014-2024, EFL Cup 2014-2025 |
| engsoccerdata | James Curley's engsoccerdata `leaguecup.csv` | GPL (>= 2) | original | EFL Cup Jan 2012 – Feb 2019 |
| openfootball_champions_league | openfootball UEFA files | CC0-1.0 | original | reference only (no rows): test of the qualifying/proper split |
| martj42_international_results | international results | CC0-1.0 | original | evidence only (no rows): ASEAN Cup and Nations League "not held" years |

No raw file contains odds, prices, spreads or salaries. fbref xG, attendance, venue and referee columns are not carried over.
The release asset `uefa_europa_conference_league_match_results.rds` is captured but unused (older copy of `uefa_conference_league`).

## What the score and endpoint mean

`home_score`/`away_score` is always the final score **without** any penalty shoot-out. `endpoint`:
- `FT_90` 90 minutes; `AET` after extra time; `...+PENS_SEPARATE` a shoot-out followed and is not in the score.
- openfootball states 90-minute, extra-time and shoot-out scores separately; the 90-minute score and the shoot-out are kept in `source_ref` (`ft90=…`, `pens=…`).
- `UNKNOWN_ET` (engsoccerdata; schochastics rows dated 2023 or later): the source does not say whether extra time is included.
  engsoccerdata's `aet`/`pens` columns are empty for the whole window. schochastics has no E/P flag on any row from 2023 on
  (example: Pachuca 0-0 Al Ahly, 14 Dec 2024, decided on penalties, is flagged as a plain result).
- `UNKNOWN_ET+PENS_SEPARATE` (fbref; schochastics flag `P`): shoot-out happened; whether extra time was played is not reliable
  (fbref writes "won on penalty kicks following extra time" even for the EFL Cup rounds that go straight to penalties).
- `…+SUSPECT_2ND_LEG_SCORE` (19 fbref rows): second leg of a two-legged tie decided on penalties. 23 of the 26 score
  differences found in the cross-checks involve these rows (e.g. Chelsea v Tottenham 24 Jan 2019: fbref file 2-2,
  openfootball and engsoccerdata 2-1). Rows are labelled, not corrected. One more fbref row shows the same pattern
  without the penalty note and is therefore not labelled: Cruzeiro v São Paulo 13 May 2015 (fbref 1-1, others 1-0).
- `AWARDED` (16 rows): result awarded by the organiser, as the source states.

Team names are as each source gives them; only openfootball's trailing country code `(XXX)` and fbref's two/three-letter
country prefix/suffix are moved out of the name (kept as `cc=` in `source_ref` for openfootball). `neutral` is blank
everywhere (no source states it). `season` is blank for schochastics (the file has no season column).

## Scope decisions the coordinator should confirm

1. **AFC scopes.** schochastics label `AFC CL` (AFC Champions League, renamed "Elite" in 2024-25) is mapped to
   `Soccer/AFC Champions League Elite`; label `AFC Pokal` (AFC Cup to 2023-24, "AFC Champions League Two" from 2024-25) is
   mapped to `Soccer/AFC Champions League Two`. If the repository treats the pre-2024 competitions as different scopes,
   drop rows dated before Aug 2024. These rows have no stage column and include the qualifying play-offs.
2. **UEFA qualifying vs proper (inferred stage).** schochastics mixes qualifying and proper under `UEFA EL` / `UEFA CONF L`
   with no stage. A row is labelled `QUAL` when its date is on/after 15 June and before that year's first group-stage /
   league-phase matchday in the fbref file, and it is not an fbref proper-stage match (this keeps the 15 August-2020
   knock-out games of 2019-20 as proper). Nothing about score, date or teams is inferred — only the stage.
   Test on 2024, where openfootball publishes separate qualifying files: Europa League 80 of 80 matched, 0 score
   differences; Conference League 255 of 256 matched, 0 score differences (the missing one is an awarded 0-3).
3. **Copa Libertadores** rows include the preliminary stages (openfootball "Round 1/2/3"; fbref "First stage/Second stage"
   only partly — fbref lacks them for 2017-2019). Use `stage` to filter if qualifying is a separate scope.
4. **FIFA Intercontinental Cup**: only the 2024 edition (5 matches) and the first 2025 match are mapped. The
   2011-2023 annual FIFA Club World Cup (same raw label `Fifa Club`) was treated as a different competition and left out.
5. **Dates in schochastics are European calendar dates.** For Copa Libertadores, 929 of 1,157 rows are one day later
   than openfootball (evening kick-offs in the Americas); 6 fbref pairs differ by two days. AFC and UEFA rows are not
   affected in the cross-check (1 of 1,640 Europa League rows differs by a day). Every pair is listed in `conflicts.csv`.

## Checks run

1. Duplicate `(scope,date,home,away,source_id)`: 0 in `matches.csv`. Four exact duplicate source rows (AFC CL, 15 Sep 2025) were dropped and logged.
2. All dates inside 2011-12-16..2026-12-15 (first 2012-01-10, last 2025-09-18).
3. Scores numeric and non-negative; no blank team. 20 schochastics rows with a missing team name were dropped and logged
   (8 in gap years: 6 AFC Cup 2013, 2 Europa League qualifying 2012).
4. Parser: every openfootball score line parsed (0 unparsed); 8 fixture lines without a score skipped.
5. Cross-source comparison (date, teams, score) wherever two sources overlap — summary:

| scope | pair | rows | paired | score differences | notes |
|---|---|---|---|---|---|
| Copa Libertadores | openfootball vs schochastics (2012-2019) | 1157 / 1157 | 1157 | 0 | 929 date differences of 1 day |
| Copa Libertadores | openfootball vs fbref (2014-2019) | 881 / 791 | 791 | 10 | 9 labelled fbref second-leg shoot-out rows + Cruzeiro v São Paulo 2015; 90 preliminary-stage rows absent from fbref |
| Copa Libertadores | schochastics vs fbref | 881 / 791 | 790 | 9 | same rows as above |
| UEFA Europa League | schochastics vs fbref (2012-2019) | 1640 / 1640 | 1640 | 3 | all 3 are fbref second-leg shoot-out rows |
| EFL Cup | engsoccerdata vs openfootball (2018-19) | 93 / 93 | 93 | 0 | |
| EFL Cup | engsoccerdata vs fbref (2014-2019) | 465 / 465 | 465 | 2 | fbref second-leg shoot-out rows |
| EFL Cup | openfootball vs fbref (2018-2025) | 643 / 644 | 643 | 1 | plus Leyton Orient v Tottenham 22 Sep 2020 awarded 0-3 only in fbref; 2021 final home/away reversed |
| Coppa Italia | openfootball vs fbref (2020-2024) | 250 / 250 | 250 | 1 | Reggiana v Monopoli 30 Sep 2020: openfootball 0-3 awarded, fbref 2-2 and penalties; one tie with home/away reversed |

   No winner was picked. Where a third source exists it is named in `settled_by` (Chelsea v Tottenham 2019 only).
6. Spot checks from memory, all matched: openfootball 15 (e.g. Corinthians 2-0 Boca 4 Jul 2012; River 3-1 Boca a.e.t.
   9 Dec 2018; Chelsea 0-1 Liverpool a.e.t. 25 Feb 2024; Milan 0-1 Bologna 14 May 2025), schochastics 20 (e.g. Atlético
   3-0 Athletic 9 May 2012; Ulsan 3-0 Al Ahli 10 Nov 2012; Burnley 3-1 Aberdeen a.e.t. 2 Aug 2018; Tottenham 3-0 Paços
   26 Aug 2021; Real Madrid 3-0 Pachuca 18 Dec 2024), fbref 9 (e.g. Liverpool 1-3 Sevilla 18 May 2016; Juventus 2-1 Lazio
   a.e.t. 20 May 2015), engsoccerdata 5 (League Cup finals 2012, 2013, 2014, 2016, 2017). No mismatch found.

## Completeness by scope (calendar years)

- **Copa Libertadores 2012-2019**: complete. 138 matches a year 2012-2016, 156 / 156 / 155 for 2017-2019, equal to the
  openfootball file headers and to schochastics. fbref: complete 2014-2016, lacks preliminary stages 2017-2019, nothing before 2014.
- **UEFA Europa League 2012-2019**: complete, 205 matches in each calendar year in both sources.
- **UEFA Europa League Qualifying 2012-2023**: looks complete (274, 274, 278, 270, 263, 268, 314, 314, 157, 36, 34, 34;
  2012 has 272 after two rows without a team name were dropped). Single source; stage inferred as described.
- **UEFA Conference League Qualifying 2021-2023**: looks complete (282, 274, 276). Single source; stage inferred.
- **AFC Champions League (Elite) 2012-2025**: 105-145 rows a year (113 in 2020); 2025 is partial (to 18 Sep 2025, 60 rows).
  Single source, not cross-checked, includes qualifying play-offs.
- **AFC Cup / Champions League Two 2012-2025**: 109-143 rows in normal years; 2020-2022 are short (50, 47, 67 — reduced or
  cancelled editions, not verified against a second source); 2013 is missing 6 rows without team names; 2025 partial.
- **EFL Cup 2012-2025**: complete 2012-2024 (90-93 played matches per season, each season held by at least one source, three
  sources for 2018-19). 2025 is partial: January-March 2025 only (semi-finals and final); nothing for 2025-26.
- **Coppa Italia 2014-2025**: 2014 partial (August-December only; the spring 2014 rounds are missing); 2015-2024
  complete in fbref (79 matches a season to 2020-21, 45 after); 2025 partial (January-May 2025 only, from openfootball).
- **Czech MOL Cup, Denmark DBU Pokalen, Israel State Cup 2024 and 2025**: 2024-25 season only, and partial — the finals are
  not in the files (fixture lines without scores); Israel starts at "Round 8" (30 matches). Nothing for 2025-26.
- **FIFA Intercontinental Cup**: 2024 complete (5 matches); 2025 partial (1 match, 14 Sep 2025).

## Not filled (272 scope-years) — reasons in `still_open.csv`

- No GitHub-hosted source found (129): Armenian Cup, Australia Cup, China FA Cup, Slovakia Slovnaft Cup, Cambodia KCC
  Pre-Season Cup, Men's club friendly, UEFA Women's Champions League Qualifying (the fbref-derived women's file has only
  the main rounds), and the played years of Leagues Cup, Coupang Play Series, Bolivia Copa de la División Profesional and
  UEFA Women's Europa Cup. Searched: repository search and code search on GitHub, the openfootball repositories,
  schochastics, worldfootballR_data's catalogue of 60 fbref competitions, engsoccerdata. One candidate
  (v-eatpizzanot/soccer-dataset, API-Football derived, lists DBU Pokalen etc.) keeps its full data on Hugging Face, which
  this container cannot reach, and it also carries odds; dcaribou/transfermarkt-datasets (CC0) keeps its data on
  Cloudflare R2, also unreachable. Both could close several of these gaps from a network that can reach them.
- Competition not held in that year (71 + 12 uncertain): ASEAN Cup odd years and 2020, UEFA Nations League before 2018,
  Conference League qualifying before 2021, FIFA Intercontinental Cup before 2024, Leagues Cup, Coupang Play Series and
  Women's Europa Cup before their first editions. ASEAN Cup and Nations League are backed by martj42's file; the
  others are stated from general knowledge and say so in the reason text.
- No match inside the window (8): the 2011 slices of UEFA Champions League, Europa League, Copa Libertadores, EFL Cup,
  J.League Levain Cup, AFC competitions and Europa League qualifying — the window only contains 16-31 Dec 2011.
- Source starts later / ends earlier (52): Coppa Italia 2011-2013 and 2026; domestic cups before 2024; everything after
  the sources end in 2025.
