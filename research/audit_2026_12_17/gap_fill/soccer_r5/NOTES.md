# soccer_r5 — fifth pass, 17 Dec 2026

Rows: Argentina Primera C Reserves 2011-2026, Israel U19 Elite Division 2011-2026, Mexico Liga Premier Serie A
2011-2016, Bhutan Premier League 2011. Earlier passes' notes were read first (soccer_leagues, soccer_leagues_r2, soccer_r4).
Private data: `~/sports_private_data/audit_20261217/gap_fill/soccer_r5/` (raw/, matches.csv: 5,202 rows).

## Result in one line per scope
| scope | years filled | rows | status |
|---|---|---|---|
| Israel U19 Elite Division | 2011-2026 (16/16) | 3,689 | complete seasons 2011-12..2025-26 (2011 = 16-31 Dec only); 2026-27 played games to 15 Dec |
| Mexico Liga Premier Serie A | 2011-2016 (6/6) | 1,513 | 2011 (window is 16-31 Dec) and 2012 complete; 2013-2016 partial (see below) |
| Bhutan Premier League | 2011 | 0 | closed COMPETITION_NOT_HELD (evidence in still_open.csv) |
| Argentina Primera C Reserves | none | 0 | still open, NO_SOURCE / TECHNICAL_BLOCK (what was tried in still_open.csv) |

## Sources
- **sport5** (sport5.co.il, Israeli broadcaster; secondary). The league page `liga.aspx?FolderID=2790` (Ligat Ha'Al Noar) has a
  season selector 10-11..26-27. Its own jQuery calls `/Ajax/GetLeagueStatistics.aspx?FLNum=83&prevLeague=<season>` (gives the
  stage ids) and `/Ajax/GetCycleTeamGamesPopup.aspx?LSnum=<stage>&CycleNum=0&TeamNum=0` (all rounds, all teams). Plain GETs, no
  key or token. Each row names host and guest; the score cell is written **guest:host** (Hebrew order) - proven by 144/144
  agreement with one.co.il, which gives explicit home/away scores. Only the "played" repeater is read (unplayed fixtures skipped).
  Team names are translated to English with a fixed table in normalize.py and get the suffix " U19"; the Hebrew names stay in
  source_ref.
- **one** (one.co.il public `/api/league/721` JSON; secondary). It has only the current season (2026-27), so it is used only for
  the cross-check, not in matches.csv.
- **ligamx** (ligamx.net, the official Liga MX/FMF site; original). It still serves the official match report
  `/cancha/informeArbitral/<id>` for Segunda División / Liga Premier de Ascenso games: date, both clubs (with club ids), official
  score ("Marcador Oficial"), round code. The site's JSON service (`ws/...`) needs a hash token that is in the page script, so it was
  **not** used. Instead the plain report pages were read by id: every report id cited on the six en.wikipedia "Liga Premier de
  Ascenso season" pages (all liguilla games), a survey of the id space (step 250, then step 50 over 40000-81000), every id in
  47900-49260 (all of 2011-12 and Apertura 2012), and a bounded neighbourhood search (step 8 in windows, then expand around each
  hit until 6 misses; 250 fetches per tournament) for Clausura 2013 .. Apertura 2016. 4,661 report requests in all (4,505 HTTP 200,
  156 HTTP 500 for ids the site cannot render; those ids were not retried and hold no data).
  Classification (ligamx_classify.py): titles "Liguilla Liga Premier ..." (not "Filiales") are LPA play-offs; a regular-season page
  "Torneo de Apertura|Clausura / Temporada X" is LPA when one of its clubs is a known LPA club of that season (seeded from the
  season's LPA liguilla clubs, propagated to a fixpoint). League games are only played inside one division, so Liga de Nuevos
  Talentos, Liga MX, Ascenso MX, Sub-17/20 and Tercera games never join the graph. Club and season lists were checked against the
  en.wikipedia group tables (e.g. 2016-17 has three groups that include Reboceros, Real Zamora, Titanes - all listed by Wikipedia).
- Evidence only: RSSSF bhutan2011/bhutan2012/bhutanchamp, mex2012-2017; en.wikipedia 2011 Bhutan A-Division, Drukpol FC, Yeedzin
  FC, Bhutan Super League, Liga Premier de México, the six LPA season pages (HTML and raw wikitext).

## Scope decisions
- **Mexico Liga Premier Serie A 2011-2016** = Segunda División de México, subdivision **Liga Premier de Ascenso** (LPA). en.wikipedia
  "Liga Premier de México": in June 2017 the league was rebranded Liga Premier and its two subdivisions became Serie A (from LPA)
  and Serie B (from Liga de Nuevos Talentos). LNT games are excluded. 2015-16 and 2016-17 regular-season groups include Liga MX
  filial (reserve) sides playing inside the LPA groups; their league games are kept (they are LPA group games), but the separate
  "Liguilla de Filiales" play-offs are excluded, as soccer_r4 excluded Flashscore's "Reserves - Play Offs".
  Rows dated 2017 (Clausura 2017) were dropped: 2017 belongs to earlier passes, not to this agent.
- **Israel U19 Elite Division** = Ligat Ha'Al Noar (Israeli Noar Premier League, founded 1994, renamed from Noar Leumit 2011).
  All stages of a season (regular season and the upper/lower play-off stages used since 2020-21) are league games (stage=LEAGUE).
- **Bhutan Premier League 2011**: the scope is the national league (Bhutan National League 2012/13 -> Premier League). It did not
  exist in 2011; the planned 2011 national league was cancelled (RSSSF). Closed as COMPETITION_NOT_HELD.

## Completeness (check 4)
Israel (season = Aug/Sep..May): 2011-12..2018-19 and 2022-23, 2023-24: 240 played of 240 (16 teams, double round robin);
2019-20: 183 played, 57 listed but never played (COVID stop); 2020-21: 180 played, 46 unplayed (COVID); 2021-22: 306 (18 teams);
2024-25: 299 and 2025-26: 257 (18 teams, regular season + upper/lower play-off stages; sport5 lists no unplayed game);
2026-27: 144 played by 15 Dec, the rest is in the future. So every calendar year is complete for what was played, except
that 2020 lost games to the COVID stop (real, not missing data).
Calendar-year rows: 2011 25 (16-31 Dec), 2012 240, 2013 224, 2014 256, 2015 222, 2016 258, 2017 240, 2018 247, 2019 240, 2020 144,
2021 255, 2022 285, 2023 192, 2024 295, 2025 300, 2026 266.

Mexico, regular season obtained / expected (expected = games implied by the en.wikipedia standings, W+D+L summed / 2), plus
liguilla (all obtained, official):
| tournament | months | regular season | liguilla |
|---|---|---|---|
| Apertura 2011 | Aug-Dec 2011 | outside window | final 2nd leg 18 Dec 2011 (only game in 16-31 Dec) |
| Clausura 2012 | Jan-May 2012 | 210 / 210 | 30 |
| Apertura 2012 | Aug-Dec 2012 | 238 / 240 (2 reports frozen at half-time, no final score) | 29 |
| Clausura 2013 | Jan-May 2013 | 133 / 240 | 29 |
| Apertura 2013 | Aug-Dec 2013 | 101 / 225 | 14 |
| Clausura 2014 | Jan-May 2014 | 92 / 225 | 16 |
| Apertura 2014 | Aug-Dec 2014 | 77 / 169 | 14 |
| Clausura 2015 | Jan-May 2015 | 117 / 169 | 16 (1 listed game 'Por Jugar', no score) |
| Apertura 2015 | Aug-Dec 2015 | 135 / 330 | 14 |
| Clausura 2016 | Jan-May 2016 | 112 / 330 | 15 |
| Apertura 2016 | Jul-Dec 2016 | 106 / 384 | 14 |
So 2011 and 2012 are complete; 2013 (271 rows), 2014 (205), 2015 (282), 2016 (247) are PARTIAL. From 2013 the site created
fixtures round by round between other divisions' blocks, so finding the rest needs a much larger id sweep (roughly 3,000 more
report requests per tournament at 1 request per second); it was stopped at the budget. The missing games can be added later by
running capture.py with further id ranges; ligamx_classify.py and normalize.py pick them up unchanged.

## What the score means (endpoint)
- Israel: FT_90 (league games, no extra time).
- Mexico regular season: FT_90. In these seasons an LPA draw was followed by a penalty shoot-out for a bonus point (the
  en.wikipedia tables carry `adjust_points`); the stored score is the 90-minute draw, the shoot-out is not included.
  Liguilla first legs, quarter and semi-final second legs: FT_90. Second legs of finals (F-V, FT-V, FA-V, FV-A): UNKNOWN_ET
  (the report gives the official score without saying whether extra time was played).
- Dates: Israel = sport5 local date; Mexico = date printed on the official report (local date).

## Checks
1. No duplicate (scope, date, home, away, source_id): 0. 2. All dates inside 2011-12-16..2026-12-15 (Mexico <= 2016-12-31): 0
   outside. 3. All scores non-negative integers: 0 bad. 4. Completeness: above.
5. Spot checks from knowledge / independent text:
   - Israel: Maccabi Petah Tikva U19 2023-24 champions with 71 points (one.co.il champions list) - recomputed from sport5 rows: 71.
     Maccabi Haifa clinched 2020-21 with 3-1 v Hapoel Tel Aviv (sport1 article) - sport5 row 2021-05-29 Maccabi Haifa 3-1 Hapoel TA.
     Season opener 2024-25 "4-3 for Ashdod at Hapoel Tel Aviv, 3-2 for Maccabi Petah Tikva" (sport5 headline) - rows 2024-08-17
     Hapoel Tel Aviv 3-4 MS Ashdod and Hapoel Haifa 2-3 Maccabi Petah Tikva. Repository record P-074 (2026-08-25 Maccabi Herzliya
     U19 4-3 Hapoel Rishon LeZion U19) - identical.
   - Mexico: Coatzacoalcos won Clausura 2014 (rows 3-0 and 1-0 v Curtidores); Linces won Apertura 2013 (final 1-3, 2-0 v Loros);
     Loros UdeC promoted in 2015 (3-1 v UAEM in the promotion final second leg); Potros UAEM promoted in 2016 (1-0, 0-0 v Tampico
     Madero). All agree with what is known; no mismatch.
## Cross-checks (crosscheck.csv, conflicts.csv)
- Israel sport5 vs one.co.il, 2026-27: 144 compared, 144 agree (date, home, away, score). Other Israel years rest on sport5 alone.
- Mexico ligamx vs en.wikipedia liguilla boxes (matched by the report id Wikipedia cites): 233 compared, 228 agree, 5 differ:
  2 are Wikipedia year typos (May 2011 for May 2012), 1 date differs (26 v 28 Apr 2016), 2 scores differ (2013-05-04 Curtidores
  3-1 Córdoba official v 3-0 wiki; 2016-04-20 Reynosa 1-0 Tepatitlán official v 3-0 wiki, possibly an awarded result). Not settled
  by a third source; matches.csv keeps the official report. Mexico regular-season rows rest on the official site alone.
- No overlap with earlier passes' rows (they hold Mexico Serie A 2017+ only, Israel U19 none).

## Blocks met (not worked around)
football.org.il 403 (as earlier passes found); api.sofascore.com 403; footystats.org and xscores.com Cloudflare challenge;
es.besoccer.com / resultados-futbol 406 to a plain client; web.archive.org connection reset by the session proxy (no archive
copies reachable; WebFetch also refuses that host); bck.ligapremier.mx API needs an X-API-Key from the page script (not used);
ligamx.net ws/ service needs a page-embedded hash (not used).

## Not done / limits
- Argentina Primera C Reserves: nothing found (still_open.csv).
- Mexico 2013-2016 regular seasons partial (above).
- No odds read or stored anywhere.
