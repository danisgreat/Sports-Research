"""Earlier HRRR grids have variable forecast horizons. Use the cycle's own metadata."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import cached, download, save
from .grid import hrrr, paths, sites


def cycle_files(r):
    t, u, v = paths(r)
    return [
        t.replace("time/0", "time/.zarray"),
        t,
        u.rsplit("/", 1)[0] + "/.zarray",
        u,
        v,
    ]


def main():
    old = "--2018" in sys.argv
    q = sites((2018,) if old else (2019, 2020))
    urls = list(dict.fromkeys(u for r in q.itertuples() for u in cycle_files(r)))
    print(len(q), len(urls), flush=True)
    if "--download" in sys.argv:
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda i: download(urls[i::6], interval=2.7), range(6)))
    rows = []
    for r in q.itertuples():
        mt, t, m, u, v = cycle_files(r)
        if not all(cached(x) for x in (mt, t, m, u, v)):
            continue
        try:
            times = pd.to_datetime(
                hrrr.read(t, json.loads(cached(mt))), unit="h", utc=True
            )
            if times[0] != r.cycle + pd.Timedelta(hours=1) or r.valid not in times:
                continue
            meta = json.loads(cached(m))
            assert meta["chunks"][1:] == [150, 150]
            du, dv = [
                float(
                    hrrr.read(src, meta)[times.get_loc(r.valid), r.i % 150, r.j % 150]
                )
                for src in (u, v)
            ]
        except (ValueError, IndexError):
            continue
        speed = np.hypot(du, dv) * 2.23693629
        assert 0 <= speed <= 120
        rows.append(
            {
                "game_id": r.game_id,
                "station": r.station,
                "start": r.start,
                "cycle": r.cycle,
                "valid": r.valid,
                "distance_km": r.distance_km,
                "grid_mph": speed,
                "taf_mph": r.taf_mph,
                "reported": r.reported_wind_mph,
                "grid_error": abs(speed - r.reported_wind_mph),
                "taf_error": r.error,
                "time_url": t,
                "u_url": u,
                "v_url": v,
            }
        )
    w = pd.DataFrame(rows)
    print("earlier", len(w))
    if "--write" in sys.argv and len(w):
        save("grid_2018" if old else "earlier_grid", w)
        save(
            "missing_2018" if old else "missing_earlier",
            q[~q.game_id.isin(w.game_id)][["game_id", "station", "start"]],
        )


if __name__ == "__main__":
    main()
