"""Capture source receipts and public score fields for the historical gap refresh."""

import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
PRIVATE = Path.home() / "sports_private_data/audit_20261216/source_refresh"
RAW = PRIVATE / "sources"
START, END = "2011-12-16", "2026-12-14"
KBO_COMMIT = "399d27b99322ff6b9a28d4910ac61e9bf140a9ca"
KBO_WORKBOOK = "f7ddefca98cb75afbc69d6fd5e99ac8dc62a4dd3"
MATCHDAY = "5645b9847950fceee03a9723eb56e0614905aec9"
FD = "https://www.football-data.co.uk"
SD = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_wnba_schedules"
KBO = "https://raw.githubusercontent.com/dentearl/kbo-data"
KG = "https://raw.githubusercontent.com/comographer/kbo-crawler"
MD = "https://raw.githubusercontent.com/oladeeayo/open-matchday"


def jobs():
    for year in range(2012, 2027):
        yield f"wnba_{year}.parquet", f"{SD}/wnba_schedule_{year}.parquet"
    for year in range(2011, 2027):
        season = f"{year % 100:02}{(year + 1) % 100:02}"
        yield f"bel_{season}.csv", f"{FD}/mmz4281/{season}/B1.csv"
    for country in ("DNK", "CHN"):
        yield f"{country}.csv", f"{FD}/new/{country}.csv"
    for div in (
        "BEL_1_pro-league",
        "CHN_1_super-league",
        "DEN_1_superliga",
        "FRA_3_ligue-3",
    ):
        yield f"{div}.csv", f"{MD}/{MATCHDAY}/data/{div}/results_2627.csv"
    yield (
        "kbo_early.csv",
        "https://raw.githubusercontent.com/choosunsick/KBO_data/a1cf7e8e66295924336a94dc1e97230fce9dd13a/Data/KBO_light.csv",
    )
    for year in (2012, 2013):
        yield f"china_{year}.html", f"https://www.rsssf.org/tablesc/china{year}.html"
    for year in range(2021, 2027):
        yield f"kbo_{year}.json", f"{KBO}/{KBO_COMMIT}/data/kbo/{year}.json"
    for name in (
        "kbo_schedule_history_2015_2025",
        "kbo_schedule",
        "kbo_postseason_schedule",
    ):
        yield name + ".xlsx", f"{KG}/{KBO_WORKBOOK}/data/output/{name}.xlsx"
    for iso in ("2026-07-31", "2026-08-06", "2026-08-13", "2026-08-19"):
        yield (
            f"espn_{iso}.json",
            "https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/scoreboard?dates="
            + iso.replace("-", ""),
        )
    for iso in ("2026-08-01", "2026-09-01", "2026-10-12"):
        yield (
            f"kbo_official_{iso}.html",
            f"https://eng.koreabaseball.com/Schedule/Scoreboard.aspx?searchDate={iso}",
        )
    yield (
        "wnba_independent.html",
        "https://wnba.acrossthetimeline.com/seasons/2026/games/regular/",
    )
    yield "levain_111102.html", "https://www.jleague.jp/en/match/leaguecup/2026/111102/"
    for format_name in ("tests", "cpl", "ntb"):
        yield (
            f"{format_name}.zip",
            f"https://cricsheet.org/downloads/{format_name}_json.zip",
        )


def acquire(job):
    name, url = job
    path = RAW / name
    try:
        if path.exists():
            body = path.read_bytes()
        else:
            r = requests.get(url, timeout=(15, 90))
            r.raise_for_status()
            body = r.content
            path.write_bytes(body)
        return {
            "file": name,
            "url": url,
            "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
            "status": "CAPTURED",
        }
    except requests.RequestException as exc:
        status = (
            exc.response.status_code if exc.response is not None else type(exc).__name__
        )
        return {"file": name, "url": url, "status": status}


def get(name):
    return (RAW / name).read_bytes()


def csv(name, **options):
    raw = get(name)
    encoding = "utf-8-sig"
    try:
        raw.decode(encoding)
    except UnicodeDecodeError:
        encoding = "cp1252"
    return pd.read_csv(io.BytesIO(raw), encoding=encoding, **options)


def parquet(name):
    return pd.read_parquet(io.BytesIO(get(name)))


def read_json(name):
    return json.loads(get(name))


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as pool:
        table = pd.DataFrame(pool.map(acquire, jobs()))
    table.to_csv(HERE / "sources.csv", index=False)
    print(table.groupby("status").size())
    print(
        table.loc[table.status.ne("CAPTURED"), ["file", "status"]].to_string(
            index=False
        )
    )


if __name__ == "__main__":
    main()
