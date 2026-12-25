"""pytest research/model_boost_2026_12_17/australian_rules/improve_model/tests -q   (committed files only; the leakage checks
use synthetic histories, so no private data is needed)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
IMP = os.path.dirname(HERE)
SPORT = os.path.dirname(IMP)
ROOT = os.path.abspath(os.path.join(SPORT, "../../.."))
sys.path[:0] = [IMP, os.path.join(SPORT, "best"), os.path.join(SPORT, "best", "tests"), os.path.join(SPORT, "tests"), SPORT, ROOT]
import predict_improved as PI  # noqa: E402
import predict_best as B  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402
from test_best import FULL_INFO, _owner_afl  # noqa: E402

FIELDS = {"p", "p_push", "p_model", "p_model_info", "market_p", "market_p_assumed", "info_used", "info_missing", "quality", "bet",
          "basis", "p_best"}


def _check(rows):
    assert rows
    by = {}
    for r in rows:
        assert FIELDS <= set(r), FIELDS - set(r)
        assert 0 < r["p"] < 1 and 0 <= r["p_push"] < 1 and 0 < r["p_model"] < 1 and 0 < r["p_model_info"] < 1
        assert r["quality"] in ("FULL", "PARTIAL", "MINIMAL")
        assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH: ")
        assert "BET" not in r["bet"].replace("NO BET", "")
        by.setdefault(r["label"], []).append(r)
    for label, rs in by.items():
        assert len(rs) == 2
        assert abs(rs[0]["p"] + rs[1]["p"] - (1 - rs[0]["p_push"])) < 1e-9, label


def test_owner_example_minimal_matches_best_where_unchanged():
    g = parse_message(_owner_afl())
    rows = PI.predict(g, contracts_for(g), draws=20_000)
    best = B.predict(g, contracts_for(g), draws=20_000)
    _check(rows)
    for r, b in zip(rows, best):
        assert r["info_missing"] == b["info_missing"] and r["quality"] == b["quality"] == "MINIMAL"
        assert r["market_p"] == b["market_p"] and r["bet"] == b["bet"]
        if r["family"] == "HANDICAP":
            assert r["p"] == b["p"]                                    # handicap: best's p (round 1 kept it)
        else:
            assert abs(r["p"] - 0.5) < 0.03                            # totals: small frozen residual around the market


def test_owner_example_with_all_info_lines():
    g = parse_message(_owner_afl().rstrip("\n") + "\n" + FULL_INFO)
    rows = PI.predict(g, contracts_for(g), draws=20_000)
    _check(rows)
    for r in rows:
        assert r["quality"] == "FULL" and r["info_missing"] == [] and r["market_p_assumed"] is False
    tot = {r["side"]: r for r in rows if r["family"] == "TOTAL"}
    assert tot["OVER"]["p_model_info"] < tot["OVER"]["p_model"]       # rain lowers the improved total
    hc = {r["side"]: r for r in rows if r["family"] == "HANDICAP"}
    assert hc["HOME"]["p_model_info"] < hc["HOME"]["p_model"]         # Nick Daicos out lowers Collingwood's margin
    assert abs(hc["HOME"]["market_p"] - (1 / 1.87) / (1 / 1.87 + 1 / 1.95)) < 1e-9


def test_integer_total_line_push_and_price_centre():
    msg = _owner_afl().replace("165.5", "166").rstrip("\n") + "\nPrice: Over 166 @ 1.80; Under 166 @ 2.00\n"
    g = parse_message(msg)
    rows = PI.predict(g, contracts_for(g), draws=20_000)
    _check(rows)
    tot = {r["side"]: r for r in rows if r["family"] == "TOTAL"}
    assert tot["OVER"]["p_push"] > 0
    assert tot["OVER"]["market_p"] > 0.52 and tot["OVER"]["market_p_assumed"] is False   # the over is the favourite
    assert abs(tot["OVER"]["p"] - tot["OVER"]["p_best"]) < 0.03


def test_params_small_and_no_verified_edge():
    p = json.load(open(os.path.join(IMP, "params", "improve_params.json")))
    assert p["verified_edge"] is False
    for f in os.listdir(os.path.join(IMP, "params")):
        assert os.path.getsize(os.path.join(IMP, "params", f)) < 5_000_000


def _aflw_hist():
    import test_predict as TP
    h = TP._synthetic()
    w = h.copy()
    w["comp"] = "AFLW"
    for c in ("hg", "hb", "ag", "ab"):
        w[c] = (w[c] // 3).astype(int)
    w["hs"] = 6 * w.hg + w.hb
    w["as_"] = 6 * w.ag + w.ab
    import pandas as pd
    return pd.concat([h, w], ignore_index=True)


def test_leakage_as_of_afl_and_aflw():
    hist = _aflw_hist()
    as_of = "2023-06-01"
    for comp, txt in (("AFL", _owner_afl().replace("20 March 2027", "10 June 2023")),
                      ("AFLW", _owner_afl().replace("20 March 2027", "10 June 2023").replace(", AFL,", ", AFLW,").replace("165.5", "60.5"))):
        g = parse_message(txt)
        c = contracts_for(g)
        base = PI.predict(g, c, as_of=as_of, history=hist, draws=20_000)
        later = hist.copy()
        m = later.date >= as_of
        later.loc[m, ["hg", "hb", "hs"]] = [[30, 0, 180]] * int(m.sum())
        same = PI.predict(g, c, as_of=as_of, history=later, draws=20_000)
        assert [r["p"] for r in base] == [r["p"] for r in same], comp
        assert [r["p_model"] for r in base] == [r["p_model"] for r in same], comp
        earlier = hist.copy()
        e = (earlier.date < as_of) & (earlier.date >= "2023-05-01") & earlier.home.isin(["Collingwood", "Carlton"]) & (earlier.comp == comp)
        earlier.loc[e, ["hg", "hb", "hs"]] = [[30, 0, 180]] * int(e.sum())
        diff = PI.predict(g, c, as_of=as_of, history=earlier, draws=20_000)
        assert [r["p_model"] for r in base] != [r["p_model"] for r in diff], comp
        if comp == "AFL":
            assert "player values are as of 15 Dec 2026" in base[0]["basis"]   # no player values before their date
        else:
            assert "AFLW-tuned rating re-run on games before 2023-06-01" in base[0]["basis"]
