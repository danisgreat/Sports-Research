"""Fill recent weather gaps from NOAA NCEI Global Hourly (ISD) (DATA agent, 18 Dec 2026; research only).

Meteostat's bulk hourly files were last refreshed in early 2026, so most 2026 matches had no weather. The original
observations behind them (NOAA Integrated Surface Database, public US-government data) are served by the NCEI Access
Data Service: https://www.ncei.noaa.gov/access/services/data/v1?dataset=global-hourly&stations=<USAF><WBAN>&...
(robots.txt disallows /data* and /orders*, not /access/services/). One request per station for the gap window,
at most 1 request per second; raw CSVs cached privately.

Station ids: the Meteostat station's WMO number + "0" (USAF) and WBAN 99999, the ISD convention outside the US.
Fields: TMP and DEW ("+0250,1" = 25.0 C, quality flag), WND ("160,1,N,0046,1": speed 4.6 m/s), AA1 (precipitation,
period hours and depth in 0.1 mm).

    python research/model_boost_2026_12_17/cricket/improve_data/ncei_fill.py

Updates (private) weather_matches.parquet and features_improve.parquet in place (only rows without weather), and
writes receipts_ncei.json.
"""
from __future__ import annotations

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
import weather as W  # noqa: E402

OUT = W.OUT
RAW = OUT / "raw" / "ncei"
SINCE = "2025-01-01"
_last = [0.0]


def get(url: str, dest: Path):
    if dest.exists():
        return dest.read_bytes() or None
    wait = 1.1 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": W.UA}), timeout=120) as r:
            b = r.read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise SystemExit(f"stopped: HTTP {e.code} from NCEI (not retried)")
        b = b""
    except Exception as e:
        print("error", url, e, flush=True)
        return None
    RAW.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(b)
    return b or None


def parse(b: bytes) -> pd.DataFrame | None:
    df = pd.read_csv(io.BytesIO(b), dtype=str)
    if df.empty or "TMP" not in df:
        return None

    def num(s, scale, bad):
        v = pd.to_numeric(s.str.split(",").str[0], errors="coerce")
        q = s.str.split(",").str[1]
        v = v.where(~v.isin(bad) & ~q.isin(["2", "3", "6", "7"]))
        return v / scale
    out = pd.DataFrame({"ts": pd.to_datetime(df.DATE)})
    out["temp"] = num(df.TMP, 10, [9999])
    out["dwpt"] = num(df.DEW, 10, [9999]) if "DEW" in df else np.nan
    if "WND" in df:
        sp = pd.to_numeric(df.WND.str.split(",").str[3], errors="coerce")
        out["wspd"] = (sp.where(sp != 9999) / 10 * 3.6)
    else:
        out["wspd"] = np.nan
    if "AA1" in df:
        aa = df.AA1.fillna("")
        hrs = pd.to_numeric(aa.str.split(",").str[0], errors="coerce")
        mm = pd.to_numeric(aa.str.split(",").str[1], errors="coerce")
        out["prcp"] = (mm.where((mm != 9999) & (hrs == 1)) / 10)
    else:
        out["prcp"] = np.nan
    out["rhum"] = F.rel_humidity(out.temp, out.dwpt)
    out = out.dropna(subset=["temp"]).set_index("ts").sort_index()
    return out.groupby(out.index.floor("h")).mean()


def main():
    t0 = time.time()
    st = W.stations()
    full = json.loads(__import__("gzip").decompress((W.RAW / "stations_full.json.gz").read_bytes()))
    wmo = {s["id"]: (s.get("identifiers") or {}).get("wmo") for s in full}
    wx = pd.read_parquet(OUT / "weather_matches.parquet")
    base = pd.read_parquet(OUT / "features_improve.parquet")
    m1 = base[base.inns == 1][["match_id", "date"]].merge(wx, on="match_id", how="left")
    gap = m1[(m1.date >= SINCE) & m1.wx_temp_aft.isna() & m1.wx_temp_eve.isna() & m1.vh_lat.notna()]
    print("gap matches", len(gap), flush=True)
    S = st[["lat", "lon"]].to_numpy()
    plan = {}
    for r in gap.itertuples(index=False):
        d = F.haversine_km(r.vh_lat, r.vh_lon, S[:, 0], S[:, 1])
        o = [k for k in np.argsort(d)[:8] if d[k] <= W.MAX_KM and wmo.get(st.iloc[k].id)]
        plan[r.match_id] = [(st.iloc[k].id, float(d[k]), st.iloc[k].tz) for k in o[:3]]
    span = {}
    for mid, cl in plan.items():
        day = gap.loc[gap.match_id == mid, "date"].iloc[0]
        for sid, km, tz in cl:
            a, b = span.get(sid, (day, day))
            span[sid] = (min(a, day), max(b, day))
    cache, receipts, filled = {}, {}, 0
    upd = {}
    for mid, cl in plan.items():
        day = gap.loc[gap.match_id == mid, "date"].iloc[0]
        for sid, km, tz in cl:
            if sid not in cache:
                a, b = span[sid]
                usaf = f"{int(wmo[sid]):05d}0"
                url = ("https://www.ncei.noaa.gov/access/services/data/v1?dataset=global-hourly"
                       f"&stations={usaf}99999&startDate={(a - pd.Timedelta(days=1)).date()}"
                       f"&endDate={(b + pd.Timedelta(days=1)).date()}&dataTypes=TMP,DEW,WND,AA1&format=csv")
                raw = get(url, RAW / f"{sid}_{a.date()}_{b.date()}.csv")
                cache[sid] = parse(raw) if raw else None
                if raw:
                    receipts[sid] = dict(url=url, sha256=hashlib.sha256(raw).hexdigest(), rows=0 if cache[sid] is None
                                         else int(len(cache[sid])))
            df = cache[sid]
            if df is None:
                continue
            w = W.windows(df, tz, day)
            if w:
                w.update(wx_station=f"ncei:{sid}", wx_station_km=km)
                upd[mid] = w
                filled += 1
                break
    print("filled", filled, "of", len(gap), round(time.time() - t0), flush=True)
    wx = wx.set_index("match_id")
    for mid, w in upd.items():
        for k, v in w.items():
            wx.loc[mid, k] = v
    wx = wx.reset_index()
    wx.to_parquet(OUT / "weather_matches.parquet")
    cols = [c for c in F.GROUPS["weather"]]
    b2 = base.drop(columns=[c for c in cols + ["wx_station"] if c in base]).merge(
        wx[["match_id", *[c for c in cols if c in wx], "wx_station"]], on="match_id", how="left")
    assert len(b2) == len(base)
    b2.to_parquet(OUT / "features_improve.parquet")
    (OUT / "receipts_ncei.json").write_text(json.dumps(
        {"built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "gap_matches": int(len(gap)),
         "filled": int(filled), "stations": receipts}, indent=1))


if __name__ == "__main__":
    main()
