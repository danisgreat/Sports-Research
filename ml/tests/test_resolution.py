import numpy as np
import pandas as pd
import pytest

from ml.pair_lab.extension.resolution import build, draws, fixtures, replay
from ml.pair_lab.extension.resolution.recent import distribution


def test_football_arithmetic_and_ladder_exception():
    issues = []
    raw = b"""<p>Round 15</p>
    <p>12/08/2017 (Sat) Sydney University 1-0-6 Pennant Hills 3-5-23 Venue: Sydney University No. 1 Oval</p>
    <p>Match was abandoned</p>
    <p>13/08/2017 (Sun) A 1-1-6 B 2-0-12 Venue: X</p>
    <p>13/08/2017 (Sun) A -- BYE</p>"""
    (game,) = fixtures.sydney(raw, 2017, issues)
    assert len(issues) == 1 and game["score_basis"] == "abandoned_draw"
    assert replay.series(pd.DataFrame([game])).empty


def test_exclude_forfeits_and_missing_results():
    raw = b"""<table><tr><th>Date</th><th>Score</th></tr>
    <tr><td>November 11</td><td>A</td><td>2</td><td>B</td><td>0</td><td>Forfeited (original date)</td></tr>
    <tr><td>C</td><td>7</td><td>D</td><td>10</td></tr>
    <tr><td>November 12</td><td>A</td><td>-</td><td>C</td><td>-</td></tr></table>"""
    (g,) = fixtures.grid(raw, 2020, 15, "test")
    assert g["date"] == "2020-11-11" and g["score_a"] == 7


def test_sets_require_correct_winner_and_year():
    page = """<title>W100 Test 2020: results</title>
    <div id='zt-panel-results'><div class='vt-skupina' data-filtr='F'>
    <a class='vt-radek' href='/match/2020-01-12/a'>
    <div class='vt-vitez'><div class='vt-jmeno'><span>A</span></div></div>
    <div class='vt-porazeny'><div class='vt-jmeno'><span>B</span></div></div>
    <span class='vt-skore'>6–4 7–6(2)</span></a></div></div>"""

    def read(raw, y=2020):
        return list(draws.matches(raw, "w100-test", 17, y, "test"))

    assert read(page)[0]["score_a"] == 2
    assert not read(page.replace("6–4", "4–6"))
    assert not read(page.replace("6–4", "RET"))
    with pytest.raises(ValueError):
        read(page, 2021)


def test_downstream_rejects_changed_score():
    sample = {
        "sport": "Basketball",
        "league": "A",
        "a": "a",
        "b": "b",
        "date": "2021-02-01",
        "year": 2021,
        "source": "url",
        "score_a": 80,
        "score_b": 78,
        "periods": "[[20,20],[20,20],[20,20],[20,18]]",
    }
    build.validate(pd.DataFrame([sample]))
    with pytest.raises(ValueError):
        build.validate(pd.DataFrame([dict(sample, score_b=79)]))
    with pytest.raises(ValueError):
        build.validate(pd.DataFrame([sample, sample]))


def test_no_edition_candidates_are_never_direct_games():
    old = pd.DataFrame(
        {
            "sport": "Soccer",
            "rank": range(1, 1401),
            "year": 2020,
            "dated": False,
            "current_status": "off_cycle",
            "substitute_evidence": False,
        }
    )
    old.loc[0, "current_status"] = "unlinked"
    d = old.iloc[[2]][build.KEY].copy()
    old.loc[2, "current_status"] = "unlinked"
    alt = pd.DataFrame([{"sport": "Soccer", "league": "X", "year": 2020}] * 10)
    exc = pd.DataFrame(columns=build.KEY + ["classification"])
    register = build.decide(old, d, alt, exc)
    assert register.now_dated.sum() == 1 and register.still_unresolved.sum() == 1
    assert register.candidate.ne("").sum() == 1 and register.iloc[1].candidate == "X"
    with pytest.raises(ValueError):
        build.decide(old, d, alt, d.assign(classification="cancelled"))


def test_recent_normalization_and_date_boundary():
    scores = np.array([[1, 2], [2, 1], [2, 1]])
    a = np.array(["A", "B", "B"])
    b = np.array(["B", "A", "A"])
    p, prior = distribution(scores, a, b, np.array([365, 180, 1]), "A", "B")
    assert prior[2] > prior[1] > prior[0]
    for x in (prior, p):
        assert (x > 0).all() and np.isclose(x.sum(), 1)
    with pytest.raises(ValueError):
        distribution(scores, a, b, np.array([30, 10, 0]), "A", "B")
