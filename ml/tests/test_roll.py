"""Carrying a fitted T20 snapshot forward with later stored innings (ml/sport_models/roll.py)."""

import hashlib
import json
from datetime import date
from types import SimpleNamespace

import numpy as np
import pytest

from ml.sport_models import corrected, engine, roll
from ml.tests.test_chase import frame

FIELDS = ["early_wickets", "boundary_runs", "dots"]
GROUP = "Cricket/Test League"


def later(d):
    return [
        SimpleNamespace(group=g.group, competition=g.competition, day=g.day, known=g.known,
                        date=str(date.fromordinal(g.day)), game_id=str(i), a=g.a, b=g.b, u=g.u, v=g.v,
                        y=[g.u, 1.0, 0.0, g.v - g.u], fields=[g.a_early_wickets, g.a_boundary_runs, g.a_dots],
                        file="test")
        for i, g in enumerate(d.itertuples(index=False))
    ]


def snapshot(d):
    x, ok, state = engine.design("cricket", d, FIELDS)
    y = np.column_stack([d.u, np.ones(len(d)), np.zeros(len(d)), d.v - d.u])
    model = engine.fit("cricket", x[ok], y[ok])
    paths = np.column_stack([engine.predict(model, x[ok]), y[ok]]).tolist()
    blob = {"state": json.loads(json.dumps(state)), "model": model,
            "archive": {GROUP: {"paths": paths, "known": d.known[ok].tolist()}}}
    return blob, x, ok


def test_forward_repeats_the_fitted_update():
    d = frame()
    blob, _, _ = snapshot(d.iloc[:200])
    x, ok, state = engine.design("cricket", d, FIELDS)
    day = date.fromordinal(int(d.day.max()) + 5)
    out, receipt = roll.forward(blob, day, later(d.iloc[200:]))
    # Team and league form match one pass over all 260 innings.
    assert out["state"] == json.loads(json.dumps(state))
    assert receipt["innings"] == 60 and receipt["by_group"] == {GROUP: 60} and not receipt["coefficients_refitted"]
    # Each new reference path is projected from the form before that innings.
    added = np.array(out["archive"][GROUP]["paths"][len(blob["archive"][GROUP]["paths"]):])
    tail = np.arange(200, 260)[ok[200:]]
    assert len(added) == len(tail)
    assert added[:, :4] == pytest.approx(engine.predict(blob["model"], x[tail]))
    assert added[:, 4].tolist() == d.u.iloc[tail].tolist()
    assert out["archive"][GROUP]["known"][-1] == int(d.known.iloc[-1])


def test_forward_leaves_the_snapshot_alone():
    d = frame()
    blob, _, _ = snapshot(d.iloc[:200])
    before = json.dumps(blob, sort_keys=True)
    roll.forward(blob, date.fromordinal(int(d.day.max()) + 5), later(d.iloc[200:]))
    assert json.dumps(blob, sort_keys=True) == before


def test_only_innings_before_the_game_and_after_the_snapshot_count():
    d = frame()
    blob, _, _ = snapshot(d.iloc[:200])
    rows = later(d.iloc[190:])  # ten of these are already in the snapshot
    cut = date.fromordinal(int(d.day.iloc[229]))  # the 230th innings is played on the forecast day
    out, receipt = roll.forward(blob, cut, rows)
    assert receipt["innings"] == 29 and receipt["not_after_snapshot"] == 10
    assert receipt["through"] == str(date.fromordinal(int(d.day.iloc[228])))
    assert out["state"]["groups"][GROUP]["last"] == int(d.day.iloc[228])
    same, nothing = roll.forward(blob, cut, [])
    assert nothing["innings"] == 0 and same["state"] == blob["state"]
    other = [SimpleNamespace(**{**vars(rows[-1]), "group": "Cricket/Elsewhere"})]
    assert roll.forward(blob, date.fromordinal(int(d.day.max()) + 5), other)[1]["innings"] == 0


def test_stored_innings_use_the_fitted_filters(tmp_path):
    row = {"innings": "1", "format": "T20", "super_over": "N", "balls_per_over": "6", "p1_label": "overs 1-6",
           "reduced": "N", "result_type": "win", "legal_balls": "120", "all_out": "N", "p1_runs": "40",
           "p2_runs": "80", "p3_runs": "45", "p1_wickets": "2", "runs": "165", "fours": "10", "sixes": "5",
           "dots": "44", "competition": "Cricket T20/BBL", "start_date": "2026-12-12", "match_id": "9",
           "batting_team": "A", "bowling_team": "B"}
    rows = [row, dict(row, match_id="10", innings="2"), dict(row, match_id="11", reduced="Y"),
            dict(row, match_id="12", runs="170"), dict(row, match_id="13", legal_balls="96"),
            dict(row, match_id="14", legal_balls="96", all_out="Y", p3_runs="", p2_runs="125")]
    folder = tmp_path / roll.cricket_history.UPDATES
    folder.mkdir(parents=True)
    raw = json.dumps({"receipt": {}, "innings": rows}).encode()
    path = folder / (hashlib.sha256(raw).hexdigest() + ".json")
    path.write_bytes(raw)
    kept = roll.innings(tmp_path)
    assert [g.game_id for g in kept] == ["14", "9"]
    assert kept[1].group == "Cricket/BBL" and kept[1].y == [40.0, 2.0, 80.0, 45.0]
    assert kept[1].fields == [2.0, 70.0, 44.0] and kept[1].known == kept[1].day + 1
    path.write_bytes(raw + b" ")
    with pytest.raises(ValueError, match="Changed"):
        roll.innings(tmp_path)


def test_reviewed_snapshots_are_listed_in_csv():
    hashes = corrected.reviewed()
    assert set(hashes) == set(corrected.SPORTS) and all(len(v) == 64 for v in hashes.values())
    assert not (corrected.REPORT / "models.json").exists()
