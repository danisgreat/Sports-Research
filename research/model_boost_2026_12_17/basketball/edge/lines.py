"""Opening and closing lines for the NBA (and NBL/WNBA where ESPN has them).  EVALUATION ONLY - never a model input.

SBR   sportsbookreviewsonline.com NBA season pages 2007-08 .. 2022-23 (stop 16 Jan 2023; downloaded by closing.py,
      read here read-only): 'Open' and 'Close' columns - the spread sits on the favourite's row, the total on the
      other row.  No prices in the archive: -110 (1.909) assumed both sides, open and close.
ESPN  sports.core.api.espn.com competition odds (fetch.py): per provider, open and close spread and total WITH their
      prices.  Per game we take the median line across sportsbooks (live-odds feeds and the 'accuscore' model feed
      excluded) for open and for close, and the median decimal price of the books quoting that median line.
"""
import gzip
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
EP = PRIV / "edge"
SBR = PRIV / "closing/sbr"
NBA = "Basketball/NBA"

NBA_KEY = {
    "ATL": ["Atlanta", "Atlanta Hawks"], "BOS": ["Boston", "Boston Celtics"],
    "BKN": ["Brooklyn", "NewJersey", "New Jersey", "Brooklyn Nets", "New Jersey Nets"],
    "CHA": ["Charlotte", "Charlotte Bobcats", "Charlotte Hornets"], "CHI": ["Chicago", "Chicago Bulls"],
    "CLE": ["Cleveland", "Cleveland Cavaliers"], "DAL": ["Dallas", "Dallas Mavericks"],
    "DEN": ["Denver", "Denver Nuggets"], "DET": ["Detroit", "Detroit Pistons"],
    "GSW": ["GoldenState", "Golden State", "Golden State Warriors"], "HOU": ["Houston", "Houston Rockets"],
    "IND": ["Indiana", "Indiana Pacers"], "LAC": ["LAClippers", "LA Clippers", "Los Angeles Clippers"],
    "LAL": ["LALakers", "LA Lakers", "Los Angeles Lakers"], "MEM": ["Memphis", "Memphis Grizzlies"],
    "MIA": ["Miami", "Miami Heat"], "MIL": ["Milwaukee", "Milwaukee Bucks"],
    "MIN": ["Minnesota", "Minnesota Timberwolves"],
    "NOP": ["NewOrleans", "New Orleans", "New Orleans Hornets", "New Orleans Pelicans"],
    "NYK": ["NewYork", "New York", "New York Knicks"],
    "OKC": ["OklahomaCity", "Oklahoma City", "Oklahoma City Thunder", "Seattle", "Seattle SuperSonics"],
    "ORL": ["Orlando", "Orlando Magic"], "PHI": ["Philadelphia", "Philadelphia 76ers"],
    "PHX": ["Phoenix", "Phoenix Suns"], "POR": ["Portland", "Portland Trail Blazers"],
    "SAC": ["Sacramento", "Sacramento Kings"], "SAS": ["SanAntonio", "San Antonio", "San Antonio Spurs"],
    "TOR": ["Toronto", "Toronto Raptors"], "UTA": ["Utah", "Utah Jazz"], "WAS": ["Washington", "Washington Wizards"],
}
ALIAS = {n.lower().replace(" ", ""): k for k, v in NBA_KEY.items() for n in v}


def key(name):
    return ALIAS.get(str(name).lower().replace(" ", ""))


def num(v):
    s = str(v).strip().lower()
    if s in ("pk", "pick", "p"):
        return 0.0
    try:
        x = float(s.replace("½", ".5"))
        return x if math.isfinite(x) else None
    except ValueError:
        return None


def _split(va, vb):
    """(away row value, home row value) -> (spread_home, total); spread on the favourite's row"""
    if va is None or vb is None:
        return None, None
    lo, hi = (va, vb) if va <= vb else (vb, va)
    if hi >= 100 and lo < 60:
        if va == vb:
            return None, hi
        return (lo if va == lo else -lo), hi
    return None, None


def parse_sbr():
    rows = []
    for f in sorted(SBR.glob("nba-odds-*.html")):
        y0 = int(f.name[9:13])
        t = pd.read_html(f, flavor="lxml")[0]
        t.columns = [str(c) for c in t.iloc[0]]
        t = t.iloc[1:].reset_index(drop=True)
        year, prev_m, i = y0, None, 0
        while i < len(t) - 1:
            a, b = t.iloc[i], t.iloc[i + 1]
            try:
                ra, rb, da, db = int(a.Rot), int(b.Rot), int(a.Date), int(b.Date)
            except (TypeError, ValueError):
                i += 1
                continue
            if not (rb == ra + 1 and da == db):
                i += 1
                continue
            i += 2
            m, dd = da // 100, da % 100
            if prev_m is not None and m < prev_m - 3:
                year += 1
            prev_m = m
            so, to = _split(num(a.Open), num(b.Open))
            sc, tc = _split(num(a.Close), num(b.Close))
            rows.append({"src": "SBR", "date": f"{year}-{m:02d}-{dd:02d}", "hk": key(b.Team), "ak": key(a.Team),
                         "sp_open": so, "sp_close": sc, "to_open": to, "to_close": tc,
                         "ml_h_close": _am2dec(b.ML), "ml_a_close": _am2dec(a.ML), "ml_h_open": np.nan, "ml_a_open": np.nan})
    d = pd.DataFrame(rows)
    for c in ("dec_h_open", "dec_a_open", "dec_h_close", "dec_a_close", "dec_o_open", "dec_u_open", "dec_o_close", "dec_u_close"):
        d[c] = 1 + 100 / 110
    d["price_assumed"] = 1
    return d


def _am2dec(v):
    x = num(v) if v is not None else None
    if x is None or abs(x) < 100:
        return np.nan
    return 1 + (x / 100 if x > 0 else 100 / -x)


def parse_espn():
    f = EP / "odds/espn_core_odds.jsonl.gz"
    rows = []
    with gzip.open(f, "rt") as fh:
      try:
        for line in fh:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            body = r.get("body") or {}
            for it in body.get("items") or []:
                pn = it.get("provider", {}).get("name", "")
                if "live" in pn.lower() or pn.lower() == "accuscore":
                    continue
                h, a = it.get("homeTeamOdds") or {}, it.get("awayTeamOdds") or {}
                rec = {"league": r["league"], "event": r["event"], "provider": pn}
                for w in ("open", "close"):
                    if w == "close" and "close" not in h:     # older items carry only 'current' (final = closing)
                        h = {**h, "close": h.get("current")}
                        a = {**a, "close": a.get("current")}
                        it = {**it, "close": it.get("current")}
                    hp = (h.get(w) or {}).get("pointSpread") or {}
                    sp = num(hp.get("american")) if hp.get("american") is not None else None
                    rec[f"sp_{w}"] = sp
                    rec[f"dec_h_{w}"] = _am2dec(((h.get(w) or {}).get("spread") or {}).get("american"))
                    rec[f"dec_a_{w}"] = _am2dec(((a.get(w) or {}).get("spread") or {}).get("american"))
                    rec[f"ml_h_{w}"] = _am2dec(((h.get(w) or {}).get("moneyLine") or {}).get("american"))
                    rec[f"ml_a_{w}"] = _am2dec(((a.get(w) or {}).get("moneyLine") or {}).get("american"))
                    tt = (it.get(w) or {})
                    tv = (tt.get("total") or {}).get("american")
                    rec[f"to_{w}"] = num(str(tv).lstrip("ou")) if tv is not None else None
                    rec[f"dec_o_{w}"] = _am2dec((tt.get("over") or {}).get("american"))
                    rec[f"dec_u_{w}"] = _am2dec((tt.get("under") or {}).get("american"))
                rows.append(rec)
      except EOFError:     # file still being written by fetch.py
        pass
    d = pd.DataFrame(rows)
    return d


def consensus(d):
    """median line per game across books; price = median decimal among books quoting that line (nan -> -110)"""
    out = []
    for (lg, ev), g in d.groupby(["league", "event"]):
        rec = {"league": lg, "event": ev, "n_books": len(g)}
        for c in ("ml_h_open", "ml_a_open", "ml_h_close", "ml_a_close"):
            x = g[c].dropna()
            rec[c] = float(np.median(x)) if len(x) else np.nan
        for w in ("open", "close"):
            for fam, lc, pc in (("sp", f"sp_{w}", (f"dec_h_{w}", f"dec_a_{w}")), ("to", f"to_{w}", (f"dec_o_{w}", f"dec_u_{w}"))):
                v = pd.to_numeric(g[lc], errors="coerce")
                v = v[np.isfinite(v)]
                if fam == "to":
                    v = v[v > 100]
                if not len(v):
                    rec[lc] = np.nan
                    rec[pc[0]] = rec[pc[1]] = np.nan
                    continue
                med = float(np.median(v))
                med = round(med * 2) / 2
                rec[lc] = med
                sel = g.loc[pd.to_numeric(g[lc], errors="coerce").eq(med)]
                for c in pc:
                    x = sel[c].dropna()
                    rec[c] = float(np.median(x)) if len(x) else np.nan
        out.append(rec)
    c = pd.DataFrame(out)
    for col in ("dec_h_open", "dec_a_open", "dec_h_close", "dec_a_close", "dec_o_open", "dec_u_open", "dec_o_close", "dec_u_close"):
        c[col + "_assumed"] = c[col].isna().astype(int)
        c[col] = c[col].fillna(1 + 100 / 110)
    c["src"] = "ESPN"
    c["game_id"] = "espn:" + c.event.astype(str)
    return c


def join_sbr(o, s):
    """attach SBR lines to model games (NBA): same date (+-1), same franchise keys, orientation from the keys"""
    o = o.copy()
    o["hk"], o["ak"] = o.home.map(key), o.away.map(key)
    s = s.dropna(subset=["hk", "ak"]).copy()
    s["d"] = pd.to_datetime(s.date)
    o["d"] = pd.to_datetime(o.date)
    got = []
    for off in (0, -1, 1):
        ss = s.assign(d=s.d + pd.Timedelta(days=off), off=abs(off))
        for flip in (False, True):
            r = ss.rename(columns={"hk": "ak", "ak": "hk"}) if flip else ss
            j = o[["game_id", "d", "hk", "ak"]].merge(r, on=["d", "hk", "ak"])
            j["flip"] = flip
            got.append(j)
    J = pd.concat(got).sort_values(["game_id", "off"]).drop_duplicates("game_id")
    fl = J.flip.to_numpy()
    for c in ("sp_open", "sp_close"):
        J[c] = np.where(fl, -J[c].astype(float), J[c].astype(float))
    for w in ("open", "close"):
        x, y = J[f"ml_h_{w}"].copy(), J[f"ml_a_{w}"].copy()
        J[f"ml_h_{w}"], J[f"ml_a_{w}"] = np.where(fl, y, x), np.where(fl, x, y)
    for w in ("open", "close"):
        x, y = J[f"dec_h_{w}"].copy(), J[f"dec_a_{w}"].copy()
        J[f"dec_h_{w}"], J[f"dec_a_{w}"] = np.where(fl, y, x), np.where(fl, x, y)
    return J.drop(columns=["d", "hk", "ak", "date"])
