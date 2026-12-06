"""coaches.csv derived from games.csv head-coach columns (no network)."""
import csv, os, sys
from collections import defaultdict
D = sys.argv[1]
g = list(csv.DictReader(open(os.path.join(D, "data", "games.csv"), encoding="utf-8")))
agg = defaultdict(lambda: dict(games=0, first="9999", last="0000", ids=[]))
for r in g:
    if r["result"] == "":
        continue
    for side in ("home", "away"):
        k = (r["season"], r[side + "_team"], r[side + "_coach"])
        a = agg[k]; a["games"] += 1; a["first"] = min(a["first"], r["gameday"]); a["last"] = max(a["last"], r["gameday"])
        a["ids"].append(r["game_id"])
with open(os.path.join(D, "data", "coaches.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["competition", "season", "team", "head_coach", "games_coached", "first_game_date", "last_game_date", "first_game_id",
                "derived_from", "source_url"])
    for (s, t, c), a in sorted(agg.items()):
        w.writerow(["NFL", s, t, c, a["games"], a["first"], a["last"], a["ids"][0], "data/games.csv home_coach/away_coach",
                    "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"])
print(len(agg))
