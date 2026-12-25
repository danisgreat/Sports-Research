"""pytest research/model_boost_2026_12_17/soccer/tests -q   (runs from committed files; the as_of rebuild test
needs the private games table and is skipped without it)."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import model as M  # noqa: E402
import predict as PR  # noqa: E402

OWNER_EXAMPLE = """Upcoming Soccer/Football Game: Man United vs Coventry, English Premier League,
Estimated Game Time Start: 6 December 2026, 3:35 AM AEDT (can be delayed so continue the process as normal)

Combined First Half Goals: Over/Under 0.5 Goals;
Combined Total Goals: Over/Under 2.5 Goals;
Combined Total Corners: Over/Under 10.5 Corners;
"""


def _parsed(text=OWNER_EXAMPLE):
    from ml.one_chat_ops import contracts_for, parse_message
    g = parse_message(text.strip())
    return g, contracts_for(g)


def _check_pairs(rows):
    by = {}
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        by.setdefault((r["label"], r["family"], r["line"]), {})[r["side"]] = r
    for key, sides in by.items():
        assert set(sides) == {"OVER", "UNDER"}, key
        push = sides["OVER"].get("p_push", 0.0) or 0.0
        assert abs(sides["OVER"]["p"] + sides["UNDER"]["p"] + push - 1) < 1e-4, key
    return by


def test_params_load():
    prm = PR.load_params()
    assert prm["meta"]["state_date"] >= "2026-12-01"
    assert len(prm["teams"]) > 1000 and len(prm["comps"]) > 50
    for f in M.FAMILIES:
        assert f in prm["cal"]


def test_owner_example():
    g, cs = _parsed()
    rows = PR.predict(g, cs)
    assert len(rows) == 6
    by = _check_pairs(rows)
    fh = by[("L1", "PERIOD", "0.5")]["OVER"]["p"]
    ft = by[("L2", "TOTAL", "2.5")]["OVER"]["p"]
    co = by[("L3", "CORNERS", "10.5")]["OVER"]["p"]
    assert 0.55 < fh < 0.9 and 0.3 < ft < 0.8 and 0.2 < co < 0.8
    assert all("Premier League" in r["basis"] for r in rows)


def test_integer_line_push_and_unknown_team():
    g, cs = _parsed()
    g = dict(g, home="Totally Unknown Rovers XYZ")
    for c in cs:
        if c["family"] == "CORNERS":
            c["line"] = "10"
    rows = PR.predict(g, cs)
    by = _check_pairs(rows)
    assert by[("L3", "CORNERS", "10")]["OVER"].get("p_push", 0) > 0.03
    assert any("unknown team" in r["basis"] for r in rows)


def test_rating_walk_uses_only_earlier_dates():
    """Changing a result on day D (or adding a query row) must not change any prediction made for day <= D."""
    teams = ["x|a", "x|b", "x|c", "x|d"]
    rng = np.random.default_rng(1)
    rows = []
    for d in range(60):
        h, a = rng.choice(4, 2, replace=False)
        rows.append(dict(comp="Soccer/T", date=pd.Timestamp("2020-01-01") + pd.Timedelta(days=d // 2), kh=teams[h],
                         ka=teams[a], ft_h=int(rng.poisson(1.5)), ft_a=int(rng.poisson(1.1)), ht_h=0.0, ht_a=1.0,
                         c_h=5.0, c_a=4.0, s_h=np.nan, s_a=np.nan, st_h=np.nan, st_a=np.nan, neutral=0))
    g = pd.DataFrame(rows)
    e, *_ = M.encode(g)
    o1, _ = M.run(e, M.Params())
    cut = 40
    g2 = g.copy()
    g2.loc[cut:, ["ft_h", "ft_a"]] = 9
    e2, *_ = M.encode(g2)
    o2, _ = M.run(e2, M.Params())
    day = g.date.iloc[cut]
    same = (g.date <= day).to_numpy()
    assert np.allclose(o1["lh"][same], o2["lh"][same]) and np.allclose(o1["lch"][same], o2["lch"][same])
    assert not np.allclose(o1["lh"][~same], o2["lh"][~same])
    g3 = g.copy()
    g3.loc[cut, ["ft_h", "ft_a"]] = np.nan   # query row: predicted, never learned from
    e3, *_ = M.encode(g3)
    o3, _ = M.run(e3, M.Params())
    assert np.isfinite(o3["lh"][cut])


def test_as_of_rebuild_uses_only_earlier_rows():
    import export
    p = export.PRIV / "tables/games.parquet"
    if not p.exists():
        pytest.skip("private games table not available")
    g, cs = _parsed()
    as_of = "2024-03-01"
    teams, comps, pools, last = PR.rebuild_state(as_of)
    assert last < as_of
    rows = PR.predict(g, cs, as_of=as_of)
    _check_pairs(rows)
    assert all(f"state {last}" in r["basis"] for r in rows)

def test_resolver_never_crosses_group():
    teams = [dict(key="uk|alpha city", name="Alpha City", names="Alpha City", comps="League", last=1, ng=5), dict(key="uk-w|beta city", name="Beta City", names="Beta City", comps="League", last=1, ng=5)]
    resolver = PR.Resolver(teams, [dict(comp="League")])
    assert resolver.team("Alpha City", "League", women=False)[0] == 0
    assert resolver.team("Beta City", "League", women=True)[0] == 1
    assert resolver.team("Alpha City", "League", women=True)[0] is None
    assert resolver.team("Alpha", "League", women=True)[0] is None
    assert resolver.team("Alph City", "League", women=True)[0] is None
    assert resolver.team("Beta City", "League", women=False)[0] is None
    assert resolver.team("Beta", "League", women=False)[0] is None
    assert resolver.team("Bta City", "League", women=False)[0] is None
    assert resolver.team("Alpha City", None, women=True)[0] is None
    assert resolver.team("Beta City", None, women=False)[0] is None

def test_group_mismatch_is_reported(monkeypatch):
    g, cs = _parsed()
    monkeypatch.setattr(PR.Resolver, "team", lambda self, name, *args, **kwargs: (None, "group mismatch" if name == g["home"] else "unknown"))
    rows = PR.predict(g, cs)
    assert all("group mismatch" in r["basis"] and "unknown team" in r["basis"] for r in rows)