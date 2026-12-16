import sys
from types import SimpleNamespace

import pytest

from research.audit_2026_12_16.improve import journal as j


@pytest.fixture
def setup(monkeypatch, tmp_path):
    path = tmp_path / "test.jsonl"
    clock = [j.instant("2027-01-01T02:00:00Z")]
    monkeypatch.setattr(j, "now", lambda: clock[0])
    data = {
        "card": "c1",
        "lane": "basketball",
        "group": "Basketball/NBA",
        "a": "A",
        "b": "B",
        "date": "2027-01-01",
        "start": "2027-01-01T14:00:00+11:00",
        "lines": [
            ["Spread", "MARGIN", "HOME", -2, "A -2"],
            ["Total", "TOTAL", "OVER", 210.5, "Over 210.5"],
        ],
    }

    def forecast(*args):
        assert args == (
            "c1",
            "PROSPECTIVE",
            "basketball",
            "Basketball/NBA",
            "A",
            "B",
            "2027-01-01",
            data["lines"],
        )
        return [], [
            {
                "label1": "Spread",
                "side1": "HOME",
                "pick1": "A -2",
                "label2": "Total",
                "side2": "OVER",
                "pick2": "Over 210.5",
                "both_p": 0.34,
            }
        ]

    monkeypatch.setitem(
        sys.modules, j.__package__ + ".replay", SimpleNamespace(forecast=forecast)
    )
    monkeypatch.setitem(
        sys.modules, j.__package__ + ".joint", SimpleNamespace(choose=lambda x: x[0])
    )
    return path, clock, data


def test_lifecycle(setup):
    path, clock, data = setup
    first = j.freeze(data, path)
    prefix = path.read_bytes()
    with pytest.raises(ValueError):
        j.freeze(data, path)
    g = {
        "card": "c1",
        "forecast_sha256": first["head"],
        "source": "https://example.org/result",
        "final_at": "2027-01-01T06:00:00Z",
        "grades": [
            {"label": "Spread", "side": "HOME", "grade": "PUSH"},
            {"label": "Total", "side": "OVER", "grade": "WIN"},
        ],
    }
    with pytest.raises(ValueError):
        j.grade(g, path)
    clock[0] = j.instant("2027-01-01T06:01:00Z")
    with pytest.raises(ValueError):
        j.grade(dict(g, grades=g["grades"][::-1]), path)
    with pytest.raises(ValueError):
        j.grade(dict(g, forecast_sha256=j.GENESIS), path)
    last = j.grade(g, path, first["head"])
    assert path.read_bytes().startswith(prefix)
    with pytest.raises(ValueError):
        j.grade(g, path)
    assert j.verify(path, last["head"]) == {
        "head": last["head"],
        "issued": 1,
        "graded": 1,
    }
    path.write_bytes(prefix)
    with pytest.raises(ValueError):
        j.verify(path, last["head"])
    path.write_bytes(prefix.replace(b"0.34", b"0.35"))
    with pytest.raises(ValueError):
        j.verify(path, first["head"])


def test_rejections(setup):
    path, clock, data = setup
    for update in [
        {"odds": 2},
        {"start": "2027-01-01T14:00:00"},
        {"lines": data["lines"] + [["x", "TOTAL", "OVER", 1, "Over 1 @1.90"]]},
    ]:
        with pytest.raises(ValueError):
            j.freeze(dict(data, **update), path)
    clock[0] = j.instant(data["start"])
    with pytest.raises(ValueError):
        j.freeze(data, path)
    assert not path.exists()
