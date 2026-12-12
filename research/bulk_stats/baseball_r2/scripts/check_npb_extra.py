"""Checks for data/npb_schedule_results: python3 -I scripts/check_npb_extra.py"""
import csv, gzip, html, os, random, re, collections, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
p = D + "/npb_schedule_results.csv"
rows = list(csv.DictReader(open(p, encoding="utf-8"))) if os.path.exists(p) else list(csv.DictReader(gzip.open(p + ".gz", "rt", encoding="utf-8")))
games = {}
for f in glob.glob(D + "/npb_games*.csv*"):
    for r in csv.DictReader(gzip.open(f, "rt", encoding="utf-8") if f.endswith(".gz") else open(f, encoding="utf-8")):
        games[r["game_key"]] = r
print("rows", len(rows), "keys found in npb_games:", sum(1 for r in rows if r["game_key"] in games))
n = ok = 0
for r in rows:
    g = games.get(r["game_key"])
    if g and r["score_left"]:
        n += 1
        ok += (r["score_left"], r["score_right"]) == (g["home_r"], g["visitor_r"])
print("score (left=home) equals box-page line score R:", ok, "of", n)
n = ok = 0
for r in rows:
    g = games.get(r["game_key"])
    if g and r["venue"]:
        n += 1
        ok += (g["venue"].replace(" ", "") == r["venue"].replace(" ", "")) or (r["venue"].replace(" ", "") in g["venue"].replace(" ", "")) or (g["venue"].replace(" ", "") in r["venue"].replace(" ", ""))
print("venue text contained in / contains box-page venue:", ok, "of", n)
canc = [r for r in rows if r["remark_in_cell"] in ("中止", "ノーゲーム")]
print("cancelled / no-game rows:", len(canc), "of which have a box page in npb_games:", sum(1 for r in canc if r["game_key"] in games and games[r["game_key"]]["status"]))
random.seed(12)
ok = 0
for r in random.sample(rows, 20):
    t = gzip.open(os.path.join(ROOT, "raw", r["source_file"]), "rt", encoding="utf-8").read()
    m = re.search(r'<tr id="date%s"[^>]*>(.*?)</tr>' % r["game_date"][5:].replace("-", ""), t, re.S)
    seg = t[t.find(r["game_path"]) - 700:t.find(r["game_path"]) + 1500]
    txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", seg)))
    need = [r["team_left"], r["team_right"], r["score_left"], r["score_right"], r["venue"], r["start_time"]] + ([("勝：" + r["win_pitcher"])] if r["win_pitcher"] else []) + ([("敗：" + r["loss_pitcher"])] if r["loss_pitcher"] else [])
    ok += all(x in txt for x in need if x)
print("spot-check 20 random rows vs raw schedule page:", ok, "/ 20")
