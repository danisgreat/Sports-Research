# Basketball gap-fill, fourth pass (Flashscore), 17 December 2026

Nothing was committed. Earlier basketball folders were read only. Raw pages, `matches.csv`, `unverified.csv`,
`extra_already_filled_years.csv`, receipts and logs are in `~/sports_private_data/audit_20261217/gap_fill/basketball_r4/`
(not in Git). Pipeline: `capture.py` (+ `capture_browser.js`) -> `normalize.py` -> `crosscheck.py` -> `finalize.py`.

## Result

- **13,031 admitted rows in 95 scope-years** (all were OPEN after pass 3), one source: `flashscore`, `source_type=secondary`.
- **3,521 more rows (Finland Korisliiga, 16 scope-years) are held in the private `unverified.csv`**, not admitted: the
  only comparator for that league agrees on 405 of 412 games (98.30%), just under the 98.5% gate. See "Held" below.
- 99 of the 194 OPEN scope-years stay open (`still_open.csv`): 16 Finland Korisliiga (held), 82 with no source, 1 with
  no game in the window.
- 10,799 further rows for scope-years an earlier pass had already (mostly partly) filled are in the private
  `extra_already_filled_years.csv`. They were used for the cross-check and are **not** in `matches.csv`. Most of those
  years hold play-offs only so far; this file has the full seasons if the owner wants them merged.

## How a Flashscore results page carries its data (learned first, then scripted)

- `https://www.flashscore.com/basketball/<country>/<league>/archive/` lists the seasons (plain HTML, a JSON list of
  `name` + `url`). `.../<league>-<season>/results/` is the season page.
- The season page's plain HTML embeds `cjs.initialFeeds['results']` = a `data:` string of records separated by `¬~`,
  fields `KEY÷value` separated by `¬`, followed by `allEventsCount: N` (the season's total).
  Header records: `ZA` = "COUNTRY: League - Stage". Game records: `AA` id, `AD` unix start time, `AC` status
  (3 finished, 10 finished after overtime), `AE`/`AF` home/away, `AG`/`AH` final score, `BA..BH` quarter scores,
  `BI`/`BJ` overtime points, `ER` round. No odds field is present in this feed and none is read.
- The plain HTML holds only the latest ~100 games. The rest come from the request the page makes when "Show more
  matches" is clicked (`global.flashscore.ninja/.../x/feed/tr_...`), which needs a header set by the page script.
  That request was **never made from my own script**: headless Chromium (default identity, no spoofing) loaded the
  page, clicked the button until it disappeared, and the answers the page itself received were saved as
  `<key>.feedN.txt`. Same record format.
- **Completeness is measured per season: unique game ids read vs `allEventsCount`. All 162 season pages: read = count
  (27,351+ finished games).** `season_completeness.csv` (private) has every pair.
- Access: 16 country pages + 21 archive pages by plain request (UA `sports-research-gapfill/1.0`, 2 s apart), 162
  season pages by browser, one page at a time, 2.5 s between clicks. Every answer was 200; no 403/429/challenge.
  robots.txt allows `/archive/` and `/results/`, so no robots override was needed for Flashscore.
  Three guessed archive paths answered 404 (China NBL, Algeria, El Salvador: the site does not carry them).
- One oddity: with one shared browser context the button stopped responding from the third page on; a fresh context
  per page fixed it. The page also tries to open live-push connections to `*.fsdatacentre.com`; the session proxy
  refuses that host and nothing was done about it (not needed for results).
- `site.api.espn.com`: only the basketball league list was read (one request). It carries NBA, G League, summer
  leagues, WNBA, college, FIBA World Cup, Olympics and the Australian NBL - none of the open scopes. No ESPN rows.

## Rules that matter for the rows

- **Date** = calendar date of the unix start time **in UTC** (`date_basis=UTC` in `source_ref`), for every scope
  **except Mexico LNBP, which uses the America/Mexico_City date**. Reason: LNBP evening tip-offs are after 00:00 UTC, so
  the UTC date is the day after the game and 91 pairs of back-to-back games collapsed onto one UTC date (they would
  have been dropped as duplicates). With the Mexico City date there are no collisions and all 31 games of the
  2017 play-offs match Wikipedia's dates exactly. This is a deliberate departure from the round-4 "write UTC" line;
  the unix time is in every `source_ref` if the owner prefers UTC.
- **Endpoint**: `FINAL_INCL_OT` (final score, overtime included when played). `source_ref` says `ot=1` (status 10 or
  overtime points present: 583 rows), `ot=0` (quarters sum to the final: 12,377) or `ot=0_by_status_no_period_scores`
  (71). Ten rows in the full set end level (`TIE_AS_SOURCE_GIVES`): eight two-leg qualifying games and two friendlies.
- **Scope mapping** only by the explicit stage header:
  - `EUROPE: Champions League - Qualification`, `- Qualification 1/2` -> Champions League Qualification. The main
    competition (2,096 games) is not a gap scope and is held out. `Qualification - Winners stage` (100 games) is
    Flashscore's label for the **January play-ins**, not a qualifying round: held out.
  - `EUROPE: Euroleague Women - Qualification` -> EuroLeague Women Qualifiers; other stages -> EuroLeague Women.
  - `CZECH REPUBLIC: 1. Liga Women` -> Czech women's 1. liga. This is the second tier (the repository card P-614 for
    this scope is ZBK KP Brno v Zabiny Brno B, and both B teams are in this Flashscore league). The top-tier `ZBL Women`
    was looked at and **not** mapped. One repository note calls the scope "(ZBL)"; if the owner means the top tier,
    these 364 rows belong to a different competition - please confirm.
  - Women's friendlies: only senior national teams. 219 games with an U-age team and 22 with a club, university or
    second selection (WNBA clubs, "Belarus 2", "Chinese Taipei Blue/White"...) are held out.
  - All-star games (9) and promotion play-offs (18) are held out; play-offs, winners/losers stages, play-in and
    relegation games under the league's own header are kept with their stage label.
- `home` is the first-listed side. `neutral` is blank everywhere (the feed does not say); friendlies, PBA and final
  fours are often at neutral sites.
- Team names are Flashscore's own (ASCII, women's sides end in " W").

## Cross-check (measured, `crosscheck.csv`; disagreements in `conflicts.csv`)

Names differ between sources, so a pairing is learnt from games that coincide on date/season and exact score (at least
2 games, 60% share); every game whose two teams are paired is then located **by teams** and its score compared.

| Basis | Compared | Agree | Disagree |
|---|---|---|---|
| A. Dated rows already admitted by earlier passes (date within 1 day + teams + score) | 1,705 | 1,703 (99.88%) | 2 |
| B. Wikipedia results grids from pass 3 (season + home + away + score, no dates) | 5,867 | 5,827 (99.32%) | 40 |
| C. Wikipedia two-leg tables, Champions League qualifying 2016-2019 (leg scores) | 146 | 145 (99.32%) | 1 |
| **All** | **7,718** | **7,675 (99.44%)** | 43 |

- A in detail: Israel v basket.co.il scrape 432/433; LKL 256/256; WNBL 165/165; EuroLeague Women 319/320; ABA 87/87;
  BBL 75/75; ACB 84/84; LBA 95/95; Greece 74/74; LNBP 31/31; PBA 58/58; ELW Qualifiers 23/23. 16 agreeing games sit one
  day apart (UTC date v local date). 32 agree with home and away swapped (28 PBA, neutral venue).
- 17 games of earlier sources were not found in Flashscore: 16 EuroLeague Women play-in games of February-March 2025
  and 2026 (Flashscore's season pages lack that round) and one 2014 LBA semi-final. So Flashscore's EuroLeague Women
  2024-25 and 2025-26 are not complete, although read = count.
- B/C disagreements are nearly all one-digit differences against a hand-typed grid; no third source, no winner picked.
- Gate per competition (private `gate_summary.csv`): PASSED (>= 98.5% on >= 30) for ABA, Champions League
  Qualification, Germany, Greece, Israel, LBA, ACB, LKL, LNBP, PBA, WNBL. **Finland Korisliiga 98.30% -> unverified.**
  EuroLeague Women Qualifiers: 23 of 23 (fewer than 30).
  **No comparator exists** for Lithuania NKL, Finland I Divisioona A, Czech women's 1. liga and Women's international
  friendly (5,497 admitted rows). They are admitted on the source-level figure above because Flashscore needed no
  robots override; they have **not** been checked game by game. Say so if they should be held instead.

## Held: Finland Korisliiga

7 of 412 grid results differ: five one-digit differences in 2014-15 (e.g. grid 81-86, Flashscore 81-85) and two
2021-22 results the Wikipedia grid shows as 40-0 / 0-40 forfeits where Flashscore has the played scores (64-83,
105-84). Without those two forfeits it would be 405/410 = 98.78%. I did not move the gate. The rows are complete
(14 to 287 a year, 2011-2026) and ready in `unverified.csv`.

## How complete each admitted scope-year looks (`coverage.csv`)

Every season was read in full by Flashscore's own count. Calendar years at the edge of a source's range are part-years.

| Scope | Years (rows) | Note |
|---|---|---|
| Mexico LNBP | 2011-2016, 2018-2026 (3,626) | Full seasons incl. play-offs. 2011 is 16-31 Dec only (34). |
| Lithuania NKL | 2016-2026 (3,297) | Archive starts 2016/17: 2016 is Sep-Dec only. 2026 to mid-Dec. |
| Finland Men's I Divisioona A | 2020-2026 (990) | Archive starts 2020/21: 2020 is autumn only (45). |
| Lithuania LKL | 2011, 2012, 2015, 2016, 2019, 2020 (896) | Full. 2011 = 12 games; 2020 = Jan-8 Mar (season stopped) + autumn. |
| Greek Basket League | 2011, 2013, 2014, 2018, 2019, 2020 (874) | Full. 2011 = 12 games. |
| Women's international friendly | 2012-2026 (846) | Whatever Flashscore lists; no way to know the true total. 2020 = 2 games. |
| LBA Serie A | 2011, 2012, 2013, 2020 (755) | Full. 2011 = 24 games. |
| ABA League | 2011, 2020, 2025, 2026 (620) | Full. 2011 = 14 games. |
| Germany Bundesliga | 2011, 2012 (369) | Full. 2011 = 28 games. |
| Czech women's 1. liga | 2024-2026 (364) | Archive starts 2024/25: 2024 is Sep-Dec only. |
| Champions League Qualification | 2016-2026 (287) | 12 to 48 a year, all qualifying-round games listed. |
| EuroLeague Women Qualifiers | 2017-2022 (34) | 2 to 8 a year. |
| PBA Governors' Cup | 2021 (26) | 8-26 Dec 2021, the part of the 2021 edition inside that year. |
| WNBL | 2011 (6), 2021 (14) | 16-31 Dec 2011; December 2021 (2021-22 season start). |
| Liga ACB / Israel Super League | 2011 (17 / 10) | 16-31 Dec 2011. |

## Checks

1. No duplicate (scope, date, home, away, source_id), also none reversed on the same day. 2. All dates in window.
3. Scores numeric, non-negative. 4. Counts above. 5. Spot checks from memory, all matching: Milano 74-67 Siena
   (2014-06-27, game 7); Bamberg 3-0 Ulm in the 2012 BBL final (98-72, 86-70, 97-95); Siena 4-1 Roma, June 2013;
   Panathinaikos 3-0 Olympiacos, June 2013; Maccabi Tel Aviv 87-77 Cedevita, ABA final 2012-04-30; Zalgiris 4-1
   Neptunas, 2016 LKL final; LKL 2019-20 ends 8 March 2020; PBA Governors' Cup 2021 opens 8 December 2021.
   Not checkable from memory: NKL, I Divisioona A, Czech 1. liga, LNBP regular seasons, friendlies.

## Still open (`still_open.csv`)

- NO_SOURCE, not on Flashscore or ESPN: Algeria Super Division, El Salvador LMB, China NBL (16 years each).
- NO_SOURCE, Flashscore archive starts later: Czech women's 1. liga 2011-2023, I Divisioona A 2011-2019, NKL 2011-2015,
  Women's friendly 2011, EuroLeague Women Qualifiers 2011-2016 (no qualification stage on those season pages).
- NO_MATCH_IN_WINDOW: EuroLeague Women 2011 (games on 14-15 Dec 2011, then 11 Jan 2012).
- HELD_UNVERIFIED: Finland Korisliiga 2011-2026.
