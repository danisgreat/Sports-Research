# Independent check of the NBA opening-total move rule (18 December 2026)

Verdict: **WEAKENED.** Kept at WATCH, not BET.

An independent agent, asked to refute the result, rebuilt it with its own code (v1.py-v8.py here; they read the private
data under ~/sports_private_data/model_boost_2026_12_17/basketball/).

- **Arithmetic and freeze: confirmed.** 527 bets, 320 won, +15.25% at opening prices, interval +7.3% to +23.1%. The ridge was
  fitted on development rows only; the frozen file (sha256 5dde4466...) predates the single test run; no feature uses the
  close or the result. The score model knows results through the previous local day.
- **Null checks: passed.** Random sides on the same bets averaged -4.8% (95% range -12.9% to +3.4%); predictions shuffled
  within season averaged -4.3%. None reached +15.2%.
- **But much of the return comes from openers far from the close.** ESPN openers have no posting time. 2024-25 openers come
  from one book (ESPN BET) and include implausible lines (November 2024: 66 bets, mean move 9 points, +26%). The 102 bets whose
  line later moved more than 6 points won 72.5% (+37.2%). Larger thresholds give larger returns, the pattern of catching
  stale openers.
- **On normal line moves (4 points or less) the edge fades:** +10.7% overall (+0.8% to +20.6%), but +1.6% in 2025-26 and
  -9.1% in 2026-27. At DraftKings alone with normal moves: +10.9% (-1.7% to +23.3%).
- **Development placebo:** the frozen coefficients applied to every development season give +6.0% on 954 bets, with 4 of
  11 seasons losing; with moves of 4 points or less, +0.4%.

What real money would need: openers recorded with posting times at named books, the model run only on results available at
that moment, a forward paper-trade log of 300+ bets with the price, stake limit and fill, and a pre-registered check on normal
moves at a single book.
