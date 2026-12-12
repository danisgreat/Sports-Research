"""Checks for tml_site tables: internal consistency + cross-check vs older TML GitHub extract (tml_matches.csv.gz) + vs WTA API (wta_match_stats)."""
import csv, gzip, glob, os, collections, io, sys, random
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = R + "/data"
csv.field_size_limit(10**9)
def rd(p):
    op = gzip.open if p.endswith(".gz") else open
    return list(csv.DictReader(op(p, "rt", encoding="utf-8", newline="")))
def iv(x):
    try: return int(float(x))
    except: return None
out = []
for fam in ("atp", "challenger", "wta", "atpquali"):
    n = bad = nostat = 0; kinds = collections.Counter()
    for f in sorted(glob.glob(f"{D}/tml_site_{fam}_20*.csv.gz")):
        for r in rd(f):
            n += 1
            v = {k: iv(r[k]) for k in ("w_svpt","w_1stIn","w_1stWon","w_2ndWon","w_bpSaved","w_bpFaced","w_ace","w_df","l_svpt","l_1stIn","l_1stWon","l_2ndWon","l_bpSaved","l_bpFaced","l_ace","l_df")}
            if v["w_svpt"] is None or v["l_svpt"] is None: nostat += 1; continue
            for p in "wl":
                s, i1, w1, w2, bs, bf, a, d = (v[p+"_"+k] for k in ("svpt","1stIn","1stWon","2ndWon","bpSaved","bpFaced","ace","df"))
                if None in (s, i1, w1, w2, bs, bf, a, d): kinds["null"] += 1; continue
                if i1 > s: kinds["1stIn>svpt"] += 1
                if w1 > i1: kinds["1stWon>1stIn"] += 1
                if w2 > s - i1: kinds["2ndWon>2nd pts"] += 1
                if bs > bf: kinds["bpSaved>bpFaced"] += 1
                if a > s: kinds["ace>svpt"] += 1
                if d > s - i1: kinds["df>2nd serves"] += 1
            # break points faced by one side cannot exceed points the other side won on return
            for p in "wl":
                bf, s_, a1, a2 = v[p+"_bpFaced"], v[p+"_svpt"], v[p+"_1stWon"], v[p+"_2ndWon"]
                if None not in (bf, s_, a1, a2) and bf > s_ - a1 - a2: kinds["bpFaced>points lost on own serve"] += 1
    out.append((fam, "rows", n, "no_stats", nostat, dict(kinds)))
for o in out: print(o)
# cross-check vs older TML GitHub extract (ATP tour 2021-2025)
old = {}
for r in rd(D + "/tml_matches.csv.gz"):
    old[(r["tourney_id"], r["winner_id"], r["loser_id"], r["round"])] = r
same = diff = missing = 0; diffs = collections.Counter(); samples = []
for y in range(2021, 2026):
    for r in rd(f"{D}/tml_site_atp_{y}.csv.gz"):
        o = old.get((r["tourney_id"], r["winner_id"], r["loser_id"], r["round"]))
        if not o: missing += 1; continue
        if not r["w_svpt"] and not o["w_svpt"]: same += 1; continue
        d = [k for k in ("w_ace","w_df","w_svpt","w_1stIn","w_1stWon","w_2ndWon","w_bpSaved","w_bpFaced","l_ace","l_df","l_svpt","l_1stIn","l_1stWon","l_2ndWon","l_bpSaved","l_bpFaced","minutes","score") if r[k] != o[k]]
        if d: diff += 1; diffs.update(d); samples.append((r["tourney_id"], r["winner_name"], r["loser_name"], d))
        else: same += 1
print("ATP 2021-25 site vs GitHub TML: identical", same, "differ", diff, "site-only (not in GitHub extract)", missing, dict(diffs)); print(samples[:3])
# vs WTA API (aces, dfs, svpt) joined on winner/loser ids + year
api = {}
for r in rd(D + "/wta_match_stats.csv.gz"):
    if r["set_num"] == "0" and r["draw_match_type"] == "S": api.setdefault((r["tournament_year"], r["match_id"]), {})[r["side"]] = r
am = {}
for r in rd(D + "/wta_matches.csv.gz"):
    am[(r["tournament_year"], r["match_id"])] = r
idx = collections.defaultdict(list)
for k, m in am.items():
    if m["draw_match_type"] != "S": continue
    pa, pb = m.get("player_id_a") or m.get("player_a_id"), m.get("player_id_b") or m.get("player_b_id")
    idx[frozenset((pa, pb))].append((k, m))
print("wta_matches columns sample:", [c for c in list(am.values())[0].keys() if "player" in c][:10])
