# Two-pick probabilities (22 December 2026)

**The improvement here is honesty, not extra accuracy: your past forecasts claimed 64.5% for the favoured side and won 59.3%.** The new layer shows both the model's number and one corrected for that record.

## What changed

- **No more trillion-draw simulations.** Drawing more samples from a fixed model only repeats the same answer. Both picks are now read from one exact or finely simulated table of final scores,
  so "at least one wins" and "both win" fit together. The real uncertainty is shown as a range.
- **Track-record correction.** Probabilities are pulled towards 50% by a slope of 0.43 on the log odds (range 0.31 to 0.55), learned from 1,692 of your past lines in 668 games. It never changes
  which side is ahead and never reads a price.
- **Winner picks are not corrected.** The record holds 151 winner lines and only 4 above 65%, so it says nothing about heavy favourites. On last week's games they won as often as the new models said
  (90% or more: said 97.5%, won 97.4%, 154 games), and the correction would have made them worse.
- **Two picks must be about different things.** A handicap and a winner on the same game are not offered as a pair.
- **A pair is withheld** when the score table and the single forecast differ by more than 5 points, because then the link between the picks is not known.

## Evidence, each month corrected from earlier months only

| | Games | Model said | Won | Corrected | Log loss change (95% interval) |
|---|---:|---:|---:|---:|---|
| All lines | 707 | 64.5% | 59.3% | 60.5% | -0.0080 (-0.0164 to +0.0000) |
| Two picks, at least one wins | 416 | 87.7% | 84.1% | 85.2% | not proven |

## Limits

- The gain is borderline, and soccer is an exception: its old forecasts were already about right, and the correction made them slightly worse (+0.0127, -0.0006 to +0.0253).
- The record comes from the older models. The new models may need less correction. That needs new results at the lines you actually request, so refit it (`fit_reliability.py`) as they come in.
- The correction is for lines a bookmaker offers, which are set close to even. On evenly spaced lines nobody chose, the new models were already right on the fresh games: 73% claimed, 73% won.
  So use it for the lines you are offered, not as a general statement about the model.
- One slope per kind of bet was also tested month by month (22 December). It was not better than one slope for all (0.6766 against 0.6745), so it was not adopted.
- A high "at least one wins" is not value on its own. Two coin flips already give 75%, and two picks that pull in opposite directions give more. The output shows that coin-flip figure next to each pair.

Files: `fit_reliability.py` (fit and test), `reliability_test.csv` (results by sport), `ml/boost/pairs.py` (used by `--free`), `ml/tests/test_boost_pairs.py`.
