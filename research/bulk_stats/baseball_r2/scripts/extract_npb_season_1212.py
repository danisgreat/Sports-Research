"""Offline extractor: NPB season player-stat pages /bis/YYYY/stats/{idb,idp,idf}{1,2}*_<team>.html (first team = 1, farm = 2; suffixes ns = Japan Series, s1/s2 =
Climax Series stages, fn = farm championship, none = regular season) from raw/npb_farm_1212 (npb.jp, NO_RULES_FILE, source_type original) ->
data/npb_season_{batting,pitching,fielding}.csv(.gz). Values as printed (names keep the site's markers: * left-handed, + switch; rate columns avg/slg/obp/era/win_pct/fpct
are the site's own printed rates, not computed here). Rebuild: cd baseball_r2 && python3 -I scripts/extract_npb_season_1212.py"""
import csv, glob, gzip, html, importlib.util, os, re, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("en", os.path.join(ROOT, "scripts", "extract_npb.py")); en = importlib.util.module_from_spec(spec); spec.loader.exec_module(en)
RAW = os.path.join(ROOT, "raw", "npb_farm_1212"); DATA = os.path.join(ROOT, "data")
rec = {os.path.basename(r["raw_path"]): (r["url"], r["retrieved_at"]) for r in csv.DictReader(open(os.path.join(RAW, "RECEIPTS.csv"), newline="")) if r["http_status"] == "200" and r["raw_path"]}
MAP = {"選手": "player", "試合": "g", "打席": "pa", "打数": "ab", "得点": "r", "安打": "h", "二塁打": "d2", "三塁打": "d3", "本塁打": "hr", "塁打": "tb", "打点": "rbi", "盗塁": "sb", "盗塁刺": "cs",
       "犠打": "sh", "犠飛": "sf", "四球": "bb", "故意四": "ibb", "死球": "hbp", "三振": "so", "併殺打": "gidp", "打率": "avg_printed", "長打率": "slg_printed", "出塁率": "obp_printed",
       "登板": "g", "勝利": "w", "敗北": "l", "セーブ": "sv", "セブ": "sv", "ホールド": "hld", "ホル": "hld", "ボク": "bk", "ＨＰ": "hold_points", "完投": "cg", "完封勝": "sho_win", "無四球": "no_walk_cg", "勝率": "win_pct_printed", "打者": "bf",
       "投球回": "ip_printed", "失点": "r", "自責点": "er", "防御率": "era_printed", "暴投": "wp", "ボーク": "bk",
       "刺殺": "po", "補殺": "a", "失策": "e", "併殺": "dp", "捕逸": "pb", "守備率": "fpct_printed", "盗塁阻止率": "cs_pct_printed"}
def kind_of(code): return {"idb": "batting", "idp": "pitching", "idf": "fielding"}[code[:3]]
rows = {"batting": [], "pitching": [], "fielding": []}; cols = {"batting": [], "pitching": [], "fielding": []}; n = collections.Counter()
def tval(c):
    t = en.clean(c["text"])
    if c["sub"]: t = ".".join(en.clean(x) for x in c["sub"] if en.clean(x) != "") if any(en.clean(x) for x in c["sub"]) else t
    return t
for f in sorted(glob.glob(os.path.join(RAW, "npb.jp_bis_*_stats_id[bpf]*.html.gz"))):
    base = os.path.basename(f); m = re.match(r"npb\.jp_bis_(\d{4})_stats_(id[bpf])([12])([a-z]*\d?)_([a-z]+)\.html\.gz", base)
    if not m: print("skip", base); continue
    y, k3, lvl, scope, team = m.groups(); url, ts = rec.get(base, ("", ""))
    s = gzip.open(f).read().decode("utf-8", "replace")
    title = html.unescape(re.search(r"<title>(.*?)</title>", s, re.S).group(1)).split("|")[0].strip()
    if "<thead" not in s:   # 2021-2024 pages: old layout (header and rows are bare <tr>, marker in first cell, IP split in two cells)
        tm = re.match(r"(\d{4})年度\s*(\S+)\s", title); kind = kind_of(k3); hdr = None; sec = ""
        def cl(x): return re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", x))).replace("｜", "")
        for sg in s.split("<tr")[1:]:
            raw_cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", sg, re.S)
            cells = [cl(x) for x in raw_cells]
            if not cells: continue
            if len(raw_cells) > 5 and cells[1] not in ("選手", "投手"): cells[1] = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", raw_cells[1])).replace("　", " ")).strip()
            if len(cells) > 5 and (cells[1] in ("選手", "投手") or cells[0].startswith("【")):
                hdr = cells; sec = cells[0].strip("【】") if cells[0].startswith("【") else html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", (re.findall(r"<h\d[^>]*>(.*?)</h\d>", s, re.S) or [""])[-1]))).strip(); continue
            if hdr is None or len(cells) != (len(hdr) + (1 if hdr[0].startswith("【") else 0)): continue
            if hdr[0].startswith("【"): names = ["player_marker", "player"] + [MAP.get(h, h) for h in hdr[1:]]
            else: names = ["player_marker", "player"] + [MAP.get(h, h) for h in hdr[2:]]
            vals = list(cells)
            if kind == "pitching" and "ip_printed" in names:
                i = names.index("ip_printed"); vals[i] = vals[i] + vals[i + 1]; del vals[i + 1]; del names[i + 1]
            d = dict(zip(names, vals)); d["player"] = en.clean(d["player"].replace("　", " ")); d["player_marker"] = d["player_marker"].strip()
            for nm in names:
                if nm not in cols[kind]: cols[kind].append(nm)
            d.update(year=y, page=f"{k3}{lvl}{scope}_{team}", level=("first_team" if lvl == "1" else "farm"), competition_scope=scope or "regular_season", team_code=team,
                     team_name=tm.group(2) if tm else "", page_title=title, table_heading=sec, source_file=base, source_url=url, retrieved_at=ts, source_type="original")
            rows[kind].append(d); n[(kind, y, lvl, scope or "reg")] += 1
        continue
    p = en.Tables(); p.feed(s)
    heads = [(mm.start(), en.clean(html.unescape(re.sub(r"<[^>]+>", "", mm.group(1))))) for mm in re.finditer(r"<h[2-5][^>]*>(.*?)</h[2-5]>", s, re.S)]
    starts = [mm.start() for mm in re.finditer(r"<table", s)]
    tabs = list(p.tables.items())
    kind = kind_of(k3)
    tm = re.match(r"(\d{4})年度\s*(\S+)\s", title)
    for ti, (tid, trs) in enumerate(tabs):
        hdr = [en.clean(c["text"]) for r in trs if r["sec"] == "thead" for c in r["cells"]]
        if not hdr or hdr[0] != "選手": continue
        sec = ""
        if ti < len(starts):
            prev = [h for pos, h in heads if pos < starts[ti]]
            sec = prev[-1] if prev else ""
        names = [MAP.get(h, h) for h in hdr]
        for nm in names:
            if nm not in cols[kind]: cols[kind].append(nm)
        for r in trs:
            if r["sec"] != "tbody": continue
            vals = [tval(c) for c in r["cells"]]
            if len(vals) != len(names): continue
            d = dict(zip(names, vals)); pr = d["player"]
            d["player_marker"] = pr[0] if pr[:1] in "*+" else ""
            d["player"] = en.clean(pr.lstrip("*+").replace("　", " "))
            d.update(year=y, page=f"{k3}{lvl}{scope}_{team}", level=("first_team" if lvl == "1" else "farm"), competition_scope=scope or "regular_season", team_code=team,
                     team_name=tm.group(2) if tm else "", page_title=title, table_heading=sec, source_file=base, source_url=url, retrieved_at=ts, source_type="original")
            rows[kind].append(d); n[(kind, y, lvl, scope or "reg")] += 1
os.makedirs(DATA, exist_ok=True)
for kind in rows:
    name = f"npb_season_{kind}"
    head = ["year", "level", "competition_scope", "page", "team_code", "team_name", "table_heading", "player", "player_marker"] + [c for c in cols[kind] if c != "player"] + ["page_title", "source_file", "source_url", "retrieved_at", "source_type"]
    for old in glob.glob(os.path.join(DATA, name + ".csv*")) + glob.glob(os.path.join(DATA, name + "_part*")): os.remove(old)
    p = os.path.join(DATA, name + ".csv")
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=head, restval=""); w.writeheader(); w.writerows(rows[kind])
    if os.path.getsize(p) > 3_000_000:
        with open(p, "rb") as a, gzip.open(p + ".gz", "wb", 9) as b: b.write(a.read())
        os.remove(p)
    print(name, len(rows[kind]))
print(sorted(n.items())[:60])
