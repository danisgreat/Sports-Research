"""NPB game-level data from npb.jp (robots: NO_RULES_FILE, audited per full URL by gaplib). Monthly results pages
/games/YYYY/schedule_MM_detail.html -> per game /scores/YYYY/MMDD/<teams>-<n>/box.html (box score: line score, batting,
pitching, umpires, attendance). Newest season first; resumable via RECEIPTS."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gaplib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = gaplib.Fetcher(ROOT, delay=2.2, tag="baseball_r2")
def log(*a): print(*a, flush=True)
try:
    for y in (2026, 2025, 2024, 2023, 2022, 2021):
        links = []
        for m in range(3, 12):
            st, b, _ = F.get(f"https://npb.jp/games/{y}/schedule_{m:02d}_detail.html")
            if st == 200:
                ls = re.findall(r'href="(/scores/\d{4}/\d{4}/[^"/]+/)"', b.decode("utf8", "replace"))
                links += [l for l in dict.fromkeys(ls)]
            log("schedule", y, m, st, len(links))
        log("year", y, "games", len(links))
        for l in links:
            F.get("https://npb.jp" + l + "box.html")
        log("year done", y)
except (gaplib.HostStopped, gaplib.Refused) as e:
    log("STOP", e)
log("finished")
