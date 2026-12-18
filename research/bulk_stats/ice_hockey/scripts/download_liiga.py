"""Resumable Liiga downloader (liiga.fi public JSON API; audit: ALLOWED for every reader incl. SCRIPT).
Seasons param = year the season ends (2022 = 2021-22 ... 2027 = 2026-27). Skips URLs already 200 in RECEIPTS.csv."""
import gzip, json, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch
ROOT = fetch.ROOT
SEASONS = [2022, 2023, 2024, 2025, 2026, 2027]
TOURNAMENTS = ["runkosarja", "playoffs", "playout", "qualifications"]  # last two: relegation/qualifier series, only some seasons
CUTOFF = "2026-12-09"   # extended 10 Dec 2026 (was 2026-12-05)
HEL = ZoneInfo("Europe/Helsinki")
B = "https://liiga.fi/api/v2"
def load(url):
    done = fetch.done_urls()
    if url in done:
        return json.load(gzip.open(os.path.join(ROOT, done[url]["raw_path"])))
    s, body = fetch.get(url)
    print(s, url, flush=True)
    return json.loads(body) if s == 200 else None
def in_scope(g):
    d = datetime.fromisoformat(g["start"].replace("Z", "+00:00")).astimezone(HEL).date().isoformat()
    return g.get("ended") and d <= CUTOFF
FRESH = set()
def fresh(url):
    """In-season (2027) standings and game lists change daily: re-read once per run, keep the older copy as *.prev_<date>."""
    if url in FRESH: return
    FRESH.add(url)
    d = fetch.done_urls().get(url)
    if d:
        rp = os.path.join(ROOT, d["raw_path"])
        if os.path.exists(rp) and not os.path.exists(rp + ".prev_20261209"):
            import shutil; shutil.copy2(rp, rp + ".prev_20261209")
    s, _ = fetch.get(url); print(s, "refresh", url, flush=True)
def main():
    for t in ["standings/?season=2027"] + [f"games?tournament={t}&season=2027" for t in TOURNAMENTS]:
        fresh(f"{B}/{t}")
    done = fetch.done_urls()
    todo = []
    for s in SEASONS:
        load(f"{B}/standings/?season={s}")
        for t in TOURNAMENTS:
            games = load(f"{B}/games?tournament={t}&season={s}") or []
            for g in games:
                if in_scope(g):
                    todo += [f"{B}/games/{s}/{g['id']}", f"{B}/games/stats/{s}/{g['id']}"]
    left = [u for u in todo if u not in done]
    print(f"game urls: {len(todo)} total, {len(left)} to fetch", flush=True)
    for i, u in enumerate(left, 1):
        s, _ = fetch.get(u)
        if s != 200: print("HTTP", s, u, flush=True)
        if i % 100 == 0: print(f"{i}/{len(left)} {datetime.utcnow().isoformat(timespec='seconds')}", flush=True)
    print("DONE", flush=True)
if __name__ == "__main__":
    try: main()
    except fetch.Stop as e: print("STOPPED:", e, flush=True); sys.exit(2)
