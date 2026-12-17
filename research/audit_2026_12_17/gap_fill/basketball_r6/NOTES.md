# basketball_r6: sixth basketball pass (round 5 rules), 17 Dec 2026

I was assigned 19 scope-years:
- Finland Men's I Divisioona A 2011-2019
- Algeria Super Division 2011, 2012 and 2020
- China NBL 2015
- El Salvador LMB 2015-2019
- Women's international friendly 2011

**Result:**
- **203 dated rows** in `~/sports_private_data/audit_20261217/gap_fill/basketball_r6/matches.csv`.
- **7 scope-years now hold dated games:** Algeria 2012, China NBL 2015, and El Salvador 2015, 2016, 2017 and 2018. All are partial.
- **1 closed as not held:** Finland 2011.
- **11 still open** (`still_open.csv`): Finland 2012-2019, Algeria 2011 and 2020, El Salvador 2019, and the women's friendly 2011.

## scores24 (fetched as the owner asked)

I fetched the scores24.live basketball country, league and standings pages for all four countries. robots.txt disallows `/*?`; this was overridden under the owner's order. Odds were never read. Each league's season list is embedded in the page (`leaguesSeasons`):

| league | seasons on scores24 |
|---|---|
| Finland "1 Division" | 24/25 onward |
| China NBL | 2025 onward |
| El Salvador LMB | 2021-2024 |
| Algeria | none (empty lists) |

None of my years are covered, so **no rows come from scores24**. statshub.sportradar.com is the same upstream. Its Finland "1 Division" tournament page (id 35416) does not expose older seasons without the unauthorised feed, which I did not call.

## Sources used for rows

All three row sources are **secondary**: press reports, read and annotated by hand. Every scope-year rests on **one source**.

| source_id | what | rows |
|---|---|---|
| `colatino` | Diario Co Latino (San Salvador daily). Public WordPress JSON (`/wp-json/wp/v2/posts`). Detailed LMB round reports 2015-2016, a few for 2017-2018. | 164 |
| `algeriepatriotique` | Algérie Patriotique. Public WordPress JSON. Relays APS dispatches with full round results lists (home side first, often with the venue) and FABB programmes, Feb-Jun 2012. | 27 |
| `chinanews` | China News Service match reports for NBL 2015. Found through the site's daily scroll index (`/scroll-news/2015/MMDD/news.shtml`), which I read for every day from 2015-04-20 to 2015-10-10. | 12 |

### How rows were admitted

The same rules as basketball_r5 for press rows:

- **Date.** The game day must be stated: "anoche", "ayer", "el sábado", "la jornada del miércoles", "hier vendredi", "jouée mardi", "18日晚", "上周五晚", "前晚". The date is that day, counted back from the article's publication date. The phrase is quoted in `source_ref`.
  - One row uses a scheduled day: the 2017 Apertura final, game 1. The preview says "se jugará mañana en Izalco" and the result says "disputado entre semana en territorio izalqueño". `source_ref` says SCHEDULED DAY.
  - Two Algerian rounds take their day from the FABB programme plus a next-day result:
    - round 20: moved to "mardi 13 mars", results published 14 March;
    - round 25 catch-up: "jouée mardi", published that evening.
- **Home side.** The home side must be stated:
  - "en su propia cancha", "de visita", "a domicilio", "venció en casa";
  - a team's home town or gym (Zacamil = Denver-FAS, INJUVE = San Miguel, "en Izalco");
  - an Algerian federation list, which puts the home side first;
  - "主场" / "客场".

  **Many more Co Latino results have a stated day but no stated home side. They were not admitted** (roughly as many again as the admitted rows for 2015-2016). If the owner accepts report-order rows, they can be added from the cached articles.
- **Neutral games.** Three LMB finals games at the Gimnasio Nacional with split fan sectors, and three GS Pétroliers games moved to Aïn-Kebira or Cherchell during its huis-clos sanction, have `neutral=1`:
  - For the two Aïn-Kebira games, the press does not say which side was home. The designated home side is taken from the en.wikipedia 2011-12 matrix cell. Both scores agree with the matrix.
- **Score check.** `normalize.py` re-checks every admitted row against the cached article. The score pair must appear in the text of that article or of the companion article cited, and the date must fall 0-9 days before publication. 0 rows were rejected.
- **Endpoint.** `FINAL_INCL_OT` throughout. Press finals include overtime, and several rows say so in `source_ref`.

## Coverage and completeness (all partial)

| scope | year | rows | expected | assessment |
|---|---|---|---|---|
| Algeria Super Division | 2012 | 27 | Jan-May 2012 is about 12 rounds (~100 games) of the 16-team 2011-12 season, plus Oct-Dec 2012 of 2012-13 | partial: rounds 20, 23 and 25 (catch-up), plus single games |
| China NBL | 2015 | 12 | 9 teams, ~72 regular-season games plus play-offs (season 18 Jul - Sep 2015) | partial |
| El Salvador LMB | 2015 | 77 | Apertura (Mar-Jun, 12+ teams) plus Clausura (Sep-Dec, 16 teams, 240 regular-season games) plus play-offs | partial, ~15-20% |
| El Salvador LMB | 2016 | 85 | Apertura plus Clausura, similar size | partial, ~20% |
| El Salvador LMB | 2017 | 1 | | token: Apertura final, game 1 |
| El Salvador LMB | 2018 | 1 | | token: Apertura final, game 5 (neutral) |

## Closed and open (details in `still_open.csv`)

### Finland 2011: COMPETITION_NOT_HELD

fi.wikipedia states that the I-divisioona was split into A and B divisions for 2012-13. The 16-31 Dec 2011 window belongs to the undivided 2011-12 I-divisioona. If the coordinator counts the predecessor as the same scope, 2011 is NO_SOURCE instead.

### Finland 2012-2019: open

**Tried this pass, nothing usable:**
- scores24, statshub and betexplorer (archives start 2020-21 or later);
- livescore.mobi (recent games only);
- scoutbasketball.com: its "Finland Division A (2nd div)" season pages (2007-08 onward) list rosters only, with "No games recorded";
- bbstat.kapsi.fi (regional lower divisions only);
- the Genius Sports FBAA hosted pages (empty);
- fi.wikipedia season pages (standings only);
- club websites (no archive found).

**Blocked, not worked around:**
- web.archive.org and index.commoncrawl.org reset the TLS handshake;
- archive.ph closed the tunnel;
- arquivo.pt answered 503;
- eurobasket and proballers answered 403;
- RealGM answered a Cloudflare 403.

### Other open scope-years

- **Algeria 2011 and 2020:** no league report in any searchable Algerian archive for 16-31 Dec 2011 or Jan-Mar 2020.
- **El Salvador 2019:** the only 2019 reports (lapagina, Nov-Dec) do not state the game day, or do not state the home side.
- **Women's friendly 2011:** no game found. Absence is not provable.

## Cross-checks

### Algeria 2012 against the en.wikipedia 2011-12 matrix

The matrix comes from basketball_r5's private `undated.csv`. It is undated, so I compared home, away and score only.

- **25 of 27 agree.** This includes the two Aïn-Kebira games, which agree once their home side is taken from the matrix.
- **2 disagree** (`conflicts.csv`, not settled):
  - 13 Mar 2012, CSMC v GSP: 81-75 in the press, 81-76 in the matrix.
  - 2 Jun 2012, WAB v GSP: the press says GSP won 76-68 at Boufarik; the matrix cell reads 76-68 to WAB.
- The name mapping is in `crosscheck.py`. One mapping is not a plain spelling difference: TBB Blida = ASM Blida, taken from the matching pairs.

### El Salvador finals against the en.wikipedia LMB titles list

All consistent:
- Águila won the 2015 Apertura.
- FAS-Denver won the 2015 Clausura (game 1 here: Denver won 84-72 at Santa Tecla).
- Brujos won the 2016 Apertura (game 3 here: 79-77).
- Santa Tecla won the 2016 Clausura (game 1 here: 94-86).
- Brujos won the 2017 Apertura 2-0 over Metapán (game 1 here: 90-88).
- Brujos won the 2018 Apertura 3-2 over Halcones (game 5 here: 78-76).

The wiki infobox says the league was "founded 2017", but its own titles list includes the 2015-16 titles, and Co Latino calls the 2015-16 competition "Liga Mayor de Baloncesto (LMB)".

### China 2015

There are no earlier-pass rows for 2015, so there is nothing to compare against. The internal consistency checks agree:
- The round-16 date (30 Aug) appears in two separate reports ("昨晚" on 31 Aug, "前晚" on 1 Sep).
- The 16 Sep semi-final is stated in two reports.

### Disagreements inside Co Latino

The paper disagrees with itself in 4 places. Those games were not admitted and are listed in `conflicts.csv`:
- the 2016 Clausura semi-final, game 2;
- the 2016 Clausura final, game 2;
- Brujos v San Miguel, 13 Nov 2016;
- Santa Tecla v Canarios, semi-final game 1, 1 Jun 2016.

## Checks

1. **Duplicates:** none on (scope, date, home, away, source_id).
2. **Window:** every date is inside 2011-12-16..2026-12-15.
3. **Scores:** all numeric and not negative. No team plays twice on one day, and no game has the same team on both sides.
4. **Completeness:** see the table above. Every filled year is partial.
5. **Spot checks from my own knowledge:**
   - GS Pétroliers were the 2011-12 Algerian champions (crowned 29 May 2012, as reported).
   - The 2015 NBL opened in Lhasa at 3,658 m (Lhasa 53-32 Nanjing Military Region).
   - Shaanxi Xinda led the 2015 final 2-0 after game 2 (88-81 at Anhui).
   - The El Salvador champions match the en.wikipedia list (above).

   I found no mismatch, but these checks are coarse.

## Files

**Repository:**
- `capture.py`: the cached fetcher (wpsearch, wpfetch, cnscroll, get). It lists everything that was run and every blocked host.
- `sv_annotations.csv`, `dz_annotations.csv`, `cn_annotations.csv`: one line per admitted game, with the exact date and home phrases.
- `normalize.py`: annotations plus raw cache to `matches.csv`, with verification.
- `checks.py`, `crosscheck.py`, `make_sources.py`.
- `sources.csv`, `coverage.csv`, `crosscheck.csv`, `conflicts.csv`, `still_open.csv`, `NOTES.md`.

**Private:** `raw/`, which holds:
- scores24, statshub, s365, svnews, dznews, china, fiwiki, enwiki, scoutbb, bbstat, gsa, thesportsorg, genius_fbaa and lsmobi pages;
- `receipts.csv`.

Plus `matches.csv` (203 rows) and `rejected.csv` (empty).
