import sys
EXTRA_FUNC = '''

# ---------------------------------------------------------------------------------------------------------------
# Extra fields (12 Dec 2026): objects present in the saved match pages that earlier builds did not table.
# New tables only (existing tables are unchanged). Values as recorded; nothing computed. Fan-vote / prediction fields
# (winVotes, voteHomeWin, voteAwayWin, userVoted*, enableExpert, expert*) are never read.
# ---------------------------------------------------------------------------------------------------------------
def _blank(x):
    return "" if x is None or x == 0 and x is not False else x


def extra_game(base, src, g, s, H, A, XG, XT, XK, XS, XB, XC):
    """Append rows for the extra tables for one game. g = page 'game' object, s = page 'stats' object."""
    XG.append({**base, "round_type_id": _blank(g.get("roundTypeId")), "status_code": g.get("status"),
               "comp_rp_id": g.get("compRPId"), "has_team_sheets": g.get("hasTeamSheets"), **src})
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
    """Write a new extra table (gzip when it is expected to exceed 3 MB: > 20,000 rows); provenance columns last."""
    keys = []
    for r in rows_:
        for k in r:
            if k not in keys: keys.append(k)
    for k in ("source_url", "source_sha256"):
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
'''
def patch(path):
    s=open(path).read()
    assert 'extra_game' not in s
    s=s.replace('\n\ndef main():', EXTRA_FUNC+'\n\ndef main():',1)
    a='    pages = []\n'
    assert a in s; s=s.replace(a,'    pages = []; SHA = {}\n',1)
    a='            pages.append((r["url"], r["raw_path"]))'
    assert a in s; s=s.replace(a,a+'\n            SHA[r["url"]] = r["sha256"]',1)
    a='    G, P, T, E = [], [], [], []\n'
    assert a in s; s=s.replace(a,a+'    XG, XT, XK, XS, XB, XC = [], [], [], [], [], []\n',1)
    a='        src = {"source_url": url}\n'
    assert a in s; s=s.replace(a,a+'        src2 = {"source_url": url, "source_sha256": SHA.get(url, "")}\n',1)
    a='        ts = s.get("teamStats") or {}\n'
    assert s.count(a)==1; s=s.replace(a,'        extra_game(base, src2, g, s, H, A, XG, XT, XK, XS, XB, XC)\n'+a,1)
    a='    w("games.csv", G); w("player_game_stats.csv", P); w("team_game_stats.csv", T); w("scoring_events.csv", E)\n'
    assert a in s
    s=s.replace(a,a+'''    for name, rows_ in (("games_extra.csv", XG), ("team_game_extra.csv", XT), ("key_events.csv", XK), ("sinbin_ends.csv", XS),
                        ("substitutions.csv", XB), ("commentary.csv", XC)):
        write_extra(DATA, name, rows_)
''',1)
    open(path,'w').write(s)
for p in sys.argv[1:]: patch(p)
