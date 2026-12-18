"""Offline: sportsdataverse cfbfastR mirror files in raw/ (ESPN / CollegeFootballData data as committed by the mirror; source_type=workaround)
-> data/cfb_*.csv(.gz). Seasons 2021-2026 (2026 re-read 10 Dec). Values as recorded; columns whose NAME looks like odds / betting / prediction /
recommendation are dropped by name. Play-by-play keeps a core column set only (ESPN play fields + the mirror's own EPA / WP columns as given);
the ~520 other cfbfastR model / helper columns are omitted. Rows of games dated after 2026-12-09 are dropped.
Run: python3 -I scripts/extract_cfbfastr.py"""
import csv, gzip, os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, banned, arrow_to_tables, CUTOFF

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
WK = {}
with open(os.path.join(ROOT, "WORKAROUND_FILES.csv"), newline="") as f:
    for r in csv.DictReader(f):
        WK[r["raw_path"]] = r
P = "raw.githubusercontent.com_sportsdataverse_"


def files(pat):
    return sorted(glob.glob(os.path.join(RAW, P + pat)))


def prov(path):
    rp = "raw/" + os.path.basename(path)
    url, ts = REC.get(rp, ("", ""))
    w = WK.get(rp, {})
    return [("source_type", "workaround"), ("original_provider", w.get("original_provider") or "ESPN (via SportsDataverse cfbfastR)"),
            ("source_url", url or w.get("mirror_url", "")), ("retrieved_at", ts or w.get("retrieved_at", ""))]


# games dated after cutoff (from both schedule sources)
late = set()
sched_pq = files("cfbfastR-cfb-data_main_cfb_schedules_parquet_cfb_schedule_*.parquet.gz")
import io, pyarrow.parquet as pq
for p in sched_pq:
    t = pq.read_table(io.BytesIO(gzip.open(p).read()), columns=["game_id", "game_date"], use_threads=False).to_pydict()
    for g, d in zip(t["game_id"], t["game_date"]):
        if d and str(d)[:10] > CUTOFF:
            late.add(str(g))
print("games dated after cutoff:", len(late))
DW = ("game_id", late)

out = {}
out["cfb_schedules"] = arrow_to_tables(DATA, "cfb_schedules", sched_pq, date_cols=("game_date",), extra_cols={p: prov(p) for p in sched_pq})
for ds, stem, name in (("team_box", "team_box", "cfb_team_box"), ("player_box", "player_box", "cfb_player_box"),
                       ("linescores", "linescores", "cfb_linescores"), ("drives", "drives", "cfb_drives")):
    fs = files(f"cfbfastR-cfb-data_main_cfb_{ds}_parquet_{stem}_*.parquet.gz")
    out[name] = arrow_to_tables(DATA, name, fs, extra_cols={p: prov(p) for p in fs}, drop_where=DW)

PBP_CORE = ["season", "week", "season_type", "game_id", "id", "play_id", "game_play_number", "sequenceNumber", "period.number", "half",
            "clock.displayValue", "wallclock", "modified", "homeTeamId", "awayTeamId", "homeTeamName", "awayTeamName", "pos_team_id", "pos_team",
            "def_pos_team_id", "def_pos_team", "homeScore", "awayScore", "pos_team_score", "def_pos_team_score", "type.id", "type.text",
            "type.abbreviation", "text", "statYardage", "scoringPlay", "scoringType.name", "scoringType.abbreviation", "isPenalty", "isTurnover",
            "start.down", "start.distance", "start.yardLine", "start.yardsToEndzone", "start.team.id", "start.downDistanceText", "start.possessionText",
            "end.down", "end.distance", "end.yardLine", "end.yardsToEndzone", "end.team.id", "end.downDistanceText", "end.possessionText",
            "drive.id", "drive.result", "drive.displayResult", "down", "distance", "penalty_detail", "yds_penalty", "yds_rushed", "yds_receiving",
            "yds_sacked", "yds_punted", "yds_kickoff", "yds_fg", "passer_player_name", "passer_player_id", "rusher_player_name", "rusher_player_id",
            "receiver_player_name", "receiver_player_id", "EPA", "def_EPA", "wpa", "wp_before", "wp_after", "home_wp_before", "away_wp_before",
            "home_wp_after", "away_wp_after", "EP_start", "EP_end"]
fs = files("cfbfastR-cfb-data_main_cfb_pbp_parquet_play_by_play_*.parquet.gz")
out["cfb_plays"] = arrow_to_tables(DATA, "cfb_plays", fs, keep_cols=PBP_CORE, extra_cols={p: prov(p) for p in fs}, drop_where=DW)


def csv_concat(name, fs, date_col=None, id_col=None):
    hdr = []
    for p in fs:
        with gzip.open(p, "rt", encoding="utf-8", newline="") as fh:
            for h in next(csv.reader(fh)):
                if h not in hdr:
                    hdr.append(h)
    keep = [h for h in hdr if not banned(h)]
    dropped = [h for h in hdr if banned(h)]
    w = TableWriter(DATA, name, keep + [c for c, _ in prov(fs[0])])
    nd = 0
    for p in fs:
        pv = [v for _, v in prov(p)]
        with gzip.open(p, "rt", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if date_col and (r.get(date_col) or "")[:10] > CUTOFF:
                    nd += 1; continue
                if id_col and r.get(id_col) in late:
                    nd += 1; continue
                w.write([r.get(h, "") for h in keep] + pv)
    w.close()
    if dropped:
        print("    dropped columns:", dropped)
    if nd:
        print("    dropped rows after cutoff:", nd)
    return w


out["cfb_schedules_espn_flat"] = csv_concat("cfb_schedules_espn_flat", files("cfbfastR-cfb-raw_main_cfb_schedules_csv_cfb_schedule_*.csv.gz"), date_col="date")
out["cfb_player_play_stats_cfbd"] = csv_concat("cfb_player_play_stats_cfbd", files("cfbfastR-data_main_player_stats_csv_player_stats_*.csv.gz"), id_col="game_id")
out["cfb_rosters"] = csv_concat("cfb_rosters", files("cfbfastR-data_main_rosters_csv_cfb_rosters_*.csv.gz"))
out["cfb_games_in_data_repo"] = csv_concat("cfb_games_in_data_repo", files("cfbfastR-data_main_data_games_in_data_repo.csv.gz"), id_col="game_id")

# ---- sanity checks
import collections
sch = collections.defaultdict(dict)
for p in sched_pq:
    t = pq.read_table(io.BytesIO(gzip.open(p).read()), use_threads=False).to_pydict()
    for i, g in enumerate(t["game_id"]):
        sch[str(g)] = {k: t[k][i] for k in ("season", "home_id", "away_id", "home_score", "away_score", "status", "game_date")}
per_season = collections.Counter((v["season"]) for v in sch.values() if str(v["game_date"])[:10] <= CUTOFF)
print("CHECK schedule games per season (<= cutoff):", dict(sorted(per_season.items())))
# linescore sums vs schedule scores
ls = collections.defaultdict(float)
for p in files("cfbfastR-cfb-data_main_cfb_linescores_parquet_linescores_*.parquet.gz"):
    t = pq.read_table(io.BytesIO(gzip.open(p).read()), use_threads=False).to_pydict()
    for g, tm, v in zip(t["game_id"], t["team_id"], t["value"]):
        try:
            ls[(str(g), str(tm))] += float(v or 0)
        except ValueError:
            pass
mis = chk = 0
for g, v in sch.items():
    for side in ("home", "away"):
        k = (g, str(v[side + "_id"]))
        if k in ls and v[side + "_score"] is not None:
            chk += 1
            if abs(ls[k] - float(v[side + "_score"])) > 0.01:
                mis += 1
print(f"CHECK linescore period sum vs schedule score: {chk} team-games compared, {mis} mismatches")
tb = collections.Counter()
for p in files("cfbfastR-cfb-data_main_cfb_team_box_parquet_team_box_*.parquet.gz"):
    t = pq.read_table(io.BytesIO(gzip.open(p).read()), columns=["game_id", "season"], use_threads=False).to_pydict()
    for g, s_ in zip(t["game_id"], t["season"]):
        tb[s_] += 1
print("CHECK team_box rows per season (2 per game):", dict(sorted(tb.items())))
