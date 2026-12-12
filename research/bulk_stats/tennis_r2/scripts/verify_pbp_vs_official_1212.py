"""Sackmann point-by-point aces (sum of P1Ace/P2Ace) vs US Open official feed t_ace, singles 2022-2024, joined on year + both last names (offline)."""
import csv, gzip, glob, re, unicodedata, collections
csv.field_size_limit(10**9)
def nz(x): return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode().lower())
def rd(p): return csv.DictReader(gzip.open(p, "rt", newline="")) if p.endswith(".gz") else csv.DictReader(open(p, newline=""))
off = {}
for m in rd("data/usopen_archive_matches.csv"):
    if m["event_name"] in ("Men's Singles", "Women's Singles"): off[(m["year"], frozenset((nz(m["team1_last_name"]), nz(m["team2_last_name"]))))] = (m["match_id"], nz(m["team1_last_name"]))
ace = {(r["match_id"], r["year"], r["team_no"]): r["value"] for f in glob.glob("data/usopen_archive_match_stats_part*.csv.gz") for r in rd(f) if r["scope"] == "match" and r["stat"] == "t_ace"}
c = collections.Counter()
for m in rd("data/sackmann_slam_matches.csv.gz"):
    if m["slam"] != "usopen" or m["event"] != "singles" or m["year"] not in ("2022", "2023", "2024"): continue
    k = (m["year"], frozenset((nz(m["player1"].split()[-1]), nz(m["player2"].split()[-1]))))
    o = off.get(k)
    if not o: c["no_official_match"] += 1; continue
    f = f"data/sackmann_slam_points_{m['year']}_usopen_singles.csv.gz"
    c["matched"] += 1
    c.setdefault("_files", f)
pts = collections.defaultdict(lambda: [0, 0])
for y in ("2022", "2023", "2024"):
    for p in rd(f"data/sackmann_slam_points_{y}_usopen_singles.csv.gz"):
        pts[(y, p["match_id"])][0] += p["P1Ace"] == "1"; pts[(y, p["match_id"])][1] += p["P2Ace"] == "1"
res = collections.Counter()
for m in rd("data/sackmann_slam_matches.csv.gz"):
    if m["slam"] != "usopen" or m["event"] != "singles" or m["year"] not in ("2022", "2023", "2024"): continue
    k = (m["year"], frozenset((nz(m["player1"].split()[-1]), nz(m["player2"].split()[-1]))))
    o = off.get(k)
    if not o or (m["year"], m["match_id"]) not in pts: res["not_compared"] += 1; continue
    a1, a2 = pts[(m["year"], m["match_id"])]
    off1 = ace.get((o[0], m["year"], "1")); off2 = ace.get((o[0], m["year"], "2"))
    if not off1 or not off2: res["no_official_ace"] += 1; continue
    p1_is_t1 = nz(m["player1"].split()[-1]) == o[1]
    exp = (int(off1), int(off2)) if p1_is_t1 else (int(off2), int(off1))
    res["compared"] += 1; res["equal" if (a1, a2) == exp else "differ"] += 1
print(dict(res))
