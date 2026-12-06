# Why following the picks loses money · 6 December 2026

Asked by the owner on 6 December. Descriptive only: every result was known first, and nothing here changes a card,
grade or rule (FREEZE-v2). No price, odds or tip was read. The owner's actual bets, stakes and odds are not
recorded anywhere, so profit and loss cannot be computed; win rates can.

**Data:** every priced, settled line of the 41 fully or partly settled ONE-CHAT cards (18 November to 6 December):
87 "favoured" sides (the side each card leans to). Lines on the same game are correlated, so the real sample is
nearer 41 games than 87 bets, and every rate below is uncertain by about ±11 points or more.

## 1. The picks win less often than they claim

| Group | Picks | Won | Win rate | Stated p (mean) |
|---|---|---|---|---|
| All favoured sides | 87 | 46 | 52.9% | 61.4% |
| Ranked 1 or 2 | 50 | 25 | 50.0% | 59.5% |
| Rank 1 | 26 | 14 | 53.8% | 62.9% |

- If the stated probabilities were right, 46 or fewer wins in 87 would happen about 6.5% of the time.
- A line priced near even money (about 1.90) needs roughly 52.6% to break even. The record sits at that mark, so
  it shows no edge.

## 2. Where the losses concentrate

| Slice | Picks | Won | Win rate | Stated p |
|---|---|---|---|---|
| Stated p under 0.60 | 49 | 21 | 42.9% | 55.1% |
| Flagged NO_DIRECTION by the card itself | 28 | 11 | 39.3% | 52.8% |
| ...of those, still ranked 1 or 2 | 19 | 9 | 47.4% | 52.9% |
| Stated p 0.60 or more | 38 | 25 | 65.8% | 69.5% |
| Basketball | 36 | 16 | 44.4% | 59.0% |
| NCAAB | 8 | 1 | 12.5% | 63.0% |
| Basketball unders | 5 | 1 | 20.0% | 55.4% |
| Handicap, minus side (laying points) | 9 | 3 | 33.3% | 54.6% |
| Handicap, plus side | 19 | 11 | 57.9% | 65.6% |
| Ice hockey | 27 | 15 | 55.6% | 58.9% |
| Cricket | 12 | 6 | 50.0% | 61.2% |
| Soccer | 12 | 9 | 75.0% | 73.9% |
| 18 November to 1 December | 49 | 23 | 46.9% | 58.8% |
| 2 December on (method v30) | 38 | 23 | 60.5% | 64.6% |

- **Low-confidence picks are the leak.** Main handicap and total lines are normally priced near even money. At an
  assumed 1.90 and flat one-unit stakes, the 49 picks under 0.60 lose about 9 units. This is an assumption about
  typical pricing, not a read price.
- **High-confidence picks are not proven winners.** They won 66% against a stated 70%, and they sit on lines that
  pay short (for example +1.5 at stated 0.73). Whether 66% makes money there depends on the price, which is not
  recorded. Six of them lost: NCAAB +8.5 (0.74), two NHL +1.5 (0.68, 0.73), a T20I powerplay under (0.65), and both
  Augsburg v Köln goal lines (0.80, 0.68).
- **Card level:** of 41 games, every favoured side won in 10, every one lost in 9, and 22 split.

## 3. Why

1. **A probability is not a bet.** The cards say which side is more likely. They never compare that with the price,
   so they cannot say a side is underpriced. A 73% pick loses money if it pays as an 80% shot.
2. **The line already holds the market's information.** The supplied line is the market's own central estimate.
   The cards disagree with it using thin facts:
   - 64% of required facts were missing at sealing;
   - all 87 picks were priced with player availability unmeasured;
   - research ran a few minutes, and the median card was sealed 2.8 minutes before the start.
3. **No tested model is behind the numbers.** The learning store has 0 admissible games and 0 frozen model
   forecasts. The stated probabilities are analyst-style estimates. The deep-loss reviews keep finding the same
   faults: basketball totals with no pace model (5), unfitted analyst adjustments (4), a changed team regime
   ignored (3), forced ranks on weak slates (3).
4. **Cards print a pick even when they find none.** 28 favoured sides carry the card's own NO_DIRECTION flag, and
   19 of those were still ranked 1 or 2.
5. **Small sample.** 41 games cannot prove the picks are bad. They can show there is no evidence they are good,
   which is also the method's own verdict (NOT_ASSESSABLE, 100 games required).

## 4. What follows (owner's decisions)

- The record does not support staking real money on these picks yet.
- If picks are followed at all, the data argues against any pick under 0.60, any NO_DIRECTION pick, and NCAAB.
- The later cards (2 December on) look better, but 38 picks, a third of them soccer from one Saturday, is too few
  to call a turn.
- With the owner's own bet list (pick, stake, odds), the money lost can be traced bet by bet.
