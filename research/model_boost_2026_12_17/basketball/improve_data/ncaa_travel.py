"""NCAA D-I men: travel, time-zone shift, altitude and rest for every game (improvement round, DATA agent).

    python ncaa_travel.py build      # private tables/ncaa_rest_travel.parquet + committed params/ncaa_venues.csv
    python ncaa_travel.py value      # out-of-time value check on the boost model's walk-forward residuals

Inputs (all pre-game knowable: the schedule and venue are published before the game):
  * sportsdataverse ESPN men's college basketball schedules 2003-2027 (venue city/state, neutral flag), already in
    the boost round's private raw folder (receipts in tables/receipts.csv there);
  * US Census Bureau 2023 Gazetteer places file (city -> internal point lat/lon), receipt in improve_data/receipts.csv;
    a short manual table for venues outside the US states (Bahamas, Virgin Islands, Mexico, Canada, Europe ...);
  * a manual elevation table for high-altitude college towns (metres; every other site counts as 200 m).
Per game and side: rest days since the team's previous game (cap 10), back-to-back, travel_km from the previous game's
site to this site (first game of a season: from the team's home base), tz_shift (hours; + = moved east), km from home
base, site altitude and the team's home-base altitude.  A team's home base = its most frequent non-neutral home venue
in that season (else over all seasons).
"""
from __future__ import annotations

import glob
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
PRIV = PRIV0 / "improve_data"
NCAA = "Basketball/NCAA Division I Men"

STATE_TZ = {  # standard-time UTC offset of the state's main zone
    "CT": -5, "DE": -5, "DC": -5, "FL": -5, "GA": -5, "IN": -5, "KY": -5, "ME": -5, "MD": -5, "MA": -5, "MI": -5,
    "NH": -5, "NJ": -5, "NY": -5, "NC": -5, "OH": -5, "PA": -5, "RI": -5, "SC": -5, "VT": -5, "VA": -5, "WV": -5,
    "AL": -6, "AR": -6, "IL": -6, "IA": -6, "KS": -6, "LA": -6, "MN": -6, "MS": -6, "MO": -6, "NE": -6, "ND": -6,
    "OK": -6, "SD": -6, "TN": -6, "TX": -6, "WI": -6, "AZ": -7, "CO": -7, "ID": -7, "MT": -7, "NM": -7, "UT": -7,
    "WY": -7, "CA": -8, "NV": -8, "OR": -8, "WA": -8, "AK": -9, "HI": -10,
}
FOREIGN = {  # (lat, lon) for venues outside the US states
    "Bahamas": (25.08, -77.32), "Virgin Islands": (18.34, -64.93), "Mexico": (21.16, -86.85),
    "Puerto Rico": (18.45, -66.07), "Cayman Islands": (19.29, -81.37), "Jamaica": (18.47, -77.92),
    "GB": (51.51, -0.13), "England": (51.51, -0.13), "Northern Ireland": (54.60, -5.93), "PQ": (45.50, -73.57),
    "NB": (46.09, -64.78), "BC": (49.28, -123.12), "AB": (53.55, -113.49), "ON": (43.65, -79.38),
    "China": (31.23, 121.47), "Ireland": (53.35, -6.26), "Germany": (49.44, 7.60), "Italy": (40.85, 14.27),
}
ALT = {  # metres, high-altitude college towns / venues (>= 900 m)
    ("laramie", "WY"): 2184, ("colorado springs", "CO"): 1839, ("usaf academy", "CO"): 2210,
    ("air force academy", "CO"): 2210, ("boulder", "CO"): 1655, ("denver", "CO"): 1609, ("fort collins", "CO"): 1525,
    ("greeley", "CO"): 1430, ("logan", "UT"): 1382, ("provo", "UT"): 1387, ("salt lake city", "UT"): 1288,
    ("ogden", "UT"): 1310, ("orem", "UT"): 1440, ("cedar city", "UT"): 1780, ("flagstaff", "AZ"): 2106,
    ("albuquerque", "NM"): 1619, ("las cruces", "NM"): 1191, ("el paso", "TX"): 1140, ("reno", "NV"): 1373,
    ("pocatello", "ID"): 1360, ("bozeman", "MT"): 1461, ("missoula", "MT"): 978, ("billings", "MT"): 950,
    ("lubbock", "TX"): 992, ("cheyenne", "WY"): 1848, ("st george", "UT"): 860, ("boise", "ID"): 824,
}


def _city(s):
    s = str(s).lower().strip()
    s = s.replace("st.", "st").replace("saint ", "st ").replace("ft.", "fort").replace("mt.", "mount")
    return re.sub(r"[^a-z ]", "", s).strip()


def _gaz_city(name):
    """gazetteer NAME -> city key: drop the legal suffix; consolidated governments keep the first city"""
    s = str(name).lower().replace("(balance)", "").strip()
    if re.search(r"metropolitan government|metro government|urban county|unified government|consolidated", s):
        s = re.split(r"[-/]", s)[0]
    s = re.sub(r"\s+(city|town|village|cdp|borough|municipality|comunidad|zona urbana)$", "", s.strip())
    s = re.sub(r"^urban ", "", s)
    return _city(s)


MANUAL = {  # venues whose city is not a Census place (towns, boroughs, campus CDPs)
    ("brooklyn", "NY"): (40.68, -73.98), ("queens", "NY"): (40.75, -73.85), ("bronx", "NY"): (40.86, -73.88),
    ("piscataway", "NJ"): (40.52, -74.46), ("fairfield", "CT"): (41.16, -73.26), ("chestnut hill", "MA"): (42.33, -71.17),
    ("university park", "PA"): (40.80, -77.86), ("storrs", "CT"): (41.81, -72.25), ("hamden", "CT"): (41.42, -72.90),
    ("west hartford", "CT"): (41.76, -72.74), ("new britain", "CT"): (41.66, -72.78), ("uncasville", "CT"): (41.43, -72.10),
    ("amherst", "MA"): (42.38, -72.52), ("villanova", "PA"): (40.04, -75.34), ("west point", "NY"): (41.39, -73.96),
    ("annapolis", "MD"): (38.98, -76.49), ("hanover", "NH"): (43.70, -72.29), ("durham", "NH"): (43.13, -70.93),
    ("kingston", "RI"): (41.48, -71.53), ("smithfield", "RI"): (41.92, -71.55), ("orono", "ME"): (44.88, -68.67),
    ("burlington", "VT"): (44.48, -73.21), ("lowell", "MA"): (42.64, -71.32), ("worcester", "MA"): (42.27, -71.80),
    ("easton", "MA"): (42.03, -71.13), ("north andover", "MA"): (42.70, -71.13), ("hempstead", "NY"): (40.71, -73.60),
    ("loudonville", "NY"): (42.71, -73.75), ("south orange", "NJ"): (40.74, -74.26), ("teaneck", "NJ"): (40.89, -74.01),
    ("west long branch", "NJ"): (40.29, -74.02), ("ewing", "NJ"): (40.27, -74.80), ("lawrenceville", "NJ"): (40.30, -74.73),
    ("mahwah", "NJ"): (41.09, -74.14), ("glassboro", "NJ"): (39.70, -75.11), ("emmitsburg", "MD"): (39.70, -77.33),
    ("towson", "MD"): (39.40, -76.61), ("catonsville", "MD"): (39.27, -76.73), ("princess anne", "MD"): (38.20, -75.69),
    ("college park", "MD"): (38.99, -76.94), ("moon township", "PA"): (40.52, -80.22), ("loretto", "PA"): (40.50, -78.63),
    ("radnor", "PA"): (40.04, -75.36), ("lewisburg", "PA"): (40.96, -76.88), ("blacksburg", "VA"): (37.23, -80.42),
    ("honolulu", "HI"): (21.30, -157.84), ("boise", "ID"): (43.62, -116.20), ("mount pleasant", "MI"): (43.60, -84.78),
    ("mount pleasant", "SC"): (32.83, -79.83), ("st bonaventure", "NY"): (42.08, -78.47), ("buies creek", "NC"): (35.41, -78.74),
    ("cullowhee", "NC"): (35.31, -83.18), ("boiling springs", "NC"): (35.25, -81.67), ("elon", "NC"): (36.10, -79.51),
    ("davidson", "NC"): (35.50, -80.85), ("chapel hill", "NC"): (35.91, -79.05), ("notre dame", "IN"): (41.70, -86.24),
    ("west lafayette", "IN"): (40.43, -86.91), ("university", "MS"): (34.37, -89.54), ("oxford", "MS"): (34.37, -89.52),
    ("mississippi state", "MS"): (33.45, -88.79), ("starkville", "MS"): (33.45, -88.82), ("lorman", "MS"): (31.87, -91.05),
    ("itta bena", "MS"): (33.49, -90.32), ("prairie view", "TX"): (30.09, -95.99), ("riverdale", "NY"): (40.89, -73.91),
    # added 18 Dec 2026 (second pass): consolidated cities / neighbourhoods the gazetteer names differently
    ("washington", "DC"): (38.90, -77.02), ("macon", "GA"): (32.84, -83.63), ("northridge", "CA"): (34.24, -118.53),
    ("staten island", "NY"): (40.58, -74.15), ("maui", "HI"): (20.88, -156.68), ("normal", "AL"): (34.78, -86.57),
    ("south easton", "MA"): (42.03, -71.10), ("pearl harbor", "HI"): (21.35, -157.95),
    ("fort campbell", "KY"): (36.66, -87.46), ("wilkes barre township", "PA"): (41.23, -75.86),
}


def gazetteer():
    g = pd.read_csv(PRIV / "raw/geo/2023_Gaz_place_national.txt", sep="\t", dtype=str)
    g.columns = [c.strip() for c in g.columns]
    g["city"] = g.NAME.map(_gaz_city)
    g["lat"] = g.INTPTLAT.astype(float)
    g["lon"] = g.INTPTLONG.str.strip().astype(float)
    g["aland"] = g.ALAND.astype(float)
    st = g.groupby("USPS")[["lat", "lon"]].mean()
    g = g.sort_values("aland", ascending=False).drop_duplicates(["city", "USPS"])
    out = {(r.city, r.USPS): (r.lat, r.lon) for r in g.itertuples(index=False)}
    out.update({("__state__", k): (v.lat, v.lon) for k, v in st.iterrows()})
    return out


def geocode(city, state, gz):
    if state in FOREIGN:
        return FOREIGN[state]
    c = _city(city)
    if (c, state) in MANUAL:
        return MANUAL[(c, state)]
    for k in (c, c.replace("st ", "saint "), c.split(" ")[0] if " " in c else None):
        if k and (k, state) in gz:
            return gz[(k, state)]
    return gz.get(("__state__", state))      # last resort: the state's mean place point (flagged by site_exact)


def tz_of(state, lon):
    return STATE_TZ.get(state, round(lon / 15.0))


def alt_of(city, state):
    return ALT.get((_city(city), state), 200)


def hav(la1, lo1, la2, lo2):
    r = math.pi / 180
    h = math.sin((la2 - la1) * r / 2) ** 2 + math.cos(la1 * r) * math.cos(la2 * r) * math.sin((lo2 - lo1) * r / 2) ** 2
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h)))


def build():
    fs = sorted(glob.glob(str(PRIV0 / "raw/sdv/espn_mens_college_basketball_schedules__mbb_schedule_*.parquet")))
    s = pd.concat([pd.read_parquet(f, columns=["game_id", "neutral_site", "venue_address_city", "venue_address_state",
                                               "venue_full_name"]) for f in fs])
    s["game_id"] = "espn:" + s.game_id.astype(str)
    s = s.drop_duplicates("game_id")
    o = pd.read_parquet(PRIV0 / "tables/oot_ext.parquet", columns=["game_id", "date", "competition", "home", "away",
                                                                   "neutral", "season"])
    o = o.loc[o.competition.eq(NCAA)].merge(s, on="game_id", how="left")
    gz = gazetteer()
    cache = {}
    lat, lon, tz, alt, exact = [], [], [], [], []
    for r in o.itertuples(index=False):
        key = (r.venue_address_city, r.venue_address_state)
        if key not in cache:
            ll = geocode(*key, gz) if isinstance(key[0], str) else None
            cache[key] = (ll, tz_of(key[1], ll[1]) if ll else None, alt_of(*key) if ll else None,
                          ll is not None and ll != gz.get(("__state__", key[1])))
        ll, z, a, ex = cache[key]
        exact.append(ex)
        lat.append(ll[0] if ll else np.nan)
        lon.append(ll[1] if ll else np.nan)
        tz.append(z if z is not None else np.nan)
        alt.append(a if a is not None else np.nan)
    o["site_lat"], o["site_lon"], o["site_tz"], o["site_alt"], o["site_exact"] = lat, lon, tz, alt, exact
    o = o.sort_values(["date", "game_id"]).reset_index(drop=True)
    # home base per team-season (mode of its non-neutral home sites), fallback all seasons
    hb = o.loc[o.neutral.eq(0) & o.site_lat.notna()]
    key = hb.groupby(["home", "season"])[["site_lat", "site_lon", "site_tz", "site_alt"]].agg(
        lambda x: x.round(3).mode().iloc[0])
    key_all = hb.groupby("home")[["site_lat", "site_lon", "site_tz", "site_alt"]].agg(lambda x: x.round(3).mode().iloc[0])
    # walk teams in time order
    prev = {}
    feats = {k: [] for k in ("rest", "b2b", "travel_km", "tz_shift", "km_home", "home_alt")}
    out = {f"{k}_{s}": [] for k in feats for s in ("h", "a")}
    for r in o.itertuples(index=False):
        site = (r.site_lat, r.site_lon, r.site_tz) if not np.isnan(r.site_lat) else None
        for side, team in (("h", r.home), ("a", r.away)):
            base = None
            if (team, r.season) in key.index:
                base = tuple(key.loc[(team, r.season)])
            elif team in key_all.index:
                base = tuple(key_all.loc[team])
            p = prev.get(team)
            if p is not None and p[3] == r.season:
                rest = (pd.Timestamp(r.date) - pd.Timestamp(p[0])).days
                from_ = p[1]
            else:
                rest, from_ = None, (base[:3] if base else None)
            out[f"rest_{side}"].append(min(rest, 10) if rest is not None else np.nan)
            out[f"b2b_{side}"].append(float(rest == 1) if rest is not None else np.nan)
            if site is not None and from_ is not None and not np.isnan(from_[0]):
                out[f"travel_km_{side}"].append(hav(from_[0], from_[1], site[0], site[1]))
                out[f"tz_shift_{side}"].append(site[2] - from_[2])
            else:
                out[f"travel_km_{side}"].append(np.nan)
                out[f"tz_shift_{side}"].append(np.nan)
            out[f"km_home_{side}"].append(hav(base[0], base[1], site[0], site[1]) if site and base else np.nan)
            out[f"home_alt_{side}"].append(base[3] if base else np.nan)
            prev[team] = (r.date, site if site is not None else p[1] if p else from_, None, r.season)
    for k, v in out.items():
        o[k] = v
    o["diff_travel_km"] = o.travel_km_h - o.travel_km_a
    o["diff_tz_abs"] = o.tz_shift_h.abs() - o.tz_shift_a.abs()
    o["diff_km_home"] = o.km_home_h - o.km_home_a
    o["alt_edge"] = (o.site_alt - o.home_alt_a).clip(lower=0) - (o.site_alt - o.home_alt_h).clip(lower=0)
    o["diff_rest"] = o.rest_h - o.rest_a
    (PRIV / "tables").mkdir(parents=True, exist_ok=True)
    o.to_parquet(PRIV / "tables/ncaa_rest_travel.parquet", index=False)
    # committed venue table for prediction time (home base, latest season available)
    last = key.reset_index().sort_values("season").drop_duplicates("home", keep="last")
    last = last.rename(columns={"home": "team", "site_lat": "lat", "site_lon": "lon", "site_tz": "tz",
                                "site_alt": "alt"})
    (HERE / "params").mkdir(exist_ok=True)
    last[["team", "lat", "lon", "tz", "alt", "season"]].round(4).to_csv(HERE / "params/ncaa_venues.csv", index=False)
    miss = o.loc[~o.site_exact.astype(bool)]
    rep = {"games": len(o), "site_geocoded": float(o.site_lat.notna().mean()),
           "site_exact_city": float(o.site_exact.mean()),
           "site_geocoded_since_2016": float(o.loc[o.date >= "2016"].site_lat.notna().mean()),
           "travel_known_both": float((o.travel_km_h.notna() & o.travel_km_a.notna()).mean()),
           "teams_with_home_base": int(len(last)),
           "ungeocoded_top": miss.groupby(["venue_address_city", "venue_address_state"]).size()
                                 .sort_values(ascending=False).head(15).to_dict()}
    (PRIV / "ncaa_travel_build.json").write_text(json.dumps({k: (v if not isinstance(v, dict) else
                                                                 {str(a): b for a, b in v.items()})
                                                             for k, v in rep.items()}, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k != "ungeocoded_top"}), flush=True)
    print(rep["ungeocoded_top"])


def value():
    """Does travel/tz/altitude add to the boost GBM forecast out of time?  Ridge on the walk-forward residuals
    (actual - gbm forecast), refit each 1 January on all earlier seasons from 2010; development years 2012-2022
    choose nothing here (one pre-set feature set); test years 2023-2026 reported once."""
    from sklearn.linear_model import Ridge
    t = pd.read_parquet(PRIV / "tables/ncaa_rest_travel.parquet")
    o = pd.read_parquet(PRIV0 / "tables/oot_ext.parquet", columns=["game_id", "hs", "as_", "gbm_m", "gbm_t", "ok"])
    d = t.merge(o, on="game_id")
    d = d.loc[d.ok & d.hs.notna() & d.gbm_m.notna()].copy()
    d["res_m"] = (d.hs - d.as_) - d.gbm_m
    d["res_t"] = (d.hs + d.as_) - d.gbm_t
    X = ["diff_travel_km", "diff_tz_abs", "alt_edge", "diff_km_home"]
    d["diff_travel_km"] /= 1000
    d["diff_km_home"] /= 1000
    d["alt_edge"] /= 1000
    d["sum_travel"] = (d.travel_km_h.fillna(0) + d.travel_km_a.fillna(0)) / 1000
    d["sum_tz"] = d.tz_shift_h.abs().fillna(0) + d.tz_shift_a.abs().fillna(0)
    XT = ["sum_travel", "sum_tz"]
    for c in X + XT:
        d[c] = d[c].fillna(0)
    d["year"] = d.date.str[:4].astype(int)
    rows = []
    preds_m, preds_t = pd.Series(0.0, index=d.index), pd.Series(0.0, index=d.index)
    for y in range(2012, 2027):
        tr = d.loc[(d.year < y) & (d.year >= 2010)]
        te = d.year.eq(y)
        if len(tr) < 1000 or not te.any():
            continue
        mm = Ridge(alpha=100).fit(tr[X], tr.res_m)
        mt = Ridge(alpha=100).fit(tr[XT], tr.res_t)
        preds_m[te] = mm.predict(d.loc[te, X])
        preds_t[te] = mt.predict(d.loc[te, XT])
        rows.append({"year": y, **{f"m_{c}": v for c, v in zip(X, mm.coef_)}, **{f"t_{c}": v for c, v in zip(XT, mt.coef_)}})
    d["pm"], d["pt"] = preds_m, preds_t
    res = []
    rng = np.random.default_rng(7)
    for lab, a, b in (("dev 2012-2022", 2012, 2022), ("test 2023-2026", 2023, 2026)):
        x = d.loc[(d.year >= a) & (d.year <= b)]
        for fam, r, p in (("margin", "res_m", "pm"), ("total", "res_t", "pt")):
            base = x[r].abs()
            new = (x[r] - x[p]).abs()
            diff = (new - base).to_numpy()
            bs = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(2000)]
            res.append({"period": lab, "family": fam, "games": len(x), "mae_base": base.mean(), "mae_travel": new.mean(),
                        "diff": diff.mean(), "lo": np.percentile(bs, 2.5), "hi": np.percentile(bs, 97.5)})
    r = pd.DataFrame(res)
    (HERE / "results").mkdir(exist_ok=True)
    r.round(5).to_csv(HERE / "results/ncaa_travel_value.csv", index=False)
    pd.DataFrame(rows).round(5).to_csv(HERE / "results/ncaa_travel_coefficients.csv", index=False)
    print(r.round(4).to_string())


def last_sites(n=3):
    """committed params/ncaa_last_site.csv: each team's last n game sites (date, lat, lon; neutral sites included) so
    features.ncaa_rest_travel_recent knows where a team last played (prediction time, no network)"""
    t = pd.read_parquet(PRIV / "tables/ncaa_rest_travel.parquet",
                        columns=["date", "home", "away", "neutral", "site_lat", "site_lon"])
    t = t.loc[t.site_lat.notna() & (t.date >= "2026-08-01")]
    long = pd.concat([t.rename(columns={"home": "team"})[["team", "date", "site_lat", "site_lon", "neutral"]],
                      t.rename(columns={"away": "team"})[["team", "date", "site_lat", "site_lon", "neutral"]]])
    long = long.sort_values(["team", "date"]).groupby("team").tail(n)
    long = long.rename(columns={"site_lat": "lat", "site_lon": "lon"}).round(4)
    long.to_csv(HERE / "params/ncaa_last_site.csv", index=False)
    print("last sites", long.shape, long.date.max())


if __name__ == "__main__":
    {"build": build, "value": value, "last_sites": last_sites}[sys.argv[1]]()
