"""Offline: raw/raw.githubusercontent.com_sportsdataverse_nfl-raw_main_nfl_raw_<season>_<game_id>.json.gz (api.nfl.com Shield game JSON as
committed by the public mirror sportsdataverse/nfl-raw; source_type=workaround) -> flat tables in data/:
  nfl_games, nfl_team_linescore, nfl_drives, nfl_plays, nfl_play_player_stats, nfl_scoring_summaries
plus the nflverse/nfldata CSVs (games, standings, teams) as nfldata_games / nfldata_standings / nfldata_teams (odds/line columns dropped by name).
Values as recorded (camelCase keys -> snake_case names), no derived fields. The game JSON has no aggregated box score: the per-play player stat
rows (GSIS statType codes, yards) are given as recorded in nfl_play_player_stats. Rows dated after 2026-12-09 are dropped.
Run: python3 -I scripts/extract_nfl_raw.py"""
import csv, gzip, io, json, os, re, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, banned, s, CUTOFF

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
WK = {}
with open(os.path.join(ROOT, "WORKAROUND_FILES.csv"), newline="") as f:
    for r in csv.DictReader(f):
        WK[r["raw_path"]] = r
PROVIDER = "NFL (api.nfl.com Shield game JSON) via sportsdataverse/nfl-raw"
LICENCE = "see mirror repo LICENSE; provider terms not covered"


def snake(k):
    return re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", k).lower()


def prov(rp):
    url, ts = REC.get(rp, ("", ""))
    w = WK.get(rp, {})
    return [rp, url or w.get("mirror_url", ""), ts or w.get("retrieved_at", "")]


PROV = ["source_file", "source_url", "retrieved_at"]

files = sorted(f for f in os.listdir(RAW) if f.startswith("raw.githubusercontent.com_sportsdataverse_nfl-raw_main_nfl_raw_"))
PLAY_KEYS = ["playId", "playSequenceNumber", "quarter", "clockTime", "down", "yardsRemaining", "yardLine", "playType", "playDescription",
             "playDescriptionWithJerseyNumbers", "prePlayByPlay", "yardsGained", "playScored", "scoringPlayType", "scoringTeamId",
             "specialTeamsPlayType", "playDeleted", "playIsEndOfQuarter", "playIsGoalToGo", "nextPlayType", "nextPlayIsGoalToGo",
             "driveSequence", "drivePlayCount", "driveNetYards", "driveTimeOfPossession", "playStartTime", "playEndTime"]
DRIVE_KEYS = ["sequence", "teamId", "startedQuarter", "startedClock", "startedYardLine", "startedDescription", "startedPlayId",
              "startedPlaySequenceNumber", "startedTime", "endedQuarter", "endedClock", "endedYardLine", "endedDescription", "endedPlayId",
              "endedPlaySequenceNumber", "endedTime", "endedWithScore", "totalEndedWithScore", "plays", "firstDowns", "yardsGained",
              "yardsGainedByPenalty", "yardsGainedNet", "timeOfPossession", "inside20"]
SCORE_KEYS = ["sequence", "quarter", "clockTime", "scoreType", "scoringTeamId", "scoringPlayId", "patPlayId", "playDescription", "awayScore", "homeScore"]
STAT_KEYS = ["playStatId", "statType", "teamId", "gsisPlayerId", "gsisPlayerName", "gsisPlayerJerseyNumber", "personId", "yards"]
G_HDR = ["game_id", "nfl_game_uuid", "season", "season_type", "week", "week_type", "game_type", "category", "date", "time", "status", "phase",
         "quarter_final", "start_time", "home_team_id", "home_team_name", "away_team_id", "away_team_name", "home_score", "away_score",
         "venue_id", "venue_name", "venue_city", "venue_country", "neutral_site", "international", "attendance", "weather", "game_book_url",
         "elias_id", "external_ids", "version", "source_type", "original_provider"] + PROV
for k in PLAY_KEYS + DRIVE_KEYS + SCORE_KEYS + STAT_KEYS:
    assert not banned(k), k

wg = TableWriter(DATA, "nfl_games", G_HDR)
wl = TableWriter(DATA, "nfl_team_linescore", ["game_id", "season", "week", "side", "team_id", "team_name", "q1", "q2", "q3", "q4", "ot", "total",
                                              "timeouts_used", "timeouts_remaining", "has_possession_at_last_update"] + PROV)
wd = TableWriter(DATA, "nfl_drives", ["game_id", "season", "week"] + ["drive_" + snake(k) if k in ("sequence", "plays") else snake(k) for k in DRIVE_KEYS] + PROV)
wp = TableWriter(DATA, "nfl_plays", ["game_id", "season", "week"] + [snake(k) for k in PLAY_KEYS] + ["n_stat_rows"] + PROV)
ws = TableWriter(DATA, "nfl_play_player_stats", ["game_id", "season", "week", "play_id"] + [snake(k) for k in STAT_KEYS] + PROV)
wsc = TableWriter(DATA, "nfl_scoring_summaries", ["game_id", "season", "week"] + [snake(k) for k in SCORE_KEYS] + PROV)

checks = {"games": Counter(), "qsum_mismatch": [], "scoring_final_mismatch": [], "dropped_after_cutoff": 0}
mine = {}
for fn in files:
    rp = "raw/" + fn
    gid = fn.split("_nfl_raw_")[1][5:].replace(".json.gz", "")
    with gzip.open(os.path.join(RAW, fn)) as fh:
        d = json.load(fh)
    if (d.get("date") or "") > CUTOFF:
        checks["dropped_after_cutoff"] += 1
        continue
    pv = prov(rp)
    sm = d.get("summary") or {}
    season, week = d.get("season"), d.get("week")
    ht, at = d.get("homeTeam") or {}, d.get("awayTeam") or {}
    hs = ((sm.get("homeTeam") or {}).get("score") or {})
    as_ = ((sm.get("awayTeam") or {}).get("score") or {})
    ext = d.get("externalIds") or []
    elias = next((e.get("id") for e in ext if e.get("source") == "elias"), "")
    v = d.get("venue") or {}
    wg.write([gid, d.get("id"), season, d.get("seasonType"), week, d.get("weekType"), d.get("gameType"), s(d.get("category")), d.get("date"),
              d.get("time"), d.get("status"), sm.get("phase", ""), sm.get("quarter", ""), sm.get("startTime", ""), ht.get("id"), ht.get("fullName"),
              at.get("id"), at.get("fullName"), s(hs.get("total")), s(as_.get("total")), v.get("id"), v.get("name"), v.get("city"), v.get("country"),
              s(d.get("neutralSite")), s(d.get("international")), s(sm.get("attendance")), s(sm.get("weather")), s(sm.get("gameBookUrl")), elias,
              ";".join(f"{e.get('source')}:{e.get('id')}" for e in ext), s(d.get("version")), "workaround", PROVIDER] + pv)
    checks["games"][(season, d.get("seasonType"))] += 1
    mine[gid] = (s(hs.get("total")), s(as_.get("total")), d.get("date"))
    for side, tm, key in (("home", ht, "homeTeam"), ("away", at, "awayTeam")):
        st = sm.get(key) or {}
        sc = st.get("score") or {}
        to = st.get("timeouts") or {}
        wl.write([gid, season, week, side, st.get("teamId", tm.get("id")), tm.get("fullName")] + [s(sc.get(q)) for q in ("q1", "q2", "q3", "q4", "ot", "total")]
                 + [s(to.get("used")), s(to.get("remaining")), s(st.get("hasPossession"))] + pv)
        if sc and sum((sc.get(q) or 0) for q in ("q1", "q2", "q3", "q4", "ot")) != (sc.get("total") or 0):
            checks["qsum_mismatch"].append((gid, side))
    dc = d.get("driveChart") or {}
    for dr in dc.get("drives") or []:
        wd.write([gid, season, week] + [s(dr.get(k)) for k in DRIVE_KEYS] + pv)
    for p in dc.get("plays") or []:
        stats = p.get("stats") or []
        wp.write([gid, season, week] + [s(p.get(k)) for k in PLAY_KEYS] + [len(stats)] + pv)
        for st in stats:
            ws.write([gid, season, week, s(p.get("playId"))] + [s(st.get(k)) for k in STAT_KEYS] + pv)
    ss = dc.get("scoringSummaries") or []
    for x in ss:
        wsc.write([gid, season, week] + [s(x.get(k)) for k in SCORE_KEYS] + pv)
    if ss:
        last = max(ss, key=lambda x: x.get("sequence") or 0)
        if (last.get("homeScore"), last.get("awayScore")) != (hs.get("total"), as_.get("total")):
            checks["scoring_final_mismatch"].append((gid, last.get("homeScore"), last.get("awayScore"), hs.get("total"), as_.get("total")))
for w in (wg, wl, wd, wp, ws, wsc):
    w.close()

# nflverse/nfldata flat CSVs (odds/line columns were already dropped by name at download; dropped again here if present)
NF = {}
for nm in ("games", "standings", "teams"):
    fn = f"raw.githubusercontent.com_nflverse_nfldata_master_data_{nm}.csv.gz"
    rp = "raw/" + fn
    with gzip.open(os.path.join(RAW, fn), "rt", encoding="utf-8", newline="") as fh:
        rd = csv.reader(fh)
        hdr = next(rd)
        keep = [i for i, h in enumerate(hdr) if not banned(h)]
        dropped = [h for h in hdr if banned(h)]
        url, ts = REC.get(rp, ("", ""))
        w = TableWriter(DATA, "nfldata_" + nm, [hdr[i] for i in keep] + ["source_type", "original_provider", "source_url", "retrieved_at"])
        di = hdr.index("gameday") if "gameday" in hdr else None
        rows = []
        for r in rd:
            if di is not None and r[di] > CUTOFF:
                continue
            w.write([r[i] if i < len(r) else "" for i in keep] + ["workaround", "NFL (Lee Sharpe / nflverse nfldata)", url, ts])
            rows.append(dict(zip(hdr, r)))
        w.close()
        NF[nm] = rows
        if dropped:
            print("    nfldata", nm, "dropped columns:", dropped)

# Sanity: games per season vs nfldata schedule (completed games, gameday <= cutoff), and scores vs nfldata
sched = Counter()
score_mis = []
missing = []
for r in NF["games"]:
    if r["season"] in {"2021", "2022", "2023", "2024", "2025", "2026"} and r["away_score"] != "" and r["gameday"] <= CUTOFF:
        sched[(int(r["season"]), "POST" if r["game_type"] != "REG" else "REG")] += 1
        m = mine.get(r["game_id"])
        if m is None:
            missing.append(r["game_id"])
        elif (str(m[0]), str(m[1])) != (r["home_score"], r["away_score"]):
            score_mis.append((r["game_id"], m, r["home_score"], r["away_score"]))
print("CHECK games per season (nfl-raw vs nfldata schedule completed):")
for k in sorted(set(sched) | set(checks["games"])):
    print("   ", k, checks["games"].get(k, 0), sched.get(k, 0))
print("CHECK nfldata completed games missing from nfl-raw:", len(missing), missing[:10])
print("CHECK final score mismatches nfl-raw vs nfldata:", len(score_mis), score_mis[:5])
print("CHECK quarter sum != total:", len(checks["qsum_mismatch"]), checks["qsum_mismatch"][:5])
print("CHECK last scoring-summary score != final:", len(checks["scoring_final_mismatch"]), checks["scoring_final_mismatch"][:5])
print("CHECK game files dated after cutoff dropped:", checks["dropped_after_cutoff"])
