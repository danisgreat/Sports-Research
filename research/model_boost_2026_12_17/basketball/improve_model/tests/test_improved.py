"""pytest for the improved basketball model (committed files only)."""
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "best"))
sys.path.insert(0, str(ROOT))

import predict_best as PB  # noqa: E402
import predict_improved as PI  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402
from ml.tests.test_req_v6_owner_formats import OWNER as OWNER_ALL  # noqa: E402

OWNER = split_messages(OWNER_ALL)[0]
assert OWNER.startswith("Upcoming Basketball Game")

INFO = """Price: Spurs -2.5 @ 1.91; Raptors +2.5 @ 1.91; Over 217.5 @ 1.95; Under 217.5 @ 1.87
Opening: Spurs -3 @ 1.91; Over 219.5 @ 1.91 (posted 16 December 2026 10:00 AEDT)
Bet time: 17 December 2026 09:30 AEDT
Book: Pinnacle
Out: Spurs: Victor Wembanyama; Raptors: none
Rest: Spurs 1; Raptors 2
Venue: Scotiabank Arena
Referee: Scott Foster
Lineups: Spurs: De'Aaron Fox, Stephon Castle, Devin Vassell, Harrison Barnes, Luke Kornet
Notes: test request with every information line
"""

OPEN_TOTAL = """Upcoming Basketball Game: SA Spurs @ TOR Raptors, NBA,
Estimated Game Time Start: 17 December 2026, 11:40 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
Combined Total: Over/Under 199.5 Points
Opening: Over 199.5 @ 1.91; Under 199.5 @ 1.91
"""

NCAA = """Upcoming Basketball Game: Duke vs North Carolina, NCAA,
Estimated Game Time Start: 17 December 2026, 11:00 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
Duke ML
North Carolina ML
Combined Total: Over/Under 150.5 Points
Price: Duke ML @ 1.50; North Carolina ML @ 2.70; Over 150.5 @ 1.91; Under 150.5 @ 1.91
"""

FIELDS = {"p", "p_push", "p_model", "market_p", "market_p_assumed", "info_used", "info_missing", "quality", "bet",
          "basis", "p_best", "model"}


def _with_info(text, info):
    head, rest = text.split("\n", 1)
    return head + "\n" + info + rest


def _check(rows):
    assert rows
    by = {}
    for r in rows:
        assert FIELDS <= set(r), set(r) ^ FIELDS
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert 0 <= r["p_push"] < 1 and 0 < r["p_model"] < 1 and 0 < r["market_p"] < 1
        assert r["quality"] in ("FULL", "PARTIAL", "MINIMAL")
        assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH: ")       # no rule is recorded as passed
        by.setdefault((r["family"], r["label"]), []).append(r)
    for (fam, _), pair in by.items():
        if len(pair) == 2:
            push = 0 if fam == "WINNER" else pair[0]["p_push"]
            assert abs(pair[0]["p"] + pair[1]["p"] + push - 1) < 1e-6, (fam, pair)
            assert abs(pair[0]["p_model"] + pair[1]["p_model"] + push - 1) < 1e-6


def test_owner_example_lines_only_matches_best_at_closing_lines():
    g = parse_message(OWNER)
    rows = PI.predict(g, contracts_for(g))
    _check(rows)
    for r in rows:
        assert r["market_p_assumed"] is True and r["quality"] == "MINIMAL"
        assert set(r["info_missing"]) >= {"price", "out", "opening"}
        assert r["model"] == "best" and r["p"] == pytest.approx(r["p_best"])   # NBA closing-type lines: market


def test_owner_example_with_every_info_line():
    g = parse_message(_with_info(OWNER, INFO))
    rows = PI.predict(g, contracts_for(g))
    _check(rows)
    best = PB.predict(g, contracts_for(g))
    for a, b in zip(rows, best):
        for k in ("p_push", "p_model", "market_p", "info_used", "info_missing", "quality"):
            assert a[k] == b[k]
    ov = [r for r in rows if r["family"] == "TOTAL" and r["side"] == "OVER"][0]
    assert ov["quality"] == "FULL" and ov["blend_line"] == "close" and ov["model"] == "best"


def test_open_total_uses_improved_residual_and_never_bets():
    g = parse_message(OPEN_TOTAL)
    rows = PI.predict(g, contracts_for(g))
    _check(rows)
    over = [r for r in rows if r["side"] == "OVER"][0]
    assert over["blend_line"] == "open" and over["model"] == "improved"
    assert over["p"] != pytest.approx(over["p_best"], abs=1e-6)
    assert "improved: p = market" in over["basis"]
    assert not any(r["bet"].startswith("BET") for r in rows)


def test_rule_is_held_at_watch_even_if_params_say_bet(monkeypatch):
    p = dict(PI.params())
    p["rule"] = {**p["rule"], "status": "BET", "tau": 0.5}
    monkeypatch.setattr(PI, "params", lambda: p)
    g = parse_message(OPEN_TOTAL)
    rows = PI.predict(g, contracts_for(g))
    assert not any(r["bet"].startswith("BET") for r in rows)


def test_ncaa_total_improved_and_winner_is_market():
    g = parse_message(NCAA)
    rows = PI.predict(g, contracts_for(g))
    _check(rows)
    w = [r for r in rows if r["family"] == "WINNER"]
    assert w[0]["p"] == pytest.approx(w[0]["market_p"], abs=1e-9) and w[0]["model"] == "best"
    t = [r for r in rows if r["family"] == "TOTAL"][0]
    assert t["model"] == "improved" and "NCAA|T|close" in t["basis"]


def test_wnba_transfer_not_deployed():
    c = PI.params()["cells"].get("WNBA|T|open")
    assert c is not None and c["deployed"] is False and "transfer" in c["not_deployed_reason"]
    assert PI._weights("WNBA|T|open", None) is None


def test_leakage_as_of_uses_fit_from_start_of_year():
    w = PI._weights("NBA|T|open", "2026-11-20")
    assert w == PI.params()["cells"]["NBA|T|open"]["fits_by_year"]["2026"]
    w_now = PI._weights("NBA|T|open", None)
    assert w_now["coef"] == PI.params()["cells"]["NBA|T|open"]["coef"]


def test_leakage_as_of_later_results_do_not_matter(monkeypatch):
    import predict as P
    g = parse_message(OPEN_TOTAL)
    c = contracts_for(g)
    as_of = "2026-11-20"
    base = PI.predict(g, c, as_of=as_of)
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
    again = PI.predict(g, c, as_of=as_of)
    P._state.cache_clear()
    for a, b in zip(base, again):
        assert a["p"] == pytest.approx(b["p"], abs=1e-12)


def test_spy_restores_distribution():
    import predict as P
    before = (P.distribution, P._tree_predict)
    g = parse_message(OPEN_TOTAL)
    PI.predict(g, contracts_for(g))
    assert (P.distribution, P._tree_predict) == before
