"""Checks of the full refit of 25 Dec 2026 on the completed data and its training cutoff (they replace the checks of the winter-league refresh, which was withdrawn with its data). Run with pytest."""
import gzip
import importlib.util
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np

FREE = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("predict_free_bb_refresh_test", FREE / "predict_free.py")
M = importlib.util.module_from_spec(_s)
_s.loader.exec_module(M)
CS = [dict(label="A", family="WINNER", side="HOME", line=None), dict(label="B", family="HANDICAP", side="HOME", line="-1.5"), dict(label="C", family="TOTAL", side="OVER", line="9.5")]
LMP = dict(sport="Baseball", competition="Liga Mexicana del Pacifico", home="Charros de Jalisco", away="Venados de Mazatlan", scheduled_start="2026-12-27", scheduled_innings=9)
LIDOM = dict(LMP, competition="Liga de Beisbol Dominicano", home="Tigres del Licey", away="Aguilas Cibaenas")
MLB = dict(LMP, competition="MLB", home="New York Yankees", away="Boston Red Sox", scheduled_start="2027-04-05")
KBO = dict(LMP, competition="KBO", home="LG Twins", away="KIA Tigers", scheduled_start="2027-04-05")
TAGS = ["2023-12-31", "2024-12-31", "2025-12-31", "2026-12-15", "2026-12-20"]
LAST = date(2026, 12, 20)                                  # last result on file; the training cutoff is 2026-12-21T13:00Z


def ps(g, **k):
    r = M.predict(dict(g), CS, **k)
    assert all(x["p"] is not None for x in r), r[0]["basis"]
    return np.array([x["p"] for x in r]), r[0]["basis"], r[0]["info_missing"]


def test_the_refit_is_served_and_names_its_cutoff(monkeypatch):
    games = (LMP, LIDOM, MLB, KBO)
    now = [ps(g) for g in games]
    for _, b, m in now:
        assert "ratings through 2026-12-20" in b and "22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z" in b and "refitted 25 Dec 2026" in b
        assert any("results since 2026-12-20" in x for x in m)
    monkeypatch.setattr(M, "load_state", lambda tag: M.BASE.load_state(min(tag, "2026-12-15")))      # the release's ratings (its last state), for size only
    for (p, _, _), g in zip(now, games):
        q = ps(g)[0]
        assert 0 < np.abs(p - q).max() < 0.05                                # a refit moves a forecast a little, never turns it round


def test_no_forecast_from_a_state_that_may_hold_the_game():
    assert "ratings through 2025-12-31" in ps(dict(LMP, scheduled_start="2026-12-15"))[1]
    assert "ratings through 2026-12-15" in ps(dict(LMP, scheduled_start="2026-12-16"))[1]
    assert "ratings through 2026-12-15" in ps(dict(LMP, scheduled_start="2026-12-20"))[1]
    assert "ratings through 2026-12-20" in ps(dict(LMP, scheduled_start="2026-12-21"))[1]
    assert "ratings through 2025-12-31" in ps(LMP, as_of="2026-12-01")[1]
    assert M.predict(dict(MLB, scheduled_start="2023-05-01"), CS)[0]["p"] is None


def test_nothing_in_the_refit_is_later_than_the_training_cutoff():
    assert sorted(p.name[6:-8] for p in (FREE / "state").glob("state_*.json.gz")) == TAGS
    for t in TAGS:
        end = min(date.fromisoformat(t), LAST).toordinal()
        S = M.load_state(t)
        days = [x["last_day"] for c in S["comps"].values() for x in c["teams"].values()]
        assert max(days) <= end and S["through"][:10] <= t
        with gzip.open(FREE / f"params/mlb_state_{t}.json.gz", "rt", encoding="utf8") as fp:
            q = json.load(fp)["pitchers"]
        assert max(int(x[-1]) for x in q.values()) <= int(t[:4])
    assert max(days) == LAST.toordinal()                                      # the games of the last day are in
    assert not (FREE / "params/refresh_state.json.gz").exists()
    final = Path.home() / "sports_swarm_20261223/data/baseball/final_training"
    if (final / "games.csv.gz").exists():                                     # research machine: the table the refit was made from
        import pandas as pd
        d = pd.read_csv(final / "games.csv.gz", usecols=["comp", "date", "source"], dtype=str)
        assert d.date.max() == str(LAST) and d.source.notna().all()
        y = d[d.comp.str.contains("Chinese Professional|CPBL")].date.str[:4]
        assert len(y) and not set(y) & {"2012", "2013", "2014", "2020", "2021", "2022"}
        assert len(pd.read_csv(final / "after_cutoff.csv.gz")) == 0


def test_the_weekly_refresh_says_it_has_no_permitted_source():
    r = subprocess.run([sys.executable, str(FREE / "refresh_winter.py")], capture_output=True, text=True)
    assert r.returncode != 0 and "no permitted source" in r.stderr
    assert not hasattr(M, "use_refresh")


def test_a_forecast_says_how_old_the_ratings_of_its_league_are():
    assert "newest result on file in this league: 2026-12-20, 7 days before the game" in ps(LMP)[1]
    assert "newest result on file in this league: 2026-12-13, 14 days before the game" in ps(dict(LMP, competition="Australian Baseball League", home="Sydney Blue Sox", away="Perth Heat"))[1]


def test_leagues_with_their_own_pool_are_not_forecast_and_not_in_the_ratings():
    for c, h, a in (("NCAA Division I baseball", "Vanderbilt", "Tennessee"), ("Liga Profesional de Beisbol Colombiano", "Caimanes de Barranquilla", "Vaqueros de Monteria"), ("Serie Nacional de Beisbol (Cuba)", "Industriales", "Granma")):
        r = M.predict(dict(LMP, competition=c, home=h, away=a), CS)
        assert all(x["p"] is None for x in r), r[0]["basis"]
    assert not {"NCAA Division I baseball", "Liga Profesional de Beisbol Colombiano", "Serie Nacional de Beisbol (Cuba)", "WBSC Premier12"} & set(M.load_state(TAGS[-1])["comps"])
