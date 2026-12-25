"""pytest for the American football market-anchored predict() (18 Dec 2026)."""
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(FOLDER, "../../../.."))
sys.path.insert(0, ROOT)
sys.path.insert(0, FOLDER)

import predict_market as PM  # noqa: E402

OWNER = """Upcoming American Football Game: Alabama @ Vanderbilt, NCAAF,
Estimated Game Time Start: 15 November 2026, 4:45 AM AEDT (can be delayed so continue the process as normal)

Alabama -14.5
Vanderbilt +14.5
Combined Total: Over/Under 48.5 Points
"""

NFL = """Upcoming American Football Game: SF 49ers @ LA Rams, NFL,
Estimated Game Time Start: 11 January 2027, 8:15 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
49ers +3
Rams -3
Combined Total: Over/Under 47 Points
"""


def parsed(text):
    from ml import one_chat_ops as o
    g = o.parse_message(text)
    g = g[0] if isinstance(g, list) else g
    return g, o.contracts_for(g)


def check(rows):
    assert rows
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert r["basis"]
        assert "market_p" in r
    by = {}
    for r in rows:
        by.setdefault((r["label"], r["family"]), []).append(r)
    for (_, fam), rs in by.items():
        if len(rs) == 2:
            push = rs[0].get("p_push", 0.0)
            assert abs(rs[0]["p"] + rs[1]["p"] + push - 1) < 1e-9, rs
            if rs[0]["market_p"] is not None:
                assert abs(rs[0]["market_p"] + rs[1]["market_p"] + push - 1) < 1e-9


def test_owner_example():
    g, c = parsed(OWNER)
    rows = PM.predict(g, c)
    check(rows)
    for r in rows:
        if r["family"] in ("HANDICAP", "TOTAL"):
            assert abs(r["market_p"] - 0.5) < 1e-9  # standard two-way line: the market says 0.5
            assert abs(r["p"] - r["market_p"]) < 0.15  # market-anchored: stays near the line's probability
    assert "unknown team" not in rows[0]["basis"]


def test_nfl_prices_and_push():
    g, c = parsed(NFL)
    rows = PM.predict(g, c, market={"spread_prices": (-120, 100), "total_prices": (-110, -110), "wind_mph": 20})
    check(rows)
    sp = [r for r in rows if r["family"] == "HANDICAP"]
    assert sp[0]["p_push"] > 0.05  # 3 is a key number
    home = [r for r in sp if r["side"] == "HOME"][0]
    assert home["market_p"] > 0.5 * (1 - home["p_push"])  # -120 home price -> market favours the home side


def test_opening_line_model():
    g, c = parsed(OWNER)
    rows = PM.predict(g, c, market={"is_opening_line": True})
    check(rows)
    assert "opening-line model" in rows[0]["basis"]


def test_features_match_training_design():
    """predict_market.features must rebuild exactly what market.design fitted on (private rows needed)."""
    path = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/american_football/market/rows.parquet")
    if not os.path.exists(path):
        pytest.skip("private rows not on this machine")
    import market as K
    R = K.load_rows()
    rng = np.random.default_rng(0)
    for grp, fam in K.SEGMENTS:
        x = R[R.has_mod & R.grp.eq(grp) & R.fam.eq(fam)].reset_index(drop=True)
        x = x.iloc[rng.choice(len(x), 40, replace=False)].reset_index(drop=True)
        X = K.design(x, grp, fam)
        for i in range(len(x)):
            r = x.iloc[i].to_dict()
            r = {k: (None if isinstance(v, float) and v != v and k in ("wind", "temp") else v) for k, v in r.items()}
            r["div_game"] = 0.0 if r["div_game"] is None or r["div_game"] != r["div_game"] else r["div_game"]
            f = PM.features(r, grp, fam)
            for col in X.columns:
                assert abs(f[col] - X[col].iat[i]) < 1e-9, (grp, fam, col, f[col], X[col].iat[i])


def test_leakage_as_of():
    """With as_of the score-model part replays only results dated before as_of; the frozen market fits were made on
    games dated <= 2022-12-31, so no game after the fit date enters them."""
    import json
    P = json.load(open(os.path.join(FOLDER, "params", "market_params.json")))
    assert "2022-12-31" in P["fitted_on"]
    if not os.path.exists(PM.V1.PRIVATE_HISTORY):
        pytest.skip("private results table not on this machine")
    import pandas as pd
    g, c = parsed(OWNER)
    as_of = "2026-11-01"
    rows = PM.predict(g, c, as_of=as_of)
    check(rows)
    n_before = int((pd.read_csv(PM.V1.PRIVATE_HISTORY, usecols=["date"]).date < as_of).sum())
    assert f"replayed {n_before} results dated before {as_of}" in rows[0]["basis"]
