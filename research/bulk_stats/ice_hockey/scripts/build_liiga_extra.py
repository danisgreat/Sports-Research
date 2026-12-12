"""Extra Liiga tables (12 Dec 2026): fields present in the raw liiga.fi JSON (RECEIPTS.csv, status 200) that build_liiga.py does not table. No network, no derived values:
every value is copied as the source states it (booleans as TRUE/FALSE, lists joined with '|', keys snake_cased from the source key).
Tables written to data/ (existing tables are not touched):
  penalty_events         one row per penaltyEvents[] entry of /games/<season>/<id> (period, clock, begin/end second, fault name/type, minutes, player, sufferer, info code)
  goalkeeper_events      goalKeeperChanges[] (event_type=change: previous/next goalie, time) and goalKeeperEvents[] (event_type=empty_net: begin/end time, player id 0 = net empty)
  goal_event_extra       per goal event: goals so far in season for the scorer, assists so far in season for each assistant (as stated at the moment of the goal)
  game_extra             per game: current period, last-update flag fields, playoff pair / phase / required wins, team rank, per-team start stamp, venue address and coordinates, end stamp
  game_periods           per period: category, start and end second, goals home / away
  game_awards            the game's awards[] list (award name, category, points, issuer, player, team)
  lineup_extra           per player in the squad list: line number, rookie flag (fields of homeTeamPlayers[] / awayTeamPlayers[] not in player_game_stats)
  team_period_stats      per team and period (homeTeam[] / awayTeam[] of /games/stats): goals, shots, PP / SH instance letters, penalties by length, faceoff wins, distance
  player_period_stats    per player and period (periodPlayerStats[] and goaliePeriodStats[]): every period.* counter plus distance, passes, pressure passes, and the source's expected-goal fields
  player_game_tracking   homeTeamGamePlayerStats[] / awayTeamGamePlayerStats[]: topSpeed, hardestShot
  puck_control_periods   puckStats[]: control durations and distance per period
Skipped by name: buyTicketsUrl (ticket link), logos / picture / video URLs, sponsors, extra_description / extra_strengths / extra_rookie_picture (marketing text).
Run: python3 -I scripts/build_liiga_extra.py   (cd ice_hockey first)"""
import csv, gzip, json, os, re, sys
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMP, HEL, CUTOFF = "Liiga", ZoneInfo("Europe/Helsinki"), "2026-12-09"
BANNED = re.compile(r"odds|spread|moneyline|betting|wager|fantasy|prediction|ticket|price|salary|market_value|favou?rite", re.I)
PART_LIMIT = 38_000_000


def lbl(s):
    return f"{int(s) - 1}-{str(s)[2:]}"


def date_local(iso):
    d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return d.astimezone(HEL).date().isoformat()


def snake(k):
    return re.sub(r"[^a-z0-9]+", "_", re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", k).lower()).strip("_")


def val(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, list):
        return "|".join(str(x) for x in v)
    if isinstance(v, dict):
        return json.dumps(v, sort_keys=True)
    return v


rec, RET = {}, {}
with open(os.path.join(ROOT, "RECEIPTS.csv")) as f:
    for r in csv.DictReader(f):
        if r["http_status"] == "200":
            rec[r["url"]] = r["raw_path"]
            RET[r["url"]] = r["retrieved_at"]


def load(u):
    return json.load(gzip.open(os.path.join(ROOT, rec[u])))


class Out:
    """Streams one table to gzip parts below PART_LIMIT; plain CSV when small."""
    def __init__(self, name, header):
        bad = [h for h in header if BANNED.search(h)]
        assert not bad, bad
        self.name, self.header, self.n = name, header, 0
        self.parts = []
        self._open()

    def _open(self):
        p = os.path.join(ROOT, "data", f".{self.name}.tmp{len(self.parts) + 1:02d}.gz")
        self.raw = open(p, "wb"); self.gz = gzip.GzipFile(fileobj=self.raw, mode="wb", compresslevel=6)
        import io
        self.txt = io.TextIOWrapper(self.gz, encoding="utf-8", newline=""); self.w = csv.writer(self.txt); self.w.writerow(self.header)
        self.parts.append(p)

    def _close(self):
        self.txt.flush(); self.txt.detach(); self.gz.close(); self.raw.close()

    def write(self, row):
        self.w.writerow(row); self.n += 1
        if self.n % 5000 == 0:
            self.txt.flush()
            if self.raw.tell() > PART_LIMIT:
                self._close(); self._open()

    def close(self):
        self._close()
        d = os.path.join(ROOT, "data")
        for old in os.listdir(d):
            if old == self.name + ".csv" or old == self.name + ".csv.gz" or re.fullmatch(re.escape(self.name) + r"_part\d\d\.csv\.gz", old):
                os.remove(os.path.join(d, old))
        outs = []
        if len(self.parts) == 1:
            size = 0
            with gzip.open(self.parts[0], "rb") as f:
                for ch in iter(lambda: f.read(1 << 20), b""):
                    size += len(ch)
            if size <= 3_000_000:
                dst = os.path.join(d, self.name + ".csv")
                with gzip.open(self.parts[0], "rb") as f, open(dst, "wb") as o:
                    o.write(f.read())
                os.remove(self.parts[0])
            else:
                dst = os.path.join(d, self.name + ".csv.gz"); os.replace(self.parts[0], dst)
            outs.append(dst)
        else:
            for i, p in enumerate(self.parts, 1):
                dst = os.path.join(d, f"{self.name}_part{i:02d}.csv.gz"); os.replace(p, dst); outs.append(dst)
        print(f"  {self.name}: {self.n} rows -> {', '.join(os.path.basename(o) for o in outs)} ({sum(os.path.getsize(o) for o in outs) / 1e6:.2f} MB)", flush=True)


B = "https://liiga.fi/api/v2"
# ---- list of finished games (same selection as build_liiga.py)
games = []
for url in sorted(rec):
    m = re.match(rf"{B}/games\?tournament=(\w+)&season=(\d+)$", url)
    if not m:
        continue
    tour, s = m.group(1), int(m.group(2))
    for g in load(url):
        if not g.get("ended") or date_local(g["start"]) > CUTOFF:
            continue
        du, su = f"{B}/games/{s}/{g['id']}", f"{B}/games/stats/{s}/{g['id']}"
        if du in rec and su in rec:
            games.append((tour, s, g["id"], du, su))
print("games:", len(games))

# ---- pass 1: key inventory for the stats tables
PKEYS, PERKEYS, TKEYS = set(), set(), set()
for tour, s, gid, du, su in games:
    st = load(su)
    for side in ("homeTeam", "awayTeam"):
        for p in st.get(side) or []:
            TKEYS |= {k for k, v in p.items() if not isinstance(v, (dict,)) and k not in ("periodPlayerStats", "goaliePeriodStats")}
            for pp in (p.get("periodPlayerStats") or []) + (p.get("goaliePeriodStats") or []):
                PKEYS |= {k for k in pp if k != "period"}
                PERKEYS |= set((pp.get("period") or {}).keys())
PKEYS.discard("playerId"); PKEYS.discard("jerseyId")
PKEYS, PERKEYS = sorted(PKEYS), sorted(PERKEYS)
TKEYS = sorted(TKEYS - {"teamId"})
print("player-period keys", len(PKEYS), "+", len(PERKEYS), "period.* keys; team-period keys", len(TKEYS))

BASE = ["competition", "season", "season_param", "tournament", "game_id"]
PV = ["source_url", "retrieved_at"]
T = {}
T["penalty_events"] = Out("penalty_events", BASE + ["team_id", "home_away", "event_id", "period", "game_time_s", "log_time_utc", "penalty_begin_time_s", "penalty_end_time_s", "penalty_fault_name",
                                                  "penalty_fault_type", "penalty_info", "penalty_minutes", "player_id", "sufferer_player_id"] + PV)
T["goalkeeper_events"] = Out("goalkeeper_events", BASE + ["team_id", "home_away", "event_type", "event_id", "period", "game_time_s", "previous_goalie_id", "next_goalie_id", "begin_time_s", "end_time_s",
                                                         "empty_net", "player_id", "log_time_utc"] + PV)
T["goal_event_extra"] = Out("goal_event_extra", BASE + ["team_id", "event_id", "scorer_id", "scorer_goals_so_far_in_season", "assist1_id", "assist1_assists_so_far_in_season", "assist2_id",
                                                      "assist2_assists_so_far_in_season"] + PV)
T["game_extra"] = Out("game_extra", BASE + ["current_period", "stale", "end_utc", "playoff_pair", "playoff_phase", "playoff_req_wins", "home_ranking", "away_ranking",
                                          "home_game_start_datetime", "away_game_start_datetime", "home_team_placeholder", "away_team_placeholder", "venue_street_address", "venue_zip", "venue_latitude",
                                          "venue_longitude"] + PV)
T["game_periods"] = Out("game_periods", BASE + ["period_index", "category", "start_time_s", "end_time_s", "home_team_goals", "away_team_goals"] + PV)
T["game_awards"] = Out("game_awards", BASE + ["award_id", "award_name", "award_category", "award_point", "award_issuer", "player_id", "team_id"] + PV)
T["lineup_extra"] = Out("lineup_extra", BASE + ["team_id", "home_away", "player_id", "line", "rookie", "jersey", "role_code"] + PV)
T["team_period_stats"] = Out("team_period_stats", BASE + ["team_id", "home_away"] + [snake(k) for k in TKEYS] + PV)
T["player_period_stats"] = Out("player_period_stats", BASE + ["team_id", "home_away", "player_id", "jersey_id", "is_goalie_row"] + [snake(k) for k in PKEYS] + ["period_" + snake(k) for k in PERKEYS] + PV)
T["player_game_tracking"] = Out("player_game_tracking", BASE + ["team_id", "home_away", "player_id", "top_speed", "hardest_shot"] + PV)
T["puck_control_periods"] = Out("puck_control_periods", BASE + ["period_number", "home_team_control_duration", "away_team_control_duration", "contested_control_duration", "distance"] + PV)

counts = defaultdict(int)
chk = defaultdict(int)
for tour, s, gid, du, su in games:
    det, st = load(du), load(su)
    gd = det["game"]
    base = [COMP, lbl(s), s, tour, gid]
    pvd, pvs = [du, RET[du]], [su, RET[su]]
    h, a = gd["homeTeam"], gd["awayTeam"]
    sidemap = {h["teamId"]: "home", a["teamId"]: "away"}
    for side, t in (("home", h), ("away", a)):
        for e in t.get("penaltyEvents") or []:
            T["penalty_events"].write(base + [t["teamId"], side, e.get("eventId"), e.get("period"), e.get("gameTime"), val(e.get("logTime")), e.get("penaltyBegintime"), e.get("penaltyEndtime"),
                                              e.get("penaltyFaultName"), e.get("penaltyFaultType"), e.get("penaltyInfo"), e.get("penaltyMinutes"), e.get("playerId"), e.get("suffererPlayerId")] + pvd)
        for e in t.get("goalKeeperChanges") or []:
            T["goalkeeper_events"].write(base + [t["teamId"], side, "change", e.get("eventId"), e.get("period"), e.get("time"), e.get("previousGoalie"), e.get("nextGoalie"), "", "", "", "", ""] + pvd)
        for e in t.get("goalKeeperEvents") or []:
            T["goalkeeper_events"].write(base + [t["teamId"], side, "empty_net", e.get("eventId"), e.get("period"), e.get("gameTime"), "", "", e.get("beginTime"), e.get("endTime"), val(e.get("emptyNet")),
                                                 e.get("playerId"), val(e.get("logTime"))] + pvd)
        for e in t.get("goalEvents") or []:
            ids = e.get("assistantPlayerIds") or []
            asf = e.get("assistsSoFarInSeason") or {}
            gsf = e.get("goalsSoFarInSeason")
            T["goal_event_extra"].write(base + [t["teamId"], e.get("eventId"), e.get("scorerPlayerId"), val(gsf),
                                                 ids[0] if len(ids) > 0 else "", asf.get(str(ids[0]), "") if len(ids) > 0 else "",
                                                 ids[1] if len(ids) > 1 else "", asf.get(str(ids[1]), "") if len(ids) > 1 else ""] + pvd)
    T["game_extra"].write(base + [gd.get("currentPeriod"), val(gd.get("stale")), val(gd.get("end")), gd.get("playOffPair"), gd.get("playOffPhase"), gd.get("playOffReqWins"),
                                  h.get("ranking"), a.get("ranking"), val(h.get("gameStartDateTime")), val(a.get("gameStartDateTime")), val(h.get("teamPlaceholder")), val(a.get("teamPlaceholder")),
                                  (gd.get("iceRink") or {}).get("streetAddress"), (gd.get("iceRink") or {}).get("zip"), (gd.get("iceRink") or {}).get("latitude"), (gd.get("iceRink") or {}).get("longitude")] + pvd)
    for p in gd.get("periods") or []:
        T["game_periods"].write(base + [p.get("index"), p.get("category"), p.get("startTime"), p.get("endTime"), p.get("homeTeamGoals"), p.get("awayTeamGoals")] + pvd)
    for w in det.get("awards") or []:
        T["game_awards"].write(base + [w.get("id"), w.get("awardName"), w.get("awardCategory"), w.get("awardPoint"), w.get("awardIssuer"), w.get("playerId"), w.get("teamId")] + pvd)
    for side, key in (("home", "homeTeamPlayers"), ("away", "awayTeamPlayers")):
        for p in det.get(key) or []:
            T["lineup_extra"].write(base + [p.get("teamId"), side, p.get("id"), val(p.get("line")), val(p.get("rookie")), p.get("jersey"), p.get("roleCode")] + pvd)
    for side, key in (("home", "homeTeam"), ("away", "awayTeam")):
        tid = (h if side == "home" else a)["teamId"]
        for p in st.get(key) or []:
            T["team_period_stats"].write(base + [p.get("teamId"), side] + [val(p.get(k)) for k in TKEYS] + pvs)
            for flag, lst in (("FALSE", "periodPlayerStats"), ("TRUE", "goaliePeriodStats")):
                for pp in p.get(lst) or []:
                    per = pp.get("period") or {}
                    T["player_period_stats"].write(base + [p.get("teamId"), side, pp.get("playerId"), pp.get("jerseyId"), flag] + [val(pp.get(k)) for k in PKEYS] + [val(per.get(k)) for k in PERKEYS] + pvs)
        for pp in st.get(key + "GamePlayerStats") or []:
            T["player_game_tracking"].write(base + [tid, side, pp.get("playerId"), val(pp.get("topSpeed")), val(pp.get("hardestShot"))] + pvs)
    for pk in st.get("puckStats") or []:
        T["puck_control_periods"].write(base + [pk.get("periodNumber"), pk.get("homeTeamControlDuration"), pk.get("awayTeamControlDuration"), pk.get("contestedControlDuration"), pk.get("distance")] + pvs)
for t in T.values():
    t.close()
