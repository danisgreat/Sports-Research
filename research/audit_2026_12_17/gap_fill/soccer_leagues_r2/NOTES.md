# Gap fill, second pass — soccer domestic leagues (agent `soccer_leagues_r2`), 17 Dec 2026

Scope list: `scope_gaps.csv` (39 league scopes, 469 scope-years, same list as the first pass).
This pass used the original sources that became reachable (ESPN site API, RSSSF) and Wikipedia as a labelled
secondary source. Nothing in the first-pass folders (`soccer_leagues/`) was changed. Nothing was committed.

**Result after both passes: 309 of 469 scope-years have dated rows, 160 are still open** (`still_open.csv`).
This pass wrote 66,517 rows (private `matches.csv`) in 298 scope-years; 52 of those scope-years had nothing in the
first pass. Only rows whose calendar year is a gap year for the scope are written.

## How to re-run
    python3 capture.py all        # downloads to ~/sports_private_data/audit_20261217/gap_fill/soccer_leagues_r2/raw/ (cached, never refetched)
    python3 -I normalize.py       # raw -> matches.csv, excluded.csv, undated.csv (private); coverage.csv, rsssf_parse_report.csv
    python3 -I crosscheck.py      # first pass vs this pass -> crosscheck.csv, conflicts.csv
    python3 -I finalize.py        # sources.csv, still_open.csv, coverage_assessment.csv, final checks
`normalize.py` is deterministic (run twice, same sha256 of matches.csv and coverage.csv).

## Sources
| source_id | what | licence label | type | rows |
|---|---|---|---|---|
| espn | site.api.espn.com scoreboard JSON, one file per league code and calendar year (21 codes x 2011-2026) | TERMS_OF_SITE | original | 39,548 |
| rsssf | www.rsssf.org season pages (256 pages) | RSSSF notice: free use with acknowledgement | original | 25,482 |
| wiki | en.wikipedia.org articles (49 pages), football box templates only | CC BY-SA 4.0 | secondary | 1,487 |

`sources.csv` has one line per downloaded file (url, bytes, sha256, time). fixturedownload.com was not used:
it has none of the open scopes.

### Access notes (please read)
- **www.rsssf.org/robots.txt returns 404** (no robots file): nothing is disallowed. All RSSSF pages answered 200 or 404.
- **site.api.espn.com/robots.txt returns 403 "Access Denied"** (the file itself is refused by the CDN). The
  scoreboard endpoint named in the brief answered 200 for all 336 requests (and the league-code list), with no 403/429. I treated the API as
  permitted because the brief lists it and the data paths were never refused, but the owner should know the
  robots file could not be read. If that is not acceptable, drop `source_id=espn` (39,548 rows).
- **en.wikipedia.org**: robots.txt disallows `/w/` and `/api/` for generic agents, so only plain `/wiki/<title>`
  article pages were fetched (allowed). No API call was made.
- User-Agent `sports-research-gapfill/1.0`, one request at a time, at least 0.55 s apart per host. 12 requests
  returned 404 (pages that do not exist); none was refused.
- ESPN has no league code for: Algeria, Czech, Egypt, K League, Kazakhstan, UAE, Uganda, Bhutan, France third tier,
  China League One, Lithuania, Bosnia, Uzbekistan, Israel youth, MLS NEXT Pro, Mexico third tier (checked in the
  league-code list, `raw/espn_meta/dropdown.json`). `mex.w.1` (Liga MX Femenil) has events for 2026 only;
  `chn.1` from 2016; `ksa.1` from Aug 2022; `ind.1` from 2015.
- No odds or prices are read from any source (the normaliser takes date, status, teams, scores, shoot-out score,
  neutral flag and season label only).

## What the score means (`endpoint`)
- `FT_90`: 90-minute result. ESPN status `STATUS_FULL_TIME`; RSSSF/Wikipedia rows with no extra-time note.
- `AET`: score after extra time (ESPN `STATUS_FINAL_AET`; "aet" in RSSSF/Wikipedia).
- `...;PENS_SEPARATE`: a shoot-out followed; it is not in the score (quoted in `source_ref` as `pens=x-y`).
  ESPN `STATUS_FINAL_PEN` does not say whether extra time was played, so it is `UNKNOWN_ET;PENS_SEPARATE` (49 rows).
- `UNKNOWN_ET`: ESPN `STATUS_FINAL` (8 rows).
- Known limit: Wikipedia collapsible boxes do not always show the shoot-out, so a few Liga MX Femenil finals decided
  on penalties are labelled plain `FT_90` (e.g. 15 Dec 2018 UANL 1-1 America). The score itself is the 90-minute score.
- `stage`: `REG` or `PLAYOFF` (from the ESPN season slug, the RSSSF block heading, or the Wikipedia section heading).

## Dates
- ESPN gives a UTC kick-off time; the **UTC date** is written (the UTC timestamp is in `source_ref`). Evening
  matches in the Americas are therefore one day later than the local date (same convention as most first-pass sources).
- RSSSF prints day and month only. The year comes from the page's season heading (e.g. "2019/20"). For seasons that
  ran past their starting month (2018/19 Egypt, 2019/20 Egypt and Czech Republic) the parser keeps late-round dates
  in the second year; this was checked against the first-pass rows (Egypt: 3,243 of 3,256 compared rows agree,
  14 not found). A match postponed by about a full year inside such a season could still carry the wrong year.
- Wikipedia: only boxes with a full date are used. Exception: MLS NEXT Pro play-off boxes show day and month only;
  the year is the season year of the single-year article (`year_from_season_page_title` in `source_ref`).
- Rows with no date go to private `undated.csv` (41 rows: Lithuania I Lyga play-offs 38, Algeria 3).

## Rows kept out (private `excluded.csv`, with reason)
- `OTHER_COMPETITION...`: promotion/relegation play-offs, super cups, all-star games listed under a league code or
  on a season page (ESPN 122, RSSSF 100, Wikipedia 31). `OUTSIDER_TEAM_UNDER_LEAGUE_CODE` (ESPN 35).
- `STATUS_NOT_FINAL` (ESPN 798: postponed, cancelled, abandoned, scheduled). `AWARDED_OR_ABANDONED_OR_VOID` (RSSSF 8).
- `SCORE_UNCERTAIN_IN_SOURCE` (RSSSF 8: the page itself says "also reported x-y"; Bhutan 2014 five, Uganda three).
- `DUPLICATE_EVENT_IN_SOURCE` (ESPN 12: Allsvenskan 2016, Ostersund listed under two event ids).
- `CLUB_TWICE_SAME_DAY_IN_SOURCE` (39 rows: a club has two matches on one date inside one source, so at least one
  date is wrong and neither row is admitted): Wikipedia Uzbekistan 23, RSSSF Kazakhstan 8 / Algeria 3 / Uganda 3,
  ESPN NWSL 2 (2 Oct 2015: the final and a phantom 0-0 "regular" fixture of the same two clubs).
- `OUTSIDE_WINDOW`, `YEAR_NOT_A_GAP_YEAR`: valid rows that are not needed.

## Coverage: what is new, what is partial
`coverage.csv` = rows per scope, year and source. `coverage_assessment.csv` compares each year with the largest
first-pass source. `rsssf_parse_report.csv` compares parsed rows with the games implied by the page's league table.

Newly filled (nothing in the first pass):
- **Bhutan Premier League 2012-2026** (RSSSF, 886 rows; complete against the page tables: 30 games a season to
  2018, 90 from 2019, 56 in 2020). Naming: 2012-2018 pages are headed "National League" (the same national top
  division before it was renamed Premier League in 2019). If the owner wants the name strictly, drop years 2012-2018.
  Team names are RSSSF's. No second source to cross-check.
- **Uzbekistan Pro Liga 2022-2026** (RSSSF full seasons 130/110/112/60/182 rows; Wikipedia as second source).
  RSSSF writes short club names here (e.g. "Navbahor Fa", "Olimpik M").
- **China League One 2014, 2015** (RSSSF, 240 each = complete). **Lithuania I Lyga 2022, 2026** (240 each = complete;
  2021 has one dated row only = partial). **Prva Liga Republike Srpske 2012** (91 rows, Jan-May 2012 only = partial:
  the autumn 2012 half is on a page with tables only).
- **Guatemala 2026** (ESPN 286), **Venezuela 2026** (ESPN 233), **Algeria 2026** (RSSSF 132, Jan-Jun only = partial:
  the 2026/27 page does not exist yet).
- **Liga MX Femenil 2026** (ESPN 138 rows, 1 Aug - 15 Dec 2026 = Apertura 2026 only, PARTIAL year; ESPN has nothing earlier).
- **Play-off matches only (PARTIAL, flagged `PARTIAL_PLAYOFF_MATCHES_ONLY`)**: Liga MX Femenil 2017-2025 (6-28 rows a
  year against roughly 300 league games), Mexico Liga Premier Serie A 2017, 2018, 2021-2026 (12-50 rows a year),
  MLS NEXT Pro 2022-2026 (7-17 rows a year against 300+ league games). Wikipedia dates only the liguilla/play-off boxes.

Extended to December 2026 where the first pass stopped earlier: Guatemala (first pass ended 21 Sep 2025; now to
14 Dec 2026), Venezuela (22 Sep 2025 -> 12 Dec 2026), Uganda (23 May 2026 -> 12 Nov 2026), K League 1 2025/2026
(full 228-game seasons from Wikipedia), Kazakhstan 2025/2026 (full), Saudi 2025/2026, Liga MX 2026 (full year 334),
Belgium 2026, Indian Super League 2026, NWSL 2025. Last ESPN dates in the window: 12-15 Dec 2026.
Not extended (no original source with dates): Czech 2026 (RSSSF has 6 dated rows, May 2026), Egypt 2026, UAE 2026,
France Ligue 3 2026 — these years rest on the first-pass `open_matchday` rows only.

Years where this pass has FEWER rows than a first-pass source (source is incomplete, not a full season here):
- ESPN Allsvenskan 2013 and 2015: 232 of 240 (last round missing; e.g. 31 Oct 2015 Malmo-Norrkoping is absent).
- ESPN Belgium 2012/2013/2015, Denmark 2013/2017-2019, Eredivisie 2016/2017 (European play-off rounds mostly),
  Guatemala 2012-2015 (221-273 of ~290), Venezuela 2012/2013, NWSL 2013 (56 of 91) and 2014 (53 of 111),
  Saudi 2022 (ESPN starts 25 Aug 2022).
- ESPN Argentina 2021-2024 has 352-378 rows against 487-542 in first-pass `schochastics`: the difference is the
  Copa de la Liga Profesional, which ESPN files under another code. (Observation for the owner: the first pass
  counts those cup matches under Liga Profesional.)
- RSSSF UAE 2012 (Sep-Dec only, the 2011/12 page has tables only) and 2025 (Jan-May only), Czech 2025 (Jan-May only).

## Cross-check of the first pass (`crosscheck.csv`, `conflicts.csv`)
Rows are paired per scope and gap year on date (+-1 day), both teams and score; team spellings are matched
automatically from rows that share date and score. Nothing in the first pass was altered and no winner is picked.

| first-pass source type | compared | agree | disagree |
|---|---|---|---|
| workaround (fdcouk_mirror, wfr_fbref, open_matchday, swe_tm, nwslfan_espn) | 56,707 | 56,616 | 91 |
| original (schochastics, openfootball, engsoccerdata) | 75,763 | 75,583 | 180 |
| inside this pass (RSSSF vs ESPN, Wikipedia vs RSSSF/ESPN) | 2,862 | 2,828 | 34 |

- 46 workaround (scope, source) pairs exist in the first pass. 39 were compared on 30+ games. Fewer than 30:
  2. Bundesliga/fdcouk_mirror (7 of 9 rows, all agree) and La Liga/fdcouk_mirror, wfr_fbref (6-7 of 9; only
  16-31 Dec 2011 is in scope). **Not checkable (no original source with dates for those months):**
  Czech/open_matchday (Aug-Dec 2026), Egypt/open_matchday (2026), UAE/open_matchday (2026), France Ligue 3/open_matchday (2026).
- 305 conflict lines: SCORE 198, HOME_AWAY_SWAPPED 68, SCORE_ENDPOINT_DIFFERS 19 (90-minute vs after-extra-time,
  mainly MLS play-offs in fdcouk_mirror), DATE 17 (same match 2-10 days apart), HOME_AWAY_SWAPPED_AND_SCORE 3.
  Where a third source has the match, the `resolution` column says which side it agrees with (for information).
- Largest clusters: Venezuela 68 lines (ESPN vs schochastics/FBref scores, 2012-2023), Guatemala 32 (ESPN vs
  schochastics), Chinese Super League 34 (home/away order in neutral-venue seasons 2020-2022), Belgium 28, Uganda 19.
- **ESPN looks wrong** in at least: La Liga 18 Dec 2011 Granada-Levante (ESPN 0-0; both first-pass sources 2-1).
- **Wikipedia vs RSSSF, Uzbekistan Pro Liga: 33 disagreements in 523 compared (6%)** — 23 different scores, 7 dates,
  3 reversed. RSSSF lists scorers for these matches, Wikipedia does not. Treat the Wikipedia Uzbekistan rows as
  low reliability; both sources are kept separate.
- Wikipedia K League 1 2025/2026 vs first pass: 459 compared, 459 agree.
- Wikipedia Liga MX Femenil rows could not be cross-checked: the 2026 play-off rows are April-May, ESPN starts
  1 Aug 2026 (no overlap). The same holds for Mexico Serie A and MLS NEXT Pro (Wikipedia is the only source).

## Checks run
1. No duplicate (scope, date, home, away, source_id). 2. All dates inside 2011-12-16..2026-12-15.
3. Scores are non-negative integers. 4. Row counts vs expected: see above and `coverage_assessment.csv`,
   `rsssf_parse_report.csv` (RSSSF seasons match the page tables to within 0-3 games, except where the table shown
   first is only one phase of the season).
5. Spot checks from memory (20 results, no mismatch):
   ESPN — Sevilla 2-6 Real Madrid 17 Dec 2011; LA Galaxy 3-1 Houston (MLS Cup) 1 Dec 2012; Auxerre 1-2 Montpellier
   20 May 2012; Juventus 3-1 Atalanta 13 May 2012; NC Courage 4-0 Chicago (NWSL final) 27 Oct 2019; Monterrey 1-2
   Tigres (final, UTC 11 Dec 2017); Atlanta 2-0 Portland (MLS Cup, UTC 9 Dec 2018).
   RSSSF — Ulsan 0-1 Pohang 1 Dec 2013; Liberec 0-0 Plzen 12 May 2012; Zamalek 3-1 Ahly 22 Aug 2020; Goa 2-3
   Chennaiyin (ISL final) 20 Dec 2015; Mumbai City 2-1 ATK Mohun Bagan 13 Mar 2021; Ulsan 1-4 Pohang 1 Dec 2019.
   Wikipedia — Guadalajara 3-0 Pachuca 24 Nov 2017; UANL 1-1 America 15 Dec 2018; Columbus Crew 2 4-1 St. Louis
   City 2 (8 Oct 2022); Columbus Crew 2 1-3 Austin FC II (22 Oct 2023); North Texas 3-2 Philadelphia Union II
   (9 Nov 2024). One expected result was missing rather than wrong: Malmo 0-2 Norrkoping 31 Oct 2015 (ESPN gap above).
   Results from 2025-2026, Bhutan, Uzbekistan, Lithuania and China League One could not be checked from knowledge.

## Still open (`still_open.csv`, 160 scope-years)
- Competition not held: Indian Super League 2011-2013, Liga MX Femenil 2011-2016, MLS NEXT Pro 2011-2021,
  NWSL 2011-2012 and 2020 (regular season cancelled; ESPN lists 108 fixtures, none played), Uzbekistan Pro Liga
  2011-2017 (the second tier had another name before 2018).
- 16-31 Dec 2011 with no match (season break; evidence dates in the file): Allsvenskan, Argentina, Brasileirao,
  Czech, Denmark, J1, K League 1, Liga MX, MLS, Prva Liga RS. No dated source for that fortnight: Chinese Super
  League, Kazakhstan, Uganda, Bhutan, China League One, France Ligue 3, Lithuania, Mexico Serie A.
- Source has tables but no match dates: France Ligue 3 2012-2025, China League One (all but 2014, 2015), Lithuania
  I Lyga (all but 2021, 2022, 2026), Prva Liga RS 2013-2026, Uzbekistan Pro Liga 2018-2021, Mexico Serie A
  2012-2016, 2019, 2020.
- No permitted source at all: Argentina Primera C Reserves, Israel U19 Elite Division, Sikkim SFA A Division S-League.
