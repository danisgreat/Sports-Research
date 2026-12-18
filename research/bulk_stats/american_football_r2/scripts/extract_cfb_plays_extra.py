"""Offline: side table cfb_plays_extra = ESPN structured per-play fields that are in the raw cfbfastR play-by-play parquet files but were not
kept in cfb_plays (period, clock minutes/seconds, short down-distance text, scoring type display name, point-after attempt fields,
teamParticipants, priority, timeout flags and timeout counts, completed flag, season type ids, final scores, team mascot/abbreviation).
Keys (game_id, id, sequenceNumber) join to cfb_plays. Values as recorded. NOT included: cfbfastR model / derived columns (EPA_*, wp_*, cp,
cpoe, xpass, success, havoc, *_recommendation, parsed player-name helpers), betting columns (homeFavorite) and drive.* (see cfb_drives).
Rows of games dated after 2026-12-09 are dropped. Output parts are kept under 40 MB.
Run: python3 -I scripts/extract_cfb_plays_extra.py"""
import os, sys, glob, gzip, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_common as ec
from extract_common import load_receipts, arrow_to_tables, CUTOFF
import csv
import pyarrow.parquet as pq

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
WK = {}
with open(os.path.join(ROOT, "WORKAROUND_FILES.csv"), newline="") as f:
    for r in csv.DictReader(f):
        WK[r["raw_path"]] = r
P = "raw.githubusercontent.com_sportsdataverse_"
ec.PART_LIMIT = 34_000_000   # uncompressed-size roll point; gz parts end up far below 40 MB


def prov(path):
    rp = "raw/" + os.path.basename(path)
    url, ts = REC.get(rp, ("", ""))
    w = WK.get(rp, {})
    return [("source_type", "workaround"), ("original_provider", w.get("original_provider") or "ESPN (via SportsDataverse cfbfastR)"),
            ("source_url", url or w.get("mirror_url", "")), ("retrieved_at", ts or w.get("retrieved_at", ""))]


late = set()
for p in sorted(glob.glob(os.path.join(RAW, P + "cfbfastR-cfb-data_main_cfb_schedules_parquet_cfb_schedule_*.parquet.gz"))):
    t = pq.read_table(io.BytesIO(gzip.open(p).read()), columns=["game_id", "game_date"], use_threads=False).to_pydict()
    for g, d in zip(t["game_id"], t["game_date"]):
        if d and str(d)[:10] > CUTOFF:
            late.add(str(g))
print("games dated after cutoff:", len(late))

KEEP = ["game_id", "id", "sequenceNumber", "period", "clock.minutes", "clock.seconds", "start.shortDownDistanceText", "end.shortDownDistanceText",
        "scoringType.displayName", "pointAfterAttempt.id", "pointAfterAttempt.text", "pointAfterAttempt.abbreviation", "pointAfterAttempt.value",
        "teamParticipants", "priority", "homeTimeoutCalled", "awayTimeoutCalled", "start.homeTeamTimeouts", "start.awayTeamTimeouts",
        "end.homeTeamTimeouts", "end.awayTeamTimeouts", "status_type_completed", "seasonType", "season_type_id", "homeFinalScore", "awayFinalScore",
        "homeTeamMascot", "awayTeamMascot", "homeTeamAbbrev", "awayTeamAbbrev", "homeTeamNameAlt", "awayTeamNameAlt"]
fs = sorted(glob.glob(os.path.join(RAW, P + "cfbfastR-cfb-data_main_cfb_pbp_parquet_play_by_play_*.parquet.gz")))
w = arrow_to_tables(DATA, "cfb_plays_extra", fs, keep_cols=KEEP, extra_cols={p: prov(p) for p in fs}, drop_where=("game_id", late))
print("cfb_plays_extra rows:", getattr(w, "rows", "?"), "cols:", len(w.columns))
print(w.columns)
