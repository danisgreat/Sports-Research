"""pytest research/model_boost_2026_12_17/australian_rules/best/tests -q   (committed files only; the leakage check uses
a synthetic history, so no private data is needed)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BEST = os.path.dirname(HERE)
SPORT = os.path.dirname(BEST)
ROOT = os.path.abspath(os.path.join(SPORT, "../../.."))
sys.path[:0] = [BEST, os.path.join(SPORT, "tests"), SPORT, ROOT]
import predict_best as B  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402
from ml.tests.test_req_v6_owner_formats import OWNER  # noqa: E402

FULL_INFO = """Price: Collingwood -12.5 @ 1.87; Carlton +12.5 @ 1.95; Over 165.5 @ 1.90; Under 165.5 @ 1.90
Opening: Collingwood -10.5 @ 1.91 (posted 16 March 2027 10:00 AEDT)
Bet time: 20 March 2027 18:30 AEDT
Book: Sportsbet
Venue: MCG
Weather: 14C, wind 25 km/h, rain 4 mm
Out: Collingwood: Nick Daicos; Carlton: none
Lineups: Carlton: Patrick Cripps, Charlie Curnow
Rest: Collingwood 7; Carlton 6
Umpire: Simon Meredith
Notes: test
"""


def _owner_afl() -> str:
    msgs = [m for m in split_messages(OWNER) if "Australian Rules" in m]
    assert len(msgs) == 1
    return msgs[0]


def _check(rows):
    assert rows
    by = {}
    for r in rows:
        assert 0 < r["p"] < 1, r
        assert 0 <= r["p_push"] < 1
        assert 0 < r["p_model"] < 1
        assert r["basis"] and r["quality"] in ("FULL", "PARTIAL", "MINIMAL")
        assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH: "), r["bet"]
        assert "BET" not in r["bet"].replace("NO BET", "")             # no passed rule exists: never "BET"
        assert isinstance(r["info_used"], list) and isinstance(r["info_missing"], list)
        by.setdefault(r["label"], []).append(r)
    for label, rs in by.items():
        assert len(rs) == 2
        assert abs(rs[0]["p"] + rs[1]["p"] - (1 - rs[0]["p_push"])) < 1e-9, label
        if rs[0]["market_p"] is not None:
            assert abs(rs[0]["market_p"] + rs[1]["market_p"] - 1) < 1e-9


def test_owner_example_minimal():
    g = parse_message(_owner_afl())
    rows = B.predict(g, contracts_for(g), draws=40_000)
    _check(rows)
    for r in rows:
        assert r["market_p_assumed"] is True and r["market_p"] == 0.5
        assert r["quality"] == "MINIMAL" and r["bet"] == "NO BET"
        assert {"price", "bet time"} <= set(r["info_missing"])
        assert r["info_used"] == []
    tot = [r for r in rows if r["family"] == "TOTAL"]
    assert all(abs(r["p"] - 0.5) < 1e-9 for r in tot)               # totals: the market alone (no residual)


def test_owner_example_with_all_info_lines():
    g = parse_message(_owner_afl().rstrip("\n") + "\n" + FULL_INFO)
    assert {"price", "opening", "bet time", "venue", "weather", "out", "lineups", "rest", "umpire", "book"} <= set(g["info"])
    rows = B.predict(g, contracts_for(g), draws=40_000)
    _check(rows)
    for r in rows:
        assert r["quality"] == "FULL" and r["info_missing"] == []
        assert r["market_p_assumed"] is False
        assert {"price", "venue", "weather", "out", "bet time"} <= set(r["info_used"])
    hc = {r["side"]: r for r in rows if r["family"] == "HANDICAP"}
    assert abs(hc["HOME"]["market_p"] - (1 / 1.87) / (1 / 1.87 + 1 / 1.95)) < 1e-9
    tot = {r["side"]: r for r in rows if r["family"] == "TOTAL"}
    assert tot["OVER"]["p_model_info"] < tot["OVER"]["p_model"]       # 4 mm of rain lowers the score model's total
    assert abs(tot["OVER"]["p"] - 0.5) < 1e-9                         # ... but never p (the market already prices it)


def test_inputs_that_do_not_validate_never_change_p():
    base = parse_message(_owner_afl().rstrip("\n") + "\nPrice: Collingwood -12.5 @ 1.91; Carlton +12.5 @ 1.91\n")
    extra = parse_message(_owner_afl().rstrip("\n") + "\nPrice: Collingwood -12.5 @ 1.91; Carlton +12.5 @ 1.91\n"
                          "Weather: heavy rain\nOut: Collingwood: Nick Daicos\nRest: Collingwood 5; Carlton 9\nUmpire: X Y\n")
    p0 = [r["p"] for r in B.predict(base, contracts_for(base), draws=20_000)]
    p1 = [r["p"] for r in B.predict(extra, contracts_for(extra), draws=20_000)]
    assert p0 == p1


def test_close_beats_price_and_missing_flags():
    g = parse_message(_owner_afl().rstrip("\n") + "\nPrice: Over 165.5 @ 1.91; Under 165.5 @ 1.91\nClose: Over 170.5 @ 1.91; Under 170.5 @ 1.91\n")
    rows = B.predict(g, contracts_for(g), draws=20_000)
    _check(rows)
    over = [r for r in rows if r["family"] == "TOTAL" and r["side"] == "OVER"][0]
    assert over["p"] > 0.55 and "close" in over["basis"]             # the close (170.5) moves the market centre up
    hc = [r for r in rows if r["family"] == "HANDICAP"][0]
    assert hc["market_p_assumed"] is True                            # no handicap price given
    assert "venue" in hc["info_missing"] and "bet time" in hc["info_missing"]


def test_aflw_watch_and_winner_and_american_odds():
    msg = ("Upcoming Australian Rules Game: North Melbourne vs Melbourne, AFLW,\n"
           "Estimated Game Time Start: 1 September 2027, 7:15 PM AEST (can be delayed so continue the process as normal)\n\n"
           "North Melbourne -8.5\nMelbourne +8.5\nCombined Total: Over/Under 70.5 Points\n"
           "Price: North Melbourne -8.5 @ -110; Melbourne +8.5 @ -110\n")
    g = parse_message(msg)
    rows = B.predict(g, contracts_for(g), draws=20_000)
    _check(rows)
    hc = {r["side"]: r for r in rows if r["family"] == "HANDICAP"}
    assert hc["HOME"]["bet"].startswith("WATCH: AFLW home handicap") and hc["AWAY"]["bet"] == "NO BET"
    assert abs(hc["HOME"]["market_p"] - 0.5) < 1e-9 and hc["HOME"]["market_p_assumed"] is False
    assert "no residual" in hc["HOME"]["basis"]                       # AFLW handicap: the market alone


def test_params_small_and_no_verified_edge():
    p = json.load(open(B.BEST_PARAMS))
    assert p["verified_edge"] is False
    assert p["deploy"]["AFLW|HANDICAP"] == "market" and p["deploy"]["AFL|TOTAL"] == "market"
    for f in os.listdir(os.path.join(BEST, "params")):
        assert os.path.getsize(os.path.join(BEST, "params", f)) < 5_000_000


def test_leakage_as_of_uses_only_earlier_rows():
    import test_predict as TP
    hist = TP._synthetic()
    g = parse_message(_owner_afl().replace("20 March 2027", "10 June 2023"))
    c = contracts_for(g)
    as_of = "2023-06-01"
    base = B.predict(g, c, as_of=as_of, history=hist, draws=20_000)
    later = hist.copy()
    m = later.date >= as_of
    assert m.any()
    later.loc[m, ["hg", "hb", "hs"]] = [[30, 0, 180]] * int(m.sum())     # rewrite every game on/after as_of
    same = B.predict(g, c, as_of=as_of, history=later, draws=20_000)
    assert [r["p"] for r in base] == [r["p"] for r in same]
    assert [r["p_model"] for r in base] == [r["p_model"] for r in same]
    earlier = hist.copy()
    e = (earlier.date < as_of) & (earlier.date >= "2023-05-01") & earlier.home.isin(["Collingwood", "Carlton"])
    earlier.loc[e, ["hg", "hb", "hs"]] = [[30, 0, 180]] * int(e.sum())
    diff = B.predict(g, c, as_of=as_of, history=earlier, draws=20_000)
    assert [r["p_model"] for r in base] != [r["p_model"] for r in diff]   # earlier games do count
