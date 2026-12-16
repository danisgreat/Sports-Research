# What happened to the original top two

The original [OneChat ranks](pairs.csv) produced **six both-win pairs in 24 attempts** across 44 cards. Eleven pairs won one leg and seven lost both. All 24 were RANK-v4. RANK-v5 issued four single ranks across five cards. RANK-v6 issued no ranks across 15 cards. The record supplies no direct estimate of RANK-v6 pair accuracy.

| Population | Cards | Pairs | Both | Exactly one | Neither |
|---|---:|---:|---:|---:|---:|
| OneChat admitted | 44 | 24 | 6 | 11 | 7 |
| OneChat eligible at 6 December audit | 33 | 20 | 5 | 8 | 7 |
| OneChat in that audit's assessed sequence | 28 | 20 | 5 | 8 | 7 |
| ZIP reported primary pair, PASS | 33 | 11 | 5 | 4 | 2 |
| Sacramento after start, PASS | 1 | 1 | 0 | 1 | 0 |

The OneChat subsets overlap. Two late seals, one unverified first play and one post-start issue separate the 24 ranked pairs from the 20 pairs in the [archived sequence](../../../verification/audit_2026-12-06-2/SEQUENCE.csv). Eligibility here reproduces the [archived classification](../../../verification/audit_2026-12-06-2/COVERAGE.csv) through 6 December. No new eligibility assessment or prospective qualification was made. Some cards also appear in older combined logs. Do not aggregate cohorts.

## How to interpret probabilities

- OneChat pairs use recorded ranks 1 and 2 on different labels. Individual probabilities are carried exactly as stored. No paired probability was recorded in the intake. The audit does not multiply individual probabilities. The [194 original sides](onechat_sides.csv) match all 198 outcome rows after four agreeing repeated sides count once.
- Of 33 ZIP requests, 12 had no forecast, eight were missing original outputs, two were unsupported and 11 included a reported joint selection despite a PASS decision. For those 11 the mean reported joint probability was 32.92% and the descriptive binary Brier score was 0.26439. Three complete joint matrices allowed a maximum check. Eight partially recovered reports use the selection identifier, without filling in missing cells. The prior BBL comparator is excluded. ZIP component order is the recorded joint order, not a marginal rank.
- [The Sacramento log](../../../sport_models/game_logs/2026-12-14-nba-0022600354.csv) contains four mutually exclusive outcome cells for one post-start game. The maximum saved joint probability of 27.73% was Sacramento +5.5 and over 230.5. Only the total won. All four cells and the two older probability fields remain in [the views table](post_start_views.csv). There was no actionable pregame selection.
- [Marginal sensitivity](marginal_sensitivity.csv) separately forces two different labels by highest stated probability. OneChat has 13 both-win outcomes on 42 cards under that rule. Six ZIP cards had complete individual probabilities. None won both legs when forced this way. On Florida–Boston the selected joint side Boston won despite its smaller individual probability. Missing probabilities stay blank. Different coverage and the tiny incomplete sample make the figures unsuitable for choosing a new policy.

Run `python audit.py` in this folder to verify and regenerate [the inventory](events.csv), [pair outcomes](pairs.csv), [summary](summary.csv) and [input digests](sources.csv). Dates and probabilities are taken from the saved material. This analysis uses no fresh model estimates or selection based on final scores.
