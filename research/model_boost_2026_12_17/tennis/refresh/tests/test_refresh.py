"""The weekly refresh on made-up files: no network, no private files.  python -m pytest -q <this file>"""
import csv
import gzip
import json
import shutil
import sys
from datetime import date
from pathlib import Path

import pytest

HERE = Path(__file__).resolve()
TENNIS = HERE.parents[2]
sys.path[:0] = [str(TENNIS / "refresh"), str(TENNIS / "free"), str(TENNIS)]
import refresh_free as R  # noqa: E402

SERVED = TENNIS / "free/params"
TODAY = date(2026, 12, 28)
HEAD = ("tourney_id,tourney_name,surface,draw_size,tourney_level,tourney_date,winner_name,winner_age,loser_name,loser_age,score,best_of,round,"
        "w_svpt,w_1stWon,w_2ndWon,l_svpt,l_1stWon,l_2ndWon,winner_rank,loser_rank")
GOOD = "2026-1,Testville,Clay,32,C,20261221,Adam Alfa,24.5,Bert Bravo,30.1,6-4 3-6 7-6(5),3,R32,90,40,20,95,41,19,55,71"
RET = "2026-1,Testville,Clay,32,C,20261221,Carl Charlie,24.5,Emil Echo,30.1,6-1 2-0 RET,3,R32,,,,,,,60,80"
FINAL = "2026-1,Testville,Clay,32,C,20261221,Adam Alfa,24.5,Carl Charlie,24.5,6-3 6-3,3,F,,,,,,,55,60"


def tml(*lines):
    return "\n".join([HEAD, *lines]) + "\n"


class Web:
    """Every year file; the Challenger file has the given lines."""

    def __init__(self, *lines, **files):
        old = "x,Old,Clay,32,{},20260105,P One,20,P Two,20,6-1 6-1,3,F,,,,,,,1,2"
        self.files = {"2026.csv": tml(old.format("250")), "2026_wta.csv": tml(old.format("W")), "2026_challenger.csv": tml(old.format("C"), *lines), **files}
        self.asked = []

    def __call__(self, url, out):
        assert url.startswith("https://stats.tennismylife.org/data/")
        self.asked.append(url)
        b = self.files.get(url.rsplit("/", 1)[1])
        return (404, b"", out) if b is None else (200, b.encode("utf8"), out)


@pytest.fixture(scope="module")
def small(tmp_path_factory):
    """The served files with only the last 1,500 results, so a test takes a second."""
    d = tmp_path_factory.mktemp("served") / "params"
    shutil.copytree(SERVED, d)
    ev = R._read(d / "free_events.csv.gz")
    (d / "free_events.csv.gz").write_bytes(R._pack(ev[-1500:], R.EVENT_COLS))
    return d


@pytest.fixture
def params(tmp_path, small):
    d = tmp_path / "params"
    shutil.copytree(small, d)
    return d


def go(params, w, tmp_path, today=TODAY):
    return R.run(params, tmp_path / "work", today, w, say=lambda *_: None)


def rows(params):
    with gzip.open(params / "free_events.csv.gz", "rt", encoding="utf8") as fp:
        return list(csv.DictReader(fp))


def of(s, *who):
    return [e for e in s.events if set(who) <= {e["a"], e["b"]}]


# ------------------------------------------------------------------------------------------------ results
def test_new_matches_are_added_once(params, tmp_path):
    n0 = len(rows(params))
    s, rep = go(params, Web(GOOD, RET, FINAL), tmp_path)
    s.write()
    assert rep["count"]["tml_new"] == 3 and not rep["refused"] and len(rows(params)) == n0 + 3
    (m,) = [e for e in of(s, "M|adam alfa", "M|bert bravo")]
    a = m["a"] == "M|adam alfa"
    assert (int(m["aw"]) == 1) == a and (m["ga"], m["gb"], m["ns"], m["tb"]) == (16, 16, 3, 1) and (m["surface"], m["level"]) == ("Clay", "CH")
    assert (m["wa"], m["na"], m["wb"], m["nb"]) == ((60, 90, 60, 95) if a else (60, 95, 60, 90)) and m["f"][0] == "1" and m["f"][4] == "1"
    (r,) = of(s, "M|carl charlie", "M|echo emil")        # retired: in the schedule, never rated, and the loser gave up
    assert r["f"][0] == "0" and r["f"][2 if r["a"] == "M|echo emil" else 3] == "1"
    assert s.people["M|adam alfa"]["ranks"] == f"{date(2026, 12, 21).toordinal()}:55" and s.people["M|adam alfa"]["birth"] == "2002.47"
    before = {p.name: p.read_bytes() for p in params.iterdir()}
    s, rep = go(params, Web(GOOD, RET, FINAL), tmp_path)
    s.write()
    assert "tml_new" not in rep["count"] and rep["count"]["tml_held"] >= 3
    assert {p.name: p.read_bytes() for p in params.iterdir() if p.name != "free_refresh.json"} == {k: v for k, v in before.items() if k != "free_refresh.json"}


def test_a_result_counts_from_the_day_it_was_fetched(params, tmp_path):
    """The file gives no playing day: never known before the fetch, and at the latest 21 days after the start, as in training."""
    s, _ = go(params, Web(GOOD), tmp_path)
    assert of(s, "M|adam alfa", "M|bert bravo")[0]["known"] == TODAY.toordinal() and of(s, "M|adam alfa", "M|bert bravo")[0]["day"] < TODAY.toordinal()
    s, _ = go(params, Web(GOOD), tmp_path, date(2027, 1, 20))
    assert of(s, "M|adam alfa", "M|bert bravo")[0]["known"] == date(2026, 12, 21).toordinal() + 21


def test_how_far_the_results_go(params, tmp_path):
    s, rep = go(params, Web(GOOD, RET), tmp_path)              # no final yet: nothing is complete after the day before the event
    assert s.log["complete"]["M1"] == "2026-12-20"
    s, rep = go(params, Web(GOOD, RET, FINAL), tmp_path)
    c = s.log["complete"]
    assert c["M1"] == "2026-12-27" == rep["end"] == s.log["end"] and s.log["known"] == "the refresh of 2026-12-28"
    assert (c["M0"], c["W0"], c["W1"], c["M2"]) == ("2026-12-20",) * 4       # ITF and WTA 125 have no source, the ATP file has nothing new


@pytest.mark.parametrize("bad", ["", "a,b\n1,2\n", tml(GOOD, "2026-1,Testville,Clay")])
def test_a_bad_file_is_refused_as_a_whole(params, tmp_path, bad):
    before = rows(params)
    s, rep = go(params, Web(**{"2026_challenger.csv": bad}), tmp_path)
    assert [r[0] for r in rep["refused"]] == ["2026_challenger.csv"] and s.log["complete"]["M1"] == "2026-12-20" and "tml_new" not in rep["count"]
    s.write()
    assert rows(params) == sorted(before, key=lambda e: (int(e["known"]), int(e["day"]), e["a"], e["b"]))


def test_a_shorter_file_than_last_time_is_refused(params, tmp_path):
    go(params, Web(GOOD, RET, FINAL), tmp_path)[0].write()
    _, rep = go(params, Web(GOOD), tmp_path)
    assert rep["refused"][0][0] == "2026_challenger.csv" and "4 last time" in rep["refused"][0][1]


def test_without_a_permitted_source_it_stops_and_changes_nothing(params, tmp_path, capsys, monkeypatch):
    before = {p.name: p.read_bytes() for p in params.iterdir()}
    args = ["--params", str(params), "--work", str(tmp_path / "w"), "--date", "2026-12-28"]
    assert R.main([*args, "--offline"]) == 2                  # no saved file at all

    def refuse():
        def fetch(url, out):
            raise R.NoSource("the site refused (403)")
        return fetch
    monkeypatch.setattr(R, "polite", refuse)
    assert R.main(args) == 2
    assert "STOPPED, nothing was changed" in capsys.readouterr().out and {p.name: p.read_bytes() for p in params.iterdir()} == before


def test_flashscore_is_not_read():
    code = (TENNIS / "refresh/refresh_free.py").read_text(encoding="utf8").split('"""', 2)[2]
    assert "flashscore" not in code.lower() and "fs_parse" not in code
    assert not list(SERVED.glob("*fs_players*"))


# ------------------------------------------------------------------------------------------------ players
def test_a_second_spelling_joins_the_player(params, tmp_path):
    """The same match with another spelling: one match, one player, and the spelling is remembered."""
    go(params, Web(GOOD), tmp_path)[0].write()
    s, rep = go(params, Web(GOOD, GOOD.replace("Adam Alfa", "Adam James Alfa")), tmp_path)
    assert "tml_new" not in rep["count"] and s.alias["M|adam alfa james"] == "M|adam alfa"
    s.write()
    assert R.Store(params).key("M", "adam alfa james") == "M|adam alfa"


def test_men_and_women_stay_apart(params, tmp_path):
    s, _ = go(params, Web(GOOD, **{"2026_wta.csv": tml(GOOD.replace(",C,", ",W,"))}), tmp_path)
    assert len(of(s, "M|adam alfa", "M|bert bravo")) == len(of(s, "W|adam alfa", "W|bert bravo")) == 1


def test_match_tiebreak_is_not_a_set():
    assert R.match_facts([(6, 4), (3, 6), (1, 0)], "OK", 3, "ITF", "X", 2026)[0] is False
    assert R.match_facts([(6, 4), (3, 6), (10, 8)], "OK", 3, "ITF", "X", 2026)[0] is False
    assert R.match_facts([(6, 4), (3, 6), (7, 6)], "OK", 3, "ITF", "X", 2026) == (True, 1, True)
    assert R.match_facts([(6, 4), (3, 2)], "RET", 3, "ITF", "X", 2026)[0] is False
    assert R.match_facts([(6, 4), (5, 3)], "OK", 3, "ITF", "X", 2026)[0] is False


# ------------------------------------------------------------------------------------------------ serving after a refresh
def test_the_served_model_reads_the_refreshed_files(params, tmp_path, monkeypatch):
    import predict_free as P
    clear = lambda: [f.cache_clear() for f in (P.params, P.events, P.people, P.places, P.spellings, P.state)]  # noqa: E731
    go(params, Web(GOOD, RET, FINAL), tmp_path)[0].write()
    clear()
    monkeypatch.setattr(P, "PARAMS", params)
    monkeypatch.setattr(P, "END", P._end())
    try:
        assert P.END == date(2026, 12, 27)
        O, ix, *_ = P.state(TODAY.toordinal())
        assert O.R.players["M|adam alfa"].n == 2
        ask = lambda comp: P.predict(dict(competition=comp, home="Adam Alfa", away="Bert Bravo", surface="clay", scheduled_start="2026-12-28"), [dict(family="WINNER", side="HOME")])[0]  # noqa: E731
        r = ask("ATP Challenger Testville")
        assert 0 < r["p"] < 1 and not any("results since" in x for x in r["info_missing"]) and "known by the refresh of 2026-12-28" in r["basis"]
        assert any("results since 20 Dec 2026" in x for x in ask("ITF M15 Testville")["info_missing"])       # ITF events have no source
    finally:
        clear()
