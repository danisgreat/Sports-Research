"""A start time that is a few hours out must not turn the game itself into each side's previous game."""
from datetime import date, timedelta

import pytest

from ml.boost import schedule as S

DAY = date(2026, 12, 20)


@pytest.fixture
def games(monkeypatch):
    def rows(sport, name, competition=""):
        return {"A": [(DAY - timedelta(days=8), "A", False), (DAY, "A", False)], "B": [(DAY - timedelta(days=5), "C", False), (DAY, "A", False)],
                "D": [(DAY - timedelta(days=1), "D", False)]}[name]
    monkeypatch.setattr(S, "team_rows", rows)
    monkeypatch.setattr(S, "table", lambda: ({}, {s: DAY for s in ("Soccer", "Basketball", "Rugby Union")}))
    return lambda sport, home, away: S.fill(dict(sport=sport, competition="x", home=home, away=away, scheduled_start=(DAY + timedelta(days=1)).isoformat()))


def test_the_game_itself_is_not_the_previous_game(games):
    out, notes = games("Soccer", "A", "B")
    assert (out["home_last_played"], out["away_last_played"]) == ("2026-12-12", "2026-12-15")
    assert any("read as this game" in n for n in notes)


def test_a_different_opponent_is_a_real_earlier_game(games):
    out, notes = games("Soccer", "A", "D")
    assert (out["home_last_played"], out["away_last_played"]) == ("2026-12-20", "2026-12-19")
    assert not any("read as this game" in n for n in notes)


def test_a_series_is_left_alone(games):
    out, _ = games("Basketball", "A", "B")
    assert (out["home_last_played"], out["away_last_played"]) == ("2026-12-20", "2026-12-20")
