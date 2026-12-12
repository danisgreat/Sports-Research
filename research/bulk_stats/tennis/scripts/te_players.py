"""Player bios from TennisExplorer player pages (odds cells stripped before storage) -> data/players.csv. Resumable."""
import csv, html, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, HostStopped
from te_common import sanitize
D = sys.argv[1]
F = Fetcher(D, delay=1.5)
BASE = "https://www.tennisexplorer.com/player/"


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def parse(body, pid, url, tours):
    t = body.decode("utf-8", "replace")
    m = re.search(r'<td class="photo".*?</table>', t, re.S)
    blk = m.group(0) if m else ""
    name = text((re.search(r"<h3[^>]*>(.*?)</h3>", blk, re.S) or [None, ""])[1]) if blk else ""
    fields = {}
    for d in re.findall(r'<div class="date"[^>]*>(.*?)</div>', blk, re.S):
        s = text(d)
        if ":" in s:
            k, v = s.split(":", 1); fields[k.strip().lower()] = v.strip()
    hw = fields.get("height / weight", "") or fields.get("height", "") or fields.get("weight", "")
    hw += " " + fields.get("weight", "")
    h = re.search(r"(\d{3})\s*cm", hw); w = re.search(r"(\d{2,3})\s*kg", hw)
    age = fields.get("age", "")
    b = re.search(r"\((\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})\)", age)
    rank = fields.get("current/highest rank - singles", "")
    return dict(player_id=pid, name=name, tours=";".join(sorted(tours)), country=fields.get("country", ""),
                birth_date=f"{b.group(3)}-{int(b.group(2)):02d}-{int(b.group(1)):02d}" if b else "",
                height_cm=h.group(1) if h else "", weight_kg=w.group(1) if w else "", plays=fields.get("plays", ""),
                sex=fields.get("sex", ""), rank_singles_current_highest_at_retrieval=rank, source_url=url)


players = {}
for r in csv.DictReader(open(os.path.join(D, "data", "matches.csv"), encoding="utf-8")):
    for k in ("winner_id", "loser_id"):
        if r[k]:
            players.setdefault(r[k], set()).add(r["tour"])
rows = []
try:
    for i, (pid, tours) in enumerate(sorted(players.items())):
        url = f"{BASE}{pid}/"
        st, body = F.get(url, f"tennisexplorer/players/{pid}.html", sanitize=sanitize)
        if st == 200:
            rows.append(parse(body, pid, url, tours))
        if i % 50 == 0:
            print(i, len(players), pid, flush=True)
except HostStopped as e:
    print("HOST STOPPED", e, flush=True)
FIELDS = ["player_id", "name", "tours", "country", "birth_date", "height_cm", "weight_kg", "plays", "sex",
          "rank_singles_current_highest_at_retrieval", "source_url"]
with open(os.path.join(D, "data", "players.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
print("DONE", len(rows), "of", len(players), flush=True)
