"""Resumable: fetch rendered HTML /wiki/<Title> (audited ALLOWED; NOT ?action=raw, which is BLOCKED) for league/season pages,
then NCAA team-season pages linked from the NCAA season pages."""
import sys, re, os, json, gzip, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import get, cached, Stop
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEAS = [(2021, "2021–22"), (2022, "2022–23"), (2023, "2023–24"), (2024, "2024–25"), (2025, "2025–26"), (2026, "2026–27")]
def url(title): return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"), safe="()_,'")
manifest = os.path.join(ROOT, "data", "wiki_pages.jsonl"); os.makedirs(os.path.dirname(manifest), exist_ok=True)
seen = set()
if os.path.exists(manifest):
    for l in open(manifest): seen.add(json.loads(l)["title"])
def html(title):
    u = url(title); b = cached(u)
    if b is None:
        s, b = get(u)
        if s != 200: return None, u
    return b.decode("utf-8", "replace"), u
def rec(comp, s, title, t, u, kind):
    with open(manifest, "a") as f:
        f.write(json.dumps({"competition": comp, "season": s, "title": title, "found": t is not None, "url": u, "kind": kind, "len": len(t or "")}, ensure_ascii=False) + "\n")
    seen.add(title)
pages = []
for y, s in SEAS:
    e = y + 1
    pages += [("CHL", s, f"{s} Champions Hockey League"), ("KHL", s, f"{s} KHL season"), ("KHL", s, f"{e} Gagarin Cup playoffs"),
              ("SHL", s, f"{s} SHL season"), ("DEL", s, f"{s} DEL season"), ("NL", s, f"{s} National League (ice hockey) season"),
              ("Czech Extraliga", s, f"{s} Czech Extraliga season"), ("ICE Hockey League", s, f"{s} ICE Hockey League season"),
              ("HockeyAllsvenskan", s, f"{s} HockeyAllsvenskan season"), ("AHL", s, f"{s} AHL season"), ("AHL", s, f"{e} Calder Cup playoffs"),
              ("NCAA D1", s, f"{s} NCAA Division I men's ice hockey season"), ("NCAA D1", s, f"{e} NCAA Division I men's ice hockey tournament")]
    for conf in ["Hockey East men's ice hockey tournament", "Big Ten men's ice hockey tournament", "NCHC men's ice hockey tournament", "ECAC Hockey men's ice hockey tournament",
                 "CCHA men's ice hockey tournament", "Atlantic Hockey America men's ice hockey tournament", "Atlantic Hockey men's ice hockey tournament"]:
        pages.append(("NCAA D1", s, f"{e} {conf}"))
try:
    for comp, s, title in pages:
        if title in seen: continue
        t, u = html(title); rec(comp, s, title, t, u, "league"); print(comp, s, title, t is not None, flush=True)
    team = []
    for y, s in SEAS:
        t, u = html(f"{s} NCAA Division I men's ice hockey season")
        if not t: continue
        for m in re.findall(r'href="(?:https://en\.wikipedia\.org)?/wiki/([^"#?]+?_men(?:%27|\')s_ice_hockey_season)"', t):
            title = urllib.parse.unquote(m).replace("_", " ")
            if re.search(r"NCAA|List of|season,|tournament|Category", title) or not title.startswith(s): 
                continue
            if (s, title) not in team: team.append((s, title))
    print("team pages linked:", len(team), flush=True)
    for s, title in team:
        if title in seen: continue
        t, u = html(title); rec("NCAA D1", s, title, t, u, "ncaa_team"); print("team", s, title, t is not None, flush=True)
except Stop as e:
    print("STOP", e, flush=True)
print("DONE", flush=True)
