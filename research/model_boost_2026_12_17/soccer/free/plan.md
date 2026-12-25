# Soccer, bookmaker-free round: plan (written 22 December 2026, before any variant was scored)

**Incumbents.** MAIN = ../predict.py (walk-forward folds). LAYER = the score-only GLM layer of ../improve_model with its
frozen settings and *without* the data-agent feature groups (their "recommended" flags used test years).

**Data.** Drive bundle soccer/tables (895,167 games to 15 Dec 2026). Folds are rebuilt from it with the unchanged
experiments.py, then checked against the committed result files and the saved fits in the Drive bundle.

**Years.** Development 2016-2022 chooses. 2023 to 15 Dec 2026 is *exposed* (earlier agents looked at it many times). It can
veto, never choose. Every fit for year Y uses years Y-6..Y-1; every online state uses earlier dates only.

**Score.** W/harness/score.py, paired log loss, game bootstrap. Primary rows: *realistic lines* = served half lines where
MAIN gives 0.20-0.80 (the row set is fixed by MAIN, so no variant picks its own rows). Secondary: all served lines.

## Variants (8, each tried per family: total goals FT, first-half goals FH, corners C)
1. LAYER alone against MAIN (confirmation).
2. CAL: one smooth calibration per family (intercept, slope, and a term in the standardised distance of the line), fitted
   on past years at realistic lines only, in place of separate per-line Platt fits.
3. DISP: count spread that varies by competition (shrunk online variance ratio) and by mismatch |log mean home/away|.
   This is where a home/away goal correlation can matter for a total.
4. FAST: a second, fast competition offset (120 days, 40 pseudo-games, so only big leagues move) and an all-soccer 60-day
   scoring-level offset: season-stage and scoring drift, time decay by league size.
5. STAGE: season stage (days since the competition's season break) and newcomers (team's games in this competition over
   the last 400 days below 5): promoted-team prior and faster early-season learning.
6. SPEED: stage-1 ratings run again at a faster and a slower learning rate, added as extra log means.
7. JOINT-H: dependence between first-half and second-half goals beyond the two means.
8. JOINT-C: dependence between corners and goals beyond the means.

Red cards: the games table has no red-card column, so that idea is not tested.

## Rule
- Pieces 2-6 are each added alone to LAYER. A piece is kept for a family only if its development interval against LAYER at
  realistic lines is wholly below 0. Kept pieces are combined, and the combination must also beat LAYER on development.
- Veto: the final family model must not be worse than LAYER or MAIN on the exposed years (point estimate <= 0).
- 7 and 8 are kept only if the joint log loss of real contract pairs improves on development with an interval below 0
  against the independent version, and the exposed years do not reverse it.
- Nothing kept = LAYER is served. No price or line enters any fit; a line is only the threshold.

# Addendum: who is playing (identity), written before any of it was scored

**Fault.** Names were matched without looking at the kind of side. Women's, under-age and reserve sides could get the senior men's
ratings, and an unknown competition was replaced by the home side's last one, whatever that was.

**Identity.** `kinds.py` gives every side a kind from its name AND its competition: men, women, an age group, reserve, and
combinations. A side or competition is only ever matched inside its own kind (and, for competitions, its own country). No match = unknown.

**What to serve when something is unknown.** Decided on games to 15 Dec 2026 only; nothing from the fresh games is opened or used.
- Test: 10 random groups of competitions are taken out of the history in turn, the ratings are walked again without them, and the
  games taken out are predicted as an unseen competition. Unknown sides are sides without an earlier game. Known competitions with an
  unknown side are read from the existing walk-forward rows.
- Centre of an unseen competition, 3 candidates: A home side's last competition of the same kind (old rule); B the last league of
  either side in the same country, else the average of that kind; C always the average of that kind.
- Spread: per class (competition seen or not x 0, 1 or 2 unknown sides) one shrink factor of the log mean to the centre and one extra
  variance, fitted on 2016-2019, judged on 2020-2022, checked on 2023 to 15 Dec 2026.
- Lines: the fixed half lines whose overall over rate is 20-80%.
- Rule: serve the centre with the lowest log loss in 2016-2022. Use shrink and extra variance only if better in 2020-2022 with the
  interval below 0. **Refuse** a class when it does not beat the plain over rate of its kind in earlier years with the interval below 0
  (then p says nothing about this game), or when fewer than 3 competitions of that kind exist to test it on.
- p for games with both sides and the competition matched must stay exactly the same.

Second addendum (22 Dec 2026, before any check of p): a league that is stored under another name ("SERBIA: Super Liga" = "Serbia top
tier") counts as known when both sides played their last league games in it, it has the same kind and country, and the request does not
name a cup or, for a league that is not running at the moment, a lower division. This is a rule about names; no result is used.
Last-played dates that ml/boost/schedule.py read under one spelling are replaced by the latest date under any spelling of the same side.

What departed from the addendum (22 Dec 2026). (1) The unknown-side test was scored twice. In the first run, games of known
competitions with an unknown side came from rows that hold none (goals) or meant "no corner history" (corners); the second run rebuilt
them as games of a side without any earlier game. That changed one decision: corners with one unknown side went from served to refused.
(2) After the first run I added "not worse in 2023-26" as a further condition for serving. In the second run it changes no decision.
