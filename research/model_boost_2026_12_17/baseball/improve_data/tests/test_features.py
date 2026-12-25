"""Portable helpers of improve_data/features.py (no private data needed)."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import features as FX  # noqa: E402


def test_wind_components_axis():
    # wind FROM the south (180) blows TOWARD north (0): out to CF for a park whose CF bearing is 0
    o, i, c = FX.wind_components(10, 180, 0)
    assert math.isclose(o, 10, abs_tol=1e-9) and i == 0 and math.isclose(c, 0, abs_tol=1e-9)
    o, i, c = FX.wind_components(10, 0, 0)  # from the north: blowing in
    assert o == 0 and math.isclose(i, 10, abs_tol=1e-9)
    o, i, c = FX.wind_components(10, 270, 0)  # from the west: pure crosswind
    assert o < 1e-9 and i < 1e-9 and math.isclose(c, 10, abs_tol=1e-9)
    assert all(math.isnan(v) for v in FX.wind_components(10, 180, None))


def test_statsapi_wind():
    assert FX.statsapi_wind("19 mph, Out To CF") == (19.0, "tocf")
    assert FX.statsapi_wind("7 mph, In From LF") == (7.0, "fromlf")
    assert FX.statsapi_wind("0 mph, None") == (0.0, None)
    assert FX.statsapi_wind(None) == (None, None)
    assert FX.retro_wind("tocf", 10) == (10.0, 0.0, 0.0)
    assert FX.retro_wind("fromlf", 10) == (0.0, 7.0, 0.0)


def test_parse_weather_info():
    w = FX.parse_weather_info("12C, wind 15 km/h out to centre")
    assert abs(w["temp_f"] - 53.6) < 0.01 and abs(w["wind_out_mph"] - 15 / 1.609) < 0.01 and w["wind_in_mph"] == 0
    w = FX.parse_weather_info("75F, wind 10 mph in from left")
    assert w["temp_f"] == 75 and w["wind_in_mph"] == 7.0
    w = FX.parse_weather_info("roof closed")
    assert w["roof_closed"] and w["temp_f"] == 72 and w["wind_out_mph"] == 0


def test_loaders_never_break():
    for f in (FX.load_probables, FX.load_pregame_weather, FX.load_opening_times, FX.load_extra_games,
              FX.load_asia_starters):
        d = f()
        assert d is not None and len(d.columns) > 0
