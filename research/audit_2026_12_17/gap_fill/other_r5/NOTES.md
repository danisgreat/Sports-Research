# other_r5: fifth-pass gap fill for Baseball/CPBL 2012-2014 and Tennis/UTR PTT Clemson Men 2011-2026 (17 Dec 2026)

Rows assigned (OPEN_AFTER_R4.csv): Baseball/CPBL 2012, 2013, 2014 and Tennis/UTR PTT Clemson Men 2011-2026 (19 scope-years).
Earlier passes read first: other_r4 (Flashscore CPBL 2015-2019; CPBL 2012-2014 NO_SOURCE; UTR NO_SOURCE) and tennis_r2.
No earlier other_r5 files existed. Nothing was committed. Nothing from the owner's memory notes was used.

Result: 124 rows in the private matches.csv (14 CPBL, 110 tennis). 5 scope-years have rows, all of them PARTIAL
(CPBL 2012, 2013, 2014 Taiwan Series only; UTR Clemson 2025, 2026). 14 scope-years (UTR 2011-2024) are closed as
COMPETITION_NOT_HELD, with evidence. still_open.csv lists all 19 rows with reasons.

## Sources
| source_id | type | what | used for |
|---|---|---|---|
| `zhwiki_taiwan_series` | secondary, CC BY-SA 4.0 | zh.wikipedia wikitext (one API call): 2012/2013/2014年台灣大賽 per-game line scores with dates; 中華職棒23/24/25年 season pages | CPBL rows (game pages); season pages = internal cross-check |
| `scores24` | secondary (aggregator of Sportradar data), TERMS_OF_SITE | scores24.live server-rendered pages. The group-standings page embeds every group match (slug, UTC start time, set scores, status). The league overview embeds the last 5 finished matches. One match page (P-077). | tennis rows |
| `statshub_xcheck` | secondary, TERMS_OF_SITE | statshub.sportradar.com match pages by Sportradar id (plain HTML) | cross-check only |
| `utr_api` | original, TERMS_OF_SITE | api.utrsports.net public event search + public event records (no login) | which years the Clemson PTT event existed; not results |

- scores24: only the dates, players, set scores, status and stage are read. The pages also show odds and an embedded
  API token. Neither was read, stored in matches.csv or used. The site's /rapi API was not called. The page
  `...standings?season=2025` is covered by robots `Disallow: /*?`, so it is flagged
  `robots_overridden_by_owner_2026-12-17` in sources.csv.
  **This session's permission classifier later refused a batch of further scores24 season and standings pages.** The
  batch was the 2025 Clemson Men 02 season, 2024 checks and Clemson Men 03. That refusal was respected: no other tool
  or route was used to get those pages, and capture.py does not request them.
- Tennis date = UTC date of the Sportradar start time (`date_basis=UTC`, endpoint `MATCH_DATE_UTC` / `MATCH_DATE_UTC_RET`,
  same convention as tennis_r2). Clemson is UTC-4, so a match starting after 20:00 local would carry the next day's
  date. That does not happen here: all 110 start times fall between 13:00Z and 23:59Z (09:00-19:59 local), so the UTC date
  equals the local date. P-077 starts at 16:50Z.
  The scores24 slug date sometimes differs from the start time (e.g. slug `25-04-2026-edwards...` starts 2026-04-24T13:40Z),
  so the start time is used, not the slug.
- Tennis row form: home = winner, away = loser, scores = sets won. The winner-first set score string is the second ` | `
  field of source_ref. Retirements are kept, with the sets as given and `ret.` appended. Cancelled matches
  (withdrawals; 30 unique) and walkovers (3) are excluded.
- Scope mapping: the repository scope "Tennis/UTR PTT Clemson Men" covers both Clemson men's tournaments. Sportradar
  calls them "UTR PTT Clemson Men 01" and "UTR PTT Clemson Men 02". UTR's own name for the 24-30 Aug 2026 event is
  "UTR Pro Fall Slam Clemson Men", and its stream page is utr-pfs-clemson-men-02-2026. The season column keeps the
  Sportradar label.
- CPBL team names are kept as Wikipedia writes them: Lamigo桃猿 = Lamigo Monkeys (Flashscore: Rakuten Monkeys),
  統一7-ELEVEn獅 = Uni-President Lions, 義大犀牛 = EDA Rhinos, 中信兄弟 = CTBC Brothers. In the line score the first row
  is the visiting team. Endpoint `FINAL_INCL_EXTRA`: 2013 game 4 went 11 innings, 9-2.

## Years the competitions existed
- UTR PTT Clemson Men: the four events are 6-12 Oct 2025, 28 Oct-1 Nov 2025, 21-24 Apr 2026 and 24-30 Aug 2026 (UTR
  event ids 315527, 315529, 343411, 368426, all marked "Event Completed"). Every earlier Clemson event in UTR's search
  is a college match or the 2021 Clemson Fall Open, not a UTR Pro Tennis Tour event. So 2011-2024 are COMPETITION_NOT_HELD.
  A web-search summary of a Clemson athletics page also called the October 2025 events the first UTR pro events hosted in
  Clemson. clemsontigers.com itself is not reachable from this session, so that page was not opened.
- CPBL was played every year. 2012-2014 each had 4 teams x 120 = 240 regular-season games (ldkrsi/cpbl-opendata
  standings: W+L+T = 120 per team) plus the Taiwan Series.

## Completeness (obtained vs expected)
- CPBL 2012: 5 of 5 Taiwan Series games (Lamigo 4-1 Uni-President); 0 of 240 regular season. PARTIAL.
- CPBL 2013: 4 of 4 TS (Uni-President 4-0 EDA); 0 of 240. PARTIAL.
- CPBL 2014: 5 of 5 TS (Lamigo 4-1 CTBC); 0 of 240. PARTIAL.
- UTR 2025: Clemson Men 01 2025 group stage 39 of 39 played (49 listed, 10 cancelled); playoffs (about 10-15) missing;
  the 28 Oct-1 Nov event is missing entirely (about 50-55 matches). PARTIAL.
- UTR 2026: Clemson Men 01 2026 groups 24 of 24 (4 groups of 4) plus 4 playoff; Clemson Men 02 2026 groups 40 of 40 played
  plus 3 playoff. The other playoff matches are missing (about 8-12 per event). PARTIAL.
  P-077 (Vincent Weaver vs Aryan Jit Singh, 2026-08-25): **filled**, Weaver won 6-2 6-3 (scores24 match page and
  statshub id 73932994 agree).

## Checks
1. No duplicate (scope,date,home,away,source_id); no pair meets twice on one day. 2. All dates in 2011-12-16..2026-12-15.
3. Scores are numeric and non-negative.
4. Cross-checks (crosscheck.csv): **24/24 agree, 0 disagree, conflicts.csv header only.**
   - CPBL: the 14 Taiwan Series games on the season pages agree with the game pages on date, sides and score, 14/14.
     Both are zh.wikipedia, so this is a consistency check, not an independent source. **All CPBL rows rest on a single source.**
   - Tennis: 10 statshub match pages agree with scores24 on date, players and sets, 10/10. Both render Sportradar data, so this
     checks parsing rather than the data itself. **All tennis rows rest on a single upstream (Sportradar)**, which is
     the UTR PTT official data partner.
   - Group win-loss tallies rebuilt from the rows match the standings table on scores24 (2026 Clemson Men 02, all
     4 groups). The only gap is that the standings leave out retirements: Patel's win by retirement over Chetewy Ungar.
5. Spot checks from knowledge and public reports: 2012 Lamigo won the TS 4-1 (OK); 2013 Uni-President swept EDA 4-0 (OK);
   2014 Lamigo beat the Brothers 4-1 (OK). Edoardo Chérié Lignière, reported as winning the first October 2025 Clemson
   event "6-0", is 4-0 in his group here, one win by retirement (OK so far; the 2 playoff wins are not in the data).
   P-077 date and players match the repository register (OK).

## Leads not usable / suspicious
- www.cpbl.com.tw now answers NOT FOUND to every path except "/", including its own CSS/JS bundles, both to a plain
  client and in headless Chromium. This looks like a site-side block on this egress. Earlier passes saw the same. en.cpbl.com.tw serves an
  anti-DDoS challenge (428).
- web.archive.org and archive.ph cannot be reached: the session egress closes the tunnel. archive.org's availability
  API does answer, and it shows snapshots exist (e.g. cpbl.com.tw 2026-12-02). zh.wikipedia's 2014 TS references cite
  archived old-site box pages (`cpbl.com.tw/games/box.html?...&pbyear=2014`). **If Wayback becomes reachable, the
  old-site schedule/box pages for 2012-2014 are the best route to the regular season.**
- wokeketm1/CPBL holds 2014 regular-season play-by-play text, 240 games keyed by official game number. It has no dates,
  and its score lines are typed in at least three formats with both team orders. It was not used: no date, and the score
  would have to be inferred.
- scores24/statshub data carry Sportradar ids. Clemson Men 02 2025 (28 Oct-1 Nov 2025) exists on scores24 as the 2025
  season of `l-utr-ptt-clemson-men-02-`. It was not fetched because of the permission refusal above.
