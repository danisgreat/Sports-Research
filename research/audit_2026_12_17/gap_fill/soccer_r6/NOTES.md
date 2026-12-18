# soccer_r6 — fifth gap-fill pass (17 Dec 2026)

Rows assigned: Soccer/Sikkim SFA A Division S-League 2013-2018 and 2022; Soccer/Cambodia KCC Pre-Season Cup 2011-2025;
Soccer/Argentina Primera C Reserves 2011-2026 (38 scope-years). Earlier passes' NOTES.md/still_open.csv (soccer_r4, soccer_r5,
soccer_r5b) were read first and left untouched. Private data: `~/sports_private_data/audit_20261217/gap_fill/soccer_r6/`
(raw/, matches.csv: 2 rows). No odds read or stored.

## Result
| scope-year | rows | expected | status |
|---|---|---|---|
| Sikkim 2018 | 2 | 28 (8 teams, single round robin, 21 Jul - Aug 2018) | partial (2 of 28), single source |
| Sikkim 2022 | 0 | - | COMPETITION_NOT_HELD (league suspended 2019, resumed 2023) |
| Sikkim 2013-2017 | 0 | 28 each | held, NO_SOURCE |
| KCC 2011-2021 | 0 | - | COMPETITION_NOT_HELD (inferred; earliest edition 2022/23) |
| KCC 2022-2025 | 0 | ? | NO_SOURCE (2023 edition known to exist; source behind Cloudflare) |
| Argentina Primera C Reserves 2022 | 0 | - | COMPETITION_NOT_HELD (AFA Boletin 6047) |
| Argentina Primera C Reserves other years | 0 | 2025: 293 | NO_SOURCE (held 2024, 2025, 2026; other years unknown) |

Scope-years filled: 1. Closed as not held: 13. Still open NO_SOURCE: 24. Total in still_open.csv: 37.

## Sources
- **nenow** (Northeast Now, nenow.in, WordPress JSON API; robots allows all). Two 2018 Sikkim league reports give the rows:
  United Sikkim FC 3-2 Sikkim Himalayan SC (Saturday 18 Aug 2018, post of Sun 19 Aug) and United Sikkim FC 6-0 State
  Sports Academy (Friday 24 Aug 2018, last matchday, post of Fri 24 Aug 23:07 IST). Dates use the GUARDED_WEEKDAY rule (same rule
  as soccer_r5b): the weekday named in the text must be the post day or the day before; normalize.py asserts it and asserts the
  quoted score sentence is in the cached post. All games at Paljor Stadium, so home/away is the source's order and neutral is blank.
  The archive starts 16 Nov 2017, so it cannot help 2013-2017. Its 2018 pre-season article gives the season frame (8 teams,
  21 Jul - 27 Aug) and the final table (United Sikkim 19 pts unbeaten, Aakraman 16, SSA 14, Himalayan 8, Boys Club 8, Unicorn 7,
  SAI Namchi 7, Pakyong United 0 after missing 5 matches).
- **enwiki** — one page loaded (2018 season: kick-off 21 Jul, 8 teams; no match results). The main league article answered 429 twice,
  so en.wikipedia was not used further. **wikimili** (Wikipedia reader) served the 'Sikkim Football League' and 'Sikkim Premier League'
  articles instead: the champions list (2012-2018, 2019 suspended, 2023, 2024) is the evidence for 2022 not held.
- **afa** — AFA regulation PDFs. In the ascenso the reserve team is the "Tercera Division"; the repository's scope name matches the
  provider labels 'Primera C Metropolitana Reserves' / 'Campeonato de Reserva de Primera Division C' seen in its own prediction log.
  2024 (Boletin 6470, 23 clubs) and 2025 (Boletin 6657, 25 clubs, 293 games) prove it was held; 2022 Boletin 6047 point 9 says no
  official Tercera Division matches were played with Primera C 2022. No AFA results feed exists.
- **aseanfootball**, **rsssf**, **theawayend** — searched for KCC / Sikkim; used only as evidence for still_open reasons.

## Scope decisions
- The franchise "Sikkim Premier League" (FDPL, 2023-) is a different competition and is excluded (as in r5b).
- KCC 2011-2021 are closed as COMPETITION_NOT_HELD by inference (earliest credited edition 2022/23; organiser ISI Dangkor Senchey
  entered the CPL in 2023-24; the 2020/2021 Cambodian pre-season tournaments are named elsewhere and none is KCC). This is weaker
  than a founding date and is marked "inferred" in still_open.csv.
- "KMH Super Cup" (Phnom Penh Post, a KMH Industrial Park event) is not mapped to KCC: different name, no link found.

## Checks
1. No duplicate (scope,date,home,away,source_id). 2. Both dates in window. 3. Scores numeric, non-negative (asserted in normalize.py).
4. Sikkim 2018: 2 of 28 games — partial. 5. Spot checks from my own knowledge: I cannot verify Sikkim state-league results from
   memory. Cross-check (crosscheck.csv): the Wikipedia 2018 page's cited headline "United Sikkim FC thrashed State Sports Academy to
   win Sikkim Premier League title" agrees with the 6-0 row (result only, no date/score); the final table is consistent with both
   rows. Both rows rest on a single source. conflicts.csv is header only.

## Hosts that refused or failed (not worked around)
en.wikipedia.org (429), totalcorner.com (403), resultados-futbol.com / besoccer.com (406), mundoascenso.com.ar (403),
himalayanmirror.com (403), worldfootball.net (403), m.sikkimexpress.com (proxy 502), www.summittimes.com, www.sikkimchronicle.com,
goalie365.com, nowgoal.com (no connection), kiwix/krisyotam mirrors (404/525). web.archive.org not attempted (network-level resets
reported by the earlier pass). khmertimeskh.com and sofascore not retried (r5b: Cloudflare/403).

## Suspicious / open questions
- 2016 Sikkim champion differs: RSSSF says Ashish Pachori FC, Wikipedia says Sikkim Aakraman (citing a Sikkim Express story dated
  26 Sep 2017). Not used for rows.
- Sikkim Express 2023 says Sikkim Police were "retaining" the title, which contradicts the 2019-2022 suspension; noted in still_open.
