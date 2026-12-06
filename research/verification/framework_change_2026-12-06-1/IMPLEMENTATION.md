# Fixing why the picks lost: what was changed on 6 December 2026, and what FREEZE-v2 holds back

Owner requests of 6 December 2026: "I'm losing money by following your picks, do a thorough analysis of what's going
wrong" ([loss analysis](../retrospective_2026-12-06-1/LOSS_ANALYSIS.md)), then "fix the problems you found so the picks
improve", then a bulk download of five seasons of team, player and coaching statistics.

## 1. What was wrong

1. **Leans were reported as picks.** Since RANK-v6 began (requests from 4 December) it had ranked **no** line on any of 15
   cards: all 30 settled sides were excluded (THIN_RESEARCH 28, UNMEASURED_AVAILABILITY_PRICED 30, BELOW_MIN_Q 15). The
   chat replies still showed the favoured sides in a column headed "Pick", with "neither pick is ranked" below. The owner
   was following leans the ranker had rejected.
2. **The cards started without their decisive facts, because the repository history was stale or unreachable.**
   - NBA and NHL results ended 29 November; soccer results ended 20 September. Data packs were STALE, so last-10 scoring
     and rest days (DECISIVE facts for RANK-v6) were missing for most v6-era cards.
   - Every soccer card's pack said NO_HISTORY_FOR_COMPETITION even where history existed: the owner's requests say
     "Germany Bundesliga 1" and "English Premier League", and the competition matcher only accepted names beginning with
     the league's own name ("Bundesliga", "Premier League"). Liiga ("Finland SM Liiga") and NBL ("Australia NBL") had the
     same fault.

## 2. What was changed (all inside FREEZE-v2's exceptions)

| Change | Kind | Record |
|---|---|---|
| RUNBOOK §10 REPORT-v1: a reply leads with the RANK-v6 result ("No pick" when nothing is ranked); an excluded side is a "lean (not a pick)" with its reason; MISSING decisive facts and STALE packs are named | reporting only; no card, probability, rank or score changes | commit 209c8af |
| RUNBOOK: score the latest intake folder only; brief references v29.5 → v30.0 (runbook and drops README) | documentation | 209c8af |
| NBA 31 and NHL 39 results, 30 Nov to 5 Dec, Fox scoreboards, record-advance check (LEARN-v1 19, 20) | data refresh | [folder](../../verified_history/2026-12-06-fox-2026-27/) |
| Bundesliga, Premier League, La Liga, Serie A: 318 results 21 Sep to 5 Dec, Fox scoreboards, record check from each team's first match, names mapped on 205 shared games (LEARN-v1 21) | data refresh | [folder](../../verified_history/2026-12-06-fox-soccer-2026-27/) |
| Liiga: 2,812 regular-season and playoff results 2021-22 to 5 Dec 2026 from liiga.fi's API (LEARN-v1 22); before, the store held one Liiga game | data refresh | [folder](../../verified_history/2026-12-06-liiga-2021-27/) |
| `research/one_chat/COMPETITION_ALIASES.csv` read by `data_pack.history_competition`: exact request names that put the country first resolve to their league; names that already matched resolve as before; an alias whose history is absent gives none | source mapping (bug against RUNBOOK §8, which promises soccer packs) | test `test_country_named_league_requests_resolve_through_the_alias_table` |
| Bulk statistics 2021 to 2026: cricket, soccer, NFL, tennis, rugby league and union, Liiga | research data; nothing enters packs or ranks by itself | [research/bulk_stats](../../bulk_stats/README.md) |

Effect, checked by building packs for games on 6 and 7 December: NBA, NHL, Bundesliga, Premier League and Liiga packs
read CURRENT, with season, last-10 and rest-day facts for both sides (Liiga also with a frozen reference). Before, the NBA
and NHL packs were STALE and the soccer and Liiga packs held nothing. SHL and Latvian hockey still have no history.

## 3. What FREEZE-v2 holds back (owner decisions)

- **RANK-v6 itself** (floor 0.58, calibration, THIN_RESEARCH and the availability exclusion): no change until 100 RANK-v6
  picks have settled; none has been issued yet. With current packs, more lines should clear THIN_RESEARCH, but
  `availability_basis` was UNMEASURED on all 194 lines of the 44 cards, and UNMEASURED_AVAILABILITY_PRICED excludes a
  line when an absence that matters was priced without a measured effect (30 of the 30 settled v6-era sides). Whether to measure absences or change that rule is the owner's
  decision at the review point (or now, as a shadow).
- **Recording prices or closing lines**, the line as a prior, earlier request times: refused by standing owner rules.
- **The custody cure rule** (re-captured settlement pages) and the **Punks v Prizma** final score: still with the owner.

## 4. Still without a permitted source

NBA/WNBA/NBL and NHL bulk statistics (their sites refuse scripted AI readers: basketball-reference names GPTBot, ESPN
names anthropic-ai, the NHL API names ClaudeBot and anthropic-ai), SHL and other European hockey leagues, Ligue 1 after
September, soccer line-ups and match statistics in bulk, NFL box scores, tennis serve statistics. Current NBA and NHL
results are refreshed page by page from Fox Sports, which allows every reader.

## 5. A mistake made and corrected during the download

The first download instructions told the agents to read the access check's `claude_agent` column (single pages a person
asks for). This repository's rule for scripted downloads is the `script` column (SRC-ALT-v3). The error was caught within
the run: 860 basketball-reference and 112 ESPN Australia pages had been fetched for basketball; they were not used and are
not in the repository. No request was made to the NHL API or to ESPN for rugby.
