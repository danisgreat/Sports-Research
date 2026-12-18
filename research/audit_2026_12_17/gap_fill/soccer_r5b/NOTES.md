# soccer_r5b — round 5 gap fill (17 Dec 2026)

Scopes: Soccer/Sikkim SFA A Division S-League (2011-2026), Soccer/Cambodia KCC Pre-Season Cup (2011-2026),
Soccer/Coupang Play Series (2024-2026). Earlier passes (soccer_leagues, soccer_leagues_r2, soccer_cups_intl,
soccer_cups_intl_r2, soccer_r4) found no source for any of these; their files were read and left untouched.

Private output: `~/sports_private_data/audit_20261217/gap_fill/soccer_r5b/` — `matches.csv` (81 rows),
`undated.csv` (11 rows), `raw/` (every response cached). Run `python3 -I normalize.py` to rebuild.
`manual_extracts.csv` (this folder) holds the 14 rows read by hand from news text; normalize.py refuses to run
unless each row's quoted sentence is found in the cached raw file.

## Sources
- **kowiki** — ko.wikipedia "쿠팡플레이 시리즈" (CC BY-SA 4.0, secondary). Match boxes by year section; month/day
  from the box, year from the section heading, kickoff 20:00 KST. Only 2024-2026 used. Suspicious: its 2022 boxes say
  6월 13일 / 6월 16일 where the matches were played on 13 and 16 July 2022 — not used (2022 was filled earlier).
- **espn_club.friendly** — ESPN scoreboard JSON, cross-check only (robots_overridden_by_owner_2026-12-17).
- **news_headline** — newsis.com (5 Aug 2026) and v.daum.net (30 Jul 2025) headlines, cross-check only.
- **theawayend** — theawayend.co "Sikkim Premier League & SFA A Division S-League" page: the 2026-27 fixtures and
  results table (dated rows, scorers, venue), plus its 2019 matchday posts (read through the site's WP JSON API).
  The page says the S-League is the renamed Sikkim Premier Division League / state league.
- **sikkimexpress** — Sikkim Express match reports. Their datelines read "GANGTOK,:" with no date; the match day is given
  as a weekday. GUARDED_WEEKDAY rule: a row is admitted only when the named weekday is the article's "Last Update"
  day or the day before. The rule is written in source_ref. Rows: 2023-07-23, 2024-09-09 (×2), 2025-02-12 (×2).
- **sikkimnow_blog** — NOW! Sikkim (sikkimnow.blogspot.com, Blogger JSON feed). Its datelines are explicit
  ("GANGTOK, 02 Aug"), with the year from the post date. The feed covers only 2012-06-15 to 2015-11 (all 10,047
  summaries plus about 6,000 full posts scanned). It gives the season facts for 2011-2014 and 2 match rows for 2012.
- **indiatodayne** — India Today NE, 21 Jun 2023: the 2023 opening match.
- **rsssf** — RSSSF champions list 2012-2019. Used as evidence of which seasons existed, not for rows.
- **sppthmey** — Phnom Penh Thmey (Khmer), through its WP JSON API: the KCC Pre-Season Cup 2026 draw (27/08/2026 kickoff
  times) and the semi-final results (Crown 10-0 Siem Reap United; Life 2-1 hosts ISI Dangkor Senchey).

## Scope decisions
- Sikkim: the scope is taken as the SFA top-flight state league. Its names over the years were Senior Division /
  1st Division Sikkim-League (2011-12), Sikkim Premier Division (S-)League (2012-2023), "Sikkim Premier League (SPL)
  2024-25" in one Sikkim Express preview, and SFA 'A' Division S-League (2024-25, 2026-27). Same clubs, same SFA, with
  B-Division relegation throughout. Rows keep each source's own team and season names. The franchise
  **Sikkim Premier League** run by FDPL (Siniolchu, Singling, Thunderbolt...; 2023-2026, April-May) is a different
  competition and is excluded. Home/away for Paljor Stadium games is the order the source writes; `neutral` is blank.
- Coupang Play Series: only the series games kowiki lists (2 per year). Neutral=1 for foreign v foreign games.
- KCC: a Phnom Penh "Pre-Season Cup 2026" won by Crown on 17 Aug 2026 (troryorng.com) was played in Malaysia against
  "MFC". It is a different event and is excluded.

## Coverage (obtained vs expected)
| scope-year | rows | expected | verdict |
|---|---|---|---|
| Coupang 2024 / 2025 / 2026 | 2 / 2 / 2 | 2 each | complete |
| Sikkim 2012 | 2 | 28 (8 teams, 7 matches each) | partial |
| Sikkim 2019 | 4 | 28 scheduled; abandoned after a 6-club boycott in mid-September | partial |
| Sikkim 2023 | 2 | 28 (21 Jun - 23 Jul) | partial |
| Sikkim 2024 | 2 | 2024-25 season: 56 scheduled from 31 Aug 2024 | partial |
| Sikkim 2025 | 2 | final day 12 Feb 2025 of the 2024-25 season; no 2025-26 season found | partial |
| Sikkim 2026 | 61 | 90 scheduled (10 teams, double round-robin); the source's table shows 72 played | partial (61 dated + 11 undated 3-0 results in undated.csv) |
| KCC 2026 | 2 | 3 (2 semi-finals + final on 29 Aug) | partial: final result not found |

Scope-years filled: 10 (Coupang 2024-2026; Sikkim 2012, 2019, 2023, 2024, 2025, 2026; KCC 2026). Still open: 25 (see still_open.csv). COMPETITION_NOT_HELD: Sikkim 2020 and 2021.
NO_MATCH_IN_WINDOW: Sikkim 2011.

## Checks
- No duplicate (scope,date,home,away,source_id); all dates are inside 2011-12-16..2026-12-15; all scores are numeric
  and ≥0. The script stops if any check fails.
- Cross-check (crosscheck.csv): 14 of 14 agree. Coupang: kowiki against ESPN 4/4 and against news headlines 2/2.
  Sikkim 2026: theawayend against 8 Sikkim Express reports 8/8 (date, unordered pair, score). The sample is under 30
  because the series has only 6 games and only 8 Sikkim Express reports were found. conflicts.csv is header only.
- Single-source scope-years: every Sikkim year except the 8 cross-checked 2026 games; KCC 2026 (one site).
- Spot checks from my own knowledge: Team K League 3-4 Tottenham (31 Jul 2024), Bayern 2-1 Tottenham (3 Aug 2024),
  Team K League 1-0 Newcastle (30 Jul 2025) and Tottenham 1-1 Newcastle (3 Aug 2025) all match. I cannot check the 2026
  games, the Sikkim results or the KCC results from my own knowledge.
- Endpoint: league and friendly games are FT_90. The KCC semi-finals are UNKNOWN_ET because the source does not say.
- Suspicious or uncertain: theawayend's 28 Aug 2026 Sikkim Aakraman 3-0 Sikkim Boys has no scorers and may be an awarded
  game (flagged in source_ref). The 11 undated 3-0 rows with "To be confirmed" dates still list scorers. The Wikipedia
  infobox reportedly gives 13 Feb 2025 as the 2024-25 season end, while Sikkim Express says it "concluded on Wednesday"
  (12 Feb); the row uses 12 Feb.

## Hosts that refused (not worked around)
en.wikipedia.org REST (429 on the first Sikkim request, so no further use); web.archive.org (connections reset by the
session proxy); khmertimeskh.com, wikiwand.com, en.bharatpedia.org, www.aiscore.com, betsapi.com (403 / Cloudflare
challenge); api.sofascore.com and www.sofascore.com (403); www.youtube.com (429); m.sikkimexpress.com (proxy 502);
kiwix mirrors and wiki.riteme.site (404/401); wiki.krisyotam.com (525).
