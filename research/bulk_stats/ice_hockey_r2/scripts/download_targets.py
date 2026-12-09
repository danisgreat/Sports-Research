"""Resumable: fetch rendered HTML /wiki/<Title> (en.wikipedia.org, audited ALLOWED) for the target competitions that round 2 had not requested:
IIHF World Championship (men, women), Olympic ice hockey 2022 and 2026, Danish Metal Ligaen / EliteHockey Ligaen, plus extra title variants.
Raw pages only (gz + RECEIPTS.csv). Writes one light index row per page to data/target_pages.jsonl (found, size, number of game boxes seen in the page).
No derived tables."""
import sys, re, os, json, gzip, html as H, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import get, cached, Stop
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def url(title): return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"), safe="()_,'")
manifest = os.path.join(ROOT, "data", "target_pages.jsonl")
seen = set()
if os.path.exists(manifest):
    for l in open(manifest): seen.add(json.loads(l)["title"])
def boxes(t):
    # count game-box templates (template names only) carried in the page's data-mw
    t = H.unescape(t)
    return len(re.findall(r'"wt":"(?:Ice ?hockey ?box|Hockey ?box|IceHockeyBox)\s*(?:\\n|\|)', t, re.I))
pages = []
for y in range(2021, 2027):
    pages += [("IIHF Worlds", str(y), f"{y} IIHF World Championship"), ("IIHF Worlds", str(y), f"{y} IIHF World Championship Group A"),
              ("IIHF Worlds", str(y), f"{y} IIHF World Championship Group B"), ("IIHF Worlds", str(y), f"{y} IIHF World Championship playoff round"),
              ("IIHF Worlds", str(y), f"{y} IIHF World Championship final"), ("IIHF Worlds", str(y), f"{y} IIHF World Championship Division I"),
              ("IIHF Worlds (women)", str(y), f"{y} IIHF Women's World Championship")]
pages += [("Olympics", "2022", t) for t in ["Ice hockey at the 2022 Winter Olympics – Men's tournament", "Ice hockey at the 2022 Winter Olympics – Women's tournament",
          "Ice hockey at the 2022 Winter Olympics – Women's tournament final", "Ice hockey at the 2022 Winter Olympics – Men's qualification", "Ice hockey at the 2022 Winter Olympics – Women's qualification"]]
pages += [("Olympics", "2026", t) for t in ["Ice hockey at the 2026 Winter Olympics – Men's tournament", "Ice hockey at the 2026 Winter Olympics – Women's tournament",
          "Ice hockey at the 2026 Winter Olympics – Men's qualification", "Ice hockey at the 2026 Winter Olympics – Women's qualification"]]
for s in ["2021–22", "2022–23", "2023–24", "2024–25", "2025–26", "2026–27"]:
    pages += [("Metal Ligaen", s, f"{s} Metal Ligaen season"), ("Metal Ligaen", s, f"{s} EliteHockey Ligaen season")]
pages += [("Metal Ligaen", "all", "EliteHockey Ligaen"), ("ICE Hockey League", "all", "ICE Hockey League"), ("Swiss NL", "2025–26", "2025–26 NL season"),
          ("Swiss NL", "2025–26", "2025–26 National League playoffs"), ("KHL", "2025–26", "2025–26 KHL season"), ("IIHF", "2026", "2026 in ice hockey"), ("IIHF", "2025", "2025 in ice hockey"),
          ("IIHF", "2022", "2022 in ice hockey"), ("IIHF", "2023", "2023 in ice hockey"), ("IIHF", "2024", "2024 in ice hockey"), ("IIHF", "2021", "2021 in ice hockey")]
try:
    for comp, s, title in pages:
        if title in seen: continue
        u = url(title); b = cached(u); fresh = False
        if b is None:
            st, b = get(u); fresh = True
            if st != 200: b = None
        t = b.decode("utf-8", "replace") if b else None
        with open(manifest, "a") as f:
            f.write(json.dumps({"competition": comp, "season": s, "title": title, "found": t is not None, "url": u, "len": len(t or ""), "game_boxes_seen": boxes(t) if t else 0}, ensure_ascii=False) + "\n")
        seen.add(title); print(comp, s, title, t is not None, flush=True)
except Stop as e:
    print("STOP", e, flush=True)
print("DONE", flush=True)
