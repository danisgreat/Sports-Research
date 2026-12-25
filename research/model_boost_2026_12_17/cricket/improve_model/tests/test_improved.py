"""pytest research/model_boost_2026_12_17/cricket/improve_model/tests -q"""
import json
import os
import sys
from pathlib import Path

import pytest

IMP = Path(__file__).resolve().parents[1]
ROOT = IMP.parents[3]
sys.path.insert(0, str(IMP))
sys.path.insert(0, str(IMP.parent / "best"))
sys.path.insert(0, str(ROOT))

import predict_best as PB  # noqa: E402
import predict_improved as PI  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402
from ml.tests.test_req_v6_owner_formats import OWNER  # noqa: E402

PRIVATE = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
EXAMPLE = next(m for m in split_messages(OWNER) if parse_message(m)["sport"] == "Cricket")
FUTURE = EXAMPLE.replace("13 December 2026", "20 December 2026")
INFO = """
Venue: Sheikh Zayed Stadium, Abu Dhabi
Batting first: MI Emirates
Lineups: MI Emirates: Kyle Mayers, Muhammad Waseem, Nicholas Pooran, Kieron Pollard, Sherfane Rutherford, Romario Shepherd, Rashid Khan, Chris Jordan, Zahoor Khan, Gudakesh Motie, Fazalhaq Farooqi; Dubai Capitals: Phil Salt, Faf du Plessis, Rovman Powell, Tom Moores, Rehan Ahmed, Mark Adair, Hassan Khan, Karim Janat, Noor Ahmad, Luke Wood, Zuhaib Zubair
Out: Dubai Capitals: Sikandar Raza
Price: Emirates Over 176.5 @ 1.87; Emirates Under 176.5 @ 1.95; Over 54.5 @ -110; Under 54.5 @ -110
Opening: Over 176.5 @ 1.91 (posted 19 December 2026 10:00 AEDT)
Book: Pinnacle
Weather: 24C, wind 10 km/h
Umpire: Rod Tucker
"""
FIELDS = ("p", "p_push", "p_model", "market_p", "market_p_assumed", "info_used", "info_missing", "quality", "bet",
          "basis", "p_if_batting_first", "p_if_chasing", "p_pre_toss", "batting_order", "info_ignored")


def run(text, as_of=None, mod=PI):
    g = parse_message(text)
    return mod.predict(g, contracts_for(g), as_of=as_of)


def pairs(rows):
    by = {}
    for r in rows:
        by.setdefault(r["label"], {})[r["side"]] = r
    return by


def check(rows):
    assert len(rows) == 4
    for r in rows:
        for f in FIELDS:
            assert f in r, f
        assert 0 < r["p"] < 1 and 0 < r["p_model"] < 1 and 0 < r["market_p"] < 1
        assert r["quality"] in ("FULL", "PARTIAL", "MINIMAL")
        assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH: "), r["bet"]
        assert PI.VERSION in r["basis"]
    for label, pr in pairs(rows).items():
        o, u = pr["OVER"], pr["UNDER"]
        assert abs(o["p"] + u["p"] + o["p_push"] - 1) < 2e-3, label
        assert abs(o["p_if_chasing"] + u["p_if_chasing"] + o.get("p_push_if_chasing", 0) - 1) < 2e-3, label
        assert o["p_push"] == u["p_push"]


def test_same_fields_as_best():
    for extra in ("", INFO):
        a, b = run(FUTURE + extra), run(FUTURE + extra, mod=PB)
        assert [sorted(r) for r in a] == [sorted(r) for r in b]
        for ra, rb in zip(a, b):
            for k in ("info_used", "info_missing", "info_ignored", "quality", "market_p", "market_p_assumed",
                      "batting_order"):
                assert ra[k] == rb[k], k


def test_owner_example_no_info_and_all_info():
    rows = run(FUTURE)
    check(rows)
    for r in rows:
        assert r["quality"] == "MINIMAL" and r["batting_order"] == "unknown" and r["market_p_assumed"] is True
    rows = run(FUTURE + INFO)
    check(rows)
    for r in rows:
        assert r["quality"] == "FULL" and r["batting_order"] == "named side bats first"


def test_only_chosen_targets_move():
    """Early overs at T20 over 6 move (stage 2 chosen); the batting-first team total keeps predict_best's p."""
    choice = json.loads((IMP / "params" / "choice.json").read_text())["chosen"]
    for extra in ("", INFO):
        a, b = pairs(run(FUTURE + extra)), pairs(run(FUTURE + extra, mod=PB))
        assert abs(a["L1"]["OVER"]["p_if_batting_first"] - b["L1"]["OVER"]["p_if_batting_first"]) < 1e-9
        if choice["T20_p"] != "base":
            assert a["L2"]["OVER"]["p"] != b["L2"]["OVER"]["p"]
            assert "early-overs mean" in a["L2"]["OVER"]["basis"]
            assert abs(a["L2"]["OVER"]["p"] - b["L2"]["OVER"]["p"]) < 0.08      # a correction, not a new model


def test_batting_order_lines():
    by = pairs(run(FUTURE + "\nBatting first: Dubai Capitals\n"))
    for lab in ("L1", "L2"):
        o = by[lab]["OVER"]
        assert o["batting_order"] == "named side chases" and abs(o["p"] - o["p_if_chasing"]) < 2e-3


def test_integer_line_push():
    rows = run(FUTURE.replace("176.5", "176").replace("54.5", "54"))
    check(rows)
    by = pairs(rows)
    assert by["L1"]["OVER"]["p_push"] > 0 and by["L2"]["OVER"]["p_push"] > 0


def test_bet_never_bet_without_passed_rule():
    best = json.loads((IMP.parent / "best" / "params" / "best_params.json").read_text())
    assert best["passed_rules"] == []
    for extra in ("", INFO, "\nBatting first: Dubai Capitals\n", "\nPrice: Over 54.5 @ 1.50; Under 54.5 @ 2.60\n"):
        for r in run(FUTURE + extra):
            assert r["bet"] != "BET" and (r["bet"] == "NO BET" or r["bet"].startswith("WATCH: "))


def test_params_small():
    for f in (IMP / "params").glob("*.json"):
        assert f.stat().st_size < 5_000_000, f


@pytest.mark.skipif(not (PRIVATE / "innings.parquet").exists(), reason="private Cricsheet tables not present")
def test_leakage_as_of():
    """A replay as of 13 Dec 2026 uses the 2026 stage-2 model and residual states from innings before that day only:
    changing every result from 13 Dec on does not change the replayed state."""
    import numpy as np
    rows = run(EXAMPLE + INFO, as_of="2026-12-13")
    check(rows)
    for r in rows:
        assert "state rebuilt from innings before 2026-12-13" in r["basis"]
    import experiments as E
    t, oos, chosen, _, _ = E.load()
    y, ok, *_ = E.V.target_arrays(t, "T20_p")
    mu = oos["T20_p"][chosen["T20_p"]]
    have = ok & np.isfinite(mu)
    late = (t.date >= "2026-06-01").to_numpy()
    Z1, _ = E.resid_features(t, "T20_p", y, mu, have)
    Z2, _ = E.resid_features(t, "T20_p", np.where(late, y + 40, y), mu, have)
    upto = (t.date <= "2026-06-01").to_numpy()        # a game on the first changed day sees no change either
    assert np.allclose(Z1[upto], Z2[upto], equal_nan=True)
    assert not np.allclose(Z1[~upto], Z2[~upto], equal_nan=True)
    now = run(EXAMPLE + INFO)
    assert any(abs(a["p"] - b["p"]) > 1e-4 for a, b in zip(rows, now))
