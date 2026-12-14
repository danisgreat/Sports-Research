"""Compare IEM forecasts with a separately archived pregame model cycle."""

import io
import json
import sys

import numpy as np
import pandas as pd

from ..depth import hrrr
from . import DATA, cached, download, read, save


def sites(years=(2021,)):
    sys.path.insert(0, str(DATA / "weather_lib"))
    q = read("airport", "depth").query("year in @years and model=='GFS'").copy()
    expected = len(q)
    s = pd.read_csv(
        io.BytesIO(cached(hrrr.AIR)), usecols=["ident", "latitude_deg", "longitude_deg"]
    )
    q = q.merge(s, left_on="station", right_on="ident", validate="m:1")
    lat, lon = hrrr.grid()
    pts = {}
    for r in q.drop_duplicates("station").itertuples():
        d = 111.2 * np.hypot(
            lat - r.latitude_deg,
            ((lon - r.longitude_deg + 180) % 360 - 180)
            * np.cos(np.radians(r.latitude_deg)),
        )
        i, j = np.unravel_index(d.argmin(), d.shape)
        assert d[i, j] < 2.5
        pts[r.station] = (int(i), int(j), float(d[i, j]))
    assert len(q) == expected
    q[["i", "j", "distance_km"]] = [pts[a] for a in q.station]
    q = q.astype({"i": "int64", "j": "int64"})
    q["start"] = pd.to_datetime(q.start, utc=True)
    q["cycle"] = pd.to_datetime(q.gameday, utc=True) + pd.Timedelta(hours=6)
    q["valid"] = q.start.dt.floor("h")
    assert (q.start - q.cycle).dt.total_seconds().between(3600, 86400).all()
    return q


def paths(r):
    root = hrrr.PATH.replace("20211003", r.gameday.replace("-", ""))
    return (
        root + "UGRD/time/0",
        *[
            root + f"{k}/10m_above_ground/{k}/0.{r.i // 150}.{r.j // 150}"
            for k in ["UGRD", "VGRD"]
        ],
    )


def main():
    q = sites()
    if "--download" in sys.argv:
        from concurrent.futures import ThreadPoolExecutor

        urls = list(dict.fromkeys(u for r in q.itertuples() for u in paths(r)))
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda i: download(urls[i::4], interval=3.5), range(4)))
    template = hrrr.PATH
    mt = json.loads(cached(template + "UGRD/time/.zarray"))
    rows = []
    for r in q.itertuples():
        t, u, v = paths(r)
        if not all(cached(x) for x in (t, u, v)):
            continue
        hours = hrrr.read(t, mt)
        times = pd.to_datetime(hours, unit="h", utc=True)
        if times[0] != r.cycle + pd.Timedelta(hours=1) or r.valid not in times:
            continue
        comps = []
        for k, src in zip(["UGRD", "VGRD"], [u, v], strict=True):
            key = template + f"{k}/10m_above_ground/{k}/"
            assert json.loads(cached(key + ".zattrs"))["units"] == "m s-1"
            a = hrrr.read(src, json.loads(cached(key + ".zarray")))
            comps.append(float(a[times.get_loc(r.valid), r.i % 150, r.j % 150]))
        mph = float(np.hypot(*comps) * 2.23693629)
        if not 0 <= mph <= 120:
            raise ValueError(r.game_id)
        rows.append(
            {
                "game_id": r.game_id,
                "station": r.station,
                "start": r.start,
                "cycle": r.cycle,
                "valid": r.valid,
                "distance_km": r.distance_km,
                "grid_mph": mph,
                "taf_mph": r.taf_mph,
                "reported": r.reported_wind_mph,
                "grid_error": abs(mph - r.reported_wind_mph),
                "taf_error": r.error,
                "time_url": t,
                "u_url": u,
                "v_url": v,
            }
        )
    w = pd.DataFrame(rows)
    print(len(w), w.grid_error.mean(), w.taf_mph.count())
    if "--write" in sys.argv:
        save("grid_comparison", w)
        save(
            "missing_grid",
            q[~q.game_id.isin(w.game_id)][["game_id", "station", "start"]],
        )


if __name__ == "__main__":
    main()
