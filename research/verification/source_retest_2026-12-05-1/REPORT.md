# NBL, AHL and cricket sources re-tested — 5 December 2026

Owner request of 5 December 2026, after the Adelaide 36ers v Tasmania JackJumpers request could not be researched:
"add these as alternative sources, and keep checking for accessible sources". No version change; no statistic,
selection rule, kit or card format changes (FREEZE-v2 holds).

## Why the request failed

Every NBL source in the ladder was outside this cloud environment's network (www.nbl.com.au, www.fancrew.com.au, both
clubs' sites), Eurobasket refused the request (HTTP 403, not worked round) and the repository holds no NBL history.
The request (MINI20261205T1930A-G0001) was registered and left without a card.

## Network

The owner's environment now also allows these hosts (5 December 2026, 08:39 UTC): www.nbl.com.au, www.fancrew.com.au,
www.espn.com.au, en.wikipedia.org, www.adelaide36ers.com, www.jackjumpers.com.au, theahl.com, cricket.com.au.
The page reader used by the research agent did not yet reach them in the session that made the change; plain fetches and
the browser did.

## What each source gives now

Site rules read with `ml.source_audit` at 08:39 UTC; pages read by a plain fetch and, where that showed no figures, by a
headless browser.

| Source | Site rules | Plain fetch | Browser | Result |
|---|---|---|---|---|
| Wikipedia: 2026–27 NBL season | all AI readers allowed | ladder (updated to 4 December 2026, W-L, PF, PA) and results by round | not needed | **added** to the NBL ladder |
| Fancrew NBL team stats | all allowed | page frame, no figures | full NBL27 team table and the round's scores | row kept; retrieval now `RENDERER_ONLY` |
| NBL27 injury updates (nbl.com.au) | all allowed | injury list, last updated 4 December 5.50pm AEDT | same | row unchanged |
| NBL ladder (nbl.com.au/ladder) | all allowed | page frame | "Could not load ladder" (its data host is not reachable) | not added |
| ESPN Australia NBL standings | blocks anthropic-ai, GPTBot and ChatGPT-User; Claude-User allowed | not tested for figures | not tested | not added (the chat reader is refused) |
| Adelaide 36ers, Tasmania JackJumpers club sites | all allowed | home pages load | not tested for figures | not added (no fact checked yet) |
| AHL game centre (theahl.com) | all allowed | page frame | empty (scores come from a separate keyed feed host) | not added |
| cricket.com.au scorecard tab | all allowed | page frame | empty (scores come from a separate widget feed) | not added |

The AHL and cricket.com.au scorecards draw their figures from separate data feeds that carry a site key; this session's
permission check refused those feeds, so they were not used. The two AHL results and Australia's six-over score of
2 December stay unsettled (see the open audit, draft PR #27).
