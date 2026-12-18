"""Row counts (csv-parsed) of the 12 Dec 2026 gap-fill tables. Run: python3 -I scripts/count_gap1212.py"""
import csv, glob, gzip, os, sys
csv.field_size_limit(10 ** 9)
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
pre = ("euroleague_", "bleague_box_games", "bleague_player_box", "bleague_team_box", "bleague_team_summary", "bleague_plays", "aba_", "acb_legacy_", "lba_", "sdv_wbb_", "sdv_ncaa_mbb_player_box_2026", "sdv_ncaa_mbb_schedule_2026", "gleague_2020_21_", "gleague_recheck_")
names = sorted({os.path.basename(f).split(".csv")[0].rsplit("_part", 1)[0] for f in glob.glob(D + "/*.csv*")})
for n in names:
    if not n.startswith(pre): continue
    fs = sorted(glob.glob(f"{D}/{n}.csv") + glob.glob(f"{D}/{n}.csv.gz") + glob.glob(f"{D}/{n}_part*.csv.gz"))
    c = 0
    for f in fs:
        o = gzip.open(f, "rt", encoding="utf-8", newline="") if f.endswith(".gz") else open(f, encoding="utf-8", newline="")
        c += sum(1 for _ in csv.reader(o)) - 1
    print(f"{n}\t{c}\t{len(fs)} file(s)\t{sum(os.path.getsize(f) for f in fs) / 1e6:.1f} MB")
