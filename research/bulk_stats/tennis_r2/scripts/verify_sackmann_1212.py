"""Checks on the Sackmann mirror tables: slam point-by-point internal consistency and ATP-level agreement with the TML site tables."""
import csv, gzip, glob, os, collections, re, unicodedata, random
csv.field_size_limit(10**9)
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = R + "/data"
def rd(p): return csv.DictReader(gzip.open(p, "rt", encoding="utf-8", newline=""))
mt = {(r["slam"], r["year"], r["event"], r["match_id"]): r for r in rd(D + "/sackmann_slam_matches.csv.gz")}
tot = collections.Counter(); bad = []
for f in sorted(glob.glob(D + "/sackmann_slam_points_*.csv.gz")):
    per = collections.defaultdict(list)
    for p in rd(f): per[(p["slam"], p["year"], p["event"], p["match_id"])].append(p)
    for k, pts in per.items():
        tot["matches_with_points"] += 1
        m = mt.get(k)
        if not m: tot["points_without_match_row"] += 1; continue
        pts.sort(key=lambda x: int(x["PointNumber"]) if x["PointNumber"].isdigit() else 0)
        # sets won by each side from SetWinner marks
        sw = collections.Counter(p["SetWinner"] for p in pts if p["SetWinner"] in ("1", "2"))
        # point counters: aces by player in points vs final P1Ace column running total
        last = pts[-1]
        a1 = sum(1 for p in pts if p["PointWinner"] == "1"); a2 = sum(1 for p in pts if p["PointWinner"] == "2")
        try:
            if int(last["P1PointsWon"]) == a1 and int(last["P2PointsWon"]) == a2: tot["pointswon_running_total_eq_count"] += 1
            else: tot["pointswon_mismatch"] += 1; bad.append(k)
        except ValueError: tot["pointswon_unparsed"] += 1
        # winner flag vs sets
        if sw and m["winner"] in ("1", "2"):
            tot["winner_checked"] += 1
            if sw["1"] != sw["2"] and (sw["1"] > sw["2"]) != (m["winner"] == "1"): tot["winner_vs_sets_mismatch"] += 1
        # match_id of matches with no points
for k in mt:
    pass
print(dict(tot), bad[:5])
mids_pts = set()
for f in glob.glob(D + "/sackmann_slam_points_*.csv.gz"):
    for p in rd(f): mids_pts.add((p["slam"], p["year"], p["event"], p["match_id"]))
print("matches rows", len(mt), "with points", len(set(mt) & mids_pts))
# ATP tour: Sackmann mirror vs TML site, 2021-2025
def nz(x): return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode().lower())
site = collections.defaultdict(list)
for y in range(2021, 2026):
    for r in rd(f"{D}/tml_site_atp_{y}.csv.gz"): site[(nz(r["winner_name"]), nz(r["loser_name"]), r["round"], r["tourney_date"])].append(r)
same = diff = miss = 0; dk = collections.Counter()
for y in range(2021, 2026):
    for r in rd(f"{D}/sackmann_atp_{y}.csv.gz"):
        c = site.get((nz(r["winner_name"]), nz(r["loser_name"]), r["round"], r["tourney_date"]))
        if not c: miss += 1; continue
        t = c[0]
        if not r["w_svpt"] and not t["w_svpt"]: continue
        d = [k for k in ("w_ace", "w_df", "w_svpt", "w_1stIn", "w_1stWon", "w_2ndWon", "l_ace", "l_df", "l_svpt") if r[k] != t[k]]
        if d: diff += 1; dk.update(d)
        else: same += 1
print("ATP 2021-25 Sackmann mirror vs TML site (same names, round, week): identical stats", same, "differ", diff, "not found", miss, dict(dk))
# stat fill of new families
for fam in ("atp_qual_chall", "atp_futures", "wta_qual_itf", "atp", "wta"):
    for y in range(2021, 2027):
        n = s = 0
        for r in rd(f"{D}/sackmann_{fam}_{y}.csv.gz"):
            n += 1; s += bool(r["w_svpt"])
        print(fam, y, "rows", n, "with serve stats", s, f"{100*s/max(n,1):.0f}%")
