"""Verification of the 12 Dec 2026 Wikipedia tables (union_standings, union_top_scorers, union_match_boxes).
Consistency checks + 20 random-row spot checks re-read from the raw HTML with plain regexes (HTML read as text only).
Rerun: cd rugby_r2/wiki && python3 -I scripts/verify_extra_1212.py   (writes data/verify_extra_1212.log)"""
import csv, gzip, html, json, os, random, re, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
random.seed(1212)
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))) if r["http_status"] == "200"}
out = []
def log(*a):
    s = " ".join(str(x) for x in a); print(s); out.append(s)
def rd(n): return list(csv.DictReader(open(os.path.join(ROOT, "data", n), newline="", encoding="utf-8")))
def num(x):
    try: return int(re.sub(r"[^\d-]", "", x.replace("−", "-").replace("–", "-").replace("+", "")))
    except ValueError: return None
_pg = {}
def page(url):
    if url not in _pg:
        _pg.clear(); _pg[url] = gzip.open(os.path.join(ROOT, rec[url]["raw_path"])).read().decode("utf-8", "replace")
    return _pg[url]
def strip(h): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()

S = rd("union_standings.csv"); T = rd("union_top_scorers.csv"); M = rd("union_match_boxes.csv")
log("rows: union_standings", len(S), "union_top_scorers", len(T), "union_match_boxes", len(M))
log("provenance blank (source_url / retrieved_at / source_sha256):", sum(1 for r in S + T + M if not (r["source_url"] and r["retrieved_at"] and r["source_sha256"])))
# standings consistency
a = b = n = 0; bad = []
for r in S:
    w, d, l, p = (num(r[k]) for k in ("won", "drawn", "lost", "played")); pf, pa, pd = (num(r[k]) for k in ("points_for", "points_against", "points_diff"))
    if None not in (w, d, l, p):
        n += 1; a += (w + d + l == p)
        if w + d + l != p and len(bad) < 5: bad.append((r["competition"], r["season"], r["subsection"], r["team"], r["played"], r["won"], r["drawn"], r["lost"]))
    if None not in (pf, pa, pd): b += (pf - pa == pd)
log(f"standings: Pld = W+D+L in {a}/{n} rows; PD = PF-PA in {b}/{sum(1 for r in S if None not in (num(r['points_for']), num(r['points_against']), num(r['points_diff'])))} rows; examples of Pld mismatch (as recorded): {bad}")
cur = sum(1 for r in S if r["season"] in ("2026", "2026-27")); log("standings rows for 2026 / 2026-27 articles (in-progress or just-ended snapshots as at retrieved_at):", cur)
# super rugby details: points = 5T + 2C + 3P + 3D
ok = n = 0
for r in T:
    if r["stat"] == "points" and r["other_columns_json"] and "Details" in r["other_columns_json"]:
        d = json.loads(r["other_columns_json"])["Details"]; m = re.match(r"(\d+) T, (\d+) C, (\d+) P, (\d+) D", d)
        if m:
            n += 1; t, c, p, g = map(int, m.groups()); ok += (5 * t + 2 * c + 3 * p + 3 * g == num(r["value"]))
log(f"top scorers: Super Rugby/NPC 'Details' (tries, conversions, penalties, drop goals) reproduce the stated points in {ok}/{n} rows")
# match boxes: points from scorers text vs score
def pts(r):
    tries = len(re.findall(r"\d+(?:\+\d+)?'", r["try1_text"])) , len(re.findall(r"\d+(?:\+\d+)?'", r["try2_text"]))
    out_ = []
    for side, (tr, con, pen, drop) in enumerate((("try1", "con1", "pen1", "drop1"), ("try2", "con2", "pen2", "drop2"))):
        t = len(re.findall(r"\d+(?:\+\d+)?'", r[tr + "_text"])); c = sum(int(x) for x in re.findall(r"\((\d+)/\d+\)", r[con + "_text"]))
        p = sum(int(x) for x in re.findall(r"\((\d+)/\d+\)", r[pen + "_text"])); g = len(re.findall(r"\d+(?:\+\d+)?'", r[drop + "_text"]))
        pt = len(re.findall(r"Penalty try", r[tr + "_text"], re.I))      # a penalty try is worth 7 (5 + automatic conversion)
        out_.append(5 * t + 2 * c + 3 * p + 3 * g + 2 * pt)
    return out_
eq = n = 0
for r in M:
    m = re.match(r"\s*(\d+)\s*[–-]\s*(\d+)", r["score"])
    if m and (r["try1_text"] or r["try2_text"]) and "/" in r["con1_text"] + r["con2_text"]:
        n += 1; eq += pts(r) == [int(m.group(1)), int(m.group(2))]
log(f"match boxes: points rebuilt from the scorers text (5T+2C+3P+3D) equal the stated score in {eq}/{n} boxes whose conversions are listed as (made/attempted) (informational; box lists vary)")
log("match boxes with attendance text:", sum(1 for r in M if r["attendance"]), "; numeric:", sum(1 for r in M if r["attendance_number"]), "; with referee:", sum(1 for r in M if r["referee"]), "; with stadium:", sum(1 for r in M if r["stadium"]))
log("boxes with a parsed ISO date:", sum(1 for r in M if r["date_iso"]), "; latest parsed date:", max(r["date_iso"] for r in M if r["date_iso"]), "(cutoff 2026-12-09); boxes with empty score:", sum(1 for r in M if not r["score"]))
# spot checks
def spotS(r):
    h = page(r["source_url"]); rows = re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S)
    for tr in rows:
        t = strip(tr)
        if r["team"] in t and all(tok in t for tok in (r["points_for"], r["points_against"], r["points"])) and t.split(" ")[0].strip() in (r["pos"],) :
            return True, t[:120]
    return False, "not found"
def spotT(r):
    h = page(r["source_url"]); rows = re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S)
    for tr in rows:
        t = strip(tr)
        if r["player"] in t and r["team"].split(" ")[0] in t and (r["value"] in t.split(" ") or not any(x.isdigit() for x in t.split(" "))):
            return True, t[:120] + ("" if r["value"] in t.split(" ") else "  [rank/value cells inherited from the row above (rowspan, tie)]")
    return False, "not found"
def spotM(r):
    h = page(r["source_url"])
    for mm in re.finditer(r"data-mw=(['\"])(.*?)\1", h, re.S):
        d = html.unescape(mm.group(2))
        if r["score"] and ('"score":{"wt":"%s"}' % r["score"]) in d and r["stadium"].split(",")[0].split("(")[0][:6] in d and (r["attendance"][:3] in d if r["attendance"] else True) and r["box_id"][:8] in d:
            return True, "found box id=" + r["box_id"]
    return False, "not found"
for nm, rows, fn in (("union_standings", S, spotS), ("union_top_scorers", T, spotT), ("union_match_boxes", M, spotM)):
    smp = random.sample(rows, 20); ok = 0; ex = ""
    for r in smp:
        g, shown = fn(r); ok += g; ex = ex or shown
        if not g: log("   SPOT FAIL", nm, {k: r[k] for k in list(r)[:12]})
    log(f"spot check {nm}: {ok}/20 random rows re-found in the raw HTML; e.g. {ex}")
open(os.path.join(ROOT, "data", "verify_extra_1212.log"), "w").write("\n".join(out) + "\n")
