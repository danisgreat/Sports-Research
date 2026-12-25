# Agent-accessible source routes ·9 November 2026

**Targeted source recovery - 16 November 2026.** [SETTLEMENT_SOURCES.csv](SETTLEMENT_SOURCES.csv) lists eight opened exact-field routes with reader permissions, capture hashes, lineage and coverage limits. [Report](../verification/source_recovery_2026-11-15-1/REPORT.md). Access/field extraction are separate: readable robots does not guarantee page data; placeholder pages and search snippets do not close fields. The new current reader snapshot rechecks 16 hosts and preserves the other 1,168 hosts original observation/expiry clocks.

209 explicit competition/scope rows covering all ten named sports and the OTHER_SPORTS onboarding lane, plus venue weather. [COMPETITION_ROUTES.csv](COMPETITION_ROUTES.csv) gives checked exact URLs, alternates, field tests and limits. [SOURCE_ACCESS_AUDIT.csv](SOURCE_ACCESS_AUDIT.csv) contains 486 exact URL checks of five Anthropic and three OpenAI agent tokens. [CAPTURE_TESTS.csv](CAPTURE_TESTS.csv) records actual retrievals, failures, external raw paths and hashes. Access is a dated observation, not a guarantee of future availability, permission for every URL, or proof of accuracy.

## Wider source search, 23 December 2026

PREGAME_SOURCES.csv now lists **381** sources, PREGAME_SOURCE_REJECTIONS.csv 591 that must not be used, and LIVE_FEEDS.csv 3 feeds. Every new source was opened and gave a real fact. A site whose terms refuse automated reading was left out; where no terms were found, the row says so.

- **[OPEN_YOURSELF.csv](OPEN_YOURSELF.csv)** names 34 pages whose owners refuse automated reading (NHL.com, MLB.com, NFL.com and others). An agent never opens them. The source finder shows them under "open yourself": open the page in your browser and paste the fact into the chat.
- **Which refusals count (corrected 23 December 2026, after the owner objected that some bans are aimed at bots):**
  - A rules file that refuses only crawlers (`ClaudeBot`, `anthropic-ai`, `GPTBot`) stops scripts and bulk downloads. It does not stop Claude or ChatGPT opening one page for the owner, if the file permits `Claude-User` or `ChatGPT-User` (SRC-ALT-v3). Such rows read `BLOCKED_FOR_AI` with `RENDERER_ONLY`.
  - A general copyright clause does not stop anyone reading a fact. Take the fact, never the text, and keep no copy of the page.
  - Terms that ban automated access, scraping, data mining or AI use cover our agents too, as does a refusal (401, 402, 403, 429, a bot check). Those pages stay in OPEN_YOURSELF.csv. No other reader, proxy, mirror or changed name is used to get in.
  - StatMuse stays listed, as the owner decided on 23 December 2026. Its terms forbid automated reading, so open it yourself where you can.
- **COMPETITION_ROUTES.csv:** a site marked `TERMS_REFUSE` stays as a record only.
- **Weather:** a national weather service comes after the worldwide ones and names its country.
- **Where to look first, by competition:** [Soccer](where_to_look/SOCCER.md); [Basketball, American football, baseball](where_to_look/BASKETBALL_AMERICAN_FOOTBALL_BASEBALL.md); [Ice hockey, rugby union, rugby league, Australian rules](where_to_look/HOCKEY_RUGBY_AUSTRALIAN_RULES.md); [Cricket and tennis](where_to_look/CRICKET_TENNIS.md); [Weather, grounds, time zones, officials, travel](where_to_look/WEATHER_GROUNDS_TIME_ZONES.md); [Second search](where_to_look/SECOND_SEARCH.md).

## Live source ladder (SRC-LADDER-v1, owner order 3 December 2026)

`python -m ml source-ladder --sport <sport> --competition <competition>` turns [PREGAME_SOURCES.csv](PREGAME_SOURCES.csv) and [LIVE_FEEDS.csv](LIVE_FEEDS.csv) into the ordered list of live sources for each kind of fact a card needs. Add `--check` to ask every site now, and `--home --away --start --fetch --out <capture folder>` to open them in order until one names both sides (every attempt is logged; a refusal is never worked around). `one-chat prepare` prints the same lists in each game's chat packet.

- **PREGAME_SOURCES.csv** decides what is on a ladder. A row is placed by its `sport`, its `scope` (matched to the request's competition by its words; `All` and `International` cover the whole sport) and its `field` text (injuries, squads and news serve *who is out*; starting, probable and line-up pages serve *starters*; statistics, scores and results serve *results and scoring*). Add a row here and it joins the ladder; nothing else needs editing.
- **LIVE_FEEDS.csv** lists official data feeds whose address carries the game's date (`{date}`, `{date_us}`, `{yyyymmdd}`, `{yyyymmdd_us}`, `{home}`, `{away}`). A feed leads its ladder. `parser` names a reader in `ml/source_ladder.py` that turns the feed into values; leave it empty for a feed that is only opened and captured. `cost` must be `FREE_NO_KEY`: a feed that needs payment, an account or a key is not listed, and one without the mark is left off the ladder.
- **Free sources only (owner order 3 December 2026: "It has to be free source and don't need to pay for access").** A row of PREGAME_SOURCES.csv is on a ladder only when its `retrieval` records a read with no payment, login or key (`PLAIN_FETCH_…` or `RENDERER_ONLY`) and its address carries no key. [PAID_SOURCES.csv](PAID_SOURCES.csv) names sources known to need payment (`match` is a host, or a host and the start of a path; `kind` is `PAID`, `PAID_KEY` or `LOGIN`; `evidence` says how it is known): a matching row is left out even if someone lists it. When you find a source that asks for payment, add a row there. `source-ladder` prints what it left out and why. During `--fetch`, a page that turns out to be a pay or login wall is logged as `NOT_FREE` and the next source is opened; no wall is kept as a capture.
- **Open by hand (owner decision 3 December 2026).** `--fetch` runs as the script reader. A few sites refuse a script and permit the other readers (in the live test of 3 December 2026, one of 64). When the walk finds nothing, it writes `OPEN_BY_HAND.csv` in the capture folder: the sources it was refused at that the repository agent or the research chat may open, in ladder order, with `MAY_OPEN` or `REFUSED` for each of the two. Ask the repository agent to open the first one (one page, with its own page reader), or open it in the research chat. Nothing is listed when a page answered.

## Other-sport onboarding

For an unlisted sport or competition, follow research/prompts/1_sports/OTHER_SPORTS.md: discover and audit its actual federation, competition owner and structured statistics source. No existing major-league sample certifies that scope; unresolved rules/fields remain explicit.

## Admission and use

1. Find the exact competition row; use the sample as a route to its actual event. Re-audit that exact URL with `python -B -m ml source-audit --url <url>` immediately before opening it. Only ALLOWED/NO_RULES_FILE proceeds. Redirects are checked before following. A missing robots file means no rules file found, not a legal licence or evidence that no technical filter exists.
2. Separate access, extraction, coverage and accuracy. An index proves a route, never a final score, corner count, confirmed lineup or historical feature. EVENT_SPECIFIC_CHECK_REQUIRED applies even to a tested feed: verify target identity, endpoint, date/zone and completion status.
3. Prefer field-owner structured boxes, official PDF gamebooks and public feeds; prove score by periods/innings/sets. Cross-check disputed fields with a genuinely independent collector; different domains and a copied feed do not establish independence. Conditional C is a sensitivity stratum, never A/B certification.
4. Preserve publication, known-at, capture/retrieval and snapshot times separately. If publication/final clock is unknown, disclose an observed-final upper bound; never backdate it to forecast time. Preserve exact raw captures outside the repo; commit sporting-only extracts, path/hash and source lineage.
5. If a permitted raw page returns403 but an ordinary supported renderer returns the same public page, record both. No user-agent spoofing, proxy, cached mirror, CAPTCHA workaround or bypass. RULES_UNKNOWN403 for robots is refusal, not that renderer case. Never use a search snippet alone for a grade.
6. Keep odds, tips, model estimates and predictions out of the research inputs. Read structured sporting statistics separately on mixed pages. If all permitted alternatives fail, mark the specific field UNAVAILABLE/NOT_VERIFIED, with attempts, rather than treating extraction failure as absence.

## Working examples and limits

NBA: official statsdmz PDF + period sums; Fox standings is a permitted fallback with **rounded PPG totals proxy**, explicitly labelled (max rounding .05 per team per game), never exact scored/conceded totals. NBA injury report is a separate field-owner route. WNBA is not certified from NBA samples.

NBL: official match page and club schedule fetched for Melbourne–Illawarra18October; blocked schedule host avoided. EuroLeague: actual official XML result feed fetched, with `played` flag. EuroCup and domestic FIBA competitions require their own metadata; a public LiveStats example is not all-league coverage.

AHL: actual HockeyTech game-summary feed verified1–4 and period totals. NHL public HTML was a shell; an actual DK Pittsburgh box supplied P607 corroboration. Smaller hockey leagues have their own explicit rows; no NHLproxy assertion.

MLB: official native849817 feed identifies Game5,3–1, distinct from Game4 native849816,7–3. KBO: official English date query failed to select the requested Octoberdate; MyKBO game/innings supplied the result, with same-provider limit. NPB: official season-stat table works; match boxes still need event checks.

Soccer: official LFF final/goal times, Footlive FT/secondhalf derivation, Promedios corner table and ScoreMondo exact statistics were tested. Minor-competition scoreboards do not imply corners or XIs. Old LigaPremier-FMF affiliate route is retired. Tennis: ATP archive is blocked even though its root is allowed; two permitted set-score pages were tested instead.

AFL season table, NRL draw, WorldRugby tournaments, NFL scores and Cricsheet download index were fetched. They provide starting routes, not a claim that all requested event fields are already verified. Some minor competitions have only a discovery route; the catalogue deliberately retains that gap instead of claiming universal filter-free accurate coverage.


## Historical evidence update ·9November2026

The catalogue now includes236 route rows: the prior209 plus27 exact-event field routes. The [historical audit](../verification/historical_resolution_2026-11-09-1/REPORT.md) records139 additional exactURL checks,103 retrieval attempts including supported renderer captures,40 field cases and every remaining limitation. The latest combined access table has 620 unique URLs. Earlier486-check figures above describe R3. An admitted conditional table or threshold-invariant bound is not field-owner/independent-quorum certification. Some rediscovered pages were stale despite promising search snippets; opened content governs.

## Pregame sources by sport and field ·9 November 2026 (SRC-PRE-v1)

[PREGAME_SOURCES.csv](PREGAME_SOURCES.csv) lists 139 permitted sources that were actually retrieved, from a sweep of every log and 226 candidates. Each row gives:
- sport and scope;
- the field it supplies;
- the URL and its eight-token access status;
- the retrieval test (bytes, SHA-256, current-season marker);
- `prices_on_page`, where `YES_BLOCK` means prices or tips are shown and are never read;
- the sources it replaces;
- **when_to_check**, so the source is read in time before the start;
- the use rule.

[PREGAME_SOURCE_REJECTIONS.csv](PREGAME_SOURCE_REJECTIONS.csv) holds 118 sources that must not be planned on, each with its reason and what to use instead:
- candidates that are blocked, unknown, refused, script shells or out of scope;
- the 30 most-cited log sources that now fail closed;
- 8 betting and prediction sites excluded by the firewall.

Prompt 1 reads both CSVs for the card's sport, after this catalogue's competition row. Re-audit each exact URL before opening it.

Evidence: [sweep report](../verification/source_sweep_2026-11-09-2/REPORT.md).


## Re-test of rejected sources ·4 December 2026

At the owner's request the rejected sources were asked again, live. 43 of the 110 re-testable rows were reached; the cloud environment refused to allow more sites, so 67 rows keep their November answer ([list](../verification/source_retest_2026-12-04-1/NOT_YET_RETESTED.csv)).
- 8 rejected rows were good enough and moved to PREGAME_SOURCES.csv as 10 rows: NBAstuffer, FanGraphs, Warren Nolan, hokej.cz (2), NHL stats API, Baseball-Reference (MLB 2026 team statistics), Baseball Data (Japan), Core Tennis, Asia-Basket.
- 35 rows stay rejected, each with the reason found on 4 December 2026.
- After this pass PREGAME_SOURCES.csv had 179 rows and PREGAME_SOURCE_REJECTIONS.csv had 116.

**Rows read only by the chat or the agent.** Five of the new rows have `retrieval` = `RENDERER_ONLY` and `access_status` = `BLOCKED_FOR_AI`. The site's rules permit the chat and the agent readers (ChatGPT-User, Claude-User) and refuse a script. `access_status` records the answer for a script; the row's `retrieval_note` names the readers that are permitted. A source walk is a script: it is refused at these rows and lists them in `OPEN_BY_HAND.csv`.

Evidence: [re-test report](../verification/source_retest_2026-12-04-1/REPORT.md).

**Second pass, the same day.** The owner asked for the 67 unreached rows to be tried again. Asked in small groups, the cloud environment allowed the sites of 61 of them; it would not allow six sites (Cricbuzz, Reuters, both Transfermarkt addresses, AP News, Yonhap), whose rows keep their November answer ([list](../verification/source_retest_2026-12-04-2/NOT_RETESTED.csv)).
- 8 rejected rows were good enough: Basketball-Reference (NBA 2026-27 season page), Hockey-Reference (NHL 2026-27 standings), CBS Sports (NBA and NHL injury tables), National Football Teams, HC Olomouc, CREX and the WNBA standings joined PREGAME_SOURCES.csv as 8 rows; the `hokej.cz` row was closed because that address now redirects to the listed `www.hokej.cz`.
- All 8 new rows are read only by the chat or the agent (`RENDERER_ONLY`). The WNBA page permits the agent reader only.
- 53 rows stay rejected, each with the reason found on 4 December 2026. Four of them (CricketArchive, CricClubs, ABC, Sky Sports) now permit the agent's reader by their rules, but the page could not be read in that session.
- PREGAME_SOURCES.csv now has 187 rows; PREGAME_SOURCE_REJECTIONS.csv has 108.

Evidence: [second-pass report](../verification/source_retest_2026-12-04-2/REPORT.md).


## Field-tested follow-up and coverage guide ·9 November 2026

The [follow-up report](../verification/source_sweep_2026-11-09-1/REPORT.md) supplements the R4 sweep with 43 field/index observations across all ten sports, 64 additional explicit competition-route rows (300 total), and 36 new exact URLs in PREGAME_SOURCES (175 rows total). Four season-end, undated, superseded or post-event samples are reference-only. [Field decisions](../verification/source_sweep_2026-11-09-1/FIELD_DECISIONS.csv) give actual fields, freshness, lineage and limits; discovery-only entries are not tested complete data feeds.

The latest navigational SOURCE_ACCESS_AUDIT consolidates 3982 exact URLs from both sweeps by recorded check time; immutable original check tables remain in their dated packages. A current pre-use audit is still mandatory.

[RESEARCH_COVERAGE_PLAYBOOK](RESEARCH_COVERAGE_PLAYBOOK.md) explains authenticated social evidence, permitted same-field source cycling and one event spine with per-metric L5/L10/L15/L20 coverage. It links three blank evidence templates. Existing learning-log schemas are unchanged; the matrix is manual review evidence, not a new automated gate. [Mini lifecycle and learning status](../verification/source_sweep_2026-11-09-1/MINI_AND_LEARNING.md).
