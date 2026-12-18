"""Cross-check TML site WTA tables vs WTA official API match stats (aces, double faults, service points): join on (winner_id, loser_id) = API player ids and
match date within +-14 days of the TML tourney_date (round-robin/finals use per-match dates)."""
import unicodedata, re, csv, gzip, glob, os, collections, datetime, random, json
csv.field_size_limit(10**9)
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = R + "/data"
def rd(p): return csv.DictReader(gzip.open(p, "rt", encoding="utf-8", newline=""))
side = {}
for r in rd(D + "/wta_match_stats.csv.gz"):
    if r["set_num"] == "0" and r["draw_match_type"] == "S":
        side[(r["tournament_year"], r["tournament_group_id"], r["match_id"], r["side"])] = r
def nz(x): return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode().lower())
idx = collections.defaultdict(list)
for m in rd(D + "/wta_matches.csv.gz"):
    if m["draw_match_type"] != "S" or m["winner"] not in ("1", "2", "3", "4", "A", "B") : pass
    if m["draw_match_type"] != "S": continue
    a, b = m["player_id_a"], m["player_id_b"]
    # winner coding: in this feed 'winner' is the winning player slot number (1/3 = side A? 2/4 = side B?) -> decide by stats winner later
    m["_la"], m["_lb"] = nz(m["player_name_last_a"]), nz(m["player_name_last_b"])
    idx[frozenset((m["_la"], m["_lb"]))].append(m)
def tail(x): return x[-5:]
bylast = collections.defaultdict(list)
for ms in idx.values():
    for m in ms:
        bylast[tail(m["_la"])].append(m); bylast[tail(m["_lb"])].append(m)
lastkeys = {}
cmp = collections.Counter(); samples = []
for y in range(2021, 2027):
    for t in rd(f"{D}/tml_site_wta_{y}.csv.gz"):
        if not t["w_svpt"]: continue
        wn, ln = nz(t["winner_name"]), nz(t["loser_name"])
        cand = []
        for key, ms in idx.items():
            pass
        td = datetime.datetime.strptime(t["tourney_date"], "%Y%m%d")
        c = []
        for (la, lb) in ((wn, ln),):
            for key in lastkeys.get(wn[-6:], []):
                pass
        c = [m for m in bylast.get(tail(wn), []) if (tail(wn) in (tail(m["_la"]), tail(m["_lb"]))) and tail(ln) in (tail(m["_la"]), tail(m["_lb"])) and m["_la"] != m["_lb"]]
        c = [m for m in c if abs((datetime.datetime.fromisoformat(m["match_time_stamp"][:10]) - td).days) <= 21]
        if len(c) != 1: cmp["no_unique_api_match(%d)" % min(len(c), 2)] += 1; continue
        m = c[0]
        sa = side.get((m["tournament_year"], m["tournament_group_id"], m["match_id"], "A")); sb = side.get((m["tournament_year"], m["tournament_group_id"], m["match_id"], "B"))
        if not sa or not sb: cmp["api_without_stats"] += 1; continue
        w, l = (sa, sb) if tail(m["_la"]) == tail(wn) else (sb, sa)
        for nm, tv, av in (("w_ace", t["w_ace"], w["aces"]), ("w_df", t["w_df"], w["dblflt"]), ("w_svpt", t["w_svpt"], w["totservplayed"]),
                           ("l_ace", t["l_ace"], l["aces"]), ("l_df", t["l_df"], l["dblflt"]), ("l_svpt", t["l_svpt"], l["totservplayed"]),
                           ("w_1stIn", t["w_1stIn"], w["ptsplayed1stserv"]), ("w_1stWon", t["w_1stWon"], w["ptswon1stserv"])):
            cmp["compared"] += 1
            if tv == av: cmp["equal"] += 1
            else:
                cmp["differ_" + nm] += 1
                if abs(int(float(tv)) - int(float(av))) <= 2: cmp["within2"] += 1
        cmp["matches_compared"] += 1
print(dict(cmp))
