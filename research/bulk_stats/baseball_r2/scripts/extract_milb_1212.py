"""Offline extractor: raw/milb_1212 (statsapi.mlb.com schedules + compact game feeds for sportIds 12,13,14,16,21,22,23,51,586,509,510,6005...)
-> data/milb_*.csv.gz (split into <30 MB parts).  Rerunnable; rebuilds all.  Usage: extract_milb_1212.py [--pitches]
Tables: milb_games, milb_linescore_innings, milb_game_details, milb_officials, milb_team_game_stats, milb_player_game_batting,
milb_player_game_pitching, milb_player_game_fielding, milb_lineups, milb_players, milb_plays (+ milb_pitches with --pitches)."""
import csv, gzip, json, os, re, sys, collections
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
os.chdir(B)
CUT = "2026-12-09"
PITCHES = "--pitches" in sys.argv
sys.path.insert(0, "scripts")
BAT = ["gamesPlayed", "flyOuts", "groundOuts", "airOuts", "runs", "doubles", "triples", "homeRuns", "strikeOuts", "baseOnBalls", "intentionalWalks", "hits", "hitByPitch",
       "atBats", "caughtStealing", "stolenBases", "groundIntoDoublePlay", "groundIntoTriplePlay", "plateAppearances", "totalBases", "rbi", "leftOnBase", "sacBunts", "sacFlies",
       "catchersInterference", "pickoffs", "popOuts", "lineOuts", "summary", "note"]
PIT = ["flyOuts", "saveOpportunities", "gamesPlayed", "gamesStarted", "groundOuts", "airOuts", "runs", "doubles", "triples", "homeRuns", "strikeOuts", "baseOnBalls", "intentionalWalks", "hits", "hitByPitch",
       "atBats", "caughtStealing", "stolenBases", "numberOfPitches", "inningsPitched", "wins", "losses", "saves", "holds", "blownSaves", "earnedRuns", "battersFaced", "outs",
       "gamesPitched", "completeGames", "shutouts", "pitchesThrown", "balls", "strikes", "hitBatsmen", "balks", "wildPitches", "pickoffs", "rbi", "gamesFinished",
       "inheritedRunners", "inheritedRunnersScored", "catchersInterference", "sacBunts", "sacFlies", "passedBall", "popOuts", "lineOuts", "note", "summary"]
FLD = ["gamesStarted", "caughtStealing", "stolenBases", "assists", "putOuts", "errors", "chances", "passedBall", "pickoffs"]
PROV = ["source_url", "retrieved_at", "source_type"]
LIM = 30_000_000
os.makedirs("data", exist_ok=True)
class RW:
    def __init__(self, name, fields):
        self.name, self.fields, self.part, self.n = name, fields, 0, 0; self.fh = None; self._open()
    def _open(self):
        if self.fh: self.gz.close(); self.fh.close()
        self.part += 1
        self.tmp = f"data/{self.name}_part{self.part:02d}.csv.gz.tmp"
        self.fh = open(self.tmp, "wb"); self.gz = gzip.GzipFile(fileobj=self.fh, mode="wb")
        self.tw = __import__("io").TextIOWrapper(self.gz, encoding="utf-8", newline="")
        self.w = csv.DictWriter(self.tw, fieldnames=self.fields, extrasaction="ignore", restval=""); self.w.writeheader()
    def row(self, d):
        self.w.writerow(d); self.n += 1
        if self.n % 5000 == 0:
            self.tw.flush(); self.gz.flush()
            if self.fh.tell() > LIM: self._open()
    def close(self):
        self.tw.flush(); self.tw.detach(); self.gz.close(); self.fh.close(); self.fh = None
        for p in range(1, self.part + 1):
            os.replace(f"data/{self.name}_part{p:02d}.csv.gz.tmp", f"data/{self.name}_part{p:02d}.csv.gz")
        for old in os.listdir("data"):
            m = re.fullmatch(re.escape(self.name) + r"_part(\d+)\.csv\.gz", old)
            if m and int(m.group(1)) > self.part: os.remove("data/" + old)
def pid(o): return (o or {}).get("id", "")
rec = {}
for r in csv.DictReader(open("raw/milb_1212/RECEIPTS.csv", newline="", encoding="utf-8")):
    if r["http_status"] == "200" and r["raw_path"]: rec[r["url"]] = r
def rd(p): return json.loads(gzip.open(p).read())
games = RW("milb_games", ["sport_id", "league_id", "league", "season", "game_pk", "game_type", "series", "game_date_local", "game_datetime_utc", "day_night", "status", "detailed_state",
    "double_header", "game_number", "away_team_id", "away_team", "home_team_id", "home_team", "away_score", "home_score", "away_hits", "away_errors", "away_lob",
    "home_hits", "home_errors", "home_lob", "scheduled_innings", "innings_played", "venue_id", "venue", "win_pitcher_id", "win_pitcher", "loss_pitcher_id", "loss_pitcher",
    "save_pitcher_id", "save_pitcher", "away_record_w", "away_record_l", "home_record_w", "home_record_l"] + PROV)
ln = RW("milb_linescore_innings", ["sport_id", "season", "game_pk", "inning", "away_runs", "away_hits", "away_errors", "away_lob", "home_runs", "home_hits", "home_errors", "home_lob"] + PROV)
gd = RW("milb_game_details", ["sport_id", "league_id", "league", "season", "game_pk", "game_type", "date_local", "first_pitch_utc", "attendance", "duration_min", "day_night", "venue_id", "venue",
    "venue_city", "venue_state", "weather_condition", "temp_f", "wind", "home_plate_ump", "first_base_ump", "second_base_ump", "third_base_ump", "left_field_ump", "right_field_ump"] + PROV)
of = RW("milb_officials", ["sport_id", "season", "game_pk", "official_type", "official_id", "official"] + PROV)
tg = RW("milb_team_game_stats", ["sport_id", "season", "game_pk", "side", "team_id", "team", "group"] + sorted(set(BAT + PIT + FLD)) + PROV)
pb = RW("milb_player_game_batting", ["sport_id", "league_id", "season", "game_pk", "date_local", "side", "team_id", "team", "player_id", "player", "batting_order", "position", "starter"] + BAT + PROV)
pp = RW("milb_player_game_pitching", ["sport_id", "league_id", "season", "game_pk", "date_local", "side", "team_id", "team", "player_id", "player", "pitch_order", "starter"] + PIT + PROV)
pf = RW("milb_player_game_fielding", ["sport_id", "league_id", "season", "game_pk", "date_local", "side", "team_id", "team", "player_id", "player", "position"] + FLD + PROV)
lu = RW("milb_lineups", ["sport_id", "season", "game_pk", "side", "team_id", "team", "batting_order", "player_id", "player", "position", "all_positions"] + PROV)
pe = RW("milb_players", ["player_id", "full_name", "birth_date", "birth_city", "birth_country", "height", "weight", "bat_side", "pitch_hand", "primary_position", "mlb_debut", "first_seen_game_pk", "first_seen_season"] + PROV)
pl = RW("milb_plays", ["sport_id", "season", "game_pk", "at_bat_index", "inning", "half", "batter_id", "batter", "bat_side", "pitcher_id", "pitcher", "pitch_hand", "event", "event_type",
    "description", "rbi", "away_score", "home_score", "is_scoring_play", "has_out", "balls", "strikes", "outs", "start_time", "end_time", "pitch_count_in_pa"] + PROV)
pi = RW("milb_pitches", ["sport_id", "season", "game_pk", "at_bat_index", "play_event_index", "pitch_number", "inning", "half", "batter_id", "pitcher_id", "pitch_type_code", "pitch_type",
    "call_code", "call", "is_strike", "is_ball", "is_in_play", "balls_before", "strikes_before", "start_speed", "end_speed", "zone", "plate_time", "extension", "spin_rate", "spin_direction",
    "break_angle", "break_length", "break_vertical", "break_vertical_induced", "break_horizontal", "px", "pz", "pfx_x", "pfx_z", "sz_top", "sz_bottom", "launch_speed", "launch_angle",
    "total_distance", "trajectory", "hardness", "hit_location"] + PROV) if PITCHES else None
# ---- schedules
seen, index, league_of, sport_of = set(), {}, {}, {}
SK = re.compile(r"sportId=(\d+)&startDate=(\d{4}-\d\d-\d\d)")
for u, r in sorted(rec.items()):
    m = SK.search(u)
    if "/schedule?" not in u or not m: continue
    sid = int(m.group(1)); d = rd(r["raw_path"])
    for dd in d.get("dates", []):
        for g in dd["games"]:
            if (g.get("officialDate") or "9999") > CUT: continue
            key = (g["gamePk"], g.get("gameDate"), g["status"]["detailedState"])
            if key in seen: continue
            seen.add(key)
            tm = g["teams"]; ls = g.get("linescore", {}); lt = ls.get("teams", {}); dec = g.get("decisions", {})
            lg = (tm["home"]["team"].get("league") or {}); lid, lname = lg.get("id", ""), lg.get("name", "")
            league_of[g["gamePk"]] = (lid, lname); sport_of[g["gamePk"]] = sid
            games.row(dict(sport_id=sid, league_id=lid, league=lname, season=g.get("season"), game_pk=g["gamePk"], game_type=g.get("gameType"), series=g.get("seriesDescription"),
                game_date_local=g.get("officialDate"), game_datetime_utc=g.get("gameDate"), day_night=g.get("dayNight"), status=g["status"]["abstractGameState"],
                detailed_state=g["status"]["detailedState"], double_header=g.get("doubleHeader"), game_number=g.get("gameNumber"),
                away_team_id=pid(tm["away"]["team"]), away_team=tm["away"]["team"].get("name"), home_team_id=pid(tm["home"]["team"]), home_team=tm["home"]["team"].get("name"),
                away_score=tm["away"].get("score"), home_score=tm["home"].get("score"),
                away_hits=lt.get("away", {}).get("hits"), away_errors=lt.get("away", {}).get("errors"), away_lob=lt.get("away", {}).get("leftOnBase"),
                home_hits=lt.get("home", {}).get("hits"), home_errors=lt.get("home", {}).get("errors"), home_lob=lt.get("home", {}).get("leftOnBase"),
                scheduled_innings=ls.get("scheduledInnings"), innings_played=len(ls.get("innings", [])) or None, venue_id=pid(g.get("venue")), venue=(g.get("venue") or {}).get("name"),
                win_pitcher_id=pid(dec.get("winner")), win_pitcher=(dec.get("winner") or {}).get("fullName"), loss_pitcher_id=pid(dec.get("loser")), loss_pitcher=(dec.get("loser") or {}).get("fullName"),
                save_pitcher_id=pid(dec.get("save")), save_pitcher=(dec.get("save") or {}).get("fullName"),
                away_record_w=tm["away"].get("leagueRecord", {}).get("wins"), away_record_l=tm["away"].get("leagueRecord", {}).get("losses"),
                home_record_w=tm["home"].get("leagueRecord", {}).get("wins"), home_record_l=tm["home"].get("leagueRecord", {}).get("losses"),
                source_url=u, retrieved_at=r["retrieved_at"], source_type="original"))
            for inn in ls.get("innings", []):
                ln.row(dict(sport_id=sid, season=g.get("season"), game_pk=g["gamePk"], inning=inn["num"],
                    away_runs=inn.get("away", {}).get("runs"), away_hits=inn.get("away", {}).get("hits"), away_errors=inn.get("away", {}).get("errors"), away_lob=inn.get("away", {}).get("leftOnBase"),
                    home_runs=inn.get("home", {}).get("runs"), home_hits=inn.get("home", {}).get("hits"), home_errors=inn.get("home", {}).get("errors"), home_lob=inn.get("home", {}).get("leftOnBase"),
                    source_url=u, retrieved_at=r["retrieved_at"], source_type="original"))
# ---- feeds
FK = re.compile(r"/game/(\d+)/feed/live")
players_seen, nfeed, errors = set(), 0, []
for u, r in sorted(rec.items()):
    m = FK.search(u)
    if not m: continue
    pk = int(m.group(1))
    try:
        d = rd(r["raw_path"]); g = d["gameData"]; l = d["liveData"]; bx = l["boxscore"]
        dtm = g.get("datetime", {})
        if (dtm.get("officialDate") or "9999") > CUT: continue
        season = g["game"].get("season"); sid = sport_of.get(pk) or (g["teams"]["home"].get("sport") or {}).get("id", "")
        lid, lname = league_of.get(pk) or ((g["teams"]["home"].get("league") or {}).get("id", ""), (g["teams"]["home"].get("league") or {}).get("name", ""))
        P = dict(source_url=u, retrieved_at=r["retrieved_at"], source_type="original")
        ven = g.get("venue", {}); loc = ven.get("location", {}); w = g.get("weather", {}); gi = g.get("gameInfo", {})
        offs = {o.get("officialType"): (o.get("official") or {}).get("fullName") for o in bx.get("officials", [])}
        gd.row(dict(sport_id=sid, league_id=lid, league=lname, season=season, game_pk=pk, game_type=g["game"].get("type"), date_local=dtm.get("officialDate"), first_pitch_utc=gi.get("firstPitch"),
            attendance=gi.get("attendance"), duration_min=gi.get("gameDurationMinutes"), day_night=dtm.get("dayNight"), venue_id=ven.get("id"), venue=ven.get("name"),
            venue_city=loc.get("city"), venue_state=loc.get("stateAbbrev") or loc.get("state"), weather_condition=w.get("condition"), temp_f=w.get("temp"), wind=w.get("wind"),
            home_plate_ump=offs.get("Home Plate"), first_base_ump=offs.get("First Base"), second_base_ump=offs.get("Second Base"), third_base_ump=offs.get("Third Base"),
            left_field_ump=offs.get("Left Field"), right_field_ump=offs.get("Right Field"), **P))
        for o in bx.get("officials", []): of.row(dict(sport_id=sid, season=season, game_pk=pk, official_type=o.get("officialType"), official_id=pid(o.get("official")), official=(o.get("official") or {}).get("fullName"), **P))
        for side in ("away", "home"):
            t = bx["teams"][side]; tid = pid(t["team"]); tn = t["team"].get("name")
            for grp, s in t["teamStats"].items():
                tg.row(dict(sport_id=sid, season=season, game_pk=pk, side=side, team_id=tid, team=tn, group=grp, **P, **{k: v for k, v in s.items() if isinstance(v, (int, float, str))}))
            pit_order = {p: i + 1 for i, p in enumerate(t.get("pitchers", []))}
            for key, p in t["players"].items():
                person = p["person"]; pidn = person["id"]; st_ = p.get("stats", {}); bo = p.get("battingOrder"); pos = (p.get("position") or {}).get("abbreviation")
                if bo:
                    lu.row(dict(sport_id=sid, season=season, game_pk=pk, side=side, team_id=tid, team=tn, batting_order=bo, player_id=pidn, player=person.get("fullName"), position=pos,
                        all_positions=",".join(x.get("abbreviation", "") for x in p.get("allPositions", [])), **P))
                b = st_.get("batting") or {}
                if b: pb.row(dict(sport_id=sid, league_id=lid, season=season, game_pk=pk, date_local=dtm.get("officialDate"), side=side, team_id=tid, team=tn, player_id=pidn, player=person.get("fullName"),
                    batting_order=bo, position=pos, starter=bool(bo) and str(bo).endswith("00"), **P, **{k: v for k, v in b.items() if not isinstance(v, (dict, list))}))
                pt = st_.get("pitching") or {}
                if pt: pp.row(dict(sport_id=sid, league_id=lid, season=season, game_pk=pk, date_local=dtm.get("officialDate"), side=side, team_id=tid, team=tn, player_id=pidn, player=person.get("fullName"),
                    pitch_order=pit_order.get(pidn), starter=pit_order.get(pidn) == 1, **P, **{k: v for k, v in pt.items() if not isinstance(v, (dict, list))}))
                fl = st_.get("fielding") or {}
                if fl and (bo or pt): pf.row(dict(sport_id=sid, league_id=lid, season=season, game_pk=pk, date_local=dtm.get("officialDate"), side=side, team_id=tid, team=tn, player_id=pidn,
                    player=person.get("fullName"), position=pos, **P, **{k: v for k, v in fl.items() if not isinstance(v, (dict, list))}))
        for key, p in g.get("players", {}).items():
            if p.get("id") in players_seen: continue
            players_seen.add(p.get("id"))
            pe.row(dict(player_id=p.get("id"), full_name=p.get("fullName"), birth_date=p.get("birthDate"), birth_city=p.get("birthCity"), birth_country=p.get("birthCountry"),
                height=p.get("height"), weight=p.get("weight"), bat_side=(p.get("batSide") or {}).get("code"), pitch_hand=(p.get("pitchHand") or {}).get("code"),
                primary_position=(p.get("primaryPosition") or {}).get("abbreviation"), mlb_debut=p.get("mlbDebutDate"), first_seen_game_pk=pk, first_seen_season=season, **P))
        for play in l["plays"]["allPlays"]:
            rr = play.get("result", {}); a = play.get("about", {}); mm = play.get("matchup", {}); c = play.get("count", {}); ev = play.get("playEvents", [])
            pl.row(dict(sport_id=sid, season=season, game_pk=pk, at_bat_index=a.get("atBatIndex"), inning=a.get("inning"), half=a.get("halfInning"), batter_id=pid(mm.get("batter")),
                batter=(mm.get("batter") or {}).get("fullName"), bat_side=(mm.get("batSide") or {}).get("code"), pitcher_id=pid(mm.get("pitcher")), pitcher=(mm.get("pitcher") or {}).get("fullName"),
                pitch_hand=(mm.get("pitchHand") or {}).get("code"), event=rr.get("event"), event_type=rr.get("eventType"), description=rr.get("description"), rbi=rr.get("rbi"),
                away_score=rr.get("awayScore"), home_score=rr.get("homeScore"), is_scoring_play=a.get("isScoringPlay"), has_out=a.get("hasOut"), balls=c.get("balls"), strikes=c.get("strikes"),
                outs=c.get("outs"), start_time=a.get("startTime"), end_time=a.get("endTime"), pitch_count_in_pa=sum(1 for e in ev if e.get("isPitch")), **P))
            if pi:
                for i, e in enumerate(ev):
                    if not e.get("isPitch"): continue
                    dd = e.get("details", {}); pd = e.get("pitchData", {}) or {}; co = pd.get("coordinates", {}) or {}; br = pd.get("breaks", {}) or {}; hd = e.get("hitData", {}) or {}; cc = e.get("count", {})
                    pi.row(dict(sport_id=sid, season=season, game_pk=pk, at_bat_index=a.get("atBatIndex"), play_event_index=e.get("index", i), pitch_number=e.get("pitchNumber"), inning=a.get("inning"), half=a.get("halfInning"),
                        batter_id=pid(mm.get("batter")), pitcher_id=pid(mm.get("pitcher")), pitch_type_code=(dd.get("type") or {}).get("code"), pitch_type=(dd.get("type") or {}).get("description"),
                        call_code=dd.get("code"), call=(dd.get("call") or {}).get("description"), is_strike=dd.get("isStrike"), is_ball=dd.get("isBall"), is_in_play=dd.get("isInPlay"),
                        balls_before=cc.get("balls"), strikes_before=cc.get("strikes"), start_speed=pd.get("startSpeed"), end_speed=pd.get("endSpeed"), zone=pd.get("zone"), plate_time=pd.get("plateTime"),
                        extension=pd.get("extension"), spin_rate=br.get("spinRate"), spin_direction=br.get("spinDirection"), break_angle=br.get("breakAngle"), break_length=br.get("breakLength"),
                        break_vertical=br.get("breakVertical"), break_vertical_induced=br.get("breakVerticalInduced"), break_horizontal=br.get("breakHorizontal"), px=co.get("pX"), pz=co.get("pZ"),
                        pfx_x=co.get("pfxX"), pfx_z=co.get("pfxZ"), sz_top=pd.get("strikeZoneTop"), sz_bottom=pd.get("strikeZoneBottom"), launch_speed=hd.get("launchSpeed"), launch_angle=hd.get("launchAngle"),
                        total_distance=hd.get("totalDistance"), trajectory=hd.get("trajectory"), hardness=hd.get("hardness"), hit_location=hd.get("location"), **P))
        nfeed += 1
    except Exception as e:
        errors.append((pk, repr(e)[:150]))
for t in (games, ln, gd, of, tg, pb, pp, pf, lu, pe, pl, pi):
    if t: t.close(); print(t.name, t.n, "rows", t.part, "parts")
print("feeds parsed", nfeed, "errors", len(errors), errors[:3])
with open("data/milb_build_errors.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["game_pk", "error"]); w.writerows(errors)
