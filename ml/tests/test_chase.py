"""T20 batting-second and pre-toss research forecasts (ml/sport_models/chase.py). No private data needed."""

import numpy as np
import pandas as pd
import pytest

from ml.sport_models import chase, engine

PLAIN = {"six_shift": 0.0, "total_shift": 0.0, "carry": 0.0, "overshoot": [1.0, 0, 0, 0, 0, 0]}
# Reference paths: powerplay runs and innings runs.
VALUES = np.array([[30.0, 100.0], [40.0, 140.0], [50.0, 151.0], [60.0, 180.0]])
EVEN = np.full(4, 0.25)
ONLY_150 = np.array([0.0, 0.0, 0.0, 0.0, 1.0])


def paths():
    """The four paths above plus an opponent innings of exactly 150 (target 151)."""
    values = np.vstack([VALUES, [45.0, 150.0]])
    return values, np.r_[EVEN, 0.0], ONLY_150


def test_chase_stops_at_the_target():
    values, own, other = paths()
    m = chase.second_mass(other, own, values, 150.0, 39.5, 150.5, PLAIN, 1)
    # Potentials 100 and 140 fall short; 151 and 180 both finish on 151.
    assert m[:, 2].sum() == pytest.approx(0.5)
    assert chase.second_mass(other, own, values, 150.0, 39.5, 151.5, PLAIN, 1)[:, 2].sum() == pytest.approx(0)
    assert m.sum() == pytest.approx(1)
    # Batting first, the same side passes 151.5 one time in four.
    assert chase.first_mass(own, values, 39.5, 151.5)[:, 2].sum() == pytest.approx(0.25)


def test_winning_hit_can_pass_the_target():
    values, own, other = paths()
    rule = dict(PLAIN, overshoot=[0, 0, 0, 0, 1.0, 0])
    assert chase.second_mass(other, own, values, 150.0, 39.5, 154.5, rule, 1)[:, 2].sum() == pytest.approx(0.5)
    assert chase.second_mass(other, own, values, 150.0, 39.5, 155.5, rule, 1)[:, 2].sum() == pytest.approx(0)


def test_only_a_whole_line_can_push():
    values, own, other = paths()
    assert chase.second_mass(other, own, values, 150.0, 39.5, 150.5, PLAIN, 1)[:, 1].sum() == pytest.approx(0)
    m = chase.second_mass(other, own, values, 150.0, 40, 151, PLAIN, 1)
    assert m[:, 1].sum() == pytest.approx(0.5)  # both successful chases end on 151
    assert m[1].sum() == pytest.approx(0.25)  # one path has exactly 40 after six overs


def test_powerplay_is_not_cut_by_the_target():
    values, own, other = paths()
    first = chase.first_mass(own, values, 39.5, 150.5)
    second = chase.second_mass(other, own, values, 150.0, 39.5, 150.5, PLAIN, 1)
    assert second.sum(axis=1) == pytest.approx(first.sum(axis=1))


def test_shifts_move_the_chasing_side():
    values, own, other = paths()
    rule = dict(PLAIN, six_shift=10.4, total_shift=11.0)
    m = chase.second_mass(other, own, values, 150.0, 39.5, 150.5, rule, 1)
    assert m[2].sum() == pytest.approx(1)  # 30 becomes 40
    assert m[:, 2].sum() == pytest.approx(0.75)  # 140 becomes 151


def test_bins_do_not_matter_without_carry():
    rng = np.random.default_rng(5)
    values = np.column_stack([rng.integers(20, 70, 300), rng.integers(90, 220, 300)]).astype(float)
    own, other = rng.dirichlet(np.ones(300)), rng.dirichlet(np.ones(300))
    rule = dict(PLAIN, overshoot=[0.5, 0.1, 0.1, 0.2, 0.05, 0.05])
    one = chase.second_mass(other, own, values, 150.0, 44.5, 155.5, rule, 1)
    assert chase.second_mass(other, own, values, 150.0, 44.5, 155.5, rule, 5) == pytest.approx(one)


def test_carry_follows_the_first_innings():
    # The opponent makes 180 against a projected 150: half of the 30-run surprise carries into the chase.
    values = np.vstack([VALUES, [45.0, 180.0]])
    own, other = np.r_[EVEN, 0.0], ONLY_150
    plain = chase.second_mass(other, own, values, 150.0, 39.5, 150.5, PLAIN, 1)
    carried = chase.second_mass(other, own, values, 150.0, 39.5, 150.5, dict(PLAIN, carry=0.5), 1)
    assert plain[:, 2].sum() == pytest.approx(0.5)  # 100, 140, 151, 180 against a target of 181
    assert carried[:, 2].sum() == pytest.approx(0.75)  # 115, 155, 166 and a chase finished on 181
    assert chase.second_mass(other, own, values, 150.0, 39.5, 181.5, dict(PLAIN, carry=0.5), 1)[:, 2].sum() == pytest.approx(0)


def test_unknown_order_is_an_equal_mix():
    values, own, other = paths()
    args = (other, own, values, 150.0, 39.5, 150.5, PLAIN)
    mixed = chase.mass("unknown", *args)
    assert mixed == pytest.approx(0.5 * chase.mass("first", *args) + 0.5 * chase.mass("second", *args))
    assert chase.mass("first", *args) == pytest.approx(chase.first_mass(own, values, 39.5, 150.5))
    with pytest.raises(ValueError):
        chase.mass("toss", *args)


def test_describe_reports_four_cells_and_the_best_pair():
    values, own, other = paths()
    out = chase.describe(chase.mass("second", other, own, values, 150.0, 39.5, 150.5, PLAIN))
    assert sum(out["both_win_6_then_20"].values()) + out["any_push"] == pytest.approx(1)
    assert out["best_pair_p"] == max(out["both_win_6_then_20"].values())
    assert out["six"]["over"] == pytest.approx(0.75)


def frame(n=260):
    """A small first-innings table in the fitted layout."""
    rng = np.random.default_rng(7)
    teams = [f"T{k}" for k in range(8)]
    rows = []
    for i in range(n):
        a, b = rng.choice(len(teams), 2, replace=False)
        six, total = int(rng.integers(25, 65)), int(rng.integers(100, 210))
        rows.append(dict(competition="Cricket/Test League", group="Cricket/Test League", day=738000 + 2 * i,
                         known=738001 + 2 * i, a=teams[a], b=teams[b], neutral=True, u=six, v=total,
                         a_early_wickets=1.0, b_early_wickets=1.0, a_boundary_runs=60.0, b_boundary_runs=60.0,
                         a_dots=40.0, b_dots=40.0))
    return pd.DataFrame(rows)


def test_reversed_rows_share_the_fitted_design():
    d = frame()
    fields = ["early_wickets", "boundary_runs", "dots"]
    x, ok, _ = engine.design("cricket", d, fields)
    forward, ready, reverse, ready_reverse = chase.both_rows(d, fields)
    assert np.array_equal(forward, x, equal_nan=True) and np.array_equal(ready, ok)
    assert reverse.shape == forward.shape
    # Late in the table both orders have history, and the reversed row is a different row.
    assert ready_reverse[-20:].any() and not np.array_equal(forward[-1], reverse[-1], equal_nan=True)


def test_second_innings_law_recovers_a_known_shift():
    rng = np.random.default_rng(8)
    n = 5000
    first_total = rng.normal(160, 30, n).round()
    projected = np.full(n, 160.0)
    potential = (projected + 6 + rng.normal(0, 30, n)).round()
    won = potential >= first_total + 1
    seen = np.where(won, first_total + 1 + rng.integers(0, 3, n), potential)
    d = pd.DataFrame({"v": first_total, "s_total": seen, "s_won": won, "s_done": True,
                      "s_six": rng.normal(47, 8, n).round()})
    q = np.column_stack([np.full(n, 45.0), np.full(n, 1.5), np.full(n, 70.0), np.full(n, 45.0)])
    rule = chase.law(d, q, q, np.ones(n, bool))
    assert rule["total_shift"] == pytest.approx(6, abs=2.0)
    assert rule["six_shift"] == pytest.approx(2, abs=0.5)
    assert abs(rule["carry"]) < 0.08
    assert sum(rule["overshoot"]) == pytest.approx(1) and rule["overshoot"][3] == 0
    # Ignoring the stopped chases would put the chasing side far too low.
    assert (seen - projected).mean() < 0


def test_lines_must_be_whole_or_half_runs():
    with pytest.raises(ValueError):
        chase.forecast("Cricket/BBL", "A", "B", pd.Timestamp("2027-01-01").date(), 47.25, 165.5)
    with pytest.raises(ValueError):
        chase.forecast("Cricket/BBL", "A", "B", pd.Timestamp("2027-01-01").date(), 47.5, 165.5, "toss")


def cricket_request():
    from ml.sport_models.refresh.verify import NOW, examples, synthetic

    text = examples()
    ctx = synthetic(text)[2]
    ctx["event_id"] = "unit-test-t20"
    for ev in ctx["evidence"].values():
        ev["source"] = "https://sport.test/fixture"
        if ev["value"] == "mock":
            ev["value"] = "test-confirmed"
    return text.split("-----")[2].strip(), ctx, NOW


def test_shadow_forecast_covers_every_batting_order(tmp_path, monkeypatch):
    from ml.sport_models import corrected, shadow

    monkeypatch.setattr(corrected, "STORE", tmp_path)  # use the published fit
    text, ctx, now = cricket_request()
    item = shadow.requests.research_plan(text, now)["events"][0]
    ctx["evidence"]["fixture"]["value"] = shadow.log.fixture(item, ctx)
    monkeypatch.setattr(shadow, "evidence_source", lambda row: None)
    records = {}
    for toss, order in (("HOME", "first"), ("AWAY", "second"), (shadow.PRE_TOSS, "unknown")):
        ctx["evidence"]["toss"]["value"] = toss
        assert shadow.batting_order(item, ctx)[0] == order
        records[order] = shadow.prepare(text, ctx, now)["forecast"]
    first, second, unknown = (records[k] for k in ("first", "second", "unknown"))
    assert "batting_order" not in first and second["batting_order"] == "second"
    for record in (second, unknown):
        assert record["first"] == "MI Emirates" and record["status"] == "SHADOW_ONLY"
        m = np.array(record["distributions"][0]["mass"])
        assert m.sum() == pytest.approx(1) and (m >= 0).all()
        assert record["selected"]["p"] == pytest.approx(m[[0, 0, 2, 2], [0, 2, 0, 2]].max())
        for row in record["sides"]:
            assert row["win"] + row["push"] + row["loss"] == pytest.approx(1)
    # The batting-first cells match the fitted model's own distribution.
    assert second["by_order"]["first"]["best_pair_p"] == pytest.approx(first["selected"]["p"])
    a, b, mix = (np.array(r["distributions"][0]["mass"]) for r in (first, second, unknown))
    assert mix == pytest.approx(0.5 * a + 0.5 * b)
    # A chase is stopped at the target, so the innings line is passed less often than when batting first.
    over = {k: next(r["win"] for r in records[k]["sides"] if "20 overs over" in r["name"]) for k in records}
    assert over["second"] < over["unknown"] < over["first"]
    ctx["evidence"]["toss"]["value"] = "Emirates"
    with pytest.raises(ValueError, match="Toss evidence"):
        shadow.prepare(text, ctx, now)


def test_shadow_scores_a_chase_record(tmp_path, monkeypatch):
    from datetime import timedelta

    from ml.sport_models import corrected, shadow

    monkeypatch.setattr(corrected, "STORE", tmp_path / "none")
    text, ctx, now = cricket_request()
    item = shadow.requests.research_plan(text, now)["events"][0]
    ctx["evidence"]["fixture"]["value"] = shadow.log.fixture(item, ctx)
    ctx["evidence"]["toss"]["value"] = shadow.PRE_TOSS
    monkeypatch.setattr(shadow, "evidence_source", lambda row: None)
    monkeypatch.setattr(shadow.trial, "utc", lambda: now)
    store = tmp_path / "private"
    key = shadow.action(store, "freeze", (text, ctx))
    record = shadow.trial.get(store, "forecast", key)
    # The fit with added inputs is frozen beside the corrected fit, for a later paired comparison.
    assert record["forecast"]["batting_order"] == record["previous"]["batting_order"] == "unknown"
    assert record["model_sha256"] != record["previous_digest"]
    assert record["carried_forward"]["coefficients_refitted"] is False
    later = shadow.trial.stamp(record["start"]) + timedelta(hours=4)
    monkeypatch.setattr(shadow.trial, "utc", lambda: later)
    src = {"source": "https://sport.test/result", "observed": later.isoformat(), "published": later.isoformat()}
    picks = record["forecast"]["selected"]["pair"]
    grades = [{"label": c["label"], "side": c["side"],
               "grade": "WIN" if [c["label"], c["side"]] in picks else "LOSS"} for c in record["contracts"]]
    shadow.action(store, "settle", dict(src, event_id=ctx["event_id"], receipt=key, start_evidence=src,
                                        actual_start=record["start"], grades=grades))
    report = shadow.monitor(store)
    assert report["settled"] == 1 and report["forecast"]["hit"] == 1 and report["paired_games"] == 1
