"""Match numbered register cards to official results, to fix the local game date, home/away and final score.

    python research/model_boost_2026_12_17/book_lines/match.py [--fetch]

For each P-card whose date or identity is not already provider-verified in the 16 Dec audit, candidate games are taken
within [reference date - 4, reference date + 1] from:
  * the 17 Dec gap-fill table (~/sports_private_data/audit_20261217/gap_fill/combined.csv; scope = register competition),
  * the MLB Stats API schedule (statsapi.mlb.com, original source),
  * ESPN site API scoreboards for the leagues in ESPN (owner override of robots for results; see the boost spec).
A candidate is accepted only when it is the single candidate whose final score reproduces every logged full-game grade
of the card (handicap, winner, total) and at least one such grade exists, or when it is the single candidate at all and
the card has no gradable full-game line (then accepted only if within [reference - 1, reference]).
Fetched pages are cached in ~/sports_private_data/model_boost_2026_12_17/book_lines/raw (1 request/second per host).
Writes MATCHES.csv beside this file (results facts only: dates, teams, scores, source ids; no prices).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build as B  # noqa: E402

RAW = Path.home() / "sports_private_data/model_boost_2026_12_17/book_lines/raw"
GAPFILL = Path.home() / "sports_private_data/audit_20261217/gap_fill/combined.csv"
ESPN = {
    "WNBA": "basketball/wnba", "NBA": "basketball/nba", "NBA Preseason": "basketball/nba", "NBA Cup": "basketball/nba",
    "NCAA Division I Men": "basketball/mens-college-basketball?groups=50&limit=500",
    "NFL": "football/nfl", "NFL Preseason": "football/nfl",
    "NCAA FBS": "football/college-football?groups=80&limit=500", "NCAA FCS": "football/college-football?groups=81&limit=500",
    "NHL": "hockey/nhl", "NHL Preseason": "hockey/nhl", "AFL": "australian-football/afl",
    "Premier League": "soccer/eng.1", "EFL Cup": "soccer/eng.league_cup", "EFL Championship": "soccer/eng.2",
    "La Liga": "soccer/esp.1", "Serie A": "soccer/ita.1", "Coppa Italia": "soccer/ita.coppa_italia", "Ligue 1": "soccer/fra.1",
    "Bundesliga": "soccer/ger.1", "Germany Bundesliga": "soccer/ger.1", "2. Bundesliga": "soccer/ger.2",
    "Eredivisie": "soccer/ned.1", "UEFA Champions League": "soccer/uefa.champions", "UEFA Europa League": "soccer/uefa.europa",
    "Liga MX": "soccer/mex.1", "MLS": "soccer/usa.1", "NWSL": "soccer/usa.nwsl", "Leagues Cup": "soccer/concacaf.leagues.cup",
    "Argentina Liga Profesional": "soccer/arg.1", "Brasileirao Serie A": "soccer/bra.1", "Chinese Super League": "soccer/chn.1",
    "Saudi Pro League": "soccer/ksa.1", "Belgium First Division A": "soccer/bel.1",
    "Copa Libertadores": "soccer/conmebol.libertadores", "J1 League": "soccer/jpn.1", "K League 1": "soccer/kor.1",
    "Allsvenskan": "soccer/swe.1", "Denmark Superliga": "soccer/den.1", "UEFA Nations League": "soccer/uefa.nations",
    "Indian Super League": "soccer/ind.1", "UEFA Europa League Qualifying": "soccer/uefa.europa_qual",
    "UEFA Conference League Qualifying": "soccer/uefa.europa.conf_qual",
}
LAST = defaultdict(float)


def get(url: str, fetch: bool):
    RAW.mkdir(parents=True, exist_ok=True)
    p = RAW / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
    if p.exists():
        return json.loads(p.read_text())
    if not fetch:
        return None
    host = url.split("/")[2]
    wait = 1.05 - (time.time() - LAST[host])
    if wait > 0:
        time.sleep(wait)
    LAST[host] = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-client/1.0"}), timeout=40) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:  # recorded as missing; never retried around a refusal
        print("fetch failed", url, e, file=sys.stderr)
        data = {"_error": str(e)}
    p.write_text(json.dumps(data))
    return data


def espn_games(slug: str, day: str, fetch: bool):
    base, _, q = slug.partition("?")
    url = f"https://site.api.espn.com/apis/site/v2/sports/{base}/scoreboard?dates={day.replace('-', '')}" + (f"&{q}" if q else "")
    data = get(url, fetch) or {}
    out = []
    for ev in data.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        if not comp.get("status", {}).get("type", {}).get("completed"):
            continue
        teams = {c.get("homeAway"): c for c in comp.get("competitors", [])}
        if "home" not in teams or "away" not in teams:
            continue
        name = lambda c: " ".join(filter(None, [c["team"].get("displayName", ""), c["team"].get("shortDisplayName", ""),
                                                 c["team"].get("abbreviation", "")]))
        try:
            hs, as_ = float(teams["home"]["score"]), float(teams["away"]["score"])
        except (KeyError, TypeError, ValueError):
            continue
        out.append(dict(date=day, home=teams["home"]["team"].get("displayName", ""), away=teams["away"]["team"].get("displayName", ""),
                        home_names=name(teams["home"]), away_names=name(teams["away"]), home_score=hs, away_score=as_,
                        neutral="1" if comp.get("neutralSite") else "0", source="ESPN", source_id=f"ESPN:{ev.get('id')}"))
    return out


def mlb_games(fetch: bool):
    url = ("https://statsapi.mlb.com/api/v1/schedule?sportId=1&startDate=2026-07-01&endDate=2026-11-15"
           "&gameType=R,F,D,L,W,S,E,A")
    data = get(url, fetch) or {}
    out = []
    for d in data.get("dates", []):
        for g in d.get("games", []):
            if g.get("status", {}).get("abstractGameState") != "Final" or g.get("status", {}).get("detailedState") not in ("Final", "Game Over", "Completed Early"):
                continue
            t = g["teams"]
            if "score" not in t["home"] or "score" not in t["away"]:
                continue
            out.append(dict(date=g.get("officialDate", d["date"]), home=t["home"]["team"]["name"], away=t["away"]["team"]["name"],
                            home_names=t["home"]["team"]["name"], away_names=t["away"]["team"]["name"],
                            home_score=float(t["home"]["score"]), away_score=float(t["away"]["score"]), neutral="0",
                            source="MLB_STATSAPI", source_id=f"MLB:{g['gamePk']}"))
    return out


NPB = {"g": "Yomiuri Giants", "db": "Yokohama DeNA BayStars", "s": "Tokyo Yakult Swallows", "t": "Hanshin Tigers",
       "c": "Hiroshima Toyo Carp", "d": "Chunichi Dragons", "h": "Fukuoka SoftBank Hawks", "f": "Hokkaido Nippon-Ham Fighters",
       "m": "Chiba Lotte Marines", "l": "Saitama Seibu Lions", "e": "Tohoku Rakuten Golden Eagles", "b": "Orix Buffaloes"}


def npb_games(fetch: bool):
    """NPB official monthly schedule pages (npb.jp): first-named team (team1) is home; URL /scores/2026/MMDD/home-away-N/."""
    import re as _re
    out = []
    for mm in ("07", "08", "09", "10", "11"):
        url = f"https://npb.jp/games/2026/schedule_{mm}_detail.html"
        RAW.mkdir(parents=True, exist_ok=True)
        p = RAW / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".html")
        if not p.exists():
            if not fetch:
                continue
            time.sleep(1.05)
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-client/1.0"}), timeout=40) as r:
                    p.write_bytes(r.read())
            except Exception as e:
                print("fetch failed", url, e, file=sys.stderr)
                continue
        h = p.read_text(encoding="utf-8", errors="replace")
        for m in _re.finditer(r'href="/scores/2026/(\d{4})/([a-z]+)-([a-z]+)-\d+/">\s*<div class="score1">(\d+)</div>\s*'
                              r'<div class="state">-</div>\s*<div class="score2">(\d+)</div>', h):
            md, hc, ac, s1, s2 = m.groups()
            if hc not in NPB or ac not in NPB:
                continue
            out.append(dict(date=f"2026-{md[:2]}-{md[2:]}", home=NPB[hc], away=NPB[ac], home_names=NPB[hc], away_names=NPB[ac],
                            home_score=float(s1), away_score=float(s2), neutral="0", source="NPB_OFFICIAL",
                            source_id=f"NPB:2026/{md}/{hc}-{ac}"))
    return out


def gapfill_games():
    out = defaultdict(list)
    if not GAPFILL.exists():
        return out
    for r in B.read(GAPFILL):
        if r["date"] < "2026-06-15":
            continue
        try:
            hs, as_ = float(r["home_score"]), float(r["away_score"])
        except ValueError:
            continue
        out[r["scope"]].append(dict(date=r["date"], home=r["home"], away=r["away"], home_names=r["home"], away_names=r["away"],
                                    home_score=hs, away_score=as_, neutral=r["neutral"] or "", endpoint=r["endpoint"],
                                    source="GAPFILL_" + r["source_id"], source_id=r["source_ref"][:120]))
    return out


GENERIC = {"san", "los", "angeles", "new", "york", "las", "vegas", "saint", "santa", "bay", "north", "south", "east",
           "west", "carolina", "texas", "florida", "golden", "inter", "dynamo", "red", "blue", "white", "black", "green",
           "royal", "central", "northern", "southern", "western", "eastern", "olympic", "olympique", "racing", "union",
           "national", "metropolitan", "fort", "port", "el", "al", "ny", "la"}


def fits(card_team: str, names: str) -> bool:
    a, b = B.team_words(card_team) - GENERIC, B.team_words(names) - GENERIC
    if a & b:
        return True
    return any(len(x) >= 4 and any(y.startswith(x) or x.startswith(y) for y in b if len(y) >= 4) for x in a)


def orient(card, g):
    """'SAME' if the card's home is the provider's home, 'SWAP' if reversed, None if the teams do not both fit."""
    h, a = card["home"], card["away"]
    if fits(h, g["home_names"]) and fits(a, g["away_names"]) and not (fits(h, g["away_names"]) and fits(a, g["home_names"])):
        return "SAME"
    if fits(h, g["away_names"]) and fits(a, g["home_names"]) and not (fits(h, g["home_names"]) and fits(a, g["away_names"])):
        return "SWAP"
    if fits(h, g["home_names"]) and fits(a, g["away_names"]):
        return "SAME"
    return None


def endpoint_ok(sport: str, endpoint: str) -> bool:
    """Is the provider's final score the owner's settlement endpoint? (gap-fill rows carry an endpoint code)"""
    if not endpoint:
        return True
    if sport == "Soccer":
        return endpoint in ("FT_90", "UNKNOWN_ET")
    if sport == "Ice Hockey":
        return endpoint in ("FINAL_INCL_OT", "FINAL_INCL_SO")
    return endpoint not in ("TECHNICAL_RESULT_SUSPECTED",)


def consistent(rows, g, how):
    """Count (agree, disagree) of the card's logged full-game grades against the candidate final score."""
    hs, as_ = (g["home_score"], g["away_score"]) if how == "SAME" else (g["away_score"], g["home_score"])
    agree = dis = 0
    for r in rows:
        if r["synthetic_side"] or r["result"] not in ("WIN", "LOSS", "PUSH") or r["standard"] != 1:
            continue
        if r["family"] not in ("HANDICAP", "WINNER", "TOTAL") or r["period"] not in ("FULL_GAME", "FULL_MATCH"):
            continue
        if not endpoint_ok(r["sport"], g.get("endpoint", "")):
            continue
        v = hs + as_ if r["family"] == "TOTAL" else hs - as_
        calc = B.settle(r["family"], r["side"], B.num(r["line"]) if r["line"] else None, v, r["sport"])
        if calc == r["result"]:
            agree += 1
        else:
            dis += 1
    return agree, dis


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    args = ap.parse_args(argv)
    excluded = []
    rows = B.register_rows({}, excluded)
    comp_full = {r["card"]: r["competition"] for r in B.read(B.A / "actual/history/lines.csv")}
    by_card = defaultdict(list)
    for r in rows:
        by_card[r["card_id"]].append(r)
    gap = gapfill_games()
    mlb = None
    out = []
    for card, rs in sorted(by_card.items()):
        r0 = rs[0]
        if r0["date_basis"] == "AUDIT_LOCAL_DATE" or r0["sport"] in ("Tennis", "Cricket") or not re.match(r"\d{4}-\d\d-\d\d$", r0["date"]):
            continue
        comp = r0["competition"]
        full = comp_full.get(card, "")
        ref = date.fromisoformat(r0["date"])
        days = [(ref + timedelta(days=k)).isoformat() for k in range(-4, 2)]
        cands = [g for g in gap.get(full, []) if g["date"] in days]
        if comp == "MLB":
            mlb = mlb if mlb is not None else mlb_games(args.fetch)
            cands += [g for g in mlb if g["date"] in days]
        if comp == "NPB":
            npb = globals().get("_npb") or npb_games(args.fetch)
            globals()["_npb"] = npb
            cands += [g for g in npb if g["date"] in days]
        if comp in ESPN:
            for d in days:
                cands += espn_games(ESPN[comp], d, args.fetch)
        scored = []
        for g in cands:
            how = orient(r0, g)
            if not how:
                continue
            ag, dis = consistent(rs, g, how)
            scored.append((g, how, ag, dis))
        seen, uniq = set(), []
        for s in scored:
            k = (s[0]["date"], s[1], s[0]["home_score"], s[0]["away_score"])
            if k not in seen:
                seen.add(k)
                uniq.append(s)
        ok = [s for s in uniq if s[3] == 0 and s[2] > 0]
        if len(ok) > 1:  # series games: the score quoted in the register's observed text decides
            text = " ".join(r["notes"] for r in rs)
            pairs = {tuple(sorted((float(a), float(b)))) for a, b in re.findall(r"(\d+)\s*[-–]\s*(\d+)", text)}
            quoted = [s for s in ok if tuple(sorted((s[0]["home_score"], s[0]["away_score"]))) in pairs]
            if len(quoted) == 1:
                ok = quoted
        accepted, why = None, ""
        if len(ok) == 1:
            accepted, why = ok[0], "unique candidate reproducing all logged full-game grades"
        elif len(ok) > 1:
            why = f"{len(ok)} candidates reproduce the grades"
            if len({s[1] for s in ok}) == 1 and len({(s[0]["home"], s[0]["away"]) for s in ok}) == 1:
                accepted = min(ok, key=lambda s: s[0]["date"])  # earliest: leak-safe date, identity of the series
                why += "; earliest kept (accepted=2: date is a lower bound, no score used)"
        elif len(uniq) == 1 and uniq[0][2] == 0 and uniq[0][3] == 0 and \
                (ref - timedelta(days=1)).isoformat() <= uniq[0][0]["date"] <= ref.isoformat():
            accepted, why = uniq[0], "single candidate; no gradable full-game line"
        else:
            why = "no candidate" if not uniq else f"{len(uniq)} candidates, none consistent"
        for s in uniq or [None]:
            g, how, ag, dis = s if s else ({}, "", 0, 0)
            home, away = (g.get("home"), g.get("away")) if how == "SAME" else (g.get("away"), g.get("home"))
            hs, as_ = (g.get("home_score"), g.get("away_score"))
            out.append(dict(card_id=card, competition=comp, reference_date=r0["date"], reference_basis=r0["date_basis"],
                            card_home=r0["home"], card_away=r0["away"], date=g.get("date", ""), home=g.get("home", ""),
                            away=g.get("away", ""), home_score=B.fmt(hs) if hs is not None else "",
                            away_score=B.fmt(as_) if as_ is not None else "", neutral=g.get("neutral", ""),
                            orientation=how, endpoint=g.get("endpoint", ""), grades_agree=ag, grades_disagree=dis, source=g.get("source", ""),
                            source_id=g.get("source_id", ""),
                            accepted=(2 if len(ok) > 1 else 1) if (s is not None and accepted is s) else 0, reason=why))
    fields = ["card_id", "competition", "reference_date", "reference_basis", "card_home", "card_away", "date", "home", "away",
              "home_score", "away_score", "neutral", "orientation", "endpoint", "grades_agree", "grades_disagree", "source", "source_id",
              "accepted", "reason"]
    B.write(HERE / "MATCHES.csv", out, fields)
    acc = sum(1 for o in out if o["accepted"])
    print(f"cards tried {len({o['card_id'] for o in out})}  accepted {acc}")


if __name__ == "__main__":
    main()
