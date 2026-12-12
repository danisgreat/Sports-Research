"""Final games with a schedule row vs feeds saved, per competition/season/game-type group. Offline; writes data/feed_gaps.csv (no, prints + feed_gap_games.csv in audit/)."""
import csv, json, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
from dl_statsapi import COMPS, months, sched_url, feed_url, not_found_urls
games = {}
for comp, (sport, leagues) in COMPS.items():
    for a, b in months():
        u = sched_url(sport, leagues, a, b, comp)
        if not common.have(u): continue
        for dd in json.loads(common.read_raw(u)).get("dates", []):
            for g in dd["games"]:
                games.setdefault((comp, g["gamePk"]), []).append(g)
nf = not_found_urls()
def grp(gt): return "regular" if gt in ("R", "") else ("postseason" if gt in ("F", "D", "L", "W", "C", "P") else ("exhibition_spring" if gt in ("S", "E") else "other_" + str(gt)))
rows = collections.defaultdict(lambda: collections.Counter()); missing = []
for (comp, pk), gl in games.items():
    # a suspended game appears on two days; the final row is the one that counts
    fin = [g for g in gl if g["status"]["abstractGameState"] == "Final" and g["status"]["detailedState"] not in ("Postponed", "Cancelled")]
    if not fin: continue
    g = fin[-1]; k = (comp, g.get("season"), grp(g.get("gameType")))
    rows[k]["final_games"] += 1
    u = feed_url(pk)
    if common.have(u): rows[k]["feed_saved"] += 1
    else:
        rows[k]["feed_missing"] += 1; rows[k]["feed_404"] += (u in nf)
        missing.append((comp, g.get("season"), pk, g.get("gameType"), g.get("officialDate"), g["status"]["detailedState"], "404" if u in nf else "not_downloaded"))
os.makedirs(os.path.join(common.ROOT, "audit"), exist_ok=True)
with open(os.path.join(common.ROOT, "audit", "feed_gaps_summary.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["competition", "season", "game_type_group", "final_games_unique_pk", "feeds_saved", "feeds_missing", "feeds_404"])
    for k in sorted(rows): w.writerow(list(k) + [rows[k]["final_games"], rows[k]["feed_saved"], rows[k]["feed_missing"], rows[k]["feed_404"]])
with open(os.path.join(common.ROOT, "audit", "feed_gaps_missing_games.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["competition", "season", "game_pk", "game_type", "date", "detailed_state", "why"]); w.writerows(sorted(missing, key=lambda r: (r[0], r[1], r[4] or "")))
tot = collections.Counter()
for k, v in rows.items(): tot.update(v)
print(dict(tot))
for k in sorted(rows):
    v = rows[k]
    if v["feed_missing"]: print(k, dict(v))
