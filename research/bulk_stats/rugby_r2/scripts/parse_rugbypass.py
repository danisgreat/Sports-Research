"""Parse RugbyPass match-centre pages (raw/, via RECEIPTS.csv) into tidy CSVs. Only whitelisted sporting fields are read:
fan-vote / prediction fields in the page (winVotes, voteHomeWin, expert...) are never touched."""
import csv, gzip, os, re, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(__file__))
from crawl_rugbypass_bfs import jsobj, in_scope

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
WINTER = {"premiership", "top-14", "united-rugby-championship"}
JERSEY_POS = {1: "Loosehead Prop", 2: "Hooker", 3: "Tighthead Prop", 4: "Lock", 5: "Lock", 6: "Blindside Flanker",
              7: "Openside Flanker", 8: "Number 8", 9: "Scrum-half", 10: "Fly-half", 11: "Left Wing", 12: "Inside Centre",
              13: "Outside Centre", 14: "Right Wing", 15: "Fullback"}
PLAYER_STATS = ["points", "tries", "try_assists", "carries", "carries_metres", "clean_breaks", "defenders_beaten", "offloads",
                "passes", "total_kicks", "total_tackles", "completed_tackles", "missed_tackles", "dominant_tackles",
                "turnovers_won", "turnovers_conceded", "ruck_turnovers", "lineouts_won", "penalties_conceded",
                "yellow_cards", "red_cards"]
EVENT_COLS = {"try": "tries_ev", "penalty-try": "penalty_tries_ev", "conversion": "conversions", "penalty": "penalty_goals",
              "drop-goal": "drop_goals", "yellow-card": "yellow_cards_ev", "red-card": "red_cards_ev"}


def snake(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower().replace("%", "pct")).strip("_")


def season_label(uri, code):
    y = int(str(code)[:4])
    return f"{y}-{str(y + 1)[2:]}" if uri in WINTER else str(y)


def num(x):
    if x is None:
        return ""
    s = str(x).replace("%", "").strip()
    return s[:-1] if re.fullmatch(r"-?\d+(\.\d+)?m", s) else s


R2_COMPS = {"european-champions-cup", "challenge-cup", "pro-d2", "japan-rugby-league-one", "major-league-rugby",
            "currie-cup", "bunnings-npc"}


def main():
    pages = []
    for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))):
        if r["http_status"] == "200" and "/live/" in r["url"] and "?g=" in r["url"]:
            pages.append((r["url"], r["raw_path"]))
    G, P, T, E = [], [], [], []
    seen = set(); unfinished = 0
    types = defaultdict(int)
    for url, rp in pages:
        t = gzip.open(os.path.join(ROOT, rp)).read().decode("utf-8", "replace")
        g = jsobj(t, "game", "{")
        if not g or g.get("id") in seen:
            continue
        if g.get("compUri") not in R2_COMPS or "women" in (g.get("compTitle") or "").lower():
            continue
        try:
            if not 2021 <= int(str(g.get("season"))[:4]) <= 2026: continue
        except ValueError:
            continue
        if not (g.get("finished") or g.get("status") == 2 or g.get("dateStatus") == "Full Time"):
            unfinished += 1; continue
        seen.add(g["id"])
        s = jsobj(t, "stats", "{") or {}
        ht = ["", ""]
        for e in (s.get("keyEvents") or {}).get("eventList") or []:
            if e.get("type") == "interval" and e.get("label") == "Half Time" and e.get("score"):
                ht = e["score"].split("-")
        if ht == ["", ""]:
            try:
                sec = s["pointsFlow"]["wormData"]["second"][0]
                ht = [sec["home"], sec["away"]]
            except (KeyError, IndexError, TypeError):
                pass
        H, A = g["homeTeam"], g["awayTeam"]
        base = {"competition": g.get("compTitle"), "comp_uri": g.get("compUri"),
                "season": season_label(g.get("compUri"), g.get("season")), "season_code": g.get("season"), "game_id": g["id"]}
        src = {"source_url": url}
        G.append({**base, "kickoff_utc": g.get("date"), "round": g.get("roundTitle"), "round_number": g.get("round"),
                  "venue": g.get("venue"), "referee": g.get("referee"),
                  "home_team": H.get("menuName") or H.get("name"), "home_team_short": H.get("name"), "home_team_id": H.get("id"),
                  "away_team": A.get("menuName") or A.get("name"), "away_team_short": A.get("name"), "away_team_id": A.get("id"),
                  "home_score": H.get("score"), "away_score": A.get("score"), "ht_home": ht[0], "ht_away": ht[1],
                  "status": g.get("dateStatus"),
                  "has_lineups": bool(g.get("homePlayers") or g.get("awayPlayers")), "has_team_stats": bool((s.get("teamStats") or {}).get("statsSummary")), **src})
        # player stats lists keyed by (team_id, player uri)
        pstat = defaultdict(dict); nonempty = set()
        for key, lst in ((s.get("playerStats") or {}).get("stats") or {}).items():
            if key not in PLAYER_STATS or not isinstance(lst, list):
                continue
            if lst:
                nonempty.add(key)
            for it in lst:
                uri = (it.get("link") or "").rstrip("/").rsplit("/", 1)[-1]
                pstat[(it.get("team"), uri)][key] = it.get("total")
        p_start = len(P)
        for side, team, plist in (("home", H, g.get("homePlayers") or []), ("away", A, g.get("awayPlayers") or [])):
            for p in plist:
                jersey = p.get("pos_id")
                ev = defaultdict(int)
                for e in p.get("events") or []:
                    types[e.get("type")] += 1
                    ev[EVENT_COLS.get(e.get("type"), "other_events")] += 1
                    E.append({**base, "team": team.get("menuName") or team.get("name"), "side": side, "player_id": p.get("id"),
                              "player": p.get("fname"), "event": e.get("type"), "minute": e.get("minute"),
                              "second": e.get("second"), "period": e.get("period"), **src})
                on = [e for e in p.get("subEvents") or [] if e.get("type") == "sub-on"]
                off = [e for e in p.get("subEvents") or [] if e.get("type") == "sub-off"]
                for e in (p.get("subEvents") or []):
                    E.append({**base, "team": team.get("menuName") or team.get("name"), "side": side, "player_id": p.get("id"),
                              "player": p.get("fname"), "event": e.get("type"), "minute": e.get("minute"),
                              "second": e.get("second"), "period": e.get("period"), **src})
                starter = isinstance(jersey, int) and jersey <= 15
                played = starter or bool(on)
                st = pstat.get((team.get("id"), p.get("uri")), {})
                row = {**base, "team": team.get("menuName") or team.get("name"), "team_id": team.get("id"), "side": side,
                       "player_id": p.get("id"), "player": p.get("fname"), "player_uri": p.get("uri"), "jersey": jersey,
                       "position": JERSEY_POS.get(jersey, "Replacement"), "position_group": p.get("pos"),
                       "starter": int(starter), "played": int(played),
                       "sub_on_minute": on[0]["minute"] if on else "", "sub_off_minute": off[0]["minute"] if off else "",
                       "tries_ev": ev["tries_ev"], "penalty_tries_ev": ev["penalty_tries_ev"], "conversions": ev["conversions"],
                       "penalty_goals": ev["penalty_goals"], "drop_goals": ev["drop_goals"],
                       "yellow_cards_ev": ev["yellow_cards_ev"], "red_cards_ev": ev["red_cards_ev"]}
                for k in PLAYER_STATS:
                    row[k] = st.get(k, 0 if (played and k in nonempty) else "")
                row.update(src)
                P.append(row)
        ts = s.get("teamStats") or {}
        if ts.get("statsSummary"):
            rows = {"home": {}, "away": {}}
            for grp in ("statsSummary", "setPlays", "attack", "turnovers", "penalties", "defence", "kicks"):
                for it in ts.get(grp) or []:
                    k = snake(it.get("title", ""))
                    rows["home"].setdefault(k, num(it.get("home"))); rows["away"].setdefault(k, num(it.get("away")))
            for side in ("home", "away"):
                rows[side]["territory_pct"] = num((ts.get("territory") or {}).get(side + "Percent"))
                rows[side]["possession_pct"] = num((ts.get("possession") or {}).get(side + "Percent"))
                rows[side]["possession_last10_pct"] = num((ts.get("possession") or {}).get(side + "Percent10"))
                ent = (ts.get("entries") or {}).get(side + "Team") or {}
                rows[side]["entries_22m"] = ent.get("entries", ""); rows[side]["points_per_22m_entry"] = ent.get("avgPoints", "")
                rs = s.get("ruckSpeed") or {}
                if rs.get("hasStats"):
                    rows[side]["rucks_won"] = rs.get(side + "RucksWon", "")
                    for b in ("zeroToThree", "threeToSix", "sixPlus"):
                        rows[side]["rucks_" + snake(b)] = (rs.get(b) or {}).get(side + "Team", "")
                for radar in ("attackRadar", "defenceRadar"):
                    for it in (s.get(radar) or {}).get("stats") or []:
                        rows[side].setdefault(snake(it.get("label", "")), (it.get(side + "Team") or {}).get("value", ""))
                cm = [r for r in P[p_start:] if r["side"] == side and r["carries_metres"] not in ("",)]
                rows[side]["carry_metres_sum_players"] = sum(int(r["carries_metres"] or 0) for r in cm) if cm else ""
            for side, team in (("home", H), ("away", A)):
                T.append({**base, "team": team.get("menuName") or team.get("name"), "team_id": team.get("id"), "side": side,
                          "points": team.get("score"), **rows[side], **src})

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
    G.sort(key=lambda r: (r["comp_uri"], r["kickoff_utc"] or ""))
    w("games.csv", G); w("player_game_stats.csv", P); w("team_game_stats.csv", T); w("scoring_events.csv", E)
    print("unfinished in-scope pages skipped", unfinished, "event types", dict(types))


if __name__ == "__main__":
    main()
