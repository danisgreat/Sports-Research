"""Parse fetched Wikipedia pages (raw/wiki) -> data/wiki_*.csv. Usage: wiki_parse.py DIR"""
import csv, gzip, os, re, sys
from bs4 import BeautifulSoup
D = sys.argv[1]
pages = list(csv.DictReader(open(os.path.join(D, "data", "_wiki_pages.csv"), encoding="utf-8")))
rec = {r["url"]: r["raw_path"] for r in csv.DictReader(open(os.path.join(D, "RECEIPTS.csv"), encoding="utf-8")) if r["http_status"] == "200"}
SC = re.compile(r"(\d+)\s*[–\-]\s*(\d+)")


def clean(el):
    if el is None:
        return ""
    for x in el.find_all(["sup", "style"]):
        x.decompose()
    for x in el.find_all(class_=["flagicon", "reference", "mw-ref"]):
        x.decompose()
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()


def grid(table):
    """table -> list of rows of (text, cell) with rowspan/colspan expanded."""
    rows, span = [], {}
    for tr in table.find_all("tr"):
        if tr.find_parent("table") is not table:
            continue
        row, ci = [], 0
        cells = tr.find_all(["th", "td"], recursive=False)
        k = 0
        while k < len(cells) or (ci in span):
            if ci in span:
                txt, c, left = span[ci]
                row.append((txt, c)); left -= 1
                if left: span[ci] = (txt, c, left)
                else: del span[ci]
                ci += 1; continue
            c = cells[k]; k += 1
            txt = clean(BeautifulSoup(str(c), "lxml"))
            cs = int(re.sub(r"\D", "", c.get("colspan", "1")) or 1); rs = int(re.sub(r"\D", "", c.get("rowspan", "1")) or 1)
            for _ in range(cs):
                row.append((txt, c))
                if rs > 1: span[ci] = (txt, c, rs - 1)
                ci += 1
        rows.append(row)
    return rows


def section_tables(soup, ids):
    """tables after a heading whose id is in ids, until the next h2."""
    out = []
    for h in soup.find_all(["h2", "h3"]):
        if h.get("id") in ids:
            lvl = h.name
            node = h.find_parent("div", class_="mw-heading") or h
            for sib in node.find_all_next():
                if (sib.name == "h2" and sib is not h) or (sib.name == "div" and sib is not node and "mw-heading2" in (sib.get("class") or [])):
                    break
                if sib.name == "table" and "wikitable" in (sib.get("class") or []):
                    out.append(sib)
            break
    return out


fb_rows, goal_rows, mat_rows, pers_rows, chg_rows = [], [], [], [], []
for p in pages:
    if p["http_status"] != "200":
        continue
    code, season, url = p["competition_code"], p["season"], p["url"]
    soup = BeautifulSoup(gzip.open(os.path.join(D, rec[url])).read(), "lxml")
    # 1. footballboxes
    for n, fb in enumerate(soup.find_all("div", class_="footballbox")):
        head = fb.find_previous(["h2", "h3", "h4"])
        d = fb.find(class_="bday"); tm = fb.find(class_="ftime")
        sc = clean(fb.find(class_="fscore"))
        m = SC.search(sc)
        fr = fb.find(class_="fright"); loc = fr.find(itemprop="location") if fr else None
        att = ref = ""
        if fr:
            for dv in fr.find_all("div", recursive=False):
                t = clean(dv)
                if t.startswith("Attendance"): att = re.sub(r"\D", "", t.split(":", 1)[-1])
                if t.startswith("Referee"): ref = t.split(":", 1)[-1].strip()
        pen = fb.find(class_="fpenscore") or None
        pens = clean(pen) if pen else ""
        row = dict(competition_code=code, season=season, page_title=p["title"], section=clean(head) if head else "", box_index=n,
                   date=d.get_text(strip=True) if d else "", time_as_written=clean(tm),
                   home_team=clean(fb.find(class_="fhome")), away_team=clean(fb.find(class_="faway")),
                   score_as_written=sc, home_score=m.group(1) if m else "", away_score=m.group(2) if m else "",
                   aet=int("a.e.t" in sc), penalties_as_written=pens, venue=clean(loc), attendance=att, referee=ref, source_url=url)
        row["box_id"] = f"{code}-{season}-wiki-{p['title'].split()[-2] if len(p['title'].split())>1 else ''}-{n}"
        fb_rows.append(row)
        for side, cls in (("home", "fhgoal"), ("away", "fagoal")):
            td = fb.find(class_=cls)
            if not td: continue
            for li in td.find_all("li"):
                t = clean(li)
                mins = re.findall(r"(\d+)(?:\+(\d+))?'\s*(\((?:pen\.|o\.g\.|p|og)\))?", t)
                player = re.split(r"\s\d+(?:\+\d+)?'", t)[0].strip()
                for mm in mins:
                    goal_rows.append(dict(competition_code=code, season=season, box_id=row["box_id"], date=row["date"], side=side,
                                          team=row[side + "_team"], player=player, minute=mm[0], added_time=mm[1],
                                          penalty=int("pen" in mm[2]), own_goal=int("o.g" in mm[2] or "og" in mm[2]), source_url=url))
    # 2. results matrices (Home \ Away)
    page_mat = []
    for t in soup.find_all("table", class_="wikitable"):
        first = t.find("th")
        if not first or not ("Home" in first.get_text() and "Away" in first.get_text()):
            continue
        g = grid(t)
        if len(g) < 3: continue
        header = g[0][1:]
        body = [r for r in g[1:] if r]
        abbrs = [h[0] for h in header]
        for i, r in enumerate(body):
            home = r[0][0]
            for j, (txt, c) in enumerate(r[1:]):
                if j >= len(abbrs) or j == i: continue
                scores = SC.findall(txt)
                if not scores: continue
                hrefs = [a.get("href", "") for a in c.find_all("a")] if c is not None else []
                for leg, (a, b) in enumerate(scores, 1):
                    page_mat.append(dict(competition_code=code, season=season, home_team=home,
                                         away_team=body[j][0][0] if j < len(body) else abbrs[j], away_abbr=abbrs[j],
                                         leg=leg, home_score=a, away_score=b, cell_as_written=txt, match_report_link=hrefs[0] if hrefs else "",
                                         source_url=url))
    ab = {r["away_abbr"]: r["away_team"] for r in page_mat if r["away_abbr"] != r["away_team"]}
    legs = {}
    for r in page_mat:
        r["home_team"] = ab.get(r["home_team"], r["home_team"]); r["away_team"] = ab.get(r["away_team"], r["away_team"])
        k = (r["home_team"], r["away_team"]); legs[k] = legs.get(k, 0) + 1; r["leg"] = legs[k]
    mat_rows.extend(page_mat)
    # 3. personnel
    for t in section_tables(soup, {"Personnel_and_kits", "Personnel_and_sponsoring", "Personnel_and_sponsorship", "Personnel_and_sponsors"})[:1]:
        g = grid(t)
        hdr = [h[0].lower() for h in g[0]]
        ti = next((k for k, h in enumerate(hdr) if h.startswith(("team", "club"))), 0)
        mi = next((k for k, h in enumerate(hdr) if "manager" in h or "coach" in h), None)
        if mi is None: continue
        for r in g[1:]:
            if len(r) > max(ti, mi) and r[ti][0] and r[ti][0] != g[0][ti][0]:
                pers_rows.append(dict(competition_code=code, season=season, team=r[ti][0], manager=r[mi][0],
                                      table_column=g[0][mi][0], source_url=url))
    # 4. managerial changes
    for t in section_tables(soup, {"Managerial_changes", "Coaching_changes"}):
        g = grid(t)
        if len(g) < 2: continue
        nh = 1
        hdr = [h[0].lower() for h in g[0]]
        if all(c is not None and c.name == "th" for _, c in g[1]) and len(g[1]) == len(g[0]):
            hdr = [(a + " " + b[0].lower()) if b[0].lower() != a else a for a, b in zip(hdr, g[1])]; nh = 2
        def col(*keys):
            for x in keys:
                k = next((k for k, h in enumerate(hdr) if x in h), None)
                if k is not None: return k
            return None
        c = dict(team=col("team", "club"), outgoing=col("outgoing"), manner=col("manner"), vacancy=col("vacancy", "departed", "exit date", "date of leaving"),
                 position=col("position"), incoming=col("incoming", "replaced"),
                 appointed=col("appointment", "appointed", "arrived", "incoming date", "date of joining"))
        if c["outgoing"] is None or c["incoming"] is None: continue
        for r in g[nh:]:
            if len(r) < len(hdr) or r[c["outgoing"]][0] == g[0][c["outgoing"]][0]: continue
            chg_rows.append({k: (r[v][0] if v is not None and v < len(r) else "") for k, v in c.items()} |
                            dict(competition_code=code, season=season, source_url=url))


def wr(name, rows):
    if not rows: print("no rows", name); return
    keys = list(rows[0].keys())
    with open(os.path.join(D, "data", name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    print(name, len(rows))
wr("wiki_footballbox_matches.csv", fb_rows); wr("wiki_footballbox_goals.csv", goal_rows)
wr("wiki_results_matrix.csv", mat_rows); wr("wiki_managers_season.csv", pers_rows); wr("wiki_managerial_changes.csv", chg_rows)
from collections import Counter
print(Counter((r["competition_code"], r["season"]) for r in mat_rows))
print(Counter((r["competition_code"], r["season"]) for r in pers_rows))
print(Counter((r["competition_code"], r["season"]) for r in chg_rows))
