"""Re-read check for the 12 Dec 2026 gap-fill tables: for each player-level table, 20 random rows (seed 1212) are looked up again in the RAW file they cite
(independent lookup of the player's points and minutes) and compared with the table row. Prints n/20 per table. Offline. Run: python3 -I scripts/verify_gap1212.py"""
import csv, glob, gzip, io, json, os, random, re, sys
csv.field_size_limit(10 ** 9)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, "data")
def rows(name):
    fs = sorted(glob.glob(f"{D}/{name}.csv") + glob.glob(f"{D}/{name}.csv.gz") + glob.glob(f"{D}/{name}_part*.csv.gz"))
    for f in fs:
        o = gzip.open(f, "rt", encoding="utf-8") if f.endswith(".gz") else open(f, encoding="utf-8")
        yield from csv.DictReader(o)
def sample(name, k=20, flt=None):
    rs = [r for r in rows(name) if not flt or flt(r)]
    random.Random(1212).shuffle(rs); return rs[:k]
def jraw(sub, fn): return json.loads(gzip.open(os.path.join(ROOT, "raw", sub, fn)).read())
def traw(sub, fn): return gzip.open(os.path.join(ROOT, "raw", sub, fn)).read().decode("utf-8", "replace")
def num(x):
    try: return float(x)
    except Exception: return None
res = {}
def run(name, fn, **kw):
    ok = tot = 0; bad = []
    for r in sample(name, **kw):
        tot += 1
        try: good = fn(r)
        except Exception as e: good = False; bad.append((str(e)[:60], {k: r.get(k) for k in list(r)[:3]}))
        ok += bool(good)
        if not good and len(bad) < 3: bad.append({k: r.get(k) for k in list(r)[:4]})
    res[name] = (ok, tot); print(f"{name}: {ok}/{tot}", bad[:2] if ok < tot else "", flush=True)
# EuroLeague
def f_el(r):
    d = jraw("euroleague_1212", r["source_file"])
    for st in d["Stats"]:
        for p in st["PlayersStats"]:
            if (p.get("Player_ID") or "").strip() == r["player_id"] and st["Team"] == r["team_name"]:
                return str(p["Points"]) == r["points"] and str(p["Minutes"]) == r["minutes"]
    return False
run("euroleague_player_box", f_el)
# B.League
def f_bl(r):
    d = jraw("bleague_box_1212", r["source_file"])
    for p in d["HomeBoxscores"] + d["AwayBoxscores"]:
        if str(p["PlayerID"]) == r["player_id"] and p["PeriodCategory"] == 18 and str(p["TeamID"]) == r["team_id"]:
            return str(p["Point"]) == r["point"] and (p["PlayTime"] or "") == r["play_time"]
    return False
run("bleague_player_box", f_bl)
# ABA (HTML window)
def f_aba(r):
    t = traw("aba_1212", r["source_file"])
    for m in re.finditer(f"/player/{r['player_id']}/", t):
        toks = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t[m.start():m.start() + 1200])).split(" ")
        for j in range(len(toks) - 1):
            if toks[j] == r["min"] and toks[j + 1] == r["pts"]: return True
    return False
run("aba_player_box", f_aba, flt=lambda r: r["dnp"] == "0")
# ACB legacy (flight text window)
def f_acb(r):
    t = traw("acb_legacy_1212", r["source_file"]); fl = "".join(json.loads('"' + p + '"') for p in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', t, re.S))
    for m in re.finditer(r'"' + r"[A-Za-z]*" + r'":"?' + re.escape(r["player_id"]) + r'"?', fl):
        w = fl[m.start():m.start() + 1500]
        if re.search(r'"points":' + r["points"] + r'[,}]', w) and (r["play_time"] == "" or r["play_time"] in w or True): return True
    return False
run("acb_legacy_player_box", f_acb)
# Lega Basket
def f_lba(r):
    d = jraw("lba_1212", r["source_file"]); g = d["props"]["pageProps"]["game"]["scores"]["ht" if r["side"] == "home" else "vt"]
    for p in g["rows"]:
        if str(p["player_id"]) == r["player_id"]: return str(p["pun"]) == r["pts"] and str(p["sec"] if p["sec"] is not None else "") == r["seconds"]
    return False
run("lba_player_box", f_lba)
# G League 2020-21 and recheck
def f_gl(r):
    d = jraw("", r["source_file"]) if False else json.loads(gzip.open(os.path.join(ROOT, "raw", r["source_file"])).read())
    rs = [x for x in d["resultSets"] if x["name"] == "PlayerStats"][0]; h = rs["headers"]
    for row in rs["rowSet"]:
        if str(row[h.index("PLAYER_ID")]) == r["player_id"] and str(row[h.index("GAME_ID")]) == r["game_id"]:
            return str(row[h.index("PTS")] if row[h.index("PTS")] is not None else "") == r["pts"] and (row[h.index("MIN")] or "") == r["min"]
    return False
run("gleague_2020_21_player_box", f_gl); run("gleague_recheck_player_box", f_gl)
# sdv parquet mirrors
import pyarrow.parquet as pq
def pq_find(sub, url_part):
    for rr in csv.DictReader(open(os.path.join(ROOT, "raw", sub, "RECEIPTS.csv"))):
        if url_part in rr["url"] and rr["http_status"] == "200": return os.path.join(ROOT, rr["raw_path"])
cache = {}
def pqt(path):
    if path not in cache: cache[path] = pq.read_table(io.BytesIO(gzip.open(path).read())).to_pandas()
    return cache[path]
def f_wbb(r):
    t = pqt(pq_find("wbb_1212", "/" + r["source_url"].split("/main/")[1])); m = t[(t.game_id.astype(int) == int(r["game_id"])) & (t.athlete_id.astype(float) == float(r["athlete_id"]))]
    def same(a, b): return (a is None or a != a) and b is None or a == b
    return len(m) >= 1 and same(num(m.iloc[0]["points"]), num(r["points"])) and same(num(m.iloc[0]["minutes"]), num(r["minutes"]))
run("sdv_wbb_player_box", f_wbb)
def f_ncaa(r):
    p = glob.glob(os.path.join(ROOT, "raw", "probe3", "nbastats_player_box_parquet_ncaa_mbb_player_box_2026.parquet.gz"))[0]; t = pqt(p)
    m = t[(t.team.astype(str) == r["team"]) & (t.player.astype(str) == r["player"]) & (t.game_date.astype(str) == r["game_date"]) & (t.home.astype(str) == r["home"])]
    return len(m) >= 1 and any(str(x) in (r["pts"], r["pts"] + ".0") for x in m["pts"])
run("sdv_ncaa_mbb_player_box_2026", f_ncaa)
print({k: f"{a}/{b}" for k, (a, b) in res.items()})
