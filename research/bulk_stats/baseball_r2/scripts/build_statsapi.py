"""statsapi.mlb.com raw schedules + game feeds -> tidy CSV tables. Offline. Rebuilds everything each run."""
import csv, gzip, json, os, sys, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, fetch
from dl_statsapi import COMPS, months, sched_url, feed_url
OUT = os.path.join(common.ROOT, "data")
BAT = ["gamesPlayed", "flyOuts", "groundOuts", "airOuts", "runs", "doubles", "triples", "homeRuns", "strikeOuts", "baseOnBalls", "intentionalWalks", "hits", "hitByPitch",
       "atBats", "caughtStealing", "stolenBases", "groundIntoDoublePlay", "groundIntoTriplePlay", "plateAppearances", "totalBases", "rbi", "leftOnBase", "sacBunts", "sacFlies",
       "catchersInterference", "pickoffs", "popOuts", "lineOuts", "summary", "note"]
PIT = ["flyOuts", "saveOpportunities", "gamesPlayed", "gamesStarted", "groundOuts", "airOuts", "runs", "doubles", "triples", "homeRuns", "strikeOuts", "baseOnBalls", "intentionalWalks", "hits", "hitByPitch",
       "atBats", "caughtStealing", "stolenBases", "numberOfPitches", "inningsPitched", "wins", "losses", "saves", "holds", "blownSaves", "earnedRuns", "battersFaced", "outs",
       "gamesPitched", "completeGames", "shutouts", "pitchesThrown", "balls", "strikes", "hitBatsmen", "balks", "wildPitches", "pickoffs", "rbi", "gamesFinished",
       "inheritedRunners", "inheritedRunnersScored", "catchersInterference", "sacBunts", "sacFlies", "passedBall", "popOuts", "lineOuts", "note", "summary"]
FLD = ["gamesStarted", "caughtStealing", "stolenBases", "assists", "putOuts", "errors", "chances", "passedBall", "pickoffs"]
unknown = collections.Counter()
CAP = None
errors = []
class T:
    def __init__(self, name, fields):
        self.path = os.path.join(OUT, name); self.f = open(self.path + ".tmp", "w", newline="", encoding="utf-8")
        self.w = csv.DictWriter(self.f, fieldnames=fields, extrasaction="ignore", restval=""); self.w.writeheader()
    def row(self, d):
        if CAP is not None: CAP.append((self.w, d))
        else: self.w.writerow(d)
    def close(self):
        self.f.close(); tmp = self.path + ".tmp"
        for old in (self.path, self.path + ".gz"):
            pass
        if os.path.getsize(tmp) > 3_000_000:
            common.gz_commit(tmp, self.path + ".gz")
            if os.path.exists(self.path): os.remove(self.path)
        else:
            os.replace(tmp, self.path)
            if os.path.exists(self.path + ".gz"): os.remove(self.path + ".gz")
def pid(o): return (o or {}).get("id", "")
def build_games():
    gm = T("games.csv", ["competition", "season", "game_pk", "game_type", "series", "game_date_local", "game_datetime_utc", "day_night", "status", "detailed_state",
        "double_header", "game_number", "away_team_id", "away_team", "home_team_id", "home_team", "away_score", "home_score", "away_hits", "away_errors", "away_lob",
        "home_hits", "home_errors", "home_lob", "scheduled_innings", "innings_played", "venue_id", "venue", "win_pitcher_id", "win_pitcher", "loss_pitcher_id",
        "loss_pitcher", "save_pitcher_id", "save_pitcher", "away_record_w", "away_record_l", "home_record_w", "home_record_l", "source_url"])
    ln = T("linescore_innings.csv", ["competition", "season", "game_pk", "inning", "away_runs", "away_hits", "away_errors", "away_lob", "home_runs", "home_hits", "home_errors", "home_lob", "source_url"])
    seen = set(); n = collections.Counter(); index = []
    for comp, (sport, leagues) in sorted(COMPS.items(), key=lambda kv: kv[0] == "MLB"):
        for a, b in months():
            u = sched_url(sport, leagues, a, b, comp)
            if not common.have(u): continue
            for dd in json.loads(common.read_raw(u)).get("dates", []):
                for g in dd["games"]:
                    if (g["gamePk"], g.get("gameDate"), g["status"]["detailedState"]) in seen: continue
                    seen.add((g["gamePk"], g.get("gameDate"), g["status"]["detailedState"]))
                    tm = g["teams"]; ls = g.get("linescore", {}); lt = ls.get("teams", {}); dec = g.get("decisions", {})
                    gm.row(dict(competition=comp, season=g.get("season"), game_pk=g["gamePk"], game_type=g.get("gameType"), series=g.get("seriesDescription"),
                        game_date_local=g.get("officialDate"), game_datetime_utc=g.get("gameDate"), day_night=g.get("dayNight"), status=g["status"]["abstractGameState"],
                        detailed_state=g["status"]["detailedState"], double_header=g.get("doubleHeader"), game_number=g.get("gameNumber"),
                        away_team_id=pid(tm["away"]["team"]), away_team=tm["away"]["team"].get("name"), home_team_id=pid(tm["home"]["team"]), home_team=tm["home"]["team"].get("name"),
                        away_score=tm["away"].get("score"), home_score=tm["home"].get("score"),
                        away_hits=lt.get("away", {}).get("hits"), away_errors=lt.get("away", {}).get("errors"), away_lob=lt.get("away", {}).get("leftOnBase"),
                        home_hits=lt.get("home", {}).get("hits"), home_errors=lt.get("home", {}).get("errors"), home_lob=lt.get("home", {}).get("leftOnBase"),
                        scheduled_innings=ls.get("scheduledInnings"), innings_played=len(ls.get("innings", [])) or None,
                        venue_id=pid(g.get("venue")), venue=(g.get("venue") or {}).get("name"),
                        win_pitcher_id=pid(dec.get("winner")), win_pitcher=(dec.get("winner") or {}).get("fullName"),
                        loss_pitcher_id=pid(dec.get("loser")), loss_pitcher=(dec.get("loser") or {}).get("fullName"),
                        save_pitcher_id=pid(dec.get("save")), save_pitcher=(dec.get("save") or {}).get("fullName"),
                        away_record_w=tm["away"].get("leagueRecord", {}).get("wins"), away_record_l=tm["away"].get("leagueRecord", {}).get("losses"),
                        home_record_w=tm["home"].get("leagueRecord", {}).get("wins"), home_record_l=tm["home"].get("leagueRecord", {}).get("losses"), source_url=u))
                    for inn in ls.get("innings", []):
                        ln.row(dict(competition=comp, season=g.get("season"), game_pk=g["gamePk"], inning=inn["num"],
                            away_runs=inn.get("away", {}).get("runs"), away_hits=inn.get("away", {}).get("hits"), away_errors=inn.get("away", {}).get("errors"), away_lob=inn.get("away", {}).get("leftOnBase"),
                            home_runs=inn.get("home", {}).get("runs"), home_hits=inn.get("home", {}).get("hits"), home_errors=inn.get("home", {}).get("errors"), home_lob=inn.get("home", {}).get("leftOnBase"), source_url=u))
                    if g["status"]["detailedState"] not in ("Postponed", "Cancelled"): index.append((comp, g.get("season"), g["gamePk"], g["status"]["abstractGameState"], g["status"]["detailedState"], g.get("gameType")))
                    n[(comp, g.get("season"), g["status"]["abstractGameState"])] += 1
    gm.close(); ln.close()
    return index, n
def build_feeds(index):
    gd = T("game_details.csv", ["competition", "season", "game_pk", "game_type", "date_local", "first_pitch_utc", "attendance", "duration_min", "day_night", "venue_id", "venue",
        "venue_city", "venue_state", "weather_condition", "temp_f", "wind", "official_scorer", "home_plate_ump", "first_base_ump", "second_base_ump", "third_base_ump",
        "left_field_ump", "right_field_ump", "game_info_text", "source_url"])
    of = T("officials.csv", ["competition", "season", "game_pk", "official_type", "official_id", "official", "source_url"])
    tg = T("team_game_stats.csv", ["competition", "season", "game_pk", "side", "team_id", "team", "group"] + sorted(set(BAT + PIT + FLD)) + ["source_url"])
    pb = T("player_game_batting.csv", ["competition", "season", "game_pk", "side", "team_id", "team", "player_id", "player", "batting_order", "position", "starter"] + BAT + ["source_url"])
    pp = T("player_game_pitching.csv", ["competition", "season", "game_pk", "side", "team_id", "team", "player_id", "player", "pitch_order", "starter"] + PIT + ["source_url"])
    pf = T("player_game_fielding.csv", ["competition", "season", "game_pk", "side", "team_id", "team", "player_id", "player", "position"] + FLD + ["source_url"])
    lu = T("lineups.csv", ["competition", "season", "game_pk", "side", "team_id", "team", "batting_order", "player_id", "player", "position", "all_positions", "bats_note", "source_url"])
    pe = T("players.csv", ["competition", "season", "game_pk", "player_id", "full_name", "birth_date", "birth_city", "birth_country", "height", "weight", "bat_side", "pitch_hand", "primary_position", "mlb_debut", "source_url"])
    pl = T("plays.csv", ["competition", "season", "game_pk", "at_bat_index", "inning", "half", "batter_id", "batter", "bat_side", "pitcher_id", "pitcher", "pitch_hand", "event", "event_type",
        "description", "rbi", "away_score", "home_score", "is_scoring_play", "has_out", "balls", "strikes", "outs", "start_time", "end_time", "pitch_count_in_pa", "source_url"])
    pi = T("pitches.csv", ["competition", "season", "game_pk", "at_bat_index", "play_event_index", "pitch_number", "inning", "half", "batter_id", "pitcher_id", "pitch_type_code", "pitch_type",
        "call_code", "call", "is_strike", "is_ball", "is_in_play", "balls_before", "strikes_before", "start_speed", "end_speed", "zone", "plate_time", "extension",
        "spin_rate", "spin_direction", "break_angle", "break_length", "break_vertical", "break_vertical_induced", "break_horizontal", "px", "pz", "pfx_x", "pfx_z", "sz_top", "sz_bottom",
        "x0", "y0", "z0", "vx0", "vy0", "vz0", "ax", "ay", "az", "launch_speed", "launch_angle", "total_distance", "trajectory", "hardness", "hit_location", "hit_coord_x", "hit_coord_y", "source_url"])
    cnt = collections.Counter()
    global CAP
    for comp, season, pk, st, det, gt in index:
        u = feed_url(pk)
        if not common.have(u): continue
        CAP = []
        try:
            _one(comp, season, pk, u, gd, of, tg, pb, pp, pf, lu, pe, pl, pi, cnt)
            for w_, d_ in CAP: w_.writerow(d_)
        except Exception as e:
            errors.append((comp, season, pk, repr(e)[:150]))
        CAP = None
    for t in (gd, of, tg, pb, pp, pf, lu, pe, pl, pi): t.close()
    return cnt
def _one(comp, season, pk, u, gd, of, tg, pb, pp, pf, lu, pe, pl, pi, cnt):
    if True:
        d = json.loads(common.read_raw(u)); g = d["gameData"]; l = d["liveData"]; bx = l["boxscore"]
        cnt[(comp, season)] += 1
        ven = g.get("venue", {}); loc = ven.get("location", {}); w = g.get("weather", {}); gi = g.get("gameInfo", {}); dtm = g.get("datetime", {})
        offs = {o.get("officialType"): (o.get("official") or {}).get("fullName") for o in bx.get("officials", [])}
        gd.row(dict(competition=comp, season=season, game_pk=pk, game_type=g["game"].get("type"), date_local=dtm.get("officialDate"), first_pitch_utc=gi.get("firstPitch"),
            attendance=gi.get("attendance"), duration_min=gi.get("gameDurationMinutes"), day_night=dtm.get("dayNight"), venue_id=ven.get("id"), venue=ven.get("name"),
            venue_city=loc.get("city"), venue_state=loc.get("stateAbbrev") or loc.get("state"), weather_condition=w.get("condition"), temp_f=w.get("temp"), wind=w.get("wind"),
            official_scorer=(g.get("officialScorer") or {}).get("fullName"), home_plate_ump=offs.get("Home Plate"), first_base_ump=offs.get("First Base"),
            second_base_ump=offs.get("Second Base"), third_base_ump=offs.get("Third Base"), left_field_ump=offs.get("Left Field"), right_field_ump=offs.get("Right Field"),
            game_info_text="; ".join(f"{x.get('label')}: {x.get('value')}" for x in bx.get("info", []) if x.get("label") in ("Weather", "Wind", "First pitch", "T", "Att", "Venue")), source_url=u))
        for o in bx.get("officials", []): of.row(dict(competition=comp, season=season, game_pk=pk, official_type=o.get("officialType"), official_id=pid(o.get("official")), official=(o.get("official") or {}).get("fullName"), source_url=u))
        for side in ("away", "home"):
            t = bx["teams"][side]; tid = pid(t["team"]); tn = t["team"].get("name")
            for grp, s in t["teamStats"].items(): 
                tg.row(dict(competition=comp, season=season, game_pk=pk, side=side, team_id=tid, team=tn, group=grp, source_url=u, **{k: v for k, v in s.items() if isinstance(v, (int, float, str))}))
            order = {str(p): i + 1 for i, p in enumerate(t.get("battingOrder", []))}
            for i, p in enumerate(t.get("pitchers", [])): pass
            pit_order = {p: i + 1 for i, p in enumerate(t.get("pitchers", []))}
            for key, p in t["players"].items():
                person = p["person"]; pidn = person["id"]; st_ = p.get("stats", {}); bo = p.get("battingOrder")
                pos = (p.get("position") or {}).get("abbreviation")
                if bo:
                    lu.row(dict(competition=comp, season=season, game_pk=pk, side=side, team_id=tid, team=tn, batting_order=bo, player_id=pidn, player=person.get("fullName"), position=pos,
                        all_positions=",".join(x.get("abbreviation", "") for x in p.get("allPositions", [])), source_url=u))
                b = st_.get("batting") or {}
                if b:
                    pb.row(dict(competition=comp, season=season, game_pk=pk, side=side, team_id=tid, team=tn, player_id=pidn, player=person.get("fullName"), batting_order=bo, position=pos,
                        starter=bool(bo) and str(bo).endswith("00"), source_url=u, **{k: v for k, v in b.items() if not isinstance(v, (dict, list))}))
                    for k in b:
                        if k not in BAT: unknown[("bat", k)] += 1
                pt = st_.get("pitching") or {}
                if pt:
                    pp.row(dict(competition=comp, season=season, game_pk=pk, side=side, team_id=tid, team=tn, player_id=pidn, player=person.get("fullName"), pitch_order=pit_order.get(pidn),
                        starter=pit_order.get(pidn) == 1, source_url=u, **{k: v for k, v in pt.items() if not isinstance(v, (dict, list))}))
                    for k in pt:
                        if k not in PIT: unknown[("pit", k)] += 1
                fl = st_.get("fielding") or {}
                if fl and (bo or pt):
                    pf.row(dict(competition=comp, season=season, game_pk=pk, side=side, team_id=tid, team=tn, player_id=pidn, player=person.get("fullName"), position=pos, source_url=u,
                        **{k: v for k, v in fl.items() if not isinstance(v, (dict, list))}))
        for key, p in g.get("players", {}).items():
            pe.row(dict(competition=comp, season=season, game_pk=pk, player_id=p.get("id"), full_name=p.get("fullName"), birth_date=p.get("birthDate"), birth_city=p.get("birthCity"),
                birth_country=p.get("birthCountry"), height=p.get("height"), weight=p.get("weight"), bat_side=(p.get("batSide") or {}).get("code"), pitch_hand=(p.get("pitchHand") or {}).get("code"),
                primary_position=(p.get("primaryPosition") or {}).get("abbreviation"), mlb_debut=p.get("mlbDebutDate"), source_url=u))
        for play in l["plays"]["allPlays"]:
            r = play.get("result", {}); a = play.get("about", {}); m = play.get("matchup", {}); c = play.get("count", {})
            ev = play.get("playEvents", [])
            pl.row(dict(competition=comp, season=season, game_pk=pk, at_bat_index=a.get("atBatIndex"), inning=a.get("inning"), half=a.get("halfInning"), batter_id=pid(m.get("batter")),
                batter=(m.get("batter") or {}).get("fullName"), bat_side=(m.get("batSide") or {}).get("code"), pitcher_id=pid(m.get("pitcher")), pitcher=(m.get("pitcher") or {}).get("fullName"),
                pitch_hand=(m.get("pitchHand") or {}).get("code"), event=r.get("event"), event_type=r.get("eventType"), description=r.get("description"), rbi=r.get("rbi"),
                away_score=r.get("awayScore"), home_score=r.get("homeScore"), is_scoring_play=a.get("isScoringPlay"), has_out=a.get("hasOut"), balls=c.get("balls"), strikes=c.get("strikes"),
                outs=c.get("outs"), start_time=a.get("startTime"), end_time=a.get("endTime"), pitch_count_in_pa=sum(1 for e in ev if e.get("isPitch")), source_url=u))
            for i, e in enumerate(ev):
                if not e.get("isPitch"): continue
                dd = e.get("details", {}); pd = e.get("pitchData", {}) or {}; co = pd.get("coordinates", {}) or {}; br = pd.get("breaks", {}) or {}; hd = e.get("hitData", {}) or {}; hc = hd.get("coordinates", {}) or {}
                cc = e.get("count", {})
                pi.row(dict(competition=comp, season=season, game_pk=pk, at_bat_index=a.get("atBatIndex"), play_event_index=e.get("index", i), pitch_number=e.get("pitchNumber"),
                    inning=a.get("inning"), half=a.get("halfInning"), batter_id=pid(m.get("batter")), pitcher_id=pid(m.get("pitcher")),
                    pitch_type_code=(dd.get("type") or {}).get("code"), pitch_type=(dd.get("type") or {}).get("description"), call_code=dd.get("code"), call=(dd.get("call") or {}).get("description"),
                    is_strike=dd.get("isStrike"), is_ball=dd.get("isBall"), is_in_play=dd.get("isInPlay"), balls_before=cc.get("balls"), strikes_before=cc.get("strikes"),
                    start_speed=pd.get("startSpeed"), end_speed=pd.get("endSpeed"), zone=pd.get("zone"), plate_time=pd.get("plateTime"), extension=pd.get("extension"),
                    spin_rate=br.get("spinRate"), spin_direction=br.get("spinDirection"), break_angle=br.get("breakAngle"), break_length=br.get("breakLength"), break_vertical=br.get("breakVertical"),
                    break_vertical_induced=br.get("breakVerticalInduced"), break_horizontal=br.get("breakHorizontal"), px=co.get("pX"), pz=co.get("pZ"), pfx_x=co.get("pfxX"), pfx_z=co.get("pfxZ"),
                    sz_top=pd.get("strikeZoneTop"), sz_bottom=pd.get("strikeZoneBottom"), x0=co.get("x0"), y0=co.get("y0"), z0=co.get("z0"), vx0=co.get("vX0"), vy0=co.get("vY0"), vz0=co.get("vZ0"),
                    ax=co.get("aX"), ay=co.get("aY"), az=co.get("aZ"), launch_speed=hd.get("launchSpeed"), launch_angle=hd.get("launchAngle"), total_distance=hd.get("totalDistance"),
                    trajectory=hd.get("trajectory"), hardness=hd.get("hardness"), hit_location=hd.get("location"), hit_coord_x=hc.get("coordX"), hit_coord_y=hc.get("coordY"), source_url=u))
def main():
    os.makedirs(OUT, exist_ok=True)
    index, n = build_games()
    cnt = build_feeds(index)
    with open(os.path.join(OUT, "_build_counts.json"), "w") as f:
        json.dump({"schedule": {f"{k[0]}|{k[1]}|{k[2]}": v for k, v in n.items()}, "feeds": {f"{k[0]}|{k[1]}": v for k, v in cnt.items()}, "unknown_fields": {f"{k[0]}:{k[1]}": v for k, v in unknown.items()}}, f, indent=1)
    with open(os.path.join(OUT, "build_errors.csv.tmp"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["competition", "season", "game_pk", "error"]); w.writerows(errors)
    os.replace(os.path.join(OUT, "build_errors.csv.tmp"), os.path.join(OUT, "build_errors.csv"))
    print("unknown stat fields:", dict(unknown), "feed errors:", len(errors))
if __name__ == "__main__": main()
