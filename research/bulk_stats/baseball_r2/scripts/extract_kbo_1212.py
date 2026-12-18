"""Offline extractor: raw/kbo_players_1212 (eng.koreabaseball.com; original source).
Outputs data/kbo_team_player_season_2026_{batting,pitching}.csv(.gz), kbo_player_bio.csv, kbo_player_career_by_year.csv, kbo_player_gamelog_2026.csv,
kbo_player_last5_games.csv.  Salary field is removed in the downloader transform (not stored).  Rate columns kept with suffix _printed."""
import csv, gzip, os, re, html, glob, collections
from html.parser import HTMLParser
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
os.chdir(B)
rec = {}
for r in csv.DictReader(open("raw/kbo_players_1212/RECEIPTS.csv", newline="", encoding="utf-8")):
    if r["http_status"] == "200" and r["raw_path"]: rec[r["url"]] = r
class TP(HTMLParser):
    def __init__(self):
        super().__init__(); self.tables = []; self.row = None; self.cell = None; self.depth = 0; self.href = None
    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "table": self.tables.append([])
        elif tag == "tr" and self.tables: self.row = []
        elif tag in ("td", "th") and self.row is not None: self.cell = [""]; self.href = None
        elif tag == "a" and self.cell is not None: self.href = a.get("href")
    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append((re.sub(r"\s+", " ", self.cell[0]).strip(), self.href)); self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.row: self.tables[-1].append(self.row)
            self.row = None
    def handle_data(self, d):
        if self.cell is not None: self.cell[0] += d
def tables(t):
    p = TP(); p.feed(t); return p.tables
def rd(r): return gzip.open(r["raw_path"]).read().decode("utf8", "replace")
RATE = {"AVG", "SLG", "OBP", "OPS", "ERA", "WHIP", "OAVG", "SBPCT", "BB/K", "XBH/H", "RISP", "PH", "WPCT"}
def col(c): return c.lower().replace("/", "_per_") + ("_printed" if c in RATE else "")
def pc(h):
    m = re.search(r"pcode=(\d+)", h or ""); return m.group(1) if m else ""
def prov(u, r): return dict(source_url=u, retrieved_at=r["retrieved_at"], source_type="original")
out = collections.defaultdict(list)
# team pages (2026 season, listed players)
for u, r in sorted(rec.items()):
    m = re.search(r"/Stats/(Batting|Pitching)ByTeams(02)?\.aspx\?codeTeam=(\w+)", u)
    if not m: continue
    kind, part, team = m.group(1).lower(), m.group(2) or "01", m.group(3)
    for tb in tables(rd(r)):
        if not tb or not tb[0] or tb[0][0][0] != "PLAYER": continue
        hdr = [c[0] for c in tb[0]]
        for row in tb[1:]:
            d = dict(zip(hdr, [c[0] for c in row])); pcode = pc(row[0][1])
            out[("team", kind)].append((pcode, team, part, d, prov(u, r)))
for kind in ("batting", "pitching"):
    merged = {}
    for pcode, team, part, d, pv in out[("team", kind)]:
        k = (pcode or d["PLAYER"], d["TEAM"])
        e = merged.setdefault(k, dict(season=2026, team_code=team, pcode=pcode, player=d["PLAYER"], team=d["TEAM"], source_url=pv["source_url"], retrieved_at=pv["retrieved_at"], source_type="original"))
        for c, v in d.items():
            if c not in ("PLAYER", "TEAM"): e[col(c)] = v
        e["source_url"] += "|" + pv["source_url"] if pv["source_url"] not in e["source_url"] else ""
    rows = list(merged.values())
    keys = []
    for e in rows:
        for k in e:
            if k not in keys: keys.append(k)
    with open(f"data/kbo_team_player_season_2026_{kind}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys, restval=""); w.writeheader(); w.writerows(rows)
    print("kbo_team_player_season_2026_" + kind, len(rows))
# player pages (GameLogs page lists every month of the current season, 2026, one table per month)
bio, career, glog, last5, season = [], [], [], [], []
for u, r in sorted(rec.items()):
    m = re.search(r"/PlayerInfo(Hitter|Pitcher)/(Summary|GameLogs)\.aspx\?pcode=(\d+)", u)
    if not m: continue
    kind, page, pcode = m.group(1).lower(), m.group(2), m.group(3)
    t = rd(r); pv = prov(u, r)
    txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "|", re.sub(r"<script.*?</script>", "", t, flags=re.S))))
    if page == "Summary":
        b = dict(pcode=pcode, kind=kind)
        for lab in ("Name", "Position", "No", "Born", "Debut", "HT/WT"):
            mm = re.search(r"\|\s*" + re.escape(lab) + r"\s*\|[\s|]*:\s*([^|]*)", txt)
            b[lab.lower().replace("/", "_")] = mm.group(1).strip() if mm else ""
        tm = re.search(r"player info[\s|]*([A-Z][A-Z ]+?)[\s|]*\|\s*Name", txt); b["team_name"] = tm.group(1).strip() if tm else ""
        bio.append(dict(b, **pv))
    for tb in tables(t):
        if not tb or not tb[0]: continue
        hdr = [c[0] for c in tb[0]]
        if page == "Summary" and hdr[0] == "YEAR" and len(hdr) > 6:
            for row in tb[1:]:
                if len(row) == len(hdr) and re.fullmatch(r"\d{4}", row[0][0]): career.append(dict(pcode=pcode, kind=kind, **{(col(h) if not (kind == "pitcher" and h == "IP") else "ip_outs_as_printed"): c[0] for h, c in zip(hdr, row)}, **pv))
        elif page == "Summary" and hdr[0] == "DATE":
            for row in tb[1:]:
                if len(row) == len(hdr): last5.append(dict(pcode=pcode, kind=kind, **{col(h): c[0] for h, c in zip(hdr, row)}, **pv))
        elif page == "GameLogs" and re.fullmatch(r"[A-Z]{3}", hdr[0]) and "OPP" in hdr:
            for row in tb[1:]:
                if len(row) == len(hdr): glog.append(dict(pcode=pcode, kind=kind, season=2026, game_date="2026-" + row[0][0].replace(".", "-"), month=hdr[0], **{col(h): c[0] for h, c in zip(hdr[1:], row[1:])}, **pv))
def wr(name, rows):
    if not rows: print(name, 0); return
    keys = []
    for e in rows:
        for k in e:
            if k not in keys: keys.append(k)
    with open(f"data/{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys, restval=""); w.writeheader(); w.writerows(rows)
    print(name, len(rows))
    fp = f"data/{name}.csv"
    if os.path.getsize(fp) > 3_000_000:
        with open(fp, "rb") as a, gzip.open(fp + ".gz", "wb") as b: b.write(a.read())
        os.remove(fp)
    elif os.path.exists(fp + ".gz"): os.remove(fp + ".gz")
wr("kbo_player_bio", bio); wr("kbo_player_career_by_year", career); wr("kbo_player_gamelog_2026", glog); wr("kbo_player_last5_games", last5)
