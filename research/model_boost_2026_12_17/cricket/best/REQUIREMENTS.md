# Cricket best model: information requirements · 18 December 2026

**Research only.** Nothing here changes a card, rank, baseline or settlement, and no betting rule has passed a test. Every cricket answer from `predict_best.py` says "NO BET" or "WATCH: …", never "BET".

## What to put in a request for this sport

1. **Who bats first.** Add `Batting first: <team>` or `Toss: <team> won and chose to bowl`. This is the most important line. For a team total, don't use the model's number for a bet without it.
2. **The ground.** Add `Venue: <ground>, <city>`, for example `Venue: Sheikh Zayed Stadium, Abu Dhabi`. It matters for every line.
3. **Your price.** Add `Price: Emirates Over 176.5 @ 1.87; Emirates Under 176.5 @ 1.95`. It doesn't change the probability, but it gives the expected return and starts the price record that cricket badly needs.
4. **The two XIs, for powerplay lines.** Add `Lineups: <team>: player, player, ...; <team>: ...` once the toss is done. It sharpens the early-overs lines only.
5. If the game is shortened, add `Format: 12 overs`. The model doesn't price reduced-overs games and will say so.

## What the best model combines

- **Base model** ([../predict.py](../predict.py), [../REPORT.md](../REPORT.md)). This is the walk-forward model for T20, Hundred and ODI first-innings totals and early-overs runs. A chase simulation covers the case where the named side bats second. Out of time it beats the repository's current approach on every target: T20 total MAE goes from 26.0 to 24.8, and Brier from 0.181 to 0.169.
- **Information lines** (REQ-v7, `game["info"]`). A key may move p for a target only if, in 2018–2026, its out-of-time log-loss change had a 95% match-bootstrap interval entirely on the helpful side. The decisions are in [params/best_params.json](params/best_params.json):

  | Key | Moves p for | Doesn't move p for |
  |---|---|---|
  | Batting first / Toss | every target | |
  | Venue | every target | |
  | Lineups | T20 over 6 / Hundred 25 balls, ODI overs 5 and 10 | 20- and 50-over totals |
  | Out | T20 over 6 / Hundred 25 balls, and only when Lineups is absent | everything else |

- **Market blend** ([../market/predict_market.py](../market/predict_market.py)). The formula is logit p = (1−w)·logit(market) + w·logit(model) + c. On the owner's logged lines the chosen values are w = 1 and c = 0, so the market term drops out and p is the model's own probability.
  - **Market v1's [0.02, 0.98] clip is not applied.** It cost log loss out of time, +0.00013 on T20 totals (+0.00006 to +0.00018) in [results/best_clip.csv](results/best_clip.csv), and also on the logged lines. Dropping it is a choice made after seeing test-year numbers. It matters only for lines far from the typical score.
  - Prices give `market_p` and `ev_at_price` but don't move p.
- **No edge round exists for cricket.** There is no `edge/` folder.

## Ablation (out of time, test years 2018–2026, never used for any choice)

**How this was measured** ([validate_best.py](validate_best.py), [results/best_ablation.csv](results/best_ablation.csv), [results/best_toss.csv](results/best_toss.csv)):

- Every prediction uses that year's walk-forward model, that year's residual distribution and features from innings before the game day.
- Lines: 5 per innings, at the competition's lagged typical score ±0.5 and ±1 sd.
- The "Δ" columns are the change in log loss against the full information. Negative means better, and the 95% interval is a match bootstrap.

**Venue missing, and Lineups or Out given** (per innings, the named side batting first):

| Target | Innings | Base log loss | Venue missing | Lineups given | Out given |
|---|---:|---:|---|---|---|
| T20 total (20 overs) | 11,413 | 0.5106 | **+0.0046** (+0.0029, +0.0062); MAE +0.29 runs | −0.0004 (−0.0011, +0.0002) | +0.0001 (−0.0005, +0.0008) |
| T20 over 6 / Hundred 25 balls | 11,962 | 0.5410 | **+0.0070** (+0.0052, +0.0089); MAE +0.11 | **−0.0007** (−0.0013, −0.0003) | **−0.0005** (−0.0009, −0.0001) |
| ODI total (50 overs) | 2,708 | 0.5359 | **+0.0089** (+0.0052, +0.0126); MAE +1.07 runs | −0.0015 (−0.0032, +0.0002) | −0.0003 (−0.0018, +0.0012) |
| ODI over 10 | 2,975 | 0.5790 | **+0.0051** (+0.0027, +0.0074) | **−0.0017** (−0.0033, −0.0001) | −0.0002 (−0.0015, +0.0013) |
| ODI over 5 | 2,982 | 0.4942 | **+0.0033** (+0.0017, +0.0049) | **−0.0019** (−0.0031, −0.0006) | −0.0006 (−0.0017, +0.0005) |

**Batting order** (both sides of every completed match; the chasing side uses the chase simulation):

| Target | Matches | Pre-toss | Order known | Δ known − pre-toss | Named side assumed first | Wrong order given |
|---|---:|---:|---:|---|---:|---:|
| T20 total | 10,270 | 0.5201 | **0.4888** | **−0.0313** (−0.0333, −0.0295) | 0.5523 | 0.6254 |
| T20 over 6 | 11,545 | 0.5468 | **0.5462** | **−0.0005** (−0.0008, −0.0002) | 0.5476 | 0.5483 |
| ODI total | 2,180 | 0.5468 | **0.5199** | **−0.0269** (−0.0303, −0.0232) | 0.5739 | 0.6266 |
| ODI over 10 | 2,883 | 0.5821 | **0.5775** | **−0.0046** (−0.0070, −0.0023) | 0.5894 | 0.6011 |
| ODI over 5 | 2,914 | 0.5037 | **0.4991** | **−0.0046** (−0.0067, −0.0024) | 0.5111 | 0.5225 |

**What the tables show.**

- **For team totals, batting order is worth about six times the venue.** A wrong `Batting first:` line is far worse than none.
- **Assuming the named side bats first is worse than the pre-toss average.** The base `predict.py` reports p on that assumption, which is why predict_best uses the pre-toss figure when the order is unknown.

**Each component against predict_best, on the years it was tested.**

- **Base model, 2016–2026 and 2018–2026.** With no information lines, predict_best gives exactly the base model's pre-toss probability. That is better than the base `p`, which assumes the named side bats first. Each validated key then improves on the base, as the tables above show.
- **Market blend, owner's logged lines.** These are 112 contracts in 48 games, and the set is in-sample to w ([results/best_logged_lines.csv](results/best_logged_lines.csv)). Log loss:
  - line only: 0.6931;
  - market v1 (clipped): 0.6742;
  - base and predict_best pre-toss: 0.6740;
  - predict_best with the actual batting order: **0.6670**.

**Monte Carlo** ([results/simulation.json](results/simulation.json)). There were 1,586,842,000 draws, from seed 20261225:

- 110.7 million chase draws, at 4,000 per side per match for T20 and ODI totals 2016–2026;
- the rest are match-bootstrap resamples × matches.

## Requirements (full list in [requirements.json](requirements.json))

| Key | Format | Level | When available | Measured (2018–2026, log loss) | If missing | Best free source |
|---|---|---|---|---|---|---|
| Batting first / Toss | `Batting first: MI Emirates` or `Toss: Dubai Capitals won and chose to bowl` | **REQUIRED** for team totals, RECOMMENDED for early overs | at the toss (~30 min before start) | −0.031 T20 total, −0.027 ODI total, −0.0005 to −0.005 early overs | pre-toss average; team totals capped at PARTIAL with no WATCH | ESPNcricinfo live page, league app |
| Venue | `Venue: Sheikh Zayed Stadium, Abu Dhabi` | RECOMMENDED | with the fixtures | +0.003 to +0.009 when missing; T20 MAE +0.29, ODI +1.07 runs | venue effect 0, flagged | league fixture page, ESPNcricinfo |
| Price | `Price: Emirates Over 176.5 @ 1.87; Emirates Under 176.5 @ 1.95` (decimal or American) | RECOMMENDED | at bet time | doesn't move p (w = 1); gives market_p and ev_at_price | market_p 0.5 assumed and flagged | owner's bookmaker (record it, private) |
| Lineups | `Lineups: MI Emirates: Kyle Mayers, ...; Dubai Capitals: Phil Salt, ...` | RECOMMENDED for early overs, OPTIONAL for totals | at the toss | −0.0007 T20 over 6, −0.0017 ODI over 10, −0.0019 ODI over 5; totals not significant | last team sheet; needs 8 of 11 names found | ESPNcricinfo, league app |
| Out / Injuries | `Out: MI Emirates: Nicholas Pooran` | OPTIONAL | team news; sure at the toss | −0.0005 T20 over 6 only | last team sheet | team news |
| Opening | `Opening: Over 176.5 @ 1.91 (posted 12 December 2026 10:00 AEDT)` | OPTIONAL | at market open | not testable | nothing | owner's bookmaker |
| Close | `Close: Over 176.5 @ 1.87` | OPTIONAL | at the first ball | not testable | nothing | owner's bookmaker |
| Format | `Format: 12 overs` (only if reduced) | OPTIONAL | at the toss or after rain | reduced games aren't modelled | full allocation assumed | ESPNcricinfo live page |
| Rest | `Rest: ...` | OPTIONAL | fixtures | not read: the model computes rest itself | nothing | fixture list |
| Weather | `Weather: 24C, wind 10 km/h, dew` | OPTIONAL | forecast | not tested | nothing | Open-Meteo |
| Umpire | `Umpire: Rod Tucker` | OPTIONAL | match page | not tested (Cricsheet has umpires) | nothing | ESPNcricinfo |
| Bet time, Book, Notes | as in REQUEST_INFO.md | OPTIONAL | always | not model inputs | nothing | owner |

**What "quality" means.**

- **FULL:** batting order, venue and price are present, plus Lineups for the early-overs targets where it is validated.
- **PARTIAL:** some of these are present.
- **MINIMAL:** none of them, or a reduced-overs format.

## Information that would help but has no free historical source

- **Innings-runs and powerplay prices.** This is the main gap. No public archive holds historical team-total or powerplay lines with prices. (Bet Better has match-winner probabilities only. Betfair needs a login. Paid APIs only.) So no cricket betting rule can be tested.
  - **Start recording now.** For every cricket request, add `Price:` for both sides, `Book:`, `Bet time:` and, at the first ball, `Close:`.
  - **How much is needed.** About 300 contracts not used for any choice would give a ±6-point interval around a 55% hit rate.
- **Pitch report.** Copy the broadcaster's toss-time pitch report into `Notes:`.
- **Dew.** Note it in `Weather:` (dew yes/no). Open-Meteo's free archive could be joined to Cricsheet later; it wasn't tested here.
- **Impact-player or substitute rules.** Note them in `Notes:`.

## Betting rule status

- **Passed a frozen test: none.**
- **WATCH: "logged-lines model side |p−0.5| ≥ 0.05".** It fires when the side's p (given no push) is at least 0.55, the required keys are present, and the expected return at any given price is positive.
  - **Evidence.** On the owner's logged lines, the side won 53 of 85 (62.4%, Wilson 51.7–71.9%). The return at 1.91 was +19.1% (−0.1% to +37.2%).
  - **Why it is only a WATCH.** These logs are the same ones the market weight was chosen on. September to December alone won 44.7% of 38. It is a hypothesis to keep logging, not an edge.

## Run

```
python research/model_boost_2026_12_17/cricket/best/predict_best.py request.txt [--as-of 2026-12-13]
python -m pytest research/model_boost_2026_12_17/cricket/best/tests -q
```

**Rebuilding.** Run these in order; each needs the private Cricsheet tables:

```
python research/model_boost_2026_12_17/cricket/best/info_features.py
python research/model_boost_2026_12_17/cricket/best/validate_best.py
python research/model_boost_2026_12_17/cricket/best/build_params.py
```

`validate_best.py` takes about 4 minutes on one process.

**Committed parameters.**

- [params/best_params.json](params/best_params.json): which keys move p.
- [params/players.json](params/players.json), 1.3 MB: Cricsheet names, and ratings for players active since 2023 that `../params/state.json` leaves out, so `Lineups:` can be read.
- [params/venues.json](params/venues.json): grounds and their cities.

## Limits

- **Lineups and Out are plug-ins.** The announced XI's ratings go into a model fitted on last-team-sheet features. A refit on XI features might gain more on totals, but it wasn't tried.
- **Name matching.** It goes by surname plus first initial, preferring the team's sheet. Unmatched names count as average players and are listed in basis.
- **as_of replays.** These rebuild every rating from innings before `as_of`. Only the name lookup for `Lineups:` uses the current player list.
- **Weather, umpires and pitch reports weren't tested.** No input enters p without a test.
- **The logged-lines evidence is in-sample, and no innings-market test exists.** Nothing here shows that the model beats the book.
