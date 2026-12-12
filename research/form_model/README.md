# Forecast models trained on 12 December 2026

**Use for research only.** These are historical tests on data collected after many of the events. The model improved overall winner probabilities against a simple Elo comparison. The test of the original two picks found no improvement on matched cards. No picks were issued or promoted. Live ranks, logs and prospective scoring are unchanged.

[How to research a new game](PREGAME.md) · [Example messages](example_requests.txt) · [Evidence template](evidence_template.csv) · [Model code](../../ml/form_model/)

## What the tests showed

| Question | Historical result | Interpretation |
|---|---|---|
| Who won when there was a decisive winner? | 38,926 games in 104 competitions in 2026. Accuracy 65.07% vs Elo 63.54%. Brier 0.21441 vs 0.22427. | 4.40% lower squared probability error overall. Paired model minus Elo −0.00986, approximate 95% interval −0.01225 to −0.00748 across 49 calendar weeks. An exact 50% forecast receives half credit for accuracy. |
| Did this hold for the main basketball leagues? | NBA 0.20861 vs 0.20713, NBL 0.24495 vs 0.23155, EuroLeague 0.22585 vs 0.22519. | Lower Brier is better. All three favoured Elo. The pooled basketball model benefited from many college games. |
| Do score forecasts capture margin and total together? | 23,055 eligible games in 59 competitions. Joint distribution test 0.16900 vs 0.17725 for unconditional competition history. | Average Brier across nine combinations of historical score thresholds. This does not measure wins on requested lines. |
| Can stated probabilities be improved? | 432 decisive rows with a stated probability on the November test. Brier 0.24600 vs 0.24687. | Equal-card difference −0.00127 with an approximate interval of −0.00283 to +0.00029. Only three weeks, several repeated views. No reliable improvement shown. |
| Did both picks win? | Of 78 test cards, original ranks supplied 52 unique pairs with 14 both wins. The two-driver rule supplied 33 with 9 both wins. The original picks also won both on 9 of those same 33. | Two-pick coverage fell from 66.7% to 42.3%. A 58% floor supplied six pairs and won both once. No basis for a high-confidence pair promise. |

[Per sport](2026-12-12/scores.csv) · [Per competition](2026-12-12/competitions.csv) · [Validation](2026-12-12/validation.csv) · [Score tests](2026-12-12/score_tests.csv) · [Card results](../training_releases/models_2026_12_12/form/card_scores.csv) · [Pair grades](2026-12-12/pairs.csv) · [File hashes](../training_releases/models_2026_12_12/form/FILES.csv)

## Run from the repository root

Follow the [quick start](../../MODEL_QUICKSTART.md). With no folder specified, verify checks the portable fitted files. The sample matchup below is a syntax demonstration. It makes no claim about an actual fixture.

```powershell
python -m ml.form_model verify
python -m ml.form_model plan research/form_model/example_requests.txt
python -m ml.form_model teams "Basketball/NBL"
python -m ml.form_model game "Basketball/NBL" "Adelaide 36ers" "Tasmania JackJumpers" 2026-12-13 --pair -2.5 over 181.5
python -m ml.form_model card research/form_model/example_card.csv
```

- **plan** accepts the pasted multi-game format in a UTF-8 file. It creates an offline research checklist, proposed contract definitions and unverified source leads. For a new event check the actual fixture, permitted sources, lineup, weather and timing separately. The existing `python -m ml source-ladder --help` describes live source checks and collection. A retrieved page still needs verification. Passes and gaps must be retained.
- **game** takes exact competition and participant names, home first for team sports, and the event date in the same calendar as the source. Use `--neutral` where appropriate and `--surface Hard`, `Clay`, `Grass` or `Carpet` for tennis. The default model accepts dates after 12 December 2026. Check the last observed game for each participant. Missing recent games, aliases or roster changes can make projections stale. The date does not refresh the data.
- **--pair** is optional. Supply the signed handicap for the first team, then over or under and the total. Whole and half units only. It estimates raw win, loss, push and both-win probabilities from the same past score pairs. The winner classifier is separate and conditional on a decisive result. Hockey score pairs are regulation only, while the winner uses the recorded final outcome. Check the endpoint before using any estimate. No cricket, tennis, AFL, corner, first-half or other period score models. Extreme lines can have sparse tails. Treat sample zeros and ones as uncertain.
- **card** expects one already ranked card with contract, sport, family, rank and stated p. The synthetic file illustrates the schema. Use decision-conditional probabilities. This adjusts confidence and flags two historical research screens. Neither predicts the chance of both wins by multiplying the two numbers.
- **train** rebuilds from the local v30.1 files and current effective logs. Use `python -m ml.form_model train --out research/form_model/replay_01 --through 2026-12-12` with a new folder. Use `python -m ml.form_model --folder research/form_model/replay_01 verify` to check hashes. The evaluation windows stay fixed. A later refit including these test games must never be scored on them as unseen. Source tables are local and may be absent from a fresh clone.

## Methods and limits

**Games.** The local training manifest identifies the v30.1 tables, with cricket data from Cricsheet. No merge with overlapping bulk collections. Of 275,727 candidate game records, 264,418 contributed history. The final winner fits use 252,114 decisive games. Draws can affect prior form without being winner labels. Exclusions include non-completed tennis, 478 tennis tournament records whose waiting periods crossed a year boundary, missing linked identities, ambiguous same-day repeats outside baseball, non-winning cricket outcomes, zero-zero rugby and unavailable dates. Team names are literal. Dates, venue flags, coverage and outcomes are only as reliable as the source tables.

Game features include two Elo speeds, adjusted margins, recent form, rest, workload, venue, volatility, prior experience and tennis surface results. Results enter the next day, after cricket finishes or 21 days after a tennis tournament starts because individual dates are missing. This is a retrospective timing assumption. Tennis and cricket use neutral, symmetric comparisons. Ratings update as earlier games become available. Coefficients are fitted before each evaluation year. Lowest pooled 2024–25 validation Brier per sport chooses fixed Elo, fitted Elo, ridge logistic, histogram boosted trees or a 65/35 logistic and tree blend. The 2026 predictions precede the final refit. Models are saved in JSON and sample predictions were checked against the fitted estimators.

**Scores.** Separate ridge regressions estimate margin and total using earlier results. Require 60 prior competition games and five per team. Comparisons use 2024–25 out-of-year predictions and outcomes in the same competition, at least 100 historical games, weighted by similarity of projected margin and total. The bandwidth uses the 50th neighbour with a minimum scale. The test evaluates the joint cumulative probabilities at the prior margin and total quartiles. The refit adds 2026 outcomes to the comparison archive. These scores do not include live personnel or weather effects.

**Cards.** Effective history covers P-001 through P-716, 3,280 rows. Of 3,212 decisive dated rows, 1,421 supplied p and 1,584 had positive ranks without p. The other 207 had neither input. Rank-only estimates never qualify for pair selection. Each card has unit training weight. A seven-day buffer approximates result availability. Weekly September–October validation chose a shared log-odds multiplier over unadjusted and sport/family adjustment. The final coefficient is 0.83445. Historical p definitions can vary, especially for pushes. The test requires November or later and P-639 onward. Twelve cards with multiple ranked views were retained in the denominator and excluded from the unique pair comparison. [Separate views](2026-12-12/pairs_by_view.csv) are dependent. No score verifies that archived forecasts were available before play. See the [pregame process](PREGAME.md) for prospective testing.
