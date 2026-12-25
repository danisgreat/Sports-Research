# Rugby league: improvement round, MODEL agent (18 December 2026)

## Verdict

**The improved model passes the acceptance rule, but only narrowly, and only through the score model.**

* **Better:** one served family is better on the held-out test years: the head to head when no price and no handicap
  line is given, where p is the score model. Walk-forward 2022-2026, all pools, 6,673 games: log loss 0.5658 to
  0.5638, difference **-0.0020 (95% -0.0034 to -0.0006)**. NRL: -0.0098 (-0.0180 to -0.0017). Internationals: -0.0158
  (-0.0284 to -0.0026).
* **Not worse:** no served family (all pools) is worse at 95%. One p_model cell is: State of Origin totals, 15
  games, +0.0221 (+0.0001 to +0.0526). The families read off a price did not improve, though:
  * head to head read off a handicap price or line: +0.0024 (-0.0012 to +0.0063);
  * alternate handicap lines: +0.0002 (-0.0003 to +0.0007);
  * alternate totals: -0.0002 (-0.0004 to +0.0001).
  The narrower market shape (k = 0.9, chosen on development years) did not hold on the test years.
* **Bigger gains in p_model** (the score-only probability):
  * at the Betfair closing handicap line, NRL/NRLW test events: log loss 0.7170 to 0.6984, **-0.0186 (-0.0348 to
    -0.0038)**;
  * margin thresholds, all pools: -0.0020 (-0.0032 to -0.0009); NRL -0.0106 (-0.0171 to -0.0042); internationals
    -0.0143 (-0.0259 to -0.0031);
  * total thresholds, all pools: -0.0018 (-0.0028 to -0.0008). Against predict_best *including* its own NRL.com
    weather shift, NRL: -0.0022 (-0.0083 to +0.0034), which is not significant.
  The score model is still worse than the market at the market's line (0.6984 against 0.6940 for the price), so
  priced rows keep using the price.
* **The largest gain needs the Lineups line.** It comes from player values of the final 17 (NRL only). Without a
  Lineups or Out line, only the venue and weather pieces act. The venue piece alone, all pools, test: margin
  -0.0004 (-0.0010 to +0.0002); internationals -0.0143 (-0.0259 to -0.0031).
* **Betting:** no new rule was tried (0 rules). The watch rules of predict_best are unchanged. Nothing says "BET".
* **What the coordinator should weigh:** switching gains p_model and the score-model head to head. It costs about
  0.002 of log loss on head to head read off a handicap price, which is within noise but is the wrong sign. If that
  is unacceptable, the same model with k = 1 (market shape unchanged) serves exactly predict_best's p on every priced
  family and keeps every score-model gain. That variant is not the frozen development choice, so it is reported here
  and not deployed.

## What changed against predict_best

Every piece was fitted walk-forward: for year Y, on years before Y only. Development years 2016-2021 chose, and the
test years 2022-2026 were reported once. A piece was kept if it lowered the development log loss of its family by
at least 0.0005. The pieces were tried greedily in a fixed order. Code: `validate_improved.py`, `imp_lib.py`.

| # | piece | development gain (log loss) | kept | test, all pools (95%) |
|---|---|---:|---|---|
| 1 | Margin spread: log sd linear in \|expected margin\|, maximum likelihood on the six earlier years; small pools shrunk to their family (men's club / men's representative / women's); a tier-one term for internationals (Australia, New Zealand, England, Great Britain, Tonga, Samoa, Fiji, PNG against each other) | +0.0002 (internationals +0.0052) | no | internationals -0.0051 (-0.0156 to +0.0060) |
| 2 | Same without the tier term | 0.0000 | no | internationals -0.0016 (-0.0027 to -0.0008) |
| 3 | Venue: neutral listing (representative and women's games), home side away from its usual grounds (share of its home games in the last 3 years at this venue < 10%), home side at the opponent's usual ground | +0.0007 | **yes** | margin -0.0004 (-0.0010 to +0.0002); internationals -0.0143 (-0.0259 to -0.0031) |
| 4 | Player values from the final 17 (NRL): ridge plus-minus of every player on earlier games (half-life 540 days, ridge 100; starters 1, bench 0.45, spine x1.5; a newcomer term for a player's first 8 games), refitted monthly. Today's 17 is set against the team's last five 17s, valued with the same numbers, and the home-minus-away change enters the margin | +0.0009 (NRL +0.0045) | **yes** | margin -0.0016 (-0.0026 to -0.0007); NRL -0.0104 (-0.0167 to -0.0043) |
| 5 | Weather on the total: rain at the game or a wet ground, from the DATA agent's station observations (NRL, Super League, NRLW, Origin; 2014-2026) | +0.0008 (total) | **yes** | total -0.0017 (-0.0028 to -0.0008); NRL -0.0037 (-0.0082 to +0.0004); Super League -0.0026 (-0.0043 to -0.0008) |
| 6 | Lump power 0.5 (near-line calibration: weaker key-margin lumps) | 0.0000 | no | |
| 7 | Lump power 1.5 | -0.0003 | no | |
| M | Market-implied distribution width x k (handicap and total), k from 0.8 to 1.05, chosen on Betfair development events | k_m = 0.9 (alternate lines and head to head), k_t = 1.05 | applied | see the verdict |

**Deployment coefficients** (`params_improved.json`):
* Venue, margin points:
  * men's club, away from the usual grounds: -1.0;
  * men's club, at the opponent's ground: -3.5;
  * men's internationals, neutral listing: +7.7 for the team listed first;
  * men's internationals, away from the usual grounds: +2.4.
* Player values: +0.92 margin points per point of lineup-strength change. For example, the Storm without Hughes,
  Grant and Papenhuyzen moves the margin by about -7 points.
* Weather: -3.7 total points when wet. predict_best used -4.8 from NRL.com, NRL 2021-2026.

**Caveats on the venue piece.**
* The +7.7 for the team listed first at a neutral international reflects how the history table (rugbyleagueproject)
  orders neutral fixtures, which is usually the designated home side or the higher seed. A request that lists the
  teams in another order would get the wrong sign.
* Club competitions never have a neutral listing in the table. So a "(neutral)" Venue line in the NRL or Super League
  (Las Vegas, Magic Round) is handled as "home side away from its usual grounds" (-1.0). The home edge is not removed.

## Comparison table (results/improve_compare.csv; test years)

| family | served as | games | predict_best | predict_improved | difference (95%) |
|---|---|---:|---:|---:|---|
| handicap / total at the priced line | p | all | market price | market price | 0 (unchanged) |
| handicap / total with no price | p | all | 0.5 at the line | 0.5 at the line | 0 (unchanged) |
| handicap at another line than the price (Betfair, 4,264 rows) | p | 533 | 0.67955 | 0.67973 | +0.00018 (-0.00033 to +0.00067) |
| total at another line (4,336 rows) | p | 542 | 0.67312 | 0.67295 | -0.00017 (-0.00042 to +0.00009) |
| head to head read off the handicap price | p | 532 | 0.63362 | 0.63606 | +0.00244 (-0.00117 to +0.00627) |
| head to head read off the request's handicap line, no price | p | 532 | 0.63156 | 0.63398 | +0.00241 (-0.00120 to +0.00623) |
| head to head, no price and no handicap line (score model), all pools | p and p_model | 6,673 | 0.5658 | 0.5638 | **-0.0020 (-0.0034 to -0.0006)** |
| score model at the Betfair closing handicap line | p_model | 533 | 0.7170 | 0.6984 | **-0.0186 (-0.0348 to -0.0038)** |
| score model at the Betfair closing total line | p_model | 542 | 0.7092 | 0.7056 | -0.0036 (-0.0104 to +0.0037) |
| margin thresholds, all pools | p_model | 6,673 | 0.5271 | 0.5250 | **-0.0020 (-0.0032 to -0.0009)** |
| total thresholds, all pools | p_model | 6,673 | 0.5925 | 0.5908 | **-0.0018 (-0.0028 to -0.0008)** |
| total thresholds, NRL, against predict_best with its weather shift | p_model | 1,053 | 0.6168 | 0.6146 | -0.0022 (-0.0083 to +0.0034) |

**Intervals.**
* Betfair rows resample games: all lines of one game move together.
* Walk-forward rows resample whole weeks.
* The Betfair split is that of market/REPORT_MARKET.md: development before 11 Aug 2024, test from 11 Aug 2024 to
  the end of 2026.
* The walk-forward split is development 2016-2021, test 2022-2026.

**Worse.**
* State of Origin, 15 test games: total +0.0221 (+0.0001 to +0.0526). This is the one p_model cell whose interval is
  above 0. It is a single pool with 15 games, and the weather piece is fitted mostly on NRL and Super League games.
* Not significant:
  * Origin margin: +0.0160 (-0.0039 to +0.0394);
  * women's internationals margin: +0.0044 (-0.0014 to +0.0113).

**Player values against the price** (`results/improve_players_market.csv`). Adding the lineup change to the Betfair
handicap price was fitted on development events and gave:
* 1-minute price, test: -0.0023 (-0.0053 to +0.0005);
* 60-minute price, test: -0.0015 (-0.0034 to +0.0002);
* development, in-sample: -0.0003.

It does not pass, so team lists do not change p where there is a price. The test-year sign is worth recording
forward.

## Protocol, candidates and disclosures

* **Candidates counted.**
  * Score pieces evaluated in the frozen run: 7.
  * Explored on development years only before that:
    * 9 spread variants (flat, slope, slope+tier, each with 3 shrinkage strengths);
    * 10 player-value settings (ridge 8 to 250, half-life 365 to 1,095 days, bench weight, residual target);
    * the venue residual means (2010-2021).
  * Market width grid: 6 values.
  * Betting rules: 0.
* **Disclosure 1, market width.** A first exploratory run of the market-width grid printed the test-year log losses
  next to the development ones. The frozen choice still followed the rule written beforehand (argmin on development:
  k_m 0.9, k_t 1.05). The test years would have preferred k of 1.05 or more for margins. That is why the head to head
  read off a handicap is slightly worse.
* **Disclosure 2, weather.** The score part was run twice. The first run used only NRL.com weather (2021+). That gave
  no development data, so weather was dropped. The second run came after the DATA agent's station weather appeared,
  and its rule kept weather. The venue and player choices were identical in both runs.
* **Weather table version.** The DATA agent's weather table was read at 16:07 on 18 Dec: 5,503 games, 2,996 of
  them with the rain flag. The DATA agent was still adding stations (NOAA ISD) when this report was written.
  `python validate_improved.py all` picks up a newer table, re-chooses on development years and rewrites the
  parameters.
* **Weather timing.** The weather is observed station data at kick-off and during the game. It is the DATA agent's
  stand-in for a forecast at bet time, so the measured gain is an upper bound for a forecast.
* **Consistency.** predict_improved.predict, given a request text and as_of the day before, reproduces the
  validation's head to head read off the request's line for 12 random test events. The maximum difference is 9e-6
  (`results/improve_consistency.csv`).
* **Tests.** `pytest research/model_boost_2026_12_17/rugby_league/improve_model/tests/test_improved.py` runs 7 tests:
  * same outputs as predict_best;
  * the owner example with all information;
  * the price at its line equals the market;
  * player values move p_model only;
  * weather moves the total p_model only;
  * never BET;
  * leakage (as_of).

## Information keys (changes against best/REQUIREMENTS.md)

* **Lineups / Out** (NRL): now change p_model, and p for a head to head with no price and no handicap line.
  * Names are matched to stored player values. The values are as of the last result (2026); unknown names are valued
    as newcomers.
  * Give the full 1-17 in jersey order, or an Out list.
  * Measured: NRL margin -0.0104 (-0.0167 to -0.0043) on the test years.
  * Not applied for a past as_of.
* **Weather**: rain or a wet ground lowers the expected total by 3.7 points (NRL, Super League, NRLW, Origin). Other
  pools keep predict_best's -4.8. Weather still never changes p where there is a price.
* **Venue**: now used.
  * `(neutral)` on a representative or women's game removes the home edge and adds the neutral-listing term.
  * In a club competition, a venue the home side rarely uses (from the stored home-venue shares) counts as away from
    its usual grounds.

## Files

* Committed, in `improve_model/`:
  * code: predict_improved.py, validate_improved.py, imp_lib.py, build_params.py, tests/test_improved.py;
  * params_improved.json, about 100 kB: player values and the last five 17s of each NRL team, which are public
    rugbyleagueproject data;
  * results: improve_compare.csv, improve_score.csv, improve_market.csv, improve_players_market.csv,
    improve_consistency.csv, improve_choice.json.
* Private, in `~/sports_private_data/model_boost_2026_12_17/rugby_league/improve_model/`: the feature frame,
  per-game market rows, the final walk-forward means and the distribution-settings cache.

Rebuild:

```
python validate_improved.py all
```

This runs features, score, market, params, compare, consistency and players_market.
