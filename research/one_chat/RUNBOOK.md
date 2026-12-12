# Current runbook: one chat per game (v29.2, with the v30.0 additions in §8 and the reporting rule in §10)

Authority for ONECHAT_V1 cards: this runbook, CORE and [EVALUATION_PLAN_v29.0](../external/EVALUATION_PLAN_v29.0.md). The reference-first PICKS_V2 and five-lane documents describe separate retained workflows and are not extra prerequisites for a one-chat card. One writer publishes each request/card. Historical records keep their original rules.

## 1. Preserve and register the original request

Keep the owner's original message as a UTF-8 text file. Prepare one EVENT.csv row with:

```text
event_id,sport,competition,home,away,scheduled_start,schedule_source
```

Use the official competition's native ID with its namespace, e.g. `NBA:0022600123`, and the exact official schedule page. A doubleheader needs its actual game identity, not just the teams/date.

Prepare CONTRACTS.csv, one row per side of every requested contract:

```text
label,family,side,line,period,endpoint,action,unit,request_excerpt,baseline_p,baseline_id
```

Period, endpoint, units and action/retirement/overtime rules are explicit. The request excerpt is an exact substring of the original message. Do not add, omit or change a supplied line. Empty line values apply only to winner/yes-no contracts. Registration (v29.2) runs the card's own line rules, so a request that registers can always be carded: every label carries all its sides (HOME/AWAY, OVER/UNDER, YES/NO), a winner row's line is empty (`ML` only in the excerpt), and one contract is registered once. Where no draw is possible (basketball; ice hockey including the shootout; baseball including extras; tennis), a moneyline and either side's ±0.5 are the same winner contract: one WINNER label, each row keeping its own excerpt. An identical earlier registration is still recognised; sealed requests keep the rules they were registered under. A required winner output must also be explicitly included in the retained request. A sporting-data-only baseline may be generated centrally with `python -m ml baseline` from admitted pregame history (see ml/league_baseline.py); freeze its probability and recipe/history/code provenance in these rows before research. If no compatible baseline exists, leave baseline_p empty and put `UNAVAILABLE:<reason>` in baseline_id. Never fill it from a later result or a price.

```text
python -m ml one-chat register-request --source REQUEST.txt --event EVENT.csv --contracts CONTRACTS.csv --card-key <MINI_KEY>-G0001
```

This preserves exact source bytes in Git staging storage and publishes only the registered request data to `forecast-seals`. It never changes or pushes code on main. Keep the original external request. A different request under an existing key is refused. Seal requires an independently published request-index entry before research starts; local staging after a failed publication is insufficient.

## 2. Research and write the card

Give the chat [ONE_CHAT_BRIEF_v30.0](../external/ONE_CHAT_BRIEF_v30.0.md), the kit, the sport's current permitted-source list and do-not-open list. Price both sides of each exact requested contract or retain UNPRICED. Supply the ONECHAT_V1 block, offset-aware research clocks and sport-specific FACTS rows. Keep missing values with their real reasons. No unsupported probability, absence effect, source or model execution is invented.

Capture L5/L10/L20 history, opponent strength, venue, rest/travel, availability/lineup status and adjustment evidence where available. Use the existing LEARNLOG PRIOR_GAMES.csv and AVAILABILITY.csv schemas for raw histories/player rows; retained aggregates are not substitutes for raw game-level lineage. The feature builder preserves missingness and rejects incompatible types. Sources with prices may supply sporting fields only; retain access restrictions and exclude price/tip data from research.

## 3. Seal before first play

```text
python -m ml one-chat seal --card CARD.md
```

The command publishes exact card/request blobs on `forecast-seals` through an isolated Git index. HEAD, the user's index and main are untouched; unrelated work is never published. A failed/non-fast-forward data push is refused without force. Retry only after refreshing and reconciling the append-only registry. Seal refusal or late delivery retains research but provides no prospective qualification. Never overwrite an earlier sealed card; retain corrections as separately identified records and keep the first forecast of record.

### 3a. Sealing from a chat that can only push files (DROP-SEAL-v1)

A research chat that cannot run these commands pushes to the `card-drops` branch instead: the request files to
`drops/requests/<CARD_KEY>/` before research, then the card to `drops/cards/<CARD_KEY>.md` before first play. The
`seal-drops` workflow runs `python -m ml.drop_seal`, which calls the same `register-request` and `seal` code with
`main`'s reviewed code, and marks the drop commit green (done) or red (not sealed, reason in the run summary).
Research may start only after the request's check is green. Rules and file formats: [drops/README.md](../../drops/README.md).
v29.2: a draft pushed to `drops/check/` runs the same checks as a seal (`one_chat.preflight`, sharing
`_block_refusal` with `seal`) and publishes nothing; a refused card, never sealed, may be corrected and pushed as a new
file before first play; each seal's summary states its margin before the scheduled start.
Rehearsals push to `test-card-drops…` and seal to `test-forecast-seals`, which is never scored; a local rehearsal (`ONE_CHAT_SEAL_BRANCH=test-forecast-seals…`) keeps its own staging and pending commits apart from the registered branch.

**Trust.** GitHub runs the copy of `seal-drops.yml` held in the pushed drop commit, with write access to the seal branches. Whoever can push to `card-drops` can therefore also change what that run does, exactly as they could push to `forecast-seals` directly. Neither can backdate anything: the only timing evidence is GitHub's own push time on `forecast-seals`, and `main` accepts changes only through a reviewed pull request. Give drop access only to a chat you would trust to push seals.

## 4. Settle and retain evidence

Settle every side from permitted sources. Save result pages outside the repository, re-hash them, verify definitions, and prefer independent corroboration where available. Record the actual first play from an official page with a retained capture and exact excerpt. If it cannot be established, leave the first-play fields empty: from v29.6 (FIRSTPLAY-PROXY-v1) the scorer then times a fixed-start game from its scheduled start, openly and only for sealed cards. Never write the scheduled time into `actual_start` yourself.

OUTCOMES.csv columns are printed by `ml.one_chat.OUTCOME_FIELDS`: card_key, label, side, grade, event_id, actual_start, settled_at, final_source, final_capture_sha256, final_capture_path, first_play_source, first_play_capture_path, first_play_capture_sha256, first_play_excerpt, cancellation_at, cancellation_excerpt. Relative captures resolve under `../one_chat_captures` or an explicit `--captures` directory. For a game officially cancelled before any play, void every contract, leave actual_start empty and retain the official cancellation capture plus cancellation_at and its exact cancellation_excerpt. Do not invent first-play evidence; this terminal game is excluded without holding back later games. Hash checks verify bytes, not source truth; settlement remains an evidence-based review. Preserve originals and append corrections.

## 5. Intake, score and build training candidates

```text
python -m ml one-chat intake --drop <original drop> --out research/one_chat/intake/<run>
python -m ml one-chat receipts
```

Commit intakes, manifests and outcome files through a reviewed main-branch change. Scoring independently re-fetches GitHub activity and reconstructs forecast values from the exact published blobs. A locally edited push-receipt mirror cannot establish a server time. Fetch the `forecast-seals` branch before importing data from another checkout.

```text
python -m ml one-chat score --intake <latest intake folder> --outcomes <ALL outcomes files> --out research/one_chat/scores/<run>
python -m ml.evidence_status --training research/card_training/<latest-run> --intake <latest intake folder> --out research/verification/<new-evidence-run>
```

Pass only the latest intake folder: each `intake --from-seals` run already holds every sealed card, and passing several
folders repeats cards and stops the scorer (found 6 December 2026). Pass every outcomes file.

**v29.9 automation.**

- `python -m ml one-chat auto-dispose [--publish]` lists, and with `--publish` records, the `NO_FORECAST` disposition of every registered request still without a seal or disposition 6 hours after its scheduled start (AUTO-DISPOSE-v1). The reason is read from the drop branch.
- `python -m ml kit verify-cards --out <folder>` re-runs every KIT_RECEIPT on every sealed card (KIT-AUTO-v1).
- `python -m ml baseline-compare --intake … --outcomes … --out research/baseline_compare/<run>` compares the settled NBA and NHL cards with the team-strength baseline built from the learning store (BASELINE-CMP-v1, historical study).

For an unsealed request that produces no forecast, publish an explicit terminal disposition with `python -m ml one-chat disposition --card-key <key> --status NO_FORECAST --reason "<real reason>"`. This cannot remove a sealed card.

Account for every registered request, including refused, unpriced, unsealed, late, unresolved and excluded records. Omitted sealed games make a run NOT_ASSESSABLE. Never select folders after inspecting wins/losses. An earlier pending game holds later games back. After the first 100 freeze, pass `--cohort <first run>/COHORT.csv`; it must equal the actual first 100. A secondary checkpoint is available at 100 immediately, with no eight-week requirement.

The evidence report accounts for every historical card, preserves its original cohort, copies historical study scores and builds typed feature candidates with source/time/unit/missingness checks. It does not manufacture missing historic research. Verify/ingest sporting finals through the existing LEARN-v1 procedure only when its lineage and endpoint gates pass. Report candidate, admitted and excluded data separately. CARD-TRAIN-v1 still runs after every canonical import; historical evidence and prospective certification have separate labels.

## 6. Publish framework changes safely

Changes to code/rules go through a branch/PR and the `framework-validation` required check. CI runs static checks, formatting on the new integrity modules, schema/custody end-to-end fixtures and the full regression suite. Main protection requires the check and blocks force pushes/deletion, including administrators. Forecast data seals use the separate branch and do not bypass code review.

Freeze this registered method until its declared verdict; a statistical change restarts the registration. Richer hierarchical or ML models remain shadow studies until point-in-time feature data, chronological/held-out-competition comparisons and prospective evidence justify use. Dataset creation or a passing test suite does not prove prediction skill.

## 7. Several chats a day (v29.0): four chats, up to ten games each

Write each chat's requests as one text file, one REQ-v5 message per game (add `Schedule: <official schedule URL>` to a message, or keep one row per competition in a schedules CSV with columns `competition,schedule_source`; an optional `Native ID: <id>` line gives the competition's own match ID).

```text
python -m ml one-chat prepare --message CHAT1.txt --mini MINI21 --out <prep folder>/MINI21 --schedules SCHEDULES.csv
python -m ml one-chat register-requests --folder <prep folder>/MINI21
```

**Late starts (owner, 22 November 2026).** A request may be sent, registered, researched and sealed after the scheduled start. Games often start late, and what counts is the **actual first play**, never the scheduled time. Such a game is a full game log: same request, card, seal, settlement and canonical P-ID as any other. It is scored when the card's not-started page was observed during the research and the server seal came before the first play captured at settlement. If play had already begun, the card is kept as research and does not count. Research is never cut short for the start.

**The first 15 minutes are normal (LATE-GRACE-v1, owner order of 5 December 2026).** Games often begin a few minutes after
the listed time, the NBA above all. Research and the seal may run up to 15 minutes past the scheduled start as an ordinary
thing: the research is not stopped, hurried or flagged. Once it passes the scheduled start, open the not-started page again
and write that later time in `not_started_observed_at`; if the page shows play has begun, stop and say so under
`outcome_exposure`. A game with no first-play capture is then timed from its scheduled start plus 15 minutes, so a card
researched and sealed inside the window counts. A captured first play still governs, a `NONE_FOUND` card keeps the
scheduled start, and past the fifteenth minute the rule above applies
([amendment](../external/EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-05.md)). `one-chat score` reports
`games_first_play_late_grace`, and the chat packet states the rule.

**Timing (v29.2).** Earlier requests are still better where they are possible: they leave time for confirmed lineups, a
check drop and a seal before first play. Between 18 and 22 November every request in the live minis was registered
within ten minutes of the scheduled start (one after it), and research ran as short as 81 seconds. The packet names the
kit row each game reaches (v29.2) and any family-prior fallback.

`prepare` reads every message exactly as written and writes, per game, REQUEST.txt (the message itself), EVENT.csv, CONTRACTS.csv and SKELETON.md, plus one CHAT_PACKET.md in start order; a message it cannot read is listed in PREPARE_REPORT.csv with the reason and is not registered. `register-requests` registers and publishes the whole mini in one push. Paste CHAT_PACKET.md and [ONE_CHAT_BRIEF_v30.0](../external/ONE_CHAT_BRIEF_v30.0.md) into the chat only after the publication shows on GitHub. Use a new mini key per chat per day (MINI21, MINI22, …); never give the same game to two chats.

Save each chat's cumulative mini into one folder (for example `C:/chat-minis/MINI21.md`) whenever the chat hands over a card, and leave the sealer running:

```text
python -m ml one-chat seal --watch C:/chat-minis
```

Each pass (every two minutes) seals every new finished card in every mini, card by card: an unfinished, changed or unregistered card is reported and skipped, and the mini's other cards are still sealed. A card must be sealed before its own game's first play; the earliest games come first in each packet for this reason.

After settlement, score from the sealed copies, never from the chats' later files. The registered rank's top two are
also compared with the separately registered shadow selection ([SELECTION_SHADOW_PLAN_v2](../external/SELECTION_SHADOW_PLAN_v2.md),
`python -m ml.selection_shadow score --intake <intake> --outcomes <every OUTCOMES.csv> --score <registered score folder> --out <folder>`,
on the same intake and outcome files as the score), which never changes a card or the registered score:

```text
python -m ml one-chat intake --from-seals --out research/one_chat/intake/<run>
python -m ml one-chat score --intake research/one_chat/intake/<run> --outcomes <every OUTCOMES.csv> --out research/one_chat/scores/<run>
```

A row still unsettled 14 days after its scheduled start is dropped by rule; the run reports the worst case with every dropped line counted as lost. A game whose first play cannot be verified is excluded, and a capture problem is reported without stopping the run. [Plan](EVALUATION_PLAN_v29.0.md).

### 7a. Writing the requests (v29.1)

Write the requests as you always do, one `Upcoming …` message per game, separated by dashed lines if you like. `prepare` reads:
- short side names (`Dubai -12.5` for BC Dubai, `lakers HC +1.5` for Växjö Lakers HC); a name that fits both sides is refused;
- `Handicap Games Spread: -3.5` and similar wordings, with or without a colon;
- `Away @ Home` headers (the second name is the home side); with `vs` and no `Home side / venue` line, HOME and AWAY are the first- and second-named sides, and the chat prices them by name;
- a moneyline on one side and a spread on the other (`Redhawks ML`, `lakers HC +1.5`) as two contracts, each priced on both sides.
- (v29.2) two different spreads (`Aktobe +4.5`, `Torpedo -3.5`) as two contracts, each priced on both sides (both sides of one line, `A -3.5` and `B +3.5`, stay one contract);
- (v29.2) where no draw is possible, half-point spreads (`Americans -0.5`, `Crunch -0.5`; `Blue Jackets +0.5`) as the one winner contract they settle as, priced on both sides; a real spread (`Americans -1.5`) stays a handicap.

A message that still holds template placeholders (`Team A`, `X.X`, `Day Month Year`) is refused and nothing is guessed.

**Schedule pages, once per competition.** Every request needs its competition's official schedule page. Add a `Schedule: <url>` line to the message, or keep one row per competition in `research/one_chat/SCHEDULE_SOURCES.csv` (`competition,schedule_source`). A row also covers every competition that starts with it, so `Challenger` covers `Challenger Monastir - Semi Finals`. When pages are missing, `prepare` writes `SCHEDULES_NEEDED.csv` listing each competition once; fill it in, add the rows, and run `prepare` again.

## 8. v30.0 additions (CR-2026.12.03-R1): data pack, frozen reference, RANK-v6, working measures

Owner order of 3 December 2026, from the [audit of 3 December 2026](../verification/audit_2026-12-03-1/AUDIT_REPORT.md).
[Amendment to the plan](../external/EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-03.md) · [brief v30.0](../external/ONE_CHAT_BRIEF_v30.0.md).

- **Data pack and reference (DATA-PACK-v1).** `one-chat prepare` now writes `DATA_PACK.csv` into each game's folder and a
  data-pack table into CHAT_PACKET.md: both sides' season, last-5, last-10 and last-20 scoring, rest days and back-to-backs,
  and the competition average, from games dated before the game. Where the repository holds the competition and both
  teams (NBA, NHL, the 32 openfootball soccer leagues, MLB from its 2025 sample), it freezes the repository reference
  (TEAM-CENTRE-v2 through SR-KIT-v30.0) into CONTRACTS.csv as `baseline_p` with its recipe in `baseline_id`. A name the
  history cannot match exactly gives no reference and says why; nothing is guessed. `register-requests` publishes
  `DATA_PACK.csv` beside the request on `forecast-seals`, so a card can cite
  `https://github.com/<owner>/<repo>/blob/forecast-seals/research/one_chat/requests/<card key>/DATA_PACK.csv` in FACTS.
- **Keep the history current.** A pack whose latest held game is more than three days before the game is marked `STALE`
  (the soccer history ends in September 2026). Refresh the learning store with the latest finals before preparing a chat
  (LEARN-v1 ingest, as for the 1 December capture); the reference is only as current as the history.
- **Kit (SR-KIT-v30.0).** Upload `ml/kit/sr_kit.py` with `research/external/kit/v30.0/KIT_PARAMETERS_v30.0.csv` and
  `KIT_CRICKET_PHASES_v30.0.csv`. The v24.15 kit is kept byte for byte in `ml/kit/legacy/`, and `ml kit verify` and
  `verify-cards` re-run each receipt with the kit it names.
- **RANK-v6.** Requests from 4 December 2026 AEDT are ranked by `ml/rank_v6.py` from the frozen
  [RANK_V6_TABLES.csv](RANK_V6_TABLES.csv). `python -m ml rank-v6 check` prints the pinned constants. Earlier requests keep
  their own ranker.
- **Working measures.** After every import (prompt 4): `python -m ml audit-metrics --rows <card-training run>/ROWS.csv
  --facts <intake>/FACTS.csv --out <report folder>/metrics`, and report `card_minus_baseline_mean` from `one-chat score`.
- **FREEZE-v2.** No statistical, selection, kit or card-format change until 100 RANK-v6 picks have settled; proposals run as
  shadows. At 100 picks the owner reviews the constants, the suspended cells and the v30.0 hypotheses.

## 9. Live sources in order (SRC-LADDER-v1, owner order of 3 December 2026)

`one-chat prepare` now also prints, for every game, the live sources to open for each kind of fact, in order, and writes them
to `SOURCE_LADDER.csv` in the game's folder. It asks every listed site at that moment whether the research chat may open the
page (robots.txt is read; no page is opened) and prints each answer. The chat opens the first source and moves to the next
when one refuses, fails or does not show the fact, and writes `MISSING` only after the last.

- Offline, add `--no-live-check`: the lists are printed with "not asked".
- If the repository agent will read the pages, add `--reader CLAUDE_AGENT`: the answers printed are that reader's.
- To open a game's sources yourself, in order, with every attempt logged:
  `python -m ml source-ladder --sport <sport> --competition <competition> --home <home> --away <away> --start <start> --fetch --out <capture folder>`.
  A script may open only a site whose rules permit every AI agent name (SRC-ALT-v3). In the live test of 3 December 2026 that
  was 63 of the 64 sites whose rules could be read; the NHL score feed refused it.
  When it finds nothing, it prints an **open by hand** list and writes `OPEN_BY_HAND.csv`: the sources it was refused at
  that the repository agent or the research chat may open. Ask the repository agent to open the first (one page), or open
  it in the chat.
- **Free sources only** (owner order of 3 December 2026). Every source printed was read with no payment and no login, and the
  packet tells the chat never to pay, subscribe, start a trial, log in or use a key: a source that asks for one has not given
  the information, and the chat opens the next. If you meet a paid source, add it to
  `research/source_routes/PAID_SOURCES.csv` so it is never listed.
- A competition with a thin list gets better by adding rows to `research/source_routes/PREGAME_SOURCES.csv`
  ([how](../source_routes/README.md)).


## 10. Reporting a card to the owner (REPORT-v1, 6 December 2026)

The [loss analysis of 6 December 2026](../verification/retrospective_2026-12-06-1/LOSS_ANALYSIS.md) found that chat replies
showed unranked leans in a column headed "Pick", with "neither pick is ranked" below it. Since RANK-v6 began (4 December)
no line had been ranked, so every "pick" the owner saw was a lean the ranker had excluded. A reply about a card now:

- **leads with the RANK-v6 result.** The first line is either the ranked picks (rank, line, side, calibrated q) or
  **"No pick"** with the exclusion reasons that applied (for example THIN_RESEARCH, UNMEASURED_AVAILABILITY_PRICED,
  BELOW_MIN_Q);
- **never labels an unranked side "Pick"**, "best bet" or anything like it. An excluded side is a "lean (not a pick)",
  shown only below the result with its exclusion reason;
- names any decisive fact still `MISSING` and any data-pack side marked `STALE`, because those are why lines go unranked.

This changes no card, probability, rank or score: it is how the result is reported.
