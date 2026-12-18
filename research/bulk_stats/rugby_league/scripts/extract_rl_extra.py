#!/usr/bin/env python3
"""Extra fields from the saved nrl.com match-centre JSON (added 12 Dec 2026). Reads raw/ via RECEIPTS.csv (no network).
Same file selection as parse_nrlcom.py (matchState FullTime, one row per matchId). JSON is only parsed, never executed.
New side tables (existing nrlcom_* tables are untouched), every row carries nrl_match_id + source_url/source_file/retrieved_at:
  nrlcom_timeline_extra       timeline events NOT kept in nrlcom_match_events (Error, LineBreak, KickBomb, SetRestart,
                              RuckInfringement, LineDropout, OffsideWithinTenMetres, VideoReferee, FortyTwenty, TwentyForty,
                              OnePointFieldGoal(+Missed), TwoPointFieldGoalMissed, InjuryInterchange) plus kept-type events that carry
                              fields the old table dropped (description, off_player_id)
  nrlcom_officials            match officials and head coaches with profile ids and positions
  nrlcom_top_performers       stats.topPerformers (title, home/away player id, player name, total)
  nrlcom_lineups              team lists: player id, number, position, isOnField, isCaptain, team captainPlayerId
  nrlcom_position_groups      positionGroups (home/away player profile ids per position)
  nrlcom_team_scoring         scoring.* (conversions, penaltyGoals, tries, fieldGoals, onePointFieldGoals, twoPointFieldGoals)
                              attempts/made + summaries text, and discipline sinBin/sendOff summaries
  nrlcom_team_stat_flags      stats.groups[].stats[] flags the old long table dropped: type, keyStatOrder, maxValue, isLeader
  nrlcom_player_stat_definitions  stats.players.meta (stat key -> title, type, units) (Fantasy group skipped by name)
  nrlcom_match_extra          matchMode, matchState, updated, roundNumber, gameSeconds, segmentCount, segmentDuration,
                              hasOnFieldTracking, animateMatchClock, showTeamPositions/showPlayerPositions, indigenous round labels, URLs
Nothing is computed. Banned names (fantasy/odds/bet/price/tip/predict/ticket) are dropped. Images/video 'content' are skipped.
Rows after 2026-12-09 are dropped. Run: cd rugby_league && python3 -I scripts/extract_rl_extra.py"""
import csv, gzip, json, os, re, glob, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
CUTOFF = "2026-12-09"
EVENT_KEEP = {"Try", "Goal", "GoalMissed", "SinBin", "SendOff", "FieldGoal", "FieldGoalMissed", "PenaltyTry", "OnReport",
              "Interchange", "CaptainsChallenge", "Penalty", "GameTime", "TwoPointFieldGoal"}
BANNED = re.compile(r"fantasy|odds|bet|price|tip|predict|ticket", re.I)
PART = 60_000_000  # uncompressed bytes per part (outputs are gzip; parts stay far below 40 MB)
PROV = ["source_url", "source_file", "retrieved_at"]
BASE = ["competition", "season", "nrl_match_id", "rlp_match_id"]
COMP = {111: "NRL", 116: "State of Origin", 161: "NRLW", 156: "Women's State of Origin"}


def write_table(name, cols, rows):
    assert not any(BANNED.search(c) for c in cols), (name, cols)
    for old in glob.glob(os.path.join(DATA, name + ".csv*")) + glob.glob(os.path.join(DATA, name + "_part*.csv*")):
        os.remove(old)
    import io
    parts, buf, size = [], io.StringIO(), 0
    w = csv.writer(buf)
    w.writerow(cols)
    header = buf.getvalue()
    cur = [header]
    for r in rows:
        b = io.StringIO()
        csv.writer(b).writerow(["" if r.get(c) is None else r.get(c) for c in cols])
        line = b.getvalue()
        if size + len(line) > PART and size > 0:
            parts.append(cur)
            cur, size = [header], 0
        cur.append(line)
        size += len(line)
    parts.append(cur)
    total = sum(len(x) for p in parts for x in p)
    out = []
    for i, p in enumerate(parts):
        suffix = "" if len(parts) == 1 else "_part%d" % (i + 1)
        fn = os.path.join(DATA, name + suffix + ".csv")
        txt = "".join(p)
        if total > 3_000_000:
            fn += ".gz"
            with gzip.open(fn, "wt", encoding="utf-8", newline="", compresslevel=9) as f:
                f.write(txt)
        else:
            with open(fn, "w", encoding="utf-8", newline="") as f:
                f.write(txt)
        out.append(fn)
    return out, len(rows)


def pname(p):
    return f"{p.get('firstName', '')} {p.get('lastName', '')}".strip()


def main():
    t0 = time.time()
    rlp = {}
    with open(os.path.join(DATA, "nrlcom_matches.csv"), newline="") as f:
        for r in csv.DictReader(f):
            rlp[r["nrl_match_id"]] = r["rlp_match_id"]
    receipts = [r for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv")))
                if r["http_status"] == "200" and "nrl.com/draw/" in r["url"] and r["url"].endswith("/data") and "draw/data" not in r["url"]]
    seen = set()
    TL, OF, TP, LU, PG, SC, SF, MX = [], [], [], [], [], [], [], []
    DEFS = {}
    n_files = 0
    for r in receipts:
        m = json.loads(gzip.open(os.path.join(ROOT, r["raw_path"])).read())
        if m.get("matchState") != "FullTime" or m.get("matchId") in seen:
            continue
        seen.add(m["matchId"])
        if m["startTime"][:10] > CUTOFF:
            continue
        n_files += 1
        comp = COMP.get((m.get("competition") or {}).get("competitionId"), str((m.get("competition") or {}).get("name")))
        mid = m["matchId"]
        base = {"competition": comp, "season": mid[:4], "nrl_match_id": mid, "rlp_match_id": rlp.get(mid, "")}
        prov = {"source_url": r["url"], "source_file": r["raw_path"], "retrieved_at": r["retrieved_at"]}
        H, A = m["homeTeam"], m["awayTeam"]
        sides = {H.get("teamId"): ("home", H), A.get("teamId"): ("away", A)}
        names = {}
        for side, tm in (("home", H), ("away", A)):
            for p in tm.get("players") or []:
                names[p["playerId"]] = (side, p)
        # match extra
        MX.append({**base, "match_mode": m.get("matchMode"), "match_state": m.get("matchState"), "updated": m.get("updated"),
                   "round_number": m.get("roundNumber"), "game_seconds": m.get("gameSeconds"), "segment_count": m.get("segmentCount"),
                   "segment_duration": m.get("segmentDuration"), "has_on_field_tracking": m.get("hasOnFieldTracking"),
                   "animate_match_clock": m.get("animateMatchClock"), "show_team_positions": m.get("showTeamPositions"),
                   "show_player_positions": m.get("showPlayerPositions"), "match_url": m.get("url"),
                   "competition_id": (m.get("competition") or {}).get("competitionId"),
                   "venue_indigenous_group": m.get("venueIndigenousGroup"),
                   "home_team_id": H.get("teamId"), "away_team_id": A.get("teamId"),
                   "home_nick_name": H.get("nickName"), "away_nick_name": A.get("nickName"),
                   "home_captain_player_id": H.get("captainPlayerId"), "away_captain_player_id": A.get("captainPlayerId"),
                   "home_indigenous_group": H.get("indigenousGroup"), "away_indigenous_group": A.get("indigenousGroup"),
                   "home_team_page_url": H.get("url"), "away_team_page_url": A.get("url"), **prov})
        # officials and coaches
        for i, o in enumerate(m.get("officials") or []):
            OF.append({**base, "role_group": "match_official", "order": i + 1, "side": "", "team": "", "profile_id": o.get("profileId"),
                       "first_name": o.get("firstName"), "last_name": o.get("lastName"), "position": o.get("position"),
                       "profile_url": o.get("url"), **prov})
        for side, tm in (("home", H), ("away", A)):
            for i, c in enumerate(tm.get("coaches") or []):
                OF.append({**base, "role_group": "coach", "order": i + 1, "side": side, "team": tm.get("name"),
                           "profile_id": c.get("profileId"), "first_name": c.get("firstName"), "last_name": c.get("lastName"),
                           "position": c.get("position"), "profile_url": c.get("url"), **prov})
        # top performers
        st = m.get("stats") or {}
        for i, tp in enumerate(st.get("topPerformers") or []):
            if BANNED.search(tp.get("title") or ""):  # 'Most Fantasy Points' is skipped
                continue
            hp, ap = tp.get("homePlayerId"), tp.get("awayPlayerId")
            TP.append({**base, "order": i + 1, "title": tp.get("title"), "home_player_id": hp,
                       "home_player": pname(names.get(hp, ("", {}))[1]), "home_total": tp.get("homeTotal"), "away_player_id": ap,
                       "away_player": pname(names.get(ap, ("", {}))[1]), "away_total": tp.get("awayTotal"), **prov})
        # lineups
        for side, tm in (("home", H), ("away", A)):
            for i, p in enumerate(tm.get("players") or []):
                LU.append({**base, "side": side, "team": tm.get("name"), "team_id": tm.get("teamId"), "list_order": i + 1,
                           "player_id": p.get("playerId"), "player": pname(p), "number": p.get("number"), "position": p.get("position"),
                           "is_on_field": p.get("isOnField"), "is_captain": p.get("isCaptain", ""),
                           "is_team_captain_id_match": tm.get("captainPlayerId") == p.get("playerId"),
                           "player_profile_url": p.get("url"), **prov})
        # position groups
        for g in m.get("positionGroups") or []:
            for p in g.get("positions") or []:
                hp, ap = p.get("homeProfileId"), p.get("awayProfileId")
                PG.append({**base, "group": g.get("title"), "position": p.get("name"), "home_profile_id": hp,
                           "home_player": pname(names.get(hp, ("", {}))[1]), "away_profile_id": ap,
                           "away_player": pname(names.get(ap, ("", {}))[1]), **prov})
        # scoring / discipline summaries
        for side, tm in (("home", H), ("away", A)):
            for kind, grp in (("scoring", tm.get("scoring") or {}), ("discipline", tm.get("discipline") or {})):
                for k, v in grp.items():
                    if isinstance(v, dict):
                        SC.append({**base, "side": side, "team": tm.get("name"), "section": kind, "item": k,
                                   "attempts": v.get("attempts", ""), "made": v.get("made", ""),
                                   "summaries": " | ".join(v.get("summaries") or []), "n_summaries": len(v.get("summaries") or []), **prov})
                    else:
                        SC.append({**base, "side": side, "team": tm.get("name"), "section": kind, "item": k, "attempts": "",
                                   "made": "", "summaries": "", "n_summaries": "", "value": v, **prov})
        # team stat flags
        for g in st.get("groups") or []:
            for s in g.get("stats") or []:
                if BANNED.search(s.get("title", "")):
                    continue
                for side in ("home", "away"):
                    v = s.get(side + "Value") or {}
                    SF.append({**base, "side": side, "team": (H if side == "home" else A).get("name"), "group": g.get("title"),
                               "stat": s.get("title"), "stat_type": s.get("type"), "units": s.get("units", ""),
                               "key_stat_order": s.get("keyStatOrder", ""), "max_value": s.get("maxValue", ""),
                               "is_leader": v.get("isLeader", ""), "value": v.get("value", ""), **prov})
        for g in (st.get("players") or {}).get("meta") or []:
            if BANNED.search(g.get("title", "")):
                continue
            for s in g.get("stats") or []:
                if BANNED.search(s.get("name", "")):
                    continue
                DEFS[(g.get("title"), s.get("name"))] = (s.get("title"), s.get("type"), s.get("units", ""))
        # timeline
        for i, e in enumerate(m.get("timeline") or []):
            typ = e.get("type")
            extra = typ not in EVENT_KEEP or "description" in e or "offPlayerId" in e
            if not extra:
                continue
            side, tm = sides.get(e.get("teamId"), ("", {}))
            pid = e.get("playerId", "")
            off = e.get("offPlayerId", "")
            TL.append({**base, "timeline_index": i, "event": typ, "title": e.get("title"), "description": e.get("description", ""),
                       "in_nrlcom_match_events": "yes" if typ in EVENT_KEEP else "no", "game_seconds": e.get("gameSeconds"),
                       "minute": (e.get("gameSeconds") or 0) // 60 + (1 if (e.get("gameSeconds") or 0) % 60 else 0),
                       "side": side, "team": tm.get("name", ""), "player_id": pid,
                       "player": pname(names.get(pid, ("", {}))[1]) if pid != "" else "", "off_player_id": off,
                       "off_player": pname(names.get(off, ("", {}))[1]) if off != "" else "",
                       "home_score": e.get("homeScore", ""), "away_score": e.get("awayScore", ""), **prov})
    DF = [{"stat_group": g, "stat_key": k, "title": v[0], "stat_type": v[1], "units": v[2]} for (g, k), v in sorted(DEFS.items())]
    for d in DF:
        d["source_url"] = "see nrlcom_matches.csv (stats.players.meta is identical across matches)"
    res = {}
    res["nrlcom_timeline_extra"] = write_table("nrlcom_timeline_extra", BASE + ["timeline_index", "event", "title", "description", "in_nrlcom_match_events", "game_seconds", "minute", "side", "team", "player_id", "player", "off_player_id", "off_player", "home_score", "away_score"] + PROV, TL)
    res["nrlcom_officials"] = write_table("nrlcom_officials", BASE + ["role_group", "order", "side", "team", "profile_id", "first_name", "last_name", "position", "profile_url"] + PROV, OF)
    res["nrlcom_top_performers"] = write_table("nrlcom_top_performers", BASE + ["order", "title", "home_player_id", "home_player", "home_total", "away_player_id", "away_player", "away_total"] + PROV, TP)
    res["nrlcom_lineups"] = write_table("nrlcom_lineups", BASE + ["side", "team", "team_id", "list_order", "player_id", "player", "number", "position", "is_on_field", "is_captain", "is_team_captain_id_match", "player_profile_url"] + PROV, LU)
    res["nrlcom_position_groups"] = write_table("nrlcom_position_groups", BASE + ["group", "position", "home_profile_id", "home_player", "away_profile_id", "away_player"] + PROV, PG)
    res["nrlcom_team_scoring"] = write_table("nrlcom_team_scoring", BASE + ["side", "team", "section", "item", "attempts", "made", "summaries", "n_summaries", "value"] + PROV, SC)
    res["nrlcom_team_stat_flags"] = write_table("nrlcom_team_stat_flags", BASE + ["side", "team", "group", "stat", "stat_type", "units", "key_stat_order", "max_value", "is_leader", "value"] + PROV, SF)
    res["nrlcom_player_stat_definitions"] = write_table("nrlcom_player_stat_definitions", ["stat_group", "stat_key", "title", "stat_type", "units", "source_url"], DF)
    res["nrlcom_match_extra"] = write_table("nrlcom_match_extra", BASE + ["match_mode", "match_state", "updated", "round_number", "game_seconds", "segment_count", "segment_duration", "has_on_field_tracking", "animate_match_clock", "show_team_positions", "show_player_positions", "match_url", "competition_id", "venue_indigenous_group", "home_team_id", "away_team_id", "home_nick_name", "away_nick_name", "home_captain_player_id", "away_captain_player_id", "home_indigenous_group", "away_indigenous_group", "home_team_page_url", "away_team_page_url"] + PROV, MX)
    print("matches", n_files)
    for k, (paths, n) in res.items():
        print(k, n, [(os.path.basename(p), os.path.getsize(p)) for p in paths])
    print("seconds", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
