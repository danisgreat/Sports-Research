"""Parse RugbyPass match-centre pages (raw/, via RECEIPTS.csv) into tidy CSVs. Only whitelisted sporting fields are read:
fan-vote / prediction fields in the page (winVotes, voteHomeWin, expert...) are never touched."""
import csv, gzip, os, re, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from crawl_rugbypass_bfs import jsobj, in_scope

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CUTOFF = "2026-12-09T23:59:59"   # kickoff (UTC) cutoff for every table: nothing dated after 9 Dec 2026 (rule of the 12 Dec 2026 extra-fields round)
DATA = os.path.join(ROOT, "gap_1212", "data"); PFX = "rp_gap_"
RCPT = os.path.join(ROOT, "raw", "gap_rp", "RECEIPTS.csv")
WINTER = {"premiership", "top-14", "united-rugby-championship", "premiership-womens-rugby", "premiership-cup", "celtic-challenge"}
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


# ---------------------------------------------------------------------------------------------------------------
# Extra fields (12 Dec 2026): objects present in the saved match pages that earlier builds did not table.
# New tables only (existing tables are unchanged). Values as recorded; nothing computed. Fan-vote / prediction fields
# (winVotes, voteHomeWin, voteAwayWin, userVoted*, enableExpert, expert*) are never read.
# ---------------------------------------------------------------------------------------------------------------
def extra_game(base, src, g, s, H, A, XG, XT, XK, XS, XB, XC, XP):
    """Append rows for the extra tables for one game. g = page 'game' object, s = page 'stats' object."""
    XG.append({**base, "round_type_id": "" if g.get("roundTypeId") is None else g.get("roundTypeId"), "status_code": g.get("status"),
               "comp_rp_id": g.get("compRPId"), "has_team_sheets": g.get("hasTeamSheets"), **src})
    for side, team, plist in (("home", H, g.get("homePlayers") or []), ("away", A, g.get("awayPlayers") or [])):
        for pl in plist:
            if "shirt" in pl:      # only some pages (e.g. Georgia, Rugby Europe-style team sheets) carry a separate shirt number
                XP.append({**base, "team": team.get("menuName") or team.get("name"), "team_id": team.get("id"), "side": side,
                           "player_id": pl.get("id"), "player": pl.get("fname"), "shirt_number": pl.get("shirt"),
                           "pos_id": pl.get("pos_id"), **src})
    gc = s.get("gameCards") or {}
    wd = (s.get("pointsFlow") or {}).get("wormData")
    til = wd.get("time_in_lead") if isinstance(wd, dict) else None
    til = til if isinstance(til, dict) else {}
    rs = s.get("ruckSpeed") or {}
    for side, team in (("home", H), ("away", A)):
        c = gc.get(side + "Team") or {}
        tl = til.get(side + "_team") or {}
        XT.append({**base, "team": team.get("menuName") or team.get("name"), "team_id": team.get("id"), "side": side,
                   "team_wr_id": team.get("wr_id"), "team_rpid": team.get("rpid"), "team_db_id": team.get("dbId"),
                   "team_gender_code": team.get("gender"),
                   "game_cards_total_yellow": c.get("totalYellow", ""), "game_cards_total_red": c.get("totalRed", ""),
                   "time_in_lead_minutes": tl.get("minutes", ""), "time_in_lead_percentage": tl.get("percentage", ""),
                   "points_last_10_min": tl.get("points10", ""),
                   "ruck_speed_average": "" if rs.get(side + "RucksAverage") is None else rs.get(side + "RucksAverage"), **src})
    ke = s.get("keyEvents") or {}
    for i, e in enumerate(ke.get("eventList") or []):
        if e.get("type") == "line":      # decorative separator (id 0, seconds -1), not an event
            continue
        XK.append({**base, "seq": i, "event_type": e.get("type"), "interval": e.get("interval", ""), "label": e.get("label", ""),
                   "team": e.get("team", ""), "team_id": e.get("team_id", ""), "side": e.get("side", ""),
                   "player": e.get("player", ""), "player_id": e.get("playerId", ""), "time_display": e.get("time", ""),
                   "seconds": e.get("seconds", ""), "score_after": e.get("score", ""),
                   "conversion_player": e.get("conversionPlayer", ""), "conversion_player_id": e.get("conversionPlayerId", ""),
                   "conversion_time": e.get("conversionTime", ""), "conversion_score": e.get("conversionScore", ""),
                   "event_id": e.get("id", ""), **src})
    for e in ke.get("sinbinEnds") or []:
        XS.append({**base, "team": e.get("teamName"), "team_id": e.get("team_id"), "side": e.get("team"),
                   "player_id": e.get("playerId"), "player": e.get("playerName"), "event_type": e.get("eventType"),
                   "minute": e.get("minute"), "second": e.get("seconds"), "period": e.get("period"),
                   "display_time": e.get("displayTime"), "match_time": e.get("matchTime"),
                   "home_score": e.get("homeScore"), "away_score": e.get("awayScore"), "event_id": e.get("id"), **src})
    sub = s.get("substitutions") or {}
    for side, key, team in (("home", "homeTeam", H), ("away", "awayTeam", A)):
        for e in sub.get(key) or []:
            on = e.get("subOn") or {}; off = e.get("subOff") or {}
            XB.append({**base, "team": team.get("menuName") or team.get("name"), "team_id": team.get("id"), "side": side,
                       "minute": e.get("minute"), "second": e.get("second"), "period": e.get("period"),
                       "player_off_id": off.get("id", ""), "player_off": off.get("name", ""),
                       "player_on_id": on.get("id", ""), "player_on": on.get("name", ""), "sub_id": e.get("id"), **src})
    for m in (s.get("commentary") or {}).get("messages") or []:
        XC.append({**base, "message_id": m.get("id"), "minute": m.get("time"), "label": m.get("label", ""),
                   "icon": "" if m.get("icon") in (0, None) else m.get("icon"), "comment": m.get("comment"),
                   "flag_try": m.get("try"), "flag_penalty_try": m.get("pTry"), "flag_penalty_goal": m.get("pg"),
                   "flag_conversion": m.get("con"), "flag_drop_goal": m.get("dg"), "flag_yellow_card": m.get("yc"),
                   "flag_red_card": m.get("rc"), **src})


def write_extra(DATA, name, rows_):
    name = name if name.startswith("rp_gap_") else name
    """Write a new extra table (gzip when it is expected to exceed 3 MB: > 20,000 rows); provenance columns last."""
    if not rows_:      # nothing in this folder's pages: write no file (and remove a stale one)
        for old in (os.path.join(DATA, name), os.path.join(DATA, name + ".gz")):
            if os.path.exists(old): os.remove(old)
        print(name, "0 rows (no file written)")
        return
    for r in rows_:
        r["retrieved_at"] = RET.get(r.get("source_url"), ""); r["source_type"] = "original"
    keys = []
    for r in rows_:
        for k in r:
            if k not in keys: keys.append(k)
    for k in ("source_url", "retrieved_at", "source_type", "source_sha256"):
        if k in keys:
            keys.remove(k); keys.append(k)
    gz = len(rows_) > 20000
    path = os.path.join(DATA, name + (".gz" if gz else ""))
    for old in (os.path.join(DATA, name), os.path.join(DATA, name + ".gz")):
        if os.path.exists(old) and old != path: os.remove(old)
    fh = gzip.open(path, "wt", newline="", encoding="utf-8") if gz else open(path, "w", newline="")
    with fh:
        wr = csv.DictWriter(fh, fieldnames=keys); wr.writeheader(); wr.writerows(rows_)
    print(os.path.basename(path), len(rows_))


RET = {}


def main():
    HELD = set()
    for fo in ("rugby_union", "rugby_r2"):
        HELD |= {r["game_id"] for r in csv.DictReader(open(os.path.join(os.path.dirname(ROOT), fo, "data", "games.csv")))}
    pages = []; SHA = {}
    for r in csv.DictReader(open(RCPT)):
        if r["http_status"] == "200" and "/live/" in r["url"] and "?g=" in r["url"]:
            pages.append((r["url"], r["raw_path"]))
            SHA[r["url"]] = r["sha256"]; RET[r["url"]] = r["retrieved_at"]
    G, P, T, E = [], [], [], []
    XG, XT, XK, XS, XB, XC, XP = [], [], [], [], [], [], []
    seen = set(); unfinished = 0
    types = defaultdict(int)
    for url, rp in pages:
        try: t = gzip.open(os.path.join(ROOT, rp)).read().decode("utf-8", "replace")
        except (OSError, EOFError): print("unreadable (file being written?)", rp); continue
        g = jsobj(t, "game", "{")
        if not g or g.get("id") in seen:
            continue
        if str(g.get("id")) in HELD:
            continue
        try:
            if not 2021 <= int(str(g.get("season"))[:4]) <= 2026: continue
        except ValueError:
            continue
        if not (g.get("finished") or g.get("status") == 2 or g.get("dateStatus") == "Full Time"):
            unfinished += 1; continue
        if (g.get("date") or "") > CUTOFF:
            continue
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
        src2 = {"source_url": url, "source_sha256": SHA.get(url, "")}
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
        extra_game(base, src2, g, s, H, A, XG, XT, XK, XS, XB, XC, XP)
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
        write_extra(DATA, name, rows_)
    G.sort(key=lambda r: (r["comp_uri"], r["kickoff_utc"] or ""))
    w(PFX+"games.csv", G); w(PFX+"player_game_stats.csv", P); w(PFX+"team_game_stats.csv", T); w(PFX+"scoring_events.csv", E)
    for name, rows_ in ((PFX+"games_extra.csv", XG), (PFX+"team_game_extra.csv", XT), (PFX+"key_events.csv", XK), (PFX+"sinbin_ends.csv", XS),
                        (PFX+"substitutions.csv", XB), (PFX+"commentary.csv", XC), (PFX+"player_game_extra.csv", XP)):
        write_extra(DATA, name, rows_)
    print("unfinished in-scope pages skipped", unfinished, "event types", dict(types))


if __name__ == "__main__":
    main()
