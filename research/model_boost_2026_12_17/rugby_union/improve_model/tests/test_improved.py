"""pytest research/model_boost_2026_12_17/rugby_union/improve_model/tests/test_improved.py  (committed files only)."""
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
for p in (HERE, HERE.parent / "best", HERE.parent, ROOT):
    sys.path.insert(0, str(p))

import predict_improved as PI  # noqa: E402
import predict_best as PB  # noqa: E402

sys.path.insert(0, str(HERE.parent / "best" / "tests"))
from test_best import ALL_INFO, _owner, _pairs_ok  # noqa: E402

FIELDS = {"p", "p_push", "p_model", "market_p", "market_p_assumed", "info_used", "info_missing", "quality", "bet", "basis"}


def test_owner_example_without_information_equals_best():
    g, cs = _owner()
    rows, best = PI.predict(g, cs), PB.predict(g, cs)
    _pairs_ok(rows)
    for r, b in zip(rows, best):
        assert FIELDS <= set(r)
        assert r["p"] == b["p"] and r["quality"] == "MINIMAL" and r["bet"] == b["bet"] == "NO BET"


def test_owner_example_with_every_information_line_keeps_best_p_and_adds_shopping():
    g, cs = _owner(ALL_INFO)
    rows = PI.predict(g, cs)
    _pairs_ok(rows)
    h = {r["side"]: r for r in rows}
    best = {r["side"]: r for r in PB.predict(g, cs)}      # (lineups read through the same patched share)
    for s in h:
        assert abs(h[s]["p"] - best[s]["p"]) < 1e-12       # priced at the contract's own (main) line: unchanged
        assert h[s]["quality"] == "FULL" and not h[s]["bet"].startswith("BET")
    sh = h["HOME"]["shopping"]
    assert sh["best_book"] == "Pinnacle" and sh["best_price"] == 1.95 and sh["n_books"] == 2
    assert abs(sh["gain_vs_avg"] - (1.95 / 1.925 - 1)) < 1e-4
    assert "line shopping" in h["HOME"]["basis"]


def test_transfer_from_another_line_and_winner_from_handicap():
    g, cs = _owner("Price: Leinster -10.5 @ 1.95 (bet365); Munster +10.5 @ 1.87 (bet365)\nPrice: Over 47.5 @ 1.90; Under 47.5 @ 1.90")
    cs = list(cs) + [dict(label="L9", family="WINNER", side="HOME", line=""), dict(label="L9", family="WINNER", side="AWAY", line="")]
    rows = PI.predict(g, cs)
    _pairs_ok(rows)
    best = PB.predict(g, cs)
    by = {(r["family"], r["side"]): r for r in rows}
    hb = {(r["family"], r["side"]): r for r in best}
    # best answers 0.5 at -8.5 (no price at that line); the transfer prices it from -10.5 and is above the -10.5 price
    assert abs(hb[("HANDICAP", "HOME")]["p"] - 0.5 * (1 - hb[("HANDICAP", "HOME")]["p_push"])) < 1e-12
    p_105 = (1 / 1.95) / (1 / 1.95 + 1 / 1.87)
    ph = by[("HANDICAP", "HOME")]["p"] / (1 - by[("HANDICAP", "HOME")]["p_push"])
    assert ph > p_105 + 0.02
    assert by[("HANDICAP", "HOME")]["p_source"].startswith("transfer") and by[("HANDICAP", "HOME")]["quality"] == "PARTIAL"
    assert by[("HANDICAP", "HOME")]["market_p_assumed"] is True          # no price you can take at -8.5
    # total 45.5 from 47.5 at even money: over more likely than 0.5
    po = by[("TOTAL", "OVER")]["p"] / (1 - by[("TOTAL", "OVER")]["p_push"])
    assert 0.52 < po < 0.62
    # winner: no winner price -> from the handicap price, not the score model
    pw = by[("WINNER", "HOME")]["p"]
    assert by[("WINNER", "HOME")]["p_source"].startswith("transfer") and 0.7 < pw < 0.9
    assert abs(pw - hb[("WINNER", "HOME")]["p"]) > 1e-6
    for r in rows:
        assert not r["bet"].startswith("BET")


def test_monotone_in_the_line():
    ps = []
    for line in (-4.5, -6.5, -8.5, -12.5, -14.5):
        g, _ = _owner("Price: Leinster -10.5 @ 1.91; Munster +10.5 @ 1.91")
        cs = [dict(label="L1", family="HANDICAP", side="HOME", line=f"{line}"), dict(label="L1", family="HANDICAP", side="AWAY", line=f"{-line}")]
        r = PI.predict(g, cs)
        _pairs_ok(r)
        ps.append(r[0]["p"] / (1 - r[0]["p_push"]))
    assert all(a > b for a, b in zip(ps, ps[1:]))


def test_leakage_as_of():
    import predict as BASE
    g = {"sport": "Rugby Union", "competition": "URC", "home": "Leinster", "away": "Munster",
         "scheduled_start": "2024-03-01T06:00:00+11:00", "neutral": False,
         "info": {"price": ["Leinster -10.5 @ 1.91; Munster +10.5 @ 1.91"]}}
    cs = [dict(label="L1", family="HANDICAP", side="HOME", line="-8.5"), dict(label="L1", family="HANDICAP", side="AWAY", line="8.5")]
    rows = PI.predict(g, cs, as_of="2024-02-25")
    b = BASE.predict(g, cs, as_of="2024-02-25")
    for r, q in zip(rows, b):
        assert abs(r["p_model"] - q["p"] / (1 - q["p_push"])) < 1e-12
    assert "state 2024-02-25" in rows[0]["basis"]
    # the transfer uses only the request's prices and the frozen dev-fitted (2016-2022) distribution
    assert PI.params()["market_dist_fit"].count("2016-2022") == 1


def test_params_small_and_cells_frozen():
    for f in (HERE / "params").iterdir():
        assert f.stat().st_size < 5_000_000
    C = PI.params()["cells"]
    on = {k for k, v in C.items() if v["on"]}
    assert on == {"HANDICAP_otherline_mainprice", "TOTAL_otherline_mainprice", "HANDICAP_otherline_ownprice",
                  "TOTAL_otherline_ownprice", "WINNER_hcp_only"}
    for k in on:
        assert C[k]["dev_logloss_change"] < 0 and C[k]["test_hi"] <= 0.0011
    assert PB.PASSED_RULES == ()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
