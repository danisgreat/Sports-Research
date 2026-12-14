"""Recover the original issued TAF, including the first prevailing group."""

import io
from datetime import timedelta

import pandas as pd

from ..portfolio import BASE as OLD
from ..portfolio.intake import taf
from ..portfolio.weather import halves
from . import cached, download, save


def products():
    d = pd.read_csv(OLD / "forecast_pairs.csv.gz")
    d = d[d.model.eq("GFS")].copy()
    second = pd.read_csv(OLD / "forecast_pairs_six_hours.csv.gz").dropna(
        subset=["issued"]
    )
    d["missing"] = d.issued.isna() & ~d.game_id.isin(second.game_id)
    d["start"] = pd.to_datetime(d.start, utc=True)
    rows = []
    for station, y, url in taf():
        q = d[(d.station == station) & (d.start.dt.year == y)]
        if q.empty:
            continue
        parts = [
            pd.read_csv(
                io.BytesIO(cached(u)), usecols=["station", "valid", "product_id"]
            )
            for u in ([url] if cached(url) else halves(url, y))
        ]
        t = pd.concat(parts).drop_duplicates()
        t.valid = pd.to_datetime(t.valid, utc=True)
        for r in q.itertuples():
            v = t[
                t.valid.between(
                    r.start - timedelta(hours=12), r.start - timedelta(hours=1)
                )
            ]
            v = v[v.valid == v.valid.max()]
            if len(v) != 1:
                continue
            g = v.iloc[0]
            rows.append(
                {
                    "game_id": r.game_id,
                    "missing": r.missing,
                    "station": station,
                    "start": r.start,
                    "issued": g.valid,
                    "product": g.product_id,
                    "source": "https://mesonet.agron.iastate.edu/api/1/nwstext/"
                    + g.product_id,
                }
            )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    d = products()
    print(len(d), d.missing.sum(), flush=True)
    save("weather_index", d, True)
    download(d[d.missing].source)
