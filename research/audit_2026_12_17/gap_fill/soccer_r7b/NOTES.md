# soccer_r7b — seventh gap-fill pass (17 Dec 2026)

Rows assigned: Soccer/Sikkim SFA A Division S-League 2013-2017 and Soccer/Cambodia KCC Pre-Season Cup 2022-2025 (9 scope-years).
Earlier passes' NOTES.md / still_open.csv (soccer_r5b, soccer_r6) were read first and left untouched. Private data:
`~/sports_private_data/audit_20261217/gap_fill/soccer_r7b/` (raw/, matches.csv 32 rows, undated.csv 3 rows,
extra_outside_scope.csv 28 rows, internal_check.csv). Rebuild with `python3 -I normalize.py`. No odds were read or stored.

## Result
| scope-year | rows | expected | status |
|---|---|---|---|
| Sikkim 2013 | 0 | 28 | NO_SOURCE |
| Sikkim 2014 | 1 (+3 undated) | 28 (8 clubs, single round robin, Sep - 2 Oct 2014) | partial, single source |
| Sikkim 2015 | 0 | 28 | NO_SOURCE |
| Sikkim 2016 | 0 | ? (two phases; phase 1 = 20 games 25 Jul - 4 Aug 2016) | NO_SOURCE (fixture list only) |
| Sikkim 2017 | 28 | 28 (8 clubs, 11-25 Sep 2017) | complete; 3 games and the champion cross-checked with Sikkim Express |
| KCC 2022 | 0 | ? | NO_SOURCE |
| KCC 2023 | 3 | about 9 (6 clubs in 2 groups of 3, 2 semi-finals, final; 17 Jun - 9 Jul 2023) | partial (1 group game, both semi-finals; the final of 9 Jul is missing) |
| KCC 2024 | 0 | ? | NO_SOURCE (no edition found) |
| KCC 2025 | 0 | ? | NO_SOURCE (the July 2025 games found are a different event) |

Scope-years filled: 3 (Sikkim 2014, Sikkim 2017, KCC 2023). Closed as not held: 0 (no evidence was strong enough). Still open: 6.

## How the Internet Archive request was handled
- web.archive.org: the container's connections are reset, and WebFetch also refuses the host ("unable to fetch from
  web.archive.org"). archive.org/wayback/available answers, but it only says whether a capture exists. For khmertimeskh.com
  URLs it returns "upstream_error 403". arquivo.pt answered 503 (too busy). archive.ph and webarchive.loc.gov answered
  Cloudflare challenges. None of these was worked around.
- **Common Crawl** (index.commoncrawl.org + data.commoncrawl.org) is a public web archive and is reachable. The index
  server mostly answered 504. capture.py therefore reads Common Crawl's public `cluster.idx` (binary search with range
  requests) and the `cdx-*.gz` blocks directly, then fetches single WARC records with range requests. Every record is
  cached in raw/commoncrawl/warc/ and logged in receipts.csv.

## Sources
- **goalie365_cc**: goalie365.com, a Siliguri football news and results site that no longer exists, as captured by Common
  Crawl. There are no captures before CC-MAIN-2017-17.
  - Its "Sikkim Premier League" results list (show_fixture.php?competition_id=17) was captured 10 times between
    Sep 2017 and Apr 2019. It gives date (dd/mm/yyyy, local), kick-off time, teams and score for all 28 games of 2017 and
    of 2018. The 2018 games are outside my rows, so they go to extra_outside_scope.csv.
  - News article 89 (stamped 2014-09-29 10:13pm) gives the 2014 row "Sikkim Himalayan SC ... after defeating Sikkim Police
    today" (2-1). normalize.py asserts that the quote and the time stamp are in the cached record.
  - Article 649 (22 Jul 2016) gives only the 2016 phase-1 fixture list, with no results.
  - Team abbreviations are mapped to full names from goalie365's own match-centre pages and reports, for example
    "Royal United Sikkim Football Club (RUSFC)" and "Pakyong United FC 0-3 State Sports Academy". The abbreviations stay in
    source_ref.
- **sikkimexpress_cc**: old sikkimexpress.com pages in Common Crawl, used for cross-checks only.
  - The 2013-2016 home pages are e-paper shells (Flash, or Flickr page images) with no article text.
  - Article pages exist only from Sep 2017. ContentID 6274 (dated Tue 12 Sep 2017) and 6530 (dated Tue 26 Sep 2017) are the
    2017 opening-day and final-day reports.
- **sikkimexpress_epaper**: Sikkim Express page images on Flickr, linked from the 2015-2016 home-page captures. I viewed
  the sports pages of 30 Jul, 26 Aug and 28 Sep 2016 and 1 Dec 2015: none has an S-League report. The Flickr date archive
  needs a login (not used), so the remaining editions could not be listed.
- **flashscore**: Flashscore team result lists for ISI Dangkor Senchey, NagaWorld, Tiffy Army, Prey Veng, MOI Kompong
  Dewa and Life FC, plus three match pages.
  - These are JS pages. They were rendered with the pre-installed Playwright Chromium, headless, with its unmodified
    identity. The script only clicks "Show more matches" (the page's own same-site requests), and the browser time zone is
    Asia/Phnom_Penh, so dates are local.
  - Flashscore labels the KCC games "Club Friendly". The KCC attribution is described under "Scope decisions" below.
  - Team and match pages are allowed paths in Flashscore's robots.txt. No odds were read.
- **sikkimnow_blog** (copied from the soccer_r5b cache): NOW! Sikkim, 20 Sep 2014. Gives three 2014 results with no
  match dates (SHSC 8-0 Dzongri, 4-3 SSA, 1-1 Boys Club). They go to undated.csv.
- **sppthmey**: Phnom Penh Thmey, 4 Jul 2025. It announces the Visakha Pre-Season Cup 2025 (Visakha, Phnom Penh Crown,
  ISI Dangkor Senchey and the Army club, from 9 Jul 2025). This is the evidence that the July 2025 Flashscore games are not
  KCC games.
- Evidence only:
  - isikkim.com sitemap: no 2013-2014 S-League report.
  - cpl-cambodia.com: the CPL organiser's site covers only CPL, League 2 and League Cup.
  - wikimili.com club pages: their citations led to the goalie365 article IDs.
  - Khmer Times article texts: seen only as search-engine result text, because the site answers a Cloudflare challenge.
    Common Crawl has no captures of these articles.

## Scope decisions
- **Sikkim**: the same top-flight SFA league as in r5b and r6. goalie365 calls it "Sikkim Premier League" (2014, 2017) and
  Sikkim Express calls it "Play 24/7 Sikkim Premier League" (2017). This is the SFA premier division with 8 clubs, not the
  2023- franchise league.
  - Every game is at Paljor Stadium, so home/away is the source's order and `neutral` is blank (same rule as r5b and r6).
  - "Sikkim Himalayan SC" (2014) and "Gangtok Himalayan SC" (GHSC, 2017) are the same club under its two names. Each row
    keeps the name its source used.
- **KCC 2023**: Khmer Times search-result text gives the frame: 6 CPL and League 2 clubs, 17 Jun - 9 Jul 2023, AIA
  Stadium. It names the semi-finals: Tiffy Army v Nagaworld on 1 Jul, and ISI beat Prey Veng 3-1 to reach the 9 Jul final.
  - The two semi-finals match Flashscore's 1 Jul NagaWorld 2-1 Tiffy Army and 2 Jul Dangkor 3-1 Prey Veng exactly.
  - The 22 Jun Tiffy Army 0-2 Prey Veng game is attributed to KCC only by inference: both clubs are KCC entrants, the game
    falls inside the KCC window, and the 2023 League Cup final was on 4 Jun. Its stage is GROUP and its source_ref says
    "inferred".
  - `neutral=1`, because the venue is AIA Stadium.
  - The final of 9 Jul 2023 is not on Flashscore. One aggregator seen only in search text (aiscore) lists ISI 1-0
    NagaWorld, but Wikipedia credits NagaWorld with the KCC tour. Not admitted.
- **KCC 2011-2021**: r6 already closed these. **KCC 2022**: NagaWorld's honours list a "2022/23" KCC tour, which may be the
  Feb-Apr 2023 games or the Jun-Jul 2023 event. No KCC game in calendar 2022 was found, so 2022 stays open, not closed.

## Checks
1. No duplicate (scope,date,home,away,source_id); all dates in 2011-12-16..2026-12-15; scores numeric and ≥0. normalize.py
   asserts all three.
2. Row counts against expected season size: see the table above (Sikkim 2017 complete 28/28).
3. Cross-checks (crosscheck.csv):
   - goalie365 against Sikkim Express (independent), 2017: 3/3 games agree (date by weekday rule, pair, score).
   - Final points: 5/8 clubs agree. **Disagreement**: Sikkim Express gives Aakraman 10, Sikkim Police 5 and Pakyong 3.
     The goalie365 rows give 7, 8 and 6. Sikkim Express's table totals 75 points; the rows total 78. No single swapped result
     explains this, so it may be awarded or deducted points, or a reporting error. The rows were not changed. It is listed in
     conflicts.csv.
   - goalie365 2018 list against the independent nenow rows admitted by soccer_r6: 2/2 agree.
   - goalie365 list against its own match-centre pages: 25/25 agree.
   - goalie365 list against its own standings page after round 6: 8/8 clubs agree on P, W, D, L, GF, GA and points.
   - Ten captures of the list page: 55/56 games show the same score in every capture. The exception: Aakraman v Dzongri on
     25 Sep 2017 showed 2-1 on the evening of the match day and 5-2 in every later capture. Sikkim Express ("Aakraman FC,
     who defeated Dzongri FC 5-2 today") settles it as 5-2.
   - KCC: Flashscore against Khmer Times search text: ISI 3-1 Prey Veng agrees; the NagaWorld v Tiffy Army date (1 Jul)
     agrees.
4. Single-source scope-years: Sikkim 2014 (1 row); KCC 2023 (3 rows; Khmer Times confirms only one score). Sikkim 2017 is
   two-source for 3 games and for the champion.
5. Spot checks from my own knowledge: I cannot check Sikkim state-league or Cambodian pre-season results from memory. The
   sources' facts are consistent with RSSSF and Wikipedia, which list 2014 Sikkim Himalayan and 2016 Aakraman as champions.

## Suspicious / for the owner
- **2017 champion name**: goalie365 and Sikkim Express both say Royal United Sikkim FC (unbeaten, 19 pts). RSSSF and
  Wikipedia list "United Sikkim FC" (Bhaichung Bhutia's club) as 2017 champion. They may have mixed up the two clubs.
- **2016 champion**: Sikkim Express (26 Sep 2017) calls Aakraman FC the "2016 champions". This agrees with Wikipedia
  against RSSSF's "Ashish Pachori FC".
- **2017 final table**: the points disagreement above.
- **Extra data outside my rows**: extra_outside_scope.csv holds all 28 dated 2018 games from goalie365. soccer_r6 holds
  only 2 rows for Sikkim 2018, and both agree with these. They are not in matches.csv because 2018 is not my row. The
  owner may want to admit them.
