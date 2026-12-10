"""Resumable raw crawl of stats.swehockey.se (Svenska Ishockeyförbundet's official statistics site; robots: NO_RULES_FILE; source_type=original).
Per SHL season: Schedule + Overview pages of the league series and its SM-slutspel / Play Out sub-series, scoring and goalie leader pages,
then for every game /Game/Events/<id> and /Game/LineUps/<id>. Raw gz + RECEIPTS.csv via fetch.get (3 s gap, one connection, stop host on 403/429).
Light index data/shl_games_index.jsonl. No keys, no derived tables."""
import sys, os, re, json, html as H
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch
fetch.DELAY["stats.swehockey.se"] = 3.0
from fetch import get, cached, Stop
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = "https://stats.swehockey.se"
# 10 Dec 2026 fix: the 2021-22..2024-25 ids used before (13348, 14296, 15791, 17556) are the "Play Out SHL" series; the regular-season SHL series ids
# (12318, 13469, 14677, 15977) are listed in each Schedule page's series dropdown. Play Out / SM-slutspel are still found from that dropdown.
SEASONS = [("2026-27", 20961), ("2025-26", 18263), ("2024-25", 15977), ("2023-24", 14677), ("2022-23", 13469), ("2021-22", 12318)]
CURRENT = {"2026-27"}   # season in progress: re-read schedule/overview pages on every run (cache bypassed)
FRESH_DONE = set()
idx = os.path.join(ROOT, "data", "shl_games_index.jsonl")
seen = set()
if os.path.exists(idx):
    for l in open(idx): seen.add(json.loads(l)["game_id"])
def page(u, fresh=False):
    b = None if (fresh and u not in FRESH_DONE) else cached(u)
    if fresh: FRESH_DONE.add(u)
    if b is None:
        s, b = get(u, delay=3.0)
        if s != 200: return None
    return b.decode("utf-8", "replace")
try:
    for season, sid in SEASONS:
        t = page(f"{B}/ScheduleAndResults/Schedule/{sid}", fresh=season in CURRENT)
        if t is None: print("none", season, flush=True); continue
        series = [("SHL", sid)]
        for val, txt in re.findall(r'<option[^>]*value="/ScheduleAndResults/Overview/(\d+)"[^>]*>([^<]*)</option>', t):
            txt = H.unescape(txt).strip()
            if re.search(r"slutspel|play ?out|kval|qualif", txt, re.I) and "SHL" in txt and int(val) not in [x[1] for x in series]:
                series.append((txt, int(val)))
        print(season, "series", series, flush=True)
        for name, i in series:
            tt = t if i == sid else page(f"{B}/ScheduleAndResults/Schedule/{i}", fresh=season in CURRENT)
            if tt is None: continue
            page(f"{B}/ScheduleAndResults/Overview/{i}", fresh=season in CURRENT)
            for sub in ["Players/Statistics/ScoringLeaders", "Players/Statistics/LeadingGoaliesSVS"]:
                page(f"{B}/{sub}/{i}", fresh=season in CURRENT)
            ids = sorted(set(re.findall(r"/Game/Events/(\d+)", tt)), key=int)
            print(season, name, i, "games listed", len(ids), flush=True)
            for g in ids:
                if g in seen: continue
                got = {"events": page(f"{B}/Game/Events/{g}") is not None, "lineups": page(f"{B}/Game/LineUps/{g}") is not None}
                with open(idx, "a") as f:
                    f.write(json.dumps({"competition": "SHL", "season": season, "series": name, "series_id": i, "game_id": g, "pages": got, "source_type": "original", "host": "stats.swehockey.se"}, ensure_ascii=False) + "\n")
                seen.add(g)
except Stop as e:
    print("STOP", e, flush=True); sys.exit(0)
print("DONE", flush=True)
