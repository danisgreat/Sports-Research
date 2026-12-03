# Amendment to EVALUATION_PLAN_v29.0 · 3 December 2026 · v30.0 (CR-2026.12.03-R1, SEL-2026.12.03-v6)

Owner order of 3 December 2026: implement the improvements of the [audit of 3 December 2026](../verification/audit_2026-12-03-1/AUDIT_REPORT.md).
The plan file itself is unchanged, and so is every seal's binding to it; this amendment governs requests made from
**4 December 2026 00:00 AEDT** (`2026-12-04T00:00:00+11:00`).

## What is not changed

- The population, custody, sealing, settlement deadline, first-play rules (including [FIRSTPLAY-PROXY-v1](EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-01.md)) and the census.
- The statistic: d = 0.25 minus the game's mean decisive-row Brier score on every priced supplied line, the empirical-Bernstein
  confidence sequence, its lambdas (0.5, 0.7, 0.9), alpha 0.05, the practical threshold 0.01, the 600-game horizon and the
  first-100 checkpoint. The sequence is continuous across the boundary; games are never rescored by the new rules.
- Every card's probabilities are the chat's, read from the sealed block and never changed.

## What changes, and why it does not touch the statistic

The plan said "the card protocol and selection policy remain frozen". Ranks were already descriptive (they do not enter d),
and the owner changed them before (RANK-v5, 29 November 2026). This amendment records three further changes at a dated
boundary, so every game's protocol is known from its request time:

1. **Card protocol (brief [v30.0](ONE_CHAT_BRIEF_v30.0.md)).** Chats start from a repository data pack and reference
   (DATA-PACK-v1) and price with SR-KIT-v30.0 (regulation-tie and NFL key-number shapes measured from results). The card format
   (ONECHAT_V1) is unchanged.
2. **Comparator.** `ml one-chat prepare` now freezes the repository reference probability (TEAM-CENTRE-v2 through the kit) into
   the request's CONTRACTS.csv as `baseline_p`, with its recipe, history date and team sample in `baseline_id`, before research.
   This is the plan's "league sporting-data-only comparator, reported on identical rows only where its probability, recipe and
   provenance were frozen in the original request's CONTRACTS.csv". `ml one-chat score` already reports it
   (`baseline_paired_games`, `card_minus_baseline_mean`, `_lo`, `_hi`). It is a secondary, descriptive comparison: it decides
   nothing, and a request without a reference keeps `UNAVAILABLE:<reason>`.
3. **Ranks (RANK-v6, [ml/rank_v6.py](../../ml/rank_v6.py)).** Calibrated chances from the settled record, a 0.58 floor, depth
   and availability exclusions, sport and family suspensions from the record, one pick per driver. The constants are frozen in
   [RANK_V6_TABLES.csv](../one_chat/RANK_V6_TABLES.csv), SHA-256 pinned in the code.

## Working measures (secondary, descriptive, never the verdict)

At 600 games the sequence is too slow to steer the framework (about a year and a half at the November rate). Alongside it,
`ml one-chat score` and `ml audit-metrics` report after every import:

- the paired Brier difference against the frozen reference, card by card, with its interval;
- the Rank 1 and Rank 2 record by ranker version, with stated and calibrated chance against the result;
- the share of ranked lines and the share of cards with no pick.

## FREEZE-v2 and the review point

No statistical, selection, kit or card-format change until **100 RANK-v6 picks** have settled (bug fixes that change no output,
source and data refreshes excepted). Changes proposed before then run as shadows scored on the same rows. At 100 picks the
owner reviews: the calibration factors and the floor are re-estimated from all settled results, every suspended cell is
re-tested by the same rule, and each v30.0 hypothesis in the [register](../../HYPOTHESIS_REGISTER.md) gets a verdict. Any
change is a new ranker version with its own table and start date.
