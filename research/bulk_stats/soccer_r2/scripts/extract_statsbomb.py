"""Offline: StatsBomb open data (github.com/statsbomb/open-data via raw.githubusercontent.com; licence: StatsBomb public data user agreement,
attribution required) in raw/statsbomb/{matches,lineups,events}/ -> data/statsbomb_matches, statsbomb_lineups, statsbomb_events.
Events keep core columns only (id, index, match, period, timestamp, minute, second, type, possession, play pattern, team, player, position,
location, end location, duration, under pressure, outcome, shot statsbomb_xg as given). 360 freeze frames (raw/statsbomb/three-sixty) are not tabled.
Values as recorded; no derived fields. Matches dated after 2026-12-09 are dropped. Run: python3 -I scripts/extract_statsbomb.py"""
import gzip, json, os, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, s, CUTOFF, banned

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


# ======================================================================================================================================
# Extra fields (12 Dec 2026). New tables only (the three tables above keep their columns unchanged). Same raw files, values as recorded:
#   statsbomb_managers              one row per match and side: manager id, name, nickname, date of birth, country (the match table keeps only "id:name")
#   statsbomb_event_details         one row per event: every type-specific sub-object (pass, shot, carry, duel, dribble, goalkeeper, clearance, foul, ...)
#                                   flattened to <type>_<key> columns ({id,name} objects -> <col> (name) and <col>_id; coordinate lists -> _x/_y/_z);
#                                   plus off_camera, out, counterpress, injury_stoppage, related_events (JSON list of event ids)
#   statsbomb_shot_freeze_frames    one row per player in a shot's freeze frame (location, teammate flag, position)
#   statsbomb_tactics               one row per player in the line-up carried by Starting XI / Tactical Shift events (formation, position, jersey)
#   statsbomb_360_frames            one row per tracked person in a 360 freeze frame (actor, keeper, teammate flags, x, y), from raw/statsbomb/three-sixty
#   statsbomb_360_visible_area      one row per 360 frame: the visible-area polygon as a JSON list of coordinates
# ======================================================================================================================================
import time as _time
import extract_common as ec
_T0 = _time.time()
ec.PART_LIMIT = 35_000_000          # new tables: every file stays under 40 MB (split into _partNN)
XSRC = ["source_type", "provider", "licence", "source_file", "source_url", "retrieved_at"]
CORE = {"id", "index", "period", "timestamp", "minute", "second", "type", "possession", "possession_team", "play_pattern", "team", "player",
        "position", "location", "duration", "under_pressure", "tactics", "related_events"}   # core columns already in statsbomb_events (tactics / related handled apart)
xchecks = []


def xchk(name, value, detail=""):
    xchecks.append((name, value, detail))
    print(f"CHECK {name}: {value} {detail}")


# ---- managers
wmg = TableWriter(DATA, "statsbomb_managers", ["match_id", "side", "team_id", "team_name", "manager_id", "manager_name", "manager_nickname", "manager_dob",
                                              "manager_country_id", "manager_country"] + SRC)
n_mg = 0
mpath = {}
for p in sorted(glob.glob(os.path.join(RAW, "matches", "*", "*.json.gz"))):
    for m in json.load(gzip.open(p)):
        mpath[m["match_id"]] = p
for mid, m in sorted(matches.items()):
    pv = prov(mpath[mid])
    for side, tk in (("home", "home_team"), ("away", "away_team")):
        t = m.get(tk) or {}
        for g in t.get("managers") or []:
            wmg.write([mid, side, t.get(f"{side}_team_id"), t.get(f"{side}_team_name"), g.get("id"), g.get("name"), s(g.get("nickname")), s(g.get("dob")),
                       nm(g.get("country"), "id"), nm(g.get("country"))] + pv)
            n_mg += 1
wmg.close()
xchk("managers_rows", n_mg, f"over {len(matches)} matches; matches whose manager count differs from the manager string in statsbomb_matches: " +
     str(sum(1 for m in matches.values() for tk in ("home_team", "away_team") if len((m.get(tk) or {}).get("managers") or []) == 0)) + " side(s) with none listed")


# ---- events: pass 1 collects the column set, pass 2 writes
def flat(prefix, v, out):
    if isinstance(v, dict):
        if "name" in v and set(v) <= {"id", "name"}:
            out[prefix] = v.get("name")
            if "id" in v:
                out[prefix + "_id"] = v.get("id")
        else:
            for k, x in v.items():
                flat(prefix + "_" + k, x, out)
    elif isinstance(v, list):
        if v and all(isinstance(z, (int, float)) and not isinstance(z, bool) for z in v) and prefix.endswith("location"):
            for z, ax in zip(v, "xyz"):
                out[f"{prefix}_{ax}"] = z
        else:
            out[prefix] = js(v)
    else:
        out[prefix] = v


SKIP_SUB = {"freeze_frame"}


def event_row(e):
    out = {}
    for k, v in e.items():
        if k in CORE:
            continue
        if isinstance(v, dict):
            v = {kk: vv for kk, vv in v.items() if kk not in SKIP_SUB}
        flat(k, v, out)
    return out


ev_files = [(int(os.path.basename(p).split(".")[0]), p) for p in sorted(glob.glob(os.path.join(RAW, "events", "*.json.gz")))]
ev_files = [(mid, p) for mid, p in ev_files if mid in matches]
colset = {}
n_events_scan = 0
for mid, p in ev_files:
    for e in json.load(gzip.open(p)):
        n_events_scan += 1
        for c in event_row(e):
            if c not in colset:
                colset[c] = len(colset)
cols_x = sorted(colset, key=lambda c: (c.split("_")[0] not in ("off", "out", "counterpress", "injury"), c.split("_")[0] if c.split("_")[0] in
                                       ("pass", "shot", "carry", "duel", "dribble", "goalkeeper", "clearance", "interception", "block", "ball", "foul",
                                        "miscontrol", "substitution", "50", "bad", "injury") else c, colset[c]))
bad = [c for c in cols_x if banned(c)]
assert not bad, bad
wd = TableWriter(DATA, "statsbomb_event_details", ["match_id", "event_id", "type", "related_events"] + cols_x + XSRC, force_gzip=True)
wff = TableWriter(DATA, "statsbomb_shot_freeze_frames", ["match_id", "event_id", "shot_xg_as_recorded", "player_id", "player", "position_id", "position",
                                                          "teammate", "location_x", "location_y", "frame_order"] + XSRC)
wtc = TableWriter(DATA, "statsbomb_tactics", ["match_id", "event_id", "event_type", "period", "minute", "second", "team_id", "team", "formation",
                                              "jersey_number", "player_id", "player", "position_id", "position", "lineup_order"] + XSRC)
n_det = n_ff = n_tc = 0
type_counts, sub_counts = collections.Counter(), collections.Counter()
shot_ff_events = 0
ff_expected_rows = 0
tactics_players = collections.defaultdict(set)   # (match, team) -> starting XI ids from the Starting XI event
recipients, recipient_hits = 0, 0
lu_ids = collections.defaultdict(set)            # match -> all player ids in lineups file
for p in sorted(glob.glob(os.path.join(RAW, "lineups", "*.json.gz"))):
    mid = int(os.path.basename(p).split(".")[0])
    if mid in matches:
        for t in json.load(gzip.open(p)):
            for pl in t.get("lineup") or []:
                lu_ids[mid].add(pl.get("player_id"))
event_ids_by_match = collections.defaultdict(set)
SUBKEYS = ("pass", "shot", "carry", "duel", "dribble", "goalkeeper", "clearance", "interception", "block", "ball_recovery", "ball_receipt", "foul_committed",
           "foul_won", "miscontrol", "substitution", "50_50", "bad_behaviour", "injury_stoppage")
for mid, p in ev_files:
    pv = prov(p)
    for e in json.load(gzip.open(p)):
        row = event_row(e)
        tname = nm(e.get("type"))
        type_counts[tname] += 1
        for k in SUBKEYS:
            if k in e:
                sub_counts[(tname, k)] += 1
        event_ids_by_match[mid].add(e.get("id"))
        wd.write([mid, e.get("id"), tname, js(e.get("related_events")) if e.get("related_events") is not None else ""] +
                 [s(row.get(c)) for c in cols_x] + pv)
        n_det += 1
        sh = e.get("shot") or {}
        if sh.get("freeze_frame") is not None:
            shot_ff_events += 1
            ff_expected_rows += len(sh["freeze_frame"])
            for i, fp in enumerate(sh["freeze_frame"], 1):
                loc = fp.get("location") or []
                wff.write([mid, e.get("id"), s(sh.get("statsbomb_xg")), nm(fp.get("player"), "id"), nm(fp.get("player")), nm(fp.get("position"), "id"),
                           nm(fp.get("position")), s(fp.get("teammate")), loc[0] if len(loc) > 0 else "", loc[1] if len(loc) > 1 else "", i] + pv)
                n_ff += 1
        tc = e.get("tactics")
        if isinstance(tc, dict):
            for i, tp in enumerate(tc.get("lineup") or [], 1):
                wtc.write([mid, e.get("id"), tname, e.get("period"), e.get("minute"), e.get("second"), nm(e.get("team"), "id"), nm(e.get("team")),
                           s(tc.get("formation")), s(tp.get("jersey_number")), nm(tp.get("player"), "id"), nm(tp.get("player")), nm(tp.get("position"), "id"),
                           nm(tp.get("position")), i] + pv)
                n_tc += 1
                if tname == "Starting XI":
                    tactics_players[(mid, nm(e.get("team"), "id"))].add(nm(tp.get("player"), "id"))
        if isinstance(e.get("pass"), dict) and e["pass"].get("recipient"):
            recipients += 1
            if nm(e["pass"]["recipient"], "id") in lu_ids[mid]:
                recipient_hits += 1
wd.close(); wff.close(); wtc.close()
xchk("event_details_rows", n_det, f"events scanned in pass 1: {n_events_scan}; columns {len(cols_x)}")
# consistency: sub-object counts equal event type counts; row count equals existing events table
n_exist = 0
import io
with gzip.open(os.path.join(DATA, "statsbomb_events.csv.gz"), "rt", newline="") as _f:
    n_exist = sum(1 for _ in _f) - 1
xchk("event_details_rows_equal_statsbomb_events_rows", "yes" if n_exist == n_det else "NO", f"{n_det} vs {n_exist}")
pairs = [("Pass", "pass"), ("Shot", "shot"), ("Carry", "carry"), ("Duel", "duel"), ("Dribble", "dribble"), ("Goal Keeper", "goalkeeper"),
         ("Clearance", "clearance"), ("Interception", "interception"), ("Block", "block"), ("Ball Recovery", "ball_recovery"),
         ("Ball Receipt*", "ball_receipt"), ("Foul Committed", "foul_committed"), ("Foul Won", "foul_won"), ("Miscontrol", "miscontrol"),
         ("Substitution", "substitution"), ("50/50", "50_50"), ("Bad Behaviour", "bad_behaviour"), ("Injury Stoppage", "injury_stoppage")]
okp, badp = [], []
for tn, sk in pairs:
    a, b = type_counts.get(tn, 0), sub_counts.get((tn, sk), 0)
    other = sum(v for (t_, k_), v in sub_counts.items() if k_ == sk and t_ != tn)
    (okp if other == 0 else badp).append(f"{tn}: {b} of {a} events carry a {sk} object, {other} on other event types")
xchk("subobject_only_on_its_own_event_type", f"{len(okp)} of {len(pairs)} sub-objects", "; ".join(badp) if badp else "no sub-object appears on another event type; per type: " +
     "; ".join(f"{tn} {sub_counts.get((tn, sk), 0)}/{type_counts.get(tn, 0)}" for tn, sk in pairs))
xchk("shot_freeze_frames_rows", n_ff, f"{shot_ff_events} shots with a freeze frame; expected rows from raw list lengths {ff_expected_rows}")
xchk("shots_in_events_table_vs_shots_with_shot_object", type_counts.get("Shot", 0), f"shots with freeze frame {shot_ff_events}")
xchk("tactics_rows", n_tc, "; ".join(f"{k}={v}" for k, v in sorted(type_counts.items()) if k in ("Starting XI", "Tactical Shift")))
# Starting XI ids vs lineups file starters
lu_start = collections.defaultdict(set)
for p in sorted(glob.glob(os.path.join(RAW, "lineups", "*.json.gz"))):
    mid = int(os.path.basename(p).split(".")[0])
    if mid not in matches:
        continue
    for t in json.load(gzip.open(p)):
        for pl in t.get("lineup") or []:
            for ps in pl.get("positions") or []:
                if ps.get("start_reason") == "Starting XI":
                    lu_start[(mid, t.get("team_id"))].add(pl.get("player_id"))
agree = sum(1 for k, v in tactics_players.items() if lu_start.get(k) == v)
xchk("starting_xi_event_players_equal_lineup_file_starting_xi", f"{agree} of {len(tactics_players)} team-matches", "")
xchk("pass_recipient_in_match_lineup", f"{recipient_hits} of {recipients} passes with a recipient", "")

# ---- 360 frames
w360 = TableWriter(DATA, "statsbomb_360_frames", ["match_id", "event_uuid", "frame_order", "actor", "keeper", "teammate", "location_x", "location_y"] + XSRC,
                   force_gzip=True)
wva = TableWriter(DATA, "statsbomb_360_visible_area", ["match_id", "event_uuid", "visible_area"] + XSRC, force_gzip=True)
n360 = nva = n360_ev = n360_in_events = 0
n360_files = 0
n360_404 = 0
ff_rows_expected = 0
for p in sorted(glob.glob(os.path.join(RAW, "three-sixty", "*.json.gz"))):
    mid = int(os.path.basename(p).split(".")[0])
    if mid not in matches:
        continue
    raw360 = gzip.open(p).read()
    if raw360.strip() == b"404: Not Found":   # the download saved the server's 404 text: no 360 data exists for this match
        n360_404 += 1
        continue
    n360_files += 1
    pv = prov(p)
    for fr in json.loads(raw360):
        n360_ev += 1
        uid = fr.get("event_uuid")
        if uid in event_ids_by_match[mid]:
            n360_in_events += 1
        va = fr.get("visible_area")
        wva.write([mid, uid, js(va) if va is not None else ""] + pv)
        nva += 1
        for i, q in enumerate(fr.get("freeze_frame") or [], 1):
            loc = q.get("location") or []
            w360.write([mid, uid, i, s(q.get("actor")), s(q.get("keeper")), s(q.get("teammate")), loc[0] if len(loc) > 0 else "",
                        loc[1] if len(loc) > 1 else ""] + pv)
            n360 += 1
        ff_rows_expected += len(fr.get("freeze_frame") or [])
w360.close(); wva.close()
xchk("360_files_read", n360_files, f"of {len(matches)} matches (match_status_360 is recorded in statsbomb_matches)")
xchk("360_files_with_saved_404_text_skipped", n360_404, "files containing only the text 404: Not Found")
xchk("360_frames_rows", n360, f"expected from raw list lengths {ff_rows_expected}")
xchk("360_visible_area_rows", nva, f"events with 360 frame {n360_ev}")
xchk("360_event_uuid_found_in_events_of_same_match", f"{n360_in_events} of {n360_ev}", "")
import csv as _csv
with open(os.path.join(DATA, "_statsbomb_extra_checks_1212.csv"), "w", newline="", encoding="utf-8") as _f:
    _w = _csv.writer(_f)
    _w.writerow(["check", "value", "detail"])
    _w.writerows(xchecks)
print(f"extra tables runtime {_time.time() - _T0:.0f} s")
