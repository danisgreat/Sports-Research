import math

import pytest

from ml.boost import travel as T

NY = T.Place(40.71, -74.01, 10, "America/New_York", "New York")
LA = T.Place(34.05, -118.24, 90, "America/Los_Angeles", "Los Angeles")
DEN = T.Place(39.74, -104.98, 1636, "America/Denver", "Denver")
SYD = T.Place(-33.87, 151.21, 50, "Australia/Sydney", "Sydney")
AKL = T.Place(-36.85, 174.76, 20, "Pacific/Auckland", "Auckland")
D = 739_000


def test_distance_and_short_way_round():
    assert T.km(NY, LA) == pytest.approx(3936, rel=0.01)
    assert T.km(SYD, AKL) == pytest.approx(2156, rel=0.01)
    assert T.km(NY, NY) == 0
    assert abs(T.shift(AKL, LA, D)) <= 12


def test_five_location_path_adds_every_leg():
    x = T.load([(D - 6, NY), (D - 4, DEN), (D - 2, LA)], NY, D, NY)
    assert x["km_five"] == pytest.approx(T.km(NY, DEN) + T.km(DEN, LA) + T.km(LA, NY))
    assert x["km_last"] == pytest.approx(T.km(LA, NY))
    assert (x["places"], x["away_run"], x["clock"], x["clock_east"], x["clock_home"]) == (3, 0, 3, 3, 0)


def test_only_the_last_five_locations_count():
    old = [(D - 20 + i, LA if i % 2 else NY) for i in range(8)]
    five = [(D - 10 + 2 * i, DEN) for i in range(5)]
    assert T.load(old + five, DEN, D, DEN)["km_five"] == 0


def test_long_gap_sends_the_team_home_and_off_season_clears():
    x = T.load([(D - 8, LA)], DEN, D, NY)
    assert x["km_last"] == pytest.approx(T.km(NY, DEN))
    assert x["km_five"] == pytest.approx(T.km(LA, NY) + T.km(NY, DEN))
    y = T.load([(D - 60, LA)], DEN, D, NY)
    assert y["km_five"] == pytest.approx(T.km(NY, DEN)) and y["places"] == 1


def test_altitude_up_and_down():
    up = T.load([(D - 3, NY)], DEN, D, NY)
    assert up["climb"] == up["climb_recent"] == 1626 and up["drop"] == 0
    stayed = T.load([(D - 4, DEN), (D - 2, DEN)], DEN, D, NY)
    assert stayed["climb"] == 1626 and stayed["climb_recent"] == 0
    assert T.load([(D - 3, DEN)], NY, D, DEN)["drop"] == 1626


def test_future_or_unordered_stops_are_refused():
    with pytest.raises(ValueError):
        T.load([(D, NY)], NY, D, NY)
    with pytest.raises(ValueError):
        T.load([(D - 2, NY), (D - 4, NY)], NY, D, NY)


def test_places_table_and_team_moves():
    assert T.find("Basketball", "team", "denver nuggets").alt > 1500
    assert T.find("American Football", "team", "LV", "2018-10-01").city == "Oakland"
    assert T.find("American Football", "team", "LV", "2024-10-01").city == "Las Vegas"
    assert T.find("Soccer", "team:BO", "Club Bolívar").alt > 3500
    assert T.find("Basketball", "team", "Nobody") is None
    assert all(math.isfinite(p.alt) for v in T._table().values() for _, _, p in v)
