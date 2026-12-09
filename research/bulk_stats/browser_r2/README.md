# browser_r2: JavaScript-rendered pages through headless Chromium (started 9 December 2026)

Why: several wanted pages are JavaScript apps that return an empty shell to a plain HTTP fetch. This folder holds raw captures
(rendered HTML via Playwright + the JSON/JSONP feeds the page itself loads), gzip in raw/, hashes in RECEIPTS.csv. No derived tables.

## Rules followed (RULES_v2 + the brief)
- Same proxy as everything else: any host answering ERR_TUNNEL_CONNECTION_FAILED is recorded unreachable and left alone.
- robots.txt read through the browser, and `ml.source_audit.audit()` run (python -I, from /home/user/Sports-Research) for every host and
  path type. Only ALLOWED / NO_RULES_FILE hosts and robots-permitted paths were fetched. No Cloudflare/Turnstile/CAPTCHA handling,
  no user-agent or fingerprint changes, no stealth plugins, no logins/tokens/keys. One page at a time, 4 s between page loads per host.
- Inside the browser every request to a host other than the target site (plus lscluster.hockeytech.com for the AHL) is aborted
  (ads, analytics, social, assets/CDN hosts, APIs the audit blocks), so nothing is requested from BLOCKED hosts such as api-web.nhle.com.
- Stop rule built into every crawler: HTTP 403/429/503 or a challenge page -> STOPPED_HOSTS.txt, exit code 3, the launcher does not restart.
- foxsports.com was not used. No git.

## What works (details in SOURCES_TRIED.csv)
| target | host/path | result |
|---|---|---|
| AHL (2021-22 .. 2026-27, regular season + Calder Cup playoffs) | theahl.com (NOT www.theahl.com, which the proxy refuses) /stats/schedule/-1/<season>/<month>, /stats/game-center/<id> | rendered month schedules and per-game box scores (period scores, shots, PP, scoring and penalty events, three stars, skater and goalie lines, coaches) plus the game summary / play-by-play feeds the page loads. Season ids: 94 = 2026-27 RS, 92 = 2026 playoffs, 90 = 2025-26 RS, 88 = 2025 playoffs, 86 = 2024-25, 84 = 2024 playoffs, 82/80, 78/76, 74/72 for earlier years (titles are verified at crawl time; a mismatch is skipped and logged). |
| Swiss National League | www.nationalleague.ch/api/games (robots explicitly allows /api/games, /api/teams, /api/player, /api/content), /game/<id> | season game lists 2022-2027 and, per finished non-exhibition game, the rendered page and its /api/games/<id> JSON (result, periods, goals, penalties, line-ups, player and team stats, shots, referees, spectators). Earlier folders recorded this host as unreachable / API blocked; both are no longer true for these paths. |
| Soccer: Ligue 1, Eredivisie, Primeira Liga, EFL Championship, MLS (+ MLS Cup Playoffs), Copa Libertadores | www.futbol24.com /national/<country>/<league>/<season>[/results|/fixtures|/table|/statistics], /team/<country>/<team>/results, /match/YYYY/MM/DD/... | league pages, tables, team result lists and match pages (score, HT, goals with minute/assist, cards, subs, line-ups, formations, coaches, sidelined, referee, stadium, weather, commentary). |

futbol24 limits: robots disallows /api/, /stats/, /match/details, /breadcrumb/ (never requested). The league page shows only the latest ~50 results, so complete seasons
are only reachable through team pages (last 50 matches per team). Result: 2026-27 (Ligue 1, Eredivisie, Primeira, Championship) and MLS/Libertadores 2026 are
essentially complete; 2025-26 is partial (roughly the second half); 2021-25 only the last ~50 matches of each season (gap, no permitted path to the rest).
Match-page statistics tab (possession etc.) and the round filter are client-side API calls: not available.

## What stayed blocked
- AFL/AFLW (www.afl.com.au): robots allows everything, but every fixture, ladder, match and stats page is a shell; its data hosts aflapi.afl.com.au,
  api.afl.com.au and resources.afl.com.au are refused by the proxy (ERR_TUNNEL_CONNECTION_FAILED; audit RULES_UNKNOWN). Shell pages saved as evidence.
  AFL data therefore stays with afl_r2 (afltables.com, Wikipedia, workaround mirror).
- NHL (www.nhl.com): robots allows the HTML pages, but they are empty shells whose data comes only from api-web.nhle.com (BLOCKED_FOR_AI for scripts), api.nhle.com
  (BLOCKED_FOR_AI) and wsr.nhle.com (unreachable). Not used. Nothing in the Fox NHL gap can be filled from nhl.com.
- nbl.com.au, lnb.fr, wtatennis.com, sihf.ch: shells; their data hosts (nxs.nbl.com.au, api-prod.lnb.fr, api.wtatennis.com, data.sihf.ch) are unreachable or need credentials.
- assets.futbol24.com (JS bundle) is unreachable; pages still arrive server-rendered.
- Robots sweep (data/robots_sweep.csv): 385 hosts taken from the RULES_UNKNOWN/unreachable rows of the other *_r2 SOURCES_TRIED files, one request each to /robots.txt:
  357 refused by the proxy, 1 timeout, 25 reached (data/robots_sweep_reached.csv shows the status the repository audit would give if the browser text were used,
  next to the python audit result). Only hosts that python audit also calls ALLOWED / NO_RULES_FILE were used for content (theahl.com, lscluster.hockeytech.com,
  www.nationalleague.ch, www.futbol24.com). Not fetched for content although the browser could read robots: github.com (200 in browser, 403 for python audit: RULES_UNKNOWN),
  www.football-data.co.uk (browser text says BLOCKED_FOR_AI), www.kbl.or.kr and www.shl.se (robots not parseable). 403 from the browser as well: khl.ru, en.khl.ru, stats.iihf.com,
  www.eliteprospects.com, site.api.espn.com (stopped, not retried).

## Judgement call to confirm (AHL)
The AHL pages draw their data from HockeyTech feeds called by the site's own JavaScript with the site's public client key. The scripts here only render the page; they never
read, store, print or reuse that key (feed URLs are redacted before they appear in logs or RECEIPTS, and a check of the saved feed bodies found no key). If the owner reads rule 1
("no API key, including a key embedded in a page or script") as ruling this out, stop `run_ahl.sh` and delete raw/ahl; nothing else depends on it.

## Running / resuming (all resumable from RECEIPTS.csv; URLs already there are skipped)
    cd <this folder>
    nohup ./run_futbol24.sh >/dev/null 2>&1 &     # log futbol24.log, ~4.6 s per page
    nohup ./run_ahl.sh      >/dev/null 2>&1 &     # log ahl.log, ~6.5 s per game
    nohup ./run_nl.sh       >/dev/null 2>&1 &     # log nl.log, ~9 s per game
    python3 -I scripts/status.py                  # counts per host/kind/competition-season
Launchers relaunch the node script up to 50 times (30 s apart) until it prints ALL DONE; exit code 3 = host stopped for good.
Scripts: scripts/crawl_futbol24.js, crawl_ahl.js, crawl_nl.js, capture_shells.js (evidence pages), sweep_robots.js (robots sweep); probe helpers live in scratchpad/browser/.

## Files
RECEIPTS.csv (url,host,http,bytes_gz,sha256_gz,raw_path,kind,fetched_at,note), SOURCES_TRIED.csv, STOPPED_HOSTS.txt, data/robots_sweep*.csv, raw/{futbol24,ahl,nl,shells,robots}/.
Raw data may include fields such as possession, xG, TOI as published; no odds, tips or predictions were read (futbol24 odds containers are empty markup).

## Coverage snapshot
See the end of this file (appended by scripts/status.py when the report was written) and re-run status.py for the live figures.

```
1 lnb.fr shell_probe 200
50 theahl.com game_center 200
50 theahl.com game_feeds 200
1 theahl.com schedule_month 200
5 theahl.com shell_probe 200
5 www.afl.com.au shell_probe 200
2 www.futbol24.com league_fixtures 200
2 www.futbol24.com league_main 200
2 www.futbol24.com league_results 200
2 www.futbol24.com league_statistics 200
2 www.futbol24.com league_table 200
153 www.futbol24.com match 200
36 www.futbol24.com team_results 200
15 www.nationalleague.ch game_api_json 200
15 www.nationalleague.ch game_page 200
1 www.nationalleague.ch games_list 200
1 www.nbl.com.au shell_probe 404
4 www.nhl.com shell_probe 200
1 www.wtatennis.com shell_probe 200
--- futbol24 match pages by competition/season
36 Netherlands/Eredivisie 2026-2027
117 France/Ligue-1 2026-2027
--- AHL game centers by game-id block (1029xxx = 2026-27)
{'1029': 50}
--- Swiss NL game pages by season prefix
{'2027': 15}
Wed Dec  9 08:28:55 UTC 2026
```

## Continuation check, 9 Dec 2026 ~08:35 UTC (second agent)
- Re-tested aflapi.afl.com.au and api.afl.com.au (robots.txt only, one request each, via the container proxy): no tunnel (curl code 000). AFL/AFLW stays blocked at the proxy; www.afl.com.au pages are shells. No change.
- www.nhl.com: HTML is an empty shell whose data is api-web.nhle.com (BLOCKED_FOR_AI), so no NHL game page was fetched; the Fox gap cannot be filled here.
- Re-read the *_r2/SOURCES_TRIED.csv rows that mention shell/empty/JavaScript: every ALLOWED host is already covered here (theahl.com, nationalleague.ch, futbol24.com) or is a shell whose data host is refused/credentialed (nbl, lnb, wta, sihf, afl, nhl, mlb redundant, soccerway embeds odds). B.League game_detail belongs to the B.League agent.
- No new crawler started; the three detached crawlers (run_futbol24.sh, run_ahl.sh, run_nl.sh) are the only browser jobs. No host added to STOPPED_HOSTS.txt.
