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
| **SENS-FLIP-v1** | The card's opening paragraph names every line whose side flips under a scenario the card prints. Report only. | P-705, P-709, P-715, P-716: all four flipped under their own scenarios and all four lost. |
| **CARD-RETAIN-v1** | The returned mini is a mini-log-10 file with every card's full bytes, published or not. | T0949A G0002: only rounded percentages survive; no canonical ID. FROS7B21 G0001 survived only because the chat kept it in its log. |
| **SIGN-CHECK-v1** | A chat that registers a request asks the owner to confirm a handicap whose plus line goes to the clear favourite. | P-710 (Illinois +26.5). |

## What did not change, and why

- **The kit, the registered ranker, the scoring rule and EVALUATION_PLAN_v29.0** are unchanged (FREEZE-v1). Sealed cards are never rewritten. The Track P registration continues; no game was rescored.
- **No-direction rows are still ranked.** In this batch, top-two rows within 0.05 of 0.5 went 6W / 4L, and rows with a lean went 6W / 9L. Thirteen games cannot separate those, and a threshold read off settled results would overstate a forward result (caution recorded on 22 November). Unranking them is the test SELECT-SHADOW-v2 runs before any adoption.
- **AVAIL-SIZE needs no ranker change to protect the top two.** A line written `UNPRICED` is never scored or ranked, so an absence-driven lean like P-716's stops reaching rank 1 or 2.

## Added to the v30.0 list (owner decision and new registration)

1. A full-member T20I competition row, or a team-strength tier, in place of the all-T20I prior (P-709).
2. An NCAAB competition row in place of the FIBA-40 family prior (P-704, P-710).
3. A measured back-to-back effect on totals (P-714 and the summary-only Pacers game; `BACK_TO_BACK_FATIGUE_TOTAL_OVER` 2 reviews).
4. A registered ranker that skips lines flagged `SENSITIVITY_FLIPS` or with unmeasured major absences, once SELECT-SHADOW-v2 or a registered successor has prospective evidence.

## Checks

`python -m ml state --restamp` stamped P-2026.11.29-v29.5 into every prompt file and CORE. `python -m ml state --write` regenerated the state blocks. The full test suite ran on the release (result in the pull request).
