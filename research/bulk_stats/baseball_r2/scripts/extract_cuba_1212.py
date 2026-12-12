"""Offline extractor: raw/cuba_1212 (www.beisbolencuba.com, fan site, robots ALLOWED; source_type=workaround (no official federation source permitted)).
Outputs data/cuba_sn_player_season_batting.csv, cuba_sn_player_season_pitching.csv, cuba_sn_standings.csv  (season totals per player/team, NOT per game).
Rates kept as *_printed."""
import csv, gzip, os, re, html, sys
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2/scripts")
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
os.chdir(B)
def tx(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")).strip()
RATE = {"AVE", "OBP", "SLU", "PRO", "PCL"}
def col(c): return re.sub(r"[^a-z0-9]+", "_", c.lower()).strip("_") + ("_printed" if c in RATE else "")
bat, pit, st = [], [], []
for r in csv.DictReader(open("raw/cuba_1212/RECEIPTS.csv", newline="", encoding="utf-8")):
    if r["http_status"] != "200" or not r["raw_path"]: continue
    u = r["url"]
    m = re.search(r"/series/([^/]+)/(estadisticas/(hits|juegos-lanzados)/([^/.]+)\.html|todos-contra/posiciones)", u)
    if not m: continue
    series = m.group(1)
    t = gzip.open(r["raw_path"]).read().decode("latin-1")
    pv = dict(series=series, source_url=u, retrieved_at=r["retrieved_at"], source_type="workaround")
    for tb in (re.findall(r"<table.*?</table>", t, flags=re.S) if m.group(3) else [t]):
        rows = [[tx(c) for c in re.findall(r"<t[dh][^>]*>(.*?)(?=</t[dh]>|<t[dh]|</tr>)", tr, flags=re.S)] for tr in re.findall(r"<tr[^>]*>(.*?)(?=</tr>|<tr)", tb, flags=re.S)]
        rows = [x for x in rows if any(x)]
        if not rows: continue
        hdr = rows[0]
        if m.group(3) and "Jugador" in hdr:
            for row in rows[1:]:
                if len(row) != len(hdr) or not row[0].isdigit(): continue
                d = dict(team_slug=m.group(4), **{col(h): v for h, v in zip(hdr, row)}, **pv); d["rank_in_team_page"] = d.pop("")  if "" in d else d.get("rank_in_team_page", "")
                (bat if m.group(3) == "hits" else pit).append(d)
        elif m.group(2) == "todos-contra/posiciones":
            hi = next((i for i, x in enumerate(rows) if "JJ" in x), None)
            if hi is None: continue
            hdr = ["pos", "team"] + rows[hi][1:]
            for row in rows[hi + 1:]:
                if len(row) == len(hdr) and re.fullmatch(r"\d+", row[0]): st.append(dict({col(h): v for h, v in zip(hdr, row)}, **pv))
def w(name, rows):
    if not rows: print(name, 0); return
    keys = []
    for e in rows:
        for k in e:
            if k not in keys: keys.append(k)
    with open(f"data/{name}.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=keys, restval=""); wr.writeheader(); wr.writerows(rows)
    print(name, len(rows))
w("cuba_sn_player_season_batting", bat); w("cuba_sn_player_season_pitching", pit); w("cuba_sn_standings", st)
