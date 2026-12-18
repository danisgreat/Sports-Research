# soccer_r4: fourth pass, Soccer OPEN/HELD rows (17 Dec 2026)

Rows in scope: 169 Soccer rows of OPEN_AFTER_R3.csv (152 OPEN, 17 HELD). After this pass, 85 of them hold admitted
rows and 84 remain in still_open.csv, each with a reason. An earlier run of this agent stopped on a usage limit. This run
reused its cache (103 season pages) and loaded the 24 pages that were missing. Nothing cached was fetched again.

## Source: Flashscore season results pages (source_id flashscore_results, source_type secondary)
- URL pattern: `https://www.flashscore.com/football/<country>/<league>-<season>/results/`, plus the current season at
  `/<league>/results/`. robots.txt allows this pattern, so no robots override was needed. The archive pages
  (`/archive/`) gave the season URLs. Soccerway is the same platform and catalogue: only its robots.txt and one
  country page were read, and the Israel catalogue matched Flashscore's (it has no youth league).
- How one page carries its data (learnt on china/league-one-2019):
  - The plain HTML embeds `cjs.initialFeeds['results'] = { data: `...`, allEventsCount: N }`. The data is ¬-separated
    records: AA id, AD unix start, AE/AF home/away, AG/AH final, AT/AU score after regulation, AB/AC status,
    ER round, ZA stage header, RPA/RPB shoot-out.
  - The HTML holds only the newest block (about 100 events). Older blocks arrive when the page itself requests
    global.flashscore.ninja after a "Show more matches" click.
  - fs_browser.js therefore loads each page in the pre-installed headless Chromium, with the browser's own unmodified
    user agent, and clicks the button until it disappears. It saves only the responses the page receives.
  - No feed request is ever built or signed from our own code: no x-fsign, no key.
  - Third-party hosts are aborted inside the browser. The page's live-push socket hosts (pN.fsdatacentre.com) were
    refused by the session proxy. They carry no history and nothing was attempted around that refusal.
- Completeness check: completeness = unique event ids read compared with the page's own allEventsCount
  (season_completeness.csv, private folder).
  - 114 of 126 season pages are COMPLETE.
  - The 12 PARTIAL pages are all World/Club Friendly: 2011 and 2016-2026.
    - On those pages the button kept showing, but after 9-17 clicks no more rows came (STALLED). The script did not
      press further or change its method.
    - 2012-2015 completed with 30 clicks each, so the stall is probably a site-side limit or a slow answer, not a block.
    - Friendly coverage for 2016-2026 therefore runs only from late July or August to December, for example
      2024: 1,389 of 9,245 events.
    - The 2013 page is complete per its own count but ends on 2013-11-18.
- Fields kept: time, teams, scores, round, stage, and status. No odds field is read.
- Dates: the UTC date of AD (date_basis=UTC in source_ref). This can be one day after the local date for
  evening games in the Americas.
- home_score/away_score = the score after regulation (AT/AU), with endpoint FT_90.
  - For AC=10 (after extra time) the final score is in source_ref as `AET final=`.
  - For AC=11 (penalties) source_ref carries `PENS site_final=` (the site adds +1 for the shoot-out winner) and `pens=`.
  - Awarded, walkover and abandoned games (other AC codes) are excluded, as are rows with a missing field and
    duplicates; see excluded.csv (private).
- Team names are Flashscore's current names. For example, Guizhou Renhe appears as "Beijing Renhe" and Guangzhou
  Evergrande as "Guangzhou FC".
- Licence: TERMS_OF_SITE, with no redistribution licence stated. Rows stay in the private folder.

## Scope mapping (only where the competition identity is explicit)
- china/league-one → China League One ("Jia League" on the site in 2012-2024).
- france/ligue-3 → France Ligue 3 ("National" until 2025/26, the third tier).
- lithuania/i-lyga → Lithuania I Lyga.
  - The site labels seasons up to 2015 "Division 2" on the same i-lyga competition page.
  - Its "I Lyga - Relegation" stage (2 games a year) is the A Lyga/I Lyga play-off and is kept under I Lyga.
- bosnia-and-herzegovina/prva-liga-rs → Prva Liga Republike Srpske.
- uzbekistan/pro-liga → Uzbekistan Pro Liga.
- mexico/liga-premier-serie-a → Mexico Liga Premier Serie A. The "Reserves - Play Offs" stages (reserve teams) are
  excluded.
- china/fa-cup → China FA Cup.
- world/club-friendly → Men's club friendly. This is the site's men's page; women's friendlies have a separate page.
- north-central-america/leagues-cup → Leagues Cup.
- europe/uefa-champions-league-women → UEFA Women's Champions League Qualifying. Only stages whose header contains
  "Qualification" are kept.
- europe/uefa-europa-cup-women → UEFA Women's Europa Cup, all stages.
- The following pages were loaded for the 16-31 Dec 2011 slivers: CSL, Kazakhstan PL, Uganda (site name "Super League"),
  Bhutan, and the Armenian, Czech, Danish, Israeli and Slovak cups.
- Not mapped: argentina/reserve-league. It is the top-division reserve league, not the Primera C reserves.

## Cross-check (crosscheck.py; crosscheck.csv, crosscheck_by_year.csv, conflicts.csv)
- Method:
  - The reference is every admitted row of combined.csv from another source, plus the held ESPN rows
    (soccer_*/held_rules_unknown.csv).
  - A pair needs the same scope, a date within 1 day, and both team names matching. Aliases are learnt without
    looking at the score.
  - Overall: 4,967 agree of 5,019 compared (98.96%).
  - Admission: a scope is admitted when one reference reaches at least 98.5% agreement on at least 30 compared games.
  - Scopes with fewer than 30 comparable games are admitted on the source-wide rate and flagged SOURCE_LEVEL. Flashscore
    is used on its robots-allowed path, not on the owner's robots override.
  - Every Flashscore row was admitted. unverified.csv is header only.
- Per scope, as agree/compared:
  - China League One vs RSSSF: 334/334.
  - Ligue 3 vs OpenLigaDB-style open_matchday: 116/116.
  - Lithuania I Lyga vs RSSSF: 478/478.
  - Prva Liga RS vs RSSSF: 91/91.
  - Uzbekistan Pro Liga: 524/530 vs RSSSF and 493/519 vs Wikipedia. The 6 RSSSF "differences" are mis-pairings
    between the two clubs Olympic and Olimpik-Mobiuz. Most Wikipedia differences in 2022-2026 are real score
    disagreements and are listed unresolved in conflicts.csv.
  - Mexico Liga Premier vs Wikipedia: 127/128.
  - China FA Cup vs Wikipedia: 103/103.
  - Uganda vs RSSSF: 239/239, and vs schochastics: 240/240.
  - Bhutan vs RSSSF: 29/29.
  - Leagues Cup vs held ESPN: 292/292.
  - Men's club friendly vs held ESPN: 1,548/1,567 (98.79%). Per year, 2014-2026 each have 23-633 compared; 19 differ.
  - UWCL Qualifying: 49/49 vs held ESPN and 121/121 vs Wikipedia.
  - Women's Europa Cup vs held ESPN: 145/145.
  - The small cup slivers (Czech 13/13, Danish 5/5, Slovak 7/7) are admitted at SOURCE_LEVEL.
- Held ESPN rows, which the task asked us to verify:
  - Leagues Cup 2021/2026, UWCL Qualifying 2026 and Women's Europa Cup 2025 agree 100% with Flashscore.
  - Club friendlies 2014-2026 agree 98.79% on 1,567 games, which is at least 98.5% on at least 30.
  - The 19 differing friendlies are in conflicts.csv, unsettled.
  - Those ESPN rows are NOT copied here. The sources stay separate, and releasing them is for the merge step.
- Spot checks from general knowledge, all matching:
  - Leagues Cup finals: 2019 Cruz Azul 2-1 Tigres; 2021 Leon 3-2 Seattle; 2023 Nashville 1-1 Inter Miami (pens);
    2024 Columbus 3-1 LAFC; 2025 Seattle 3-0 Inter Miami.
  - CFA Cup finals: 2012 Guangzhou over Guizhou Renhe (1-1, 4-2); 2014 Shandong (4-2, 1-2);
    2015 Jiangsu (0-0, 0-0 then 1-0 aet); 2016 Guangzhou on away goals (1-1, 2-2).
- Checks run:
  - No duplicate (scope, date, home, away).
  - All dates fall in 2011-12-16..2026-12-15.
  - All scores are non-negative integers.

## Completeness of the filled scope-years (coverage.csv; counts per calendar year)
- Complete per the site's own count:
  - China League One 2012-2026. Some 2020-2022 counts differ because of COVID formats.
  - Ligue 3 / National 2011 (16 games, 16-21 Dec only) to 2026.
  - Lithuania I Lyga 2012-2026.
  - Prva Liga RS 2013-2026.
  - Uzbekistan Pro Liga 2018-2021 (146/106/80/68 rows).
  - Mexico Liga Premier Serie A 2019 and 2020.
  - China FA Cup 2012-2015 (30/42/50/50).
  - Uganda 2011 (18 games, 16-23 Dec).
  - Leagues Cup 2021 (7) and 2026 (62).
  - Women's Europa Cup 2025.
  - UWCL Qualifying 2026.
- Caveat on CFA Cup: Flashscore's CFA Cup seasons probably omit the amateur early rounds, so treat them as complete only
  per the site.
- Partial: Men's club friendly
  - 2011: only 2 games in the window.
  - 2012-2015: site-complete.
  - 2016-2026: only July/August-December (obtained vs expected is in season_completeness.csv).

## Not filled (still_open.csv)
- NO_SOURCE: neither the Flashscore nor the Soccerway catalogue has these competitions; the archive URLs answer the
  site's not-found page.
  - Argentina Primera C Reserves.
  - Israel U19 Elite Division.
  - Sikkim S-League.
  - Cambodia KCC Pre-Season Cup.
  - Coupang Play Series 2024-2026. There is no series page, and no friendly row is labelled with the series.
  - Mexico Liga Premier Serie A 2011-2016. The archive starts in 2019/20.
  - Bhutan 2011. The archive starts in 2012/13.
- NO_MATCH_IN_WINDOW for 2011: CSL, Kazakhstan, China League One, Lithuania I Lyga, CFA Cup, and the Armenian, Czech,
  Danish, Israeli and Slovak cups. Each season page shows no match on 16-31 Dec 2011. For the Israel State Cup and
  the Armenian Cup the site lists only later rounds, so the evidence is weaker; still_open.csv says so.
- No 403, 429 or challenge page was met from any host.

## Files
- Repository: capture.py, fs_browser.js, fs_jobs.txt, normalize.py, crosscheck.py, finish.py (sources.csv + still_open.csv),
  sources.csv, coverage.csv, crosscheck*.csv, conflicts.csv, still_open.csv.
- Private: raw/ (with receipts.csv), all_rows.csv, matches.csv (46,777 rows), unverified.csv (header only),
  excluded.csv, season_completeness.csv, stage_names.csv, browser_run.log.
- Run order: `python3 -I capture.py all` (cached) → `normalize.py` → `crosscheck.py` → `capture.py receipts` → `finish.py`.
