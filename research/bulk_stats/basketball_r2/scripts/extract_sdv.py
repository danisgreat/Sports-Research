"""Offline: sportsdataverse parquet mirrors in raw/sdv/ (source_type=workaround; provider/licence per SOURCE_INDEX.csv) -> data/sdv_*.csv(.gz).
  ESPN via hoopR-nba-data (nba), wehoop-wnba-data (wnba), hoopR-mbb-data (mbb = men's college, ESPN):
      schedules, team_box, player_box, game_rosters, officials, standings, team_season_stats, player_season_stats, rosters (2025+ only; earlier 404)
      play-by-play for nba and wnba only, core columns (ESPN play fields as given; the package's lag/lead/seconds-remaining helper columns omitted)
  NBA Stats via hoopR-nba-stats-data: nbastats_schedules, nbastats_lineups (season lineup aggregates as published by stats.nba.com)
  NCAA via ncaa-mbb-hoops-data: ncaa_mbb schedule, team_box, player_box, rosters
12 Dec 2026 additions: sdv_mbb_plays (ESPN men's college play-by-play, same core columns as nba / wnba plays), sdv_ncaa_mbb_plays (NCAA play-by-play: only the
source-stated columns: score, period, clock, event team and the event text), sdv_ncaa_mbb_shots (NCAA shot locations: x, y, made, point value, shooter; the package's
dist_ft / shot_zone are computed from x, y and are not tabled). Files are cut into parts of at most ~36 MB.
Not tabled (kept in raw/, see README): nba / wnba / mbb shots (ESPN shooting plays, a subset of the plays tables), ncaa_mbb lineups (stints built by the package, not a
source table), the package's parsed / derived play columns (is_* flags, shot_family, possession numbers, seconds-remaining helpers, on-floor players).
404 stub files are skipped.
Dropped by name: odds / prediction-like columns (e.g. pregame_home_prob) and display-only columns (logo, colour, headshot / href links).
Rows of games dated after 2026-12-09 are dropped. Season keys are the season end year. Run: python3 -I scripts/extract_sdv.py"""
import csv, gzip, io, os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import arrow_to_tables, load_receipts, CUTOFF
import pyarrow.parquet as pq

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw", "sdv"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
SI = {}
with open(os.path.join(ROOT, "SOURCE_INDEX.csv"), newline="") as f:
    for r in csv.DictReader(f):
        SI[r["raw_path"]] = r
DISPLAY = re.compile(r"logo|color|colour|headshot|href", re.I)
ONLY = sys.argv[1:]


def files(rel):
    out = []
    for p in sorted(glob.glob(os.path.join(RAW, rel, "*.parquet.gz"))):
        if os.path.relpath(p, ROOT) not in REC:
            continue
        with gzip.open(p) as f:
            if f.read(4) != b"PAR1":
                continue
        out.append(p)
    return out


def prov(p):
    rp = os.path.relpath(p, ROOT)
    url, ts = REC.get(rp, ("", ""))
    si = SI.get(rp, {})
    return [("source_type", "workaround"), ("original_provider", si.get("original_provider", "")), ("mirror_repo", si.get("mirror_repo", "")),
            ("licence", (si.get("licence") or "").split("\n")[0][:80]), ("source_url", url), ("retrieved_at", ts)]


def cols_of(fs):
    cols = []
    for p in fs:
        for c in pq.ParquetFile(io.BytesIO(gzip.open(p).read())).schema_arrow.names:
            if c not in cols:
                cols.append(c)
    return cols


def late_ids(rel, idcol, datecols):
    late, sched = set(), {}
    for p in files(rel):
        t = pq.read_table(io.BytesIO(gzip.open(p).read()), use_threads=False).to_pydict()
        for i, g in enumerate(t[idcol]):
            d = ""
            for c in datecols:
                if c in t and t[c][i] not in (None, ""):
                    d = str(t[c][i])[:10]
                    break
            if d > CUTOFF:
                late.add(str(g))
            else:
                sched[str(g)] = {k: t[k][i] for k in t}
    return late, sched


PBP_CORE = ["game_id", "season", "season_type", "game_date", "game_play_number", "id", "sequence_number", "period_number", "period_display_value",
            "clock_display_value", "wallclock", "type_id", "type_text", "type_abbreviation", "text", "short_description", "team_id", "scoring_play",
            "score_value", "shooting_play", "points_attempted", "away_score", "home_score", "athlete_id_1", "athlete_name_1", "athlete_id_2",
            "athlete_name_2", "athlete_id_3", "athlete_name_3", "coordinate_x_raw", "coordinate_y_raw", "home_team_id", "away_team_id"]
DATES = ("game_date", "date", "start_date")
summary = {}


def build(name, rel, late, keep=None):
    if ONLY and name not in ONLY:
        return
    fs = files(rel)
    if not fs:
        print("  (no files)", name)
        return
    drop = [c for c in cols_of(fs) if DISPLAY.search(c)]
    w = arrow_to_tables(DATA, name, fs, date_cols=DATES, extra_cols={p: prov(p) for p in fs}, keep_cols=keep, drop_cols=drop,
                        drop_where=("game_id", late))
    summary[name] = w


for lg in ("nba", "wnba", "mbb"):
    late, sched = late_ids(f"{lg}/schedules", "id", ("date", "start_date", "game_date"))
    print(lg, "schedule games after cutoff:", len(late))
    # schedules use 'id' for the game id
    if not ONLY or f"sdv_{lg}_schedules" in ONLY:
        fs = files(f"{lg}/schedules")
        drop = [c for c in cols_of(fs) if DISPLAY.search(c)]
        summary[f"sdv_{lg}_schedules"] = arrow_to_tables(DATA, f"sdv_{lg}_schedules", fs, date_cols=("date", "start_date", "game_date"),
                                                         extra_cols={p: prov(p) for p in fs}, drop_cols=drop)
    for ds in ("team_box", "player_box", "game_rosters", "officials", "standings", "team_season_stats", "player_season_stats", "rosters"):
        build(f"sdv_{lg}_{ds}", f"{lg}/{ds}", late)
    if lg in ("nba", "wnba", "mbb"):
        build(f"sdv_{lg}_plays", f"{lg}/pbp", late, keep=PBP_CORE)
    # checks: completed games per season vs team_box games; team_box points vs schedule score
    if not ONLY:
        comp = collections.Counter()
        for g, v in sched.items():
            if v.get("status_type_completed"):
                comp[v.get("season")] += 1
        tb = collections.defaultdict(dict)
        for p in files(f"{lg}/team_box"):
            t = pq.read_table(io.BytesIO(gzip.open(p).read()), columns=["game_id", "season", "team_id", "team_score"], use_threads=False).to_pydict()
            for g, s_, tm, sc in zip(t["game_id"], t["season"], t["team_id"], t["team_score"]):
                tb[str(g)][str(tm)] = (s_, sc)
        tbs = collections.Counter(next(iter(v.values()))[0] for g, v in tb.items() if g not in late)
        mis = n = 0
        for g, v in sched.items():
            if g in tb and v.get("status_type_completed"):
                n += 1
                h, a = tb[g].get(str(v.get("home_id"))), tb[g].get(str(v.get("away_id")))
                if h is None or a is None or str(h[1]) != str(v.get("home_score")) or str(a[1]) != str(v.get("away_score")):
                    mis += 1
        print(f"CHECK {lg}: completed schedule games per season {dict(sorted(comp.items()))}")
        print(f"CHECK {lg}: games with team_box rows per season {dict(sorted(tbs.items()))}")
        print(f"CHECK {lg}: team_box score vs schedule score: {n} games compared, {mis} differ")
        pb = collections.defaultdict(float)
        for p in files(f"{lg}/player_box"):
            t = pq.read_table(io.BytesIO(gzip.open(p).read()), columns=["game_id", "team_id", "points"], use_threads=False).to_pydict()
            for g, tm, pt in zip(t["game_id"], t["team_id"], t["points"]):
                pb[(str(g), str(tm))] += float(pt or 0)
        mis2 = n2 = 0
        for g, v in tb.items():
            for tm, (s_, sc) in v.items():
                if (g, tm) in pb and sc is not None:
                    n2 += 1
                    if abs(pb[(g, tm)] - float(sc)) > 0.01:
                        mis2 += 1
        print(f"CHECK {lg}: player points summed vs team score: {n2} team-games, {mis2} differ")

late_n, sched_n = late_ids("nbastats/schedules", "game_id", ("game_date",))
build("sdv_nbastats_schedules", "nbastats/schedules", late_n)
build("sdv_nbastats_lineups", "nbastats/lineups", set())
late_c, sched_c = late_ids("ncaa_mbb/schedule", "contest_id", ("game_date",))
NCAA_PBP_KEEP = ["season", "contest_id", "espn_game_id", "game_date", "home", "away", "period", "clock", "home_score", "away_score", "event_team", "event_description",
                 "home_ncaa_team_id", "home_espn_team_id", "away_ncaa_team_id", "away_espn_team_id", "event_team_ncaa_team_id", "event_team_espn_team_id"]
NCAA_SHOTS_KEEP = ["season", "contest_id", "espn_game_id", "team_id", "ncaa_team_id", "espn_team_id", "shooter_id", "shooter_player_id", "shooter_clean_name", "shot_x", "shot_y",
                   "shot_type", "made", "point_value", "period", "sec_left", "source"]
for ds, nm in (("schedule", "sdv_ncaa_mbb_schedule"), ("team_box", "sdv_ncaa_mbb_team_box"), ("player_box", "sdv_ncaa_mbb_player_box"),
               ("rosters", "sdv_ncaa_mbb_rosters"), ("pbp", "sdv_ncaa_mbb_plays"), ("shots", "sdv_ncaa_mbb_shots")):
    if ONLY and nm not in ONLY:
        continue
    fs = files(f"ncaa_mbb/{ds}")
    drop = [c for c in cols_of(fs) if DISPLAY.search(c)]
    idc = "contest_id" if "contest_id" in cols_of(fs) else "game_id"
    keep = NCAA_PBP_KEEP if ds == "pbp" else (NCAA_SHOTS_KEEP if ds == "shots" else None)
    summary[nm] = arrow_to_tables(DATA, nm, fs, date_cols=DATES, extra_cols={p: prov(p) for p in fs}, keep_cols=keep, drop_cols=drop, drop_where=(idc, late_c))
