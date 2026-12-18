import csv, gzip, glob, os, collections
os.chdir("/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2")
names = collections.OrderedDict()
for p in sorted(glob.glob("data/*")):
    b = os.path.basename(p)
    if not any(k in b for k in ("retrosheet_csv", "milb_", "npb_farm", "npb_season", "npb_pa", "npb_batter_game", "kbo_", "gsa_", "big6_", "cuba_", "ncaa_", "statcast_extra", "statsapi_duplicate")): continue
    if "fangraphs" in b: continue
    base = b.split("_part")[0].split(".csv")[0]
    op = gzip.open if b.endswith(".gz") else open
    n = sum(1 for _ in op(p, "rt", encoding="utf-8", newline="")) - 1
    e = names.setdefault(base, [0, 0, 0]); e[0] += n; e[1] += os.path.getsize(p); e[2] += 1
for k, v in names.items(): print(f"{k}\t{v[0]}\t{v[1]/1e6:.1f} MB\t{v[2]} file(s)")
