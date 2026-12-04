# Re-test of rejected sources — 4 December 2026

Owner request: "Reevaluate the blocked or failing websites and see if they're good enough this time and if so change this list."

No access rule, statistic, selection rule, kit or card format changes (FREEZE-v2 holds). Only the two source lists change.

## What was done

Each rejected source was asked again, live, the way the rules require (SRC-ALT-v3, SRC-CYCLE-v2):

1. The site's rules were read for every reader: a script, the repository agent and a ChatGPT research chat.
2. Where a script is permitted, the page was fetched once and its text examined.
3. Where only the chat and the agent are permitted, the agent's page reader opened the page once.
4. No refusal was worked round: no other agent name, proxy, cache, mirror or embed.

A source counts as good enough when its rules permit a reader, it is free to read (no payment, login or key), and the page
returned real, current sporting content as text.

## Coverage: 43 of 110 rows

The rejected list held 124 rows. 14 were betting, prediction or fantasy sites, which stay out whatever their access. Of the
other 110 rows, **43 were re-tested** and **67 were not**.

The 67 could not be reached: the cloud environment refused to allow any more sites after the first 40 (the environments
service rejected every later addition, including one of five sites). They are listed in
[NOT_YET_RETESTED.csv](NOT_YET_RETESTED.csv) and keep their November rows unchanged. They are not claimed as re-tested.

## Result: 8 rows now good enough, 35 still rejected

Reader answers today for the 43 rows:

| Script | Agent | Chat | Rows |
|---|---|---|---|
| permitted | permitted | permitted | 13 |
| refused | permitted | permitted | 10 |
| refused | permitted | refused | 1 |
| refused | refused | refused | 2 |
| rules unreadable | rules unreadable | rules unreadable | 17 |

### Moved to the permitted list (8 rejected rows became 10 permitted rows)

| Source | What changed since November | How it is read |
|---|---|---|
| NBAstuffer (NBA team stats) | Rules now permit every reader | Plain fetch, 265,378 bytes, 2026-2027 table |
| FanGraphs (MLB leaderboard) | Plain fetch now succeeds (was HTTP 403) | Plain fetch, 659,073 bytes, 2026 table |
| Warren Nolan (NCAA NET ranking) | Rules now readable and permit every reader | Plain fetch, 350,161 bytes; the page's "through MAR 15th" label is stale |
| Tipsport Extraliga, hokej.cz (2 rows: table and stats; fixtures and results) | Rules now readable; the old address is gone and two current addresses replace it | Plain fetch, current table and match list |
| NHL stats API (official) | Rules permit the chat and the agent; with the season filter it returns this season's 32 teams | Agent's page reader; a script is refused |
| Baseball-Reference (MLB 2026 team statistics page, a new row) | Rules permit the chat and the agent (only GPTBot is blocked) | Agent's page reader; a script is refused |
| Baseball Data, Japan (NPB standings) | Rules permit the chat and the agent | Agent's page reader; a script is refused |
| Core Tennis (rankings, win-loss) | Rules permit the chat and the agent | Agent's page reader; a script is refused |
| Asia-Basket (Asian leagues news and short results) | Rules permit the chat and the agent | Agent's page reader; a script is refused; subscription database not used |

Five of the ten new rows are read only by the chat or the agent. Their `retrieval` is `RENDERER_ONLY` and their
`access_status` stays `BLOCKED_FOR_AI`, because that column records the answer for a script. A source walk
(`ml source-ladder --fetch`) is a script, so it is refused at these pages and lists them in `OPEN_BY_HAND.csv`.

The Baseball-Reference register page stays rejected (it opens but is an index with no statistics). Its `use_instead` now
points to the new 2026 team statistics row.

### Still rejected (35 rows), with today's reason

| Reason today | Rows | Sources |
|---|---|---|
| Rules unreadable (403, 429, an HTML page, or the site unreachable) | 17 | EuroLeague, KBL, PBA, Spin.ph, Elite Prospects, QuantHockey, SHL, KHL, Statiz, NPB Tracker, CPBL Stats, ITF, Tennis World USA, Cricket South Africa, CPL, NBA CDN, ESPN site API |
| Permitted, but the page is a script shell or too thin | 7 | PBP Stats, Crafted NBA, Spatial Jam, Liiga, Swiss National League, Umpire Scorecards, CricMetric |
| Rules permit a reader, but the page refused it (HTTP 403 or a challenge page) | 4 | Proballers, Bart Torvik, HockeyDB, Left Wing Lock |
| Rules permit a reader, but the page gave no usable data | 3 | Her Hoop Stats (query form), ACS Cricket (empty), Baseball-Reference register (index only) |
| Rules refuse every reader | 2 | Land of Basketball, Natural Stat Trick |
| Opens, but every record carries betting odds | 1 | NHL schedule feed (`api-web.nhle.com/v1/schedule/now`) |
| Prohibited: a fantasy service (and its page is gone) | 1 | Hashtag Basketball |

The ITF site now redirects to `www.world.tennis`, which the cloud session could not reach. The new address is not tested.

## Counts after the change

- [PREGAME_SOURCES.csv](../../source_routes/PREGAME_SOURCES.csv): 169 → 179 rows.
- [PREGAME_SOURCE_REJECTIONS.csv](../../source_routes/PREGAME_SOURCE_REJECTIONS.csv): 124 → 116 rows: 34 re-tested and still
  rejected, 15 prohibited, 67 not yet re-tested.

## Evidence

- [RETEST.csv](RETEST.csv): one row per re-tested source: status before, rules answer for each reader, the plain fetch
  (bytes, SHA-256, characters of text), what the agent's page reader returned, the decision and its reason.
- [EXTRA_PAGES.json](EXTRA_PAGES.json): the rules answers for the five exact pages read by the agent, and the fetch record
  of the two new hokej.cz pages.

## Limits

- 67 rows were not re-tested (above).
- A page read by the agent's page reader has no byte count or SHA-256: the reader returns text, not the file.
- The reader's text was cut short on two long pages (Asia-Basket and the NHL schedule feed); only what was read verbatim is
  recorded.
- Each new row was read once, on one day. "Re-audit each exact URL before opening it" still applies.
