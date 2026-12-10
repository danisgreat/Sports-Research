"""TennisExplorer (www.tennisexplorer.com, ml.source_audit ALLOWED) lower-tier results for tennis_r2:
ATP Challenger, WTA 125, ITF (women; TE has no ITF men calendar), Davis Cup, Billie Jean King Cup, United Cup and other events that
round one (tennis/data/tournaments.csv) left out. Saves odds-sanitised raw pages (raw/tennisexplorer/) + tidy results tables
data/te_lower_events.csv and data/te_lower_matches.csv (scores, rounds, dates only: TE has no serve/return stats).
Usage: fetch_te_lower.py [years...]   default 2026 2025 2024 2023 2022 2021. Resumable (RECEIPTS cache). Exit 3 if host stopped."""
import csv, html, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from fetchlib import Fetcher, HostStopped, Refused
from te_common import sanitize
YEARS = [int(y) for y in (sys.argv[1:] or "2026 2025 2024 2023 2022 2021".split())]
F = Fetcher(ROOT, delay=2.0)
PARSE_ONLY = bool(os.environ.get("TE_PARSE_ONLY"))   # no network: rebuild data/te_lower_*.csv from cached raw pages only
BASE = "https://www.tennisexplorer.com"
CUTOFF = "2026-12-09"
ROUND1 = set()
p1 = os.path.join(os.path.dirname(ROOT), "tennis", "data", "tournaments.csv")
for r in csv.DictReader(open(p1, newline="", encoding="utf-8")):
    ROUND1.add(r["path"])

def text(s): return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()

def klass(tour, name, path, prize="", draw=""):
    n = name.lower()
    if re.search(r"davis cup", n): return "Davis Cup"
    if re.search(r"billie jean|fed cup|bjk", n): return "Billie Jean King Cup"
    if "united cup" in n: return "United Cup"
    if "atp cup" in n: return "ATP Cup"
    if "chall" in n: return "ATP Challenger" if tour == "ATP" else "WTA 125/Challenger"
    if re.search(r"\b125\b|125k", n): return "WTA 125"
    pv = int(re.sub(r"\D", "", prize) or 0); dv = int(re.sub(r"\D", "", draw) or 0)
    if tour == "WTA" and 100000 <= pv <= 130000 and dv >= 28 and not re.search(r"itf|asian games", n): return "WTA 125 (inferred: prize 100-130k, draw 32)"
    if re.search(r"\bitf\b|\b[mw]\d{2,3}\b", n) or (tour == "WTA" and re.search(r"-itf/", path)): return "ITF"
    if re.search(r"next gen|laver|olymp|exhib|hopman|utr|showdown|kings|mubadala|invitation|world tennis league", n): return "Exhibition/other team"
    return "Other (not in round one)"

def calendar(tour, year):
    seg = {"ATP": "atp-men", "WTA": "wta-women"}[tour]
    url = f"{BASE}/calendar/{seg}/{year}/"
    if PARSE_ONLY and url not in F.done: return []
    st, body = F.get(url, f"tennisexplorer/calendar/{seg}_{year}.html", sanitize=sanitize)
    out = []
    if st != 200: return out
    t = re.sub(r"\s+", " ", body.decode())
    for tr in re.findall(r"<tr\b[^>]*>.*?</tr>", t):
        m = re.search(r'<td class="first shortdate[^"]*"[^>]*>(.*?)</td>\s*<th class="t-name"[^>]*>(.*?)</th>(.*)', tr)
        if not m: continue
        a = re.search(r'href="(/[^"]+/\d{4}/[^"]+/)"', m.group(2))
        if not a: continue
        tds = re.findall(r'<td class="([^"]*)"[^>]*>(.*?)</td>', m.group(3))
        out.append(dict(tour=tour, year=year, start_date=text(m.group(1)), name=text(m.group(2)), path=a.group(1),
                        prize=next((text(c) for k, c in tds if k.startswith("tr")), ""),
                        draw=next((text(c) for k, c in tds if k == "draw"), ""), calendar_url=url))
    return out

def setval(v, opp):
    v = v.strip()
    if not v: return "", ""
    if len(v) > 1 and v[0] == "6" and opp.strip()[:1] == "7": return "6", v[1:]
    if len(v) > 1 and v[0] == "7" and opp.strip()[:1] == "6" and len(opp.strip()) > 1: return "7", ""
    return v, ""

def parse(body, ti, url):
    t = re.sub(r"\s+", " ", body.decode())
    rows = re.findall(r"<tr\b([^>]*)>(.*?)</tr>", t)
    start_y = int(ti["start_date"][-4:]) if re.search(r"\d{4}$", ti["start_date"]) else ti["year"]
    start_m = int(ti["start_date"][3:5]) if re.match(r"\d\d\.\d\d\.", ti["start_date"]) else 1
    out = []; i = 0
    cls = lambda a: (re.search(r'class="([^"]*)"', a) or [None, ""])[1]
    while i < len(rows) - 1:
        a1, r1 = rows[i]
        if 'class="first time' not in r1:
            i += 1; continue
        a2, r2 = rows[i + 1]
        c1 = re.findall(r'<td\b([^>]*)>(.*?)</td>', r1); c2 = re.findall(r'<td\b([^>]*)>(.*?)</td>', r2)
        dt = text(c1[0][1]); rnd = text(c1[1][1]) if len(c1) > 1 else ""
        def side(cells):
            nc = next((c for a, c in cells if cls(a) == "t-name"), "")
            hr = re.search(r'href="/player/([^"/]+)/', nc); nm = text(nc)
            sm = re.search(r"\(([^)]*)\)\s*$", nm); seed = ""
            if sm: seed = sm.group(1); nm = nm[:sm.start()].strip()
            return nm, (hr.group(1) if hr else ""), seed, next((text(c) for a, c in cells if cls(a) == "result"), ""), [text(c) for a, c in cells if cls(a) == "score"]
        n1, p1_, s1, res1, sc1 = side(c1); n2, p2, s2, res2, sc2 = side(c2)
        mid = re.search(r'match-detail/\?id=(\d+)', r1 + r2)
        dm = re.match(r"(\d\d)\.(\d\d)\.\s*(\d\d:\d\d)?", dt); date_iso = ""
        if dm:
            mo = int(dm.group(2)); y = start_y if mo >= start_m else start_y + 1
            date_iso = f"{y:04d}-{mo:02d}-{dm.group(1)}"
        scores = []
        for k in range(min(len(sc1), len(sc2))):
            g1, tb1 = setval(sc1[k], sc2[k]); g2, tb2 = setval(sc2[k], sc1[k])
            if g1 == "" and g2 == "": continue
            scores.append(f"{g1}-{g2}" + (f"({tb1 or tb2})" if (tb1 or tb2) else ""))
        out.append(dict(competition_class=ti["klass"], tour=ti["tour"], season=ti["year"], tournament=ti["name"], tournament_path=ti["path"],
                        round=rnd, date=date_iso, match_id=mid.group(1) if mid else "", side1_name=n1, side1_id=p1_, side1_seed=s1,
                        side2_name=n2, side2_id=p2, side2_seed=s2, side1_sets=res1, side2_sets=res2, score=" ".join(scores),
                        status="scored" if scores else "no_score_walkover_or_unplayed", source_url=url))
        i += 2
    return out

EF = ["competition_class", "tour", "year", "name", "start_date", "path", "prize", "draw", "source_url", "http_status", "matches", "first_date", "last_date"]
MF = ["competition_class", "tour", "season", "tournament", "tournament_path", "round", "date", "match_id", "side1_name", "side1_id", "side1_seed",
      "side2_name", "side2_id", "side2_seed", "side1_sets", "side2_sets", "score", "status", "source_url"]
os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
rc = 0
for year in YEARS:
    ev_rows, m_rows = [], []
    try:
        for tour in ("ATP", "WTA"):
            cal = calendar(tour, year)
            todo = [e for e in cal if e["path"] not in ROUND1]
            print(year, tour, "calendar", len(cal), "events; not in round one:", len(todo), flush=True)
            for ti in todo:
                ti["klass"] = klass(tour, ti["name"], ti["path"], ti["prize"], ti["draw"])
                url = BASE + ti["path"]
                if PARSE_ONLY and url not in F.done:
                    ev_rows.append(dict(competition_class=ti["klass"], tour=tour, year=year, name=ti["name"], start_date=ti["start_date"], path=ti["path"],
                                        prize=ti["prize"], draw=ti["draw"], source_url=url, http_status="not_fetched", matches=0, first_date="", last_date=""))
                    continue
                st, body = F.get(url, "tennisexplorer/tournaments/" + ti["path"].strip("/").replace("/", "_") + ".html", sanitize=sanitize)
                ms = parse(body, ti, url) if st == 200 and body else []
                ds = sorted(m["date"] for m in ms if m["date"] and m["date"] <= CUTOFF)   # last_date never beyond the 9 Dec 2026 data cutoff
                ev_rows.append(dict(competition_class=ti["klass"], tour=tour, year=year, name=ti["name"], start_date=ti["start_date"], path=ti["path"],
                                    prize=ti["prize"], draw=ti["draw"], source_url=url, http_status=st, matches=len(ms),
                                    first_date=ds[0] if ds else "", last_date=ds[-1] if ds else ""))
                m_rows += ms
    except HostStopped as e:
        print("HOST STOPPED", e, flush=True); rc = 3
    except Refused as e:
        print("REFUSED", e, flush=True); rc = 3
    finally:
        for name, fields, rows in (("te_lower_events_%d.csv" % year, EF, ev_rows), ("te_lower_matches_%d.csv" % year, MF, m_rows)):
            with open(os.path.join(ROOT, "data", name), "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
        print(year, "written", len(ev_rows), "events", len(m_rows), "matches", flush=True)
    if rc: sys.exit(rc)
print("DONE", flush=True)
