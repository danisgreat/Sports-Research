"""Weather and venue metadata for Cricsheet matches (DATA agent, 18 Dec 2026; research only).

Sources
  * Venue coordinates: geo.py (English Wikipedia article pages; venue_geo.csv, private).
  * Weather: Meteostat bulk hourly station data (https://bulk.meteostat.net/v2/, robots ALLOWED in the repository's
    SOURCE_ACCESS_AUDIT.csv; data licence CC BY-NC 4.0, from NOAA ISD / DWD and others). One gzip CSV per station holds
    its whole hourly record (UTC): temp, dwpt, rhum, prcp, wspd ... Open-Meteo was not used: the repository's source
    audit records api.open-meteo.com and archive-api.open-meteo.com as BLOCKED_FOR_AI (robots), and Meteostat gives the
    same observations without a daily call quota.
  * Each venue takes the nearest station within 60 km whose hourly inventory covers the match date; if that station
    has no reading in the window, the next nearest is tried (up to 4).

Cricsheet carries no start time, so both an afternoon (13-17 local) and an evening (19-23 local) window are given;
for night T20s the evening dew-point spread is the dew signal. Weather is OBSERVED, not a forecast; at bet time a
forecast stands in for it (features.parse_weather_line reads a request's "Weather:" line).

    python research/model_boost_2026_12_17/cricket/improve_data/weather.py

Writes (private) improve_data/raw/meteostat/*.csv.gz, weather_matches.parquet, features_improve.parquet,
receipts_weather.json; (committed) params/venues_meta.json.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
OUT = PRIV / "improve_data"
RAW = OUT / "raw" / "meteostat"
UA = "sports-research-data/1.0 (research)"
MAX_KM = 60.0
_last = [0.0]

# Cricsheet international team -> ISO country codes counted as "home" (West Indies: the Caribbean members).
HOME = {
    "Afghanistan": {"AF"}, "Australia": {"AU"}, "Bangladesh": {"BD"}, "England": {"GB"}, "India": {"IN"},
    "Ireland": {"IE", "GB"}, "New Zealand": {"NZ"}, "Pakistan": {"PK"}, "South Africa": {"ZA"}, "Sri Lanka": {"LK"},
    "West Indies": {"AG", "BB", "DM", "GD", "GY", "JM", "KN", "LC", "VC", "TT", "AI", "MS", "VG", "SX", "BM"},
    "Zimbabwe": {"ZW"}, "Scotland": {"GB"}, "Netherlands": {"NL"}, "Namibia": {"NA"}, "Nepal": {"NP"},
    "Oman": {"OM"}, "United Arab Emirates": {"AE"}, "Hong Kong": {"HK"}, "Kenya": {"KE"}, "Canada": {"CA"},
    "United States of America": {"US"}, "Papua New Guinea": {"PG"}, "Uganda": {"UG"}, "Malaysia": {"MY"},
    "Singapore": {"SG"}, "Thailand": {"TH"}, "Qatar": {"QA"}, "Kuwait": {"KW"}, "Bahrain": {"BH"},
    "Saudi Arabia": {"SA"}, "Jersey": {"JE"}, "Guernsey": {"GG"}, "Italy": {"IT"}, "Germany": {"DE"},
    "Denmark": {"DK"}, "Rwanda": {"RW"}, "Tanzania": {"TZ"}, "Nigeria": {"NG"}, "Botswana": {"BW"},
    "Japan": {"JP"}, "China": {"CN"}, "Indonesia": {"ID"}, "Philippines": {"PH"}, "Vanuatu": {"VU"},
    "Samoa": {"WS"}, "Fiji": {"FJ"}, "Argentina": {"AR"}, "Brazil": {"BR"}, "Mexico": {"MX"}, "Spain": {"ES"},
    "France": {"FR"}, "Austria": {"AT"}, "Belgium": {"BE"}, "Sweden": {"SE"}, "Norway": {"NO"}, "Finland": {"FI"},
    "Czech Republic": {"CZ"}, "Romania": {"RO"}, "Bulgaria": {"BG"}, "Hungary": {"HU"}, "Portugal": {"PT"},
    "Malta": {"MT"}, "Cyprus": {"CY"}, "Greece": {"GR"}, "Isle of Man": {"IM"}, "Gibraltar": {"GI"},
    "Bhutan": {"BT"}, "Maldives": {"MV"}, "Myanmar": {"MM"}, "Cambodia": {"KH"}, "South Korea": {"KR"},
    "Mozambique": {"MZ"}, "Malawi": {"MW"}, "Sierra Leone": {"SL"}, "Ghana": {"GH"}, "Gambia": {"GM"},
    "Cameroon": {"CM"}, "Eswatini": {"SZ"}, "Lesotho": {"LS"}, "Zambia": {"ZM"}, "Bermuda": {"BM"},
    "Cayman Islands": {"KY"}, "Bahamas": {"BS"}, "Belize": {"BZ"}, "Panama": {"PA"}, "Peru": {"PE"}, "Chile": {"CL"},
    "Mongolia": {"MN"}, "Iran": {"IR"}, "Turkey": {"TR"}, "Serbia": {"RS"}, "Croatia": {"HR"}, "Slovenia": {"SI"},
    "Estonia": {"EE"}, "Luxembourg": {"LU"}, "Switzerland": {"CH"}, "Israel": {"IL"}, "Cook Islands": {"CK"},
}


def get(url: str, dest: Path) -> Path | None:
    if dest.exists():
        return dest if dest.stat().st_size else None
    wait = 1.05 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            b = r.read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise SystemExit(f"stopped: HTTP {e.code} from {url} (not retried)")
        b = b""
    except Exception as e:  # network error: leave uncached, report
        print("error", url, e, flush=True)
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(b)
    return dest if b else None


def stations() -> pd.DataFrame:
    f = get("https://bulk.meteostat.net/v2/stations/full.json.gz", RAW / "stations_full.json.gz")
    d = json.loads(gzip.decompress(f.read_bytes()))
    rows = []
    for s in d:
        inv = (s.get("inventory") or {}).get("hourly") or {}
        loc = s.get("location") or {}
        if not inv.get("start") or loc.get("latitude") is None:
            continue
        rows.append(dict(id=s["id"], country=s.get("country"), tz=s.get("timezone"), lat=loc["latitude"],
                         lon=loc["longitude"], elev=loc.get("elevation"), h_start=inv["start"], h_end=inv["end"],
                         name=(s.get("name") or {}).get("en")))
    return pd.DataFrame(rows)


def load_station(sid: str) -> pd.DataFrame | None:
    f = get(f"https://bulk.meteostat.net/v2/hourly/{sid}.csv.gz", RAW / f"{sid}.csv.gz")
    if f is None:
        return None
    df = pd.read_csv(io.BytesIO(gzip.decompress(f.read_bytes())), header=None,
                     names=["date", "hour", "temp", "dwpt", "rhum", "prcp", "snow", "wdir", "wspd", "wpgt", "pres",
                            "tsun", "coco"], usecols=["date", "hour", "temp", "dwpt", "rhum", "prcp", "wspd"])
    df["ts"] = pd.to_datetime(df.date) + pd.to_timedelta(df.hour, unit="h")
    return df.drop(columns=["date", "hour"]).set_index("ts").sort_index()


def windows(df: pd.DataFrame, tz: str, day: pd.Timestamp):
    """Local-time windows of one day from a UTC hourly frame."""
    start = (pd.Timestamp(day.date()).tz_localize(tz) + pd.Timedelta(hours=10)).tz_convert("UTC").tz_localize(None)
    sl = df.loc[start: start + pd.Timedelta(hours=14)]
    if sl.empty or sl.temp.notna().sum() < 3:
        return None
    loc = sl.copy()
    loc["h"] = ((loc.index - start) / pd.Timedelta(hours=1)).astype(int) + 10
    aft, eve = loc[(loc.h >= 13) & (loc.h <= 17)], loc[(loc.h >= 19) & (loc.h <= 23)]
    if aft.temp.notna().sum() == 0 and eve.temp.notna().sum() == 0:
        return None

    def rh(w):
        r = w.rhum.where(w.rhum.notna(), F.rel_humidity(w.temp, w.dwpt))
        return float(r.mean()) if r.notna().any() else np.nan
    ds = (eve.temp - eve.dwpt)
    return dict(wx_temp_aft=float(aft.temp.mean()) if aft.temp.notna().any() else np.nan,
                wx_temp_eve=float(eve.temp.mean()) if eve.temp.notna().any() else np.nan,
                wx_rh_aft=rh(aft), wx_rh_eve=rh(eve),
                wx_dewspread_eve=float(ds.mean()) if ds.notna().any() else np.nan,
                wx_dew_eve=float(ds.mean() <= 3.0) if ds.notna().any() else np.nan,
                wx_wind=float(loc[(loc.h >= 13)].wspd.mean()) if loc.wspd.notna().any() else np.nan,
                wx_prcp=float(loc.prcp.fillna(0).sum()) if loc.prcp.notna().any() else np.nan)


def main():
    t0 = time.time()
    geo = pd.read_csv(OUT / "venue_geo.csv")
    st = stations()
    base = pd.read_parquet(OUT / "features_base.parquet")
    inn = pd.read_parquet(PRIV / "innings.parquet", columns=["match_id", "inns", "team_type"])
    base = base.merge(inn, on=["match_id", "inns"], how="left")
    geo = geo.dropna(subset=["lat"])
    vmap = {(r.venue, r.city if isinstance(r.city, str) else ""): (r.lat, r.lon) for r in geo.itertuples()}
    m1 = base[base.inns == 1][["match_id", "date", "venue", "city"]].copy()
    m1["city"] = m1.city.fillna("")
    m1["ll"] = [vmap.get((v, c)) for v, c in zip(m1.venue, m1.city)]
    # station candidates per (lat, lon)
    cand = {}
    S = st[["lat", "lon"]].to_numpy()
    for ll in set(x for x in m1.ll if x):
        d = F.haversine_km(ll[0], ll[1], S[:, 0], S[:, 1])
        o = np.argsort(d)[:8]
        cand[ll] = [(st.iloc[k].id, float(d[k]), st.iloc[k].tz, st.iloc[k].country, st.iloc[k].h_start,
                     st.iloc[k].h_end) for k in o if d[k] <= MAX_KM]
    need = {}
    for ll, date in zip(m1.ll, m1.date):
        if not ll:
            continue
        for sid, km, tz, cc, hs, he in cand.get(ll, [])[:4]:
            if hs <= date.strftime("%Y-%m-%d") <= he:
                need.setdefault(sid, 0)
                need[sid] += 1
    print("stations needed", len(need), "venues with coords", len(cand), flush=True)
    cache = {}
    recs = []
    for k, (mid, date, ll) in enumerate(zip(m1.match_id, m1.date, m1.ll)):
        rec = {"match_id": mid}
        if ll:
            rec.update(vh_lat=ll[0], vh_lon=ll[1])
            cl = cand.get(ll, [])
            if cl:
                rec["vh_country"] = cl[0][3]
            for sid, km, tz, cc, hs, he in cl[:4]:
                if not (hs <= date.strftime("%Y-%m-%d") <= he):
                    continue
                if sid not in cache:
                    cache[sid] = load_station(sid)
                df = cache[sid]
                if df is None:
                    continue
                w = windows(df, tz, date)
                if w:
                    rec.update(w, wx_station=sid, wx_station_km=km)
                    break
        recs.append(rec)
        if k % 2000 == 0:
            print(k, len(cache), round(time.time() - t0), flush=True)
    wx = pd.DataFrame(recs)
    wx.to_parquet(OUT / "weather_matches.parquet")

    out = base.merge(wx, on="match_id", how="left")
    intl = out.team_type.eq("international")
    cc = out.vh_country.fillna("")
    out["vh_home_bat"] = np.where(intl & cc.ne(""), [c in HOME.get(t, set()) for t, c in zip(out.bat, cc)], np.nan)
    out["vh_home_bowl"] = np.where(intl & cc.ne(""), [c in HOME.get(t, set()) for t, c in zip(out.bowl, cc)], np.nan)
    out = out.drop(columns=["team_type"])
    out.to_parquet(OUT / "features_improve.parquet")

    # committed venue metadata (coordinates, country, station, latest lagged history)
    out["_vk"] = out.venue.map(F.venue_key)
    last = out.sort_values("date").groupby("_vk").tail(1)
    st_mode = out.dropna(subset=["wx_station"]).groupby("_vk").wx_station.agg(lambda s: s.value_counts().index[0])
    last = last.assign(wx_station=last._vk.map(st_mode))
    out = out.drop(columns=["_vk"])
    meta = {}
    for r in last.itertuples(index=False):
        vk = F.venue_key(r.venue)
        meta[vk] = {k: (None if (isinstance(v, float) and not np.isfinite(v)) else
                        (round(v, 4) if isinstance(v, float) else v))
                    for k, v in dict(name=r.venue, city=r.city, country=getattr(r, "vh_country", None),
                                     lat=r.vh_lat, lon=r.vh_lon, station=getattr(r, "wx_station", None),
                                     last_match=str(r.date.date()), vh_n=r.vh_n, vh_tot_rel=r.vh_tot_rel,
                                     vh_tot_rel_recent=r.vh_tot_rel_recent, vh_p_rel=r.vh_p_rel,
                                     vh_sd_rel=r.vh_sd_rel, vh_chase_rel=r.vh_chase_rel,
                                     bat1_win=r.tos_ven_bat1_win).items()}
    (HERE / "params" / "venues_meta.json").write_text(json.dumps(
        {"note": "venue metadata; history columns are the lagged values before each venue's last Cricsheet match",
         "venues": meta}, separators=(",", ":"), default=str))
    rec = {"built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "meteostat_stations_downloaded": {sid: hashlib.sha256((RAW / f"{sid}.csv.gz").read_bytes()).hexdigest()
                                             for sid in cache if (RAW / f"{sid}.csv.gz").exists()
                                             and (RAW / f"{sid}.csv.gz").stat().st_size},
           "matches": int(len(m1)), "matches_with_coords": int(m1.ll.notna().sum()),
           "matches_with_weather": int((wx.get("wx_temp_aft", pd.Series(dtype=float)).notna()
                                         | wx.get("wx_temp_eve", pd.Series(dtype=float)).notna()).sum())}
    (OUT / "receipts_weather.json").write_text(json.dumps(rec, indent=1))
    print("done", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
