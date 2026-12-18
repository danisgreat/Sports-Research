"""Offline: classify the plate-appearance results printed in the NPB box pages (pa_results column of data/npb_batting_box.csv.gz and, if present,
data/npb_farm_batting_box.csv.gz) into outcome classes. This is PARSING OF PRINTED TEXT (label: parsed_from_printed_result_text), no outside data, nothing
inferred beyond the printed result string. Outputs (new tables): data/npb_pa_parsed*.csv.gz (one row per printed plate appearance) and
data/npb_batter_game_parsed*.csv.gz (per batter and game: counts of each class). Checks printed to stdout and written to data/npb_pa_parsed_checks.csv.
Rebuild: cd baseball_r2 && python3 -I scripts/extract_npb_pa_1212.py"""
import csv, gzip, io, os, re, collections, glob
csv.field_size_limit(10**9)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = ROOT + "/data/"
CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
def classify(r):
    if "敬遠" in r: return "ibb"
    if "四球" in r: return "bb"
    if "死球" in r: return "hbp"
    if "三振" in r or r == "振逃": return "so"
    if "打妨" in r or "守妨" in r or "走妨" in r: return "interference"
    if r.endswith("犠飛"): return "sf"
    if "犠打" in r: return "sh"
    if "犠失" in r: return "sh_error"   # sacrifice bunt where the fielder erred (scored as a sacrifice by NPB: no AB)
    if "犠野" in r: return "sh_fc"      # sacrifice bunt, fielder's choice (scored as a sacrifice: no AB)
    if "併失" in r: return "roe"
    if "併打" in r: return "gidp"
    if r.endswith("本"): return "hr"
    if r.endswith("３"): return "triple"
    if r.endswith("２"): return "double"
    if r.endswith("安"): return "single"
    if r.endswith("失"): return "roe"
    if "野選" in r: return "fc"
    if "邪飛" in r or r.endswith("飛"): return "fly_out"
    if r.endswith("直") : return "line_out"
    if r.endswith("ゴロ"): return "ground_out"
    return "unclassified"
CLS = ["single", "double", "triple", "hr", "bb", "ibb", "hbp", "so", "sh", "sh_error", "sh_fc", "sf", "gidp", "roe", "fc", "interference", "ground_out", "fly_out", "line_out", "unclassified"]
def rd(path):
    return csv.DictReader(io.TextIOWrapper(gzip.open(path), encoding="utf-8", newline=""))
def tables(prefix):
    b = sorted(glob.glob(D + prefix + "batting_box*.csv*")); return b
def toi(x):
    try: return int(x)
    except: return None
def run(level, prefix, outpa, outbg, chk):
    bfiles = sorted(glob.glob(D + prefix + "batting_box*.csv.gz")) + [p for p in glob.glob(D + prefix + "batting_box.csv")]
    if not bfiles: print("no", prefix); return
    pfiles = sorted(glob.glob(D + prefix + "pitching_box*.csv.gz")) + glob.glob(D + prefix + "pitching_box.csv")
    pit = {}
    for p in pfiles:
        fh = gzip.open(p, "rt", encoding="utf-8", newline="") if p.endswith(".gz") else open(p, encoding="utf-8", newline="")
        for r in csv.DictReader(fh):
            if r["player_name"] and "チーム計" in r["player_name"]: pit[(r["game_key"], r["home_visitor"])] = r
    team = collections.defaultdict(collections.Counter); PA = []; BG = []; bad = collections.Counter(); unclass = collections.Counter()
    for bf in bfiles:
        fh = gzip.open(bf, "rt", encoding="utf-8", newline="") if bf.endswith(".gz") else open(bf, encoding="utf-8", newline="")
        for r in csv.DictReader(fh):
            if "チーム計" in (r["player_name"] or ""): continue
            cnt = collections.Counter(); n = 0
            for e in (r["pa_results"] or "").split(";"):
                if not e: continue
                inn, _, res = e.partition(":")
                rbi = sum(1 for ch in res if ch in CIRC) and max(CIRC.index(ch) + 1 for ch in res if ch in CIRC)
                clean = re.sub(r"[\s　]", "", re.sub("[" + CIRC + "]", "", res))
                for piece in clean.split("/"):
                    if not piece: continue
                    c = classify(piece); n += 1; cnt[c] += 1
                    if c == "unclassified": unclass[piece] += 1
                    PA.append([r["game_key"], r["game_date"], r["home_visitor"], r["team_code"], r["row_no"], r["batting_order"], r["player_id"], r["player_name"], inn, res.strip(), rbi or 0, c, level, "parsed_from_printed_result_text", r["source_file"], r["source_url"], r["retrieved_at"], "original"])
            ab = toi(r["ab"]); h = toi(r["h"])
            hits = cnt["single"] + cnt["double"] + cnt["triple"] + cnt["hr"]
            ab_p = n - cnt["bb"] - cnt["ibb"] - cnt["hbp"] - cnt["sh"] - cnt["sh_error"] - cnt["sh_fc"] - cnt["sf"] - cnt["interference"]
            bad["batter_rows"] += 1
            if h is not None and hits == h: bad["hits_eq_printed_H"] += 1
            if ab is not None and ab_p == ab: bad["ab_eq_printed_AB"] += 1
            BG.append([r["game_key"], r["game_date"], r["home_visitor"], r["team_code"], r["team"], r["row_no"], r["batting_order"], r["position"], r["player_id"], r["player_name"], r["ab"], r["r"], r["h"], r["rbi"], r["sb"], n] +
                      [cnt[c] for c in CLS] + [level, "parsed_from_printed_result_text", r["source_file"], r["source_url"], r["retrieved_at"], "original"])
            k = (r["game_key"], r["home_visitor"]); team[k].update(cnt); team[k]["pa"] += n
    for k, cnt in team.items():
        p = pit.get(("%s" % k[0], "home" if k[1] == "visitor" else "visitor"))
        if not p: continue
        bad["team_sides_with_opp_pitching_total"] += 1
        if cnt["pa"] == toi(p["batters_faced"]): bad["pa_eq_opp_batters_faced"] += 1
        if cnt["so"] == toi(p["so"]): bad["so_eq_opp_pitcher_SO"] += 1
        if cnt["hbp"] == toi(p["hbp"]): bad["hbp_eq_opp_pitcher_HBP"] += 1
        if cnt["hr"] == toi(p["hr"]): bad["hr_eq_opp_pitcher_HR"] += 1
        if cnt["bb"] + cnt["ibb"] == toi(p["bb"]): bad["bb_plus_ibb_eq_opp_pitcher_BB"] += 1
        if cnt["single"] + cnt["double"] + cnt["triple"] + cnt["hr"] == toi(p["h"]): bad["hits_eq_opp_pitcher_H"] += 1
    ph = ["game_key", "game_date", "home_visitor", "team_code", "row_no", "batting_order", "player_id", "player_name", "inning", "result_text_as_printed", "rbi_marker_value", "result_class", "level", "parse_basis", "source_file", "source_url", "retrieved_at", "source_type"]
    bh = ["game_key", "game_date", "home_visitor", "team_code", "team", "row_no", "batting_order", "position", "player_id", "player_name", "ab_printed", "r_printed", "h_printed", "rbi_printed", "sb_printed", "pa_count_parsed"] + [c + "_parsed" for c in CLS] + ["level", "parse_basis", "source_file", "source_url", "retrieved_at", "source_type"]
    def wr(name, head, rows, per=250000):
        for old in glob.glob(D + name + "*.csv*"): os.remove(old)
        parts = [rows[i:i + per] for i in range(0, len(rows), per)] or [[]]
        for i, pr in enumerate(parts, 1):
            fn = D + (name + ".csv.gz" if len(parts) == 1 else f"{name}_part{i:02d}.csv.gz")
            with gzip.open(fn, "wt", newline="", encoding="utf-8") as f:
                w = csv.writer(f); w.writerow(head); w.writerows(pr)
    wr(outpa, ph, PA); wr(outbg, bh, BG)
    print(level, "PA rows", len(PA), "batter-games", len(BG), dict(bad), "unclassified", dict(unclass.most_common(10)))
    for k, v in bad.items(): chk.append([level, k, v])
chk = [["level", "check", "count"]]
run("first_team", "npb_", "npb_pa_parsed", "npb_batter_game_parsed", chk)
run("farm", "npb_farm_", "npb_farm_pa_parsed", "npb_farm_batter_game_parsed", chk)
with open(D + "npb_pa_parsed_checks.csv", "w", newline="") as f: csv.writer(f).writerows(chk)
