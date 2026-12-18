#!/usr/bin/env python3
"""nrl.com match-centre JSON for the extra competitions (Pacific Championships, RL World Cup, Internationals, WCC, NSW Cup, Hostplus Cup, NSW Women's, BMD, ...)
-> NEW tables nrlx_* (gap fill 12 Dec 2026). Offline. Source: raw/nrl_extra_1212 (gapx RECEIPTS; robots ALLOWED; source_type original; nrl.com content (c) NRL, data supplied by
Stats Perform / Champion Data, private research use only, as in README). Same parsing as parse_nrlcom.py (values as recorded) except: competition name comes from the JSON's own
competition object, fantasy/odds/bet/price/tip/predict fields are dropped by name, matches dated after 2026-12-09 are dropped, every row carries source_url/source_file/retrieved_at/source_type.
Tables (data/): nrlx_matches, nrlx_player_match_stats, nrlx_team_match_stats, nrlx_match_events, nrlx_lineups, nrlx_coverage (matches per competition-season).
Run: cd rugby_league && python3 -I scripts/extract_nrl_extra_1212.py"""
import csv, gzip, json, os, re, sys, collections
from datetime import datetime
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "..", "american_football_r2", "scripts"))
import extract_common as ec
ec.PART_LIMIT = 30_000_000
DATA = os.path.join(ROOT, "data"); SRC = os.path.join(ROOT, "raw", "nrl_extra_1212")
DROP = re.compile(r"fantasy|odds|bet|price|tip|predict", re.I)
EVENT_KEEP = {"Try", "Goal", "GoalMissed", "SinBin", "SendOff", "FieldGoal", "FieldGoalMissed", "PenaltyTry", "OnReport", "Interchange", "CaptainsChallenge", "Penalty", "GameTime", "TwoPointFieldGoal"}
rec = [r for r in csv.DictReader(open(os.path.join(SRC, "RECEIPTS.csv"), newline="")) if r["http_status"] == "200" and r["raw_path"] and "/draw/data" not in r["url"] and r["url"].endswith("/data")]
P, T, E, M, L = [], [], [], [], []
seen = set(); late = 0; bad = 0; chk = collections.Counter()
for r in rec:
    try: m = json.loads(gzip.open(os.path.join(ROOT, r["raw_path"])).read())
    except Exception: bad += 1; continue
    if m.get("matchState") != "FullTime" or m.get("matchId") in seen: continue
    st = datetime.fromisoformat(m["startTime"].replace("Z", "+00:00"))
    if st.date().isoformat() > ec.CUTOFF: late += 1; continue
    seen.add(m["matchId"])
    cp = m.get("competition") or {}
    comp = cp.get("name") or str(cp.get("competitionId")) if isinstance(cp, dict) else str(cp)
    H, A = m["homeTeam"], m["awayTeam"]
    prov = {"source_url": r["url"], "source_file": r["raw_path"], "retrieved_at": r["retrieved_at"], "source_type": "original"}
    base = {"competition": comp, "competition_id": cp.get("competitionId") if isinstance(cp, dict) else "", "season": m["matchId"][:4], "nrl_match_id": m["matchId"]}
    M.append({**base, "kickoff_utc": st.isoformat(), "round": m.get("roundTitle"), "round_number": m.get("roundNumber"), "venue": m.get("venue"), "venue_city": m.get("venueCity"),
              "attendance": m.get("attendance"), "ground_conditions": m.get("groundConditions"), "weather": m.get("weather"), "extra_time": m.get("hasExtraTime"),
              "home_team": H.get("name"), "home_team_id": H.get("teamId"), "away_team": A.get("name"), "away_team_id": A.get("teamId"), "home_score": H.get("score"), "away_score": A.get("score"),
              "ht_home": (H.get("scoring") or {}).get("halfTimeScore"), "ht_away": (A.get("scoring") or {}).get("halfTimeScore"),
              "referees": "; ".join(f"{o.get('firstName','')} {o.get('lastName','')} ({o.get('position','')})" for o in m.get("officials") or []),
              "home_coach": "; ".join(f"{c.get('firstName','')} {c.get('lastName','')}" for c in H.get("coaches") or []),
              "away_coach": "; ".join(f"{c.get('firstName','')} {c.get('lastName','')}" for c in A.get("coaches") or []), **prov})
    names = {}
    for side, tm in (("home", H), ("away", A)):
        for p in tm.get("players") or []:
            names[p["playerId"]] = (side, tm, p)
            L.append({**base, "team": tm.get("name"), "team_id": tm.get("teamId"), "side": side, "player_id": p.get("playerId"),
                      "player": f"{p.get('firstName','')} {p.get('lastName','')}".strip(), "jersey": p.get("number"), "position": p.get("position"),
                      **{k: v for k, v in p.items() if k not in ("playerId", "firstName", "lastName", "number", "position", "headImage", "bodyImage", "url", "profileImage") and not DROP.search(k) and not isinstance(v, (dict, list))}, **prov})
    pst = (m.get("stats") or {}).get("players") or {}
    for side, key in (("home", "homeTeam"), ("away", "awayTeam")):
        tm = H if side == "home" else A
        for ps in pst.get(key) or []:
            info = names.get(ps.get("playerId"), (side, tm, {}))[2]
            row = {**base, "team": tm.get("name"), "team_id": tm.get("teamId"), "side": side, "player_id": ps.get("playerId"),
                   "player": f"{info.get('firstName','')} {info.get('lastName','')}".strip(), "jersey": info.get("number"), "position": info.get("position")}
            for k, v in ps.items():
                if k != "playerId" and not DROP.search(k): row[k] = v
            row.update(prov); P.append(row)
    for grp in (m.get("stats") or {}).get("groups") or []:
        for s in grp.get("stats") or []:
            if DROP.search(s.get("title", "")): continue
            for side in ("home", "away"):
                v = s.get(side + "Value") or {}
                T.append({**base, "team": (H if side == "home" else A).get("name"), "side": side, "group": grp.get("title"), "stat": s.get("title"), "value": v.get("value"),
                          "numerator": v.get("numerator", ""), "denominator": v.get("denominator", ""), "units": s.get("units", ""), **prov})
    for e in m.get("timeline") or []:
        if e.get("type") not in EVENT_KEEP: continue
        side = "home" if e.get("teamId") == H.get("teamId") else ("away" if e.get("teamId") == A.get("teamId") else "")
        pl = names.get(e.get("playerId"), (None, None, {}))[2]
        gs = e.get("gameSeconds") or 0
        E.append({**base, "event": e.get("type"), "title": e.get("title"), "game_seconds": e.get("gameSeconds"), "minute": gs // 60 + (1 if gs % 60 else 0), "side": side,
                  "team": (H if side == "home" else A).get("name") if side else "", "player_id": e.get("playerId", ""), "player": f"{pl.get('firstName','')} {pl.get('lastName','')}".strip(),
                  "home_score": e.get("homeScore", ""), "away_score": e.get("awayScore", ""), **prov})
PROV = ["source_url", "source_file", "retrieved_at", "source_type"]
def w(name, rows):
    if not rows: return
    keys = list(dict.fromkeys(k for r in rows for k in r if k not in PROV)) + PROV
    for k in keys: assert not (ec.banned(k) or DROP.search(k)), k
    ec.write_table(DATA, name, keys, [[ec.s(r.get(k)) for k in keys] for r in rows])
w("nrlx_matches", M); w("nrlx_player_match_stats", P); w("nrlx_team_match_stats", T); w("nrlx_match_events", E); w("nrlx_lineups", L)
cov = collections.defaultdict(lambda: [0, set(), 0])
for x in M: c = cov[(x["competition"], x["season"])]; c[0] += 1
pm = collections.Counter((x["competition"], x["season"], x["nrl_match_id"]) for x in P)
for (c, s, g), n in pm.items(): cov[(c, s)][1].add(g); cov[(c, s)][2] += n
ec.write_table(DATA, "nrlx_coverage", ["competition", "season", "matches", "matches_with_player_stats", "player_stat_rows"], [[c, s, v[0], len(v[1]), v[2]] for (c, s), v in sorted(cov.items())])
print("matches", len(M), "player rows", len(P), "team stat rows", len(T), "events", len(E), "lineups", len(L), "unreadable", bad, "after cutoff", late)
for (c, s), v in sorted(cov.items()): print(c, s, v[0], "matches", len(v[1]), "with player stats", v[2], "rows")
