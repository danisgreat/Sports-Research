"""Offline: sportsdataverse/fastRhockey-nhl-data parquet files in raw/ (NHL api-web.nhle.com data as committed by the public mirror;
source_type=workaround; index data/WORKAROUND_FILES.csv) -> data/nhl_*.csv(.gz). Season key 2021 = 2020-21 (games 2021-01-13 .. 2021-07-07); fetched 12 Dec 2026 by scripts/gap1212/dl_nhl_mirror_2021_1212.py. New tables nhl2021_* (the nhl_* tables hold 2021-22 on).
Tabled: schedule, game_info, linescore, team_box, skater_box, goalie_box, game_rosters, officials, penalties, scoring, scratches, three_stars,
shots_by_period, plays (from play_by_play_lite). Not tabled (still in raw/): player_box (= skater_box + goalie_box), rosters (= game_rosters without
game_id), play_by_play (= lite + shift-change rows), shifts (size). Dropped by name: the mirror's model xG and coordinate helpers (xg, x_fixed,
y_fixed, shot_distance, shot_angle), media/headshot/video URLs, non-default translations (.cs/.de/.es/.fi/.sk/.sv/.fr), and anything odds-like.
Rows of games dated after 2026-12-09 are dropped. Run: python3 -I scripts/gap1212/extract_nhl2021_1212.py"""
import csv, gzip, io, os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from extract_common import arrow_to_tables, load_receipts, CUTOFF
import pyarrow.parquet as pq

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW, DATA = os.path.join(ROOT, "raw", "nhl_mirror_2021_1212"), os.path.join(ROOT, "data")
REC = load_receipts(RAW)
WK = {}
P = "raw.githubusercontent.com_sportsdataverse_fastRhockey-nhl-data_main_nhl_"
DROP_RE = re.compile(r"(^xg$|^x_fixed$|^y_fixed$|^shot_distance$|^shot_angle$|headshot|clip|replay|url$|\.(cs|de|es|fi|sk|sv|fr)$)", re.I)


def files(ds, stem):
    return sorted(glob.glob(os.path.join(RAW, f"{P}{ds}_parquet_{stem}_2021.parquet.clean.gz")))


def prov(p):
    rp = "raw/nhl_mirror_2021_1212/" + os.path.basename(p)
    w = WK.get(rp, {})
    url, ts = REC.get(rp, ("", ""))
    return [("source_type", "workaround"), ("original_provider", "NHL (api-web.nhle.com) via fastRhockey"), ("mirror_licence", "CC BY 4.0 (LICENSE of sportsdataverse/fastRhockey-nhl-data, read 2026-12-12; provider terms not covered)"),
            ("source_url", url), ("retrieved_at", ts)]


def read(p, cols=None):
    return pq.read_table(io.BytesIO(gzip.open(p).read()), columns=cols, use_threads=False).to_pydict()


late = set()
sched = {}
for p in files("schedules", "nhl_schedule"):
    t = read(p)
    for i, g in enumerate(t["game_id"]):
        if str(t["game_date"][i])[:10] > CUTOFF:
            late.add(str(g))
        else:
            sched[str(g)] = {k: t[k][i] for k in ("season", "game_type", "game_date", "home_team_abbr", "away_team_abbr", "home_score", "away_score", "game_state")}
print("schedule games after cutoff:", len(late))
DW = ("game_id", late)
SETS = [("schedules", "nhl_schedule", "nhl2021_schedule"), ("game_info", "game_info", "nhl2021_game_info"), ("linescore", "linescore", "nhl2021_linescore"),
        ("team_box", "team_box", "nhl2021_team_box"), ("skater_box", "skater_box", "nhl2021_skater_box"), ("goalie_box", "goalie_box", "nhl2021_goalie_box"),
        ("game_rosters", "game_rosters", "nhl2021_game_rosters"), ("officials", "officials", "nhl2021_officials"), ("penalties", "penalties", "nhl2021_penalties"),
        ("scoring", "scoring", "nhl2021_scoring"), ("scratches", "scratches", "nhl2021_scratches"), ("three_stars", "three_stars", "nhl2021_three_stars"),
        ("shots_by_period", "shots_by_period", "nhl2021_shots_by_period"), ("pbp_lite", "play_by_play_lite", "nhl2021_plays")]
# Extra tables (12 Dec 2026): the mirror's shifts file (line-change rows: players on / off the ice with ids, one row per change per team; 17 columns,
# ~4 M rows) was not tabled before. New tables are written in parts under 38 MB. Modes: no argument = every table; "extra" = only SETS_EXTRA; "checks" = checks only.
SETS_EXTRA = [("shifts", "shifts", "nhl2021_shift_changes")]
import extract_common
mode = sys.argv[1:]
todo = [] if mode == ["checks"] else (SETS_EXTRA if mode == ["extra"] else SETS + SETS_EXTRA)
for ds, stem, name in todo:
    extract_common.PART_LIMIT = 30_000_000
    fs = files(ds, stem)
    cols = []
    for p in fs:
        for c in pq.ParquetFile(io.BytesIO(gzip.open(p).read())).schema_arrow.names:
            if c not in cols:
                cols.append(c)
    drop = [c for c in cols if DROP_RE.search(c)]
    arrow_to_tables(DATA, name, fs, date_cols=("game_date",), extra_cols={p: prov(p) for p in fs}, drop_cols=drop, drop_where=DW)

# ---- checks
per = collections.Counter((v["season"], v["game_type"]) for v in sched.values() if v["game_state"] in ("OFF", "FINAL"))
print("CHECK completed schedule games per season / game_type (R=regular, P=playoffs):", dict(sorted(per.items())))
tb = collections.defaultdict(dict)
for p in files("team_box", "team_box"):
    t = read(p, ["game_id", "home_away", "goals"])
    for g, ha, gl in zip(t["game_id"], t["home_away"], t["goals"]):
        tb[str(g)][ha] = gl
sk = collections.Counter()
for p in files("skater_box", "skater_box"):
    t = read(p, ["game_id", "home_away", "goals"])
    for g, ha, gl in zip(t["game_id"], t["home_away"], t["goals"]):
        sk[(str(g), ha)] += gl or 0
mis_s = mis_k = n = 0
shootout = set()   # the mirror's linescore.has_shootout is FALSE even for shoot-out games, so use scoring rows with period_type SO
for p in files("scoring", "scoring"):
    t = read(p, ["game_id", "period_type"])
    shootout |= {str(g) for g, pt in zip(t["game_id"], t["period_type"]) if pt == "SO"}
print("shoot-out games (scoring period_type SO):", len(shootout))
for g, v in sched.items():
    if g in tb and v["game_state"] in ("OFF", "FINAL"):
        n += 1
        if (tb[g].get("home"), tb[g].get("away")) != (v["home_score"], v["away_score"]):
            mis_s += 1
        if g not in shootout and (sk[(g, "home")], sk[(g, "away")]) != (tb[g].get("home"), tb[g].get("away")):
            mis_k += 1
print(f"CHECK team_box goals vs schedule score: {n} games, {mis_s} differ")
print(f"CHECK skater goals summed vs team goals (non-shoot-out games): {mis_k} differ")
miss = [g for g, v in sched.items() if v["game_state"] in ("OFF", "FINAL") and g not in tb]
print("CHECK completed schedule games with no team_box rows:", len(miss), miss[:5])
