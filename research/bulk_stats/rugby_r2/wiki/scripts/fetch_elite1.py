"""Wikipedia Elite One Championship (French rugby league) season pages -> raw (results tables). One connection, 2 s delay."""
import sys, os, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from politefetch import Fetcher, HostStopped
f = Fetcher(ROOT, delay=2.0)
titles = []
for a in range(2021, 2027):
    titles += [f"{a}–{str(a+1)[2:]}_Elite_One_Championship", f"{a}–{str(a+1)[2:]}_Elite_One_Championship_(rugby_league)"]
titles += ["Elite_One_Championship", "Elite_One_Championship_(rugby_league)", "Super_XIII"]
try:
    for t in titles:
        url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(t, safe="_()")
        st, body, final = f.get(url)
        print(st, len(body), url, flush=True)
except HostStopped as e:
    print("HOST STOPPED", e)
