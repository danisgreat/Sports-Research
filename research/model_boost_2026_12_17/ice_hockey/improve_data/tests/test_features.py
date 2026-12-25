import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import features as F  # noqa: E402


def sched():
    return pd.DataFrame([
        dict(comp="NHL", date="2026-12-01", ts=1, home="Boston Bruins", away="Vancouver Canucks"),
        dict(comp="NHL", date="2026-12-02", ts=2, home="New York Rangers", away="Vancouver Canucks"),
        dict(comp="NHL", date="2026-12-04", ts=3, home="Vancouver Canucks", away="Boston Bruins"),
        dict(comp="KHL", date="2026-12-04", ts=3, home="Vladivostok", away="SKA St. Petersburg"),
        dict(comp="KHL", date="2026-12-06", ts=4, home="Khabarovsk", away="SKA St. Petersburg"),
    ])


def test_schedule_features_values():
    f = F.schedule_features(sched())
    assert np.isnan(f.rest_a.iloc[0]) and f.trip_a.iloc[0] == 1
    assert f.rest_a.iloc[1] == 1 and f.b2b_a.iloc[1] == 1 and f.trip_a.iloc[1] == 2
    assert 250 < f.km_a.iloc[1] < 400            # Boston -> New York
    assert f.rest_h.iloc[2] == 2 and f.stand_h.iloc[2] == 1 and f.g4_h.iloc[2] == 3
    # New York -> Vancouver: offsets from the installed tz database (BC's permanent UTC-7 from Nov 2026 included)
    assert f.tz_h.iloc[2] == F._offset_hours("America/Vancouver", "2026-12-04") - F._offset_hours("America/New_York", "2026-12-04") < 0
    assert f.km_a.iloc[4] > 0 and f.tz_a.iloc[4] == 0  # Vladivostok -> Khabarovsk, same zone
    assert f.dist_km.iloc[3] > 6000


def test_request_matches_batch():
    s = sched()
    r = F.request_schedule_features("NHL", "Vancouver Canucks", "Boston Bruins", "2026-12-04", s.iloc[:2])
    b = F.schedule_features(s).iloc[2]
    for k in ("rest_h", "km_h", "tz_h", "g4_h", "rest_a", "km_a", "trip_a"):
        assert (r[k] is None and np.isnan(b[k])) or abs(r[k] - b[k]) < 1e-9, k


def test_no_future_leak():
    s = sched()
    f1 = F.schedule_features(s.iloc[:3])
    f2 = F.schedule_features(s)
    pd.testing.assert_frame_equal(f1, f2.iloc[:3])


def test_match_goalie():
    c = ["Alexandar Georgiev", "Ivan Prosvetov", "Jake Allen"]
    assert F.match_goalie("Alexander Georgiev", c) == "Alexandar Georgiev"
    assert F.match_goalie("J. Allen", c) == "Jake Allen"
    assert F.match_goalie("Igor Shesterkin", c) is None


def test_announced_goalies():
    pv = pd.DataFrame([
        dict(date="2024-01-16", home="Montreal Canadiens", away="Colorado Avalanche", side="away",
             proj_starter="Alexandar Georgiev", proj_backup="Ivan Prosvetov", published_utc="x", modified_utc="y",
             hours_before_pub=5.1, hours_before_mod=5.1, pre_game_ok=1,
             status_report="Georgiev is expected to start. … Allen will start for Montreal."),
        dict(date="2024-01-16", home="Montreal Canadiens", away="Colorado Avalanche", side="home",
             proj_starter="Jake Allen", proj_backup="Sam Montembeault", published_utc="x", modified_utc="y",
             hours_before_pub=5.1, hours_before_mod=5.1, pre_game_ok=1,
             status_report="Georgiev is expected to start. … Allen will start for Montreal."),
    ])
    a = F.announced_goalies(pv)
    assert a.home_ann.iloc[0] == "Jake Allen" and a.away_ann.iloc[0] == "Alexandar Georgiev"
    assert a.h_status_confirmed.iloc[0] == 1 and a.a_status_confirmed.iloc[0] == 1
