# v29.5 · CR-2026.11.29-R1 · research rules from the P-704 to P-716 audit

Owner order of 29 November 2026: audit the three supplied minis, import them, add the rule changes the learnings support so the top two picks win as often as possible, and make StatMuse the primary statistics source for the NBA, NFL, CFB, FC, NHL, MLB, WNBA and the top European soccer leagues.

Evidence: [settlement](../mini_import_P-704_P-716_2026-11-29-1/SETTLEMENT.md) and [audit](../mini_import_P-704_P-716_2026-11-29-1/AUDIT_REPORT.md) of P-704 to P-716 (13 cards, 54 rows), and the deep loss register (`python -m ml deep-loss tally`).

## What changed

All six rules are in [ONE_CHAT_BRIEF_v29.5](../../external/ONE_CHAT_BRIEF_v29.5.md#research-rules-v295), which replaces ONE_CHAT_BRIEF_v29.2 (archived unchanged at `archive/superseded_2026-11-29/`). The five covered sport prompts and SOURCES §2.3 point to them.

| Rule | What a card must do | Evidence |
|---|---|---|
| **STATMUSE-PRIMARY-v1** | Take every statistic from StatMuse first for the NBA, WNBA, NFL, CFB, NHL, MLB and StatMuse FC soccer. Use another permitted source only when StatMuse lacks the figure, fails or conflicts with an official page, and name it. Official pages stay the authority for schedule, availability, lineups, the not-started page and results. NCAAB keeps its routes (StatMuse `/cbb/` returns 404). | Owner order. `ml source-audit`: StatMuse `ALLOWED` for the Claude agent, ChatGPT browsing and scripts (29 Nov 2026). At settlement StatMuse box scores matched Fox Sports on all 9 NBA/NHL finals and FotMob on the Serie A final. |
| **AVAIL-SIZE-v1** | A top-rotation player listed OUT, doubtful or questionable is measured from the team's own with-and-without games (at least 3, shrunk by n/(n+5)) and the line marked `MEASURED`. Otherwise the card runs a declared stress case (season scoring removed, half replaced); if that flips the side, the line is `UNPRICED`. | `UNMEASURED_AVAILABILITY_PRICED`: the routed group now has 7 reviews on 5 games, plus P-711. P-716 (lost by 38) and P-715 flipped under their own printed cases. This applies the standing owner rule that research moves the forecast its way, sized. |
| **AVAIL-LATE-v1** | In leagues with official injury or lineup reports, availability comes from the latest report in the three hours before the scheduled start. An early request, or one whose date is wrong by more than six hours, is registered and researched in that window. | P-711: sealed 23h55m early; four Knicks listed doubtful or questionable were ruled out before tip. |
| **SENS-FLIP-v1** | The block header `sensitivity_flips` lists every line whose side flips under a scenario the card prints, and the opening paragraph says why. Such a line is scored but not ranked (RANK-v5). | P-705, P-709, P-715, P-716: all four flipped under their own scenarios and all four lost. |
| **CARD-RETAIN-v1** | The returned mini is a mini-log-10 file with every card's full bytes, published or not. | T0949A G0002: only rounded percentages survive; no canonical ID. FROS7B21 G0001 survived only because the chat kept it in its log. |
| **SIGN-CHECK-v1** | A chat that registers a request asks the owner to confirm a handicap whose plus line goes to the clear favourite. | P-710 (Illinois +26.5). |

## Ranker change (SEL-2026.11.29-v5, RANK-v5)

On 29 November 2026, after seeing the evidence below, the owner ordered the ranking rule changed.

- **The rule.** For requests made on or after 30 November 2026 AEDT, the favoured side of each priced line is ranked by its probability given a decision (stated p over the sum of the line's priced sides), highest first. A line is left unranked (`RANK_EXCLUDED`) in two cases:
  - that probability is below 0.55;
  - the line is flagged `CONTRADICTS_OWN_CENTRE`, `INCOHERENT_ACROSS_LINES`, `NO_RESULT_SOURCE` or `SENSITIVITY_FLIPS`.

  `SENSITIVITY_FLIPS` comes from the new optional `sensitivity_flips` header. A card may have one ranked line or none.
- **Why these criteria.** They are the SELECT-SHADOW-v2 SIGNAL filters, fixed on 23 November before any of these results, plus the card's own declared sensitivity flips. No threshold was read off settled results.
- **What it does not touch.**
  - Earlier requests keep RANK-v4 (highest stated p, every priced line): rebuilding intake 2026-11-29-1 gives byte-identical files.
  - The Track P statistic scores every supplied line against 0.5 and does not use the rank, so the registered test continues.
  - An unranked line is still scored.
- **Evidence so far, honestly.** On the 24 sealed development cards, RANK-v4 went 22W / 25L (46.8%) in its top two. The SIGNAL filters went 12W / 15L (44.4%), with a pair on 9 of 24 cards. In P-704 to P-716, lines with a lean went 6W / 9L and coin-flip lines 6W / 4L. Nothing here shows the new rule wins more often. It is adopted on principle: a pick should be a line the card itself says has a direction and survives its own checks.
- **Measuring it.** `ml.selection_shadow` now reports the previous ranker as `RANK_V4_HIGHEST_P` beside the registered rank on every run. That makes the RANK-v5 against RANK-v4 comparison descriptive from the first new card. The registered SELECT-SHADOW-v2 decision (§4) and its plan file are unchanged. For new cards its SIGNAL variant is close to the new ranker, so the RANK_V4 comparison is the informative one.

## What did not change

- **The kit, scoring and EVALUATION_PLAN_v29.0.** Sealed cards are never rewritten, and no game was rescored.
- **AVAIL-SIZE protects the top two without code:** a line written `UNPRICED` is never scored or ranked.

## Added to the v30.0 list (owner decision and new registration)

1. A full-member T20I competition row, or a team-strength tier, in place of the all-T20I prior (P-709).
2. An NCAAB competition row in place of the FIBA-40 family prior (P-704, P-710).
3. A measured back-to-back effect on totals (P-714 and the summary-only Pacers game; `BACK_TO_BACK_FATIGUE_TOTAL_OVER` 2 reviews).
4. A registered both-won decision test of RANK-v5 against RANK-v4 (a SELECT-SHADOW-v3 registration), once enough post-change cards exist to power it.

## Checks

`python -m ml state --restamp` stamped P-2026.11.29-v29.5 and SEL-2026.11.29-v5 into the prompt files and CORE. New tests: `ml/tests/test_v29_5_rank.py`. `python -m ml state --write` regenerated the state blocks. The full test suite ran on the release (result in the pull request).
