"""The full retrain (params/retrain.json) and the owner's training cutoff, 22 Dec 2026 12:00 AM AEDT = 2026-12-21T13:00Z. Run from the project root:
    python -m pytest -q research/model_boost_2026_12_17/cricket/free/tests/test_retrain.py"""
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
from ml import boost  # noqa: E402
import test_refresh as TR  # noqa: E402

FREE, MOD = TR.FREE, TR.MOD
UTC = datetime(2026, 12, 21, 13, tzinfo=timezone.utc)
CUT = {"aedt": "2026-12-22T00:00:00+11:00", "utc": "2026-12-21T13:00:00Z"}
NEW = json.loads((FREE / "params" / "retrain.json").read_text(encoding="utf8"))
TABLE = Path(os.environ.get("CRICKET_FINAL_TRAINING") or next((p / "data" / "cricket" / "final_training" for p in ROOT.parents if (p / "data" / "cricket" / "final_training").exists()), ROOT / "none"))


def ask(start, **k):
    g = {"sport": "Cricket", "competition": "Big Bash League", "home": "Sydney Sixers", "away": "Perth Scorchers", "venue": "Sydney Cricket Ground", "city": "Sydney", "scheduled_start": start}
    with boost._folder(FREE):
        return MOD.predict(g, [TR.ROW, TR.TEN], **k)


def test_the_cutoff_is_the_owners_in_both_time_zones():
    assert datetime.fromisoformat(CUT["aedt"]) == UTC == MOD.TRAINED_TO
    for f in ("retrain.json", "refresh.json"):
        d = json.loads((FREE / "params" / f).read_text(encoding="utf8"))
        assert d["training_cutoff"] == CUT and d["cutoff"] == "2026-12-21"
    assert "22 Dec 2026 12:00 AM AEDT = 2026-12-21T13:00Z" in ask("2026-12-26T19:15:00+11:00")[0]["basis"]


def test_nothing_in_the_shipped_state_is_later_than_the_cutoff():
    last = date(2026, 12, 21).toordinal()                       # its five matches of 21 December were all over by 13:00 UTC
    assert max(v["last"] for v in NEW["state"]["team"].values()) == last
    seasons = [v[0] for t in NEW["free"]["targets"].values() if t.get("state") for v in t["state"]["season"].values()]
    assert seasons and max(seasons) <= last


@pytest.mark.skipif(not (TABLE / "training_table.parquet").exists(), reason="the training table is not on this computer")
def test_no_training_row_is_later_than_the_cutoff_and_none_holds_a_price():
    import pandas as pd
    t = pd.read_parquet(TABLE / "training_table.parquet")
    assert t.date.max() <= pd.Timestamp("2026-12-21")
    s = pd.read_csv(TABLE / "last_days_start_times.csv", dtype=str)
    over = pd.to_datetime(s.start_utc, utc=True) + pd.to_timedelta(s.hours.astype(float), unit="h")
    assert set(t.match_id[t.date >= "2026-12-20"].astype(str)) <= set(s.match_id[over <= UTC])
    assert t.source.notna().all() and not t.source.str.contains("flashscore", case=False).any()
    assert not [c for c in t.columns if re.search(r"odds|price|bookmak|closing|market|_line$|^line", c)]


@pytest.mark.parametrize("start, new", [("2026-12-21T12:59:00Z", False), ("2026-12-21T13:00:00Z", True), ("2026-12-21T23:59:00+11:00", False), ("2026-12-22T00:00:00+11:00", True),
                                        ("2026-12-21T18:30:00+04:00", True), ("2026-12-21", False), ("2026-12-22", True)])
def test_a_game_before_the_cutoff_never_meets_the_retrained_files(start, new):
    r = ask(start)[0]
    assert r["p"] is not None and (MOD.VERSION_NEW in r["basis"]) == new and ("ratings through 2026-12-15" in r["basis"]) == (not new)


def test_the_switch_goes_back_to_the_models_of_17_december(monkeypatch):
    a = ask("2026-12-26T19:15:00+11:00")
    monkeypatch.setattr(MOD, "USE_RETRAIN", False)
    b = ask("2026-12-26T19:15:00+11:00")
    assert MOD.VERSION in b[0]["basis"] and "ratings through 2026-12-21" in b[0]["basis"]
    assert all(x["p"] != y["p"] and abs(x["p"] - y["p"]) < 0.08 for x, y in zip(a, b))


def test_the_retrain_covers_every_target_of_the_old_model():
    with boost._folder(FREE):
        old = MOD.BASE.committed()[0]
    assert set(NEW["model"]["targets"]) == set(old["targets"]) and set(NEW["free"]["targets"]) == set(MOD.params()["targets"])
    assert all(NEW["model"]["targets"][k]["rows"] > 0.99 * v["rows"] and NEW["model"]["targets"][k]["cols"] == v["cols"] for k, v in old["targets"].items())


def test_the_vijay_hazare_trophy_stays_refused_although_its_results_are_in_the_table():
    g = dict(sport="Cricket", competition="Vijay Hazare Trophy", home="Mumbai", away="Baroda", overs=50, scheduled_start="2026-12-26T09:00:00+05:30")
    row = dict(family="TEAM_TOTAL", period="FIRST_INNINGS_MUMBAI", endpoint="SCHEDULED_50_OVERS_OR_ALL_OUT", side="OVER", line="260.5", request_excerpt="Mumbai 1st Innings Runs at the end of over 50: Over 260.5")
    with boost._folder(FREE):
        r = MOD.predict(g, [row])[0]
    assert r["p"] is None and "failed its serving test" in r["basis"]


def test_nothing_shipped_comes_from_flashscore():
    for p in (FREE / "params").glob("*.json"):
        assert "flashscore" not in p.read_text(encoding="utf8").lower(), p.name
