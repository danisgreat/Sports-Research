"""Resumable raw crawl of www.del.org (robots audited ALLOWED for /statistik/...): per season and phase the Spielplan (base + month pages),
season stat pages, then each game's spieldetails page plus /boxscore, /playbyplay, /shots. Raw gz + RECEIPTS.csv via fetch.get (3 s gap, one connection,
host stopped on 403/429). Light index: data/del_games_index.jsonl. No derived tables. source_type=original (league's own site)."""
import sys, os, re, json, gzip
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import get, cached, Stop
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = "https://www.del.org"
SEASONS = ["2026-27", "2025-26", "2024-25", "2023-24", "2022-23", "2021-22"]
PHASES = ["hauptrunde", "playoffs"]
D = 3.0
idx = os.path.join(ROOT, "data", "del_games_index.jsonl")
seen = set()
if os.path.exists(idx):
    for l in open(idx): seen.add(json.loads(l)["slug"])
def page(u):
    b = cached(u)
    if b is None:
        s, b = get(u, delay=D)
        if s != 200: return None
    return b.decode("utf-8", "replace")
try:
    for s in SEASONS:
        for ph in PHASES:
            base = f"{B}/statistik/saison-{s}/{ph}/spielplan"
            t = page(base)
            if t is None: print("none", base, flush=True); continue
            pages = [t]
            for m in re.findall(r'spielplan/monat/([a-z]+)', t):
                if m in [x for x in ()]: continue
                u = f"{base}/monat/{m}"
                if u in [base]: continue
                tt = page(u)
                if tt: pages.append(tt)
            slugs = []
            for tt in pages:
                for g in re.findall(r'/statistik/spieldetails/([0-9]{8}_[^"/#?]+)', tt):
                    if g not in slugs: slugs.append(g)
            print(s, ph, "games listed", len(slugs), flush=True)
            for sub in ["tabelle", "top-spieler", "teamstats/schuesse", "goaliestats/basis", "playerstats/basis", "zuschauer"]:
                page(f"{B}/statistik/saison-{s}/{ph}/{sub}")
            for g in slugs:
                if g in seen: continue
                got = {}
                for sub in ["", "/boxscore", "/playbyplay", "/shots"]:
                    got[sub or "main"] = page(f"{B}/statistik/spieldetails/{g}{sub}") is not None
                with open(idx, "a") as f:
                    f.write(json.dumps({"competition": "DEL", "season": s, "phase": ph, "slug": g, "pages": got, "source_type": "original", "host": "www.del.org"}) + "\n")
                seen.add(g)
except Stop as e:
    print("STOP", e, flush=True); sys.exit(0)
print("DONE", flush=True)
