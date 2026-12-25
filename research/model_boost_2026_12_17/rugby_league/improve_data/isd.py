"""Weather at kick-off from NOAA's Integrated Surface Database (ISD, "global-hourly"), 2014-2025.

    python isd.py plan      # private isd_plan_private.csv: (venue -> up to 3 stations within 50 km) and the
                            # (station, season, date span) requests needed for the games in kickoffs_private.csv
    python isd.py fetch [last first refetch_from]   # e.g. 2025 2019 2019 re-reads 2019-2025 with AW1 added; one request per (station, season) through the NCEI access data service, nearest station
                            # first; a farther station is fetched only for seasons where the nearer one has no rows
    python isd.py build     # private weather_games_private.csv (replaces the Meteostat build; same columns)

Source: https://www.ncei.noaa.gov/access/services/data/v1?dataset=global-hourly (robots allows the /access/services
path; ml.source_access checks it; the /data/global-hourly file path is disallowed for AI agents and was not used).
Meteostat bulk (weather.py) was tried first: its files carry precipitation only from mid-2022 and condition codes
only from 2019, so ISD (its upstream for most stations) is used. ISD rows are observations at a UTC time
(SYNOP every 3-6 h with precipitation AA1 = period hours, depth mm x10; METAR half-hourly with present weather
MW1 = WMO code 00-99). In December 2026 the service returns no 2026 rows (both ISD and Meteostat end in late 2025 or
early 2026), so 2026 games have no weather here.
Features (same names as weather.py):
  pre24_prcp  precipitation in periods ending in (KO-24h, KO]              -> known before kick-off
  pre3_prcp   precipitation in periods ending in (KO-3h, KO]                -> known before kick-off
  pre_rain_code  rain/drizzle/shower/thunder reported (MW1 20-29 recent, 50-69, 80-99) in [KO-3h, KO)
  game_prcp   precipitation in periods ending in (KO, KO+3h]                -> during the game
  game_rain_code rain reported (MW1 50-69, 80-99) in [KO, KO+2h]           -> during the game
  ko_temp, ko_wspd (km/h): observation nearest kick-off within 90 minutes
  pre_wet = pre24_prcp >= 5 or pre3_prcp >= 1 or pre_rain_code;  game_wet = game_prcp >= 1 or game_rain_code
"""
from __future__ import annotations

import gzip
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import net  # noqa: E402

API = "https://www.ncei.noaa.gov/access/services/data/v1"
SUB = "isd"
RAIN_NOW = set(range(50, 70)) | set(range(80, 100))
RAIN_RECENT = {20, 21, 22, 24, 25, 26, 27, 29}
AW_NOW = set(range(40, 70)) | set(range(80, 100))       # AW1 automated present weather (WMO 4680)
AW_RECENT = {21, 22, 23, 25, 26}


def hav(la1, lo1, la2, lo2):
    p = math.pi / 180
    a = (math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


def plan(max_km: float = 50.0, k: int = 3):
    S = json.loads(gzip.decompress((net.PRIV / "meteostat" / "stations_lite.json.gz").read_bytes()))
    V = pd.read_csv(HERE / "venues.csv")
    rows = []
    for v in V.itertuples():
        cand = []
        for s in S:
            loc = s.get("location") or {}
            wmo = (s.get("identifiers") or {}).get("wmo")
            if not wmo or loc.get("latitude") is None:
                continue
            if abs(loc["latitude"] - v.lat) > 0.6 or abs(loc["longitude"] - v.lon) > 0.8:
                continue
            d = hav(v.lat, v.lon, loc["latitude"], loc["longitude"])
            inv = (s.get("inventory") or {}).get("hourly") or {}
            staffed = 0 if (inv.get("end") or "") >= "2016" and (inv.get("start") or "9") <= "2016" else 1
            if d <= max_km:   # stations with a long hourly record (synoptic / METAR) first, then distance
                cand.append((staffed, round(d, 1), f"{str(wmo).zfill(5)}099999", s["name"].get("en")))
        for rank, (_, d, sid, nm) in enumerate(sorted(set(cand))[:k]):
            rows.append(dict(venue_id=v.venue_id, rank=rank, isd_station=sid, station_name=nm, km=d))
    T = pd.DataFrame(rows)
    T.to_csv(net.PRIV / "isd_stations_private.csv", index=False)
    T.to_csv(HERE / "isd_stations.csv", index=False)          # public metadata: station ids and distances
    print(T.groupby("venue_id").size().describe(), "venues without a station:",
          sorted(set(V.venue_id) - set(T.venue_id)))


def _req(sid, a, b):
    return (f"{API}?dataset=global-hourly&stations={sid}&startDate={a}&endDate={b}&format=csv"
            f"&dataTypes=TMP,AA1,AA2,WND,MW1,AW1&includeStationName=false")


def fetch(last_season: int = 2025, first_season: int = 2014, refetch_from: int = 9999):
    K = pd.read_csv(net.PRIV / "kickoffs_private.csv").dropna(subset=["kickoff_utc", "venue_id"])
    K = K[K.season.between(first_season, last_season)]
    T = pd.read_csv(net.PRIV / "isd_stations_private.csv", dtype={"isd_station": str})
    n = 0
    for season, G in K.groupby("season"):
        # station -> date span needed by the venues it serves at each rank
        for rank in range(3):
            need = {}
            for vid, Gv in G.groupby("venue_id"):
                st = T[(T.venue_id == vid) & (T["rank"] == rank)]
                if not len(st):
                    continue
                if rank > 1:     # rank 0 and 1 always; rank 2 only if both returned nothing for this season
                    nearer = T[(T.venue_id == vid) & (T["rank"] < rank)].isd_station
                    if any(_has_rows(s, season) for s in nearer):
                        continue
                sid = st.isd_station.iloc[0]
                d = pd.to_datetime(Gv.kickoff_utc)
                a, b = need.get(sid, (d.min(), d.max()))
                need[sid] = (min(a, d.min()), max(b, d.max()))
            for sid, (a, b) in sorted(need.items()):
                a = (a - pd.Timedelta(days=2)).strftime("%Y-%m-%d")
                b = (b + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
                body = net.get(_req(sid, a, b), SUB, f"{sid}_{season}", gap=1.5, timeout=300,
                               refetch=season >= refetch_from)
                n += 1
                print(season, rank, sid, a, b, None if body is None else len(body), flush=True)
    print("requests", n)


def _has_rows(sid, season) -> bool:
    p = net.cache_path(SUB, f"{sid}_{season}")
    return p.exists() and len(gzip.decompress(p.read_bytes())) > 200


_cache: dict = {}


def load(sid, season) -> pd.DataFrame | None:
    key = (sid, season)
    if key in _cache:
        return _cache[key]
    p = net.cache_path(SUB, f"{sid}_{season}")
    if not p.exists():
        _cache[key] = None
        return None
    raw = gzip.decompress(p.read_bytes())
    if len(raw) < 200:
        _cache[key] = None
        return None
    D = pd.read_csv(io.BytesIO(raw), dtype=str)
    D["ts"] = pd.to_datetime(D.DATE)
    out = pd.DataFrame(dict(ts=D.ts))
    t = D.TMP.str.split(",", expand=True) if "TMP" in D else None
    out["temp"] = pd.to_numeric(t[0], errors="coerce").where(t[1].isin(["1", "5", "0", "4", "A", "C"])) / 10 \
        if t is not None else np.nan
    out.loc[out.temp.abs() > 60, "temp"] = np.nan
    w = D.WND.str.split(",", expand=True) if "WND" in D else None
    out["wspd"] = pd.to_numeric(w[3], errors="coerce").where(lambda s: s < 900) / 10 * 3.6 if w is not None else np.nan
    mw = D.MW1.str.split(",", expand=True) if "MW1" in D and D.MW1.notna().any() else None
    out["mw"] = pd.to_numeric(mw[0], errors="coerce") if mw is not None else np.nan
    aw = D.AW1.str.split(",", expand=True) if "AW1" in D and D.AW1.notna().any() else None
    out["aw"] = pd.to_numeric(aw[0], errors="coerce") if aw is not None else np.nan
    for c in ("AA1", "AA2"):
        if c in D and D[c].notna().any():
            a = D[c].str.split(",", expand=True)
            per = pd.to_numeric(a[0], errors="coerce")
            dep = pd.to_numeric(a[1], errors="coerce") / 10
            ok = per.between(1, 24) & dep.between(0, 999) & ~a[3].isin(["2", "3", "6", "7"])
            out[c + "_per"], out[c + "_mm"] = per.where(ok), dep.where(ok)
        else:
            out[c + "_per"], out[c + "_mm"] = np.nan, np.nan
    out = out.sort_values("ts").reset_index(drop=True)
    _cache[key] = out
    return out


def _precip(D, a, b):
    """Precipitation in periods ending in (a, b]: uses the shortest reporting period available (1, 3 or 6 h)
    without double counting; NaN when no period report ends in the window."""
    P = pd.concat([D[["ts", "AA1_per", "AA1_mm"]].rename(columns={"AA1_per": "per", "AA1_mm": "mm"}),
                   D[["ts", "AA2_per", "AA2_mm"]].rename(columns={"AA2_per": "per", "AA2_mm": "mm"})]).dropna()
    P = P[(P.ts > a) & (P.ts <= b)]
    if not len(P):
        return np.nan
    span = (b - a).total_seconds() / 3600
    for per in (1, 3, 6, 12, 24):
        Q = P[P.per == per].drop_duplicates("ts")
        if len(Q) and per <= max(span, 6):
            cover = len(Q) * per / span
            if cover >= 0.6 or per >= span:
                return float(Q.mm.sum())
    return float(P.drop_duplicates("ts").mm.max())


def game_weather(D: pd.DataFrame, ko: pd.Timestamp) -> dict:
    H = pd.Timedelta(hours=1)
    near = D[(D.ts >= ko - 1.5 * H) & (D.ts <= ko + 1.5 * H)]
    rec = dict(pre24_prcp=_precip(D, ko - 24 * H, ko), pre3_prcp=_precip(D, ko - 3 * H, ko),
               game_prcp=_precip(D, ko, ko + 3 * H))
    for c in ("temp", "wspd"):
        s = near.dropna(subset=[c])
        rec["ko_" + c] = float(s[c].iloc[np.argmin(np.abs((s.ts - ko).dt.total_seconds()))]) if len(s) else np.nan
    obs_pre = D[(D.ts >= ko - 3 * H) & (D.ts < ko)]
    obs_gm = D[(D.ts >= ko) & (D.ts <= ko + 2 * H)]
    # MW1 (manual) / AW1 (automated) are only written when there is weather to report; a station that reports either
    # in the season and has observations in the window counts as 'no rain reported' (0) when no rain code appears
    has_w = D.mw.notna().any() or D.aw.notna().any()
    pre = obs_pre.mw.isin(RAIN_NOW | RAIN_RECENT).any() or obs_pre.aw.isin(AW_NOW | AW_RECENT).any()
    gm = obs_gm.mw.isin(RAIN_NOW).any() or obs_gm.aw.isin(AW_NOW).any()
    rec["pre_rain_code"] = float(pre) if has_w and len(obs_pre) else np.nan
    rec["game_rain_code"] = float(gm) if has_w and len(obs_gm) else np.nan
    return rec


def build():
    K = pd.read_csv(net.PRIV / "kickoffs_private.csv")
    T = pd.read_csv(net.PRIV / "isd_stations_private.csv", dtype={"isd_station": str})
    st = {v: list(zip(G.isd_station, G.km)) for v, G in T.sort_values("rank").groupby("venue_id")}
    rows = []
    for r in K.itertuples():
        rec = dict(match_id=r.match_id, kickoff_utc=r.kickoff_utc, kickoff_basis=r.kickoff_basis)
        if isinstance(r.kickoff_utc, str) and r.venue_id in st:
            ko = pd.Timestamp(r.kickoff_utc).tz_localize(None)
            for sid, km in st[r.venue_id]:
                D = load(sid, r.season)
                if D is None or not len(D[(D.ts > ko - pd.Timedelta(hours=6)) & (D.ts < ko + pd.Timedelta(hours=3))]):
                    continue
                rec.update(game_weather(D, ko), station=sid, station_km=km)
                break
        rows.append(rec)
    W = pd.DataFrame(rows)
    for c in ("pre24_prcp", "pre3_prcp", "game_prcp", "pre_rain_code", "game_rain_code", "ko_temp", "ko_wspd", "station"):
        if c not in W:
            W[c] = np.nan
    W["ko_rhum"] = np.nan
    pre_any = W[["pre24_prcp", "pre3_prcp", "pre_rain_code"]].notna().any(axis=1)
    W["pre_wet"] = np.where(pre_any, ((W.pre24_prcp.fillna(0) >= 5) | (W.pre3_prcp.fillna(0) >= 1) |
                                      (W.pre_rain_code.fillna(0) > 0)).astype(float), np.nan)
    g_any = W[["game_prcp", "game_rain_code"]].notna().any(axis=1)
    W["game_wet"] = np.where(g_any, ((W.game_prcp.fillna(0) >= 1) | (W.game_rain_code.fillna(0) > 0)).astype(float),
                             np.nan)
    W["source"] = np.where(W.station.notna(), "NOAA ISD (NCEI access service)", None)
    W.to_csv(net.PRIV / "weather_games_private.csv", index=False)
    K2 = K.merge(W[["match_id", "station", "pre_wet", "game_wet"]], on="match_id")
    print(K2.groupby(["pool", "season"]).agg(n=("match_id", "size"), st=("station", lambda s: round(s.notna().mean(), 2)),
                                            pre=("pre_wet", lambda s: round(s.notna().mean(), 2)),
                                            game=("game_wet", lambda s: round(s.notna().mean(), 2)),
                                            wet=("game_wet", "mean")).to_string())
    return W


if __name__ == "__main__":
    if sys.argv[1] == "fetch":
        fetch(*[int(x) for x in sys.argv[2:]])
    else:
        {"plan": plan, "build": build}[sys.argv[1]]()
