"""AFL Tables (NO_RULES_FILE) season extras 2021-2026: Brownlow Medal pages (final tally, round by round), season all-player and
team-game-by-game stats pages. Resumable via RECEIPTS.csv; 2.5 s delay; no en.wikipedia.org."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher, HostStopped
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
f = Fetcher(ROOT, delay=2.5)
b = "https://afltables.com/afl/"
urls = [b + "brownlow/brownlow_idx.html"]
for y in range(2026, 2020, -1):
    urls += [f"{b}brownlow/brownlow{y}.html", f"{b}brownlow/brownlow{y}rbr.html", f"{b}stats/{y}a.html", f"{b}stats/{y}t.html"]
try:
    for u in urls:
        st, body, _ = f.get(u)
        print(st, u, flush=True)
except HostStopped as e:
    open(os.path.join(ROOT, "STOPPED_HOSTS.txt"), "a").write(str(e) + "\n"); print("STOPPED", e, flush=True)
print("DONE", flush=True)
