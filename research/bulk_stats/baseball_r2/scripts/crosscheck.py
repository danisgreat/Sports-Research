"""Cross-check MLB regular-season results: statsapi schedule vs Retrosheet game logs (date + away score + home score multiset per date)."""
import csv, gzip, collections, os, sys, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
def opn(n):
    p = os.path.join(D, n)
    return gzip.open(p + ".gz", "rt", encoding="utf-8") if os.path.exists(p + ".gz") else open(p, encoding="utf-8")
sa = collections.defaultdict(collections.Counter); rs = collections.defaultdict(collections.Counter)
for r in csv.DictReader(opn("games.csv")):
    if r["competition"] == "MLB" and r["game_type"] == "R" and r["status"] == "Final" and r["detailed_state"] not in ("Postponed", "Cancelled") and r["away_score"] != "":
        sa[r["season"]][(r["game_date_local"], int(r["away_score"]), int(r["home_score"]))] += 1
for r in csv.DictReader(opn("retrosheet_gamelog.csv")):
    d = r["date"]; d = f"{d[:4]}-{d[4:6]}-{d[6:]}"
    rs[r["season"]][(d, int(r["visitor_score"]), int(r["home_score"]))] += 1
out = []
for s in sorted(rs):
    a, b = sa.get(s, collections.Counter()), rs[s]
    common = sum((a & b).values())
    out.append({"season": s, "retrosheet_games": sum(b.values()), "statsapi_final_regular": sum(a.values()), "matched_on_date_and_score": common,
                "retrosheet_only": sum((b - a).values()), "statsapi_only": sum((a - b).values())})
_f = open(os.path.join(D, "crosscheck_statsapi_vs_retrosheet.csv.tmp"), "w", newline=""); w = csv.DictWriter(_f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out); _f.close(); os.replace(os.path.join(D, "crosscheck_statsapi_vs_retrosheet.csv.tmp"), os.path.join(D, "crosscheck_statsapi_vs_retrosheet.csv"))
print(json.dumps(out, indent=1))
