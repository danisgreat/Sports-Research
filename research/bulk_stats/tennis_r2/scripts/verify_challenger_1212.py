"""Cross-check ATP Challenger: TML site challenger tables vs Sackmann mirror qual_chall tables (tourney_level C), joined on names + round + tourney_date within the week."""
import csv, gzip, collections, os, re, unicodedata, datetime
csv.field_size_limit(10**9)
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = R + "/data"
def rd(p): return csv.DictReader(gzip.open(p, "rt", encoding="utf-8", newline=""))
def nz(x): return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode().lower())
def dt(s): return datetime.datetime.strptime(s, "%Y%m%d")
tot = collections.Counter(); dk = collections.Counter()
for y in range(2021, 2027):
    sk = collections.defaultdict(list)
    for r in rd(f"{D}/sackmann_atp_qual_chall_{y}.csv.gz"):
        if r["tourney_level"] == "C": sk[(nz(r["winner_name"]), nz(r["loser_name"]))].append(r)
    for t in rd(f"{D}/tml_site_challenger_{y}.csv.gz"):
        tot["tml_rows"] += 1
        c = [r for r in sk.get((nz(t["winner_name"]), nz(t["loser_name"])), []) if abs((dt(r["tourney_date"]) - dt(t["tourney_date"])).days) <= 10 and r["round"] == t["round"]]
        if len(c) != 1: tot["no_unique_match"] += 1; continue
        r = c[0]
        if not t["w_svpt"] or not r["w_svpt"]: tot["one_side_no_stats"] += 1; continue
        d = [k for k in ("w_ace", "w_df", "w_svpt", "w_1stIn", "w_1stWon", "w_2ndWon", "l_ace", "l_df", "l_svpt", "l_1stIn", "l_1stWon", "l_2ndWon") if r[k] != t[k]]
        tot["compared"] += 1
        if d: tot["differ"] += 1; dk.update(d)
print(dict(tot), dict(dk))
