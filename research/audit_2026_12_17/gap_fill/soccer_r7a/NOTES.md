# soccer_r7a: seventh gap-fill pass, 17 Dec 2026

Rows assigned: Soccer/Argentina Primera C Reserves 2011-2021 and 2023-2026 (15 scope-years). I read soccer_r5 and soccer_r6
NOTES.md and still_open.csv first and did not change them. Private data is in
`~/sports_private_data/audit_20261217/gap_fill/soccer_r7a/` (raw/ with receipts.csv, and matches.csv with 42 rows).
No odds were read or stored. kqbd pages show betting prices, but those fields are never parsed.

## Result
| scope-year | rows | expected | status |
|---|---|---|---|
| 2026 | 42 | unknown (Primera C 2026 has 28 clubs; no 2026 Tercera regulation found) | partial: 1 game on 25 Aug, then 1 Oct to 19 Nov (final phase incl. the final) |
| 2024 | 0 | 259 (Boletin 6470) | held, NO_SOURCE |
| 2025 | 0 | 293 (Boletin 6657) | held, NO_SOURCE |
| 2011-2021, 2023 | 0 | ? | existence not established, NO_SOURCE |

Totals: 1 scope-year filled (partial), 0 closed as not held, 14 still open.

## Sources
- **sporty_c_res** (SportyTV, sporty.com; secondary, Sportradar-fed). Sporty has a tournament named
  "Campeonato De Reserva De Primera Division C" (sr:simple_tournament:75195). This is the label the repository's P070 card
  cites. The results page is server-rendered (`__NUXT_DATA__`). Older blocks load when the page's own "Show More" button is
  clicked. Those calls need the site's own `Platform` client header, so I did not call that endpoint myself. Instead I drove
  the page in headless Chromium (Playwright for Node, unmodified identity; `sporty_pw.js`) and saved the JSON responses the
  page received. The list ends at 2026-10-01 (hasNextPage=false). There is no season selector, and neither the sitemaps nor
  the date pages list older games of this tournament. One older game (25 Aug 2026, the P070 game) comes from its own match page.
  The clubs match the Primera C 2026 membership (AFA Boletin 6825: 28 clubs, including Fenix, Sacachispas, Leones FC,
  Paraguayo, Atlas, Muniz and Puerto Nuevo).
  - Sporty carries two parallel feeds (ids `sr:match:7xxxxxxx` and `sr:match:1111111xxxxxxx`) with different team spellings.
    normalize.py maps both to canonical club names. It keeps a fixture once when the feeds agree, which they did for 15 of 15
    shared fixtures. A fixture with disagreeing scores would go to conflicts.csv (there were none).
  - Dropped: 11 listings that were abandoned or showed "Finished" with no score.
  - Integrity guard: a team listed in two different (non-abandoned) fixtures on the same day is not used. Two such cases are
    in conflicts.csv: 22 Oct El Porvenir v Leones 2:1 (the other feed lists El Porvenir v Estrella del Sur at the same time
    with no score), and 27 Oct Muniz v Deportivo Espanol 1:7 (the same feed also lists Muniz v Centro Espanol that day).
  - Dates are the UTC date of the unix kick-off time (`date_basis=UTC`). All kick-offs fall between 12:00 and 19:00 UTC, so
    the date is the same as Argentine local time. endpoint=FT_90. The source does not report extra time or penalties, and no
    used game is a level knockout tie. stage=FINAL only for 19 Nov Lujan 1-0 Leones, which Conclusion confirms was the final.
  - One extreme score is kept as published: 20 Oct Sportivo Barracas 20-0 Deportivo Paraguayo. It is single-feed and
    plausible for a reserve game against the weakest club, but unverified.
- **kqbd** (kqbd.mobi, Vietnamese livescore; cross-check only). Its "Argentina Reserve League" mixes all Argentine reserve
  leagues. Times are UTC+7. Its league page holds only the latest ~50 games. Its date pages do not list the C reserve games
  reliably (the 25 Aug 2026 game is missing from /2026/08/25).
- **afa** (original, evidence only). The 2024 and 2025 Tercera de Primera C regulations show the competition was held
  (23 and 25 clubs). The 2026 senior regulation lists 28 clubs and is silent on Tercera.
- **arquivo** (Arquivo.pt). The CDX works, but replay answered 503 "too busy" to curl. One mundoascenso match page read
  through WebFetch has no reserve result. mundoascenso publishes first-team summaries only.
- **web.archive.org** could not be used. WebFetch answered "unable to fetch from web.archive.org" (2 tries), and curl
  connections are reset. The ROUND 7 route did not work from this agent.

## Checks
1. No duplicate (scope,date,home,away,source_id); asserted in normalize.py.
2. All dates fall between 2026-08-25 and 2026-11-19, inside the window.
3. Scores are numeric and non-negative.
4. 2026 is clearly partial: 42 games, against what is presumably 300 or more (28 clubs). The final phase is covered: the
   semi-final 12 Nov Lujan 2-1 Claypole and the final 19 Nov Lujan 1-0 Leones.
5. Spot checks: I cannot verify Argentine fourth-tier reserve results from memory. Independent checks instead (crosscheck.csv):
   - kqbd agrees on Central Ballester 0-1 El Porvenir (25 Aug; half-time 0-0 in both) and on Lujan 1-0 Leones (19 Nov).
   - Conclusion (WebSearch result text; the site itself is behind a Cloudflare challenge) says Leones lost the Primera C
     reserve final 1-0 to Lujan on Thursday 19 November. 19 Nov 2026 is a Thursday.
   - The repository's P070 card had El Porvenir Reserves as the recommended side for 25 Aug 2026, and the result was 0-1.
   That is 3 of 3 external agreements, covering 2 rows. The other 40 rows rest on Sporty alone (14 of them with both feeds agreeing).

## Suspicious / for the coordinator
- **2022 closure by soccer_r6 may be too strong.** That row is not mine and I did not change it. AFA Boletin 6047 point 9
  says only that no official Tercera matches are played *as the preliminary (curtain-raiser) of* Primera C 2022. AFA uses the
  same wording in the Primera Nacional 2025 regulation (Boletin 6612), yet a separate Tercera de Primera Nacional 2025
  championship was held (Boletin 6672). So the 2022 clause does not by itself prove that no Primera C Tercera tournament existed.
- The repository's P070 card quotes undated 2024 and 2025 reserve results (e.g. El Porvenir won 2-1 away, Sep 2024). So a
  provider had those seasons. The likely candidates (Sofascore, totalcorner) answer 403, as r5/r6 recorded.
