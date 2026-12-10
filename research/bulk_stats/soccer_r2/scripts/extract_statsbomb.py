"""Offline: StatsBomb open data (github.com/statsbomb/open-data via raw.githubusercontent.com; licence: StatsBomb public data user agreement,
attribution required) in raw/statsbomb/{matches,lineups,events}/ -> data/statsbomb_matches, statsbomb_lineups, statsbomb_events.
Events keep core columns only (id, index, match, period, timestamp, minute, second, type, possession, play pattern, team, player, position,
location, end location, duration, under pressure, outcome, shot statsbomb_xg as given). 360 freeze frames (raw/statsbomb/three-sixty) are not tabled.
Values as recorded; no derived fields. Matches dated after 2026-12-09 are dropped. Run: python3 -I scripts/extract_statsbomb.py"""
import gzip, json, os, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, s, CUTOFF

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw", "statsbomb"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
SRC = ["source_type", "provider", "licence", "source_file", "source_url", "retrieved_at"]
LIC = "StatsBomb Public Data User Agreement (attribution: StatsBomb)"


def prov(path):
    rp = os.path.relpath(path, ROOT)
    url, ts = REC.get(rp, ("", ""))
    return ["original", "StatsBomb open-data (raw.githubusercontent.com/statsbomb/open-data)", LIC, rp, url, ts]


def nm(o, k="name"):
    return (o or {}).get(k, "") if isinstance(o, dict) else ""


def js(v):
    return "" if v is None else json.dumps(v, ensure_ascii=False, separators=(",", ":"))


MH = ["match_id", "competition_id", "competition_name", "country_name", "season_id", "season_name", "match_date", "kick_off", "match_week",
      "competition_stage", "home_team_id", "home_team_name", "home_team_gender", "home_team_group", "home_team_country", "home_managers",
      "away_team_id", "away_team_name", "away_team_gender", "away_team_group", "away_team_country", "away_managers", "home_score", "away_score",
      "match_status", "match_status_360", "last_updated", "last_updated_360", "stadium_id", "stadium_name", "stadium_country", "referee_id",
      "referee_name", "referee_country", "data_version", "shot_fidelity_version", "xy_fidelity_version"] + SRC
wm = TableWriter(DATA, "statsbomb_matches", MH)
matches = {}
for p in sorted(glob.glob(os.path.join(RAW, "matches", "*", "*.json.gz"))):
    for m in json.load(gzip.open(p)):
        if (m.get("match_date") or "") > CUTOFF:
            continue
        h, a = m.get("home_team") or {}, m.get("away_team") or {}
        md = m.get("metadata") or {}
        mgr = lambda t: "; ".join(f"{x.get('id')}:{x.get('name')}" for x in (t.get("managers") or []))
        wm.write([m["match_id"], nm(m.get("competition"), "competition_id"), nm(m.get("competition"), "competition_name"),
                  nm(m.get("competition"), "country_name"), nm(m.get("season"), "season_id"), nm(m.get("season"), "season_name"), m.get("match_date"),
                  s(m.get("kick_off")), s(m.get("match_week")), nm(m.get("competition_stage")), h.get("home_team_id"), h.get("home_team_name"),
                  s(h.get("home_team_gender")), s(h.get("home_team_group")), nm(h.get("country")), mgr(h), a.get("away_team_id"), a.get("away_team_name"),
                  s(a.get("away_team_gender")), s(a.get("away_team_group")), nm(a.get("country")), mgr(a), s(m.get("home_score")), s(m.get("away_score")),
                  s(m.get("match_status")), s(m.get("match_status_360")), s(m.get("last_updated")), s(m.get("last_updated_360")),
                  nm(m.get("stadium"), "id"), nm(m.get("stadium")), nm((m.get("stadium") or {}).get("country")), nm(m.get("referee"), "id"),
                  nm(m.get("referee")), nm((m.get("referee") or {}).get("country")), s(md.get("data_version")), s(md.get("shot_fidelity_version")),
                  s(md.get("xy_fidelity_version"))] + prov(p))
        matches[m["match_id"]] = m
wm.close()

LH = ["match_id", "team_id", "team_name", "player_id", "player_name", "player_nickname", "jersey_number", "player_country", "position_id",
      "position", "from", "to", "from_period", "to_period", "start_reason", "end_reason", "cards"] + SRC
wl = TableWriter(DATA, "statsbomb_lineups", LH)
lu_players = collections.Counter()
for p in sorted(glob.glob(os.path.join(RAW, "lineups", "*.json.gz"))):
    mid = int(os.path.basename(p).split(".")[0])
    if mid not in matches:
        continue
    pv = prov(p)
    for t in json.load(gzip.open(p)):
        for pl in t.get("lineup") or []:
            base = [mid, t.get("team_id"), t.get("team_name"), pl.get("player_id"), pl.get("player_name"), s(pl.get("player_nickname")),
                    s(pl.get("jersey_number")), nm(pl.get("country"))]
            cards = js(pl.get("cards")) if pl.get("cards") else ""
            poss = pl.get("positions") or [{}]
            lu_players[mid] += 1
            for ps in poss:
                wl.write(base + [s(ps.get("position_id")), s(ps.get("position")), s(ps.get("from")), s(ps.get("to")), s(ps.get("from_period")),
                                 s(ps.get("to_period")), s(ps.get("start_reason")), s(ps.get("end_reason")), cards] + pv)
wl.close()

EH = ["match_id", "id", "index", "period", "timestamp", "minute", "second", "type_id", "type", "possession", "possession_team_id",
      "possession_team", "play_pattern", "team_id", "team", "player_id", "player", "position", "location_x", "location_y", "end_location",
      "duration", "under_pressure", "outcome", "shot_statsbomb_xg", "source_file", "source_url", "retrieved_at"]
we = TableWriter(DATA, "statsbomb_events", EH, force_gzip=True)
goals = collections.Counter()
for p in sorted(glob.glob(os.path.join(RAW, "events", "*.json.gz"))):
    mid = int(os.path.basename(p).split(".")[0])
    if mid not in matches:
        continue
    pv = prov(p)[3:]
    for e in json.load(gzip.open(p)):
        tname = nm(e.get("type"))
        sub = None
        for k in ("shot", "pass", "duel", "dribble", "interception", "goalkeeper", "ball_receipt", "substitution", "50_50", "clearance",
                  "carry", "foul_committed", "miscontrol", "block", "ball_recovery"):
            if isinstance(e.get(k), dict):
                sub = e[k]
                break
        outcome = nm((sub or {}).get("outcome"))
        endloc = (sub or {}).get("end_location")
        loc = e.get("location") or []
        xg = (e.get("shot") or {}).get("statsbomb_xg")
        we.write([mid, e.get("id"), e.get("index"), e.get("period"), e.get("timestamp"), e.get("minute"), e.get("second"), nm(e.get("type"), "id"),
                  tname, s(e.get("possession")), nm(e.get("possession_team"), "id"), nm(e.get("possession_team")), nm(e.get("play_pattern")),
                  nm(e.get("team"), "id"), nm(e.get("team")), nm(e.get("player"), "id"), nm(e.get("player")), nm(e.get("position")),
                  loc[0] if len(loc) > 0 else "", loc[1] if len(loc) > 1 else "", js(endloc), s(e.get("duration")), s(e.get("under_pressure")),
                  outcome, s(xg)] + pv)
        if tname == "Shot" and outcome == "Goal" and e.get("period") != 5:
            goals[(mid, nm(e.get("team"), "id"))] += 1
        if tname == "Own Goal For" and e.get("period") != 5:
            goals[(mid, nm(e.get("team"), "id"))] += 1
we.close()

# sanity: goals from events vs match score
mis, n = [], 0
for mid, m in matches.items():
    if not os.path.exists(os.path.join(RAW, "events", f"{mid}.json.gz")):
        continue
    n += 1
    h, a = m["home_team"]["home_team_id"], m["away_team"]["away_team_id"]
    if (goals[(mid, h)], goals[(mid, a)]) != (m.get("home_score"), m.get("away_score")):
        mis.append((mid, goals[(mid, h)], goals[(mid, a)], m.get("home_score"), m.get("away_score")))
per = collections.Counter((m["competition"]["competition_name"], m["season"]["season_name"]) for m in matches.values())
print("CHECK matches per competition-season:", dict(per))
print("CHECK matches with events:", n, "lineups:", len(lu_players), "of", len(matches))
print("CHECK goals in events (shots outcome Goal + Own Goal For, excl. shoot-out) vs match score: mismatches", len(mis), mis[:10])
