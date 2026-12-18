# Ice hockey gap fill, fifth pass (ice_hockey_r5), 17 December 2026

Rows assigned: Jastar Hokei Ligasy 2011-2026, Finland U20 SM-sarja 2011-2016, Kazakhstan Pro Hokei Ligasy 2011-2012,
Latvia Premjerliga 2011 (26 scope-years). I read the r1 (`ice_hockey`) and r4 (`ice_hockey_r4`) NOTES/still_open first
and did not touch those folders. Nothing was committed.

Result: 3,882 dated rows in the private `matches.csv`:

| Scope | Years filled | Source | Rows |
|---|---|---|---|
| Jastar Hokei Ligasy | 2020 (from 6 Nov 2020, the first game), 2021-2025, 2026 (to 15 Dec) | jas_ligasy (official league site) | 2,003 |
| Finland U20 SM-sarja | 2014, 2015, 2016; 2013 partial (Sep-Dec only) | leijonat (federation results service) | 1,557 |
| Kazakhstan Pro Hokei Ligasy | 2011 (16-31 Dec, 18 games), 2012 | shaiba (shaiba.kz) | 314 |
| Latvia Premjerliga | 2011 (16-31 Dec, 8 games) | lhf (federation site) | 8 |

Closed as not held: Jastar Hokei Ligasy 2011-2019 (see below, with a caveat for 2014-2019).
Still open: Finland U20 2011 and 2012 (NO_SOURCE), and Jan-Apr 2013 (the 2013 row is partial).

## What "Jastar Hokei Ligasy" is, and when it existed

- It is Kazakhstan's national youth (U20) championship, run by the Kazakhstan Hockey Federation on jas.ligasy.kz
  (the repository's own P-702 card is a game from it: Aktobe U20 v Torpedo U20, 22 Nov 2026).
- The official site's tournament menu starts at "JASTAR HOKEI LIGASY 2020-2021" (tournament id 2; asking for id 1
  returns the current season). Its first game is #1, 6 Nov 2020, Barys 5-3 Astana. The federation announced the name on
  5 Aug 2020 (Kazinform a3680207: the national youth and women's championships "will be called JASTAR HOKEI LIGASY and
  QYZDAR HOKEI LIGASY").
- On 11 Jun 2014 (Kazinform a2667476) the clubs only asked for a U21 youth league to be created "from next season".
  So 2011-2013 are COMPETITION_NOT_HELD.
- 2014-2019: closed as COMPETITION_NOT_HELD under this name, with an honest caveat. The 2020 wording ("championships
  ... will be called") suggests that a national youth championship already existed under another name, and one was
  planned from 2014-15. I found no source for such a predecessor: the official site and pro.ligasy.kz start at 2020-21,
  shaiba.kz lists no youth games before Nov 2020 (7 dates probed, 2014-2020), icehockey.kz's calendar holds only
  children's events, Flashscore has no Kazakh youth league, and eliteprospects/eurohockey answer 403.
  If the coordinator treats a predecessor as the same scope, these 6 years are NO_SOURCE rather than not held.
- The league's cup ("Jastar Qazaqstan Kubogi", "Кубок Казахстана") is a separate competition and was left out.

## Sources

- `jas_ligasy` (original). One schedule page per season, 7 pages. Each row has game number, local date, time,
  home, away and score; a suffix marks overtime (ОТ) or shootout (Б). Playoff rows have the round in the date cell
  (1/2 финала, Матч за 3-е место, Финал). robots.txt disallows only /admin. Left out (private `skipped.csv`): 37
  technical (forfeit) results marked ТЕХ., 3 games marked Отменён (cancelled), and future games.
  Completeness: every listed game with a score is read (e.g. 2020-21: 214 rows listed, 214 read).
- `leijonat` (original). tulospalvelu.leijonat.fi, the Finnish federation's results service. Its pages call public
  JSON helpers (`helpers/getlevels`, `serie/helpers/getsubseries`, `helpers/getgames`). These are plain GET requests
  with no key, and I used them the same way. The service has the level "Nuorten SM-Liiga" (the U20 league; renamed
  U20 SM-sarja in 2020) from season 2013-14. For 2011-12 and 2012-13, `getlevels` returns an empty list.
  Admitted: the main sub-series (including the in-season showcase tournaments, in which Red Bull Salzburg U20 played 12 games
  as a guest in 2016-17) and the playoffs. Left out: "karsinta" (qualification v Mestis clubs, 7 games), as r4 did.
  Date = the service's local game date. Team names = the service's short club names (the U20 teams of those clubs).
  - The service's period-goal summaries disagree with the final score in 13% of games. Most of these are shootouts,
    where the winning goal is not in the periods, or event lists with missing goals. The final-score field is the
    reliable one: it agrees with Flashscore in 445 of 446 games (see below).
  - 5 games are 5-0 official results whose period goals show a different on-ice game. These look like awarded
    (forfeit) results. They are kept out of matches.csv in private `awarded.csv`. The one disagreement with Flashscore
    is the same kind of game (2017-10-20 SaiPa v Jukurit: federation 5-0, Flashscore 6-3, periods 6-3).
  - One playoff entry of 17 Mar 2016 (KalPa v Tappara, "vk jatkoerä") is a tie-break shootout after a two-game
    quarter-final. It shares a key with the real game of that day and sits in private `same_day_repeat_games.csv`.
    One level playoff result (15 Mar 2016 HPK 1-1 TPS, first leg of a two-game tie) is real and kept.
- `lhf` (original). The Latvian federation site still holds the 2011-12 "Latvijas virslīgas hokeja čempionāts" games
  table (`/lv/turniri/latvijas-virsligas-hokeja-cempionats/2011-2012/speles`). It is the top league, called
  Premjerlīga by hockeyarchives, and the predecessor of the Optibet league that r4 mapped. The table has 180 rows,
  each with an explicit date, venue and score ("PSM" = after shootout). One club's name is blank at the source
  (36 games, home rink Jelgavas ledus halle). Its season record (20-2-0-14, 173-158) is identical to Zemgale
  Jelgava's line in hockeyarchives.info, so the rows name it "Zemgale Jelgava" and say so in `source_ref`. Two games are skipped: #165 shown as "0:U" (not played or annulled) and
  #144 Elektrēnu Energija v Dinamo Juniors, shown as 0:0 with the placeholder date 17.12.2026.
- `shaiba` (secondary; Kazakh hockey news and results site). The site's matches page loads each day's games
  by POSTing `date=YYYY-MM-DD` to `/proligasy/ajax_get_games_by_date`. Without the standard `X-Requested-With:
  XMLHttpRequest` header (the one jQuery adds) the route answers 404. I sent that header and nothing else: no key, token or cookie.
  Please review this if you read the rules strictly. robots.txt does not disallow the path. 764 daily lists were fetched
  (1 Sep 2011 - 31 Dec 2013, plus Oct 2025 for cross-checks). Only games labelled "Чемпионат Казахстана" are used. Two VHL play-off games
  of Saryarka v Molot-Prikamye (Mar 2013) carry that label wrongly. They are dropped by a rule: a club must have at
  least 10 labelled games in the season. One 0-0 game marked as decided by shootout (6 Nov 2012, Beibarys v Arlan) is
  skipped, because its winner is not credited in the score. Team names = shaiba's Russian name + city.
- Evidence/cross-check only: hockeyarchives.info (season pages), en/ru Wikipedia season pages (standings only, no
  dated games), Kazinform articles, pro.ligasy.kz, icehockey.kz.

## Blocked or empty (nothing worked around)

eliteprospects.com, eurohockey.com, leijonat.fi, finhockey.fi, jatkoaika.com, sport-express.ru, hockeydb.com and
sofascore.com answer 403. championat.com shows a login redirect. ru.wikipedia's API answered 429 (other agents), so I
fetched only one plain page. tilastopalvelu.fi does not answer. web.archive.org: the session proxy closes the tunnel
("ws_closed_mid_exchange", 4 tries), although archive.org's availability API answers. A snapshot of
icehockey.kz from Jun 2012 exists, but I could not read it. That is the most promising lead for Finland 2011-2012
(old tilastopalvelu.fi pages) and for any Kazakh youth predecessor league.

## Cross-checks (`crosscheck.csv`, disagreements in `conflicts.csv`)

- leijonat vs Flashscore (r4 rows in combined.csv), Finland U20 2017-18: 445/446 agree (date within 1 day, both
  clubs, score). The one difference is the awarded game above. 90 unmatched are the "Alempi jatkosarja" stage, which r4 kept out.
- shaiba vs Flashscore (r4 rows), Kazakhstan Sep-Dec 2013: 179/180 agree. The one difference: shaiba has 28 Sep 2013
  Arystan 4-6 Arlan, while Flashscore has 29 Sep (UTC) Temirtau 1-2 Kokshetau. These are probably two different games of a back-to-back pair. Oct 2025: 24/24 agree.
- shaiba vs hockeyarchives.info playoff lists 2011-12 and 2012-13: 68/68 games agree on clubs and score, with the
  shaiba date inside the dates hockeyarchives lists for the round.
- shaiba regular season 2012-13 aggregated per club vs the hockeyarchives table: 267 of 270 games present (plus the skipped
  0-0 game). Several clubs' goals for and against are identical (Arystan 194-141, Barys-2 151-164, HK Astana 152-172, Irtysh 177-104).
- jas_ligasy vs shaiba youth games, Oct 2025: 71/71 agree. The repository's settled event P-702 (Aktobe U20 6-3
  Torpedo U20, 22 Nov 2026, regulation) is in the data with the same score and endpoint.
- lhf 2011-12 vs hockeyarchives standings: 5 of 10 clubs have identical records (W, OT/SO W, OT/SO L, L, GF, GA). The other 5
  differ by a few games, about three. Both clubs of the two skipped games (Elektrenai and Dinamo Juniors) are among the five, so hockeyarchives
  probably counts those games with scores. 7 of the 8
  admitted December 2011 games involve at least one club whose season record matches exactly. The eighth
  (21 Dec 2011 Dinamo Juniors 7-4 Ozolnieki) has no such support.

Single-source scope-years: all of them are admitted on one source each (round-5 rule). The cross-checks above measure
each source on overlapping seasons, but my exact years are not double-sourced, except the Kazakhstan 2012 playoffs (hockeyarchives).

## Completeness

- Jastar: every scored game the official site lists. Club totals per season vary (e.g. 42-48 in 2021-22) because of
  forfeits, cancellations and an unbalanced schedule. 2026 runs to 15 Dec (the 2026-27 season is in progress).
- Finland U20: 2013-14 382 regular + 34 playoff, 2014-15 383 + 35, 2015-16 424 + 26, 2016-17 437 + 36. Clubs have
  47-50 regular games each (balanced, apart from the awarded games removed). Years 2014-2016 look complete. 2013 holds only Sep-Dec.
- Kazakhstan: season 2011-12 has 301 games in shaiba (1 Sep 2011 - 26 Apr 2012). The standings give 272 regular games and the
  playoffs have 32, so about 99% are present. Season 2012-13 has 303 games (about 270 + 36). Dec 16-31 2011 has 18 games and 2012 has 296, so both look essentially complete.
- Latvia: the 8 games of 17-29 Dec 2011 are all the games the federation table lists for those days.

## Extra rows not on my open list (private `extra_not_in_open.csv`, 404 rows; same sources and rules)

These rows would complete earlier partial years. Finland U20 Jan-Apr 2017 (200 rows, season 2016-17; r4 had 2017
from Aug only). Kazakhstan Jan-Apr 2013 (129 rows, incl. the 2013 playoffs; r4 had 2013 from Sep only). Latvia
Jan-Mar 2012 regular season (75 rows; r4 had 2012 from Sep only; 2012 playoffs not parsed). The coordinator may admit them.

## Field meanings

`endpoint`: FINAL_REG, FINAL_INCL_OT, or FINAL_INCL_SO (the shootout winner is credited one goal; this is the case in all three sources:
the margin is always 1). `neutral` blank. `stage`: REG / PLAYOFF (Jastar: PLAYOFF:<round>); shaiba gives no stage,
so it is blank. Dates are each source's local date. `source_ref` holds the cached file and the row identity.

## Checks run (`verify.py`)

No duplicate (scope, date, home, away, source_id). All dates in the window. Scores whole and non-negative. One level
final (the real HPK-TPS first leg). Spot checks from memory: Beibarys won the 2012 Kazakh title, beating Irtysh 4-2 in the final
(data: final games 13-26 Apr 2012 agree). Irtysh won in 2013 over Beibarys 4-1 (data agree), with Arlan third (data:
Arlan beat Arystan in the bronze series) and Arlan top of the 2012-13 regular season (data agree). Liepājas Metalurgs won the Latvian
title in 2012. That is outside my rows, but consistent with hockeyarchives. I have no reliable memory of individual
Finnish U20 or Jastar results, so for those I rely on the measured cross-checks.

## Private files

`matches.csv`, `extra_not_in_open.csv`, `crosscheck_only.csv`, `outside_window.csv`, `skipped.csv`, `awarded.csv`,
`same_day_repeat_games.csv`, `unverified.csv` (header only), and `raw/` with `receipts.csv` (every request, status,
bytes, sha256). Scripts here: `fetch.py`, `capture.py`, `capture_shaiba.py`, `normalize.py`, `verify.py`, `make_sources.py`.
