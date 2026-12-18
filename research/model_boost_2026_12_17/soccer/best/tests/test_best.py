"""pytest research/model_boost_2026_12_17/soccer/best/tests -q   (committed files only; one leakage test needs the
private games table and is skipped without it)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

BEST = Path(__file__).resolve().parents[1]
SOC = BEST.parent
ROOT = SOC.parents[2]
for p in (str(BEST), str(SOC), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import predict_best as PB  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402
from ml.tests.test_req_v6_owner_formats import OWNER  # noqa: E402

SOCCER = next(m for m in split_messages(OWNER) if m.startswith("Upcoming Soccer"))
ALL_INFO = """
Price: Over 2.5 goals @ 1.80; Under 2.5 goals @ 2.02; First half over 0.5 @ 1.33; First half under 0.5 @ 3.25; Corners over 10.5 @ 1.95; Corners under 10.5 @ 1.85
Opening: Over 2.5 @ 1.85; Under 2.5 @ 1.95 (posted 2 December 2026 09:00 AEDT)
Close: Over 2.5 @ 1.75; Under 2.5 @ 2.10
Bet time: 5 December 2026 20:00 AEDT
Book: Pinnacle
Lineups: Man United: Onana, Dalot, Maguire, Martinez, Shaw, Mainoo, Fernandes, Mount, Garnacho, Hojlund, Rashford; Coventry: Collins, van Ewijk, Thomas, Kitching, Bidwell, Sheaf, Eccles, Torp, Simms, Wright, Sakamoto
Out: Man United: Lisandro Martinez; Coventry: none
Weather: 7C, wind 20 km/h, light rain
Venue: Old Trafford
Referee: Michael Oliver
Rest: Man United 3; Coventry 4
Notes: FA Cup replay midweek
"""


def _run(text, **kw):
    g = parse_message(text.strip())
    return g, PB.predict(g, contracts_for(g), **kw)


def _pairs(rows):
    by = {}
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        by.setdefault((r["label"], r["family"], r["line"]), {})[r["side"]] = r
    for key, s in by.items():
        assert set(s) == {"OVER", "UNDER"}, key
        push = s["OVER"].get("p_push", 0.0) or 0.0
        assert abs(s["OVER"]["p"] + s["UNDER"]["p"] + push - 1) < 1e-5, key
        assert abs(s["OVER"]["market_p"] + s["UNDER"]["market_p"] - 1) < 1e-5, key
    return by


def test_owner_example_no_info():
    g, rows = _run(SOCCER)
    assert g["info"] == {}
    assert len(rows) == 6
    by = _pairs(rows)
    for r in rows:
        assert r["p"] == r["p_model"]                    # no price: the score model is the answer
        assert r["market_p"] == 0.5 and r["market_p_assumed"] is True
        assert "price" in r["info_missing"] and r["info_used"] == []
        assert r["quality"] == "PARTIAL" and r["bet"] == "NO BET"
    assert by[("L2", "TOTAL", "2.5")]["OVER"]["p"] > 0.5        # the documented example: 3.5 expected goals


def test_owner_example_with_all_info():
    g, rows = _run(SOCCER + ALL_INFO)
    assert {"price", "opening", "close", "bet time", "book", "lineups", "out", "weather", "venue", "referee", "rest",
            "notes"} <= set(g["info"])
    by = _pairs(rows)
    tot = by[("L2", "TOTAL", "2.5")]
    q_close = (1 / 1.75) / (1 / 1.75 + 1 / 2.10)
    assert abs(tot["OVER"]["p"] - q_close) < 1e-6              # p = de-margined close
    assert tot["OVER"]["market_source"] == "close" and tot["OVER"]["quality"] == "FULL"
    assert {"price", "opening", "close"} <= set(tot["OVER"]["info_used"])
    assert tot["OVER"]["info_missing"] == []
    for lab, fam, line in (("L1", "PERIOD", "0.5"), ("L3", "CORNERS", "10.5")):
        s = by[(lab, fam, line)]
        assert s["OVER"]["p"] == s["OVER"]["p_model"]          # no validated blend for these families
        assert s["OVER"]["market_p_assumed"] is False and s["OVER"]["quality"] == "PARTIAL"
        assert s["OVER"]["info_used"] == ["price"]
    for r in rows:
        assert not r["bet"].startswith("BET")
        assert "recorded, not used for p" in r["basis"] and "referee" in r["basis"]


def test_price_only_uses_the_validated_blend():
    _, rows = _run(SOCCER + "\nPrice: Over 2.5 @ 1.80; Under 2.5 @ 2.02")
    by = _pairs(rows)
    o = by[("L2", "TOTAL", "2.5")]["OVER"]
    b = json.loads((SOC / "market/params/market_params.json").read_text())["blend_ou25"]["all"]
    q = (1 / 1.80) / (1 / 1.80 + 1 / 2.02)
    lg = lambda p: math.log(p / (1 - p))  # noqa: E731
    want = 1 / (1 + math.exp(-(b["c"] + b["a"] * lg(q) + b["b"] * lg(o["p_model"]))))
    assert abs(o["p"] - want) < 1e-6
    assert abs(o["p"] - q) < abs(o["p_model"] - q)            # pulled to the market, not to the model
    assert o["quality"] == "FULL" and "bet time" in o["info_missing"] and "book" in o["info_missing"]
    assert by[("L1", "PERIOD", "0.5")]["OVER"]["market_p_assumed"] is True
    assert "price" in by[("L3", "CORNERS", "10.5")]["OVER"]["info_missing"]


def test_price_parsing_american_odds_and_unmatched():
    items = PB.parse_prices(["Over 2.5 @ -120; Under 2.5 @ +100; Corners o10.5 @ 1.9; First half under 0.5 @ 3.1"])
    assert [i["family"] for i in items] == [None, None, "CORNERS", "PERIOD"]
    assert abs(items[0]["odds"] - (1 + 100 / 120)) < 1e-9 and abs(items[1]["odds"] - 2.0) < 1e-9
    _, rows = _run(SOCCER + "\nPrice: Over 3.5 @ 2.5")
    assert all(r["market_p_assumed"] for r in rows)
    assert "prices not matched to a line" in rows[0]["basis"]


def test_integer_line_push():
    msg = SOCCER.replace("Over/Under 2.5 Goals", "Over/Under 3 Goals")
    _, rows = _run(msg + "\nPrice: Over 3 goals @ 2.10; Under 3 goals @ 1.75")
    by = _pairs(rows)
    o = by[("L2", "TOTAL", "3")]["OVER"]
    assert o["p_push"] > 0.05 and o["market_source"] == "price"


def test_bet_never_BET_without_a_passed_rule():
    assert PB.PASSED_RULES == ()
    # a price far above the de-margined close fires only the WATCH rule
    _, rows = _run(SOCCER + "\nPrice: Over 2.5 @ 2.60; Under 2.5 @ 1.50\nClose: Over 2.5 @ 1.90; Under 2.5 @ 1.90")
    o = next(r for r in rows if r["family"] == "TOTAL" and r["side"] == "OVER")
    assert o["bet"] == "WATCH: ou_resid_close" and o["ev_at_price"] > 0.04
    for r in rows:
        assert r["bet"] in ("NO BET",) or r["bet"].startswith("WATCH: ")


def test_sc3_watch_and_unknown_team_quality():
    msg = ("Upcoming Soccer/Football Game: Stranraer vs Clyde, Scottish League Two,\n"
           "Estimated Game Time Start: 2 January 2027, 2:00 AM AEDT (can be delayed so continue the process as normal)\n"
           "Combined Total Goals: Over/Under 2.5 Goals;\n")
    g, rows = _run(msg)
    pm = next(r for r in rows if r["side"] == "OVER")["p_model"]
    # a price 0.10 away from the model in the model's direction
    q = min(max(pm - 0.10, 0.05), 0.95)
    o_price, u_price = round(1 / q / 1.03, 3), round(1 / (1 - q) / 1.03, 3)
    _, rows = _run(msg + f"\nPrice: Over 2.5 @ {o_price}; Under 2.5 @ {u_price}")
    over = next(r for r in rows if r["side"] == "OVER")
    assert over["bet"] == "WATCH: sc3_forward_test"
    msg2 = msg.replace("Stranraer vs Clyde", "Zzqx Athletic vs Qqzy Rovers")
    _, rows = _run(msg2)
    assert all(r["quality"] == "MINIMAL" for r in rows)


def test_leakage_as_of_is_passed_to_the_base_model(monkeypatch):
    seen = []
    real = PB.BASE.predict

    def spy(game, contracts, as_of=None):
        seen.append(as_of)
        return real(game, contracts, as_of=None)
    monkeypatch.setattr(PB.BASE, "predict", spy)
    _run(SOCCER, as_of="2026-06-01")
    assert seen == ["2026-06-01"]
    prm = json.loads((SOC / "market/params/market_params.json").read_text())
    assert all(v["fit_to"] <= "2022-12-31" for k, v in prm.items() if isinstance(v, dict) and "fit_to" in v)
    frozen = json.loads((SOC / "market/results/market_frozen.json").read_text())
    assert frozen["_meta"]["dev_end"] == "2022-12-31"


def test_leakage_as_of_rebuild_matches_base():
    priv = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer/tables/games.parquet"
    if not priv.exists():
        pytest.skip("private games table not present")
    g = parse_message(SOCCER.strip())
    cs = contracts_for(g)
    # 2024-03-01 as in ../tests/test_predict.py (a rebuild at 2026-06-01 hits a base-model fault: 45 national teams
    # with empty names in the rebuilt state table)
    rows = PB.predict(g, cs, as_of="2024-03-01")
    base = PB.BASE.predict(g, cs, as_of="2024-03-01")
    now = PB.BASE.predict(g, cs)
    for r, b in zip(rows, base):
        assert r["p_model"] == b["p"]
    assert any(abs(b["p"] - n["p"]) > 1e-4 for b, n in zip(base, now))
