"""pytest for the ice hockey boost model: committed params only, the owner's example request, complementary sides,
and a leakage check on the as_of replay."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, "../../.."))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import predict as PR  # noqa: E402

EXAMPLE = """Upcoming Ice Hockey Game: NY Rangers @ PHI Flyers, NHL,
Estimated Game Time Start: 17 December 2026, 11:37 PM AEDT (can be delayed so continue the process as normal)
(including OT)
Rangers +1.5
Flyers -0.5/ML
Combined Total: Over/Under 5.5 Goals
"""


def _example():
    from ml.one_chat_ops import parse_message, contracts_for
    g = parse_message(EXAMPLE)
    return g, contracts_for(g)


def test_example_request():
    g, cons = _example()
    rows = PR.predict(g, cons)
    assert len(rows) == len(cons) == 6
    for r in rows:
        assert 0 < r["p"] < 1, r
        assert r["basis"]
    assert "Philadelphia Flyers" in rows[0]["basis"] and "New York Rangers" in rows[0]["basis"]
    by = {}
    for r in rows:
        by.setdefault((r["label"], r["family"]), []).append(r)
    for pair in by.values():
        assert len(pair) == 2
        tot = sum(r["p"] for r in pair) + pair[0].get("p_push", 0.0)
        assert abs(tot - 1) < 1e-6, pair


def test_integer_line_push():
    g, _ = _example()
    cons = [dict(label="X", family="TOTAL", side=s, line="6", endpoint="FULL_GAME_INCL_OT_SO") for s in ("OVER", "UNDER")]
    rows = PR.predict(g, cons)
    assert rows[0]["p_push"] > 0.05
    assert abs(rows[0]["p"] + rows[1]["p"] + rows[0]["p_push"] - 1) < 1e-6
    hc = [dict(label="H", family="HANDICAP", side="HOME", line="-1", endpoint="FULL_GAME_INCL_OT_SO"),
          dict(label="H", family="HANDICAP", side="AWAY", line="1", endpoint="FULL_GAME_INCL_OT_SO")]
    rows = PR.predict(g, hc)
    assert abs(rows[0]["p"] + rows[1]["p"] + rows[0]["p_push"] - 1) < 1e-6


def test_unknown_team_and_competition():
    g, cons = _example()
    g2 = dict(g, home="Qwxz Zzyzx")
    rows = PR.predict(g2, cons)
    assert all(0 < r["p"] < 1 for r in rows) and "newcomer prior" in rows[0]["basis"]
    g3 = dict(g, competition="Imaginary Hockey Cup")
    rows = PR.predict(g3, cons)
    assert all(0 < r["p"] < 1 for r in rows) and "not modelled" in rows[0]["basis"]


def test_leakage_as_of(tmp_path):
    """Replaying as_of a past date must ignore every row dated on/after it: changing a later result leaves the
    prediction unchanged, changing an earlier one moves it."""
    rng = np.random.default_rng(0)
    teams = ["Alpha", "Bravo", "Charlie", "Delta"]
    rows = []
    t0 = int(pd.Timestamp("2025-10-01", tz="UTC").timestamp())
    for i in range(120):
        h, a = rng.choice(4, 2, replace=False)
        hg, ag = int(rng.poisson(3.2)), int(rng.poisson(2.8))
        if hg == ag:
            hg += 1
        ts = t0 + i * 86400
        rows.append(dict(comp="NHL", stage="REG", ts=ts, date=str(pd.Timestamp(ts, unit="s").date()), home=teams[h],
                         away=teams[a], hg=hg, ag=ag, reg_h=hg, reg_a=ag, decided="REG", neutral=0, source="test", ref=""))
    df = pd.DataFrame(rows)
    p1 = tmp_path / "h1.csv"
    df.to_csv(p1, index=False)
    as_of = str(df.date.iloc[80])
    game = dict(sport="Ice Hockey", competition="NHL", home="Alpha", away="Bravo",
                scheduled_start=as_of + "T23:00:00+00:00", neutral=False, lines=[])
    cons = [dict(label="L", family="WINNER", side="HOME", line="", endpoint="FULL_GAME_INCL_OT_SO")]
    base = PR.predict(game, cons, as_of=as_of, history=str(p1))[0]["p"]
    late = df.copy()
    late.loc[late.index >= 80, ["hg", "reg_h"]] = 15  # rows on/after as_of: must not matter
    p2 = tmp_path / "h2.csv"
    late.to_csv(p2, index=False)
    assert PR.predict(game, cons, as_of=as_of, history=str(p2))[0]["p"] == pytest.approx(base, abs=1e-12)
    early = df.copy()
    early.loc[early.index < 79, ["hg", "reg_h"]] = 0
    p3 = tmp_path / "h3.csv"
    early.to_csv(p3, index=False)
    assert abs(PR.predict(game, cons, as_of=as_of, history=str(p3))[0]["p"] - base) > 1e-4
