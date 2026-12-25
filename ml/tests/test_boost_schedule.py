import csv

import pytest

from ml.boost import predict_message, schedule
from ml.boost.context import prepare


@pytest.fixture
def small(tmp_path, monkeypatch):
    monkeypatch.setattr(schedule, "TABLE", tmp_path / "s.csv")
    schedule.table.cache_clear()
    schedule.unclear.cache_clear()
    raw = tmp_path / "in.csv"
    rows = [("Basketball", "NBA", "2026-12-18", "Denver Nuggets", "Utah Jazz", 0), ("Basketball", "NBA", "2026-12-20", "Boston Celtics", "Denver Nuggets", 0),
            ("Basketball", "NBA", "2026-12-21", "Boston Celtics", "Utah Jazz", 0)]
    with open(raw, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(schedule.FIELDS); w.writerows(rows)
    assert schedule.add([raw]) == 3 and schedule.add([raw]) == 3  # adding twice stores once
    yield raw
    schedule.table.cache_clear()
    schedule.unclear.cache_clear()


def game(start, **kw):
    return dict(sport="Basketball", competition="NBA", home="Boston Celtics", away="Denver Nuggets", scheduled_start=start, **kw)


def test_aedt_request_uses_the_us_date():
    assert schedule.local_start(game("2026-12-23T11:30:00+11:00"))[:10] == "2026-12-22"
    assert schedule.local_start(dict(competition="NBL", scheduled_start="2026-12-23T19:30:00+11:00"))[:10] == "2026-12-23"
    assert schedule.local_start(dict(competition="England: Premier League", scheduled_start="2026-12-23T07:00:00+11:00"))[:10] == "2026-12-22"
    assert schedule.local_start(dict(competition="NBA", scheduled_start="2026-12-23")) is None


def test_last_game_before_the_day_and_never_the_day_itself(small):
    g, notes = schedule.fill(game("2026-12-21T19:30:00-05:00"))
    assert (g["home_last_played"], g["away_last_played"]) == ("2026-12-20", "2026-12-20")
    assert len(notes) == 2 and "Denver Nuggets" in notes[1]
    g, _ = schedule.fill(game("2026-12-22T19:30:00-05:00"))
    assert (g["home_last_played"], g["away_last_played"]) == ("2026-12-21", "2026-12-20")


def test_old_table_is_reported_not_trusted(small):
    g, notes = schedule.fill(game("2026-12-28T19:30:00-05:00"))
    assert "home_last_played" not in g and "not known" in notes[0]


def test_owner_rest_line_wins(small):
    base = game("2026-12-22T19:30:00-05:00")
    p, *_ = prepare(base | {"info": {"rest": ["Celtics 0 (back-to-back); Nuggets 2"]}})
    g, _ = schedule.fill(p)
    assert (g["home_last_played"], g["away_last_played"]) == ("2026-12-21", "2026-12-19") and "home_rest_days" not in g
    p, *_ = prepare(base | {"info": {"rest": ["Denver Nuggets = 2026-12-17"]}})
    assert schedule.fill(p)[0]["away_last_played"] == "2026-12-17"


def test_same_tip_off_same_forecast_in_any_time_zone():
    ask = """Upcoming Basketball Game: Cleveland Cavaliers @ Oklahoma City Thunder, NBA,
Estimated Game Time Start: Thu, 17 December 2026, 11:00 AM AEDT
Oklahoma City Thunder -1.5
Cleveland Cavaliers +1.5
"""
    r = predict_message(ask)[0]
    assert not r["error"], r["error"]
    p = {x["side"]: x["p"] for x in r["rows"] if x["family"] == "HANDICAP"}
    assert p["HOME"] == pytest.approx(0.7078, abs=0.002)  # Cleveland on a back-to-back; 0.667 when the AEDT date was used


def test_a_club_under_two_spellings_has_no_known_last_game(tmp_path, monkeypatch):
    monkeypatch.setattr(schedule, "TABLE", tmp_path / "s.csv")
    schedule.table.cache_clear(); schedule.unclear.cache_clear()
    raw = tmp_path / "in.csv"
    rows = [("Basketball", "X", "2026-12-14", "Rostock Seawolves", "Valencia", 0), ("Basketball", "X", "2026-12-14", "Oslo Elks", "Bergen", 0), ("Basketball", "X", "2026-12-20", "Rostock", "Valencia", 0)]
    with open(raw, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(schedule.FIELDS); w.writerows(rows)
    schedule.add([raw])
    assert schedule.team_rows("Basketball", "Rostock Seawolves") == [] and len(schedule.team_rows("Basketball", "Oslo Elks")) == 1
    assert len(schedule.team_rows("Basketball", "Valencia")) == 2 and len(schedule.team_rows("Basketball", "Rostock")) == 1
    schedule.table.cache_clear(); schedule.unclear.cache_clear()


def test_men_and_women_of_one_country_are_kept_apart(tmp_path, monkeypatch):
    monkeypatch.setattr(schedule, "TABLE", tmp_path / "s.csv")
    schedule.table.cache_clear(); schedule.unclear.cache_clear()
    raw = tmp_path / "in.csv"
    rows = [("Cricket", "ICC Women's Championship", "2026-12-20", "New Zealand", "Bangladesh", 0), ("Cricket", "ODI Series", "2026-12-17", "New Zealand", "India", 0)]
    with open(raw, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(schedule.FIELDS); w.writerows(rows)
    schedule.add([raw])
    ask = lambda comp: schedule.fill(dict(sport="Cricket", competition=comp, home="New Zealand", away="Peru", scheduled_start="2026-12-22T10:00:00+11:00"))[0]["home_last_played"]
    assert ask("Women's ODI") == "2026-12-20" and ask("ODI Series") == "2026-12-17"
    schedule.table.cache_clear(); schedule.unclear.cache_clear()
