#!/usr/bin/env python3
"""Home-city coordinates and time zones for every club in the ice hockey results table (improve round, 18 Dec 2026).

Inputs:
  team_cities.csv (committed, hand-assigned club -> home city, country, optional admin1 and date range; clubs whose home
    town was not verified are left blank and get no travel features)
  GeoNames cities1000 (https://download.geonames.org/export/dump/cities1000.zip, CC-BY 4.0, GeoNames.org), cached in the
    private raw/geonames folder with sha256 and retrieval time
  NHL clubs: arena coordinates from ../edge/edge.py ARENA (the edge round's fixed arena table)
Output (committed, small): arenas.csv  team,valid_from,valid_to,lat,lon,tz,geonames_id,city,cc,source
"""
import hashlib, os, sys, unicodedata
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey/improve_data")
GEO = os.path.join(PRIV, "raw", "geonames", "cities1000.txt")
NHL_TZ = {-5: "America/New_York", -6: "America/Chicago", -7: "America/Denver", -8: "America/Los_Angeles"}
NHL_TZ_OVERRIDE = {"Arizona Coyotes": "America/Phoenix", "Calgary Flames": "America/Edmonton",
                   "Edmonton Oilers": "America/Edmonton", "Vancouver Canucks": "America/Vancouver",
                   "Winnipeg Jets": "America/Winnipeg", "Toronto Maple Leafs": "America/Toronto",
                   "Montreal Canadiens": "America/Toronto", "Ottawa Senators": "America/Toronto"}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return s.replace("-", " ").replace("/", " ").strip()


def load_geo():
    cols = ["gid", "name", "ascii", "alt", "lat", "lon", "fclass", "fcode", "cc", "cc2", "a1", "a2", "a3", "a4", "pop",
            "elev", "dem", "tz", "mod"]
    g = pd.read_csv(GEO, sep="\t", header=None, names=cols, usecols=["gid", "name", "ascii", "alt", "lat", "lon", "cc",
                                                                       "a1", "pop", "tz"], dtype=str, quoting=3)
    g["pop"] = pd.to_numeric(g["pop"], errors="coerce").fillna(0)
    return g


def resolve(g, city, cc, a1):
    sub = g[g.cc == cc]
    if isinstance(a1, str) and a1:
        sub = sub[sub.a1 == a1]
    n = norm(city)
    m = sub[(sub.ascii.map(norm) == n) | (sub.name.map(norm) == n)]
    if m.empty:
        m = sub[sub.alt.fillna("").map(lambda a: n in {norm(x) for x in a.split(",")})]
    if m.empty:
        return None
    return m.sort_values("pop", ascending=False).iloc[0]


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "edge"))
    tc = pd.read_csv(os.path.join(HERE, "team_cities.csv"), dtype=str, keep_default_na=False)
    g = load_geo()
    out, bad = [], []
    for r in tc.itertuples():
        if not r.city:
            out.append(dict(team=r.team, valid_from=r.valid_from, valid_to=r.valid_to, lat=None, lon=None, tz="",
                            geonames_id="", city="", cc=r.cc, source="unknown (" + r.note + ")"))
            continue
        x = resolve(g, r.city, r.cc, r.admin1)
        if x is None:
            bad.append((r.team, r.city, r.cc))
            continue
        out.append(dict(team=r.team, valid_from=r.valid_from, valid_to=r.valid_to, lat=float(x.lat), lon=float(x.lon),
                        tz=x.tz, geonames_id=x.gid, city=x["name"], cc=r.cc, source="geonames cities1000"))
    # NHL arenas from the edge round (exact arena coordinates); time zone from the standard offset (+ overrides)
    import re
    src = open(os.path.join(os.path.dirname(HERE), "edge", "edge.py")).read()
    for team, lat, lon, off in re.findall(r'"([A-Z][A-Za-z. ]+)": \(([-\d.]+), ([-\d.]+), (-\d)\)', src):
        out.append(dict(team=team, valid_from="", valid_to="" if team != "Winnipeg Jets" else "", lat=float(lat),
                        lon=float(lon), tz=NHL_TZ_OVERRIDE.get(team, NHL_TZ[int(off)]), geonames_id="", city="",
                        cc="US/CA", source="edge.py ARENA"))
    # Atlanta Thrashers (franchise now Winnipeg) until 2011-07-01
    for o in out:
        if o["team"] == "Winnipeg Jets" and o["source"] == "edge.py ARENA":
            o["valid_from"] = "2011-07-01"
    out.append(dict(team="Winnipeg Jets", valid_from="", valid_to="2011-07-01", lat=33.757, lon=-84.396,
                    tz="America/New_York", geonames_id="", city="Atlanta", cc="US", source="edge.py ATLANTA"))
    d = pd.DataFrame(out)
    d.to_csv(os.path.join(HERE, "arenas.csv"), index=False)
    print("rows", len(d), "unresolved", bad, "unknown", (d.lat.isna()).sum())
    sha = hashlib.sha256(open(os.path.join(PRIV, "raw", "geonames", "cities1000.zip"), "rb").read()).hexdigest()
    ret = open(os.path.join(PRIV, "raw", "geonames", "cities1000.retrieved")).read().strip()
    rp = os.path.join(PRIV, "tables", "receipts.csv")
    os.makedirs(os.path.dirname(rp), exist_ok=True)
    with open(rp, "a") as f:
        f.write(f"geonames_cities1000,https://download.geonames.org/export/dump/cities1000.zip,{ret},{sha}\n")


if __name__ == "__main__":
    main()
