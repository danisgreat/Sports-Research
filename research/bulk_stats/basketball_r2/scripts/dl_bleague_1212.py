"""B.League box score, play-by-play and shot points: the game_detail page at www.bleague.jp (robots ALLOWED) embeds the game's
data as JSON in the page (_contexts_s3id.data = {...}: Game, PlayByPlays, HomeBoxscores, AwayBoxscores, Summaries, Leaders, Points).
Only that JSON object is saved (transform), the receipt keeps the sha256/bytes of the full page. Pages without that block are saved whole.
Order: B1, B2, B3 each newest first. Resumable. 2.2 s between requests."""
import sys, os, csv, json, re
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK = b"_contexts_s3id.data = "
def transform(body):
    i = body.find(MARK)
    if i < 0: return body
    try:
        obj, end = json.JSONDecoder().raw_decode(body[i+len(MARK):].decode("utf-8", "replace"))
    except Exception:
        return body
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")
F = gapx.Fetcher("basketball_r2", "bleague_box_1212", delay=2.2, transform=transform)
def log(*a): print(*a, flush=True)
rows = [r for r in csv.DictReader(open(os.path.join(ROOT, "data", "bleague_games.csv"))) if r["status"] == "FINAL" and r["date"] <= "2026-12-09"]
seen, order = set(), []
for tier in ("B1", "B2", "B3"):
    for r in sorted((r for r in rows if r["league_tier"].startswith(tier)), key=lambda r: r["date"], reverse=True):
        if r["schedule_key"] not in seen:
            seen.add(r["schedule_key"]); order.append(r["schedule_key"])
limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(order)
log("games", len(order))
n = 0
try:
    for k in order[:limit]:
        st, body, _ = F.get(f"https://www.bleague.jp/game_detail/?ScheduleKey={k}")
        n += 1
        if n % 200 == 0: log("done", n, st)
        if st != 200: log("status", st, k)
except gapx.HostStopped as e:
    log("HOST STOPPED", e)
except gapx.Refused as e:
    log("REFUSED", e)
log("finished")
