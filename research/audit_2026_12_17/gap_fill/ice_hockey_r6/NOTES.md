# Ice hockey gap fill, ice_hockey_r6 (17 December 2026)

Rows assigned: Ice Hockey/Finland U20 SM-sarja 2011, 2012 and the January-April part of 2013 (seasons 2011-12 and
2012-13 of the Nuorten SM-liiga, today's U20 SM-sarja). I read the ice_hockey_r5 NOTES/still_open first and did not
touch earlier folders. Nothing was committed. Private data: `~/sports_private_data/audit_20261217/gap_fill/ice_hockey_r6/`.

## Result

64 dated rows in the private `matches.csv`, all from `hockeyarchives` (secondary):

| Year | Rows | Dates | What | Expected | Status |
|---|---|---|---|---|---|
| 2011 (16-31 Dec) | 0 | | | probably one round (16-18 Dec) | still open, NO_SOURCE |
| 2012 | 28 | 2-27 Mar 2012 | the complete 2011-12 playoffs (QF 15, SF 8, bronze 1, final 4) | about 410 games in the calendar year | PARTIAL: playoffs only |
| 2013 (Jan-Apr) | 36 | 5 Mar - 1 Apr 2013 | the complete 2012-13 playoffs (preliminary round 6, QF 18, SF 7, bronze 1, final 4) | about 185 games | PARTIAL: playoffs only |

The competition was held in all three years. Season standings (16 teams, 48 games each) are in hockeyarchives and IHW
for both seasons, so nothing is closed as COMPETITION_NOT_HELD. The regular season of 2011-12 and 2012-13 (2 x 384
games) has no reachable dated source. That is the gap that remains: Jan-Feb 2012, Sep-Dec 2012, Jan-early Mar 2013 and
whatever was played 16-31 Dec 2011.

## Sources

- `hockeyarchives` (admitted). `www.hockeyarchives.info/Finjun2012.htm` and `Finjun2013.htm` ("Championnats juniors de
  Finlande"). The U20 SM-liiga section gives the standings and every playoff game in series order, with score, "a.p."
  (overtime) / "t.a.b." (shootout) and period scores. Each round heading lists the game days, e.g.
  "Quarts de finale (2, 3, 5, 7 et 9 mars 2012)". Game k of a series is dated with the k-th listed day, unless the line
  carries an explicit "[le 9 mars]" (6 rows). `source_ref` records which (`date_basis=round_list_pos<k>` or `bracket`).
  I checked this rule on seasons that already have federation data (below). Endpoints: FINAL_REG 49, FINAL_INCL_OT 12,
  FINAL_INCL_SO 3. As in r5's federation rows, the shootout winner is credited one goal.
  Left out: the promotion/relegation series ("karsinta", as r4/r5 did; private `skipped.csv` is empty because those
  lines are not parsed), and the I-Divisioona/Mestis and B/C junior sections.
  robots.txt disallows only /cgi-bin and /.well-known. Team names use the short club names that r5's federation rows use
  (HPK, Blues, Kärpät, ...).
- `hpk` (cross-check only). These are the HPK club site's WordPress posts from 1 Dec 2011 to 30 Apr 2013 (public REST API,
  `hpk.fi/wp-json/wp/v2/posts`). I took 16 playoff results whose final score and date are both stated in the club's posts:
  the score from a report, the date from the same report or from the club's published series schedule. Post ids are in
  `source_ref`. This includes "Muut Nuorten SM-liigan ottelut su 10.3.2013 Blues-Tappara 7-0 TPS-HIFK 2-3 Kärpät-Lukko 7-4".
  These rows are in private `crosscheck_only.csv` and are not admitted (they would duplicate hockeyarchives games).
  One rule here involves a judgement. Two rows (5 Mar 2012, 20 Mar 2012) take their date from a same-day post that says
  "today, Monday" or "Tuesday evening".
- `ihw` (cross-check only). International Hockey Wiki season pages give the playoff scores per series without dates, and
  the standings.

## Cross-checks (`crosscheck.csv`; `conflicts.csv` is empty)

- hpk vs hockeyarchives: 16/16 agree (exact date, home/away, score). The HPK report of 14 Mar 2013 says "4-4, HPK won
  the shootout". hockeyarchives has 5-4 t.a.b. I count that as agreement under the shootout convention.
- hockeyarchives vs IHW, 2011-12 and 2012-13: 61/61 playoff scores agree, series by series. IHW lists scores from the
  first-named team's view, and its 2011-12 page misspells "Blue Espoo". IHW leaves out the 2012-13 HPK-JYP quarter-final
  (3 games), so 61 of the 64 rows are compared. Standings are identical.
- Accuracy of hockeyarchives and of its date rule on later seasons: Finjun2014 and Finjun2015 (69 playoff games,
  2013-14 and 2014-15) were compared with the federation (leijonat) rows that ice_hockey_r5 admitted. 69/69 agree on
  home/away and score, all 69 on the exact date, including the position-dated games. For the comparison, Blues is
  matched to the federation's "K-Espoo", the club's later name.

Single-source note: the admitted rows rest on one source (hockeyarchives), as the round-5 rule allows. Of them, 16 are
independently confirmed with exact dates by HPK, and all 64 scores are confirmed by IHW, which has no dates.

## Checks (`verify.py`)

No duplicate (scope, date, home, away, source_id). All dates in the window. Scores are whole numbers. No level scores.
Every OT/SO game has a 1-goal margin. Counts per round match the series lengths that IHW lists.
Spot checks from my own knowledge: HIFK won the 2012 Finnish U20 title over Jokerit, with HPK third (data: final 3-1 to
HIFK, bronze game KalPa 3-5 HPK). HPK won its first U20 title in 2013 over Blues (data: final 3-1 to HPK, decided
1 Apr 2013 in Espoo, 1-4), with Juuse Saros in goal. Lukko took the 2013 bronze (data: TPS 1-3 Lukko). No mismatch.

## What was tried for the regular seasons (nothing worked around)

- tulospalvelu.leijonat.fi: `helpers/getlevels` and `helpers/getgames` (by date, district -1/0) return `[]` for seasons
  2012 and 2013. The first season it serves is 2013-14 (as r5 found).
- leijonat.fi: Cloudflare "Just a moment" challenge (403). The federation published per-round reports there (e.g. item
  5022 "Nuorten SM-liigan avauksessa hattutemppuja", 2012-13). Those would be the best source, but the challenge was not
  passed and no other copy was found.
- web.archive.org: the TLS handshake is reset through the session proxy (5 tries, also with HTTP/1.1). archive.org's
  availability API answers and lists snapshots of `tilastopalvelu.fi/ih/` (26 Sep 2013) and `finhockey.fi/tulospalvelu/`,
  which are the most promising leads if the Wayback Machine becomes reachable. A search result also showed an
  alternative Wayback hostname (webcf.waybackmachine.org). I did not use it, because reaching the same blocked service
  under another name would be getting round the block. The owner/coordinator may decide otherwise.
- Common Crawl: index.commoncrawl.org answered for tilastopalvelu.fi (2013-2015 crawls: only Joomla page shells; one
  WARC record read from data.commoncrawl.org shows the schedule is loaded by JavaScript, so there is no game data) and for
  finhockey.fi (2013-48: no junior result pages). Queries for leijonat.fi and jatkoaika.com prefixes returned 504 or
  timed out repeatedly.
- arquivo.pt CDX: tilastopalvelu.fi 33 captures (2022-2025, mostly 404s); leijonat.fi has almost no junior-league pages,
  and none from 2011-2013.
- scores24.live (as asked): robots.txt disallows old match/date pages and the anthropic-ai agent. I read three
  pages under the owner's robots-advisory order. The Finland list has "U20 SM Sarja" (l-u20-sm-sarja-73), whose page
  holds only season 2026-27 (`seasons: []`). The date page for 14 Jan 2012 has no server-rendered games. Its data comes
  from an API that needs a page token, which was not used. So scores24 gives nothing for these seasons.
- oddsportal / betexplorer: the U20 archives start at 2017-18 (betexplorer) or 2020-21 (oddsportal). Old season URLs
  return a generic page.
- eurohockey.com, eliteprospects.com, hockeydb.com, jatkoaika.com, xscores.com, sport-express.ru: 403.
  tilastopalvelu.fi does not resolve. fi.wikipedia API: 429.
- Newspapers and clubs: Kaleva's online A-Kärpät reports start in 2017. The Yle hits were senior-league items. Of the
  club sites, only HPK keeps 2011-2013 posts behind a public WordPress API. Ässät has senior posts only. Ilves, Lukko,
  HIFK, Sport and K-Espoo have none from that period. The other clubs' sites have no WordPress API or redirect away.

## Files

Repo: `capture.py` (re-runnable; cached files are never re-fetched; writes `raw/receipts.csv`), `normalize.py`,
`verify.py`, `sources.csv`, `coverage.csv`, `crosscheck.csv`, `conflicts.csv` (header only), `still_open.csv`, this file.
Private: `matches.csv` (64), `crosscheck_only.csv` (16 HPK rows + 69 hockeyarchives 2013-14/2014-15 rows),
`skipped.csv` (empty), `raw/` (hockeyarchives, hpk, ihw, plus probe evidence in arquivo_cdx, cc_index, cc_warc, kaleva).
Probe fetches made by hand before `capture.py` existed are not in `receipts.csv`. Their cached files and sha256s are
covered by the `probes` line of `sources.csv`.
