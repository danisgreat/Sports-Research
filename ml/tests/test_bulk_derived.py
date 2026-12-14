"""Offline tests for the derived statistics (made-up games)."""
import datetime as dt

import pandas as pd

from ml.bulk import derived as D


def _games():
    rows = [("2026-01-01", "g1", "A", "B", 10, 0), ("2026-01-03", "g2", "B", "A", 2, 4),
            ("2026-01-03", "g3", "C", "D", 1, 1), ("2026-01-05", "g4", "A", "C", 0, 30)]
    return pd.DataFrame([dict(competition="X/L", season="2026", game_id=g, home=h, away=a, date=dt.date.fromisoformat(d),
                              hs=x, as_=y, final_home=x, final_away=y, neutral=False) for d, g, h, a, x, y in rows])


def test_features_use_only_earlier_dates():
    f = D.features(_games(), D.SPORTS["rugby_league"]).set_index(["game_id", "team"])
    assert f.loc[("g1", "A"), "games_prior"] == 0
    assert f.loc[("g2", "A"), "for_avg"] == 10 and f.loc[("g2", "A"), "rest_days"] == 2
    last = f.loc[("g4", "A")]
    assert last["games_prior"] == 2 and last["for_avg"] == 7 and last["against_avg"] == 1
    changed = _games()
    changed.loc[3, ["hs", "as_", "final_home", "final_away"]] = [99, 0, 99, 0]
    g = D.features(changed, D.SPORTS["rugby_league"]).set_index(["game_id", "team"])
    pre = [c for c in f.columns if not c.startswith("result_")]
    pd.testing.assert_series_equal(f.loc[("g4", "A"), pre], g.loc[("g4", "A"), pre])       # a result never feeds its own row


def test_hold_probability_known_points():
    assert abs(D.hold_probability(0.5) - 0.5) < 1e-12
    assert abs(D.hold_probability(0.6) - 0.7357) < 1e-3


def test_saving_a_table_never_deletes_one_with_a_longer_name(tmp_path):
    df = pd.DataFrame({"a": [1]})
    D.save(df, "X_GAME_FEATURES", tmp_path)
    D.save(df, "X_GAME", tmp_path)
    assert sorted(p.name for p in tmp_path.glob("*.csv")) == ["X_GAME.csv", "X_GAME_FEATURES.csv"]


def test_private_clock_minutes():
    from ml.bulk import derived_private as P
    assert list(P.clock_to_minutes(pd.Series(["00:17:11", "01:00:00"]))) == [17 + 11 / 60, 60.0]
    assert list(P.clock_to_minutes(pd.Series(["17:30"]))) == [17.5]
