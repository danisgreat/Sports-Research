import json

import pandas as pd
import pytest

from ml.pair_lab.extension.completion.aggregate import select
from ml.pair_lab.extension.completion.availability import examples
from ml.pair_lab.extension.completion.compare import align
from ml.pair_lab.extension.completion.detail import quarters
from ml.pair_lab.extension.completion.match import parse_date
from ml.pair_lab.extension.completion.qualify import person, result
from ml.pair_lab.extension.completion.register import coverage
from ml.pair_lab.extension.completion.scores import observations, valid_sets
from ml.pair_lab.extension.completion.staff import crews, link_reports


def test_overtime_and_date():
    header = "Event date;Event time (UTC);Home team;Away team;Tournament;Final score;Period 1;Period 2;Period 3;Period 4;Period 5\n"
    game = "22.09.2016;18:00;One;Two;B;84:83;20:24;20:16;20:20;20:20;4:3\n"

    def parse(s):
        return list(
            observations((header + s).encode(), "Basketball", 8, "japan-b-league", 2016)
        )

    assert len(parse(game)) == 1
    assert not parse(game.replace("22.09", "21.09"))
    assert not parse(game.replace("84:83", "85:83"))
    assert not parse(game.replace("20:24", "21:24").replace("4:3", "3:3"))


def test_regulation():
    data = b"Event date;Event time (UTC);Home team;Away team;Tournament;Score (regular time);1st period;2nd period;3rd period;Shootout\n12.10.2015;16:00;A;B;KHL;1:1;0:0;0:1;1:0;1:0\n"
    g = next(observations(data, "Ice hockey", 3, "KHL", 2015))
    assert g["score_a"] == 1 and g["score_basis"] == "regulation"
    g.update(feed="ha", detail="0-0,0-1,1-0,0-0,1-0", score_a=2, source="a")
    assert align(pd.DataFrame([g])).iloc[0].x == 1


def test_sets():
    assert valid_sets([(6, 4), (5, 7), (10, 6)], (2, 1))
    assert not valid_sets([(6, 4), (4, 0)], (2, 0))
    assert not valid_sets([(6, 4), (6, 4), (4, 6)], (2, 1))
    assert result("7–6 (7–4), 6–1") == [[7, 6], [6, 1]]
    assert person("J. Doe", "John Doe")
    assert not person("J. Doe", "Bill Doe")


def test_periods():
    v = "G.B Q1 Q2 Q3 Q4 DAN 2.1 6.2 10.7 12.8 OAK 3.2 3.6 6.8 11.8 "
    assert quarters(v, (80, 74))[0] == (13, 20)
    assert not quarters(v, (81, 74))
    assert not quarters(v.replace("6.2", "1.2"), (80, 74))
    assert str(parse_date("SAMEDI 24 NOVEMBRE 2018")) == "2018-11-24"
    assert parse_date("31 February 2015") is None


def test_conflicting_order():
    r = {
        "sport": "Soccer",
        "rank": 2,
        "feed": "f",
        "date": "2021-05-01",
        "league": "L",
        "a": "A",
        "b": "B",
        "score_a": 1,
        "score_b": 0,
        "score_basis": "regulation",
        "phase": "regular",
    }
    t = select(pd.DataFrame([r, r, dict(r, a="B", b="A")]))
    assert (t.reason != "").all()
    assert (t.reason == "repeat").sum() == 1


def test_non_edition():
    old = pd.DataFrame(
        [
            {
                "sport": "Cricket",
                "rank": 8,
                "year": 2019,
                "updated_status": "alternate_only",
                "alternate_best_series": 17,
                "alt_sample_max": 0,
            }
        ]
    )
    e = old[["sport", "rank", "year"]].assign(edition="pre_launch")
    series = e[["sport", "rank", "year"]].assign(records=1)
    t = coverage(old, series.iloc[:0], e)
    assert t.iloc[0].substitute_evidence and not t.iloc[0].dated
    with pytest.raises(ValueError):
        coverage(old, series, e)


def test_utc_back_to_back_and_missing_clock():
    r = {
        "sport": "Ice hockey",
        "rank": 9,
        "feed": "observations",
        "date": "2021-02-19",
        "league": "AHL",
        "a": "Manitoba",
        "b": "Toronto",
        "score_a": 4,
        "score_b": 2,
        "score_basis": "regulation",
        "phase": "unclassified",
        "start_utc": "00:00",
    }
    for hour, expected in [("23:00", 2), ("00:01", 0), ("", 0)]:
        d = select(pd.DataFrame([r, dict(r, start_utc=hour, score_a=2, score_b=1)]))
        assert d.reason.eq("").sum() == expected


def test_doubleheaders_require_distinct_game_sources():
    r = {
        "sport": "Baseball",
        "rank": 16,
        "feed": "beisbolencuba",
        "date": "2016-03-05",
        "league": "Cuba",
        "a": "A",
        "b": "B",
        "score_a": 4,
        "score_b": 3,
        "score_basis": "final",
        "phase": "regular",
        "source": "calendar",
        "reference": "game1",
        "game_key": "g1",
    }
    q = select(pd.DataFrame([r, dict(r, game_key="g2", reference="game2")]))
    assert q.reason.eq("").all()
    q = select(pd.DataFrame([r, r]))
    assert not q.reason.eq("").any()


def test_no_arbitrary_duplicate_referee():
    g = pd.DataFrame(
        [
            {
                "game_id": "x",
                "gameday": "2015-01-01",
                "year": 2015,
                "home_team": "H",
                "away_team": "A",
                "referee": "R",
            }
        ]
    )
    o = pd.DataFrame(
        [
            {
                "game_id": "x",
                "off_pos": role,
                "name": name,
                "source": "list",
                "official_id": i,
            }
            for i, (role, name) in enumerate(
                [("R", "R"), ("FJ", "Tom"), ("FJ", "Thomas")]
            )
        ]
    )
    q = pd.DataFrame(
        [{"game_id": "x", "off_pos": "FJ", "name": "Tom", "source": "book"}]
    )
    assert len(crews(g, o, q.iloc[:0])[1]) == 1
    assert len(crews(g, o, q)[1]) == 2


def test_opponent_and_week_link():
    g = pd.DataFrame(
        [
            {
                "game_id": "x",
                "season": 2021,
                "week": 3,
                "game_type": "REG",
                "gameday": "2021-09-20",
                "home_team": "JAX",
                "away_team": "LA",
                "home_coach": "X",
                "away_coach": "Y",
            }
        ]
    )
    h = pd.DataFrame(
        [
            {
                "team": "JAC",
                "opponent": team,
                "season": 2021,
                "week": "reg3",
                "publication_time": None,
            }
            for team in ["LAR", "LAC"]
        ]
    )
    v = link_reports(g, h)[1]
    assert v.game_id.count() == 1 and v.publication_time.isna().all()


def test_roster_cutoff():
    rows = []
    for j in range(6):
        rows.append(
            {
                "sport": "Australian rules",
                "feed": "fixtures",
                "a": "Club",
                "b": "Visitors",
                "year": 2021,
                "league": "League",
                "date": f"2021-02-0{j + 1}",
                "player_stats": json.dumps(
                    [{"side": 0, "profile": str(i + (j == 5))} for i in range(22)]
                ),
            }
        )
    v = list(examples(pd.DataFrame(rows)))
    assert len(v) == 22 and all(t["through"] < t["date"] for t in v)
    assert v[0]["listed"] == 0 and all(t["player"] != "22" for t in v)
