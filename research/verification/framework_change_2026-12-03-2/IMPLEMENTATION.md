# SRC-LADDER-v1: live sources in order, free sources only

**Added under MDS-2026.12.03-v30.0 with no version change.** Two owner orders of 3 December 2026:

1. "Can you make it so that it goes to live internet sources for information? If one source don't give the information
   then it will go to the next source and so on."
2. "It has to be free source and don't need to pay for access."

SRC-CYCLE-v2 already said how to cycle, and `ml source-cycle` did it for addresses typed by hand. What was missing was the
list: which live sources to open for a given game and fact, in what order. This change builds that list, checks it live,
walks it, and puts it in front of the research chat. It then restricts the list to free sources.

No statistic, selection rule, kit or card format changes, so FREEZE-v2 holds. No access rule changes: SRC-ALT-v3 still
decides who may open a page, and a refusal is never worked round.

## What was built

| Part | What it does | Where |
|---|---|---|
| The ladder | For a game's sport and competition, and for each kind of fact a card needs (who is out; confirmed starters and line-ups; results, scoring and schedule; weather), the sources in the order to open them: an official feed, the competition's official page for the fact, other sources listed for the competition, the competition's official site, sources covering the whole sport, then a news search. A dated example page never leads a list | [ml/source_ladder.py](../../../ml/source_ladder.py) |
| Official feeds | Feeds addressed by the game's date. Three rows: the MLB schedule feed (starters; form) and the NHL score feed (form) | [LIVE_FEEDS.csv](../../source_routes/LIVE_FEEDS.csv) |
| Asked live | `--check` reads every site's robots.txt at that moment and records each SRC-ALT-v3 reader's answer (research chat, repository agent, script). No page is opened, and no source is dropped for a past refusal | `ml source-ladder --check` |
| Walked in order | `--fetch` opens the sources in turn as the script reader. A refusal, a failure, a page that does not name both sides, or a pay or login wall is logged and the next source is opened, until one answers or the list ends (`EXHAUSTED`). Every attempt goes to `ATTEMPTS.csv` | `ml source-ladder --fetch`, through [ml/source_cycle.py](../../../ml/source_cycle.py) |
| Values from a feed | A feed with a registered reader gives values with the page and the time read. One reader exists: the MLB schedule feed (game status, start, probable starters, records) | `LIVE_FACTS.csv` |
| In the chat packet | `one-chat prepare` prints each game's ladders, asked live for the research chat, with the instruction to move down the list and to write `MISSING` only after the last source, and writes `SOURCE_LADDER.csv` in the game's folder. `--no-live-check` works offline; `--reader CLAUDE_AGENT` prints that reader's answers | [ml/one_chat_ops.py](../../../ml/one_chat_ops.py) |

## Free sources only

A source is on a ladder only when it can be read without paying, subscribing, starting a trial, logging in or holding a key.

| Rule | How it is enforced |
|---|---|
| A feed must be free and need no key | `cost` in LIVE_FEEDS.csv must be `FREE_NO_KEY`; a feed without the mark is left out. Both feeds listed need no account or key |
| A listed source must have been read free | Its `retrieval` in PREGAME_SOURCES.csv must record a read with no payment or login (`PLAIN_FETCH_…` or `RENDERER_ONLY`). All 169 rows do: each was fetched that way on 8 November 2026 |
| No address carries a key | An address with a key or token parameter is left out |
| Known paid sources are never listed | [PAID_SOURCES.csv](../../source_routes/PAID_SOURCES.csv) names them; a match is left out under any name. `source-ladder` prints what it left out and why |
| A wall met on the day is not a source | During `--fetch`, HTTP 401 or 402, a redirect to a sign-in or subscription page, a subscriber-wall phrase, or the page's own `isAccessibleForFree: false` mark is logged as `NOT_FREE`; the page is not kept and the next source is opened |
| The chat follows the same rule | The packet says: never pay, subscribe, start a trial, log in or use a key; do not read a paid page from a cache or an archive; a source that asks has not given the information, so open the next. This covers search results too |
| Nothing is ever sent | The fetcher sends no credential, key, cookie or payment. That was already true; a test now checks that no committed address carries a key |

A test fails if anyone commits a feed without `FREE_NO_KEY`, a source without a free read on record, an address carrying a key,
or a source named in PAID_SOURCES.csv.

## What was verified

- **Live walk, 3 December 2026.** `ml source-ladder --sport Baseball --competition MLB --home "New York Mets" --away
  "Philadelphia Phillies" --start 2026-09-20T13:10:00-04:00 --need starters --fetch` found the game at the first source
  (the MLB schedule feed, which sets no rules for any reader) and read the probable starters (Jonah Tong; Cristopher
  Sánchez), both records and the game status.
- **Live check, 3 December 2026.** `statsapi.mlb.com` is open to every reader. `api-web.nhle.com` permits the research
  chat and the repository agent and refuses AI crawlers by name, so a script may not open it. `site.api.espn.com` and
  `cdn.nba.com` returned 403 for their rules file, which blocks every reader.
- **A real packet.** `one-chat prepare` on a real request printed the ladders and the free-sources rule.
- **Ladders exist for every sport a card can carry**: between 3 and 9 sources for results and scoring, 1 to 8 for who is
  out, 1 to 6 for starters, for the ten competitions tested. None of the 169 listed sources or 3 feeds is left out by the
  free rule.
- **Tests.** 14 in [ml/tests/test_source_ladder.py](../../../ml/tests/test_source_ladder.py); the full suite passes.

## Limits, stated plainly

1. **A script is refused by most sites.** Under SRC-ALT-v3 a script may open a site only if it permits every AI agent name.
   Most league sites refuse at least one, so `--fetch` will often end `EXHAUSTED`. The research chat and the repository
   agent are permitted on many more. In practice the chat does most of the reading, from the list in its packet, and a
   walk that finds nothing hands its refused sources on (see the owner decision below).
2. **Values are read automatically from one feed only** (MLB schedule). Every other page is captured for a reader to read.
3. **Only five hosts were reachable from the cloud session that built this** (the MLB, NHL, ESPN, NBA and TheSportsDB
   hosts). Every other site shows "its rules could not be read" in a packet made there. A packet made on the owner's
   computer asks every site.
4. **The paid list is short and partly unverified.** One entry rests on SOURCES.md; six are well-known subscription
   services recorded from their publishers' own descriptions and were not opened from the cloud session. None is in
   PREGAME_SOURCES.csv, so the list today guards against future additions and names what the chat should skip.
5. **The free record is dated.** "Read with no payment or login" is true as of each row's `retrieved_at` (8 November
   2026). A site can add a wall later; the wall check on the day and the chat instruction cover that case.
6. **The wall check errs towards skipping.** A free page that shows a phrase such as "Already a subscriber?" is skipped.
   A metered wall that shows a teaser naming both sides and carries no wall phrase or mark is not caught by the script;
   a person reading the capture would see it.
7. **Two records disagree about the NRL casualty ward.** SOURCES.md §4 says it needed a login on 28 September 2026;
   PREGAME_SOURCES.csv records a plain read in November 2026 (observation OBS-PRE-20261109-021) with the injury-news links visible. The later record is
   kept, so the page stays on the ladder and the walk decides on the day.
8. **Brief v30.0 is unchanged** (FREEZE-v2) and its step 3 still says "SRC-CYCLE-v1". The packet text carries the ladder
   and the free rule.

## Not changed

- Who may open a page (SRC-ALT-v3), and the rule that a refusal is never worked round.
- STATS-ONLY-v2: no price is read. Feeds and pages that also show prices are marked "read only the sporting fields".
- ML-SEP-v1: nothing here feeds a number to a card.
- BULK-v1: the MLB feed is called once per game.
- OWNER-CAPTURE-v1 in SOURCES.md (the owner pastes a page no agent may open).

## Owner decision: the walk stays a script, and hands refused sources on

Asked which reader a one-game walk by the repository agent should count as, the owner chose (3 December 2026) to keep
it as the `SCRIPT` reader and to add a hand-off. The walk is a program fetching under its own name, so it does not use
a permission a site gave to another reader.

- When a walk ends with nothing found, it lists the sources it was refused at that the repository agent or the research
  chat may open, in ladder order, on screen and in `OPEN_BY_HAND.csv` beside the attempts.
- The repository agent then opens one such page itself with its own page reader (the `CLAUDE_AGENT` reader of
  SRC-ALT-v3, which already permits "one page at the owner's request"), or the chat does. One page each, stopping at the
  first that shows the fact; free pages only; price fields are never read.
- No list is written when a page answered, and a source that refuses every reader is never on it.

Verified live on 3 December 2026 for Florida Panthers at Toronto Maple Leafs: the script was refused at the NHL score
feed (the site refuses AI crawlers by name), the feed was listed for the agent and the chat, and the agent's page reader
then opened that one page (HTTP 200) and read the day's twelve games with start times, states and records. From the
cloud session the other four sources could not be asked, so only the feed was listed.

No access rule changes: this uses the readers exactly as SRC-ALT-v3 defines them.
