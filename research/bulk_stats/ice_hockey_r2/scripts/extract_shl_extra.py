"""Extra fields (12 Dec 2026), offline from raw/: stats.swehockey.se ScheduleAndResults_Overview_<series> pages (source_type=original).
  shl_standings        'Group Standings' block of the regular-season overview pages (rank, team, GP, W, T, L, GF:GA (GD), GD, TP, OTW, OTL, GWSW, GWSL
                       exactly as shown, plus the page's 'N Rounds (M Games)' text and its 'Last update' stamp)
  shl_series_results   play-off / play-out tie results from the 'Overview' block (round, tie label, the two teams, series score, winner in bold on the page,
                       'promoted to next round' note)
Pages whose 'Last update' stamp is after the 9 Dec 2026 cutoff (2026-27 regular season, updated 11 Dec) are NOT tabled. Placeholder ties (teams not yet known) are skipped.
Run: python3 -I scripts/extract_shl_extra.py   (writes data/shl_standings.csv, data/shl_series_results.csv; existing tables untouched)"""
import gzip, html as H, json, os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
PRE = "stats.swehockey.se_"
PROV = ["source_type", "source_url", "retrieved_at"]
PLAYOUT_FIX = {13348: "Play Out SHL", 14296: "Play Out SHL", 15791: "Play Out SHL", 17556: "Play Out SHL"}


def txt(x):
    x = re.sub(r"<br\s*/?>", " | ", x)
    x = re.sub(r"<[^>]+>", " ", x)
    return re.sub(r"\s+", " ", H.unescape(x)).strip().strip("|").strip()


idx = {}
for l in open(os.path.join(DATA, "shl_games_index.jsonl"), encoding="utf-8"):
    r = json.loads(l)
    idx[r["game_id"]] = r
series_season = {}
for r in idx.values():
    series_season[r["series_id"]] = (r["season"], PLAYOUT_FIX.get(r["series_id"], r["series"]))


def prov(fn):
    url, ts = REC.get("raw/" + fn, ("", ""))
    return ["original", url, ts]


ST_H = ["series_id", "season", "series", "last_update", "rounds_text", "rank", "team", "gp", "w", "t", "l", "gf_ga_gd", "gd", "tp", "otw", "otl", "gwsw", "gwsl"] + PROV
SR_H = ["series_id", "season", "series", "last_update", "round", "tie_label", "team_1", "team_2", "winner_bold", "score_1", "score_2", "note"] + PROV
ws, wr = TableWriter(DATA, "shl_standings", ST_H), TableWriter(DATA, "shl_series_results", SR_H)
skipped = []
for fn in sorted(glob.glob(os.path.join(RAW, PRE + "ScheduleAndResults_Overview_*.gz"))):
    fn = os.path.basename(fn)
    sid = int(re.search(r"_(\d+)\.gz$", fn).group(1))
    t = gzip.open(os.path.join(RAW, fn), "rt", encoding="utf-8", errors="replace").read()
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    season, series = series_season.get(sid, ("", ""))
    lu = re.search(r"Last update:\s*([0-9:\- ]+)", t)
    lu = lu.group(1).strip() if lu else ""
    if lu[:10] > CUTOFF:
        skipped.append((sid, season, series, lu)); continue
    pv = prov(fn)
    j = t.find("<h2>Group Standings</h2>")
    if j >= 0:
        seg = t[j:]
        seg = seg[:seg.find("</table>")]
        rt = re.search(r'<th class="tdTitleRight"[^>]*>(.*?)</th>', seg, re.S)
        rounds = txt(rt.group(1)) if rt else ""
        for tr in re.findall(r"<tr>(.*?)</tr>", seg, re.S):
            c = re.findall(r'<td class="tdNormal[^"]*"[^>]*>(.*?)</td>', tr, re.S)
            if len(c) == 13:
                ws.write([sid, season, series, lu, rounds] + [txt(x) for x in c] + pv)
    # play-off / play-out ties from the 'Overview' block
    k = t.find("<h2>Overview</h2>")
    if k >= 0:
        seg = t[k:]
        e = seg.find("<h2>Schedule and Results</h2>")
        seg = seg[:e] if e > 0 else seg
        rnd, pend = "", None
        for tr in re.findall(r"<tr>(.*?)(?=<tr>|</table>|$)", seg, re.S):
            sub = re.search(r'<td[^>]*class="tdSubTitle"[^>]*>(.*?)</td>', tr, re.S)
            tds = re.findall(r'<td[^>]*class="td(?:Odd|Normal|EvenSlim)[^"]*"[^>]*>(.*?)</td>', tr, re.S)
            if sub and not tds:
                rnd = txt(sub.group(1)); pend = None; continue
            if len(tds) >= 4 and re.search(r"<b>\s*\d+\s*-\s*\d+\s*</b>", tds[1]):
                rec = (tds[0], txt(tds[1]), txt(tds[2]), txt(tds[3]))      # eighth-final style row: teams, score, note, label
            elif len(tds) == 2 and re.search(r"<b>\s*\d+\s*-\s*\d+\s*</b>", tds[1]):
                pend = (tds[0], txt(tds[1])); continue                       # quarter/semi/final style: teams + score, label on the next row
            elif len(tds) == 1 and pend and "<i>" in tds[0]:
                rec = (pend[0], pend[1], "", txt(tds[0])); pend = None
            else:
                continue
            teamcell, score, note, label = rec
            if "Rk #" in teamcell or "rk winner" in teamcell:
                continue  # placeholder tie (teams not yet known)
            parts = re.split(r"\s+-\s+", re.sub(r"\s+", " ", teamcell).strip())
            plain = [txt(x) for x in parts]
            bold = re.findall(r"<strong>(.*?)</strong>", teamcell, re.S)
            sm = re.match(r"(\d+)\s*-\s*(\d+)$", score)
            if len(plain) == 2:
                wr.write([sid, season, series, lu, rnd, label, plain[0], plain[1], txt(bold[0]) if bold else "", sm.group(1) if sm else "", sm.group(2) if sm else "", note] + pv)
ws.close(); wr.close()
print("skipped pages (Last update after cutoff):", skipped)

# ---------------- checks
sch = collections.defaultdict(lambda: [0, 0, 0])   # series_id -> [games, goals, games_with_final]
for l in open(os.path.join(DATA, "shl_games_index.jsonl"), encoding="utf-8"):
    pass
import csv
games = list(csv.DictReader(open(os.path.join(DATA, "shl_games.csv"), encoding="utf-8")))
for g in games:
    s = sch[int(g["series_id"])]; s[0] += 1
    if g["home_goals"] != "":
        s[1] += int(g["home_goals"]) + int(g["away_goals"])
stand = list(csv.DictReader(open(os.path.join(DATA, "shl_standings.csv"), encoding="utf-8")))
by = collections.defaultdict(list)
for r in stand:
    by[int(r["series_id"])].append(r)
print("CHECK standings vs game table (per series): sum GP / 2 == games, W+T+L == GP for every team, sum GF == sum GA == goals in game table")
for sid, rows in sorted(by.items()):
    gp = sum(int(r["gp"]) for r in rows)
    wtl = all(int(r["w"]) + int(r["t"]) + int(r["l"]) == int(r["gp"]) for r in rows)
    gf = sum(int(r["gf_ga_gd"].split(":")[0]) for r in rows); ga = sum(int(r["gf_ga_gd"].split(":")[1].split()[0]) for r in rows)
    print("  ", sid, rows[0]["season"], rows[0]["series"], "teams", len(rows), "GP/2", gp // 2, "games(table)", sch[sid][0], "W+T+L=GP", wtl, "GF", gf, "GA", ga, "goals(table)", sch[sid][1])

print("CHECK series scores vs game table (wins by each team between the two teams in the same series_id; the final score field decides, shoot-out winner goal included):")
res = list(csv.DictReader(open(os.path.join(DATA, "shl_series_results.csv"), encoding="utf-8")))
okc = bad = 0; badl = []
for r in res:
    w = collections.Counter()
    for g in games:
        if int(g["series_id"]) != int(r["series_id"]) or g["home_goals"] == "":
            continue
        if {g["home_team"], g["away_team"]} == {r["team_1"], r["team_2"]}:
            hg, ag = int(g["home_goals"]), int(g["away_goals"])
            w[g["home_team"] if hg > ag else g["away_team"]] += 1
    if (w[r["team_1"]], w[r["team_2"]]) == (int(r["score_1"]), int(r["score_2"])): okc += 1
    else: bad += 1; badl.append((r["series_id"], r["tie_label"], r["team_1"], r["team_2"], r["score_1"], r["score_2"], dict(w)))
print(f"   {okc} ties agree, {bad} differ", badl[:6])
