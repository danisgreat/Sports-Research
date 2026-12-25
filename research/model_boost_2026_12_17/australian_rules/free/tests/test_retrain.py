"""Checks of the full refit of 23 Dec 2026 and of its training cutoff, 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z. Run with pytest."""
import datetime as dt
import importlib.util
import json
import os

import numpy as np

FREE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_s = importlib.util.spec_from_file_location("predict_free_afl_retrain_test", os.path.join(FREE, "predict_free.py"))
M = importlib.util.module_from_spec(_s)
_s.loader.exec_module(M)
CS = [dict(label="A", family="WINNER", side="HOME", line=None), dict(label="B", family="HANDICAP", side="HOME", line="-6.5"), dict(label="C", family="TOTAL", side="OVER", line="165.5"),
      dict(label="D", family="TOTAL", side="OVER", line="75.5")]
AFL = dict(sport="Australian rules", competition="AFL", home="Collingwood", away="Carlton", scheduled_start="2027-03-20T08:30:00+00:00")
AFLW = dict(AFL, competition="AFLW", home="North Melbourne", away="Melbourne", scheduled_start="2027-08-14T05:00:00+00:00")
LAST = {"AFL": dt.date(2026, 9, 26), "AFLW": dt.date(2026, 11, 27)}
FIT = json.load(open(os.path.join(FREE, "params", "model_cutoff_20261222.json"), encoding="utf8"))


def test_the_refit_is_served_and_names_its_cutoff():
    release = json.load(open(os.path.join(M.SPORT, "params", "model_2026_12_15.json"), encoding="utf8"))
    for g in (AFL, AFLW):
        r = M.predict(dict(g), CS)
        assert all("results known by 22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z)" in x["basis"] for x in r)
        now = np.array([x["p"] for x in r])
        M._C["fit"] = release
        try:
            old = np.array([x["p"] for x in M.predict(dict(g), CS)])
        finally:
            M._C["fit"] = FIT
        assert np.abs(now - old).max() < 0.002                      # no game was added since the release, so the refit must agree with it
        assert np.array_equal(now, [x["p"] for x in M.predict(dict(g), CS)])


def test_nothing_in_the_refit_is_later_than_the_training_cutoff():
    assert FIT["as_of"] == "2026-12-22" and FIT["built"]["cutoff"] == dict(aedt="22 December 2026, 12:00 AM AEDT", utc="2026-12-21T13:00Z")
    assert M.STATE_DAY == dt.date(2026, 12, 21).toordinal()
    for c, end in LAST.items():
        k = FIT["comps"][c]
        assert k["last_day"] == end.toordinal() and max(t[2] for t in k["teams"].values()) == end.toordinal()
        assert max(d for t in k["familiarity"].values() for v in t.values() for d in v) == end.toordinal()
    st = json.load(open(os.path.join(M.SPORT, "improve_model", "params", "aflw_rating_state_2026_12_15.json"), encoding="utf8"))
    assert max(t["last"] for t in st["teams"].values()) == LAST["AFLW"].toordinal()
    table = os.path.join(os.path.expanduser("~"), "sports_swarm_20261223", "data", "australian_rules", "final_training")
    if os.path.exists(os.path.join(table, "games.csv.gz")):         # research machine: the table the refit was made from
        import pandas as pd
        d = pd.read_csv(os.path.join(table, "games.csv.gz"), usecols=["comp", "date", "source"], dtype=str)
        assert d[d.comp.isin(list(LAST))].groupby("comp").date.max().to_dict() == {c: str(v) for c, v in LAST.items()} and d.source.notna().all()
        assert d.date.max() < "2026-12-22" and set(d.comp) - set(LAST) == {"VFL", "SANFL", "WAFL", "TSL", "VFLW", "SANFLW", "WAFLW", "QAFLW", "NTFLW"}
        assert len(pd.read_csv(os.path.join(table, "after_cutoff.csv.gz"))) == 0


def test_a_game_before_the_cutoff_is_not_forecast_from_the_refit():
    for day in ("2026-09-26T04:30:00+00:00", "2026-12-20T04:30:00+00:00"):
        r = M.predict(dict(AFL, scheduled_start=day), CS)[0]
        assert r["p"] is None or "results known by" not in r["basis"]


STATE = json.load(open(os.path.join(FREE, "params", "state_leagues_20261222.json"), encoding="utf8"))
VFL = dict(AFL, competition="VFL", home="Geelong", away="Gold Coast", scheduled_start="2027-05-01T04:00:00+00:00")


def test_state_leagues_have_their_own_ratings():
    """Clubs that share a name with an AFL club must not share its rating, and the state fit holds nothing later than the cutoff."""
    assert set(STATE["comps"]) == {"VFL", "SANFL", "WAFL"} and STATE["gbm"]["models"] is None and STATE["as_of"] == "2026-12-22"
    for c, k in STATE["comps"].items():
        assert max(t[2] for t in k["teams"].values()) == k["last_day"] < dt.date(2026, 12, 21).toordinal()
        for t, v in k["teams"].items():
            assert t not in FIT["comps"]["AFL"]["teams"] or v[:2] != FIT["comps"]["AFL"]["teams"][t][:2]
    for comp, h, a in (("VFL", "Geelong", "Gold Coast"), ("SANFL", "Port Adelaide", "Adelaide"), ("VFL", "Box Hill Hawks", "Casey Demons"), ("WAFL", "West Coast Eagles", "Peel Thunder")):
        r = M.predict(dict(VFL, competition=comp, home=h, away=a), CS)
        assert all(0 < x["p"] < 1 and f"{comp} score model with its own ratings" in x["basis"] and "pulled back for a new season" in x["basis"] for x in r)
        assert 100 < r[2]["mean"] < 220
    p, q = (M.predict(dict(VFL, competition=c), CS)[1]["p"] for c in ("VFL", "AFL"))
    assert abs(p - q) > 0.01
    before = M.predict(dict(AFL), CS)
    M._C["state"], keep = dict(STATE, comps={}), M._C["state"]      # the AFL never reads the state leagues
    try:
        assert M.predict(dict(AFL), CS) == before
    finally:
        M._C["state"] = keep


def test_state_league_requests_that_are_refused():
    for g in (dict(competition="SANFLW"), dict(competition="VFLW"), dict(competition="VFL Women"), dict(competition="WAFL Reserves"), dict(competition="NTFL"), dict(competition="TSL"), dict(home="Fitzroy"),
              dict(home="Aspley"), dict(competition="SANFL"), dict(scheduled_start="2026-06-06T04:00:00+00:00")):
        r = M.predict(dict(VFL, **g), CS)
        assert all(x["p"] is None and x["basis"].startswith("refused") for x in r), g
        assert M.joint(dict(VFL, **g)) is None
