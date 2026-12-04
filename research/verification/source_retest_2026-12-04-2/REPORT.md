# Re-test of rejected sources, second pass — 4 December 2026

Owner request: "merge it and try the remaining 67 again."

This pass covers the 67 rows the [first pass](../source_retest_2026-12-04-1/REPORT.md) could not reach. No access rule,
statistic, selection rule, kit or card format changes (FREEZE-v2 holds). Only the two source lists change.

## What was done

The same test as the first pass (SRC-ALT-v3, SRC-CYCLE-v2):

1. The site's rules were read for every reader: a script, the repository agent and a ChatGPT research chat.
2. Where a script is permitted, the page was fetched once and its text examined.
3. Where only the chat or the agent is permitted, the agent's page reader opened the page once.
4. No refusal was worked round: no other agent name, proxy, cache, mirror or embed.

A source counts as good enough when its rules permit a reader, it is free to read (no payment, login or key), the page
returned real, current sporting content as text, and no prices sit in the data.

## Coverage: 61 of 67 rows

The cloud environment allows sites one approved request at a time. Asked in small groups, it accepted the sites of 61 rows.
It would not allow six sites (the environments service rejected every request that contained them). Those six rows keep
their November answer and are listed in [NOT_RETESTED.csv](NOT_RETESTED.csv):

| Site | Row | How the refusal was seen |
|---|---|---|
| `www.cricbuzz.com` | Cricket, past citations | refused on its own |
| `www.reuters.com` | Cricket, past citations | refused on its own |
| `www.transfermarkt.com` | Soccer: squads, injuries, suspensions, referees | refused together with `lnb.fr`, which was accepted later |
| `www.transfermarkt.co.uk` | Soccer: squads and transfers | refused together with two sites that were accepted later |
| `apnews.com` | News: wire stories | refused together with `www.skysports.com`, which was accepted on its own afterwards |
| `www.yna.co.kr` | Baseball, past citations | refused in two groups whose other seven sites were all accepted later |

Both passes together: 104 of the 110 re-testable rows have now been asked again live.

## Result: 8 rows now good enough, 53 still rejected

Reader answers today for the 61 rows:

| Script | Agent | Chat | Rows |
|---|---|---|---|
| permitted | permitted | permitted | 6 |
| no rules file (permitted) | no rules file | no rules file | 2 |
| refused | permitted | permitted | 15 |
| refused | permitted | refused | 8 |
| refused | refused | refused | 9 |
| rules unreadable | rules unreadable | rules unreadable | 21 |

### Moved to the permitted list (8 rejected rows became 8 permitted rows)

| Source | New row | What the agent's page reader returned |
|---|---|---|
| Basketball-Reference | NBA 2026-27 season page: standings and team per-game statistics | 2026-27 tables, page updated 3 December; only the first part came through word for word |
| Hockey-Reference | NHL 2026-27 season page: standings | Standings (e.g. Carolina 27 games, 45 points); the team-statistics tables did not come through as text |
| CBS Sports (one rejected row, two new rows) | NBA injuries; NHL injuries | Injury tables with a date per player, latest 3 December; read through the reader's summary; some entries are months old |
| National Football Teams | National-team match reports | Front page of latest matches and one full report (Uruguay 5-0 Dominican Republic, 17 November 2026) |
| HC Olomouc (club site) | Club news, results and the Extraliga table | 2026/2027 table and results to 29 November 2026 |
| CREX | Cricket live scores, results, news and match pages | Results and news dated 2 December 2026; one pre-match page with squads, form, venue and weather; no prices seen |
| WNBA (official) | Standings | Final 2026 standings; the league is out of season |
| hokej.cz (past-citation row) | none needed | The address now redirects to `www.hokej.cz`, whose league pages joined the permitted list in the first pass |

All eight new rows are read only by the chat or the agent: `retrieval` is `RENDERER_ONLY` and `access_status` stays
`BLOCKED_FOR_AI`, because that column records the answer for a script. A source walk (`ml source-ladder --fetch`) is a
script, so it is refused at these pages and lists them in `OPEN_BY_HAND.csv`. The WNBA page is narrower still: its rules
permit the agent reader and refuse the chat reader, so a ChatGPT research chat may not open it.

Three of the new rows carry a tighter `use_rule`: the two CBS Sports rows (injury table only; the site's odds, picks and
sportsbook promotions are excluded) and CREX (any odds, win-probability or fantasy content on a match page is excluded).

### Still rejected (53 rows), with today's reason

| Reason today | Rows | Sources |
|---|---|---|
| Rules unreadable (403, 406, 429, an HTML page, or the site unreachable) | 21 | Understat, Club Elo, FCTables, Playmaker Stats, ZeroZero, Pro Football Reference, SoccerStats (2), BeSoccer (2), FBref, ESPN web API, TBF, IIHF, AccuWeather, Sofascore (2), CSL, DongQiuDi, rbsdm, PCB |
| Rules refuse every reader | 9 | KBO, CFLdb, Eurohockey, Liga MX, Open-Meteo, WorldFootball, K League Data Portal, Rappler, Weltfussball |
| Rules permit a reader, but the page refused it (HTTP 403) | 6 | RealGM, Tennis Live, Rugby Database, PuckPedia, Yagoonara (agent's reader); FootyStats (script's fetch) |
| Opens, but no usable data as text | 10 | kicker and ESPN (empty, HTTP 202), tennis.com (2 rows: "No matches."), NBA.com (tables drawn by script), World Football Elo and Meteostat (script shells), Pro Tennis Live (0 bytes), LNB (news front page only), tryhoop (one club's site) |
| Prices in the data, or a betting site | 3 | Yahoo Sports (point spreads and over/unders in the game cards), football-data.co.uk (results with bookmaker odds), basketballstats.net (built for betting) |
| Rules now permit the agent's reader, but the page has not been read | 4 | CricketArchive, CricClubs, ABC (Australia), Sky Sports |

The four rows in the last line are the only unfinished ones. The agent's page reader sees a newly allowed site only after
the session restarts, and these four were allowed last. Their rules answer is recorded; they stay rejected until the page
itself is read.

Three addresses have moved: `nba.com` to `www.nba.com`, `www.lnb.fr` to `lnb.fr`, and `www.football-data.co.uk` to
`football-data.co.uk`. Each new address was tested. The ITF row from the first pass is updated too: `www.world.tennis`
answers, but its robots.txt does not return rules, so its rules are unreadable.

## Counts after the change

- [PREGAME_SOURCES.csv](../../source_routes/PREGAME_SOURCES.csv): 179 → 187 rows.
- [PREGAME_SOURCE_REJECTIONS.csv](../../source_routes/PREGAME_SOURCE_REJECTIONS.csv): 116 → 108 rows: 87 re-tested on
  4 December and still rejected (34 in the first pass, 53 in this one), 15 prohibited, 6 not re-tested.

## Evidence

- [RETEST.csv](RETEST.csv): one row per re-tested row: status before, rules answer for each reader, the plain fetch
  (bytes, SHA-256, characters of text), what the agent's page reader returned, the decision and its reason.
- [NOT_RETESTED.csv](NOT_RETESTED.csv): the six rows whose sites the cloud environment would not allow.
- [EXTRA_PAGES.json](EXTRA_PAGES.json): the rules answers for the exact pages read by the agent, for the three moved
  addresses, and the second ask for four unreadable rule files.

## Limits

- Six rows were not re-tested and four were tested for rules only (above).
- A page read by the agent's page reader has no byte count or SHA-256: the reader returns text, not the file. The time
  recorded for each read is approximate.
- On four pages (Basketball-Reference, both CBS Sports pages, CREX) part or all of the text came through the reader's
  summary and not word for word. The rows say so.
- The CBS Sports and CREX rows rest on the pages read. Other pages of those sites were not opened and may carry prices.
- Each new row was read once, on one day. "Re-audit each exact URL before opening it" still applies.
