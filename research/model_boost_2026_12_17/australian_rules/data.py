#!/usr/bin/env python3
"""Australian rules model boost (17 Dec 2026): assemble the dated results table with receipts.

    python3 research/model_boost_2026_12_17/australian_rules/data.py fetch   # raw downloads (cached, ~1 req/s/host)
    python3 research/model_boost_2026_12_17/australian_rules/data.py build   # tables/games.csv + receipts

Sources (all public, original where possible; no odds, lines, tips or prices are read or stored):
  AFL men   afltables.com/afl/stats/biglists/bg3.txt  every VFL/AFL game 1897-2026 with goals.behinds.points
            (primary; robots.txt answers 404, i.e. no rules). Cross-checked against
            aflapi.afl.com.au/afl/v2/matches (official AFL API, competitionId=1, 2012-2026: UTC start, venue state)
            and api.squiggle.com.au ?q=games (results only, never its tips).
  AFLW      aflapi.afl.com.au/afl/v2/matches competitionId=3, every season 2017-2026 (primary), cross-checked
            against the gap-fill rows (~/sports_private_data/audit_20261217/gap_fill/combined.csv, AFLW 2017-2020).
Private output: ~/sports_private_data/model_boost_2026_12_17/australian_rules/{raw,tables}/
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone

import pandas as pd

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules")
RAW = os.path.join(PRIV, "raw")
TABLES = os.path.join(PRIV, "tables")
GAPFILL = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/combined.csv")
UA = "Mozilla/5.0 (compatible; sports-research-model/1.0; non-commercial research)"
_last: dict[str, float] = {}

MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}

# Canonical club names (men and women share the club name; the competition column keeps them apart).
CANON = {
    "GW Sydney": "Greater Western Sydney", "GWS Giants": "Greater Western Sydney", "GWS GIANTS": "Greater Western Sydney",
    "GWS": "Greater Western Sydney", "Kangaroos": "North Melbourne", "Footscray": "Western Bulldogs",
    "South Melbourne": "Sydney", "Sydney Swans": "Sydney", "Brisbane": "Brisbane Lions", "Brisbane Bears": "Brisbane Lions",
    "Adelaide Crows": "Adelaide", "Geelong Cats": "Geelong", "Gold Coast SUNS": "Gold Coast", "Gold Coast Suns": "Gold Coast",
    "West Coast Eagles": "West Coast", "Fremantle Dockers": "Fremantle", "Walyalup": "Fremantle",
    "Euro-Yroke": "St Kilda", "Yartapuulti": "Port Adelaide", "Kuwarna": "Adelaide", "Narrm": "Melbourne",
    "Waalitj Marawar": "West Coast", "Wurundjeri": "Collingwood",
}
TEAM_STATE = {
    "Adelaide": "SA", "Port Adelaide": "SA", "West Coast": "WA", "Fremantle": "WA", "Brisbane Lions": "QLD",
    "Gold Coast": "QLD", "Sydney": "NSW", "Greater Western Sydney": "NSW",
}  # every other club: VIC (Fitzroy, University, South Melbourne before 1982 are history only)
VENUE_STATE = {
    "M.C.G.": "VIC", "Docklands": "VIC", "Kardinia Park": "VIC", "Princes Park": "VIC", "Eureka Stadium": "VIC",
    "Waverley Park": "VIC", "Victoria Park": "VIC", "Windy Hill": "VIC", "Moorabbin Oval": "VIC", "Western Oval": "VIC",
    "Junction Oval": "VIC", "Arden St": "VIC", "Glenferrie Oval": "VIC", "Punt Rd": "VIC", "Lake Oval": "VIC",
    "Subiaco": "WA", "Perth Stadium": "WA", "W.A.C.A.": "WA", "Hands Oval": "WA",
    "Gabba": "QLD", "Carrara": "QLD", "Cazaly's Stadium": "QLD", "Riverway Stadium": "QLD",
    "Football Park": "SA", "Adelaide Oval": "SA", "Norwood Oval": "SA", "Barossa Park": "SA", "Summit Sports Park": "SA",
    "S.C.G.": "NSW", "Sydney Showground": "NSW", "Stadium Australia": "NSW", "Blacktown": "NSW",
    "Manuka Oval": "ACT", "York Park": "TAS", "Bellerive Oval": "TAS", "Marrara Oval": "NT", "Traeger Park": "NT",
    "Wellington": "NZ", "Jiangwan Stadium": "CHN",
}
FINAL_ROUNDS = {"EF", "QF", "SF", "PF", "GF", "WF"}


def canon(name: str) -> str:
    name = re.sub(r"\s+", " ", str(name)).strip()
    return CANON.get(name, name)


def team_state(team: str) -> str:
    return TEAM_STATE.get(team, "VIC")


# ---------------------------------------------------------------- fetch
def get(url: str, path: str, min_gap: float = 1.1, refresh: bool = False) -> str:
    """Cached GET; at most one request per host every ``min_gap`` seconds; three tries with back-off on 429/5xx."""
    if os.path.exists(path) and not refresh and os.path.getsize(path) > 0:
        return path
    host = url.split("/")[2]
    for attempt in range(3):
        wait = _last.get(host, 0) + min_gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".part", "wb") as f:
                f.write(body)
            os.replace(path + ".part", path)
            with open(os.path.join(RAW, "receipts.tsv"), "a") as f:
                f.write(f"{datetime.now(timezone.utc).isoformat()}\t{url}\t{len(body)}\t{os.path.relpath(path, RAW)}\n")
            return path
        except urllib.error.HTTPError as e:  # never get round 403s or logins
            if e.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(10 * (attempt + 1))
                continue
            raise
    raise RuntimeError(url)


def fetch():
    os.makedirs(RAW, exist_ok=True)
    get("https://afltables.com/afl/stats/biglists/bg3.txt", os.path.join(RAW, "afltables/bg3.txt"))
    for comp in (1, 3):
        p = get(f"https://aflapi.afl.com.au/afl/v2/competitions/{comp}/compseasons?pageSize=100",
                os.path.join(RAW, f"aflapi/compseasons_{comp}.json"), refresh=True)
        for cs in json.load(open(p))["compSeasons"]:
            yr = int(re.match(r"\d{4}", cs["name"]).group())
            if yr > 2026:
                continue
            get(f"https://aflapi.afl.com.au/afl/v2/matches?competitionId={comp}&compSeasonId={cs['id']}&pageSize=1000",
                os.path.join(RAW, f"aflapi/matches_{comp}_{cs['id']}.json"), refresh=(yr == 2026))
    for yr in range(2000, 2027):
        get(f"https://api.squiggle.com.au/?q=games;year={yr};format=json", os.path.join(RAW, f"squiggle/games_{yr}.json"),
            refresh=(yr == 2026))


# ---------------------------------------------------------------- parse
RX_BG3 = re.compile(r"^\s*(\d+)\.\s+(\d{1,2})-(\w{3})-(\d{4})\s+(\S+)\s+(.+?)\s+(\d+)\.(\d+)\.(\d+)\s+(.+?)\s+(\d+)\.(\d+)\.(\d+)\s+(.+?)\s*$")


def parse_afltables() -> pd.DataFrame:
    rows = []
    for ln in open(os.path.join(RAW, "afltables/bg3.txt"), encoding="latin-1").read().splitlines():
        m = RX_BG3.match(ln)
        if not m:
            continue
        g = m.groups()
        d = date(int(g[3]), MONTHS[g[2]], int(g[1]))
        hg, hb, hs, ag, ab, as_ = map(int, (g[6], g[7], g[8], g[10], g[11], g[12]))
        if hs != 6 * hg + hb or as_ != 6 * ag + ab:
            raise ValueError("score does not reconcile: " + ln)
        rows.append(dict(comp="AFL", season=d.year, date=d.isoformat(), round=g[4], stage="FINAL" if g[4] in FINAL_ROUNDS else "REG",
                         home=canon(g[5]), away=canon(g[9]), hg=hg, hb=hb, hs=hs, ag=ag, ab=ab, as_=as_, venue=g[13].strip(),
                         source="afltables", source_ref=f"afltables/bg3.txt#{g[0]}"))
    d = pd.DataFrame(rows)
    d["venue_state"] = d.venue.map(VENUE_STATE).fillna("VIC")  # pre-1990 suburban grounds are all Victorian
    return d


def parse_aflapi(comp: int) -> pd.DataFrame:
    rows = []
    base = os.path.join(RAW, "aflapi")
    for fn in sorted(os.listdir(base)):
        if not fn.startswith(f"matches_{comp}_"):
            continue
        for m in json.load(open(os.path.join(base, fn)))["matches"]:
            if m.get("status") != "CONCLUDED":
                continue
            hs_, as_ = m["home"].get("score"), m["away"].get("score")
            if not hs_ or not as_:
                continue
            utc = datetime.strptime(m["utcStartTime"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
            v = m.get("venue") or {}
            tzname = v.get("timezone") or "Australia/Melbourne"
            try:
                from zoneinfo import ZoneInfo
                local = utc.astimezone(ZoneInfo(tzname))
            except Exception:
                local = utc + timedelta(hours=10)
            rnd = m.get("round") or {}
            name = (rnd.get("name") or "")
            stage = "FINAL" if re.search(r"final", name, re.I) and not re.search(r"pre-?season", name, re.I) else "REG"
            sg = lambda s: (s.get("goals", 0) or 0, s.get("behinds", 0) or 0, s.get("totalScore", 0) or 0, s.get("superGoals", 0) or 0)
            hg, hb, hs, hsg = sg(hs_)
            ag, ab, as2, asg = sg(as_)
            rows.append(dict(comp="AFL" if comp == 1 else "AFLW", season=int(m["compSeason"]["name"][:4]),
                             date=local.date().isoformat(), start_utc=utc.isoformat(), round=name, stage=stage,
                             home=canon(m["home"]["team"]["club"]["name"] if m["home"]["team"].get("club") else m["home"]["team"]["name"]),
                             away=canon(m["away"]["team"]["club"]["name"] if m["away"]["team"].get("club") else m["away"]["team"]["name"]),
                             hg=hg, hb=hb, hs=hs, ag=ag, ab=ab, as_=as2, super_goals=hsg + asg,
                             venue=v.get("name", ""), venue_state=(v.get("state") or ""), venue_tz=tzname,
                             source="aflapi", source_ref=f"aflapi/{fn}#{m['id']}"))
    return pd.DataFrame(rows)


def parse_squiggle() -> pd.DataFrame:
    rows = []
    base = os.path.join(RAW, "squiggle")
    for fn in sorted(os.listdir(base)):
        for g in json.load(open(os.path.join(base, fn)))["games"]:
            if g.get("complete") != 100:
                continue
            rows.append(dict(date=g["date"][:10], home=canon(g["hteam"]), away=canon(g["ateam"]), hs=g["hscore"], as_=g["ascore"],
                             hg=g["hgoals"], hb=g["hbehinds"], ag=g["agoals"], ab=g["abehinds"], venue=g["venue"], sq_id=g["id"],
                             is_final=g["is_final"], localtime=g.get("localtime")))
    return pd.DataFrame(rows)


def crosscheck(primary: pd.DataFrame, other: pd.DataFrame, label: str, tol_days: int = 1) -> pd.DataFrame:
    """Match each primary game to the other source by unordered team pair within +-tol_days; report agreement."""
    o = other.copy()
    o["key"] = [tuple(sorted(x)) for x in zip(o.home, o.away)]
    idx = {}
    for i, r in o.iterrows():
        idx.setdefault(r.key, []).append(i)
    out = []
    for i, r in primary.iterrows():
        k = tuple(sorted((r.home, r.away)))
        d0 = date.fromisoformat(r.date)
        cand = [j for j in idx.get(k, []) if abs((date.fromisoformat(o.at[j, "date"]) - d0).days) <= tol_days]
        if not cand:
            out.append(dict(i=i, found=0, agree=0, other_ref=""))
            continue
        j = cand[0]
        same = o.at[j, "home"] == r.home
        hs, as_ = (o.at[j, "hs"], o.at[j, "as_"]) if same else (o.at[j, "as_"], o.at[j, "hs"])
        out.append(dict(i=i, found=1, agree=int(hs == r.hs and as_ == r.as_), date_same=int(o.at[j, "date"] == r.date),
                        orient_same=int(same), other_ref=str(o.loc[j].get("source_ref", o.loc[j].get("sq_id", "")))))
    res = pd.DataFrame(out).set_index("i")
    res.columns = [f"{label}_{c}" for c in res.columns]
    return res


def build():
    os.makedirs(TABLES, exist_ok=True)
    at = parse_afltables()
    api_m = parse_aflapi(1)
    api_w = parse_aflapi(3)
    sq = parse_squiggle()
    receipts = []
    # --- AFL men: afltables primary; API gives UTC start and venue state from 2012 on.
    x1 = crosscheck(at[at.season >= 2012], api_m, "api")
    x2 = crosscheck(at[at.season >= 2000], sq, "squiggle")
    at = at.join(x1).join(x2)
    api_key = {(r.date, r.home, r.away): r for r in api_m.itertuples()}
    starts = []
    for r in at.itertuples():
        a = api_key.get((r.date, r.home, r.away))
        starts.append(a.start_utc if a is not None else "")
    at["start_utc"] = starts
    for yr, g in at[at.season >= 2000].groupby("season"):
        receipts.append(dict(comp="AFL", season=yr, rows=len(g), source="afltables bg3.txt",
                             api_found=int(g.get("api_found", pd.Series(dtype=float)).fillna(0).sum()),
                             api_agree=int(g.get("api_agree", pd.Series(dtype=float)).fillna(0).sum()),
                             squiggle_found=int(g.squiggle_found.fillna(0).sum()), squiggle_agree=int(g.squiggle_agree.fillna(0).sum())))
    # --- AFLW: API primary, gap-fill rows (2017-2020) as the cross-check.
    w = api_w.copy()
    if os.path.exists(GAPFILL):
        gf = pd.read_csv(GAPFILL, low_memory=False)
        gf = gf[gf.scope.eq("Australian Football/AFLW")].rename(columns={"home_score": "hs", "away_score": "as_"})
        gf["home"], gf["away"] = gf.home.map(canon), gf.away.map(canon)
        gf["source_ref"] = gf.source_ref.astype(str)
        w = w.join(crosscheck(w, gf, "gapfill"))
    for yr, g in w.groupby("season"):
        receipts.append(dict(comp="AFLW", season=yr, rows=len(g), source="aflapi competitionId=3",
                             gapfill_found=int(g.get("gapfill_found", pd.Series(dtype=float)).fillna(0).sum()),
                             gapfill_agree=int(g.get("gapfill_agree", pd.Series(dtype=float)).fillna(0).sum())))
    cols = ["comp", "season", "date", "start_utc", "round", "stage", "home", "away", "hg", "hb", "hs", "ag", "ab", "as_",
            "venue", "venue_state", "source", "source_ref"]
    for c in cols:
        if c not in w:
            w[c] = ""
    games = pd.concat([at[cols], w[cols]], ignore_index=True)
    games["venue_state"] = games.venue_state.replace({"": "VIC"}).fillna("VIC")
    games["home_state"] = games.home.map(team_state)
    games["away_state"] = games.away.map(team_state)
    games = games.sort_values(["date", "start_utc", "comp", "home"]).reset_index(drop=True)
    games.to_csv(os.path.join(TABLES, "games.csv"), index=False)
    rec = pd.DataFrame(receipts)
    rec.to_csv(os.path.join(TABLES, "receipts_by_year.csv"), index=False)
    print(rec.to_string())
    print(games.groupby("comp").size())
    return games, rec


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "fetch":
        fetch()
    elif cmd == "build":
        build()
    else:
        raise SystemExit(__doc__)
