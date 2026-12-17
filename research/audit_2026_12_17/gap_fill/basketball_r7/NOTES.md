# basketball_r7: seventh pass (round 7 rules), 17 Dec 2026

I was assigned these rows:
- **Basketball/Finland Men's I Divisioona A**, 2012-2019 (8 scope-years).
- **Ice Hockey/Finland U20 SM-sarja**, 2011 (16-31 Dec 2011 only).

I read the NOTES and still_open files of basketball_r5b, basketball_r6, ice_hockey_r5 and ice_hockey_r6 first, and did not modify those folders.

## Result

- **1,052 dated rows** in `~/sports_private_data/audit_20261217/gap_fill/basketball_r7/matches.csv`:
  - 1,041 are basketball;
  - 11 are ice hockey.
- **All 9 assigned scope-years are filled.** Nothing is closed as not held. `still_open.csv` has only its header.

| scope | year | rows | first | last | assessment |
|---|---|---|---|---|---|
| Finland Men's I Divisioona A | 2012 | 56 | 2012-10-05 | 2012-12-16 | complete for Oct-Dec 2012 (2012-13 A division). Jan-Apr 2012 belonged to the undivided I-divisioona: see below |
| | 2013 | 121 | 2013-01-04 | 2013-12-16 | complete |
| | 2014 | 135 | 2014-01-05 | 2014-12-21 | complete |
| | 2015 | 140 | 2015-01-02 | 2015-12-20 | complete |
| | 2016 | 131 | 2016-01-03 | 2016-12-17 | complete |
| | 2017 | 152 | 2017-01-07 | 2017-12-17 | complete |
| | 2018 | 153 | 2018-01-05 | 2018-12-16 | complete |
| | 2019 | 153 | 2019-01-03 | 2019-12-20 | complete |
| Finland U20 SM-sarja | 2011 | 11 | 2011-12-16 | 2011-12-18 | complete as far as the source can show (caveat below) |

**The basketball seasons are complete.** Every regular season equals the round-robin size the format implies, and each season has all its play-off games:

| season | teams | format | regular season | play-offs |
|---|---|---|---|---|
| 2012-13 | 9 | triple round robin | 108 | 12 |
| 2013-14 | 8 | quadruple | 112 | 11 |
| 2014-15 | 9 | quadruple | 144 | 10 |
| 2015-16 | 8 | quadruple | 112 | 9 |
| 2016-17 | 10 | triple | 135 | 10 |
| 2017-18 | 12 | double | 132 | 25 |
| 2018-19 | 12 | double | 132 | 25 |

For 2019-20, Oct-Dec 2019 holds 64 games. That season stopped in March 2020 (COVID) with 125 of its 132 regular-season games played.

## Internet Archive (as asked): not usable from here

- **web.archive.org:** WebFetch refuses the host ("unable to fetch from web.archive.org"). From the container, the TLS connection is reset.
- **archive.org itself:** WebFetch reaches it. Its availability API timed out on the archive's side.
- **Other archives:** archive.ph is refused by WebFetch. The Library of Congress and UK web archives answered 403. index.commoncrawl.org gave 504s or empty replies (about 25 tries over 10 crawls).
- **arquivo.pt** works intermittently (some 503s). It holds:
  - almost no basket.fi result pages from 2012-2020;
  - one 2011-12 leijonat.fi junior item, which I use below.

I did not try alternative Wayback hostnames, because they would get round the tool's block. Better sources turned up anyway, on the live web.

## Sources

### `pena`: the admitted source for basketball (original, official)

This is the Finnish Basketball Federation's statistics service. The site's own "Tulokset" widget reads it through basket.fi's public REST proxy, `https://basket.fi/wp-json/basket/v1/pena-api/api/v1/...`. That proxy needs no key and no token: I found the paths in the site's public widget script, and the calls are the same ones the page makes.

- **Seasons.** The competition "Miesten I divisioona A" (public_id 4de55694-...) lists seasons back to 2001-02. Those up to 2023-24 come from Genius Sports / FIBA Organizer history.
- **Games.** For each game the endpoint `.../seasons/{season_public_id}/games` gives:
  - the start time in UTC;
  - team_a and team_b, with scores;
  - an overtime flag;
  - the arena;
  - the phase (regular/playoff).
- **Home side.** team_a is the home side. I checked this against the arenas: in 1,507 of 1,517 games (all seasons 2011-12 to 2020-21), team_a plays at one of its own regular arenas. The other 10 are alternate halls or one-off venues, mostly in the home city.
- **Date.** The UTC time is converted to the Europe/Helsinki local date (`date_basis=Europe/Helsinki_local`).
- **Endpoint.** `FINAL_INCL_OT`. The 57 games that went to overtime say `ot=1` in source_ref.
- **Left out:**
  - the 2012-13 B divisioona games that the same season file carries (B is its own scope);
  - "Miesten I divisioona A, karsinnat" (qualifiers, a separate competition);
  - the 2011-12 season (see below).
- **robots.txt** (Yoast) allows everything for `*`. I fetched sequentially, at about 1 request per second, with UA `sports-research-gapfill/1.0`.

### `bfi_wp`: federation news, cross-check only

basket.fi WordPress REST, category 11 "Miesten I divisioona A": 492 posts from 2012 to 2020, used to cross-check scores. No rows come from it.

### `urheilusuomi`: the admitted source for hockey (secondary)

UrheiluSuomi.com is a network of Finnish local sports news sites; robots.txt allows these pages.

- **Schedule pages.** Its team schedule pages, `otteluohjelma.asp?joukkueid=1571..1584&kausiid=168`, list the full 2011-12 Nuorten SM-liiga season for 14 of the 16 A-nuoret teams. Each listing gives date, time, home, away, score and a vl/ja flag:
  - vl = shootout → `FINAL_INCL_SO`;
  - ja = overtime → `FINAL_INCL_OT`;
  - no flag → `FINAL_REG`.
- **No pages for SaiPa A and Sport A.** I probed joukkueid 1560-1700 and found none. Their games against the other 14 teams appear on the opponents' pages. Only their 3 mutual games are missing, so 381 of the 384 regular-season games are listed.
- **Consistency.** A game listed on two team pages always agrees with itself.
- **Names.** Short club names, with " A" dropped (HPK, Kärpät, K-Vantaa, Blues, ...). This follows ice_hockey_r6.
- **Articles.** I also fetched articles 12700-12930 (14 Dec 2011 - 8 Jan 2012). None reports a junior game.

### `arquivo`: corroboration only

arquivo.pt capture (2024-11-02) of leijonat.fi item 5240, "Nuorten SM: Joulukuun pelaajat Oulusta!", dated 3 Jan 2012. It says Kärpät A played 7 games in December 2011, won the last 5 in a row, and would play next on Wednesday [4 Jan] in Kuopio, then away at Blues and HIFK that weekend. urheilusuomi has exactly that:
- 7 December games, the last five wins, including SaiPa-Kärpät 2-5 on 17 Dec and JYP-Kärpät 1-6 on 18 Dec;
- then KalPa-Kärpät on 4 Jan, Blues-Kärpät on 7 Jan and HIFK-Kärpät on 8 Jan.

## U20 2011: what the window holds

- There were games on 16, 17 and 18 Dec 2011: 1, 6 and 4 games, so 11 in all.
- No team page shows any game from 19 Dec to 3 Jan. That is the junior league's holiday break. Lukko's page, for example, goes from 11 Dec to 4 Jan.
- **Caveat:** the only games the source cannot show are Sport A v SaiPa A. SaiPa played on 17 and 18 Dec and Sport on 17 Dec, so a mutual game could only have been on 16 Dec or during the break. That is unlikely, but it cannot be excluded.

## Cross-checks (`crosscheck.csv`, `conflicts.csv`)

### Basketball

- **pena against Flashscore, 2020-21.** Flashscore rows were already admitted by basketball_r4. **155 of 155 games agree** on exact date, home side and score. This measures pena's accuracy on the first season both sources hold.
- **pena against the federation's own news posts, 2012-2019.** Of the 68 games whose score is printed in a post published 0-3 days later, 67 agree.
  - **The one conflict:** the 2018 final game 4 on 13 Apr 2018, Ura Basket v HBA-Märsky. The post says 106–97 (55–33); pena says 106-87.
  - pena's team box score is internally consistent: HBA quarters 23+10+24+30 = 87, the field goals and free throws sum to 87, and the half-time score of 55-33 is the post's own. It is probably a typo in the post, but no third source settles it. The pena row stays in matches.csv, and the conflict is listed.
  - 65 other posts name both teams but print no final score. They mostly give half-time or partial scores, and I did not count them.
- **Spot checks from my own knowledge:**
  - Tapiolan Honka won promotion in April 2013, with the final game decided in overtime (data: 66-65, `ot=1`, 26 Apr 2013).
  - Helsinki Seagulls won the 2014 Divari A final 3-1 over BC Nokia.
  - BC Nokia won in 2015 (71-64, 25 Apr 2015).
  - UU-Korihait won in 2016.
  - Espoo United won in 2017 (88-85, 8 Apr 2017).
  - Ura Basket won in 2018.

  All of these are consistent. These are coarse checks.

### Ice hockey

- **urheilusuomi against ice_hockey_r6's rows, 2011-12 play-offs.** That is the hockeyarchives rows r6 admitted plus its HPK club-post rows. **37 of 37 agree** on exact date, home/away and score.
- **Regular-season table.** I rebuilt each team's 48-game record from urheilusuomi and compared it with the final table in hockeyarchives Finjun2012 (W, OTW, OTL, L, GF, GA).
  - **5 of the 14 fully listed teams match exactly:** Jokerit, Blues, JYP, KalPa and TPS.
  - **9 differ slightly:** Ässät, HIFK, HPK, Kärpät, Pelicans, Ilves, Tappara, Lukko and K-Vantaa. Typical gaps are 1-3 goals. Ässät has one win/loss flip, and Ilves and K-Vantaa each have one regulation/overtime difference. So a handful of the source's 381 regular-season scores, roughly 1-2%, are wrong in either urheilusuomi or the table. I could not identify which games.
  - These are in conflicts.csv as season aggregates.
- **What this means for the 11 admitted rows.** Each row's source_ref carries a `corroboration=` tag:
  - **5 rows are corroborated:**
    - JYP-TPS, K-Vantaa-Blues and KalPa-TPS involve teams whose whole record matches the table;
    - SaiPa-Kärpät and JYP-Kärpät are confirmed by the leijonat December article (JYP-Kärpät also involves JYP, whose record matches).
  - **6 rows rest on urheilusuomi alone** (`corroboration=none(single source)`): K-Vantaa-HPK, HPK-Tappara, Sport-Ilves, Ässät-Pelicans, SaiPa-Tappara and Ässät-HIFK.

  If the coordinator wants only corroborated rows, filter on that tag.

## Rows held back (private files, not in matches.csv)

- **`predecessor_2011_12.csv`: 75 rows, 16 Dec 2011 - Mar 2012, pena.**
  - The federation files the 2011-12 season (12-team undivided I-divisioona, "Runkosarja 2011-12") under the same competition, "Miesten I divisioona A", with the whole lineage back to 2001-02.
  - basketball_r6 closed 2011 as COMPETITION_NOT_HELD (the A/B split came in 2012-13), and 2011 is not in my assignment, so I kept these rows out.
  - The 69 Jan-Mar 2012 rows could also count towards calendar 2012 if the coordinator treats the federation's lineage as the same scope. 2012 is already filled from Oct-Dec without them.
- **`xcheck_2020_21.csv`:** 216 pena rows for Jan-Mar 2020 and 2020-21. They were used only for the Flashscore cross-check; 2020 was not assigned to me.
- **`extra_u20_2012.csv`: 162 urheilusuomi rows for Jan-Mar 2012** (134 regular-season, 28 play-off). This is a lead for ice_hockey_r6's partial 2012: r6 holds only the 2012 play-offs.
  - The same site probably has the 2012-13 season under another `kausiid`. I did not fetch it, because it is not my row.
  - The error rate measured above applies to these rows too.
- **`u20_2011_12_all_games.csv`:** all 409 parsed games of 2011-12.

## Checks (all pass)

1. No duplicate (scope, date, home, away, source_id).
2. All dates are inside 2011-12-16..2026-12-15.
3. All scores are whole numbers and not negative. There are no tied basketball scores, no team plays twice on one day, and no game has the same team on both sides.
4. Completeness: see the coverage table above.
5. Spot checks: see the cross-checks above.

## Files

**Repository** (`research/audit_2026_12_17/gap_fill/basketball_r7/`):

| file | what it does |
|---|---|
| `capture.py` | cached, polite fetcher with receipts. Steps: `bfi_cat11`, `pena`, `us`, `us_teams`, `get` |
| `normalize.py` | raw cache → `matches.csv` and the private extras |
| `crosscheck.py` | pena against Flashscore |
| `crosscheck_posts.py` | pena against the basket.fi posts |
| `crosscheck_u20.py` | the U20 table check and the per-game check against r6 |
| `make_sources.py` | builds `sources.csv` |

Also `sources.csv`, `coverage.csv`, `crosscheck.csv`, `conflicts.csv`, `still_open.csv` (header only) and this file.

**Private:**
- `raw/`: pena, bfi_wp, urheilusuomi, arquivo, plus `receipts.csv`;
- `matches.csv`;
- `predecessor_2011_12.csv`, `xcheck_2020_21.csv`, `xcheck_detail.csv`, `xcheck_bfi_posts.csv`;
- `extra_u20_2012.csv`, `u20_2011_12_all_games.csv`, `xcheck_u20_table.csv`, `xcheck_u20_games.csv`.

Nothing was committed.
