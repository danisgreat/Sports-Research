"""The improved layer must get the schedule and form features it was fitted and tested with (../edge/predict_v2_tested.py).
Run: python3 -m pytest research/model_boost_2026_12_17/tennis/improve_model/tests"""
from __future__ import annotations

import hashlib
import sys
from datetime import date
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import predict_improved as PI  # noqa: E402
from test_improved import owner_tennis, run  # noqa: E402

FIELDS = ["g_prev", "tb_prev", "dec_prev", "g7", "n7", "n14", "lnrest", "layoff", "ret60", "unk_win", "unk_gs", "n_unk"]
# player, opponent, day, features in the stored test frame (edge/features_edge.parquet of 18 December 2026)
STORED = [("M|bouzige moerani", "M|gorzny sebastian", "2026-11-19", [24, 0, 1, 24, 1, 2, 0.693, 0, 0, 0.880, 0.283, 2]),
          ("M|gorzny sebastian", "M|bouzige moerani", "2026-11-19", [18, 0, 0, 89, 4, 5, 0.693, 0, 0, 1.363, -0.062, 5]),
          ("M|daniel milavsky", "M|abdullah shelbayh", "2026-11-14", [28, 0, 1, 66, 3, 5, 0.693, 0, 0, 2.798, 0.554, 7]),
          ("M|franco roncadelli", "M|alan magadan", "2026-11-13", [28, 1, 1, 40, 2, 4, 0.693, 0, 0, -0.643, 0.076, 4])]


@pytest.mark.parametrize("me, opp, day, want", STORED)
def test_features_equal_the_stored_test_frame(me, opp, day, want):
    f = PI.P2.schedule(me, opp, date.fromisoformat(day).toordinal())
    assert [f[c] for c in FIELDS] == pytest.approx(want, abs=1e-3)


def test_the_tested_file_is_unchanged_and_supplies_every_fitted_term():
    b = Path(PI.P2.__file__).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest() == "120b424fb74e45ee5f209e735df27000175dfd2b"  # the version in commit 39370b8e0
    assert set(PI.params()["scale"]) == set(FIELDS) | {"sv_dev", "rt_dev"}


def test_probabilities_equal_the_tested_commit():
    """The same request in a checkout of commit 39370b8e0, both on the snapshot of 1 December 2026."""
    rows = run(owner_tennis(), as_of="2026-12-10")[2]
    assert [r["p"] for r in rows] == pytest.approx([0.522223, 0.477777, 0.514035, 0.485965], abs=1e-6)
