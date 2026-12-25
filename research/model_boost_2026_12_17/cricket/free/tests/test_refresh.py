"""The newer ratings (params/refresh.json), on unless CRICKET_REFRESH=0. Run from the project root:
    python -m pytest -q research/model_boost_2026_12_17/cricket/free/tests/test_refresh.py"""
import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from ml import boost  # noqa: E402

FREE = boost.MODELS / "cricket" / "free"
MOD = boost.model("Cricket", "free")
with boost._folder(FREE):
    NEW = MOD.refresh()
CUT = date.fromisoformat(NEW["cutoff"])
ROW = dict(family="TEAM_TOTAL", period="FIRST_INNINGS_SYDNEY_SIXERS", endpoint="SCHEDULED_20_OVERS_OR_ALL_OUT", side="OVER", line="160.5",
           request_excerpt="Sydney Sixers 1st Innings Runs at the end of over 20: Over 160.5")
TEN = dict(ROW, family="PERIOD", period="FIRST_INNINGS_SYDNEY_SIXERS_OVER_10", endpoint="END_OF_COMPLETED_OVER_10", line="78.5",
           request_excerpt="Sydney Sixers 1st Innings Runs at the end of over 10: Over 78.5")


def ask(day, **k):
    g = {"sport": "Cricket", "competition": "Big Bash League", "home": "Sydney Sixers", "away": "Perth Scorchers", "venue": "Sydney Cricket Ground", "city": "Sydney"}
    if day:
        g["scheduled_start"] = f"{day}T19:15:00+11:00"
    with boost._folder(FREE):
        return MOD.predict(g, [ROW, TEN], **k)


def both(monkeypatch, day, **k):
    monkeypatch.setattr(MOD, "USE_REFRESH", False)
    old = ask(day, **k)
    monkeypatch.setattr(MOD, "USE_REFRESH", True)
    return old, ask(day, **k)


@pytest.mark.parametrize("value, through", [(None, CUT), ("1", CUT), ("0", date(2026, 12, 15))])
def test_on_by_default_and_the_switch_turns_it_off(value, through):
    """In a fresh process each time, so the real environment variable is what is tested."""
    env = {k: v for k, v in os.environ.items() if k != "CRICKET_REFRESH"} | ({} if value is None else {"CRICKET_REFRESH": value})
    code = ("import sys; sys.path.insert(0, 'research/model_boost_2026_12_17/cricket/free/tests'); import test_refresh as T; from datetime import timedelta\n"
            "r = T.ask(T.CUT + timedelta(days=4)); print(T.MOD.USE_REFRESH, all(x['p'] is not None for x in r), r[0]['basis'])")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf8", timeout=300)
    assert out.returncode == 0, out.stderr[-500:]
    assert out.stdout.startswith(f"{value != '0'} True ") and f"ratings through {through}" in out.stdout


def test_a_game_never_sees_its_own_day_or_later(monkeypatch):
    for d in (date(2026, 12, 16), CUT - timedelta(days=1), CUT):
        old, new = both(monkeypatch, d)
        assert [r["p"] for r in old] == [r["p"] for r in new] and "ratings through 2026-12-15" in new[0]["basis"]
    old, new = both(monkeypatch, CUT + timedelta(days=4), as_of=str(CUT))
    assert [r["p"] for r in old] == [r["p"] for r in new]


def test_later_games_use_it_and_say_so(monkeypatch):
    for day in (CUT + timedelta(days=1), CUT + timedelta(days=4), None):
        old, new = both(monkeypatch, day)
        assert f"ratings through {CUT}" in new[0]["basis"]
        assert all(a["p"] != b["p"] and abs(a["p"] - b["p"]) < 0.15 for a, b in zip(old, new))
    assert f"results since {CUT}" in ask(CUT + timedelta(days=4))[0]["info_missing"]
    assert not any("since" in m for m in ask(CUT + timedelta(days=1))[0]["info_missing"])


@pytest.mark.parametrize("day", ["2026-12-15", "2026-12-01"])
def test_the_saved_state_still_refuses_what_it_already_holds(monkeypatch, day):
    for r in both(monkeypatch, day):
        assert all(x["p"] is None for x in r)


def test_the_refresh_only_adds_results():
    with boost._folder(FREE):
        _, old = MOD.BASE.committed()
    assert set(old["team"]) <= set(NEW["state"]["team"]) and CUT > date(2026, 12, 15)
    assert max(v["last"] for v in NEW["state"]["team"].values()) <= CUT.toordinal()
    assert all(NEW["state"]["team"][k]["last"] >= v["last"] for k, v in old["team"].items())
