# basketball_r5b: round 5 gap fill (17 Dec 2026)

Rows assigned: Czech women's 1. liga 2011-2023, Finland Men's I Divisioona A 2011-2019, Lithuania NKL 2011-2015,
EuroLeague Women Qualifiers 2011-2016, Women's international friendly 2011 (34 scope-years).

**Result: 18 scope-years filled (3,027 rows), 6 closed as COMPETITION_NOT_HELD, 10 still open.**

## Sources

| source_id | what | type | used for |
|---|---|---|---|
| `cbf` | Czech Basketball Federation results pages, `https://cz.basketball/soutez/<id>?p=<phase>` (the season chooser goes back to 1998/99). Each phase page lists every game: date and time, home and away, final score, quarter scores, match id. | original (official) | Czech women's 1. liga 2011-2023 |
| `nkl` | NKL official site, `https://nkl.lt/nkl-tvarkarastis/?season=<N>`. The page carries the whole season's game list as JSON (date, teams, score, stage, round, match id). Season N = N/N+1. | original (official) | Lithuania NKL 2011-2015 |
| `wikipedia` | en: EuroLeague Women 2011-12 to 2017-18; lt: NKL main article and 2013-14 to 2015-16 season pages; fi: I-divisioona 2014-15 and 2015-16 | secondary | Evidence only (not-held years, one team name, spot checks). No rows come from it. |

Both sites have robots.txt `Crawl-delay: 10` and no Disallow on these paths. The crawl delay is advisory under the owner's order. Pages were
fetched one at a time, every 3 s (cbf) and 5 s (nkl), with UA `sports-research-gapfill/1.0`. Everything is cached in `raw/` with receipts.

## Scope mapping

- **Czech women's 1. liga.** I kept round 4's mapping to the second tier. On cz.basketball this is the women's `1. liga` (named `1. liga žen` from
  2023/24), listed after the women's top league (`Ženská basketbalová liga` / ŽBL). Every page title reads "Ženy - 1. liga". All phases are
  included: základní část → REG, play-off → PLAYOFF, play-out → PLAYOUT, final4 → FINAL4.
- **Lithuania NKL.** Every stage of the season page is included: Reguliarusis sezonas → REG; Antrasis etapas → REG2 (the second group stage in 2011-12, 2014-15 and 2015-16);
  Atkrintamosios varžybos → PLAYOFF; Finalo ketvertas → FINAL4.
- `endpoint=FINAL_INCL_OT`: both sites give the official final result. Neither page marks overtime.
- `date` is the local date the official site gives (CZ or LT). `neutral` is left blank.

## Coverage and completeness (calendar years)

| scope | year | rows | complete? |
|---|---|---|---|
| Czech women's 1. liga | 2011 | 12 | Complete for 16-31 Dec 2011 (games on 17-18 Dec). |
| | 2012-2019 | 155-177 a year | Complete. Every 2011/12-2018/19 season has its 132 regular-season games plus all play-off and play-out games. Missing: 7 forfeits that the source lists without a date (see below). |
| | 2020 | 66 | Complete as played. 2019/20 stopped after 1 Mar 2020 (COVID), and its play-offs and play-outs are listed but were never played. 2020/21 stopped after 18 games (4 Oct 2020). |
| | 2021 | 63 | Complete as played. No games in Jan-Aug 2021, because 2020/21 was abandoned. Sep-Dec are from 2021/22. |
| | 2022, 2023 | 156, 145 | Complete. |
| Lithuania NKL | 2011 | 16 | Complete for 16-31 Dec 2011. |
| | 2012-2015 | 399, 281, 282, 292 | Complete. Regular seasons match the round-robin sizes: 2012/13 306 (18 teams), 2013/14 210 (15 teams), 2014/15 and 2015/16 182 (14 teams) plus 84 second-stage games each. Play-offs are included. |

All filled scope-years rest on **one source**, the official league or federation site. See the cross-checks for how that source compares with Flashscore.

### Data caveats

- **NKL team names** are the names nkl.lt shows *today* for each team id, not the names used at the time. For example, the 2011-12 to 2014-15
  "Klaipėdos Neptūnas-II" played then as Nafta-Universitetas / Nafta-Uni-Akvaservis, and "Mažeikių M Basket" was "Mažeikiai". Every row is
  tagged `team_names_as_site_shows_now` in source_ref.
- **NKL team_id 882 has a blank name on nkl.lt** (101 rows, 2013-2015). Its regular-season record matches the Palangos „Palanga“ line
  of the lt.wikipedia season standings exactly in all three seasons:
  - 2013-14: 10-18, 2103:2313 (difference -210)
  - 2014-15: 13-13, 2001:1983
  - 2015-16: 15-11, 2010:2043

  Flashscore names the same team "BC Olimpas Palanga" in 2016-17. The third-place games also fit: Palanga is 4th in 2014-15 and 3rd in 2015-16.
  These rows say "Palangos Palanga" and give the evidence in source_ref (`*_name_from=lt.wikipedia ...`). Drop these 101 rows if a team named
  by matching standings is not acceptable.
- **CBF undated games.** Seven results scored 20:0 (forfeits) carry no date on the source ("Bude upřesněno"). They are in the private
  `undated.csv`, not in matches. Six dated 20:0 / 0:20 rows are flagged `note=possible_forfeit_score`.
- **Spec check 1.** Two (date, home, away) keys repeat, but these are real doubleheaders. The official match pages give two games on the same day:
  - 2015-03-07 Noem Arch Brno v UP Olomouc, at 10:00 and 19:00 (play-off rounds 1 and 2; zapas 191758 and 191762).
  - 2016-03-19 BA Sparta v BK Strakonice, at 13:00 and 14:30 (rounds 3 and 4; zapas 223495 and 223491).

  Both games of each pair are kept.
- Checks 2 and 3 pass: every date is inside the window, and every score is numeric and not negative.

## Cross-checks (`crosscheck.csv`, `conflicts.csv`)

The earlier passes hold Flashscore rows only for later seasons, so I also fetched the official pages of those seasons and compared them.
A game counts as compared when it pairs on date ±1 day and on team names. Scores are then compared, ignoring home/away order.

- CBF against Flashscore, Czech 2024/25 and 2025/26: **269 of 270 paired games agree (99.6%)**. One conflict: on 2026-03-29, Nusle v UP Olomouc
  is 96-34 on CBF and 94-34 on Flashscore. A third source was not checked, so neither score is picked. 22 CBF games found no pair: they are all
  Bižu Lynx Jablonecko games, whose name does not match Flashscore's.
- NKL against Flashscore, 2016/17 and 2024/25: **597 of 597 paired games agree (100%)**. 53 games found no pair, because the names differ too much
  (old names versus current site names).
- The official-source accuracy is measured on these later seasons and is assumed to carry over to 2011-2015 (CBF) and 2011-2015 (NKL).

**Rows outside my assignment (not admitted).** Parsed in the private `xcheck_rows.csv` only:
- Czech Jan-May 2024: 84 games of 2023/24. Round 4 filled 2024 only for Sep-Dec.
- NKL Jan-Apr 2016: 148 games of 2015/16. Round 4 filled 2016 only for Sep-Dec.

They would complete those years if the coordinator wants them.

## Spot checks (check 5)

- **NKL** final series and third-place games against the lt.wikipedia medal list: all 5 agree.
  - 2011-12: Atletas beat Statyba in the final; Žalgiris-2 took third.
  - 2012-13: Mažeikiai beat Dzūkija 78-65 on 2013-04-14.
  - 2013-14: Mažeikiai beat Trakai.
  - 2014-15: Neptūnas-II (then Nafta-Uni-Akvaservis) beat Ežerūnas.
  - 2015-16: Sūduva beat Žalgiris-2; Palanga took third.
- **Czech 1. liga.** I do not know these results from memory. Beyond the Flashscore comparison above, the season structure was checked:
  132 regular-season games a season, and the 2019/20 and 2020/21 stoppages fall where expected.

## Closed and open

- **EuroLeague Women Qualifiers 2011-2016: COMPETITION_NOT_HELD** (en.wikipedia season pages).
  - 2011-12 to 2014-15 had no qualification round.
  - 2015-16 and 2016-17 each drew one qualifier, but neither was played: Brno withdrew (Avenida went through) and Conquero withdrew (Polkowice went through).
- **Finland I Divisioona A 2011-2019: still open.** The league was played every season, but:
  - The official service (tulospalvelu.basket.fi) starts with 2021-22.
  - The old basket.fi result pages are gone (404).
  - web.archive.org resets every connection in this session; this was not worked around.
  - eurobasket.com and Sofascore answer 403.
- **Women's international friendly 2011 (16-31 Dec): still open.** No dated game found, and absence is not provable.

## Files

Repository: capture.py (wrapper), capture_cbf.py, capture_nkl.py, capture_browser.js (exploration only), normalize.py, crosscheck.py,
checks_and_reports.py, sources.csv, coverage.csv, crosscheck.csv, conflicts.csv, still_open.csv, NOTES.md.
Private (`~/sports_private_data/audit_20261217/gap_fill/basketball_r5b/`): raw/{cbf,nkl,wiki,tulos,misc}/, matches.csv (3,027),
undated.csv (7), xcheck_rows.csv (1,174, not admitted).
