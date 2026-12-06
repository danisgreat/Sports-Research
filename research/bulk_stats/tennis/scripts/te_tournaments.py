"""TennisExplorer ATP/WTA tour-level singles 2021-2026 -> data/tournaments.csv, data/matches.csv.
Odds cells are removed by class name before storage (te_common.sanitize); no odds value is parsed or stored."""
import csv, html, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, HostStopped
from te_common import sanitize
D = sys.argv[1]
YEARS = [int(y) for y in (sys.argv[2].split(",") if len(sys.argv) > 2 else "2026,2025,2024,2023,2022,2021".split(","))]
F = Fetcher(D, delay=1.5)
BASE = "https://www.tennisexplorer.com"
TOURS = {"ATP": "atp-men", "WTA": "wta-women"}
EXCL = re.compile(r"chall|exhib|laver cup|hopman|united cup|davis cup|billie jean|fed cup|atp cup|olymp|next gen|garden cup|"
                  r"world tennis league|six kings|kings|ultimate tennis|uts|mubadala|showdown|invitational|league|"
                  r"battle|cup of|tie break tens|wta 125|125k|itf|\bm25\b|\bw\d{2,3}\b|a racquet|charity|team", re.I)
SLAMS = re.compile(r"australian open|french open|roland garros|wimbledon|us open", re.I)


def text(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def prize_value(p):
    m = re.sub(r"[^\d]", "", p or "")
    return int(m) if m else 0


def tier(tour, name, prize, draw):
    if SLAMS.search(name) and draw >= 96:
        return "Grand Slam"
    if draw <= 12 and prize >= 4_000_000:
        return "Tour Finals"
    if tour == "ATP":
        if prize >= 4_500_000: return "Masters 1000 (inferred)"
        if prize >= 1_400_000: return "500 (inferred)"
        return "250 (inferred)"
    if prize >= 2_000_000: return "WTA 1000 (inferred)"
    if prize >= 600_000: return "WTA 500 (inferred)"
    return "WTA 250 (inferred)"


def calendar(tour, year):
    url = f"{BASE}/calendar/{TOURS[tour]}/{year}/"
    st, body = F.get(url, f"tennisexplorer/calendar/{TOURS[tour]}_{year}.html", sanitize=sanitize)
    out = []
    if st != 200:
        return out
    t = re.sub(r"\s+", " ", body.decode())
    for tr in re.findall(r"<tr\b[^>]*>.*?</tr>", t):
        m = re.search(r'<td class="first shortdate[^"]*"[^>]*>(.*?)</td>\s*<th class="t-name"[^>]*>(.*?)</th>(.*)', tr)
        if not m:
            continue
        start = text(m.group(1))
        a = re.search(r'href="(/[^"]+/\d{4}/[^"]+/)"', m.group(2))
        if not a:
            continue
        name = text(m.group(2))
        rest = m.group(3)
        surf = re.search(r'<td class="s-color"[^>]*>\s*<span class="([^"]*)"[^>]*(?:title="([^"]*)")?', rest)
        tds = re.findall(r'<td class="([^"]*)"[^>]*>(.*?)</td>', rest)
        prize = next((text(c) for k, c in tds if k.startswith("tr")), "")
        draw = next((text(c) for k, c in tds if k == "draw"), "")
        winner = next((text(c) for k, c in tds if k == "t-name"), "")
        out.append(dict(tour=tour, year=year, start_date=start, name=name, path=a.group(1),
                        surface_class=(surf.group(1) if surf else ""), prize=prize, draw=draw, winner=winner, calendar_url=url))
    return out


def setval(v, opp):
    v = v.strip()
    if not v:
        return "", ""
    if len(v) > 1 and v[0] == "6" and opp.strip()[:1] == "7":
        return "6", v[1:]
    if len(v) > 1 and v[0] == "7" and opp.strip()[:1] == "6" and len(opp.strip()) > 1:
        return "7", ""
    return v, ""


def parse_tournament(body, tinfo, url):
    t = re.sub(r"\s+", " ", body.decode())
    head = re.search(r"<h1[^>]*>.*?</h1>(.*?)(?:<table|$)", t)
    info = text(head.group(0))[:400] if head else ""
    hm = re.search(r"\(([^()]*\b(?:hard|clay|grass|indoors|carpet)[^()]*)\)", info, re.I)
    surface = ""
    if hm:
        parts = [p.strip() for p in hm.group(1).split(",")]
        surface = next((p for p in parts if re.search(r"hard|clay|grass|indoor|carpet", p, re.I)), "")
    matches = []
    rows = re.findall(r"<tr\b([^>]*)>(.*?)</tr>", t)
    i = 0
    start_y = int(tinfo["start_date"][-4:]) if re.search(r"\d{4}$", tinfo["start_date"]) else tinfo["year"]
    start_m = int(tinfo["start_date"][3:5]) if re.match(r"\d\d\.\d\d\.", tinfo["start_date"]) else 1
    while i < len(rows) - 1:
        a1, r1 = rows[i]
        if 'class="first time' not in r1:
            i += 1; continue
        a2, r2 = rows[i + 1]
        c1 = re.findall(r'<td\b([^>]*)>(.*?)</td>', r1)
        c2 = re.findall(r'<td\b([^>]*)>(.*?)</td>', r2)
        cls = lambda a: (re.search(r'class="([^"]*)"', a) or [None, ""])[1]
        dt = text(c1[0][1])
        rnd = text(c1[1][1]) if len(c1) > 1 else ""
        def side(cells):
            name_cell = next((c for a, c in cells if cls(a) == "t-name"), "")
            href = re.search(r'href="/player/([^"/]+)/', name_cell)
            nm = text(name_cell)
            seed = ""
            sm = re.search(r"\(([^)]*)\)\s*$", nm)
            if sm:
                seed = sm.group(1); nm = nm[:sm.start()].strip()
            res = next((text(c) for a, c in cells if cls(a) == "result"), "")
            sc = [text(c) for a, c in cells if cls(a) == "score"]
            return nm, (href.group(1) if href else ""), seed, res, sc
        n1, p1, s1, res1, sc1 = side(c1)
        n2, p2, s2, res2, sc2 = side(c2)
        mid = re.search(r'match-detail/\?id=(\d+)', r1 + r2)
        dm = re.match(r"(\d\d)\.(\d\d)\.\s*(\d\d:\d\d)?", dt)
        date_iso, tm = "", ""
        if dm:
            mo = int(dm.group(2)); y = start_y if mo >= start_m else start_y + 1
            date_iso = f"{y:04d}-{mo:02d}-{dm.group(1)}"; tm = dm.group(3) or ""
        sets_w, sets_l, scores = [], [], []
        for k in range(min(len(sc1), len(sc2))):
            g1, tb1 = setval(sc1[k], sc2[k]); g2, tb2 = setval(sc2[k], sc1[k])
            if g1 == "" and g2 == "":
                continue
            tb = tb1 or tb2
            scores.append(f"{g1}-{g2}" + (f"({tb})" if tb else ""))
        best_of = 5 if (tinfo["tour"] == "ATP" and tinfo["tier"] == "Grand Slam") else 3
        need = (best_of + 1) // 2
        try:
            won = int(res1 or 0)
        except ValueError:
            won = 0
        if not scores:
            status = "walkover_or_unplayed"
        elif won >= need:
            status = "completed"
        else:
            status = "incomplete_retirement_inferred"
        matches.append(dict(tour=tinfo["tour"], season=tinfo["year"], tournament=tinfo["name"], tournament_path=tinfo["path"],
                            tier=tinfo["tier"], surface=surface, round=rnd, date=date_iso, start_time_as_written=tm,
                            match_id=mid.group(1) if mid else "", winner_name=n1, winner_id=p1, winner_seed=s1,
                            loser_name=n2, loser_id=p2, loser_seed=s2, winner_sets=res1, loser_sets=res2,
                            score=" ".join(scores), best_of=best_of, status=status, source_url=url))
        i += 2
    return matches, surface, info


TF = ["tour", "year", "tier", "name", "start_date", "surface", "prize", "draw", "winner", "path", "source_url", "calendar_url",
      "http_status", "matches"]
MF = ["tour", "season", "tournament", "tournament_path", "tier", "surface", "round", "date", "start_time_as_written", "match_id",
      "winner_name", "winner_id", "winner_seed", "loser_name", "loser_id", "loser_seed", "winner_sets", "loser_sets", "score",
      "best_of", "status", "source_url"]
os.makedirs(os.path.join(D, "data"), exist_ok=True)
tours_rows, match_rows, excluded = [], [], []
try:
    for year in YEARS:
        for tour in ("ATP", "WTA"):
            for ti in calendar(tour, year):
                prize, draw = prize_value(ti["prize"]), int(re.sub(r"\D", "", ti["draw"]) or 0)
                minprize = 350_000 if tour == "ATP" else 190_000
                if EXCL.search(ti["name"]) or prize < minprize or (draw < 28 and not (draw <= 12 and prize >= 4_000_000)):
                    excluded.append(dict(tour=tour, year=year, name=ti["name"], prize=ti["prize"], draw=ti["draw"],
                                         reason="excluded by name/prize/draw filter (not tour-level singles)"))
                    continue
                ti["tier"] = tier(tour, ti["name"], prize, draw)
                url = BASE + ti["path"]
                st, body = F.get(url, "tennisexplorer/tournaments/" + ti["path"].strip("/").replace("/", "_") + ".html",
                                 sanitize=sanitize)
                n = 0
                if st == 200:
                    ms, surface, info = parse_tournament(body, ti, url)
                    ti["surface"] = surface
                    match_rows += ms; n = len(ms)
                ti.update(source_url=url, http_status=st, matches=n)
                tours_rows.append(ti)
                print(year, tour, ti["name"], ti["tier"], n, flush=True)
except HostStopped as e:
    print("HOST STOPPED", e, flush=True)
with open(os.path.join(D, "data", "tournaments.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=TF, extrasaction="ignore"); w.writeheader(); w.writerows(tours_rows)
with open(os.path.join(D, "data", "matches.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=MF, extrasaction="ignore"); w.writeheader(); w.writerows(match_rows)
with open(os.path.join(D, "data", "_excluded_events.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["tour", "year", "name", "prize", "draw", "reason"]); w.writeheader(); w.writerows(excluded)
print("DONE", len(tours_rows), "tournaments", len(match_rows), "matches", flush=True)
