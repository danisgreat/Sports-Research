"""Archive forecast runtime and valid time checked against the scheduled first pitch."""

import hashlib
import json

import pandas as pd

from . import OLD, batch, csv, save

STATIONS = {
    "Coors Field": "KDEN",
    "Fenway Park": "KBOS",
    "T-Mobile Park": "KSEA",
    "Wrigley Field": "KORD",
    "Yankee Stadium": "KLGA",
}


def games():
    annual = OLD / "annual_2015_2021"
    w = pd.read_csv(annual / "WEATHER_RETROSHEET_NOAA_MATCH_DATE_READBACK.csv")
    cross = pd.read_csv(annual / "MLB_SCORE_CROSSWALK_TWO_SOURCES.csv").query(
        "comparison=='both'"
    )
    cross = cross.drop_duplicates(["date", "home", "away", "hi", "vi"], keep=False)
    cross["fixture_key"] = "retrosheet:" + cross.gid
    root = OLD / "yearly_sources/mlb_independent"
    rows = []
    for path in sorted((root / "receipts").glob("*.json")):
        r = json.loads(path.read_text())
        if "schedule?sportId=1&" not in r["url"]:
            continue
        blob = (root / "raw" / r["sha256"]).read_bytes()
        if hashlib.sha256(blob).hexdigest() != r["sha256"]:
            raise ValueError("MLB receipt mismatch")
        for d in json.loads(blob)["dates"]:
            for g in d["games"]:
                if g["gameType"] == "R" and g["status"]["abstractGameState"] == "Final":
                    rows.append(
                        {
                            "date": d["date"],
                            "mlb_game_id": g["gamePk"],
                            "start": g["gameDate"],
                        }
                    )
    w = w.merge(
        cross[["fixture_key", "date", "mlb_game_id", "mlb_source_url"]],
        on=["fixture_key", "date"],
        validate="1:1",
    ).merge(
        pd.DataFrame(rows).drop_duplicates(), on=["date", "mlb_game_id"], validate="1:1"
    )
    w["start"] = pd.to_datetime(w.start, utc=True)
    w["station"] = w.park.map(STATIONS)
    w["runtime"] = (w.start - pd.Timedelta(hours=8)).dt.floor("48h")
    w["ftime"] = w.start.dt.round("3h")
    return w


def parse(q, raw):
    t = csv(raw)
    for k in ("runtime", "ftime"):
        t[k] = pd.to_datetime(t[k], utc=True)
    if not len(t) or not t.runtime.eq(q[0]).all() or not t.model.eq(q[1]).all():
        raise ValueError("Wrong forecast run")
    t["forecast_url"] = q[-1]
    return t[
        ["runtime", "ftime", "station", "model", "tmp", "wsp", "forecast_url"]
    ].to_dict("records")


def main():
    w = games()
    requests = []
    for stamp, q in w.groupby("runtime"):
        stations = "&".join("station=" + s for s in sorted(q.station.unique()))
        for model in ["GFS", "NAM"]:
            url = f"https://mesonet.agron.iastate.edu/api/1/mos.txt?{stations}&model={model}&runtime={stamp:%Y-%m-%d}T00:00Z"
            requests.append((stamp, model, url))
    print(len(w), len(requests), flush=True)
    t, log = batch("weather", requests, parse)
    save("weather_sources", log)
    m = w.merge(t.drop_duplicates(), on=["runtime", "ftime", "station"], how="left")
    if m.duplicated(["fixture_key", "model"]).any():
        raise ValueError("Conflicting forecasts")
    m["lead_h"] = (m.start - m.runtime).dt.total_seconds() / 3600
    if (m.lead_h < 8).any() or (
        (m.start - m.ftime).abs() > pd.Timedelta(minutes=90)
    ).any():
        raise ValueError("Invalid cutoff")
    m["error_f"] = (m.tmp - m.temperature_f).abs()
    m["same_station_daily_range"] = (
        m.tmp.between(m.station_daily_min_f, m.station_daily_max_f)
        .astype(float)
        .where(
            m.park.ne("Yankee Stadium")
            & m.tmp.notna()
            & m.station_daily_min_f.notna()
            & m.station_daily_max_f.notna()
        )
    )
    m["error_mph"] = (m.wsp * 1.15077945 - m.wind_mph).abs()
    save("weather", m, True)
    stat = (
        m.groupby(["park", "year", "model"])
        .agg(
            games=("fixture_key", "size"),
            valid_temperature=("tmp", "count"),
            comparisons=("error_f", "count"),
            mae_f=("error_f", "mean"),
            in_observed_range=("same_station_daily_range", "mean"),
            wind_mae_mph=("error_mph", "mean"),
        )
        .reset_index()
    )
    save("forecast_checks", stat)
    print(stat.sum(numeric_only=True), m.groupby("model").error_f.mean())


if __name__ == "__main__":
    main()
