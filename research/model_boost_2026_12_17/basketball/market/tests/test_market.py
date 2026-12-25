"""pytest for the market-anchored basketball predictor (committed files only)."""
import sys
from pathlib import Path

import pytest

MK = Path(__file__).resolve().parents[1]
BB = MK.parent
ROOT = BB.parents[2]
for p in (MK, BB, ROOT):
    sys.path.insert(0, str(p))

import predict as P  # noqa: E402
import predict_market as PM  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402

OWNER = """Upcoming Basketball Game: SA Spurs @ TOR Raptors, NBA,
Estimated Game Time Start: 17 December 2026, 11:40 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
Spurs -2.5
Raptors +2.5
Combined Total: Over/Under 217.5 Points
"""

NCAA = """Upcoming Basketball Game: Duke Blue Devils vs North Carolina Tar Heels, NCAA,
Estimated Game Time Start: 17 December 2026, 11:00 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
Duke -6
North Carolina +6
Combined Total: Over/Under 150.5 Points
"""


def _check(rows):
    by = {}
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert 0 <= r["p_push"] < 1
        assert 0 < r["market_p"] < 1
        by.setdefault((r["family"], r["label"]), []).append(r)
    for (fam, _), pair in by.items():
        if len(pair) == 2:
            s = pair[0]["p"] + pair[1]["p"] + pair[0]["p_push"]
            assert abs(s - 1) < 1e-6, (fam, s)
            assert abs(pair[0]["market_p"] + pair[1]["market_p"] - 1) < 1e-9


def test_owner_example():
    g = parse_message(OWNER)
    rows = PM.predict(g, contracts_for(g))
    _check(rows)
    for r in rows:
        assert r["market_p"] == 0.5                       # standard line, no prices
        assert abs(r["p_decided"] - 0.5) < 0.05           # NBA close: the market holds what the model knows
        assert "market-residual" in r["basis"]


def test_ncaa_integer_line_and_prices():
    g = parse_message(NCAA)
    c = contracts_for(g)
    rows = PM.predict(g, c)
    _check(rows)
    hc = [r for r in rows if r["family"] == "HANDICAP"]
    assert hc[0]["p_push"] > 0
    pr = {("HANDICAP", "HOME"): 1.80, ("HANDICAP", "AWAY"): 2.02, ("TOTAL", "OVER"): 1.91, ("TOTAL", "UNDER"): 1.91}
    rows2 = PM.predict(g, c, market={"prices": pr})
    _check(rows2)
    h2 = [r for r in rows2 if r["family"] == "HANDICAP" and r["side"] == "HOME"][0]
    assert h2["market_p"] > 0.5


def test_unknown_competition_returns_market_p():
    text = OWNER.replace("SA Spurs @ TOR Raptors, NBA", "Foo Bars @ Baz Quux, Martian League") \
        .replace("Spurs -2.5", "Bars -2.5").replace("Raptors +2.5", "Quux +2.5")
    g = parse_message(text)
    rows = PM.predict(g, contracts_for(g))
    _check(rows)
    for r in rows:
        assert r["p_decided"] == pytest.approx(r["market_p"])
        assert "no market-residual model" in r["basis"]


def test_leakage_as_of_uses_only_earlier_games(monkeypatch):
    g = parse_message(OWNER)
    c = contracts_for(g)
    as_of = "2026-11-20"
    base = PM.predict(g, c, as_of=as_of)
    real = P._read_recent()

    def scrambled():
        out = []
        for r in real:
            r = dict(r)
            if r["date"] >= as_of:
                r["hs"], r["as_"] = r["as_"], str(float(r["hs"]) + 40)
            out.append(r)
        return out

    P._state.cache_clear()
    monkeypatch.setattr(P, "_read_recent", scrambled)
    again = PM.predict(g, c, as_of=as_of)
    P._state.cache_clear()
    for a, b in zip(base, again):
        assert a["p"] == pytest.approx(b["p"], abs=1e-12)


def test_params_small_and_fitted_on_development_only():
    pj = MK / "params_market.json"
    assert pj.stat().st_size < 5_000_000
    import json
    d = json.loads(pj.read_text())
    assert d["fitted_on"] == "games <= 2022-12-31"


def test_opener_move_model_sides_consistent():
    g = parse_message(OWNER)
    rows = PM.predict(g, contracts_for(g), market={"line_is": "open"})
    _check(rows)
    for fam in ("HANDICAP", "TOTAL"):
        pair = [r for r in rows if r["family"] == fam]
        assert abs(pair[0]["move_pred"] + pair[1]["move_pred"]) < 1e-9
        assert not (pair[0]["move_bet"] and pair[1]["move_bet"])
