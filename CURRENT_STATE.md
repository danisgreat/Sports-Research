# Current state

**Historical verification added 17 November 2026 (HPPV-v1, Track H).**
[Registration and operator guide](research/verification/historical_pre_event_v1/README.md)
and [reproducible initial report](research/verification/historical_pre_event_v1/HISTORICAL_PROSPECTIVE_VALIDATION_REPORT.md).
All 685 cards / 3,150 rows are retained, including 280 cards with stated p. No
independent original-custody evidence is inferred: initially 0 Tier-A qualified
cards and **HISTORICAL_EVIDENCE_INSUFFICIENT**. Existing training use and historical
scores remain intact. Track P (ONE-CHAT-v3) is separate: its current count and
verdict are in the predictive-advantage line below, printed by `python -m ml one-chat score`.
No historical rows enter its registry or sequential test.

**Current release — MDS-2026.12.03-v30.0 / CR-2026.12.03-R1 / P-2026.12.03-v30.0 / SEL-2026.12.03-v6 (SCV-2026.12.01-v22 unchanged): the audit's improvements.** Owner order 3 December 2026, after the [on-request audit of 3 December 2026](research/verification/audit_2026-12-03-1/AUDIT_REPORT.md), which found the one-chat cards at a coin flip on supplied lines (top two 31–31, Brier 0.2492) and the research too thin to move a number. [Implementation](research/verification/framework_change_2026-12-03-1/IMPLEMENTATION.md) · [plan amendment](research/external/EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-03.md) · [brief v30.0](research/external/ONE_CHAT_BRIEF_v30.0.md):
(1) **data pack and frozen reference** (DATA-PACK-v1, TEAM-CENTRE-v2): `one-chat prepare` gives every game both sides' season, last-5/10/20 scoring, rest and back-to-backs from the repository's history, and freezes a reference probability for every line it can price into CONTRACTS.csv (`baseline_p`), so every card is scored against arithmetic on identical rows;
(2) **SR-KIT-v30.0** (KIT-v2): measured regulation-tie share in ice hockey (0.208 against 0.167) and NFL key margins (3 and 7); the v24.15 kit is kept byte for byte for its receipts;
(3) **RANK-v6**: calibrated chances from the settled record (0.74 of the departure from 0.5; 0.40 of the departure from a fixed line's own win rate), a 0.58 floor, no pick without the decisive facts or with an unmeasured absence or an unsupported move from the reference, sports and families whose picks lost more than they won suspended, one pick per driver;
(4) **sources**: RotoWire, the r.jina.ai proxy and the Open-Meteo API removed from the chat source lists (each contradicted a rule); StatMuse is no longer the first source;
(5) **FREEZE-v2**: nothing statistical changes until 100 RANK-v6 picks, then a review with six registered hypotheses; `ml audit-metrics` runs after every import.
(6) **live sources in order** (SRC-LADDER-v1, owner order 3 December 2026, added after the release with no version change): `one-chat prepare` prints each game's live sources for every kind of fact, in the order to open them and asked live, and `ml source-ladder --fetch` opens them in turn until one answers. Only free sources are used: nothing that needs payment, a subscription, a login or a key is listed, and a page that asks for one is skipped ([record](research/verification/framework_change_2026-12-03-2/IMPLEMENTATION.md)).
Not implemented, by standing owner rules: recording prices or closing lines, using the line as a prior, and earlier request times.

**Previous release — MDS-2026.12.01-v29.9 / CR-2026.12.01-R4 / P-2026.12.01-v29.9 / SCV-2026.12.01-v22: six owner items.** Owner order 1 December 2026 ([implementation](research/verification/framework_change_2026-12-01-1/IMPLEMENTATION.md)):
(1) **conditional sealing**: `not_started_source: NONE_FOUND` seals when research ends before the scheduled start, timed from that start;
(2) **automatic dispositions**: `ml one-chat auto-dispose`;
(3) the **learning store** gains this season's 294 NBA and 428 NHL results (records reconciled team by team), 485 official NBA injury-report snapshots and 204 team box statistics;
(4) **kit receipts** are re-run automatically on every sealed card (`ml kit verify-cards`: 3 reproduced, 1 not accepted, 20 cards without a receipt);
(5) the **cohort** freezes itself at 100 eligible games (14 so far); an advantage can only be shown by results;
(6) a **baseline comparison** with the team-strength model (`ml baseline-compare`, historical study): on 12 NBA/NHL cards the cards' Brier 0.2428 against the baseline's 0.2347, card minus baseline +0.008 [−0.020, +0.040]. The cards have not beaten a plain form model so far.

**Previous release — MDS-2026.12.01-v29.8 / CR-2026.12.01-R3 / P-2026.12.01-v29.8 / SCV-2026.12.01-v21: ask every site, every time (SRC-CYCLE-v2).** Owner order 1 December 2026. No source is ruled out in advance: each is asked live at the moment of use, a site that permits access is used, and a refusal is logged before the next source is tried. A refusal is never worked around. `python -m ml source-cycle` does this and logs every answer. Live attempt that day: cricbuzz.com refused every AI agent by name; espncricinfo.com answered 403 even to Claude's own web reader; Cricket World supplied the Heat's 6-over score.

**Previous release — MDS-2026.12.01-v29.7 / CR-2026.12.01-R2 / P-2026.12.01-v29.7 / SCV-2026.12.01-v21: cycle through sources (SRC-CYCLE-v1).** Owner order 1 December 2026: when a source lacks a field, research and settlement work down the sport's source order and follow each source's own links before anything is left MISSING or UNRESOLVED, in every sport ([SOURCES SRC-CYCLE-v1](SOURCES.md#src-cycle-v1-cycle-through-permitted-sources-until-the-field-is-found-1-december-2026)). Blocked or rules-unknown hosts are still never opened, even when the owner names them: cricbuzz.com is blocked for every AI agent and espncricinfo.com's rules are unknown. Applied at once to P-705: Cricket World's report → scorecard → ball-by-ball commentary gives the Heat 34/2 after six overs. The Under 44.5 (rank 1) is WIN and the Over is LOSS ([revision-2](research/verification/settlement_import_2026-12-01-1/SETTLEMENT_REVISION_2.md)), so P-704–P-716 have 0 UNRESOLVED rows. CARD-TRAIN-v1 rerun [2026-12-01-1](research/card_training/2026-12-01-1/RECEIPT.csv): 3,212 admitted rows. Track P on 1 December 2026: 14 games in the sequence, none held back; the verdict waits only on request `20261129EE548CBFC071-G0005` from another chat, which has no card or disposition yet.

**Previous release — MDS-2026.12.01-v29.6 / CR-2026.12.01-R1 / P-2026.12.01-v29.6 / SCV-2026.12.01-v21: sealed games count from their scheduled start.** Owner order 1 December 2026. 22 of 24 sealed cards were excluded only because no permitted page gives a wall-clock first play. Under [FIRSTPLAY-PROXY-v1](research/external/EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-01.md), a game with no first-play evidence is timed from its scheduled start (the earlier of the card's and the registered start) in fixed-start sports. The research and a GitHub-timed seal must still precede it, so 12 sealed games become eligible instead of 1. A supplied capture still takes precedence, and tennis keeps the capture rule. Unsealed cards stay out of the Track P test; they were already used in training (CARD-TRAIN-v1 admits every settled card, sealed or not), the scoreboard and the deep loss reviews.

**Previous release — MDS-2026.11.29-v29.5 / CR-2026.11.29-R1 / P-2026.11.29-v29.5 / SCV-2026.11.18-v20: research rules from the P-704–P-716 audit.** Owner order 29 November 2026. [ONE_CHAT_BRIEF_v29.5](research/external/ONE_CHAT_BRIEF_v29.5.md#research-rules-v295) adds six card-writing rules. StatMuse is the first statistics source for the NBA, WNBA, NFL, CFB, NHL, MLB and StatMuse FC soccer (STATMUSE-PRIMARY-v1); official pages stay the authority for schedule, availability, lineups and results. A top-rotation absence is measured from with-and-without games, or the line is left `UNPRICED` when the card's own stress case flips its side (AVAIL-SIZE-v1). Availability is read from the latest official report in the three hours before the start (AVAIL-LATE-v1). Lines whose side flips under the card's own scenarios are named (SENS-FLIP-v1). The returned mini carries every card's full bytes (CARD-RETAIN-v1), and a suspect handicap sign is confirmed with the owner before registering (SIGN-CHECK-v1). The ranker changes by owner order (SEL-2026.11.29-v5, RANK-v5): for requests from 30 November 2026, a line is ranked only with a direction (at least 0.55 given a decision) and when it passes the card's own checks, including `sensitivity_flips`; earlier cards keep their ranks. The kit, scoring and the Track P statistic are unchanged. [Implementation](research/verification/framework_change_2026-11-29-1/IMPLEMENTATION.md).

**Previous release — MDS-2026.11.23-v29.4 / CR-2026.11.23-R2 / P-2026.11.23-v29.4 / SCV-2026.11.18-v20: contracts and pairs, from a third external review.** `prepare` keeps two different totals as two contracts, reads a half-point run line as the winner only in MLB (NPB and KBO allow ties), and maps every supplied line to a contract row. The coherence flag compares lines only when the registered request puts them on one family, period, endpoint, action and unit, with intake and score using the same definitions. The packet names reviewed competition aliases ([KIT_COMPETITION_ALIASES.csv](research/one_chat/KIT_COMPETITION_ALIASES.csv)); the kit is unchanged. The shadow top-two plan is replaced before any eligible game by [SELECT-SHADOW-v2](research/external/SELECTION_SHADOW_PLAN_v2.md): both picks winning per request, one conditional probability, verified inputs only, conflicting grades refused. Sealed cards, the registered rank and score, and [EVALUATION_PLAN_v29.0](research/external/EVALUATION_PLAN_v29.0.md) are unchanged; intake 2026-11-22-2 rescored with 0 custody problems. [Triage](research/verification/external_reviews_2026-11-23/TRIAGE.md).

**Previous release — MDS-2026.11.23-v29.3 / CR-2026.11.23-R1 / P-2026.11.23-v29.3 / SCV-2026.11.18-v20: the coherence flag compares one quantity only.** Two totals on a card are compared only when their lines are within 25% of each other; a 6-over score and a 20-over total were wrongly flagged. Flag only; nothing refused or rescored.

**Previous release — MDS-2026.11.22-v29.2 / CR-2026.11.22-R1 / P-2026.11.22-v29.2 / SCV-2026.11.18-v20: a request that registers can always be carded.** Owner order 22 November 2026, after six `seal-drops` refusals (18–22 November). Registering a new request now runs the card's own line rules (every label carries all its sides; a winner line is empty, so `ML` gets a reason instead of a crash) and refuses one contract registered twice: where no draw is possible, a moneyline and either side's ±0.5 are one winner contract (P-689 counted one AHL result twice). `prepare` reads half-point spreads in no-draw sports as that winner contract. Refusal reasons say how to fix FACTS sources and `not_started_source`; run summaries keep the full reasons. [ONE_CHAT_BRIEF_v29.2](archive/superseded_2026-11-29/research/external/ONE_CHAT_BRIEF_v29.2.md) adds a checklist before a card is handed over and the rules for a request written by hand. Two different spreads in a request are two contracts. A draft pushed to `drops/check/` gets the exact seal verdict without being sealed. A refused card may be corrected before first play, and each seal states its margin before the start. Two external reviews were triaged ([triage](research/verification/external_reviews_2026-11-22/TRIAGE.md)): tennis games spreads stay handicaps, incoherent prices across lines are flagged, the packet names the kit row, replay clocks are strict, and a separately registered shadow top-two policy ([SELECT-SHADOW-v1](research/external/SELECTION_SHADOW_PLAN_v1.md)) is compared with the frozen ranker. Sixteen superseded `research/external/` files are in [archive/superseded_2026-11-22/](archive/superseded_2026-11-22/README.md). Requests registered earlier, sealed cards, scoring and [EVALUATION_PLAN_v29.0.md](research/external/EVALUATION_PLAN_v29.0.md) are unchanged. [Implementation](research/verification/framework_change_2026-11-22-1/IMPLEMENTATION.md).

**Previous release — MDS-2026.11.18-v29.1 / CR-2026.11.18-R2 / P-2026.11.18-v29.1 / SCV-2026.11.18-v20: read the owner's request text as written.** `ml one-chat prepare` parses shortened team names, colon-optional handicap lines, `Away @ Home` headers, mixed ML+spread requests, and `research/one_chat/SCHEDULE_SOURCES.csv` prefix matching while refusing template placeholders. Statistical constants and [EVALUATION_PLAN_v29.0.md](research/external/EVALUATION_PLAN_v29.0.md) are unchanged. [Runbook §7a](research/one_chat/RUNBOOK.md#7a-writing-the-requests-v291).

**Previous release — MDS-2026.11.18-v29.0 / CR-2026.11.18-R1 / P-2026.11.18-v29.0 / SCV-2026.11.18-v20: several chats a day.** Owner order 18 November 2026 (four chats, up to ten games each). `ml one-chat prepare` drafts each game's request, contracts and card skeleton from the owner's REQ-v5 messages; `register-requests` publishes a whole mini at once; `seal --watch` seals each finished card card by card (an unfinished or changed card no longer blocks the rest) and retries when chats publish at the same time; `intake --from-seals` scores the first sealed copies; a row unsettled 14 days after its scheduled start is dropped by rule with a worst-case sensitivity; a game without a verified first play is excluded instead of stopping the run; per-sport templates are on main. Statistical constants unchanged. [Plan](research/external/EVALUATION_PLAN_v29.0.md), [runbook §7](research/one_chat/RUNBOOK.md), [implementation](research/verification/framework_change_2026-11-18-1/IMPLEMENTATION.md).

**Previous release — MDS-2026.11.17-v28.0 / CR-2026.11.17-R1 / P-2026.11.17-v28.0 / SCV-2026.11.17-v19: review fixes.** Owner order 17 November 2026. The historical evidence command works on Windows (one portable lock, also used by timing corrections) and a Windows CI job guards it; local rehearsal staging is kept apart from the registered seal branch; GitHub activity is fetched only when a server time is needed and a failed fetch is explicit; the confidence sequence uses lambdas (0.5, 0.7, 0.9) and a 600-game horizon, registered with a published power study before any real game; stale pointers and rule contradictions corrected. The initial historical run is unchanged and verifies at its implementation commit; the current verified run is [hppv_runs/2026-11-17-1](research/verification/hppv_runs/2026-11-17-1/README.md) (outputs byte-identical). [Plan](research/external/EVALUATION_PLAN_v29.0.md), [implementation](research/verification/framework_change_2026-11-17-1/IMPLEMENTATION.md).

**Previous release — MDS-2026.11.16-v27.0 / CR-2026.11.16-R4 / P-2026.11.16-v27.0 / SCV-2026.11.16-v18: ONE-CHAT-v3.** Original-request contracts and exact published blobs govern admission; GitHub push activity is independently re-verified; data seals use `forecast-seals`; complete request coverage is required. The confidence sequence targets the changing average conditional advantage, and reports a frozen assessed prefix separately from current performance. [Runbook](research/one_chat/RUNBOOK.md), [plan](archive/superseded_2026-11-22/research/external/EVALUATION_PLAN_v27.0.md), [implementation](research/verification/framework_change_2026-11-16-4/IMPLEMENTATION.md).

**Historical logs are used.** All 685 cards, 3,150 contract rows: 3,082 admitted (1,291 stated probabilities, 1,791 outcome-only), 68 excluded with reasons. Positive historical study comparisons remain reported. [Per-card audit and historical scores](research/verification/framework_change_2026-11-16-4/historical_evidence/REPORT.md). Running new checks after settlement does not backdate a request, probability or publication time. When this was written (16 November 2026), no request or card had yet been sealed under this registration; the current count and verdict are in the predictive-advantage line of the Scoreboard. `NOT_YET_DEMONSTRATED` is not a statement that no historical learning occurred.

**Previous release - MDS-2026.11.16-v25.0 / CR-2026.11.16-R2 / P-2026.11.16-v25.0 / SCV-2026.11.16-v16: ONE-CHAT-v1.** Owner order 16 November 2026: the card one research chat writes for one game is the measured forecast. Each card ends with an `ONECHAT_V1` block (a probability for both sides of every supplied line, timing header, FACTS table); `ml one-chat intake` reads it, `ml one-chat score` measures it against 0.5 on supplied lines; the first 100 eligible games are the registered cohort and FREEZE-v1 holds until they are assessed. Also: STATS-ONLY-v2 (price-carrying sources may be used with the prices stripped), one version file (`VERSIONS.csv`), the deep loss register and card-game review clocks. [Brief](archive/superseded_2026-11-22/research/external/ONE_CHAT_BRIEF_v25.0.md), [plan](archive/superseded_2026-11-22/research/external/EVALUATION_PLAN_v25.0.md), [implementation](research/verification/framework_change_2026-11-16-2/IMPLEMENTATION.md).

**Records and repairs - CR-2026.11.16-R1 (16 November 2026).** On-request comprehensive audit of P-001 to P-685 ([report](research/verification/retrospective_2026-11-16-1/RETROSPECTIVE_REPORT.md)) and four defect repairs that change no forecast or recorded score ([implementation](research/verification/framework_change_2026-11-16-1/IMPLEMENTATION.md)). Method, prompt suite and scoring versions are unchanged. The improvement plan is a proposal awaiting owner decisions ([CHANGE_PROPOSAL](research/verification/framework_change_2026-11-16-1/CHANGE_PROPOSAL.md)).

**Earlier releases (v24.20 and before), dated notes and import sections:** [research/history/CURRENT_STATE_RELEASES.md](research/history/CURRENT_STATE_RELEASES.md); the full record is [CHANGELOG](CHANGELOG.md).

## Authority

Standing protocols (`ENV-v2`, `REF-v2`, `RETAIN-v2`, `MLSCOPE-v3`, `ML-SEP-v1`, `FREEZE-v1`) are summarised in [CORE.md](CORE.md) and linked from [ACTIVE_FILE_INDEX.md](ACTIVE_FILE_INDEX.md).

<!-- BEGIN GENERATED STATE (python -m ml state --write) -->

*Generated from the records; do not edit by hand. A test fails if this block differs from `python -m ml state`.*

| Item | Value |
|---|---|
| Versions (from `VERSIONS.csv`) | MDS-2026.12.03-v30.0 · CR-2026.12.03-R1 · P-2026.12.03-v30.0 · SCV-2026.12.01-v22 · SEL-2026.12.03-v6 |
| Highest canonical ID / next | P-716 / **P-717** (from the import mappings) |
| Historical cards used for training | 716 cards; 3212 admitted contract rows, 1421 with stated p; historical study, not prospective issuance |
| Active local mini | `NONE`; last / next local key `NONE` / `NONE` (footer) |
| Open cards in the active mini | 0 of 0: none |
| Frozen league-day events without settlement | 0: none |
| Learning store | view 18; 6124 events, 6124 results, 212 team-statistic rows, 485 player-availability rows |
| Adjustment ledger | 0 contract rows on 0 cards; 0 adjustment rows |
| Prospective shadow ledger | 12 frozen rows on 2 events (`research/prospective/CYCLE_SHADOW_LEDGER.csv`) |
| Effective settlements (imported local-key rows) | 959 rows, 71 revised by settlement imports, 0 UNRESOLVED |
| Permanently closed unattainable contracts | 9 exact rows; DO_NOT_RETRY; excluded from sporting scores |
| Active releases | none |

<!-- END GENERATED STATE -->

**Versions and pointers (hand-maintained):**

| Item | Value |
|---|---|
| Status | ACTIVE |
| Method | MDS-2026.12.03-v30.0 (generated from VERSIONS.csv) |
| Control revision | CR-2026.12.03-R1 (generated from VERSIONS.csv) |
| Scoring version | SCV-2026.12.01-v22 (generated from VERSIONS.csv) |
| Selection version | SEL-2026.12.03-v6 (generated from VERSIONS.csv) |
| Prompt suite | P-2026.12.03-v30.0 (generated from VERSIONS.csv) |
| Learning pipeline | MLSCOPE-v3 with ML-SEP-v1 (no promoted model) and LEARNLOG-v1; store, ledger and release values are in the generated block above. No active release: MLB-CYCLE-4, NHL-CYCLE-6 and NBA-CYCLE-4 were retired on 16 November 2026 (stale, zero frozen games); the declared card references are unchanged. One-chat intakes and scores: [research/one_chat/](research/one_chat/README.md). |
| Active local mini | NONE (owner instruction 12 November 2026, CR-2026.11.12-R1). The repository holds no active mini. Each research chat starts and keeps its own mini under its own distinct MINI_KEY (WORKFLOW prompt 2: parallel minis use distinct namespaces). The former files, all settled or empty, are in [archive/retired_active_minis_2026-11-12/](archive/retired_active_minis_2026-11-12/README.md) |
| Mini-log format | `mini-log-10` (in-progress `mini-log-2` through `mini-log-9` retain their format and issued cores) |
| Settlement format | `mini-settlement-10` with source discovery, attempts and closure / S1-S19 (settlement-9 and earlier retain original formats) |
| Freeze | None. Custody is the git history of `main` (CURRENT_RULES §9). Cards record the HEAD SHA they read. The last control manifest, `CONTROL_MANIFEST_2026-10-09-3.md`, is in [archive/controls/](archive/controls/). |
| Canonical IDs | Highest and next are in the generated block above (from the import mappings), and equal the line in GAME_LOG_STATUS_CURRENT.md; they are not repeated here |
| Reserved IDs | P-518 to P-522 |
| Active Combined Log | [prediction logs/PREDICTION_LOG_COMBINED_11.md](prediction%20logs/PREDICTION_LOG_COMBINED_11.md) |
| Previous parts | Parts 1 to 8, immutable; Part 6 keeps its original P-518 to P-522 source block; Part 7 closed with 51 originals P-550 to P-600; Part 8 closed with 22 originals P-601 to P-622; Part 9 closed 14 November 2026 with 37 originals P-623 to P-659; Part 10 closed 16 November 2026 with 26 originals P-660 to P-685 |
| Final settlement register | 153 retained records through P-637 (previous138 plus15 originals P-623–P-637), plus the separately imported historical P-638; P-584 is terminal. All new event finals established; the 2 Be1–Neptunas corner directions (P-630 R1/R6) are permanently closed UNATTAINABLE. Old rows, cohorts and later revisions remain in their original reports; the R3 report and globalqueue describe current limits. |

## Selection rules (provisional until the prospective window completes)

- **One-chat ranking (SEL-2026.12.03-v6, RANK-v6, owner order 3 December 2026):** for requests made from 4 December 2026 AEDT, calibrated chances, a 0.58 floor, depth, availability, reference-departure and driver rules, and record-based suspensions ([ml/rank_v6.py](ml/rank_v6.py), [table](research/one_chat/RANK_V6_TABLES.csv)). Earlier requests keep their own ranker.
- **Earlier one-chat ranking (SEL-2026.11.29-v5, RANK-v5, owner order 29 November 2026):** for requests made from 30 November 2026 AEDT, only lines with a direction (at least 0.55 given a decision) that pass the card's own checks (not CONTRADICTS_OWN_CENTRE, INCOHERENT_ACROSS_LINES, NO_RESULT_SOURCE or SENSITIVITY_FLIPS) are ranked, highest conditional p first; a card may have one ranked line or none. Earlier requests keep RANK-v4 (highest stated p, every priced line). The previous ranker is reported beside it by `ml.selection_shadow` (`RANK_V4_HIGHEST_P`). [RULES_REFERENCE](RULES_REFERENCE.md#one-chat-per-game-one-chat-v1-cr-20261116-r2).
- Only Rank 1 and Rank 2 count as wins (Rule T2). A Rank-1 loss gets a deep retrospection (Rule R1). Supplied contracts are reference only (Rule P4).
- `p_card` selection ceiling 90%, never a probability clip. Original Rank-1 gate: at least 62% and a 4-point lead over the best eligible non-complementary alternative. Primary order is decreasing p_card; Rank-2 floor 58% is disclosed. Joint failure is diagnostic; RET03 gate, RET04 different-quantity Rank 2 and XCARD6 diversification are separate frozen shadows. Up to four supported candidates; qualitative/NO_FORECAST research is retained.
- Source: [SELECTION_RULES.md](RULES_REFERENCE.md#part-b-selection_rules) (status PROVISIONAL).

## Scoreboard

- **Summary from the records (CARD-TRAIN-v1 run [2026-11-16-1](research/card_training/2026-11-16-1/REPORT.md), all settled cards P-001 to P-685).** 3,082 decisive rows on 656 cards. Rank 1: 381 W / 228 L, 62.6% (58.7% to 66.3%). Rank 2: 331 W / 249 L, 57.1% (53.0% to 61.0%). Ranks 3 and 4: 618 W / 494 L, 55.6%. Rows with a stated probability: 1,291 on 280 cards, Brier 0.2311, card-mean difference against a constant 0.5 of -0.0204 [-0.0312, -0.0096]; November chat-research rows -0.0017 [-0.0292, +0.0259] on 32 cards. 1,791 rows (58%) carry no number. Outcome-exposed and descriptive; no frozen same-row baseline exists for any of these cards.
- **Predictive advantage (ONE-CHAT-v3):** NOT_YET_DEMONSTRATED. On 29 November 2026 (intake 2026-11-29-1 with all three outcome files): 35 registered requests, 24 sealed cards and 11 `NO_FORECAST` dispositions, 0 custody problems; 1 game eligible (P-689) and 22 sealed games await a verified first play. Earlier: on 23 November 2026 the census closed for the first time: 19 registered requests, 13 sealed cards and 6 `NO_FORECAST` dispositions published on `forecast-seals`, with 0 custody problems. 1 game is eligible (P-689), and 12 sealed games await a verified first play. Cards are being sealed on `forecast-seals` (13 by 22 November 2026, from minis `20261118DA6D9F6251746B979F5895FA` and `20261120-495CEEB69E9540938CF6A7DAA7B546B4`); P-689 is the first with a verified pre-start server seal. The verdict, current mean, lower bound and assessed prefix are printed by `python -m ml one-chat score`. [Plan](research/external/EVALUATION_PLAN_v29.0.md).
- **Audit and its findings:** [on-request audit of 16 November 2026](research/verification/retrospective_2026-11-16-1/RETROSPECTIVE_REPORT.md).
- Earlier scoreboard notes (13 October to 10 November) and the 11 October retrospective summary: [history](research/history/CURRENT_STATE_RELEASES.md).
Full tables: [research/scoreboard/SCOREBOARD.md](research/scoreboard/SCOREBOARD.md).

- Nothing here is performance-certified.

**Implementation notes of 11–14 October 2026:** [research/history/CURRENT_STATE_IMPLEMENTATION_NOTES.md](research/history/CURRENT_STATE_IMPLEMENTATION_NOTES.md).

## Sources

- Register: [SOURCES.md](SOURCES.md) (rules, source register, adapter statuses, exclusions, reachability matrix). The source adapters and parsers were removed; the routes are used by hand.
- No lineage audit has established independent collection for any source. Treat independence as unknown.

## Models

- **New cards:** ANALYST_PRIMARY_V1 / UNCALIBRATED_ANALYST_PRIMARY, the frozen reference plus logged adjustments (ADJUSTMENTS_V1); code does the reference, the linter, the ledger and the freeze (MLSCOPE-v3). Historical MODEL_ASSISTED cards keep their labels. Rows that cannot be supported are bounded, qualitative or NO_FORECAST, never fabricated. The ML/RL workshop is used only in prompts 6 and 8.
- **Model workshop (2026-10-14):** fitted development models exist in [`ml/`](ml/README.md), with outputs and statuses in [research/model_shadow/STATUS.md](research/model_shadow/STATUS.md). All are `HISTORICAL_DEVELOPMENT`; no prospective lane has started, and these old historical outputs remain unadmitted. New primary cards use a separate freshly fitted per-event bundle, not these cached predictions.
- The 2026-10-09 numerical runtime and its model register are archived design notes ([NUMERICAL_MODEL_REGISTER.md](archive/root_documents_2026-10-14/NUMERICAL_MODEL_REGISTER.md)).

## Where things are

| Need | Document |
|---|---|
| Rules | [CURRENT_RULES.md](RULES_REFERENCE.md#part-a-current_rules), [METHOD.md](CORE.md#merged-method), [SELECTION_RULES.md](RULES_REFERENCE.md#part-b-selection_rules) |
| Operator prompts | [research/prompts/](research/prompts/README.md), [PROMPTS.md](PROMPTS.md) |
| Card, mini and log formats; self-audit checklists | [CARD_AND_LOG_TEMPLATES.md](CARD_AND_LOG_TEMPLATES.md) |
| Probability tables | [PROBABILITY_TOOLKIT.md](PROBABILITY_TOOLKIT.md) |
| League scoring levels | [LEAGUE_PROFILES.md](PARAMETERS.md#part-d-league_profiles) |
| Base rates and regimes | [BASE_RATES_REGISTER.md](PARAMETERS.md#part-c-base_rates_register) |
| Sources and reachability | [SOURCES.md](SOURCES.md) |
| Previous results | [ARCHIVE_USE_GUIDE.md](ARCHIVE_USE_GUIDE.md), [Previous Sports Results/README.md](https://github.com/danisgreat/Sports-Research/blob/2ea94f6f718d1f43c7af9e567008495114ef9cef/Previous%20Sports%20Results/README.md) |
| Scoring | SCV-2026.12.01-v22 (generated from VERSIONS.csv) |
| Verification | [VERIFICATION_PROTOCOL.md](VERIFICATION_PROTOCOL.md) |
| Proposed improvements | [HYPOTHESIS_REGISTER.md](HYPOTHESIS_REGISTER.md) |
| Retrospective and recommendation status | [FRAMEWORK_RETROSPECTIVE_2026-10-09.md](archive/root_documents_2026-10-14/FRAMEWORK_RETROSPECTIVE_2026-10-09.md); latest audit [retrospective_2026-11-16-1](research/verification/retrospective_2026-11-16-1/RETROSPECTIVE_REPORT.md) (on request, P-001 to P-685) with its [improvement plan](research/verification/framework_change_2026-11-16-1/CHANGE_PROPOSAL.md); earlier cohort retrospectives of 11, 16 and 21 October under research/verification/ |
| Historical root documents archived 2026-10-14 | [Archive index](archive/root_documents_2026-10-14/README.md); [old-path recovery](HISTORICAL_LINK_INDEX.md#root-document-archive-2026-10-14). Navigation change only; all IDs, grades and versions unchanged. |
| Superseded documents | [archive/superseded_2026-10-09/](archive/superseded_2026-10-09/README.md), `archive/controls/` |

**Local research record and updated-document delivery (owner update, 16 October 2026).** Defined in [MINI_LOG_IDENTITY_PROTOCOL](WORKFLOW.md#part-b-mini_log_identity_protocol); summarised in [CORE](CORE.md) §2.

## Combined Log rollover — 2026-11-16T19:19:56+11:00

Active destination: [Part 11](prediction%20logs/PREDICTION_LOG_COMBINED_11.md); Part 10 closed after 1,530,426 bytes / 26 originals P-660–P-685 (1.5 MB threshold exceeded; owner order of 16 November). Highest P-685 / next P-686 and reserved P-518–P-522 unchanged by the rollover; zero IDs consumed. [Rollover receipt](research/verification/combined_rollover_2026-11-16-1/README.md), [queue continuity](research/verification/combined_rollover_2026-11-16-1/QUEUE_CONTINUITY.md).

## Settlement revisions import — 2026-11-16T19:22:52+11:00

Prompts 3→4 under the owner order of 16 November (S-1). The 53 rows left UNRESOLVED by the 14 and 15 November imports (P-647, P-661, P-662, P-664, P-678, P-683) are settled as revision-2 from the captures the owner's source recovery saved: 26 WIN, 27 LOSS; the effective view now holds 0 UNRESOLVED rows. The two WBBL six-over grades rest on a one-run threshold bound; three second-lineage checks stay open with grades settled. One deep loss review (P-662, first lean). Six addendum blocks appended to Part 11 with exact readback. [Report](research/verification/settlement_import_2026-11-16-1/CANONICAL_IMPORT_REPORT.md). CARD-TRAIN-v1 rerun: [research/card_training/2026-11-16-1](research/card_training/2026-11-16-1/REPORT.md) (3,082 rows admitted, 2,858 scored; conclusions unchanged).

## Settlement, audit, canonical import and archive — 2026-11-29T20:30:00+11:00 (P-704–P-716)

Prompts 3→4 on chat minis `MINI202611257E4F4FBD` (10 requests), `MINI20261129FROS7B21` (2) and `MINI20261129T0949A` (4): 11 sealed cards, 1 check-only card, 1 card the chat could not publish, 1 summary-only record and 2 requests without a card. Archived byte-exact at [archive/settled_minis_2026-11-29/](archive/settled_minis_2026-11-29/README.md). 13 cards imported as P-704–P-716: 54 rows, 26 WIN / 26 LOSS / 2 UNRESOLVED (the Heat 6-over line, P-705); Rank 1 5W / 7L, Rank 2 7W / 6L; mean card Brier 0.263 (`d = −0.013`). 13 deep loss reviews; `UNMEASURED_AVAILABILITY_PRICED` gains P-711, P-715 and P-716. Five terminal `NO_FORECAST` dispositions published on `forecast-seals`, closing the request census. No game is Track P-eligible: first play is unverified on all 11 sealed cards. CARD-TRAIN-v1 run [research/card_training/2026-11-29-1](research/card_training/2026-11-29-1/RECEIPT.csv): 716 cards, 3,280 rows ingested, 3,210 admitted (1,419 with stated p), 70 excluded, 2,986 scored walk-forward; a study only (ML-SEP-v1). [Settlement](research/verification/mini_import_P-704_P-716_2026-11-29-1/SETTLEMENT.md) · [Audit](research/verification/mini_import_P-704_P-716_2026-11-29-1/AUDIT_REPORT.md) · [Import](research/verification/mini_import_P-704_P-716_2026-11-29-1/CANONICAL_IMPORT_REPORT.md).

## Settlement, audit, canonical import and archive — 2026-11-23T07:00:00+11:00 (P-697–P-703)

Prompts 3→4 on GitHub mini `20261120-495CEEB69E9540938CF6A7DAA7B546B4` (3 sealed cards, 4 refused drops, 7 registered requests). Archived byte-exact at [archive/settled_minis_2026-11-22/20261120-495CEEB69E9540938CF6A7DAA7B546B4/](archive/settled_minis_2026-11-22/20261120-495CEEB69E9540938CF6A7DAA7B546B4/README.md). All 7 cards settled: 30 rows, 15 WIN / 15 LOSS, 0 UNRESOLVED; Rank 1 3W / 4L, Rank 2 2W / 5L; mean card Brier 0.2498. 9 deep loss reviews. No game is Track P-eligible: first play is unverified on all three sealed cards. [Settlement](research/verification/mini_import_P-697_P-703_2026-11-22-2/SETTLEMENT.md) · [Audit](research/verification/mini_import_P-697_P-703_2026-11-22-2/AUDIT_REPORT.md) · [Import](research/verification/mini_import_P-697_P-703_2026-11-22-2/CANONICAL_IMPORT_REPORT.md).

## Settlement, audit, canonical import and archive — 2026-11-22T17:40:00+11:00 (P-686–P-696)

Prompts 3→4 on GitHub mini `20261118DA6D9F6251746B979F5895FA` pulled from `origin/forecast-seals` (10 sealed cards, 12 registered requests) and `origin/card-drops` (`G0001` unsealed card + `G0004` superseded draft). Archived byte-exact at [archive/settled_minis_2026-11-22/20261118DA6D9F6251746B979F5895FA/](archive/settled_minis_2026-11-22/20261118DA6D9F6251746B979F5895FA/README.md). All 11 carded games imported to [Part 11](prediction%20logs/PREDICTION_LOG_COMBINED_11.md) as **P-686–P-696** (46 rows: 23 WIN, 23 LOSS, **0 UNRESOLVED**; Rank 1 8W/3L, Rank 2 5W/6L; card-mean Brier 0.2422, `d = +0.0078` all 11 / `+0.0051` 10 sealed; 22/22 blocks verified byte-exact). Non-card keys `G0004` and `G0007` (`NO_FORECAST`) consumed 0 IDs. 10 deep loss reviews (`DLR-2026-11-22-001`–`010`) appended to `research/deep_loss/DEEP_LOSS_REGISTER.csv`. Track P (`ONE-CHAT-v3`): `P-689` (`G0005`, AHL) is the first game with verified pre-start server seal and official first-play capture; intake saved at `research/one_chat/intake/2026-11-22-1` and captured outcomes at `research/one_chat/outcomes/2026-11-22-1/OUTCOMES.csv`. No predictive advantage is certified; `FREEZE-v1` holds. [Settlement](research/verification/mini_import_P-686_P-696_2026-11-22-1/SETTLEMENT.md), [Audit](research/verification/mini_import_P-686_P-696_2026-11-22-1/AUDIT_REPORT.md), [Import report](research/verification/mini_import_P-686_P-696_2026-11-22-1/CANONICAL_IMPORT_REPORT.md). CARD-TRAIN-v1 rerun: [research/card_training/2026-11-22-1](research/card_training/2026-11-22-1/REPORT.md) (696 cards, 3,128 admitted rows, 1,337 with stated p, 2,904 scored walk-forward; conclusions unchanged).
