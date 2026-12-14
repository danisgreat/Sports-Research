"""Independent grid archive for the October 2021 TAF gap. Uses airport points, not stadiums."""

import io
import json
import sys

import numpy as np
import pandas as pd

from . import BASE, DATA, cached, download, save

ROOT = "https://hrrrzarr.s3.amazonaws.com/"
GRID = ROOT + "grid/HRRR_chunk_index.zarr/"
AIR = "https://davidmegginson.github.io/ourairports-data/airports.csv"
PATH = ROOT + "sfc/20211003/20211003_06z_fcst.zarr/10m_above_ground/"


def read(url, meta):
    from numcodecs import Blosc

    assert meta["compressor"]["id"] == "blosc" and meta["order"] == "C"
    return np.frombuffer(Blosc().decode(cached(url)), dtype=meta["dtype"]).reshape(
        meta["chunks"]
    )


def grid():
    meta = json.loads(cached(GRID + ".zmetadata"))["metadata"]
    out = []
    for field in ["latitude", "longitude"]:
        m = meta[field + "/.zarray"]
        parts = np.block(
            [[read(GRID + f"{field}/{i}.{j}", m) for j in range(4)] for i in range(8)]
        )
        out.append(parts[: m["shape"][0], : m["shape"][1]])
    return out


def main():
    sys.path.insert(0, str(DATA / "weather_lib"))
    q = (
        pd.read_csv(BASE / "airport.csv.gz")
        .query("model=='GFS' and gameday=='2021-10-03'")
        .copy()
    )
    airports = pd.read_csv(
        io.BytesIO(cached(AIR)), usecols=["ident", "latitude_deg", "longitude_deg"]
    )
    q = q.merge(airports, left_on="station", right_on="ident", validate="m:1")
    assert len(q) >= 8
    download(
        [GRID + ".zmetadata", AIR]
        + [
            GRID + f"{field}/{i}.{j}"
            for field in ["latitude", "longitude"]
            for i in range(8)
            for j in range(4)
        ]
    )
    lat, lon = grid()
    points = []
    for r in q.itertuples():
        distance = 111.195 * np.hypot(
            lat - r.latitude_deg,
            ((lon - r.longitude_deg + 180) % 360 - 180)
            * np.cos(np.radians(r.latitude_deg)),
        )
        i, j = np.unravel_index(np.nanargmin(distance), distance.shape)
        assert distance[i, j] < 2.3
        points.append((int(i), int(j), distance[i, j]))
    q[["i", "j", "km"]] = points
    q["start"] = pd.to_datetime(q.start, utc=True)
    q["cycle"] = pd.Timestamp("2021-10-03 06:00Z")
    q["valid"] = q.start.dt.floor("h")
    for comp in ["UGRD", "VGRD"]:
        parent = PATH + comp + "/"
        data = parent + "10m_above_ground/" + comp + "/"
        urls = [data + f"0.{i // 150}.{j // 150}" for i, j, _ in points]
        download(
            [
                parent + x
                for x in [
                    "time/.zarray",
                    "time/0",
                    "time/.zattrs",
                    "forecast_period/.zarray",
                    "forecast_period/0",
                ]
            ]
            + [data + ".zarray", data + ".zattrs"]
            + urls
        )
        m = json.loads(cached(data + ".zarray"))
        assert json.loads(cached(data + ".zattrs"))["units"] == "m s-1"
        assert (
            json.loads(cached(parent + "time/.zattrs"))["units"]
            == "hours since 1970-01-01"
        )
        hours = read(parent + "time/0", json.loads(cached(parent + "time/.zarray")))
        times = pd.to_datetime(hours, unit="h", utc=True)
        offsets = times.get_indexer(q.valid)
        assert (offsets >= 0).all()
        q[comp] = [
            float(read(u, m)[k, i % 150, j % 150])
            for k, u, (i, j, _) in zip(offsets, urls, points, strict=True)
        ]
        q[comp + "_url"] = urls
    q["hrrr_mph"] = np.hypot(q.UGRD, q.VGRD) * 2.23693629
    assert q.hrrr_mph.between(0, 120).all()
    q["grid_error"] = (q.hrrr_mph - q.reported_wind_mph).abs()
    print(q[["game_id", "km", "hrrr_mph", "taf_mph", "reported_wind_mph"]])
    if "--write" in sys.argv:
        save("hrrr", q, True)
        save(
            "hrrr_audit",
            q[
                [
                    "game_id",
                    "station",
                    "start",
                    "cycle",
                    "valid",
                    "km",
                    "hrrr_mph",
                    "taf_mph",
                    "reported_wind_mph",
                    "grid_error",
                    "UGRD_url",
                    "VGRD_url",
                ]
            ],
        )


if __name__ == "__main__":
    main()
