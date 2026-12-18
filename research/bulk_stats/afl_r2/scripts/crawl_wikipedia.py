"""Wikipedia /wiki/ season pages (en.wikipedia.org ALLOWED for /wiki/; /w/api.php is BLOCKED and never used).
Candidate titles per competition and season; every status (200/404) is logged in data/wikipedia_pages_index.csv."""
import sys as _s  # WIKI_STOPPED
print("en.wikipedia.org is stopped (HTTP 429, 9 Dec 2026); script disabled until the owner lifts it"); _s.exit(3)
import csv, os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher, HostStopped
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
f = Fetcher(ROOT, delay=3.0)
Y = range(2026, 2020, -1)
cands = []
def add(comp, season, title): cands.append((comp, season, title))
for y in Y:
    add("AFL", y, f"{y} AFL season")
for y in Y:
    add("AFLW", y, f"{y} AFL Women's season")
add("AFLW", 2022, "2022 AFL Women's season 7")
for y in Y:
    add("VFL", y, f"{y} VFL season")
for y in Y:
    add("VFLW", y, f"{y} VFL Women's season")
for y in Y:
    add("SANFL", y, f"{y} SANFL season")
for y in Y:
    add("SANFLW", y, f"{y} SANFL Women's season"); add("SANFLW", y, f"{y} SANFLW season")
for y in Y:
    add("WAFL", y, f"{y} WAFL season")
for y in Y:
    add("WAFLW", y, f"{y} WAFL Women's season")
for y in Y:
    add("QAFL", y, f"{y} QAFL season"); add("QAFLW", y, f"{y} QAFL Women's season")
for y in Y:
    add("NTFL", y, f"{y} NTFL season"); add("NTFL", y, f"{y-1}-{str(y)[2:]} NTFL season".replace("-", "–"))
    add("TSL", y, f"{y} Tasmanian State League season")
    add("Talent League", y, f"{y} Talent League season"); add("Talent League", y, f"{y} NAB League season")
    add("Talent League Girls", y, f"{y} Talent League Girls season")
for t in ["AFL International Cup", "Coates Talent League", "Talent League Girls", "SANFL Women's League", "Tasmanian State League",
          "Northern Territory Football League", "Queensland Australian Football League", "Victorian Football League",
          "South Australian National Football League", "West Australian Football League", "AFL Women's", "AFL Victoria", "VFL Women's",
          "WAFL Women's", "Australian rules football", "AFL Under-18 Championships", "Australian Football International Cup"]:
    add("general", "", t)
idx = os.path.join(ROOT, "data", "wikipedia_pages_index.csv")
done = set()
if os.path.exists(idx):
    done = {r["title"] for r in csv.DictReader(open(idx, newline=""))}
else:
    with open(idx, "w", newline="") as fh:
        csv.writer(fh).writerow(["competition", "season", "title", "url", "http_status", "final_url", "source"])
try:
    for comp, season, title in cands:
        if title in done: continue
        url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"), safe="_%'()!,:–-")
        st, body, final = f.get(url)
        with open(idx, "a", newline="") as fh:
            csv.writer(fh).writerow([comp, season, title, url, st, final, "en.wikipedia.org"])
        done.add(title)
        print(comp, season, title, st, len(body), flush=True)
except HostStopped as e:
    open(os.path.join(ROOT, "STOPPED_HOSTS.txt"), "a").write(str(e) + "\n")
    print("STOPPED", e, flush=True)
print("DONE", flush=True)
