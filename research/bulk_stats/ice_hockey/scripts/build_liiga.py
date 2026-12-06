"""Build tidy CSVs in data/ from raw Liiga JSON listed in RECEIPTS.csv (status 200 only). No network."""
import csv, gzip, json, os, re, sys
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMP = "Liiga"
HEL = ZoneInfo("Europe/Helsinki")
CUTOFF = "2026-12-05"
DROP = re.compile(r"odd|moneyline|spread|line|price|bet|logo|picture|video|sponsor|extra_", re.I)  # betting-like names + media
def lbl(s): return f"{int(s)-1}-{str(s)[2:]}"
def tz(iso):
    d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return d.isoformat(), d.astimezone(HEL).isoformat(), d.astimezone(HEL).date().isoformat()
rec = {}; RET = {}
with open(os.path.join(ROOT, "RECEIPTS.csv")) as f:
    for r in csv.DictReader(f):
        if r["http_status"] == "200": rec[r["url"]] = r["raw_path"]; RET[r["url"]] = r["retrieved_at"]
def load(u): return json.load(gzip.open(os.path.join(ROOT, rec[u])))
B = "https://liiga.fi/api/v2"
out = defaultdict(list)
def num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
def ssum(vals):
    vals = [v for v in vals if num(v) is not None]
    return round(sum(vals), 4) if vals else ""
for url in sorted(rec):
    m = re.match(rf"{B}/games\?tournament=(\w+)&season=(\d+)$", url)
    if not m: continue
    tour, s = m.group(1), int(m.group(2))
    for g in load(url):
        start_utc, start_loc, date_loc = tz(g["start"])
        if not g.get("ended") or date_loc > CUTOFF: continue
        gid = g["id"]; du = f"{B}/games/{s}/{gid}"; su = f"{B}/games/stats/{s}/{gid}"
        if du not in rec or su not in rec: continue
        det = load(du); st = load(su); gd = det["game"]
        base = dict(competition=COMP, season=lbl(s), season_param=s, tournament=tour, game_id=gid)
        h, a = gd["homeTeam"], gd["awayTeam"]
        per = gd.get("periods") or []
        rink = gd.get("iceRink") or {}
        out["games"].append(dict(base, serie=gd.get("serie"), game_week=gd.get("gameWeek"), date_local=date_loc,
            start_utc=start_utc, start_local=start_loc, venue=rink.get("name"), venue_city=rink.get("city"), venue_id=rink.get("id"),
            home_team_id=h["teamId"], home_team=h["teamName"], away_team_id=a["teamId"], away_team=a["teamName"],
            home_goals=h["goals"], away_goals=a["goals"], finished_type=gd.get("finishedType"),
            decision={"ENDED_DURING_REGULAR_GAME_TIME": "REG", "ENDED_DURING_EXTENDED_GAME_TIME": "OT", "ENDED_DURING_WINNING_SHOT_COMPETITION": "SO"}.get(gd.get("finishedType"), ""),
            period_entries=len(per),
            period_categories="|".join(p.get("category", "") for p in per),
            period_scores="|".join(f"{p.get('homeTeamGoals')}-{p.get('awayTeamGoals')}" for p in per),
            game_time_s=gd.get("gameTime"), spectators=gd.get("spectators"), source_url=du))
        for r in gd.get("referees") or []:
            out["officials"].append(dict(base, official_id=r.get("officialID"), first_name=r.get("firstName"), last_name=r.get("lastName"),
                role_abbrv=r.get("roleAbbrv"), role_name=r.get("roleName"), source_url=du))
        for side, t, o in (("home", h, a), ("away", a, h)):
            periods = st.get(side + "Team") or []
            out["team_game_stats"].append(dict(base, team_id=t["teamId"], team=t["teamName"], home_away=side, opponent_id=o["teamId"],
                goals=t["goals"], goals_against=o["goals"],
                shots=ssum(p.get("shots") for p in periods),
                penalty_minutes=ssum(p.get("penaltyMinutes") for p in periods),
                faceoff_wins=ssum(p.get("faceOffWins") for p in periods),
                faceoff_wins_opp=ssum(p.get("faceOffWins") for p in (st.get(("away" if side == "home" else "home") + "Team") or [])),
                two_min_pen=ssum(p.get("twoMinutePenalties") for p in periods), five_min_pen=ssum(p.get("fiveMinutePenalties") for p in periods),
                ten_min_pen=ssum(p.get("tenMinutePenalties") for p in periods), twenty_min_pen=ssum(p.get("twentyMinutePenalties") for p in periods),
                powerplay_instances=t.get("powerplayInstances"), powerplay_goals=t.get("powerplayGoals"),
                shorthanded_instances=t.get("shortHandedInstances"), shorthanded_goals=t.get("shortHandedGoals"),
                blocked_shots=ssum(pp["period"].get("blockedShots") for p in periods for pp in p.get("periodPlayerStats") or []),
                expected_goals=t.get("expectedGoals"), timeout_game_s=t.get("timeOut"),
                distance_m=ssum(p.get("totalDistanceTravelled") for p in periods),
                shots_by_period="|".join(str(p.get("shots")) for p in periods), source_url=su))
            for e in t.get("goalEvents") or []:
                out["goal_events"].append(dict(base, team_id=t["teamId"], event_id=e.get("eventId"), period=e.get("period"),
                    game_time_s=e.get("gameTime"), log_time_utc=e.get("logTime"), scorer_id=e.get("scorerPlayerId"),
                    scorer=" ".join(filter(None, [(e.get("scorerPlayer") or {}).get("firstName"), (e.get("scorerPlayer") or {}).get("lastName")])),
                    assist_ids="|".join(map(str, e.get("assistantPlayerIds") or [])), goal_types="|".join(e.get("goalTypes") or []),
                    winning_goal=e.get("winningGoal"), home_score=e.get("homeTeamScore"), away_score=e.get("awayTeamScore"),
                    plus_jerseys=e.get("plusPlayerIds"), minus_jerseys=e.get("minusPlayerIds"), source_url=du))
            # lineup
            lineup = {p["id"]: p for p in det.get(side + "TeamPlayers") or []}
            stats = defaultdict(list); gstats = defaultdict(list)
            for p in periods:
                for pp in p.get("periodPlayerStats") or []: stats[pp["playerId"]].append(pp)
                for pp in p.get("goaliePeriodStats") or []: gstats[pp["playerId"]].append(pp)
            for pid in sorted(set(lineup) | set(stats) | set(gstats)):
                lp = lineup.get(pid, {}); rows = stats.get(pid) or gstats.get(pid) or []
                isg = pid in gstats
                P = lambda k: ssum(r["period"].get(k) for r in rows)
                R = lambda k: ssum(r.get(k) for r in rows)
                row = dict(base, team_id=t["teamId"], team=t["teamName"], home_away=side, player_id=pid,
                    first_name=lp.get("firstName"), last_name=lp.get("lastName"), jersey=lp.get("jersey") or (rows[0].get("jerseyId") if rows else None),
                    role=lp.get("role"), role_code=lp.get("roleCode"), captain=lp.get("captain"), alternate_captain=lp.get("alternateCaptain"),
                    squad_injured=lp.get("injured"), squad_suspended=lp.get("suspended"), squad_removed=lp.get("removed"),
                    in_squad_list=pid in lineup, has_stats=bool(rows), goalie_stats=isg,
                    goals=P("goals"), assists=P("assists"), points=P("points"), plus_minus=P("plusminus"), plus=P("plus"), minus=P("minus"),
                    shots=P("shots"), penalty_minutes=P("penaltyminutes"), toi_s=P("timeofice"), pp_goals=P("powerplayGoals"),
                    sh_goals=P("shortHandedGoals"), blocked_shots=P("blockedShots"), faceoffs_total=P("faceoffsTotal"), faceoffs_won=P("faceoffsWon"),
                    corsi_for=P("corsiFor"), corsi_against=P("corsiAgainst"), zone_starts_oz=P("fsZoneStartsOz"), zone_starts_dz=P("fsZoneStartsDz"),
                    pp_assists=P("powerplayAssists"), pk_assists=P("penaltykillAssists"), empty_net_goals=P("goalsToEmptyGoal"),
                    winning_goal=any(r["period"].get("winningGoal") for r in rows) if rows else "",
                    distance_m=R("distance"), passes=R("totalPasses"), passes_successful=R("successfulPasses"),
                    xg_player=R("expectedGoalsPlayer"), xg_team_on_ice=R("expectedGoalsTeam"),
                    saves=P("saves") if isg else "", goals_allowed=P("goalsAllowed") if isg else "", shots_against=P("shotsOnGoal") if isg else "",
                    xg_against=R("expectedGoalsAgainst") if isg else "", source_url=su)
                if isg and num(row["shots_against"]) and row["shots_against"] > 0:
                    row["save_pct_derived"] = round(row["saves"] / row["shots_against"], 4)
                out["player_game_stats"].append(row)
                if lp:
                    out["_roster"].append(dict(competition=COMP, season=lbl(s), season_param=s, team_id=t["teamId"], team=t["teamName"],
                        player_id=pid, first_name=lp.get("firstName"), last_name=lp.get("lastName"), role=lp.get("role"),
                        handedness=lp.get("handedness"), date_of_birth=lp.get("dateOfBirth"), height_cm=lp.get("height"), weight_kg=lp.get("weight"),
                        country_of_birth=lp.get("countryOfBirth"), place_of_birth=lp.get("placeOfBirth"), nationality=lp.get("nationality"),
                        _date=date_loc, source_url=du))
        for e in gd.get("winningShotCompetitionEvents") or []:
            out["shootout_events"].append(dict(base, **{k: v for k, v in e.items() if not DROP.search(k)}, source_url=du))
# rosters: one row per team-season-player, bio from latest game, plus games in lineup
agg = {}
for r in sorted(out.pop("_roster", []), key=lambda r: r["_date"]):
    k = (r["season_param"], r["team_id"], r["player_id"])
    first = agg[k]["first_game_date"] if k in agg else r["_date"]
    n = agg[k]["games_in_squad_list"] + 1 if k in agg else 1
    agg[k] = dict({x: y for x, y in r.items() if x != "_date"}, first_game_date=first, last_game_date=r["_date"], games_in_squad_list=n)
out["rosters"] = list(agg.values())
for url in sorted(rec):
    m = re.match(rf"{B}/standings/\?season=(\d+)$", url)
    if not m: continue
    s = int(m.group(1)); d = load(url)
    for grp, rows in d.items():
        if not isinstance(rows, list) or grp in ("valmistavat_ottelut",) or DROP.search(grp): continue  # skip preseason table
        for r in rows:
            if not isinstance(r, dict): continue
            out["standings"].append(dict(competition=COMP, season=lbl(s), season_param=s, table=grp,
                as_of="end of season (retrieved after completion)" if s < 2027 else "to date, retrieved " + RET[url],
                **{k: v for k, v in r.items() if not isinstance(v, (dict, list)) and not DROP.search(k)}, source_url=url))
os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
for name, rows in out.items():
    cols = []
    for r in rows:
        for k in r:
            if k not in cols and not DROP.search(k): cols.append(k)
    with open(os.path.join(ROOT, "data", name + ".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
    print(name, len(rows))
