"""Point-in-time airport TAF comparison on the existing NFL sample."""

import io
import sys

import pandas as pd

from . import DATA, cached, download, save
from .intake import taf


def select(t, start):
    x = t[
        t.valid.between(start - pd.Timedelta(hours=12), start - pd.Timedelta(hours=1))
    ]
    x = x[x.valid == x.valid.max()]
    if x.product_id.nunique() != 1:
        return
    x = x[
        x.ftype.eq("Forecast")
        & x.is_tempo.eq(False)
        & (x.fx_valid <= start)
        & (x.fx_valid > x.valid)
    ]
    x = x[x.fx_valid == x.fx_valid.max()]
    if len(x) != 1:
        return
    z = x.iloc[0]
    if (
        pd.isna(z.sknt)
        or not 0 <= z.sknt <= 120
        or pd.notna(z.fx_valid_end)
        and z.fx_valid_end <= start
    ):
        return
    return z


def halves(url, y):
    return (
        url.replace(f"year2={y + 1}&month2=1", f"year2={y}&month2=7"),
        url.replace("month1=1", "month1=7"),
    )


def main(selector=select, writer=save):
    g = pd.read_csv(DATA / "recovery/weather_final.csv.gz")
    g["start"] = pd.to_datetime(g.start, utc=True, format="mixed")
    rows = []
    for station, y, url in taf():
        d = g[g.station.eq(station) & g.start.dt.year.eq(y)]
        b = cached(url)
        urls = [url] if b and b.startswith(b"station,") else list(halves(url, y))
        if len(urls) > 1:
            download(urls)
        parts = [
            pd.read_csv(io.BytesIO(v), low_memory=False).assign(archive=link)
            for link in urls
            if (v := cached(link)) and v.startswith(b"station,")
        ]
        if not parts:
            continue
        t = pd.concat(parts, ignore_index=True)
        assert set(t.station) == {station}
        for k in ["valid", "fx_valid", "fx_valid_end"]:
            t[k] = pd.to_datetime(t[k], utc=True, format="mixed")
        for v in d.drop_duplicates("game_id").itertuples():
            z = selector(t, v.start)
            if z is None:
                continue
            rows.append(
                {
                    "game_id": v.game_id,
                    "station": station,
                    "issued": z.valid,
                    "effective": z.fx_valid,
                    "product": z.product_id,
                    "taf_mph": z.sknt * 1.15077945,
                    "amendment": z.is_amendment,
                    "taf_url": z.archive,
                }
            )
    r = g.merge(
        pd.DataFrame(rows), how="left", on=["game_id", "station"], validate="m:1"
    )
    r["taf_error"] = (r.taf_mph - r.reported_wind_mph).abs()
    r["model_error"] = (r.wsp * 1.15077945 - r.reported_wind_mph).abs()
    r["gap"] = (r.taf_mph - r.wsp * 1.15077945).abs()
    v = r.dropna(subset=["gap", "taf_error", "model_error"])
    summary = (
        v.groupby(["model", "year"])
        .agg(
            games=("game_id", "nunique"),
            taf_mae=("taf_error", "mean"),
            model_mae=("model_error", "mean"),
            disagreement_mph=("gap", "mean"),
        )
        .reset_index()
    )
    print(len(rows), g.game_id.nunique(), summary.to_string(index=False))
    if "--write" in sys.argv:
        writer("forecast_pairs", r, True)
        writer("forecast_check", summary)


if __name__ == "__main__":
    main()
