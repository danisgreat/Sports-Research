# T20 players on one scale · 15 December 2026

**Research only. Decision PASS.** Nothing here changes a card, a rank, a baseline or a settlement.

## Why

The [added inputs fit](../t20_inputs_2026_12_14/README.md) rated a player against the usual rate of the competition the runs were made in. Its own limits said so: a weak competition's best players were rated like a strong competition's best, and runs against a weak national side counted in full. Here player rates and the ease of scoring in each setting are solved together. A setting is a competition, or one opponent within internationals. Players who appear in more than one setting tie the scale together.

The idea came from the [Fine Margins T20 method](https://www.fine-margins.com/t20/method). It was tested here on 2025 games before 2026 was scored.

## Results

Four-way Brier, lower is better. "Before" is the added inputs fit.

| Year | Case | Scope | Games | Before | One scale | Difference |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 2025 | Bats first | international | 722 | 0.5351 | 0.5160 | −0.0191 (−0.0250 to −0.0137) |
| 2025 | Bats first | domestic | 276 | 0.6508 | 0.6501 | −0.0007 (−0.0014 to +0.0000) |
| 2026 | Bats first | international | 849 | 0.5089 | 0.4975 | −0.0114 (−0.0190 to −0.0041) |
| 2026 | Bats first | domestic | 302 | 0.6470 | 0.6474 | +0.0004 (−0.0009 to +0.0017) |
| 2025 | Named side chases | international | 643 | 0.5661 | 0.5566 | −0.0095 (−0.0162 to −0.0041) |
| 2025 | Before the toss | international | 643 | 0.5679 | 0.5561 | −0.0118 (−0.0163 to −0.0079) |
| 2025 | Named side chases | domestic | 262 | 0.6418 | 0.6427 | +0.0009 (−0.0004 to +0.0021) |
| 2025 | Before the toss | domestic | 262 | 0.6474 | 0.6472 | −0.0002 (−0.0011 to +0.0007) |
| 2026 | Named side chases | international | 769 | 0.5455 | 0.5382 | −0.0073 (−0.0149 to −0.0005) |
| 2026 | Before the toss | international | 769 | 0.5486 | 0.5420 | −0.0066 (−0.0111 to −0.0017) |
| 2026 | Named side chases | domestic | 279 | 0.6548 | 0.6569 | +0.0021 (+0.0010 to +0.0032) |
| 2026 | Before the toss | domestic | 279 | 0.6427 | 0.6437 | +0.0010 (+0.0002 to +0.0017) |

- **Internationals improved in every case**, in both years.
- **Domestic leagues did not.** 2025 showed no settled gain, and the 2026 chase was slightly worse. Forecasts therefore use this fit for internationals and keep the added inputs fit for leagues such as the BBL and ILT20. That choice was made after seeing 2026, though 2025 alone points the same way.

[Batting first](first_innings.csv) · [Chase](chase_against_earlier.csv) · [Fitted shifts](second_innings_shifts.csv)

## Tested and dropped

Recency weighting of player records, heavier shrinkage, and jointly solved team ratings added nothing settled on top of this scale in 2025. Top-order strength added nothing to the earlier fit and was not retried.

## Use it

```powershell
python -m ml.sport_models.chase forecast "Cricket/Men's T20I" Australia England 2026-12-20 --six 52.5 --twenty 170.5
python -m ml.sport_models.lines request.txt
```

`--fit added` and `--fit earlier` give the two fits before it.

## Limits

- A setting's ease is solved once, at the fit's last day. Results carried in later use that value.
- Team news, the pitch and the weather do not move the numbers. Reduced games are not forecast.

## Verify

```powershell
python -m pytest ml/tests/test_ratings.py ml/tests/test_t20_inputs.py ml/tests/test_chase.py
python -m ml.sport_models.t20_scale verify
python -m ml.sport_models.t20_scale compare
python -m ml.sport_models.t20_scale study
```

The last two need the local Cricsheet tables.
