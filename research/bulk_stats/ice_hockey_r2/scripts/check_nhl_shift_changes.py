"""Checks for data/nhl_shift_changes_part*.csv.gz (12 Dec 2026), offline. Run: python3 -I scripts/check_nhl_shift_changes.py"""
import csv, glob, gzip, io, os, random, collections
import pyarrow.parquet as pq
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
P = os.path.join(RAW, "raw.githubusercontent.com_sportsdataverse_fastRhockey-nhl-data_main_nhl_")
rows = []
for f in sorted(glob.glob(os.path.join(DATA, "nhl_shift_changes_part*.csv.gz"))):
    rows += list(csv.DictReader(gzip.open(f, "rt", encoding="utf-8", newline="")))
print("rows", len(rows))
# (a) in the mirror's full play-by-play the CHANGE rows carry game_id = null (that is why the shifts file is used); per season file, all-rows counts:
#     CHANGE rows in full pbp == rows of the shifts file, and non-CHANGE rows in full pbp == rows of the lite pbp (before the date cutoff is applied)
tot = {}
for yr in range(2022, 2028):
    def rd(ds, stem, cols):
        return pq.read_table(io.BytesIO(gzip.open(f"{P}{ds}_parquet_{stem}_{yr}.parquet.gz").read()), columns=cols).to_pydict()
    full = rd("pbp", "play_by_play", ["game_id", "event_type"]); lite = rd("pbp_lite", "play_by_play_lite", ["game_id"]); sh = rd("shifts", "shifts", ["game_id"])
    nchg = sum(1 for e in full["event_type"] if e == "CHANGE"); noth = len(full["event_type"]) - nchg
    nchg_null = sum(1 for g, e in zip(full["game_id"], full["event_type"]) if e == "CHANGE" and g is None)
    tot[yr] = dict(full_CHANGE=nchg, CHANGE_with_null_game_id=nchg_null, shifts_file=len(sh["game_id"]), full_other=noth, lite=len(lite["game_id"]), ok=(nchg == len(sh["game_id"]) and noth == len(lite["game_id"])))
print("CHECK full pbp CHANGE rows == shifts rows, full non-CHANGE rows == lite rows, per season key:", tot)
# (b) counts: num_on equals number of ids in ids_on; num_off equals ids_off count (ids_off '0' = none)
bad_on = bad_off = 0
for r in rows:
    ids_on = [x for x in r["ids_on"].split(", ") if x]
    if r["num_on"] != "" and int(r["num_on"]) != len(ids_on): bad_on += 1
    if r["num_off"] != "":
        ids_off = [x for x in r["ids_off"].split(", ") if x and x != "0"]
        if int(r["num_off"]) != len(ids_off): bad_off += 1
print("CHECK num_on == len(ids_on): mismatches", bad_on, "| num_off == len(ids_off): mismatches", bad_off)
# (c) players on the ice are on that game's roster
ros = collections.defaultdict(set)
for f in sorted(glob.glob(os.path.join(DATA, "nhl_game_rosters.csv*"))):
    for r in csv.DictReader(gzip.open(f, "rt", encoding="utf-8", newline="") if f.endswith("gz") else open(f, encoding="utf-8", newline="")):
        ros[r["game_id"]].add(r["player_id"])
miss = collections.Counter()
for r in rows:
    for x in r["ids_on"].split(", ") + r["ids_off"].split(", "):
        if x and x != "0" and x not in ros[r["game_id"]]: miss[r["game_id"]] += 1
print("CHECK shift-change player ids not on the game roster table: rows", sum(miss.values()), "in games", len(miss), list(miss.items())[:5])
# (d) 20 random rows vs raw parquet
random.seed(20261212)
samp = random.sample(rows, 20); ok = 0
cache = {}
for r in samp:
    yr = {"20222023": 2023, "20232024": 2024, "20242025": 2025, "20252026": 2026, "20262027": 2027, "20212022": 2022}[r["season"]]
    if yr not in cache:
        cache[yr] = pq.read_table(io.BytesIO(gzip.open(f"{P}shifts_parquet_shifts_{yr}.parquet.gz").read())).to_pylist()
    hit = [x for x in cache[yr] if str(x["game_id"]) == r["game_id"] and x["event_team"] == r["event_team"] and x["period"] == int(r["period"]) and x["game_seconds"] == int(r["game_seconds"]) and x["ids_on"] == r["ids_on"] and str(x["ids_off"]) == r["ids_off"]]
    ok += bool(hit) and hit[0]["players_on"] == r["players_on"] and str(hit[0]["num_on"] if hit[0]["num_on"] is not None else "") == r["num_on"]
print("SPOT-CHECK 20 random table rows found in raw parquet with identical values:", ok, "/ 20")
