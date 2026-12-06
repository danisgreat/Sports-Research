"""Parse nrl.com match-centre JSON into player/team stats and event timeline; link to RLP match ids by date and teams."""
import csv, gzip, json, os, re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
COMP = {111: "NRL", 116: "State of Origin", 161: "NRLW", 156: "Women's State of Origin"}
DROP = re.compile(r"fantasy|odds|bet|price|tip|predict", re.I)
EVENT_KEEP = {"Try", "Goal", "GoalMissed", "SinBin", "SendOff", "FieldGoal", "FieldGoalMissed", "PenaltyTry", "OnReport",
              "Interchange", "CaptainsChallenge", "Penalty", "GameTime", "TwoPointFieldGoal"}


def norm(s):
    return re.sub(r"[^a-z]", "", (s or "").lower())


def main():
    rlp = list(csv.DictReader(open(os.path.join(DATA, "games.csv")))) if os.path.exists(os.path.join(DATA, "games.csv")) else []
    by_date = {}
    for g in rlp:
        by_date.setdefault((g["competition"], g["date"]), []).append(g)
    receipts = []
    for fn in ("RECEIPTS.csv", "RECEIPTS_nrlcom.csv"):
        p = os.path.join(ROOT, fn)
        if os.path.exists(p):
            receipts += list(csv.DictReader(open(p)))
    P, T, E, M = [], [], [], []
    seen = set()
    for r in receipts:
        if r["http_status"] != "200" or "nrl.com/draw/" not in r["url"] or not r["url"].endswith("/data") or "draw/data" in r["url"]:
            continue
        m = json.loads(gzip.open(os.path.join(ROOT, r["raw_path"])).read())
        if m.get("matchState") != "FullTime" or m.get("matchId") in seen:
            continue
        seen.add(m["matchId"])
        comp = COMP.get((m.get("competition") or {}).get("competitionId"), str(m.get("competition")))
        st = datetime.fromisoformat(m["startTime"].replace("Z", "+00:00"))
        season = m["matchId"][:4]
        H, A = m["homeTeam"], m["awayTeam"]
        # link to RLP
        rid = ""
        for dd in (st.astimezone(ZoneInfo("Australia/Sydney")).date(), (st + timedelta(hours=12)).date(), st.date()):
            for g in by_date.get((comp, dd.isoformat()), []):
                hn = norm(g["home_team"]) + norm(g["home_short"])
                if norm(H.get("nickName")) and norm(H.get("nickName")) in hn or norm(H.get("name")) in hn:
                    rid = g["match_id"]; break
            if rid:
                break
        base = {"competition": comp, "season": season, "nrl_match_id": m["matchId"], "rlp_match_id": rid}
        src = {"source_url": r["url"]}
        M.append({**base, "kickoff_utc": st.isoformat(), "round": m.get("roundTitle"), "venue": m.get("venue"),
                  "venue_city": m.get("venueCity"), "attendance": m.get("attendance"), "ground_conditions": m.get("groundConditions"),
                  "weather": m.get("weather"), "extra_time": m.get("hasExtraTime"),
                  "home_team": H.get("name"), "away_team": A.get("name"), "home_score": H.get("score"), "away_score": A.get("score"),
                  "ht_home": (H.get("scoring") or {}).get("halfTimeScore"), "ht_away": (A.get("scoring") or {}).get("halfTimeScore"),
                  "referees": "; ".join(f"{o.get('firstName','')} {o.get('lastName','')} ({o.get('position','')})" for o in m.get("officials") or []),
                  "home_coach": "; ".join(f"{c.get('firstName','')} {c.get('lastName','')}" for c in H.get("coaches") or []),
                  "away_coach": "; ".join(f"{c.get('firstName','')} {c.get('lastName','')}" for c in A.get("coaches") or []), **src})
        names = {}
        for side, tm in (("home", H), ("away", A)):
            for p in tm.get("players") or []:
                names[p["playerId"]] = (side, tm, p)
        pst = (m.get("stats") or {}).get("players") or {}
        for side, key in (("home", "homeTeam"), ("away", "awayTeam")):
            tm = H if side == "home" else A
            for ps in pst.get(key) or []:
                info = names.get(ps.get("playerId"), (side, tm, {}))[2]
                row = {**base, "team": tm.get("name"), "team_id": tm.get("teamId"), "side": side, "player_id": ps.get("playerId"),
                       "player": f"{info.get('firstName','')} {info.get('lastName','')}".strip(), "jersey": info.get("number"),
                       "position": info.get("position")}
                for k, v in ps.items():
                    if k != "playerId" and not DROP.search(k):
                        row[k] = v
                row.update(src); P.append(row)
        for grp in (m.get("stats") or {}).get("groups") or []:
            for s in grp.get("stats") or []:
                if DROP.search(s.get("title", "")):
                    continue
                for side in ("home", "away"):
                    v = s.get(side + "Value") or {}
                    T.append({**base, "team": (H if side == "home" else A).get("name"), "side": side, "group": grp.get("title"),
                              "stat": s.get("title"), "value": v.get("value"), "numerator": v.get("numerator", ""),
                              "denominator": v.get("denominator", ""), "units": s.get("units", ""), **src})
        for e in m.get("timeline") or []:
            if e.get("type") not in EVENT_KEEP or e.get("type") == "GameTime" and False:
                continue
            side = "home" if e.get("teamId") == H.get("teamId") else ("away" if e.get("teamId") == A.get("teamId") else "")
            pl = names.get(e.get("playerId"), (None, None, {}))[2]
            E.append({**base, "event": e.get("type"), "title": e.get("title"), "game_seconds": e.get("gameSeconds"),
                      "minute": (e.get("gameSeconds") or 0) // 60 + (1 if (e.get("gameSeconds") or 0) % 60 else 0), "side": side,
                      "team": (H if side == "home" else A).get("name") if side else "", "player_id": e.get("playerId", ""),
                      "player": f"{pl.get('firstName','')} {pl.get('lastName','')}".strip(),
                      "home_score": e.get("homeScore", ""), "away_score": e.get("awayScore", ""), **src})

    def w(name, rows_):
        keys = []
        for r in rows_:
            for k in r:
                if k not in keys: keys.append(k)
        if "source_url" in keys:
            keys.remove("source_url"); keys.append("source_url")
        with open(os.path.join(DATA, name), "w", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=keys); wr.writeheader(); wr.writerows(rows_)
        print(name, len(rows_))
    w("nrlcom_matches.csv", M); w("nrlcom_player_match_stats.csv", P); w("nrlcom_team_match_stats.csv", T); w("nrlcom_match_events.csv", E)
    print("linked to RLP:", sum(1 for x in M if x["rlp_match_id"]), "/", len(M))


if __name__ == "__main__":
    main()
