"""Random re-read check: 20 random rows per new table group are re-read from raw and compared field by field. Prints n/20 per group. Seeded."""
import csv, gzip, glob, os, random, io, json, re, sys, urllib.parse
csv.field_size_limit(10**9)
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = R + "/data"
random.seed(1212)
def rd(p): return list(csv.DictReader(gzip.open(p, "rt", encoding="utf-8", newline="")))
res = {}
# TML site
files = sorted(glob.glob(D + "/tml_site_[aw]*_20*.csv.gz")); ok = 0; n = 0
cache = {}
for _ in range(20):
    f = random.choice(files); rows = rd(f); r = random.choice(rows)
    url = r["source_url"]
    raw = [x for x in csv.DictReader(io.StringIO(gzip.open(R + "/" + [q["raw_path"] for q in csv.DictReader(open(R + "/raw/tml_site_1212/RECEIPTS.csv")) if q["url"] == url and q["http_status"] == "200"][0]).read().decode("utf-8-sig")))
           if (x["tourney_id"], x["match_num"], x["winner_id"], x["loser_id"], x["round"]) == (r["tourney_id"], r["match_num"], r["winner_id"], r["loser_id"], r["round"])]
    n += 1
    if raw and all(raw[0][k] == r[k] for k in raw[0]): ok += 1
res["tml_site"] = (ok, n)
# Sackmann
files = sorted(glob.glob(D + "/sackmann_a*_20*.csv.gz") + glob.glob(D + "/sackmann_wta_*_20*.csv.gz")); ok = n = 0
rec = {}
for q in csv.DictReader(open(R + "/raw/hf_sackmann_1212/RECEIPTS.csv")):
    if q["http_status"] == "200" and q["raw_path"]:
        m = re.search(r"/[0-9a-f]{40}/([^?]+)\?", q["url"])
        if m: rec[urllib.parse.unquote(m.group(1))] = q["raw_path"]
for _ in range(20):
    f = random.choice(files); r = random.choice(rd(f)); rel = r["source_url"].split("/main/")[1]
    raw = [x for x in csv.DictReader(io.StringIO(gzip.open(R + "/" + rec[rel]).read().decode("utf-8-sig"))) if (x["tourney_id"], x["match_num"], x["winner_id"], x["loser_id"]) == (r["tourney_id"], r["match_num"], r["winner_id"], r["loser_id"])]
    n += 1
    if raw and all(raw[0][k] == r[k] for k in raw[0]): ok += 1
res["sackmann_matches"] = (ok, n)
files = sorted(glob.glob(D + "/sackmann_slam_points_*.csv.gz")); ok = n = 0
for _ in range(20):
    f = random.choice(files); rows = rd(f); r = random.choice(rows); rel = r["source_url"].split("/main/")[1]
    raw = [x for x in csv.DictReader(io.StringIO(gzip.open(R + "/" + rec[rel]).read().decode("utf-8-sig"))) if x["match_id"] == r["match_id"] and x["PointNumber"] == r["PointNumber"] and x["ElapsedTime"] == r["ElapsedTime"]]
    n += 1
    if raw and all(raw[0][k] == r[k] for k in raw[0] if k in r): ok += 1
res["sackmann_slam_points"] = (ok, n)
print(res)
# --- official slam archive tables: 20 random stat rows re-read from raw JSON / Nuxt page
sys.path.insert(0, R + "/scripts")
import nuxtjs
def val_of(v):
    if v is None: return ""
    if isinstance(v, bool): return "TRUE" if v else "FALSE"
    if isinstance(v, (list, dict)): return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    if isinstance(v, float) and v.is_integer(): return str(int(v))
    return str(v)
rows = []
for f in sorted(glob.glob(D + "/usopen_archive_match_stats_part*.csv.gz")): rows.append(f)
ok = n = 0
for _ in range(20):
    f = random.choice(rows); rr = rd(f); r = random.choice(rr)
    m = json.loads(gzip.open(R + "/" + r["source_file"]).read())["matches"][0]
    g = m[r["stat_group"]]; scope = "set_%s" % r["set_no"] if r["scope"] == "set" else r["scope"]
    node = g[scope]["team_" + r["team_no"]]
    v = node[r["stat"]] if isinstance(node, dict) and r["stat"] in node else node
    n += 1
    if val_of(v) == r["value"]: ok += 1
res["usopen_archive_stats"] = (ok, n)
rr = rd(D + "/rolandgarros_archive_match_stats.csv.gz"); ok = n = 0
for _ in range(20):
    r = random.choice(rr); d = nuxtjs.parse_nuxt(gzip.open(R + "/" + r["source_file"]).read().decode("utf-8", "replace"))["data"][0]["matchStatisticsSection"]
    sec = ("setStatistics%s" % r["set_no"]) if r["scope"] == "set" else ("serviceStatistics" if r["stat_group"] == "service_statistics" else "matchStatistics")
    node = [v for k, v in d[sec].items() if isinstance(v, dict) and snake_ok(k) == r["stat"]] if False else None
    cand = [v for k, v in d[sec].items() if isinstance(v, dict) and "teamAValue" in v and re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", k).lower() == r["stat"]][0]
    v = cand["teamAValue" if r["team_no"] == "1" else "teamBValue"]
    n += 1
    if val_of(v) == r["value"]: ok += 1
res["rolandgarros_archive_stats"] = (ok, n)
print(res)
