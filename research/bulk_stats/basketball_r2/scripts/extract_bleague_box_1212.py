"""Offline extractor: B.League (B1/B2/B3) game_detail JSON (the page's embedded _contexts_s3id.data object; source_type=original, www.bleague.jp,
raw/bleague_box_1212 saved by dl_bleague_1212.py). Values as published (Japanese names kept; snake_case columns). No computed columns: the
source's own printed ratios (eff, ast_to, efg, ts, usg, offrtg, defrtg, netrtg, poss) are kept with the suffix _printed.
PeriodCategory codes as printed: 1-4 quarters, 5+ overtimes; 15 / 16 / 17 / 18 = first half / second half / overtime total / full game (inferred from
the sums: 15 = Q1+Q2, 16 = Q3+Q4, 18 = final score). Tables (data/):
 bleague_box_games, bleague_player_box (full game, period 18), bleague_player_box_by_period, bleague_team_box (team + total rows, all periods),
 bleague_team_summary (per period, home and away columns), bleague_plays (play-by-play text and codes).
Rows for games dated after 2026-12-09 are not present (the downloader lists only finished games up to the cutoff).
Run: python3 -I scripts/extract_bleague_box_1212.py"""
import csv, glob, gzip, json, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAWD = os.path.join(ROOT, "raw", "bleague_box_1212"); DATA = os.path.join(ROOT, "data")
REC = load_receipts(RAWD)
def snake(k): return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", k).lower()
PL = {1: "Q1", 2: "Q2", 3: "Q3", 4: "Q4", 15: "first_half", 16: "second_half", 17: "overtime_total", 18: "full_game"}
def plabel(c): return PL.get(c, f"OT{c - 4}" if isinstance(c, int) and 5 <= c <= 14 else str(c))
meta = {}
for r in csv.DictReader(open(os.path.join(ROOT, "data", "bleague_games.csv"), encoding="utf-8")):
    meta[r["schedule_key"]] = r
PLAYER = ["PlayerID", "PlayerNo", "PlayerNameJ", "PlayerNameE", "StartingFlg", "PlayTime", "PlayingFlg", "Point", "PT3M", "PT3A", "PT2M", "PT2A", "FTM", "FTA", "FOUL", "FOULON",
          "RB_OFF", "RB_DEF", "RB_TOT", "TO", "AS", "ST", "BS", "BSON", "PTFB", "PT2IN", "PT2ND", "EFF", "PLUSMINUS", "AST_TO", "EFG", "TS", "USG"]
TEAMX = ["PlayTime", "Point", "PT3M", "PT3A", "PT2M", "PT2A", "FTM", "FTA", "FOUL", "FOULON", "RB_OFF", "RB_DEF", "RB_TOT", "TO", "AS", "ST", "BS", "BSON", "PTFB", "PT2IN", "PT2ND",
         "EFF", "OFFRTG", "DEFRTG", "NETRTG", "AST_TO", "EFG", "TS", "USG", "POSS"]
PRINTED = {"EFF", "AST_TO", "EFG", "TS", "USG", "OFFRTG", "DEFRTG", "NETRTG", "POSS"}
def cn(k): return snake(k) + ("_printed" if k in PRINTED else "")
PROV = ["source_file", "source_url", "retrieved_at", "source_type"]
KEY = ["schedule_key", "league_tier", "season", "game_date"]
wP = TableWriter(DATA, "bleague_player_box", KEY + ["side", "team_id", "team_name_j", "team_name_e"] + [cn(k) for k in PLAYER] + PROV, force_gzip=True)
wPP = TableWriter(DATA, "bleague_player_box_by_period", KEY + ["side", "period_category", "period_label", "team_id", "team_name_j", "team_name_e"] + [cn(k) for k in PLAYER] + PROV, force_gzip=True)
wT = TableWriter(DATA, "bleague_team_box", KEY + ["side", "row_kind", "period_category", "period_label", "team_id", "team_name_j", "team_name_e"] + [cn(k) for k in TEAMX] + PROV)
sample = None
seen_sum = None
games, P, S, PBP = [], None, None, None
GH = None; gw = None; sw = None; pw = None
summ_cols = None
checks = collections.Counter(); bad = []
files = sorted(glob.glob(os.path.join(RAWD, "*.clean.gz")))
for p in files:
    rp = os.path.relpath(p, ROOT)
    if rp not in REC: continue
    url, ts = REC[rp]
    try: d = json.loads(gzip.open(p).read())
    except Exception: continue
    g = d.get("Game") or {}
    if not g or not d.get("HomeBoxscores"): continue
    sk = str(g["ScheduleKey"]); m = meta.get(sk, {})
    gdate = m.get("date", "")
    if gdate and gdate > CUTOFF: continue
    key = [sk, m.get("league_tier", ""), m.get("season", ""), gdate]
    prov = [os.path.basename(p), url, ts, "original"]
    if gw is None:
        GH = KEY + [snake(k) for k in g] + PROV
        gw = TableWriter(DATA, "bleague_box_games", GH)
    gw.write(key + [g[k] for k in g] + prov)
    for side, lst in (("home", d["HomeBoxscores"]), ("away", d["AwayBoxscores"])):
        tot_pts = psum = 0
        for x in lst:
            pc = x["PeriodCategory"]; cat = x["Category"]
            if cat == 1:
                row = [x.get(k, "") for k in PLAYER]
                if pc == 18:
                    wP.write(key + [side, x.get("TeamID"), x.get("TeamNameJ"), x.get("TeamNameE")] + row + prov)
                    if isinstance(x.get("Point"), int): psum += x["Point"]
                else:
                    wPP.write(key + [side, pc, plabel(pc), x.get("TeamID"), x.get("TeamNameJ"), x.get("TeamNameE")] + row + prov)
            else:
                wT.write(key + [side, {2: "team_row", 3: "total"}.get(cat, str(cat)), pc, plabel(pc), x.get("TeamID"), x.get("TeamNameJ"), x.get("TeamNameE")] + [x.get(k, "") for k in TEAMX] + prov)
                if cat == 3 and pc == 18 and isinstance(x.get("Point"), int): tot_pts = x["Point"]
        sc = g.get("HomeTeamScore" if side == "home" else "AwayTeamScore")
        checks["sides"] += 1
        if psum == sc: checks["players_sum_eq_final"] += 1
        else: bad.append((sk, side, "players", psum, "final", sc))
        if tot_pts == sc: checks["total_row_eq_final"] += 1
    for x in d.get("Summaries") or []:
        if summ_cols is None:
            summ_cols = [k for k in x if k not in ("Code",)]
            sw = TableWriter(DATA, "bleague_team_summary", KEY + ["period_label"] + [snake(k) for k in summ_cols] + PROV)
        sw.write(key + [plabel(x.get("PeriodCategory"))] + [x.get(k, "") for k in summ_cols] + prov)
    if d.get("PlayByPlays"):
        if pw is None:
            pk = [k for k in d["PlayByPlays"][0] if k != "Code"]
            pw = TableWriter(DATA, "bleague_plays", KEY + [snake(k) for k in pk] + PROV, force_gzip=True)
        for x in d["PlayByPlays"]:
            pw.write(key + [x.get(k, "") for k in pk] + prov)
        # last play score equals final score
        last = d["PlayByPlays"][-1].get("Score") or ""
        mm = re.match(r"(\d+)-(\d+)", last)
        checks["pbp_games"] += 1
        if mm and int(mm.group(1)) == g.get("HomeTeamScore") and int(mm.group(2)) == g.get("AwayTeamScore"): checks["pbp_last_score_eq_final"] += 1
    checks["games"] += 1
for w in (wP, wPP, wT, gw, sw, pw):
    if w: w.close()
print(dict(checks)); print("discrepancies (kept as recorded):", len(bad), bad[:8])
