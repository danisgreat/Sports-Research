from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from ml.sport_models import requests
from ml.sport_models.__main__ import pair_rows
from ml.sport_models.refresh import log
from ml.sport_models.refresh.fit import NAMES, Paths, fit
from ml.sport_models.refresh.intake import normalize, sets
from ml.sport_models.refresh.outcomes import table
from ml.sport_models.refresh.verify import NOW, examples, synthetic


def pool():
    # Two non-independent endpoints. Include games landing on a whole line.
    a = np.tile(
        [
            [0, 180, 4, 180, 1],
            [0, 180, -2, 170, 0],
            [0, 180, 2, 188, 1],
            [0, 180, -4, 182, 0],
        ],
        (25, 1),
    )
    p = Paths("basketball", a, np.zeros(100), 10)
    w, parts = p.weights(np.array([0, 180]), np.eye(len(NAMES))[1])
    return p, w, parts


def test_joint_mass_and_reproducibility():
    p, w, parts = pool()
    args = (p, w, parts, pair_rows("basketball", -1.5, 181.5), ["A", "B"])
    res = table(*args)
    assert res == table(*args)
    from ml.sport_models.refresh.compare import align

    assert len(align(res, {"original": res})) == 4
    with pytest.raises(ValueError):
        align(res, {"original": {"pairs": []}})
    assert len(res["sides"]) == 4
    assert np.allclose([r["probability"] for r in res["pairs"][0]["cells"]], [0.25] * 4)
    a = table(p, w, parts, pair_rows("basketball", -1.5, 185.5), ["A", "B"])
    assert np.allclose(
        [r["probability"] for r in a["pairs"][0]["cells"]], [0.25, 0.25, 0, 0.5]
    )
    assert a["sides"][0]["win"] * a["sides"][2]["win"] == pytest.approx(0.125)


def test_push_and_duplicated_market():
    p, w, parts = pool()
    r = table(p, w, parts, pair_rows("basketball", -2, 180), ["A", "B"])
    assert r["pairs"][0]["any_push"] == pytest.approx(0.5)
    assert sum(c["probability"] for c in r["pairs"][0]["cells"]) == pytest.approx(0.5)
    with pytest.raises(ValueError):
        table(p, w, parts, pair_rows("basketball", -2, 180)[:3], ["A", "B"])
    with pytest.raises(ValueError):
        table(p, w * 2, parts, [], ["A", "B"])


def test_availability_guards():
    with pytest.raises(ValueError):
        Paths("soccer", np.ones((100, 5)), np.ones(100), 0)
    with pytest.raises(ValueError):
        fit("soccer", np.ones((100, 4)), np.ones((100, 2)), np.ones(100), 0)
    p, _w, _parts = pool()
    with pytest.raises(ValueError):
        p.weights([0, 180], np.zeros(len(NAMES)))


def test_tennis_labels():
    assert sets("7-6(5) 0-6 6-4", 3) == (13, 16, 2, 1, 1, 1)
    for invalid in [
        "7-6 1-0 RET",
        "7-6(4) 6-6",
        "6-7 6-7",
        "6-1 6-1 1-6",
        "W/O",
        "6-1 [10-8]",
    ]:
        assert sets(invalid, 3) is None


def test_alias_safety():
    d = pd.DataFrame(
        {
            "group": ["Soccer/Premier League"] * 2,
            "day": [1, 2],
            "a": ["Manchester United", "Manchester United FC"],
            "b": ["Arsenal", "Arsenal FC"],
        }
    )
    assert normalize(d).a.nunique() == 1
    with pytest.raises(ValueError):
        normalize(d.assign(day=1))


@pytest.fixture(scope="module")
def cases():
    msg = examples()
    return list(
        zip(requests.research_plan(msg, NOW)["events"], synthetic(msg), strict=True)
    )


@pytest.mark.parametrize("i", range(10))
def test_templates(cases, i):
    item, ctx = cases[i]
    assert log.check(item, ctx, NOW, True) > NOW
    _s, _g, a, _b, rows, _neutral = log.identity(item, ctx)
    assert len(rows) == (6 if i == 1 else 4)
    if i == 2:
        assert [r["period"] for r in rows] == ["TWENTY", "TWENTY", "SIX", "SIX"]
    if i == 4:
        assert [r["display_line"] for r in rows[:2]] == [-0.5, -0.5]
    if i == 7:
        assert (
            a == "Vanderbilt Commodores"
            and rows[0]["side"] == "HOME"
            and float(rows[0]["line"]) == 14.5
        )


def test_delayed_requires_fresh_start(cases):
    import copy

    item, source = cases[0]
    ctx = copy.deepcopy(source)
    now = datetime.fromisoformat(item["game"]["scheduled_start"]) + timedelta(minutes=5)
    for ev in ctx["evidence"].values():
        ev["observed"] = now.isoformat()
    with pytest.raises(ValueError):
        log.check(item, ctx, now, True)
    later = now + timedelta(minutes=20)
    ctx["delayed_until"] = later.isoformat()
    ctx["source_start"] = later.isoformat()
    ctx["evidence"]["fixture"]["value"] = log.fixture(item, ctx)
    assert log.check(item, ctx, now, True) == later
    for status in ["STARTED", "FINISHED", "UNKNOWN"]:
        ctx["evidence"]["not_started"]["value"] = status
        with pytest.raises(ValueError):
            log.check(item, ctx, now, True)
    ctx["evidence"]["not_started"]["value"] = "NOT_STARTED"
    with pytest.raises(ValueError):
        log.check(item, ctx, now + timedelta(minutes=16), True)


def test_competition_day_must_match_instant(cases):
    from copy import deepcopy
    from datetime import timezone

    item, source = cases[7]
    ctx = deepcopy(source)
    local = datetime.fromisoformat(item["game"]["scheduled_start"]).astimezone(
        timezone(timedelta(hours=-10))
    )
    ctx["source_start"] = local.isoformat()
    ctx["evidence"]["fixture"]["value"] = log.fixture(item, ctx)
    assert log.check(item, ctx, NOW, True).date() == local.date()
    ctx["source_start"] = (local + timedelta(minutes=1)).isoformat()
    ctx["evidence"]["fixture"]["value"] = log.fixture(item, ctx)
    with pytest.raises(ValueError):
        log.check(item, ctx, NOW, True)


def test_holds_and_cross_event(cases):
    import copy

    item, source = cases[2]
    ctx = copy.deepcopy(source)
    with pytest.raises(ValueError):
        log.check(item, ctx, NOW)
    ctx["evidence"]["toss"]["value"] = "AWAY"
    with pytest.raises(ValueError):
        log.identity(item, ctx)
    ctx["first"] = "Wrong team"
    with pytest.raises(ValueError):
        log.check(item, ctx, NOW, True)
    raw = examples()
    hold = log.run(raw, log.template(raw), NOW)
    assert all(r["status"] == "HOLD" and "forecast" not in r for r in hold)


def test_reversed_venue_and_tennis(cases):
    item, ctx = cases[0]
    _s, _g, a, _b, r, _n = log.identity(item, dict(ctx, actual_home="AWAY"))
    assert (
        a == "Tasmania JackJumpers"
        and r[0]["side"] == "AWAY"
        and r[0]["line"] == "-2.5"
    )
    item, ctx = cases[3]
    with pytest.raises(ValueError):
        log.identity(item, dict(ctx, format="5"))
    item, ctx = cases[4]
    from copy import deepcopy

    ctx = deepcopy(ctx)
    ctx["evidence"]["settlement"]["value"]["L1"] = "REGULATION"
    with pytest.raises(ValueError):
        log.check(item, ctx, NOW, True)
