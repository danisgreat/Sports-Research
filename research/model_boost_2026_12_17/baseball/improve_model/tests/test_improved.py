"""Tests for predict_improved (baseball). Run:
    python3 -m pytest research/model_boost_2026_12_17/baseball/improve_model/tests -q"""

import gzip
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
IMP = HERE.parent
ROOT = IMP.parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(IMP))

from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402
from ml.tests.test_req_v6_owner_formats import OWNER  # noqa: E402
import predict_improved as PI  # noqa: E402

PB = PI.PB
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
KEYS = {"p", "p_push", "p_model", "market_p", "market_p_assumed", "info_used", "info_missing", "quality", "bet", "basis"}


def owner_msg():
    return next(m for m in split_messages(OWNER) if m.startswith("Upcoming Baseball"))


def run(msg, as_of=None):
    g = parse_message(msg)
    c = contracts_for(g)
    return g, PI.predict(g, c, as_of=as_of), PB.predict(g, c, as_of=as_of)


def check_pairs(rows):
    by = {}
    for r in rows:
        assert KEYS <= set(r)
        assert 0 < r["p"] < 1 and 0 <= r["p_push"] < 1
        assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH:")
        assert not r["bet"].startswith("BET")
        by.setdefault((r["family"], r["label"]), []).append(r)
    for (fam, _), pair in by.items():
        assert len(pair) == 2
        assert abs(pair[0]["p"] + pair[1]["p"] - (1 - pair[0]["p_push"])) < 1e-9


def test_owner_example_plain():
    g, rows, best = run(owner_msg())
    assert [(r["family"], r["side"]) for r in rows] == [(r["family"], r["side"]) for r in best]
    check_pairs(rows)
    for r, b in zip(rows, best):
        assert r["quality"] == b["quality"] == "MINIMAL"
        assert r["info_missing"] == b["info_missing"] and r["bet"] == b["bet"] == "NO BET"
        if r["family"] == "TOTAL":  # totals cells: predict_best kept by the development rule
            assert r["p"] == pytest.approx(b["p"], abs=1e-12)
        else:  # no-price moneyline: improved score model
            assert r["p"] != pytest.approx(b["p"], abs=1e-6)
            assert "improved score model" in r["basis"]


def test_owner_example_with_all_info():
    g, rows, best = run(owner_msg() + INFO)
    check_pairs(rows)
    for r, b in zip(rows, best):
        assert r["quality"] == "FULL" and r["info_missing"] == []
        assert r["bet"] == b["bet"]
        assert r["market_p"] == b["market_p"]
        if r["family"] == "WINNER" and r["price_time"] == "open":
            # bet time 14.5 h before first pitch: an opening-time price -> the refitted blend
            assert "blend refitted" in r["basis"]
        else:  # totals = predict_best; a closing moneyline price = the market price
            assert r["p"] == pytest.approx(b["p"], abs=1e-12)


def test_opening_moneyline_uses_refitted_blend():
    msg = owner_msg() + ("\nStarting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet\n"
                         "Opening: Yankees @ 1.80; Red Sox @ 2.05 (posted 4 April 2027 10:00 AEDT)\n"
                         "Bet time: 4 April 2027 10:30 AEDT\n")
    _, rows, best = run(msg)
    check_pairs(rows)
    win = [r for r in rows if r["family"] == "WINNER"]
    assert all(r["price_time"] == "open" and "blend refitted" in r["basis"] for r in win)
    # the market dominates: p stays close to the no-vig opening price
    assert all(abs(r["p"] - r["market_p"]) < 0.06 for r in win)


def test_run_line_without_price_uses_improved_model():
    msg = owner_msg() + "\nStarting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet\n"
    g = parse_message(msg)
    c = [{"family": "HANDICAP", "side": "HOME", "line": -1.5, "label": "RL"},
         {"family": "HANDICAP", "side": "AWAY", "line": 1.5, "label": "RL"}]
    rows = PI.predict(g, c)
    check_pairs(rows)
    assert all("improved score model" in r["basis"] for r in rows)


def test_missing_info_flags_match_best():
    for extra in ("\nStarting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet\n"
                  "Price: Over 8.5 @ 1.91; Under 8.5 @ 1.91\n",
                  "\nStarting pitchers: Yankees = Nobody Known; Red Sox = Also Unknown\n"):
        _, rows, best = run(owner_msg() + extra)
        for r, b in zip(rows, best):
            assert r["quality"] == b["quality"] and r["info_missing"] == b["info_missing"]


def test_unrated_namesake_is_not_used():
    # 'Clay Holmes' had no recent start: predict.py's surname fallback would use another Holmes; the improved model
    # takes the rotation average instead
    cs = PI.P1.load_state("2024-12-31")["comps"]["MLB"]
    assert PI.strict_pitcher(cs, "Clay Holmes") is None
    assert PI.strict_pitcher(cs, "Framber Valdez") is not None


def test_leakage_as_of_uses_earlier_snapshots_only():
    msg = owner_msg() + "\nStarting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet\n"
    _, rows, _ = run(msg, as_of="2025-06-01")
    _, rows_now, _ = run(msg)
    assert "state 2024-12-31" in rows[0]["basis"] and "state 2026-12-15" in rows_now[0]["basis"]
    assert rows[0]["p"] != rows_now[0]["p"]
    for tag in PI.GLM["fits"]:
        assert int(tag) <= 2027  # fit for season Y uses seasons up to Y-1
    for p in (IMP / "params").glob("imp_state_*.json.gz"):
        with gzip.open(p, "rt", encoding="utf8") as fp:
            S = json.load(fp)
        tag = S["through"]
        assert p.name == f"imp_state_{tag}.json.gz"
        cut = (int(tag[:4]) * 10000 + int(tag[5:7]) * 100 + int(tag[8:10])) - 20000000
        assert all(v[6] < (PI.date.fromisoformat(tag).toordinal() - PI.DAY0) for v in S["pitchers"].values())
        assert max(int(s) for s in S["league_sp"]) <= int(tag[:4]) and cut > 0
    with pytest.raises(ValueError):
        run(owner_msg(), as_of="2022-01-01")


def test_bet_field_is_best_frozen_rule_never_bet():
    for po in (1.50, 1.95, 2.40, 2.80):
        pu = round(1 / (1.045 - 1 / po), 3) if 1.045 - 1 / po > 0.05 else 5.0
        msg = (owner_msg() + "\nStarting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet\n"
               f"Opening: Over 8.5 @ {po}; Under 8.5 @ {pu} (posted 4 April 2027 10:00 AEDT)\n"
               "Bet time: 4 April 2027 11:00 AEDT\n")
        _, rows, best = run(msg)
        check_pairs(rows)
        assert [r["bet"] for r in rows] == [b["bet"] for b in best]
        assert not any(r["bet"].startswith("BET") for r in rows)


def test_non_mlb_is_best_unchanged():
    msg = owner_msg().replace("NY Yankees vs Boston Red Sox, MLB", "Doosan Bears vs LG Twins, KBO").replace(
        "Yankees ML", "Doosan Bears ML").replace("Red Sox ML", "LG Twins ML")
    _, rows, best = run(msg + "\nPrice: Doosan Bears @ 1.80; LG Twins @ 2.05; Over 8.5 @ 1.91; Under 8.5 @ 1.91\n")
    check_pairs(rows)
    for r, b in zip(rows, best):
        assert r["p"] == b["p"] and r["bet"] == "NO BET"


def test_weather_moves_the_score_model():
    msg = owner_msg() + "\nStarting pitchers: Yankees = Gerrit Cole; Red Sox = Garrett Crochet\n"
    g1 = PB._prepare(parse_message(msg + "Weather: 32C, wind 20 mph out to centre\n"), None)[0]
    g2 = PB._prepare(parse_message(msg + "Weather: 5C, wind 20 mph in from centre\n"), None)[0]
    h1, a1, *_ = PI.factors(g1)
    h2, a2, *_ = PI.factors(g2)
    assert h1 > h2 and a1 > a2
