"""Interface tests for improve_data/features.py (no network; private tables optional)."""
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import features as FX  # noqa: E402


def test_columns_stable():
    W = FX.weather_table()
    assert list(W.columns)[:len(FX.WEATHER_COLS)] == FX.WEATHER_COLS
    T = FX.teamlist_table()
    assert list(T.columns) == FX.TEAMLIST_COLS


def test_lineup_table_columns_and_no_lookahead():
    L = FX.lineup_table(pools=["ORIGIN"])
    assert list(L.columns) == FX.LINEUP_COLS
    if len(L):
        # a team's first game in the table has no history
        assert L.home_n_hist.min() == 0 or L.away_n_hist.min() == 0


def test_info_weather():
    w = FX.info_weather("Weather: rain, ground wet, 12C, wind 20 km/h")
    assert w["game_wet"] == 1.0 and w["ko_temp"] == 12.0 and w["ko_wspd"] == 20.0
    assert FX.info_weather("fine and dry")["game_wet"] == 0.0
    assert math.isnan(FX.info_weather(None)["game_wet"])
    assert FX.info_weather(["wind 10 knots"])["ko_wspd"] == 18.52


def test_lineup_from_names():
    hist = [["A B", "C D", "E F"]] * 5
    r = FX.lineup_from_names(hist, ["A B", "C D", "X Y"])
    assert r["out_reg"] == 1.0 and r["cont17"] == 2.0


def test_info_weather_pre_wet():
    assert FX.info_weather("showers, ground heavy")["pre_wet"] == 1.0
    assert FX.info_weather("fine")["pre_wet"] == 0.0
