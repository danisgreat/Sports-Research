"""Check primary TAF text, not just the FM change rows exported by IEM."""

import re
import sys

import pandas as pd

from . import BASE, DATA, cached, save


def resolve(anchor, token):
    day, hour = int(token[:2]), int(token[2:4])
    minute = int(token[4:] or "00")
    if not 1 <= day <= 31 or hour > 24 or minute > 59:
        return
    start = anchor.normalize()
    for offset in range(-2, 4):
        value = start + pd.Timedelta(days=offset)
        if value.day == day:
            return value + pd.Timedelta(hours=hour, minutes=minute)


def parse(raw, station, issued, start):
    text = " ".join(raw.decode("ascii", errors="replace").split())
    m = re.search(rf"\b{station} (\d{{6}})Z (\d{{4}})/(\d{{4}}) (.*?)(?:=|$)", text)
    if not m or m[1] != issued.strftime("%d%H%M"):
        return
    lo, hi = resolve(issued, m[2]), resolve(issued, m[3])
    if lo is None or hi is None or not lo <= start < hi:
        return
    if not pd.Timedelta(hours=1) <= start - issued <= pd.Timedelta(hours=12):
        return
    parts = re.split(r"\bFM(\d{6}) ", m[4])
    effective = lo
    group = parts[0]
    for ref, v in zip(parts[1::2], parts[2::2], strict=True):
        change = resolve(issued, ref)
        if not change or change > start:
            break
        effective = change
        group = v
    if "BECMG" in group:
        return
    wind = re.match(r"(VRB|\d{3})(\d{2,3})(?:G(\d{2,3}))?KT\b", group)
    if wind:
        return {
            "effective": effective,
            "expires": hi,
            "wind_group": wind[0],
            "taf_mph": int(wind[2]) * 1.15077945,
        }


def main():
    prev = DATA / "portfolio"
    t = pd.read_csv(BASE / "weather_index.csv.gz")
    original = pd.read_csv(prev / "forecast_pairs.csv.gz")
    old = (
        pd.concat([original, pd.read_csv(prev / "forecast_pairs_six_hours.csv.gz")])
        .dropna(subset=["issued"])
        .drop_duplicates("game_id")
    )
    rows = []
    errors = []
    for r in t[t.missing].itertuples():
        data = cached(r.source)
        record = (
            parse(data, r.station, pd.Timestamp(r.issued), pd.Timestamp(r.start))
            if data
            else None
        )
        if record:
            rows.append(
                dict(
                    game_id=r.game_id,
                    issued=r.issued,
                    product=r.product,
                    taf_url=r.source,
                    **record,
                )
            )
        else:
            errors.append(r.game_id)
    expanded = pd.concat(
        [
            old[["game_id", "issued", "product", "taf_url", "effective", "taf_mph"]],
            pd.DataFrame(rows),
        ],
        ignore_index=True,
    )
    q = original.drop(
        columns=[
            "issued",
            "product",
            "taf_url",
            "effective",
            "taf_mph",
            "taf_error",
            "gap",
            "amendment",
        ]
    ).merge(expanded, on="game_id", how="left", validate="m:1")
    q["lead_h"] = (
        pd.to_datetime(q.start, utc=True) - pd.to_datetime(q.issued, utc=True)
    ).dt.total_seconds() / 3600
    q["error"] = (q.taf_mph - q.reported_wind_mph).abs()
    print(len(rows), len(expanded), errors[:15], flush=True)
    if "--write" in sys.argv:
        save("airport", q, True)
        save(
            "wind_checks",
            q.groupby(["model", "year"])
            .agg(
                games=("game_id", "size"),
                with_taf=("taf_mph", "count"),
                recovered=("wind_group", "count"),
                mae=("error", "mean"),
            )
            .reset_index(),
        )
        save(
            "no_taf",
            q[q.issued.isna()].drop_duplicates("game_id")[
                ["game_id", "start", "station", "stadium"]
            ],
        )


if __name__ == "__main__":
    main()
