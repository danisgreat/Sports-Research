"""Tests for predict_best (baseball). Run: python3 -m pytest research/model_boost_2026_12_17/baseball/best/tests -q"""

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
BEST = HERE.parent
ROOT = BEST.parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(BEST))

from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402
from ml.tests.test_req_v6_owner_formats import OWNER  # noqa: E402
import predict_best as B  # noqa: E402

INFO = """
Price: Yankees @ 1.80; Red Sox @ 2.05; Over 8.5 @ 1.91; Under 8.5 @ 1.91
Opening: Over 8.5 @ 1.95; Under 8.5 @ 1.87 (posted 4 April 2027 10:00 AEDT)
Close: Over 9.0 @ 1.87; Under 9.0 @ 1.95
Bet time: 4 April 2027 18:30 AEDT
Book: Pinnacle
Starting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet
Lineups: Yankees: Volpe, Judge, Bellinger, Rice, Chisholm, Wells, Grisham, Goldschmidt, Cabrera; Red Sox: Duran, Devers
Weather: 12C, wind 15 km/h out to centre
Venue: Yankee Stadium
Umpire: Pat Hoberg
Rest: Yankees 1; Red Sox 0
Out: Yankees: Giancarlo Stanton; Red Sox: none
"""


def owner_msg():
    return next(m for m in split_messages(OWNER) if m.startswith("Upcoming Baseball"))


def run(msg, as_of=None):
    g = parse_message(msg)
    return g, B.predict(g, contracts_for(g), as_of=as_of)


def check_pairs(rows):
    by = {}
    for r in rows:
        assert 0 < r["p"] < 1 and 0 <= r["p_push"] < 1
        assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH:")
        assert not r["bet"].startswith("BET")
        by.setdefault((r["family"], r["label"]), []).append(r)
    for (fam, _), pair in by.items():
        assert len(pair) == 2
        assert abs(pair[0]["p"] + pair[1]["p"] - (1 - pair[0]["p_push"])) < 1e-9
        assert abs(pair[0]["market_p"] + pair[1]["market_p"] - 1) < 1e-9


def test_owner_example_plain():
    g, rows = run(owner_msg())
    assert [(r["family"], r["side"]) for r in rows] == [("WINNER", "HOME"), ("WINNER", "AWAY"), ("TOTAL", "OVER"),
                                                         ("TOTAL", "UNDER")]
    check_pairs(rows)
    for r in rows:
        assert r["market_p_assumed"] is True and r["market_p"] == 0.5
        assert r["quality"] == "MINIMAL"
        assert "starting pitchers" in r["info_missing"] and "price" in r["info_missing"]
        assert r["bet"] == "NO BET"
    win = [r for r in rows if r["family"] == "WINNER"]
    assert all(abs(r["p"] - r["p_model"]) < 1e-12 for r in win)  # no price: the score model itself


def test_owner_example_with_all_info():
    g, rows = run(owner_msg() + INFO)
    assert set(g["info"]) >= {"price", "opening", "close", "starting pitchers", "weather", "umpire"}
    check_pairs(rows)
    for r in rows:
        assert r["quality"] == "FULL"
        assert r["info_missing"] == []
        assert not r["market_p_assumed"]
        assert {"starting pitchers", "weather"} <= set(r["info_used"])
        assert any(u.startswith("umpire") for u in r["info_used"])
        assert "home_starter=Gerrit Cole" in r["basis"] and "away_starter=Garrett Crochet" in r["basis"]
    tot = [r for r in rows if r["family"] == "TOTAL"]
    assert all(r["market_source"] == "close" for r in tot)  # the latest price anchors p
    win = [r for r in rows if r["family"] == "WINNER"]
    assert all(r["market_source"] == "price" for r in win)


def test_info_changes_p_only_through_validated_inputs():
    _, plain = run(owner_msg() + "\nStarting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet\n")
    _, extra = run(owner_msg() + "\nStarting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet\n"
                   "Lineups: Yankees: Judge\nOut: Yankees: Giancarlo Stanton\nRest: Yankees 3\nBook: Pinnacle\n"
                   "Notes: anything\n")
    for a, b in zip(plain, extra):
        assert a["p"] == pytest.approx(b["p"], abs=1e-12)  # unvalidated keys are recorded, never used
    _, warm = run(owner_msg() + "\nWeather: 32C, wind 20 mph out to centre\n")
    _, cold = run(owner_msg() + "\nWeather: 5C, wind 20 mph in from centre\n")
    over = lambda rows: next(r for r in rows if r["side"] == "OVER")["p_model"]
    assert over(warm) > over(cold)


def test_missing_info_flags():
    _, rows = run(owner_msg() + "\nStarting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet\n"
                  "Price: Over 8.5 @ 1.91; Under 8.5 @ 1.91\n")
    for r in rows:
        assert r["quality"] == "PARTIAL"
        assert "weather" in r["info_missing"] and "umpire" not in r["info_missing"]
        assert "starting pitchers" not in r["info_missing"]
    _, rows = run(owner_msg() + "\nStarting pitchers: Yankees = Nobody Known; Red Sox = Also Unknown\n")
    assert all("starting pitchers" in r["info_missing"] for r in rows)
    assert any("starting pitchers" in u for u in rows[0]["info_unresolved"])
    _, rows = run(owner_msg() + "\nUmpire: Not An Umpire\n")
    assert any("umpire" in u for u in rows[0]["info_unresolved"])


def test_leakage_as_of_uses_earlier_snapshots_only():
    msg = owner_msg() + "\nUmpire: Pat Hoberg\n"
    _, rows = run(msg, as_of="2025-06-01")
    _, rows_now = run(msg)
    assert "state 2026-12-15" in rows_now[0]["basis"] and rows_now[0]["p"] != rows[0]["p"]
    assert "state 2024-12-31" in rows[0]["basis"]
    U = json.loads((BEST / "params/umpires.json").read_text())
    e24 = U["effects"]["2024-12-31"]["hobep901"]
    assert f"umpire Pat Hoberg {e24:+.2f}" in rows[0]["basis"]
    assert all(t > "2023" for t in U["effects"])
    with pytest.raises(ValueError):
        run(owner_msg(), as_of="2022-01-01")
    # every committed snapshot is dated before the as_of it serves
    eff, _ = B.umpire_effect("Pat Hoberg", "2024-01-01")
    assert eff == U["effects"]["2023-12-31"]["hobep901"]


def test_bet_field_never_bet_and_f3_is_watch_only():
    seen = set()
    for po in (1.50, 1.80, 1.95, 2.10, 2.40, 2.80):
        pu = round(1 / (1.045 - 1 / po), 3) if 1.045 - 1 / po > 0.05 else 5.0
        msg = (owner_msg() + "\nStarting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet\n"
               f"Opening: Over 8.5 @ {po}; Under 8.5 @ {pu} (posted 4 April 2027 10:00 AEDT)\n"
               "Bet time: 4 April 2027 11:00 AEDT\n")
        _, rows = run(msg)
        check_pairs(rows)
        for r in rows:
            seen.add(r["bet"].split(":")[0])
            if r["bet"].startswith("WATCH"):
                assert r["family"] == "TOTAL" and r["f3_ev"] >= 0.02
    assert "WATCH" in seen and "NO BET" in seen and "BET" not in seen
    # the opening price is gone by the bet time: F3 does not apply
    msg = (owner_msg() + "\nStarting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet\n"
           "Opening: Over 8.5 @ 2.80; Under 8.5 @ 1.40 (posted 2 April 2027 10:00 AEDT)\n"
           "Bet time: 4 April 2027 18:00 AEDT\n")
    _, rows = run(msg)
    assert all(r["bet"] == "NO BET" for r in rows)
    # no starters: F3 is not reported
    msg = owner_msg() + "\nOpening: Over 8.5 @ 2.80; Under 8.5 @ 1.40\n"
    _, rows = run(msg)
    assert all(r["bet"] == "NO BET" for r in rows)


def test_umpire_does_not_change_p():
    _, a = run(owner_msg())
    _, b = run(owner_msg() + "\nUmpire: Pat Hoberg\n")
    for x, y in zip(a, b):
        assert x["p"] == pytest.approx(y["p"], abs=1e-12)


def test_roof_closed_is_indoor():
    _, a = run(owner_msg() + "\nWeather: 2C, wind 30 mph out to centre, roof closed\n")
    _, b = run(owner_msg() + "\nWeather: 72F, wind 0 mph\n")
    for x, y in zip(a, b):
        assert x["p"] == pytest.approx(y["p"], abs=1e-12)


def test_no_price_total_is_recalibrated_toward_the_line():
    _, rows = run(owner_msg())
    o = next(r for r in rows if r["side"] == "OVER")
    assert abs(o["p"] - 0.5) < abs(o["p_model"] - 0.5)


def test_non_mlb_is_model_only():
    msg = owner_msg().replace("NY Yankees vs Boston Red Sox, MLB", "Doosan Bears vs LG Twins, KBO").replace(
        "Yankees ML", "Doosan Bears ML").replace("Red Sox ML", "LG Twins ML")
    _, rows = run(msg + "\nPrice: Doosan Bears @ 1.80; LG Twins @ 2.05; Over 8.5 @ 1.91; Under 8.5 @ 1.91\n")
    check_pairs(rows)
    for r in rows:
        assert not r["market_p_assumed"]
        assert abs(r["p"] - r["p_model"]) < 1e-12
        assert r["bet"] == "NO BET"


def test_weather_parser():
    w = B.parse_weather("12C, wind 15 km/h out to centre")
    assert w["temp_f"] == pytest.approx(53.6) and w["wind_out_mph"] == pytest.approx(15 / 1.609) and w["wind_in_mph"] == 0
    w = B.parse_weather("75F, wind 10 mph in from left")
    assert w["temp_f"] == 75 and w["wind_in_mph"] == pytest.approx(7.0)
    assert B.parse_weather("roof closed")["roof_closed"] is True
    assert B.parse_weather("68F, wind 8 mph left to right")["wind_out_mph"] == 0
