import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ml.pair_lab.extension.recovery.crosscheck import compare
from ml.pair_lab.extension.recovery.fifth import final_sets
from ml.pair_lab.extension.recovery.points import innings
from ml.pair_lab.extension.recovery.register import eur_ok, scoring_ok
from ml.pair_lab.extension.recovery.second import dayof, wafl
from ml.pair_lab.extension.recovery.simulation import crps, weights
from ml.pair_lab.extension.recovery.stations import batches
from ml.pair_lab.extension.recovery.third import classic, columns, domestic


def test_calendar():
    assert dayof("1 Jan 2021", 2021, "Fri")
    assert not dayof("1 Jan 2021", 2021, "Sat")
    assert not dayof("1 Jan 2021", 2020)
    assert not dayof("30 Feb 2021", 2021)
    matches = list(
        domestic("[Dec 4]\nA 3-0 B\n[Jan 2]\nC 1-1 D\n[Feb 29]\nE 1-2 F", 20, 2019)
    )
    assert [m["date"] for m in matches] == ["2018-12-04", "2019-01-02"]


def test_official_dates():
    team = {"team": {"name": "Japan"}, "score": 4}
    game = {
        "gamePk": 124,
        "officialDate": "2017-03-08",
        "gameType": "F",
        "venue": {"name": "Tokyo"},
        "status": {"abstractGameState": "Final"},
        "teams": {"home": team, "away": {"team": {"name": "Cuba"}, "score": 1}},
    }
    blob = json.dumps(
        {
            "dates": [
                {"date": "2017-03-07", "games": [game]},
                {"date": "2017-03-08", "games": [game, dict(game, gameType="E")]},
            ]
        }
    )
    assert [v["date"] for v in classic(blob, 51, 2017)] == ["2017-03-08"]
    assert not list(classic(blob, 51, 2018))


def test_columns_and_scoring():
    blob = json.dumps(
        {
            "home": {"0": {"team": "France", "score": 3}},
            "away": {"0": {"team": "Wales", "score": 0}},
            "date": {"0": "2021-01-01"},
        }
    )
    assert next(iter(columns(blob, "six-nations", 2021)))["a"] == "France"
    detail = json.dumps([[{"value": 3}], []])
    assert scoring_ok(detail, 3, 0)
    assert not scoring_ok(detail, 3, 5)
    p = {
        "partials1": 20,
        "partials2": 22,
        "partials3": 18,
        "partials4": 20,
        "extraPeriods": {"1": 9},
    }
    assert eur_ok(json.dumps([p, p]), 89, 89)
    assert not eur_ok(json.dumps([p, p]), 80, 89)


def test_wafl_arithmetic():
    html = (
        "<table>"
        + "".join(
            "<tr>" + "".join("<td>" + c + "</td>" for c in fields) + "</tr>"
            for fields in [
                [
                    "Perth",
                    "1.1",
                    "2.2",
                    "3.3",
                    "4.4",
                    "28",
                    "Sat 6-Apr-2019 12:40 PM Att: 45 Venue: Park",
                ],
                [
                    "West Coast",
                    "0.1",
                    "0.1",
                    "0.2",
                    "0.3",
                    "3",
                    "Perth won by 25 points",
                ],
            ]
        )
        + "</table>"
    )
    assert len(list(wafl(html, 2019))) == 1
    assert not list(wafl(html.replace("4.4", "4.5"), 2019))


def test_terminal_point():
    p = SimpleNamespace(
        PtWinner="2", Set1="0", Set2="1", Gm1="3", Gm2="5", Svr="1", Pts="15-40"
    )
    assert final_sets(p, 3) == [0, 2]
    assert not final_sets(p, 5)
    p.Pts = "40-15"
    assert not final_sets(p, 3)
    p.Gm1 = p.Gm2 = "6"
    p.TbSet = "True"
    p.Pts = "6-6"
    assert not final_sets(p, 3)
    p.Pts = "6-7"
    assert final_sets(p, 3) == [0, 2]


def test_crosscheck_orientation_and_conflict():
    q = pd.DataFrame(
        [
            [
                "Soccer",
                17,
                2019,
                "2019-04-03",
                "Consadole Sapporo",
                "FC Tokyo",
                1,
                2,
                "football",
                "a",
            ],
            [
                "Soccer",
                17,
                2019,
                "2019-04-03",
                "FC Tokyo",
                "Hokkaido Consadole Sapporo",
                2,
                1,
                "openf",
                "b",
            ],
        ],
        columns=[
            "sport",
            "rank",
            "year",
            "date",
            "a",
            "b",
            "score_a",
            "score_b",
            "feed",
            "source",
        ],
    )
    assert compare(q).scores_agree.tolist() == [True]
    q.loc[1, "score_a"] = 4
    assert compare(q).scores_agree.tolist() == [False]
    q.loc[1, "date"] = "2019-04-04"
    assert compare(q).empty


@pytest.mark.parametrize("truth", [0, 4, 12])
def test_discrete_crps(truth):
    scores = np.array([[1, 1], [2, 3], [3, 4]])
    p = weights(scores, np.array([2.0, 3.0]))
    assert p.sum() == pytest.approx(1)
    x = scores.sum(axis=1)
    exact = p @ np.abs(x - truth) - 0.5 * (p @ np.abs(x[:, None] - x) @ p)
    assert crps(x, p, truth) == pytest.approx(exact)


def test_station_split_keeps_models_and_utc_run():
    frame = pd.DataFrame(
        {
            "runtime": [pd.Timestamp("2019-07-01", tz="UTC")] * 8,
            "station": [f"KAZ{i}" for i in range(8)],
        }
    )
    req = list(batches(frame))
    assert len(req) == 4
    for model in ["GFS", "NAM"]:
        urls = [url for _, m, url in req if m == model]
        assert [u.count("station=") for u in urls] == [6, 2]
        assert all("2019-07-01T00:00Z" in u for u in urls)


def test_t20_only_complete_innings():
    ball = {"runs": {"total": 1}}
    wide = {"runs": {"total": 1}, "extras": {"wides": 1}}
    overs = [{"over": i, "deliveries": [wide] + [ball] * 6} for i in range(20)]
    game = {
        "info": {"overs": 20, "balls_per_over": 6, "outcome": {}},
        "innings": [{"overs": overs}],
    }
    assert len(innings(game)) == 20
    assert innings(game)[0]["legal_balls"] == 6
    assert innings(game)[0]["runs"] == 7
    overs.pop()
    assert not innings(game)
