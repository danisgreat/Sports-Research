"""pytest research/model_boost_2026_12_17/australian_rules/tests -q   (committed files only; the leakage check uses a
synthetic history, so no private data is needed)."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(SPORT, "../../.."))
sys.path[:0] = [SPORT, ROOT]
import predict as P  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402

EXAMPLE = """Upcoming Australian Rules Game: Collingwood vs Carlton, AFL,
Estimated Game Time Start: 20 March 2027, 7:40 PM AEDT (can be delayed so continue the process as normal)

Collingwood -12.5
Carlton +12.5
Combined Total: Over/Under 165.5 Points
"""


def _pairs(rows):
    by = {}
    for r in rows:
        by.setdefault(r["label"], []).append(r)
    return by


def _check(rows):
    assert rows
    for r in rows:
        assert 0 < r["p"] < 1, r
        assert 0 <= r["p_push"] < 1
        assert r["basis"]
    for label, rs in _pairs(rows).items():
        assert len(rs) == 2
        assert abs(rs[0]["p"] + rs[1]["p"] + rs[0]["p_push"] - 1) < 1e-9, label
        assert abs(rs[0]["p_push"] - rs[1]["p_push"]) < 1e-12


def test_params_committed_and_small():
    assert os.path.getsize(P.PARAMS) < 5_000_000
    fit = P.load()
    assert fit["as_of"] == "2026-12-16" and set(fit["comps"]) >= {"AFL", "AFLW"}


def test_owner_example():
    g = parse_message(EXAMPLE)
    rows = P.predict(g, contracts_for(g))
    assert [r["family"] for r in rows] == ["HANDICAP", "HANDICAP", "TOTAL", "TOTAL"]
    _check(rows)
    assert all(r["p_push"] == 0 for r in rows)  # half-point lines


def test_integer_lines_winner_aflw_unknown_and_finals():
    txt = EXAMPLE.replace("-12.5", "-12").replace("+12.5", "+12").replace("165.5", "165")
    g = parse_message(txt)
    rows = P.predict(g, contracts_for(g))
    _check(rows)
    assert all(r["p_push"] > 0 for r in rows)
    w = parse_message("Upcoming Australian Rules Game: Richmond vs Collingwood, AFLW,\n"
                      "Estimated Game Time Start: 30 August 2027, 7:15 PM AEST\n\nRichmond ML\nCollingwood ML\n"
                      "Combined Total: Over/Under 84.5 Points\n")
    rows = P.predict(w, contracts_for(w))
    _check(rows)
    assert rows[0]["family"] == "WINNER" and rows[0]["p_push"] > 0  # home-and-away draw stands (push)
    f = dict(w, competition="AFLW Grand Final")
    rows = P.predict(f, contracts_for(w))
    _check(rows)
    assert rows[0]["p_push"] == 0  # finals: extra time until a winner
    u = dict(g, home="Tasmania Devils")
    rows = P.predict(u, contracts_for(g))
    _check(rows)
    assert "unknown team" in rows[0]["basis"]


def _synthetic(seed=3):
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
    base = P.predict(g, c, as_of=as_of, history=hist, draws=20000)
    later = hist.copy()
    m = later.date >= as_of
    assert m.any()
    later.loc[m, ["hg", "hb", "hs"]] = [[30, 0, 180]] * int(m.sum())  # rewrite every game on/after as_of
    same = P.predict(g, c, as_of=as_of, history=later, draws=20000)
    assert [r["p"] for r in base] == [r["p"] for r in same]
    earlier = hist.copy()
    e = (earlier.date < as_of) & (earlier.date >= "2023-05-01") & earlier.home.isin(["Collingwood", "Carlton"])
    earlier.loc[e, ["hg", "hb", "hs"]] = [[30, 0, 180]] * int(e.sum())
    diff = P.predict(g, c, as_of=as_of, history=earlier, draws=20000)
    assert [r["p"] for r in base] != [r["p"] for r in diff]
    assert "refitted on games known by 2023-06-01" in base[0]["basis"]


def test_gbm_columns_use_training_availability_only():
    from fitting import gbm_columns

    X = pd.DataFrame({
        "L": [80, 80, 80],
        "partial": [np.nan, 12, 13],
        "future_only": [np.nan, np.nan, 44],
        "regular": [1, 2, 3],
    })
    train = np.array([True, True, False])
    assert gbm_columns(X, train) == ["partial", "regular"]
    X.loc[2, "future_only"] = np.nan
    assert gbm_columns(X, train) == ["partial", "regular"]
