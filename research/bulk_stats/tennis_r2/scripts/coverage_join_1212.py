"""Coverage check: round-one TennisExplorer ATP/WTA tour-level singles (tennis/data/matches.csv, status completed) vs the new TML-site tables.
Join (approximate, names): TE short surname must be a token run inside the TML full name, both players, date within TML tourney week -3..+17 days
or equal per-match dates. Counts only, writes data/coverage_tml_site_1212.csv."""
import csv, gzip, os, re, unicodedata, datetime, collections
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = R + "/data"
def nz(x): return re.sub(r"[^a-z ]", "", unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode().lower().replace("-", " ")).strip()
def d(s): return datetime.datetime.strptime(s, "%Y%m%d")
te = list(csv.DictReader(open(R + "/../tennis/data/matches.csv")))
out = []
for tour, fam in (("ATP", "atp"), ("WTA", "wta")):
    for y in range(2021, 2027):
        tml = list(csv.DictReader(gzip.open(f"{D}/tml_site_{fam}_{y}.csv.gz", "rt"))) + (list(csv.DictReader(gzip.open(f"{D}/tml_site_{fam}_{y+1}.csv.gz", "rt"))) if y < 2026 else [])
        idx = collections.defaultdict(list)
        for t in tml:
            idx[nz(t["winner_name"]).split(" ")[-1]].append(t)
        played = [m for m in te if m["tour"] == tour and m["season"] == str(y) and m["status"] == "completed"]
        n = hit = hit_stats = 0
        for m in played:
            n += 1
            w = nz(m["winner_name"]); l = nz(m["loser_name"])
            md = datetime.datetime.strptime(m["date"], "%Y-%m-%d")
            ok = None
            for t in idx.get(w.split(" ")[0], []) + idx.get(w.split(" ")[-1], []):
                if l.split(" ")[0] not in nz(t["loser_name"]) and l.split(" ")[-1] not in nz(t["loser_name"]): continue
                td = d(t["tourney_date"])
                if -4 <= (md - td).days <= 18: ok = t; break
            if ok: hit += 1; hit_stats += bool(ok["w_svpt"])
        out.append({"tour": tour, "season": y, "te_played_matches": n, "found_in_tml_site": hit, "with_serve_stats": hit_stats, "pct_with_stats": round(100 * hit_stats / max(n, 1), 1)})
        print(out[-1])
with open(D + "/coverage_tml_site_1212.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
