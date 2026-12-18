import sys, os, re, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import get, cached, Stop
HUBS = ["Gagarin Cup", "Kontinental Hockey League", "National League (ice hockey)", "Swedish Hockey League", "Czech Extraliga", "Deutsche Eishockey Liga",
        "American Hockey League", "Metal Ligaen", "IIHF World Championship", "Ice hockey at the Winter Olympics", "Ice hockey at the 2026 Winter Olympics",
        "Ice hockey at the 2022 Winter Olympics", "Champions Hockey League", "Calder Cup", "SHL Finals", "List of Swedish Hockey League seasons"]
def url(t): return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(t.replace(" ", "_"), safe="()_,'")
for t in HUBS:
    u = url(t); b = cached(u)
    if b is None:
        s, b = get(u)
        print(s, t, len(b), flush=True)
    else: print("cached", t)
