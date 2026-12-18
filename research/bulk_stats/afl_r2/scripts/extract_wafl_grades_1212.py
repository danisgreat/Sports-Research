#!/usr/bin/env python3
"""WAFL 2026 other grades (reserves, colts, rogers cup, WAFLW, PSA schools ...) per-game pages -> tables (gap fill 12 Dec 2026). Offline.
Input: raw/wafl_grades_1212 (gapx RECEIPTS.csv; pages from www.wafl.com.au/match/<slug>, robots ALLOWED, source_type=original). Same Nuxt payload as the League pages
(extract_afl_official.py): match header, Champion Data player stats per side, team totals. Pages that are the site's 'Not Found' template (no match object) are listed
in the check output and skipped. Banned names dropped (odds/price/ticket/fantasy/predict/tip/stream/travel). Cutoff 2026-12-09.
Writes data/wafl2026_grades_matches, wafl2026_grades_player_stats, wafl2026_grades_team_totals. Run: python3 -I scripts/extract_wafl_grades_1212.py"""
import os, re, csv, gzip, json, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(ROOT, "..", "american_football_r2", "scripts"))
import extract_common as ec
SRC = os.path.join(ROOT, "raw", "wafl_grades_1212"); DATA = os.path.join(ROOT, "data")
BANNED = re.compile(r"odds|price|spread|ticket|fantasy|bookmaker|predict|\btips?\b|^tip|stream|travel|k2k|sold_out|free_entry", re.I)
src = {}
for r in csv.DictReader(open(os.path.join(SRC, "RECEIPTS.csv"), newline="")):
    if r["http_status"] == "200" and r["raw_path"]: src[r["url"]] = r
def body(u): return gzip.open(os.path.join(ROOT, src[u]["raw_path"])).read().decode("utf8", "ignore")
def unflatten(arr):
    memo = {}; wrap = {"Reactive", "ShallowReactive", "Ref", "ShallowRef", "EmptyRef", "EmptyShallowRef", "NuxtError", "Island"}
    def h(i):
        if isinstance(i, int) and i < 0: return None
        if i in memo: return memo[i]
        v = arr[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in wrap | {"Date", "Set", "Map", "null", "Object", "RegExp", "BigInt"}:
                tag = v[0]
                if tag in wrap: r = h(v[1]) if len(v) > 1 else None
                elif tag in ("Date", "RegExp", "BigInt"): r = v[1]
                elif tag == "Set": r = [h(x) for x in v[1:]]
                elif tag == "Map": r = {str(h(v[k])): h(v[k + 1]) for k in range(1, len(v), 2)}
                elif tag == "null": r = {v[k]: h(v[k + 1]) for k in range(1, len(v), 2)}
                else: r = v[1:]
                memo[i] = r; return r
            out = []; memo[i] = out; out.extend(h(x) for x in v); return out
        if isinstance(v, dict):
            out = {}; memo[i] = out
            for k, x in v.items(): out[k] = h(x)
            return out
        memo[i] = v; return v
    return h(0)
def find_match(o):
    if isinstance(o, dict):
        if "statistics" in o and "home" in o and "away" in o and "slug" in o: return o
        for v in o.values():
            r = find_match(v)
            if r: return r
    elif isinstance(o, list):
        for v in o:
            r = find_match(v)
            if r: return r
    return None
def flat(d, pre):
    o = {}
    for k, v in d.items():
        if BANNED.search(k): continue
        if isinstance(v, dict): o.update(flat(v, pre + k + "_"))
        elif isinstance(v, list): o[pre + k] = json.dumps(v, ensure_ascii=False) if v else ""
        else: o[pre + k] = v
    return o
wm, wp, wt, prob = [], [], [], []
for u in sorted(src):
    if not u.startswith("https://www.wafl.com.au/match/"): continue
    mm = re.search(r'<script type="application/json" id="__NUXT_DATA__"[^>]*>(.*?)</script>', body(u), re.S)
    m = find_match(unflatten(json.loads(mm.group(1)))) if mm else None
    if not m: prob.append(u); continue
    prov = {"grade_slug_prefix": u.rsplit("/", 1)[1].split("-")[0], "source_file": src[u]["raw_path"], "source_url": u, "retrieved_at": src[u]["retrieved_at"], "source_type": "original"}
    if (m.get("start_datetime") or "")[:10] > ec.CUTOFF: continue
    r = {}
    for k, v in m.items():
        if k in ("statistics", "totals") or BANNED.search(k): continue
        if isinstance(v, dict): r.update(flat(v, k + "_"))
        elif isinstance(v, list): r[k] = json.dumps(v, ensure_ascii=False) if v else ""
        else: r[k] = v
    r = {("match_id" if k == "id" else k): v for k, v in r.items()}; r.update(prov); wm.append(r)
    for side in ("home", "away"):
        team = (m.get(side) or {}).get("name")
        for i, p in enumerate(((m.get("statistics") or {}).get(side)) or [], 1):
            pr = {"match_id": m.get("id"), "slug": m.get("slug"), "round_name": (m.get("round") or {}).get("name"), "side": side, "team_name": team, "row_order": i}
            for k, v in p.items():
                if BANNED.search(k): continue
                if k == "id": pr["stat_row_id"] = v
                elif k == "player": pr.update(flat(v or {}, "player_"))
                elif isinstance(v, (dict, list)): pr[k] = json.dumps(v, ensure_ascii=False)
                else: pr[k] = v
            pr.update(prov); wp.append(pr)
        tt = ((m.get("totals") or {}).get(side)) or {}
        if tt:
            tr = {"match_id": m.get("id"), "slug": m.get("slug"), "round_name": (m.get("round") or {}).get("name"), "side": side, "team_name": team}
            tr.update({k: v for k, v in tt.items() if not BANNED.search(k)}); tr.update(prov); wt.append(tr)
PROV = ["grade_slug_prefix", "source_type", "source_file", "source_url", "retrieved_at"]
def cols(rows, lead):
    allk = list(dict.fromkeys(k for r in rows for k in r)); empty = {k for k in allk if all(r.get(k) in (None, "") for r in rows)}
    return lead + [k for k in allk if k not in lead and k not in PROV and k not in empty] + PROV
for name, rows, lead in (("wafl2026_grades_matches", wm, ["match_id", "slug", "match", "start_datetime", "season_name", "competition_name", "round_name", "home_name", "away_name"]),
                         ("wafl2026_grades_player_stats", wp, ["match_id", "slug", "round_name", "side", "team_name", "row_order", "stat_row_id", "player_id", "first", "last", "number"]),
                         ("wafl2026_grades_team_totals", wt, ["match_id", "slug", "round_name", "side", "team_name"])):
    if rows:
        c = cols(rows, lead); ec.write_table(DATA, name, c, [[ec.s(r.get(k)) for k in c] for r in rows])
print("pages saved", sum(1 for u in src if "/match/" in u), "matches parsed", len(wm), "player rows", len(wp), "team rows", len(wt), "no-match pages", len(prob), prob[:5])
print(collections.Counter(r["grade_slug_prefix"] for r in wm)); print(collections.Counter(r.get("competition_name") for r in wm))
