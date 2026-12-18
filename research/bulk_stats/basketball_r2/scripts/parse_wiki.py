"""Parse basketballbox templates (Parsoid data-mw) from fetched Wikipedia pages -> data/wiki_games.csv"""
import csv, gzip, html, json, os, re, sys
from datetime import datetime
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2"
COMPNAME = {"EL": "EuroLeague", "EC": "EuroCup", "NBL": "Australia NBL", "ACB": "Spain Liga ACB", "BSL": "Turkey BSL",
            "LBA": "Italy LBA Serie A", "BBL": "Germany BBL", "LNB": "France LNB Elite", "CBA": "China CBA",
            "BCL": "FIBA Basketball Champions League"}
def clean(w):
    if w is None: return ""
    w = re.sub(r"<ref[^>]*/>", "", w); w = re.sub(r"<ref.*?</ref>", "", w, flags=re.S)
    w = re.sub(r"\{\{(?:bkaicon|flagicon|flag|nowrap|small)\|([^{}|]*)[^{}]*\}\}", lambda m: "" if "icon" in m.group(0)[:10] else m.group(1), w)
    for _ in range(3): w = re.sub(r"\{\{[^{}]*\}\}", "", w)
    w = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", w)
    w = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", w)
    w = re.sub(r"<br\s*/?>", "; ", w); w = re.sub(r"<[^>]+>", "", w)
    w = w.replace("'''", "").replace("''", "")
    return re.sub(r"\s+", " ", html.unescape(w)).strip(" ;")
def num(s):
    m = re.search(r"\d+", s or ""); return int(m.group()) if m else None
def qpair(s):
    m = re.search(r"(\d+)\s*[–\-−]\s*(\d+)", s or ""); return (int(m.group(1)), int(m.group(2))) if m else (None, None)
def pdate(s):
    s = re.sub(r"\(.*?\)", "", s).strip()
    for f in ("%d %B %Y", "%B %d, %Y", "%Y-%m-%d", "%d %b %Y"):
        try: return datetime.strptime(s, f).date().isoformat()
        except ValueError: pass
    return ""
rows = []
pages = [l.rstrip("\n").split("\t") for l in open(os.path.join(D, "wiki_pages.tsv"))]
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(D, "RECEIPTS.csv")))}
for comp, season, kind, st, url in pages:
    if st != "200" or "Women" in url or url not in rec: continue
    t = gzip.open(os.path.join(D, rec[url]["raw_path"])).read().decode("utf-8", "replace")
    for m in re.finditer(r"""data-mw=(?:'([^']*)'|"([^"]*)")""", t):
        try: j = json.loads(html.unescape(m.group(1) or m.group(2)))
        except Exception: continue
        for p in j.get("parts", []):
            if not isinstance(p, dict) or "template" not in p: continue
            tg = p["template"]["target"].get("wt", "").strip().lower()
            if not tg.startswith("basketballbox"): continue
            P = {k: v.get("wt", "") for k, v in p["template"]["params"].items()}
            g = {k.lower(): clean(v) for k, v in P.items()}
            sa, sb = num(g.get("scorea") or g.get("score1")), num(g.get("scoreb") or g.get("score2"))
            if sa is None or sb is None: continue
            r = dict(competition=COMPNAME[comp], season=season.replace("–", "-"), date=pdate(g.get("date", "")), time=g.get("time", ""),
                     home_team=g.get("teama", "") or g.get("team1", ""), away_team=g.get("teamb", "") or g.get("team2", ""), home_pts=sa, away_pts=sb)
            for q in ("q1", "q2", "q3", "q4"):
                h, a = qpair(g.get(q)); r[f"home_{q}"], r[f"away_{q}"] = h, a
            ots = [k for k in sorted(g) if re.fullmatch(r"ot\d?", k) and g[k]]
            r["ot_periods"] = len(ots)
            r["home_ot"] = sum(qpair(g[k])[0] or 0 for k in ots) if ots else None
            r["away_ot"] = sum(qpair(g[k])[1] or 0 for k in ots) if ots else None
            for side, n in (("home", "1"), ("away", "2")):
                r[f"{side}_top_points"] = g.get("points" + n, ""); r[f"{side}_top_rebounds"] = g.get("rebounds" + n, "")
                r[f"{side}_top_assists"] = g.get("assist" + n, "") or g.get("assists" + n, "")
                r[f"{side}_top_pir"] = g.get("rating" + n, "")
            r["arena"] = g.get("arena", "") or g.get("stadium", ""); r["place"] = g.get("place", "") or g.get("city", "")
            r["attendance"] = num(g.get("attendance", "").replace(",", "").replace(".", "")) if g.get("attendance") else None
            r["officials"] = g.get("referee", "") or g.get("referees", "")
            r["stage_hint"] = (g.get("series", "") or "")[:80]
            r["report_url"] = P.get("report", "").strip()
            r["source_url"] = url + ("#" + g["id"].strip('"').replace(" ", "_") if g.get("id") else "")
            r["page_kind"] = kind
            rows.append(r)
# dedupe identical games appearing on main + stage pages
seen, out = set(), []
for r in rows:
    k = (r["competition"], r["date"], r["home_team"], r["away_team"], r["home_pts"], r["away_pts"])
    if k in seen: continue
    seen.add(k); out.append(r)
os.makedirs(os.path.join(D, "data"), exist_ok=True)
with open(os.path.join(D, "data", "wiki_games.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
from collections import Counter
c = Counter((r["competition"], r["season"]) for r in out)
for k in sorted(c): print(k, c[k])

# ---- results grids (#invoke:Sports results): home row x away column final scores, no dates ----
grid = []
boxes_per_page = Counter(r["source_url"].split("#")[0] for r in rows)
for comp, season, kind, st, url in pages:
    if st != "200" or "Women" in url or url not in rec: continue
    t = gzip.open(os.path.join(D, rec[url]["raw_path"])).read().decode("utf-8", "replace")
    gi = 0
    for m in re.finditer(r"""data-mw=(?:'([^']*)'|"([^"]*)")""", t):
        try: j = json.loads(html.unescape(m.group(1) or m.group(2)))
        except Exception: continue
        for p in j.get("parts", []):
            if not isinstance(p, dict) or "template" not in p: continue
            if "sports results" not in p["template"]["target"].get("wt", "").lower(): continue
            gi += 1
            kv = {}
            for k, v in p["template"]["params"].items():
                v = v.get("wt", "")
                if k.isdigit() and "=" in v:
                    k, v = v.split("=", 1)
                kv[k.strip()] = v.strip()
            names = {k[5:]: clean(v) for k, v in kv.items() if k.startswith("name_")}
            for k, v in kv.items():
                mm = re.fullmatch(r"match_([A-Za-z0-9]+)_([A-Za-z0-9]+)(?:_?(\d))?", k)
                if not mm: continue
                h, a = qpair(clean(v))
                if h is None: continue
                grid.append(dict(competition=COMPNAME[comp], season=season.replace("–", "-"), grid_no=gi,
                                 home_team=names.get(mm.group(1), mm.group(1)), away_team=names.get(mm.group(2), mm.group(2)),
                                 home_pts=h, away_pts=a, ot_note="OT" if "OT" in v or "ot" in v.lower().split("–")[-1] else "",
                                 page_has_boxes=boxes_per_page.get(url, 0), source_url=url))
if grid:
    with open(os.path.join(D, "data", "wiki_grid_results.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(grid[0].keys())); w.writeheader(); w.writerows(grid)
    c = Counter((r["competition"], r["season"]) for r in grid)
    print("GRID"); [print(k, c[k]) for k in sorted(c)]
