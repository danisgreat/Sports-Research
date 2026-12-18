"""Closing-line test for the American football model (owner decision 18 Dec 2026; evaluation only).

    python closing.py fetch     download / cache closing lines (private, ~/sports_private_data/.../closing/)
    python closing.py join      join closing lines to the model's walk-forward games (private joined table)
    python closing.py test      write results/closing_line_test.csv and results/closing_line_summary.csv
    python closing.py all       all three

Rules kept: the model, its parameters and its fold predictions are NOT changed. Closing lines and prices are read only
here, after the model was chosen, and only to evaluate it; they never enter a fit, prior or selection. Raw price files
and the per-game joined table stay private; only aggregate tables are written to results/.

Sources (one per competition-season; first listed wins when two overlap):
  NFL 2016-2026            nflverse games.csv (spread_line, total_line, moneylines, spread/total prices = closing
                           consensus). Joined exactly on nflverse game_id (= the table's source_ref).
  NFL 2016-2021 (check)    sportsbookreviewsonline.com NFL archive pages (Close column) - cross-check only.
  NCAA FBS/FCS seasons 2015-16 .. 2022-23   sportsbookreviewsonline.com NCAA football archive pages ("Close" column;
                           the larger number of a pair is the total, the smaller the spread of the favourite; ML gives
                           closing moneylines). Joined by date (+-1 day) and team names through an explicit alias table.
  NFL preseason 2016-2021  sportsbookreviewsonline.com NFL preseason pages, same layout.
  NCAA 2023-2026, NFL preseason 2022-2026   ESPN site API game summary "pickcenter" (the provider's last pregame line,
                           used under the owner's ESPN override; joined exactly on the ESPN event id = source_ref).
                           The run of 18 Dec 2026 was stopped by a 403 from site.api.espn.com at 02:11 UTC after 596
                           summaries (other agents were using the same host); it was not retried. Pickcenter is empty
                           for most 2023 games, so NCAA 2023-2026 and preseason 2023-2026 remain almost uncovered.
  CFL                      no reachable source found (aussportsbetting.com answers with a Cloudflare challenge, which is
                           not bypassed); reported as unmatched.
Every request: at most one per 1.1 s per host; receipts (url, status, bytes, sha256, UTC time) in closing/receipts.csv.
A 403/429 stops the fetch (never get round a refusal).
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys
import threading
import time

import numpy as np
import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model as M  # noqa: E402

CL = os.path.join(M.PRIV, "closing")
RES = os.path.join(HERE, "results")
SBR = "https://www.sportsbookreviewsonline.com/scoresoddsarchives/{slug}/"
NFLVERSE = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
ESPN_SUM = "https://site.api.espn.com/apis/site/v2/sports/football/{league}/summary"
BREAK_EVEN = 110 / 210  # 52.38%
_last: dict = {}
_lock = threading.Lock()


# ----------------------------------------------------------------------------------------------------------- fetch
def _get(url, params=None):
    host = url.split("/")[2]
    with _lock:  # request starts at least 1.1 s apart per host, whatever the number of threads
        wait = 1.1 - (time.time() - _last.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
    r = None
    for attempt in range(3):
        try:
            r = requests.get(url, params=params, timeout=60, headers={"User-Agent": "Mozilla/5.0 (research-client)"})
            break
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
    if r is None:
        raise RuntimeError("failed " + url)
    with _lock, open(os.path.join(CL, "receipts.csv"), "a", newline="") as f:
        csv.writer(f).writerow([r.url, r.status_code, len(r.content), hashlib.sha256(r.content).hexdigest(),
                                dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")])
    if r.status_code in (403, 429):
        raise SystemExit(f"stopped: {r.status_code} from {host} (never get round a refusal)")
    return r


def sbr_slugs():
    out = [f"nfl-odds-{y}-{str(y + 1)[2:]}" for y in range(2015, 2022)]
    out += [f"nfl-preseason-odds-{y}-{str(y + 1)[2:]}" for y in (2016, 2017, 2018, 2019, 2021)]
    out += [f"ncaa-football-{y}-{str(y + 1)[2:]}" for y in range(2015, 2023)]
    return out


def fetch_sbr():
    os.makedirs(os.path.join(CL, "sbr"), exist_ok=True)
    for slug in sbr_slugs():
        fn = os.path.join(CL, "sbr", slug + ".html")
        if os.path.exists(fn) and os.path.getsize(fn) > 10000:
            continue
        r = _get(SBR.format(slug=slug))
        if r.status_code == 200:
            open(fn, "wb").write(r.content)
        print(slug, r.status_code, len(r.content), flush=True)


def fetch_nflverse():
    fn = os.path.join(CL, "nflverse_games_full.csv")
    if not os.path.exists(fn):
        r = _get(NFLVERSE)
        open(fn, "wb").write(r.content)


def espn_targets(full_fcs=False):
    d = M.load()
    yr = d.date.str[:4].astype(int)
    ncaa = d.comp.isin(["NCAA FBS", "NCAA FCS"]) & (d.season >= 2023)
    pre = d.comp.eq("NFL Preseason") & (yr >= 2022)
    # every FBS-listed game and NFL preseason game; FCS-only games (rarely priced) as a 300-game coverage sample
    t = d[(ncaa | pre) & d.source_ref.astype(str).str.startswith("espn:")]
    lg = np.where(t.comp.eq("NFL Preseason"), "nfl", "college-football")
    ids = t.source_ref.str[5:].to_numpy()
    fcs = np.where(t.comp.eq("NCAA FCS").to_numpy())[0]
    fcs_sample = set(np.random.default_rng(20261218).choice(fcs, size=min(300, len(fcs)), replace=False).tolist())
    keep = [i for i in range(len(t)) if t.comp.iat[i] != "NCAA FCS" or (i in fcs_sample) or full_fcs]
    out = [(ids[i], lg[i]) for i in keep]
    # cross-check sample: 200 FBS games of seasons 2021-2022 that sportsbookreviewsonline also covers
    x = d[d.comp.eq("NCAA FBS") & d.season.isin([2021, 2022]) & d.source_ref.astype(str).str.startswith("espn:")
          & (d.date < "2022-11-15")]
    xs = x.sample(200, random_state=20261218).source_ref.str[5:].tolist()
    return [(e, "college-football") for e in xs] + out


def fetch_espn(full_fcs=False, workers=3):
    """Game summaries, request starts paced 1.1 s apart on the host (threads only overlap the transfer time)."""
    from concurrent.futures import ThreadPoolExecutor
    out = os.path.join(CL, "espn_pickcenter")
    os.makedirs(out, exist_ok=True)
    rc = os.path.join(CL, "receipts.csv")
    if os.path.exists(rc) and "--resume-espn" not in sys.argv:
        refused = [ln for ln in open(rc) if "site.api.espn.com" in ln and (",403," in ln or ",429," in ln)]
        if refused:
            print("ESPN refused a request earlier (", refused[-1].split(",")[-1].strip(), "); not fetching again. "
                  "Pass --resume-espn only after checking that the host answers normally.")
            return
    todo = [(e, lg) for e, lg in espn_targets(full_fcs) if not os.path.exists(os.path.join(out, f"{e}.json"))]
    print("espn to fetch", len(todo), flush=True)
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(lambda a: _espn_one(out, *a), todo))


def _espn_one(out, eid, lg):
    fn = os.path.join(out, f"{eid}.json")
    r = _get(ESPN_SUM.format(league=lg), params={"event": eid})
    if r.status_code != 200:
        json.dump({"eid": eid, "status": r.status_code}, open(fn, "w"))
        return
    j = r.json()
    comp = (j.get("header") or {}).get("competitions", [{}])[0]
    keep = {"eid": eid, "league": lg, "date": comp.get("date"),
            "competitors": [{"homeAway": c.get("homeAway"), "id": (c.get("team") or {}).get("id"),
                             "name": (c.get("team") or {}).get("displayName"), "score": c.get("score")}
                            for c in comp.get("competitors", [])],
            "pickcenter": j.get("pickcenter") or [], "odds": j.get("odds") or []}
    json.dump(keep, open(fn, "w"))


# ------------------------------------------------------------------------------------------------------ parse SBR
def _num(x):
    s = str(x).strip().lower()
    if s in ("pk", "pick", "p", "pk'"):
        return 0.0
    s = s.replace("½", ".5").replace("\u00bd", ".5")
    s = re.sub(r"[ou]$", "", s)
    try:
        return float(s)
    except ValueError:
        return np.nan


def parse_sbr(slug):
    """One row per game: date, visitor, home, scores, closing spread (home, negative = home favoured), closing total,
    closing moneylines."""
    t = pd.read_html(os.path.join(CL, "sbr", slug + ".html"))[0]
    t.columns = [str(c).strip() for c in t.iloc[0]]
    t = t.iloc[1:].reset_index(drop=True)
    start = int(re.search(r"(\d{4})-\d{2}$", slug).group(1))
    rows = []
    i = 0
    while i + 1 < len(t):
        a, b = t.iloc[i], t.iloc[i + 1]
        if str(a["VH"]).strip() not in ("V", "N") or str(b["VH"]).strip() not in ("H", "N"):
            i += 1
            continue
        md = str(a["Date"]).strip().split(".")[0]
        try:
            mm, dd = int(md[:-2]), int(md[-2:])
        except ValueError:
            i += 2
            continue
        year = start if mm >= 7 else start + 1
        try:
            date = dt.date(year, mm, dd).isoformat()
        except ValueError:
            i += 2
            continue
        ca, cb = _num(a["Close"]), _num(b["Close"])
        spread_home = total = np.nan  # spread_home: home handicap (home + spread_home), i.e. negative when home favoured
        if np.isfinite(ca) and np.isfinite(cb):
            if ca > cb:  # visitor row holds the total, home is favoured by cb
                total, spread_home = ca, -cb
            elif cb > ca:  # home row holds the total, visitor favoured by ca
                total, spread_home = cb, ca
            else:
                total, spread_home = np.nan, np.nan
        rows.append(dict(src=slug, date=date, vis=str(a["Team"]).strip(), home=str(b["Team"]).strip(),
                         neutral=str(a["VH"]).strip() == "N", vs=_num(a["Final"]), hs=_num(b["Final"]),
                         spread_home=spread_home, total=total, ml_vis=_num(a.get("ML")), ml_home=_num(b.get("ML"))))
        i += 2
    out = pd.DataFrame(rows)
    # sanity: totals must look like totals and spreads like spreads; otherwise drop the line pair
    bad = (out.total < 20) | (out.total > 100) | (out.spread_home.abs() > 70)
    out.loc[bad, ["spread_home", "total"]] = np.nan
    return out


# ------------------------------------------------------------------------------------------ explicit alias tables
# sportsbookreviewsonline NCAA name -> ESPN team id(s) (the table's keys are "e<ESPN id>"). Names not listed here are
# resolved by exact normalised match against the ESPN names (location, display name, abbreviation) when unique, after
# expanding a trailing "St" to "State".
SBR_NCAA_ALIAS = {
    "ULLafayette": ["e309"], "CentralFlorida": ["e2116"], "MiamiFlorida": ["e2390"], "Mississippi": ["e145"],
    "AppalachianSt": ["e2026"], "MiamiOhio": ["e193"], "CincinnatiU": ["e2132"], "BuffaloU": ["e2084"],
    "PittsburghU": ["e221"], "MiddleTennSt": ["e2393"], "MiddleTennesseeState": ["e2393"], "NoIllinois": ["e2459"],
    "MinnesotaU": ["e135"], "TexSanAntonio": ["e2636"], "TennesseeU": ["e2633"], "SoIllinois": ["e79"],
    "NoDakotaState": ["e2449"], "NichollsSt": ["e2447"], "SouthDakotaSt": ["e2571"], "South Dakota St": ["e2571"],
    "SEMissouriSt": ["e2546"], "EastWashington": ["e331"], "CharlestonSou": ["e2127"], "SamHoustonSt": ["e2534"],
    "Sam Houston St": ["e2534"], "WashingtonU": ["e264"], "SoCarolinaSt": ["e2569"], "N.CarolinaA&T": ["e2448"],
    "N.CarolinaAT": ["e2448"], "HoustonU": ["e248"], "ArizonaU": ["e12"], "Miss.ValleySt": ["e2400"],
    "NCCentral": ["e2428"], "CentralConn.": ["e2115"], "ArkPineBluff": ["e2029"], "CSSacramento": ["e16"],
    "SacramentoSt": ["e16"], "NO.Colorado": ["e2458"], "LongIsland": ["e2341"], "LIU": ["e2341"],
    "SavannahSt": ["e2542"], "St.Thomas-Minn": ["e2900"], "St.ThomasMinn": ["e2900"], "TennChat": ["e236"],
    "VirginiaMilitary": ["e2678"], "Cal.PolySLO": ["e13"], "PortlandSt.": ["e2502"], "MississippiSt": ["e344"],
    "JacksonvilleSt": ["e55"], "NorthwesternSt": ["e2466"], "TennesseeSt": ["e2634"], "IllinoisSt": ["e2287"],
    "IndianaSt": ["e282"], "MurraySt": ["e93"], "IdahoSt": ["e304"], "WeberSt": ["e2692"], "YoungstownSt": ["e2754"],
    "JacksonSt": ["e2296"], "MontanaSt": ["e147"], "McNeeseSt": ["e2377"], "DelawareSt": ["e2169"],
    "KennesawSt": ["e338"], "AlcornSt": ["e2016"], "AlabamaSt": ["e2011"], "MoreheadSt": ["e2413"],
    "NorfolkSt": ["e2450"], "PortlandSt": ["e2502"], "MorganSt": ["e2415"],
}
# NFL city names on sportsbookreviewsonline -> the table's franchise codes (current codes for moved franchises).
SBR_NFL_ALIAS = {
    "Arizona": ["ARI"], "Atlanta": ["ATL"], "Baltimore": ["BAL"], "Buffalo": ["BUF"], "Carolina": ["CAR"],
    "Chicago": ["CHI"], "Cincinnati": ["CIN"], "Cleveland": ["CLE"], "Dallas": ["DAL"], "Denver": ["DEN"],
    "Detroit": ["DET"], "GreenBay": ["GB"], "Houston": ["HOU"], "Indianapolis": ["IND"], "Jacksonville": ["JAX"],
    "KCChiefs": ["KC"], "Kansas": ["KC"], "KansasCity": ["KC"], "LAChargers": ["LAC"], "SanDiego": ["LAC"],
    "LARams": ["LA"], "St.Louis": ["LA"], "LosAngeles": ["LA", "LAC"], "LVRaiders": ["LV"], "LasVegas": ["LV"],
    "Oakland": ["LV"], "Miami": ["MIA"], "Minnesota": ["MIN"], "NYGiants": ["NYG"], "NYJets": ["NYJ"],
    "NewEngland": ["NE"], "NewOrleans": ["NO"], "Philadelphia": ["PHI"], "Pittsburgh": ["PIT"], "SanFrancisco": ["SF"],
    "Seattle": ["SEA"], "Tampa": ["TB"], "TampaBay": ["TB"], "Tennessee": ["TEN"], "Washington": ["WAS"],
    "Washingtom": ["WAS"],
}
NFLVERSE_CODE = {"OAK": "LV", "SD": "LAC", "STL": "LA"}


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def ncaa_resolver(d):
    idx: dict = {}
    for side in ("home", "away"):
        for key, nm in zip(d[side], d[side + "_name"]):
            if isinstance(key, str) and key.startswith("e") and isinstance(nm, str):
                idx.setdefault(_norm(nm), set()).add(key)
    try:
        import final
        for key, nms in final.team_names(d).items():
            if key.startswith("e"):
                for nm in nms:
                    idx.setdefault(_norm(nm), set()).add(key)
    except Exception as exc:  # pragma: no cover
        print("team_names unavailable:", exc)

    def res(name):
        if name in SBR_NCAA_ALIAS:
            return set(SBR_NCAA_ALIAS[name])
        for cand in (name, re.sub(r"St\.?$", "State", name), re.sub(r"U$", "", name)):
            hit = idx.get(_norm(cand), set())
            if len(hit) == 1:
                return set(hit)
        return set()
    return res


def _join_by_teams(g, d, comps, resolve, label):
    """g: SBR rows; returns rows with table index 'row' (date +-1 day, both teams; either orientation)."""
    dd = pd.to_datetime(d.date)
    sub = d[d.comp.isin(comps)]
    by_day: dict = {}
    for i, day in zip(sub.index, dd[sub.index]):
        by_day.setdefault(day, []).append(i)
    rows, unres = [], set()
    for r in g.itertuples():
        hv, hh = resolve(r.vis), resolve(r.home)
        if not hv:
            unres.add(r.vis)
        if not hh:
            unres.add(r.home)
        found = None
        if hv and hh:
            day = pd.Timestamp(r.date)
            for k in (0, -1, 1):
                for i in by_day.get(day + pd.Timedelta(days=k), []):
                    if d.home[i] in hh and d.away[i] in hv:
                        found = (i, False)
                    elif d.home[i] in hv and d.away[i] in hh:
                        found = (i, True)
                    if found:
                        break
                if found:
                    break
        rr = r._asdict()
        rr["row"], rr["flip"] = (found if found else (None, False))
        rows.append(rr)
    out = pd.DataFrame(rows)
    out["label"] = label
    return out, unres


def _flip_line(df):
    """SBR rows whose home/visitor order is the reverse of the table's: swap to the table's orientation."""
    f = df.flip.astype(bool)
    df.loc[f, "spread_home"] = -df.loc[f, "spread_home"]
    df.loc[f, ["ml_vis", "ml_home"]] = df.loc[f, ["ml_home", "ml_vis"]].to_numpy()
    df.loc[f, ["vs", "hs"]] = df.loc[f, ["hs", "vs"]].to_numpy()
    return df


def _ml_ok(a, b):
    """Two American moneylines that make a plausible two-way market (overround 0-12%)."""
    def imp(x):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(x < 0, -x / (-x + 100.0), 100.0 / (x + 100.0))
    a, b = np.asarray(a, float), np.asarray(b, float)
    with np.errstate(invalid="ignore"):
        s = imp(a) + imp(b)
        return np.isfinite(s) & (np.abs(a) >= 100) & (np.abs(b) >= 100) & (s >= 1.0) & (s <= 1.12)


def espn_lines():
    rows = []
    for fn in os.listdir(os.path.join(CL, "espn_pickcenter")):
        j = json.load(open(os.path.join(CL, "espn_pickcenter", fn)))
        pcs = j.get("pickcenter") or []
        if not pcs:
            rows.append(dict(eid=j["eid"], has=False))
            continue
        pri = {"consensus": 0, "ESPN BET": 1, "DraftKings": 2, "Caesars Sportsbook": 3, "teamrankings": 4,
               "numberfire": 9}
        pcs = sorted(pcs, key=lambda p: pri.get((p.get("provider") or {}).get("name"), 5))
        p = next((x for x in pcs if x.get("spread") is not None or x.get("overUnder") is not None), pcs[0])
        h, a = p.get("homeTeamOdds") or {}, p.get("awayTeamOdds") or {}
        home = next((c for c in j.get("competitors", []) if c.get("homeAway") == "home"), {})
        away = next((c for c in j.get("competitors", []) if c.get("homeAway") == "away"), {})

        def f(x):
            try:
                return float(x)
            except (TypeError, ValueError):
                return np.nan
        rows.append(dict(eid=j["eid"], has=True, provider=(p.get("provider") or {}).get("name"),
                         espn_home_id=home.get("id"), espn_home_name=home.get("name"), espn_away_name=away.get("name"),
                         espn_hs=f(home.get("score")), espn_as=f(away.get("score")),
                         spread_home=f(p.get("spread")), total=f(p.get("overUnder")),
                         px_home=f(h.get("spreadOdds")), px_away=f(a.get("spreadOdds")),
                         px_over=f(p.get("overOdds")), px_under=f(p.get("underOdds")),
                         ml_home=f(h.get("moneyLine")), ml_away=f(a.get("moneyLine"))))
    return pd.DataFrame(rows)


def join():
    """Build the private per-game closing table: one source per game (nflverse > SBR > ESPN)."""
    d = M.load()
    new = np.load(os.path.join(M.PRIV, "folds/new.npz"))
    yr = d.date.str[:4].astype(int).to_numpy()
    oot = np.isfinite(new["pm"][:, 0]) & (yr >= 2016) & d.comp.ne("NCAA D2/D3").to_numpy()
    rep = []  # match-rate report rows
    parts = []
    # 1. NFL: nflverse closing consensus, exact game_id join
    g = pd.read_csv(os.path.join(CL, "nflverse_games_full.csv"), low_memory=False)
    g = g[g.gameday >= "2016-01-01"]
    pos = {s: i for i, s in enumerate(d.source_ref.astype(str))}
    g["row"] = g.game_id.map(pos)
    for c in (2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026):
        gg = g[g.season.eq(c) & g.home_score.notna()]
        rep.append(dict(competition="NFL", season=c, source="nflverse games.csv", source_games=len(gg),
                        with_line=int(gg.spread_line.notna().sum()), matched=int(gg.row.notna().sum())))
    g = g[g.row.notna() & g.spread_line.notna()]
    parts.append(pd.DataFrame(dict(row=g.row.astype(int), source="nflverse", spread_home=-g.spread_line,
                                   total=g.total_line, px_home=g.home_spread_odds, px_away=g.away_spread_odds,
                                   px_over=g.over_odds, px_under=g.under_odds, ml_home=g.home_moneyline,
                                   ml_away=g.away_moneyline, src_hs=g.home_score, src_as=g.away_score)))
    # 2. SBR NCAA + NFL preseason (and NFL as a cross-check of nflverse)
    res_ncaa = ncaa_resolver(d)
    unres_all = {}
    xchk = None
    for slug in sbr_slugs():
        s = parse_sbr(slug)
        if slug.startswith("ncaa"):
            comps, resolve = ["NCAA FBS", "NCAA FCS"], res_ncaa
        else:
            comps = ["NFL Preseason"] if "preseason" in slug else ["NFL"]
            resolve = lambda n: set(SBR_NFL_ALIAS.get(n, []))  # noqa: E731
        j, unres = _join_by_teams(s, d, comps, resolve, slug)
        j = _flip_line(j)
        unres_all[slug] = sorted(unres)
        season = int(re.search(r"(\d{4})-\d{2}$", slug).group(1))
        m = j.row.notna()
        sc = m & (j.hs.to_numpy() == d.hs.reindex(j.row.fillna(-1).astype(int)).to_numpy()) & \
            (j.vs.to_numpy() == d.as_.reindex(j.row.fillna(-1).astype(int)).to_numpy())
        rep.append(dict(competition="NCAA" if slug.startswith("ncaa") else ("NFL Preseason" if "preseason" in slug
                        else "NFL (cross-check)"), season=season, source="sportsbookreviewsonline " + slug,
                        source_games=len(j), with_line=int(j.spread_home.notna().sum()), matched=int(m.sum()),
                        score_agrees=int(sc.sum()), unresolved_names="; ".join(sorted(unres))[:300]))
        if slug.startswith("nfl-odds"):
            xchk = pd.concat([xchk, j[m]]) if xchk is not None else j[m]
            continue
        j = j[m & sc & j.spread_home.notna()]
        ok = _ml_ok(j.ml_home, j.ml_vis)
        parts.append(pd.DataFrame(dict(row=j.row.astype(int), source="sbr", spread_home=j.spread_home, total=j.total,
                                       px_home=np.nan, px_away=np.nan, px_over=np.nan, px_under=np.nan,
                                       ml_home=np.where(ok, j.ml_home, np.nan), ml_away=np.where(ok, j.ml_vis, np.nan),
                                       src_hs=j.hs, src_as=j.vs)))
    # 3. ESPN pickcenter (exact event id join)
    e = espn_lines()
    pos_e = {s[5:]: i for i, s in enumerate(d.source_ref.astype(str)) if s.startswith("espn:")}
    e["row"] = e.eid.astype(str).map(pos_e)
    e = e[e.row.notna()].copy()
    e["row"] = e.row.astype(int)
    e["comp"] = d.comp.to_numpy()[e.row]
    e["season"] = d.season.to_numpy()[e.row]
    # orientation check: ESPN home vs the table's home (ids for college, names for the NFL)
    th = d.home.to_numpy()[e.row]
    thn = d.home_name.astype(str).to_numpy()[e.row]
    same = np.array([(("e" + str(a)) == b) or (str(n) == c) for a, b, n, c in
                     zip(e.espn_home_id, th, e.espn_home_name, thn)])
    e["flip"] = ~same
    f = e.flip.to_numpy()
    e.loc[f, "spread_home"] = -e.loc[f, "spread_home"]
    for a_, b_ in (("px_home", "px_away"), ("ml_home", "ml_away"), ("espn_hs", "espn_as")):
        e.loc[f, [a_, b_]] = e.loc[f, [b_, a_]].to_numpy()
    for (comp, season), gg in e.groupby(["comp", "season"]):
        rep.append(dict(competition=comp, season=int(season), source="ESPN summary pickcenter", source_games=len(gg),
                        with_line=int((gg.has & gg.spread_home.notna()).sum()), matched=len(gg),
                        score_agrees=int(((gg.espn_hs == d.hs.to_numpy()[gg.row]) &
                                          (gg.espn_as == d.as_.to_numpy()[gg.row])).sum()),
                        with_score=int(gg.espn_hs.notna().sum())))
    ee = e[e.has & (e.spread_home.notna() | e.total.notna())]
    ok = _ml_ok(ee.ml_home, ee.ml_away)
    parts.append(pd.DataFrame(dict(row=ee.row, source="espn", spread_home=ee.spread_home, total=ee.total,
                                   px_home=ee.px_home, px_away=ee.px_away, px_over=ee.px_over, px_under=ee.px_under,
                                   ml_home=np.where(ok, ee.ml_home, np.nan), ml_away=np.where(ok, ee.ml_away, np.nan),
                                   src_hs=ee.espn_hs, src_as=ee.espn_as)))
    allp = pd.concat(parts, ignore_index=True)
    prio = allp.source.map({"nflverse": 0, "sbr": 1, "espn": 2})
    allp = allp.assign(prio=prio).sort_values(["row", "prio"])
    # cross-checks between sources on the same game (before dropping duplicates)
    xc = []
    for a_, b_ in (("sbr", "espn"),):
        A = allp[allp.source.eq(a_)].drop_duplicates("row").set_index("row")
        B = allp[allp.source.eq(b_)].drop_duplicates("row").set_index("row")
        k = A.index.intersection(B.index)
        if len(k):
            xc.append(dict(pair=f"{a_} vs {b_}", games=len(k),
                           spread_within_0_5=int((np.abs(A.spread_home[k] - B.spread_home[k]) <= 0.5).sum()),
                           spread_within_1_5=int((np.abs(A.spread_home[k] - B.spread_home[k]) <= 1.5).sum()),
                           total_within_0_5=int((np.abs(A.total[k] - B.total[k]) <= 0.5).sum()),
                           total_within_1_5=int((np.abs(A.total[k] - B.total[k]) <= 1.5).sum()),
                           mean_abs_spread_diff=float(np.abs(A.spread_home[k] - B.spread_home[k]).mean()),
                           mean_abs_total_diff=float(np.abs(A.total[k] - B.total[k]).mean())))
    if xchk is not None:
        nv = allp[allp.source.eq("nflverse")].drop_duplicates("row").set_index("row")
        xk = xchk.set_index(xchk.row.astype(int))
        xk = xk[~xk.index.duplicated()]
        k = nv.index.intersection(xk.index)
        xc.append(dict(pair="nflverse vs sbr (NFL 2015-16..2021-22)", games=len(k),
                       spread_within_0_5=int((np.abs(nv.spread_home[k] - xk.spread_home[k]) <= 0.5).sum()),
                       spread_within_1_5=int((np.abs(nv.spread_home[k] - xk.spread_home[k]) <= 1.5).sum()),
                       total_within_0_5=int((np.abs(nv.total[k] - xk.total[k]) <= 0.5).sum()),
                       total_within_1_5=int((np.abs(nv.total[k] - xk.total[k]) <= 1.5).sum()),
                       mean_abs_spread_diff=float(np.abs(nv.spread_home[k] - xk.spread_home[k]).mean()),
                       mean_abs_total_diff=float(np.abs(nv.total[k] - xk.total[k]).mean())))
    one = allp.drop_duplicates("row", keep="first").drop(columns="prio")
    one = one[oot[one.row.to_numpy()]]  # out-of-time test games only (2016-2026 folds; D2/D3 never evaluated)
    one["comp"] = d.comp.to_numpy()[one.row]
    one["season"] = d.season.to_numpy()[one.row]
    one["date"] = d.date.to_numpy()[one.row]
    one["hs"] = d.hs.to_numpy()[one.row]
    one["as_"] = d.as_.to_numpy()[one.row]
    one.to_csv(os.path.join(CL, "joined_closing.csv"), index=False)  # private: per-game lines and prices
    pd.DataFrame(rep).to_csv(os.path.join(CL, "match_report.csv"), index=False)
    pd.DataFrame(xc).to_csv(os.path.join(CL, "source_crosscheck.csv"), index=False)
    json.dump(unres_all, open(os.path.join(CL, "unresolved_names.json"), "w"), indent=1)
    # coverage of the walk-forward test set by competition-season (no prices; safe to commit)
    cov = []
    tab = pd.DataFrame(dict(comp=d.comp[oot], season=d.season[oot]))
    have = one.groupby(["comp", "season"]).size()
    for (c, s), n in tab.groupby(["comp", "season"]).size().items():
        cov.append(dict(competition=c, season=int(s), test_games=int(n), with_closing_line=int(have.get((c, s), 0))))
    cov = pd.DataFrame(cov)
    cov["match_rate"] = (cov.with_closing_line / cov.test_games).round(4)
    return one, pd.DataFrame(rep), pd.DataFrame(xc), cov


# ------------------------------------------------------------------------------------------------------------ test
THRESH = (0.0, 0.03, 0.05, 0.08)
BOOT = 2000


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def dec(american):
    a = np.asarray(american, float)
    return np.where(a > 0, 1 + a / 100.0, 1 + 100.0 / np.abs(a))


def bets(one, pm, pt):
    """One row per (game, family) with the model's P(side) and the outcome. Home spread side / over as 'A'."""
    rows = []
    m_all = (one.hs - one.as_).to_numpy(float)
    t_all = (one.hs + one.as_).to_numpy(float)
    for j, r in enumerate(one.itertuples()):
        i = int(r.row)
        m, t = m_all[j], t_all[j]
        if np.isfinite(r.spread_home):
            L = float(r.spread_home)
            pa = float(pm[i][M.MR + L > 0].sum())
            pb = float(pm[i][M.MR + L < 0].sum())
            res = np.sign(m + L)
            rows.append(dict(j=j, row=i, family="HANDICAP", line=L, pA=pa, pB=pb, res=res,
                             pxA=r.px_home, pxB=r.px_away))
        if np.isfinite(r.total):
            L = float(r.total)
            pa = float(pt[i][M.TR > L].sum())
            pb = float(pt[i][M.TR < L].sum())
            rows.append(dict(j=j, row=i, family="TOTAL", line=L, pA=pa, pB=pb, res=np.sign(t - L),
                             pxA=r.px_over, pxB=r.px_under))
    b = pd.DataFrame(rows)
    b = b[np.isfinite(b.pA) & np.isfinite(b.pB) & (b.pA + b.pB > 0)].reset_index(drop=True)  # model has a prediction
    b["p"] = b.pA / np.maximum(b.pA + b.pB, 1e-12)  # P(A side | decided)
    b["side_A"] = b.p > 0.5
    b["edge"] = np.abs(b.p - 0.5)
    b["win"] = np.where(b.res == 0, np.nan, np.where(b.side_A, b.res > 0, b.res < 0).astype(float))
    px = np.where(b.side_A, b.pxA, b.pxB).astype(float)
    b["has_price"] = np.isfinite(px) & (np.abs(px) >= 100)
    b["dec_close"] = np.where(b.has_price, dec(np.where(np.isfinite(px), px, -110.0)), np.nan)
    b["dec_110"] = dec(-110.0)
    for c in ("dec_close", "dec_110"):
        b["ret_" + c[4:]] = np.where(b.res == 0, 0.0, np.where(b.win == 1, b[c] - 1, -1.0))
    b.loc[~b.has_price, "ret_close"] = np.nan
    return b


def _boot_mean(vals, games, rng, n=BOOT):
    """Game-level bootstrap of a mean (rows of one game are resampled together)."""
    ok = np.isfinite(vals)
    vals, games = vals[ok], games[ok]
    if len(vals) == 0:
        return (np.nan, np.nan, np.nan, 0)
    ug, inv = np.unique(games, return_inverse=True)
    s = np.bincount(inv, weights=vals, minlength=len(ug))
    c = np.bincount(inv, minlength=len(ug)).astype(float)
    means = np.empty(n)
    for a in range(0, n, 250):  # chunks keep memory small
        ix = rng.integers(0, len(ug), (min(250, n - a), len(ug)), dtype=np.int32)
        means[a:a + len(ix)] = s[ix].sum(1) / c[ix].sum(1)
    return (float(vals.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975)), n * len(ug))


def _ols_slope(x, y):
    X = np.column_stack([np.ones_like(x), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    cov = np.linalg.inv(X.T @ X) * (e @ e) / max(len(y) - 2, 1)
    return float(beta[1]), float(np.sqrt(cov[1, 1]))


def test():
    one = pd.read_csv(os.path.join(CL, "joined_closing.csv"))
    new = dict(np.load(os.path.join(M.PRIV, "folds/new.npz")))  # dict: decompress each array once
    base = dict(np.load(os.path.join(M.PRIV, "folds/baseline.npz")))
    missing = int((~np.isfinite(new["pm"][one.row.to_numpy(), 0])).sum())
    assert missing == 0, f"{missing} joined games lack a walk-forward prediction"
    rng = np.random.default_rng(20261218)
    draws = 0
    test_rows, summ = [], []
    groups = [("ALL", None)] + [(c, c) for c in ("NFL", "NFL Preseason", "NCAA FBS", "NCAA FCS")]
    for model, Z in (("new", new), ("current approach", base)):
        B = bets(one, Z["pm"], Z["pt"])
        B["comp"] = one.comp.to_numpy()[B.j]
        B["source"] = one.source.to_numpy()[B.j]
        for gname, comp in groups:
            for fam in ("ALL", "HANDICAP", "TOTAL"):
                k = np.ones(len(B), bool)
                if comp:
                    k &= B.comp.eq(comp).to_numpy()
                if fam != "ALL":
                    k &= B.family.eq(fam).to_numpy()
                Bk = B[k]
                dcd = Bk[Bk.res != 0]
                for t in THRESH:
                    s = dcd[dcd.edge >= t] if t > 0 else dcd
                    sp = Bk[Bk.edge >= t] if t > 0 else Bk
                    n, w = len(s), int(s.win.sum())
                    lo, hi = wilson(w, n)
                    r = dict(model=model, competition=gname, family=fam, min_edge=t, bets_decided=n, wins=w,
                             hit_rate=w / n if n else np.nan, wilson_lo=lo, wilson_hi=hi,
                             above_break_even=bool(lo > BREAK_EVEN) if n else False,
                             pushes=int((sp.res == 0).sum()))
                    if t == 0:
                        y = (dcd.res > 0).astype(float).to_numpy()
                        r["brier_model"] = float(((dcd.p.to_numpy() - y) ** 2).mean()) if n else np.nan
                        r["brier_coin"] = 0.25
                    mu110, l110, h110, nd = _boot_mean(sp.ret_110.to_numpy(float), sp.j.to_numpy(), rng)
                    draws += nd
                    mc, lc, hc, nd = _boot_mean(sp.ret_close.to_numpy(float), sp.j.to_numpy(), rng)
                    draws += nd
                    r.update(roi_at_minus110=mu110, roi110_lo=l110, roi110_hi=h110,
                             bets_with_closing_price=int(np.isfinite(sp.ret_close).sum()),
                             roi_at_closing_price=mc, roi_close_lo=lc, roi_close_hi=hc)
                    test_rows.append(r)
        if model == "new":
            Bnew = B
    # ---- the closing line as a forecast, and the market's own calibration (reference)
    m = (one.hs - one.as_).to_numpy(float)
    t = (one.hs + one.as_).to_numpy(float)
    for gname, comp in groups:
        k = np.ones(len(one), bool) if comp is None else one.comp.eq(comp).to_numpy()
        rows = one.row.to_numpy()
        ks = k & np.isfinite(one.spread_home.to_numpy())
        kt = k & np.isfinite(one.total.to_numpy())
        line_m, line_t = -one.spread_home.to_numpy(), one.total.to_numpy()

        def add(metric, value, n, lo=np.nan, hi=np.nan, note=""):
            summ.append(dict(competition=gname, metric=metric, value=value, lo=lo, hi=hi, n=int(n), note=note))
        add("margin_MAE_closing_line", float(np.abs(m[ks] - line_m[ks]).mean()), ks.sum())
        add("margin_MAE_model_new", float(np.abs(m[ks] - new["mu_m"][rows][ks]).mean()), ks.sum())
        kb = ks & np.isfinite(base["proj"][rows, 0])
        add("margin_MAE_current_approach", float(np.abs(m[kb] - base["proj"][rows, 0][kb]).mean()), kb.sum(),
            note="games with a current-approach prediction")
        add("margin_MAE_closing_line_same_games", float(np.abs(m[kb] - line_m[kb]).mean()), kb.sum())
        add("total_MAE_closing_line", float(np.abs(t[kt] - line_t[kt]).mean()), kt.sum())
        add("total_MAE_model_new", float(np.abs(t[kt] - new["mu_t"][rows][kt]).mean()), kt.sum())
        kb = kt & np.isfinite(base["proj"][rows, 1])
        add("total_MAE_current_approach", float(np.abs(t[kb] - base["proj"][rows, 1][kb]).mean()), kb.sum(),
            note="games with a current-approach prediction")
        add("total_MAE_closing_line_same_games", float(np.abs(t[kb] - line_t[kb]).mean()), kb.sum())
        # paired bootstrap of MAE difference (model - line)
        for fam, kk, y, lm, mm in (("margin", ks, m, line_m, new["mu_m"][rows]), ("total", kt, t, line_t, new["mu_t"][rows])):
            dlt = np.abs(y[kk] - mm[kk]) - np.abs(y[kk] - lm[kk])
            v, lo, hi, nd = _boot_mean(dlt, np.arange(kk.sum()), rng)
            draws += nd
            add(f"{fam}_MAE_new_minus_closing", v, kk.sum(), lo, hi, "game bootstrap 95%; > 0 means the line is better")
            # does the model know something the line does not? slope of (result - line) on (model - line)
            b, se = _ols_slope(mm[kk] - lm[kk], y[kk] - lm[kk])
            add(f"{fam}_info_slope_(result-line)_on_(model-line)", b, kk.sum(), b - 1.96 * se, b + 1.96 * se,
                "0 = model adds nothing beyond the closing line; 1 = model fully right where it differs")
            add(f"{fam}_mean_abs_model_minus_line", float(np.abs(mm[kk] - lm[kk]).mean()), kk.sum())
        # market reference: cover / over rates, and moneyline calibration
        dec_s = ks & (m + one.spread_home.to_numpy() != 0)
        hc = int((m[dec_s] + one.spread_home.to_numpy()[dec_s] > 0).sum())
        lo, hi = wilson(hc, dec_s.sum())
        add("market_home_cover_rate", hc / max(dec_s.sum(), 1), dec_s.sum(), lo, hi, "a fair closing spread gives 0.5")
        fav_home = one.spread_home.to_numpy() < 0
        fc = int(((m + one.spread_home.to_numpy() > 0) == fav_home)[dec_s & (one.spread_home.to_numpy() != 0)].sum())
        nfc = int((dec_s & (one.spread_home.to_numpy() != 0)).sum())
        lo, hi = wilson(fc, nfc)
        add("market_favourite_cover_rate", fc / max(nfc, 1), nfc, lo, hi)
        dec_t = kt & (t != line_t)
        oc = int((t[dec_t] > line_t[dec_t]).sum())
        lo, hi = wilson(oc, dec_t.sum())
        add("market_over_rate", oc / max(dec_t.sum(), 1), dec_t.sum(), lo, hi, "a fair closing total gives 0.5")
        mlh, mla = one.ml_home.to_numpy(float), one.ml_away.to_numpy(float)
        km = k & _ml_ok(mlh, mla) & (m != 0)
        if km.sum() > 50:
            with np.errstate(divide="ignore", invalid="ignore"):
                ih = np.where(mlh < 0, -mlh / (-mlh + 100), 100 / (mlh + 100))
                ia = np.where(mla < 0, -mla / (-mla + 100), 100 / (mla + 100))
            pmkt = (ih / (ih + ia))[km]
            y = (m[km] > 0).astype(float)
            pw_new = np.array([new["pm"][i][M.MR > 0].sum() / max(1 - new["pm"][i][M.MR == 0].sum(), 1e-9)
                               for i in rows[km]])
            add("winner_brier_market_novig", float(((pmkt - y) ** 2).mean()), km.sum())
            add("winner_brier_model_new", float(((pw_new - y) ** 2).mean()), km.sum())
            ll = lambda p: float(-np.mean(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1))))  # noqa
            add("winner_logloss_market_novig", ll(pmkt), km.sum())
            add("winner_logloss_model_new", ll(pw_new), km.sum())
            for lo_, hi_ in ((0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.0001)):
                s = (pmkt >= lo_) & (pmkt < hi_)
                if s.sum():
                    add(f"market_calibration_p{lo_:.1f}-{min(hi_, 1):.1f}", float(y[s].mean()), s.sum(),
                        note=f"mean market p {pmkt[s].mean():.3f}")
            # moneyline flat-stake return on the model's side where |p_model - p_market| >= 0.05
            edge = pw_new - pmkt
            side_h = edge > 0
            dh, da = dec(mlh[km]), dec(mla[km])
            ret = np.where(side_h, np.where(y == 1, dh - 1, -1.0), np.where(y == 0, da - 1, -1.0))
            for t_ in (0.0, 0.05, 0.10):
                s = np.abs(edge) >= t_
                v, lo, hi, nd = _boot_mean(ret[s], np.arange(s.sum()), rng)
                draws += nd
                add(f"moneyline_roi_model_side_edge>={t_:.2f}", v, s.sum(), lo, hi,
                    "flat stake at the closing moneyline; game bootstrap 95%")
    # stability: hit rate of the new model's side (all families, no edge filter) by competition and season
    Bs = Bnew[Bnew.res != 0].copy()
    Bs["season"] = one.season.to_numpy()[Bs.j]
    for (comp, season), g in Bs.groupby(["comp", "season"]):
        lo, hi = wilson(int(g.win.sum()), len(g))
        summ.append(dict(competition=comp, metric=f"hit_rate_season_{int(season)}", value=float(g.win.mean()),
                         lo=lo, hi=hi, n=len(g), note="new model, handicap + total, decided bets"))
    tr = pd.DataFrame(test_rows)
    sm = pd.DataFrame(summ)
    sm = pd.concat([sm, pd.DataFrame([dict(competition="ALL", metric="bootstrap_draws", value=draws, n=0,
                                           note="game-bootstrap resamples x games, all intervals in this test")])])
    tr.round(5).to_csv(os.path.join(RES, "closing_line_test.csv"), index=False)
    sm.round(5).to_csv(os.path.join(RES, "closing_line_summary.csv"), index=False)
    return tr, sm, Bnew, draws


def coverage_table():
    one, rep, xc, cov = join()
    return one, rep, xc, cov


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    os.makedirs(CL, exist_ok=True)
    if cmd in ("fetch", "all"):
        fetch_nflverse()
        fetch_sbr()
        fetch_espn(full_fcs="--full-fcs" in sys.argv)
    if cmd in ("join", "all", "test"):
        one, rep, xc, cov = join()
        cov.to_csv(os.path.join(RES, "closing_line_coverage.csv"), index=False)
        rep.drop(columns=[c for c in ("unresolved_names",) if c in rep]).to_csv(
            os.path.join(RES, "closing_line_sources.csv"), index=False)
        xc.round(4).to_csv(os.path.join(RES, "closing_line_source_crosscheck.csv"), index=False)
        print(cov.groupby("competition")[["test_games", "with_closing_line"]].sum())
    if cmd in ("test", "all"):
        tr, sm, B, draws = test()
        pd.set_option("display.width", 250)
        print(tr[tr.model.eq("new")].round(4).to_string())
        print(sm.round(4).to_string())
