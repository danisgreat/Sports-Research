"""pytest research/model_boost_2026_12_17/australian_rules/market/tests -q   (committed files only; the leakage check uses a
synthetic history, so no private data is needed)."""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
MKT = os.path.dirname(HERE)
SPORT = os.path.dirname(MKT)
ROOT = os.path.abspath(os.path.join(SPORT, "../../.."))
sys.path[:0] = [MKT, SPORT, ROOT]
import predict_market as PM  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402

EXAMPLE = """Upcoming Australian Rules Game: Collingwood vs Carlton, AFL,
Estimated Game Time Start: 20 March 2027, 7:40 PM AEDT (can be delayed so continue the process as normal)

Collingwood -12.5
Carlton +12.5
Combined Total: Over/Under 165.5 Points
"""


def _check(rows):
    assert rows
    by = {}
    for r in rows:
        assert 0 < r["p"] < 1, r
        assert 0 <= r["p_push"] < 1
        assert r["basis"] and r["verified_edge"] is False
        by.setdefault(r["label"], []).append(r)
    for label, rs in by.items():
        assert len(rs) == 2
        assert abs(rs[0]["p"] + rs[1]["p"] + rs[0]["p_push"] - 1) < 1e-9, label
        assert abs(rs[0]["p_push"] - rs[1]["p_push"]) < 1e-12
        if rs[0]["market_p"] is not None:
            assert abs(rs[0]["market_p"] + rs[1]["market_p"] - 1) < 1e-9


def test_params_committed_small_and_development_only():
    assert os.path.getsize(PM.PARAMS) < 5_000_000
    p = PM.load()
    assert "2024-08-31" in p["fitted_on"]
    assert p["verified_edge"] is False


def test_owner_example():
    g = parse_message(EXAMPLE)
    rows = PM.predict(g, contracts_for(g))
    assert [r["family"] for r in rows] == ["HANDICAP", "HANDICAP", "TOTAL", "TOTAL"]
    _check(rows)
    assert all(r["p_push"] == 0 for r in rows)
    assert all(abs(r["market_p"] - 0.5) < 1e-9 for r in rows)          # standard line = market's 50% point
    # the market anchor dominates: the residual moves the handicap only a few points of probability
    assert all(abs(r["p"] - 0.5) < 0.1 for r in rows)


def test_prices_integer_lines_and_winner():
    g = parse_message(EXAMPLE)
    c = contracts_for(g)
    rows = PM.predict(g, c, market={"prices": {"L2": {"OVER": 1.80, "UNDER": 2.05}}})
    _check(rows)
    over = [r for r in rows if r["side"] == "OVER"][0]
    assert abs(over["market_p"] - (1 / 1.80) / (1 / 1.80 + 1 / 2.05)) < 1e-9
    assert over["p"] > 0.5                                               # TOTAL has no residual: p follows the market
    txt = EXAMPLE.replace("-12.5", "-12").replace("+12.5", "+12").replace("165.5", "165")
    gi = parse_message(txt)
    rows = PM.predict(gi, contracts_for(gi))
    _check(rows)
    assert all(r["p_push"] > 0 for r in rows)
    w = parse_message("Upcoming Australian Rules Game: Richmond vs Collingwood, AFLW,\n"
                      "Estimated Game Time Start: 30 August 2027, 7:15 PM AEST\n\nRichmond ML\nCollingwood ML\n"
                      "Combined Total: Over/Under 84.5 Points\n")
    rows = PM.predict(w, contracts_for(w), market={"winner_prices": {"HOME": 1.60, "AWAY": 2.45}})
    _check(rows)
    assert rows[0]["family"] == "WINNER" and rows[0]["p_push"] > 0 and rows[0]["market_p"] > 0.55
    rows = PM.predict(w, contracts_for(w))                               # no anchor: model probability, said so
    _check(rows)
    assert rows[0]["market_p"] is None and "model probability only" in rows[0]["basis"]


def _synthetic(seed=3):
    import predict as P
    rng = np.random.default_rng(seed)
    teams = P.TEAMS
    strength = dict(zip(teams, rng.normal(0, 15, len(teams))))
    rows = []
    for season in range(2019, 2024):
        day0 = pd.Timestamp(f"{season}-03-15")
        for rnd in range(22):
            order = rng.permutation(teams)
            for k in range(0, 18, 2):
                h, a = order[k], order[k + 1]
                mh = 90 + (strength[h] - strength[a]) / 2 + 4
                ma = 90 - (strength[h] - strength[a]) / 2 - 4
                sh, sa = rng.poisson(mh / 3.7), rng.poisson(ma / 3.7)
                gh, ga = rng.binomial(sh, 0.53), rng.binomial(sa, 0.53)
                st = P.TEAM_STATE.get(h, "VIC")
                rows.append(dict(comp="AFL", season=season, date=(day0 + pd.Timedelta(days=7 * rnd)).date().isoformat(),
                                 start_utc="", round=f"R{rnd + 1}", stage="REG", home=h, away=a, hg=gh, hb=sh - gh,
                                 hs=6 * gh + sh - gh, ag=ga, ab=sa - ga, as_=6 * ga + sa - ga, venue=f"{h} ground",
                                 venue_state=st, home_state=st, away_state=P.TEAM_STATE.get(a, "VIC")))
    return pd.DataFrame(rows)


def test_leakage_as_of_uses_only_earlier_rows():
    hist = _synthetic()
    g = parse_message(EXAMPLE.replace("20 March 2027", "10 June 2023"))
    c = contracts_for(g)
    as_of = "2023-06-01"
    base = PM.predict(g, c, as_of=as_of, history=hist)
    later = hist.copy()
    m = later.date >= as_of
    assert m.any()
    later.loc[m, ["hg", "hb", "hs"]] = [[30, 0, 180]] * int(m.sum())     # rewrite every game on/after as_of
    same = PM.predict(g, c, as_of=as_of, history=later)
    assert [r["p"] for r in base] == [r["p"] for r in same]
    earlier = hist.copy()
    e = (earlier.date < as_of) & (earlier.date >= "2023-05-01") & earlier.home.isin(["Collingwood", "Carlton"])
    earlier.loc[e, ["hg", "hb", "hs"]] = [[30, 0, 180]] * int(e.sum())
    diff = PM.predict(g, c, as_of=as_of, history=earlier)
    hc = [r["p"] for r in base if r["family"] == "HANDICAP"], [r["p"] for r in diff if r["family"] == "HANDICAP"]
    assert hc[0] != hc[1]                                                 # the handicap residual sees earlier games
