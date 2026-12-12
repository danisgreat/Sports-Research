"""Liga ACB 2020-21 .. 2023-24 (ids below 104000 that the 10 Dec scan missed): live.acb.com/es/partidos/x-<id>/estadisticas (robots ALLOWED),
same server-rendered game page as dl_acb_1210.py. Ids are sparse (misses return a 'not found' page; a miss is stored as a 4-byte marker).
Scans 100800..104400 skipping ids already tabled in data/acb_games.csv. Resumable via RECEIPTS."""
import sys, os, csv, re
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def transform(body):
    m = re.search(rb"<title>(.*?)</title>", body, re.S)
    if m and b"Estad\xc3\xadsticas del Partido" in m.group(1) and b"no encontrado" not in m.group(1): return body
    return b"MISS"
F = gapx.Fetcher("basketball_r2", "acb_legacy_1212", delay=2.2, transform=transform)
def log(*a): print(*a, flush=True)
held = {r["match_id"] for r in csv.DictReader(open(os.path.join(ROOT, "data", "acb_games.csv"), encoding="utf-8"))}
lo, hi = int(sys.argv[1]) if len(sys.argv) > 1 else 100800, int(sys.argv[2]) if len(sys.argv) > 2 else 104400
hits = 0
try:
    for i in range(hi, lo - 1, -1):
        if str(i) in held: continue
        st, body, _ = F.get(f"https://live.acb.com/es/partidos/x-{i}/estadisticas")
        if st == 200 and body != b"MISS": hits += 1
        if i % 100 == 0: log("at", i, "hits", hits)
except gapx.HostStopped as e: log("HOST STOPPED", e)
except gapx.Refused as e: log("REFUSED", e)
log("finished")
