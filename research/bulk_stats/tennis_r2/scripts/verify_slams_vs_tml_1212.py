"""Cross-check: official-feed aces (US Open t_ace, Roland-Garros aces; singles main draws) vs TML site Grand Slam rows (ATP + WTA), joined on year + both last names."""
import csv, gzip, glob, re, unicodedata, collections
csv.field_size_limit(10**9)
def nz(x): return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode().lower())
def rd(p): return csv.DictReader(gzip.open(p, "rt", newline="")) if p.endswith(".gz") else csv.DictReader(open(p, newline=""))
rows = [r for fam in ("atp", "wta") for y in range(2021, 2027) for r in rd(f"data/tml_site_{fam}_{y}.csv.gz") if r["tourney_level"] == "G" and r["w_svpt"]]
def run(tag, mfile, sfiles, slamkey, acestat):
    val = {(r["match_id"], r["year"], r["team_no"]): r["value"] for f in sfiles for r in rd(f) if r["scope"] == "match" and r["stat"] == acestat}
    c = collections.Counter()
    for m in rd(mfile):
        if any(k in m["event_name"] for k in ("Doubles", "Qual", "Mixed")): continue
        l1, l2 = nz(m["team1_last_name"]), nz(m["team2_last_name"]); y = m["year"]
        cand = [r for r in rows if r["tourney_date"][:4] == y and slamkey in r["tourney_name"].lower() and
                ((nz(r["winner_name"]).endswith(l1) and nz(r["loser_name"]).endswith(l2)) or (nz(r["winner_name"]).endswith(l2) and nz(r["loser_name"]).endswith(l1)))]
        if len(cand) != 1: c["no_unique"] += 1; continue
        r = cand[0]; a1, a2 = val.get((m["match_id"], y, "1")), val.get((m["match_id"], y, "2"))
        g = lambda v: int(re.match(r"\d+", str(v)).group()) if v is not None and re.match(r"\d+", str(v)) else None
        a1, a2 = g(a1), g(a2)
        if a1 is None or a2 is None: c["no_ace_stat"] += 1; continue
        wa, la = (a1, a2) if nz(r["winner_name"]).endswith(l1) else (a2, a1)
        c["compared"] += 1; c["aces_equal" if (wa, la) == (int(r["w_ace"]), int(r["l_ace"])) else "aces_differ"] += 1
    print(tag, dict(c))
run("US Open vs TML site", "data/usopen_archive_matches.csv", sorted(glob.glob("data/usopen_archive_match_stats_part*.csv.gz")), "us open", "t_ace")
run("Roland-Garros vs TML site", "data/rolandgarros_archive_matches.csv", ["data/rolandgarros_archive_match_stats.csv.gz"], "roland", "aces")
