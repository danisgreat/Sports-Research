"""Resumable: fetch wikitext (?action=raw, ALLOWED) for every league/season page, then NCAA team-season pages linked from them."""
import sys, re, os, json, time
sys.path.insert(0, os.path.dirname(__file__))
from wiki import wikitext
from fetch import Stop
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEAS = [(2021, "2021–22"), (2022, "2022–23"), (2023, "2023–24"), (2024, "2024–25"), (2025, "2025–26"), (2026, "2026–27")]
pages = []
for y, s in SEAS:
    e = y + 1
    pages += [("CHL", s, f"{s} Champions Hockey League"),
              ("KHL", s, f"{s} KHL season"), ("KHL", s, f"{e} Gagarin Cup playoffs"),
              ("SHL", s, f"{s} SHL season"), ("DEL", s, f"{s} DEL season"),
              ("NL", s, f"{s} National League (ice hockey) season"),
              ("Czech Extraliga", s, f"{s} Czech Extraliga season"),
              ("ICE Hockey League", s, f"{s} ICE Hockey League season"),
              ("HockeyAllsvenskan", s, f"{s} HockeyAllsvenskan season"),
              ("AHL", s, f"{s} AHL season"), ("AHL", s, f"{e} Calder Cup playoffs"),
              ("NCAA D1", s, f"{s} NCAA Division I men's ice hockey season"),
              ("NCAA D1", s, f"{e} NCAA Division I men's ice hockey tournament"),
              ("NCAA D1", s, f"{e} Hockey East men's ice hockey tournament"),
              ("NCAA D1", s, f"{e} Big Ten men's ice hockey tournament"),
              ("NCAA D1", s, f"{e} NCHC men's ice hockey tournament"), ("NCAA D1", s, f"{e} NCHC tournament"), ("NCAA D1", s, f"{e} NCHC Tournament"),
              ("NCAA D1", s, f"{e} ECAC Hockey men's ice hockey tournament"),
              ("NCAA D1", s, f"{e} CCHA men's ice hockey tournament"),
              ("NCAA D1", s, f"{e} Atlantic Hockey men's ice hockey tournament"),
              ("NCAA D1", s, f"{e} Atlantic Hockey America men's ice hockey tournament")]
manifest = os.path.join(ROOT, "data", "wiki_pages.jsonl")
seen = set()
if os.path.exists(manifest):
    for l in open(manifest): seen.add(json.loads(l)["title"])
def rec(comp, s, title, t, u, kind):
    with open(manifest, "a") as f:
        f.write(json.dumps({"competition": comp, "season": s, "title": title, "found": t is not None, "url": u, "kind": kind, "len": len(t or "")}, ensure_ascii=False) + "\n")
    seen.add(title)
try:
    for comp, s, title in pages:
        if title in seen: continue
        t, u = wikitext(title); rec(comp, s, title, t, u, "league"); print(comp, s, title, t is not None, flush=True)
    # NCAA team-season pages linked from the season pages
    team_titles = []
    for y, s in SEAS:
        t, u = wikitext(f"{s} NCAA Division I men's ice hockey season")
        if not t: continue
        progs = []
        for m in re.findall(r"\[\[([^\]|#]+?) men's ice hockey(?:\|[^\]]*)?\]\]", t):
            m = m.strip()
            if re.search(r"NCAA|List of|Category|season|tournament", m): continue
            if m not in progs: progs.append(m)
        for pgm in progs:
            title = f"{s} {pgm} men's ice hockey season"
            if (s, title) not in team_titles: team_titles.append((s, title))
    print("team pages linked:", len(team_titles), flush=True)
    for s, title in team_titles:
        if title in seen: continue
        t, u = wikitext(title); rec("NCAA D1", s, title, t, u, "ncaa_team"); print("team", s, title, t is not None, flush=True)
except Stop as e:
    print("STOP", e, flush=True)
print("DONE", flush=True)
