"""Grey Cup 2021-2026 (108th-113th) Wikipedia pages: line score by quarter, individual statistics, officials."""
import csv, gzip, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
import wikitables as W
from parse_cfl import page, TEAMS, team_of  # noqa (parse_cfl runs on import and rewrites its CSVs; harmless)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORD = {2021: "108th", 2022: "109th", 2023: "110th", 2024: "111th", 2025: "112th", 2026: "113th"}
ls, ps, offs = [], [], []
for y, o in ORD.items():
    url = f"https://en.wikipedia.org/wiki/{o}_Grey_Cup"
    t = page(url)
    if not t: print("missing", url); continue
    hs = W.headings(t)
    for tb in W.tables(t):
        g = tb["grid"]
        if not g: continue
        h0 = [c["text"] for c in g[0]]
        if h0[1:6] == ["1", "2", "3", "4", "Total"] or (len(h0) > 5 and h0[1:5] == ["1", "2", "3", "4"]):
            for r in g[1:]:
                cells = [c["text"] for c in r]
                ls.append(dict(competition="CFL", season=y, game=f"{o} Grey Cup", team=team_of(cells[0]) or cells[0],
                               **{h0[i] if h0[i] != "Total" else "total": cells[i] for i in range(1, len(h0))}, source_url=url))
        sec = W.section_of(hs, tb["offset"])
        if sec.get(3, "").lower().startswith("individual") or sec.get(2, "").lower().startswith("individual"):
            cat = None; hdr = None
            for r in g:
                cells = [c["text"] for c in r]
                if len(set(cells)) == 1 and cells[0]:
                    cat = cells[0]; hdr = None; continue
                if cells and cells[0] == "Player":
                    hdr = cells; continue
                if hdr and cat:
                    team = team_of(cat)
                    for k, v in zip(hdr[1:], cells[1:]):
                        ps.append(dict(competition="CFL", season=y, game=f"{o} Grey Cup", team=team, category=cat.split()[-1],
                                       player=cells[0], stat=k, value=v, source_url=url))
    i = t.find('id="Officials"')
    if i > 0:
        j = t.find("<h2", i + 10); sec = t[i:j]
        for li in re.findall(r"<li[^>]*>(.*?)</li>", sec, re.S):
            txt = W.clean(li)
            m = re.match(r"(.+?)\s*[:–—-]\s*(.+)", txt)
            if m: offs.append(dict(competition="CFL", season=y, game=f"{o} Grey Cup", role=m.group(1), official=m.group(2), source_url=url))
        if not re.findall(r"<li", sec):
            for tb in W.tables(sec):
                for r in tb["grid"]:
                    c = [x["text"] for x in r]
                    if len(c) >= 2 and c[0] != c[1]: offs.append(dict(competition="CFL", season=y, game=f"{o} Grey Cup", role=c[0], official=c[1], source_url=url))
D = os.path.join(ROOT, "data")
for name, rows in [("cfl_greycup_linescore.csv", ls), ("cfl_greycup_player_stats.csv", ps), ("cfl_greycup_officials.csv", offs)]:
    if rows:
        keys = []
        for r in rows:
            for k in r:
                if k not in keys: keys.append(k)
        with open(os.path.join(D, name), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)
    print(name, len(rows))
import collections
print(collections.Counter(r["season"] for r in offs), collections.Counter(r["season"] for r in ps), collections.Counter(r["season"] for r in ls))
