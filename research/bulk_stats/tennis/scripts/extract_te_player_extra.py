"""Offline: TennisExplorer player pages in raw/tennisexplorer/players/*.html.gz (already odds-cleaned at download time; parsed as HTML text only)
-> NEW side tables with fields that data/players.csv does not carry (12 Dec 2026):
  te_player_year_records.csv   'Player's record' W/L tables: singles / doubles / mixed doubles, per year and per surface, plus the all-years 'Summary' row
  te_player_titles.csv         'Titles' tables: per year counts (main / lower level tournaments), per-tournament title rows (surface, prize text, tournament url), Total row
  te_player_injuries.csv       'Injuries' table: period, tournament, reason, hover text (score as written)
  te_player_season_matches.csv 'Played matches - <year>' tabs: all played singles, doubles and mixed matches listed on the page (incl. lower-level events that
                               matches.csv leaves out): tournament, date (dd.mm. as written), surface, both sides, round, score, TennisExplorer match id
Values as recorded (W/L cells kept as text and also split into wins / losses integers); nothing is computed. Odds/H2H sidebar blocks are not read.
Provenance: source_url / source_file / retrieved_at from RECEIPTS.csv. Rows dated after 2026-12-09 would be dropped (none occur).
Run: python3 -I scripts/extract_te_player_extra.py"""
import os, re, csv, gzip, html, glob, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = ROOT + "/raw/tennisexplorer/players", ROOT + "/data"
REC = {}
for r in csv.DictReader(open(ROOT + "/RECEIPTS.csv", newline="")):
    REC[r["raw_path"]] = r
CUTOFF = (2026, 12, 9)
TAG = re.compile(r"<[^>]+>")
txt = lambda s: re.sub(r"\s+", " ", html.unescape(TAG.sub("", s))).strip()


def attr(a, name):
    m = re.search(name + r'="([^"]*)"', a)
    return html.unescape(m.group(1)) if m else ""


def wl(t):
    m = re.fullmatch(r"(\d+)/(\d+)", t)
    return (m.group(1), m.group(2)) if m else ("", "")


yr_rows, tit_rows, inj_rows, mat_rows = [], [], [], []
files = sorted(glob.glob(RAW + "/*.html.gz"))
for p in files:
    pid = os.path.basename(p)[:-8]
    rc = REC.get("raw/tennisexplorer/players/" + os.path.basename(p), {})
    prov = [rc.get("url", ""), "raw/tennisexplorer/players/" + os.path.basename(p), rc.get("retrieved_at", "")]
    h = gzip.open(p, "rt", encoding="utf-8", errors="replace").read()
    # ---- W/L records
    for n, kind in ((1, "singles"), (2, "doubles"), (3, "mixed_doubles")):
        i = h.find(f'id="balMenu-{n}-data"')
        if i < 0: continue
        e = h.find("</table>", i)
        tb = h[i:e]
        hdr = [txt(c) for c in re.findall(r"<th\b[^>]*>(.*?)</th>", tb, re.S)]
        for tag, sect in (("foot", re.search(r"<tfoot>(.*?)</tfoot>", tb, re.S)), ("body", re.search(r"<tbody>(.*?)</tbody>", tb, re.S))):
            if not sect: continue
            for rm in re.finditer(r"<tr\b[^>]*>(.*?)</tr>", sect.group(1), re.S):
                cs = [txt(c) for c in re.findall(r"<td\b[^>]*>(.*?)</td>", rm.group(1), re.S)]
                if len(cs) < 7: continue
                year = "Summary" if tag == "foot" else cs[0]
                row = [pid, kind, year]
                for c in cs[1:7]:
                    w, l = wl(c)
                    row += [c, w, l]
                yr_rows.append(row + prov)
    # ---- titles
    for kind, tid in (("singles", "playerTitles_single"), ("doubles", "playerTitles_double"), ("mixed_doubles", "playerTitles_mix")):
        i = h.find(f'id="{tid}"')
        if i < 0: continue
        tb = h[i:h.find("</table>", i)]
        for rm in re.finditer(r"<tr\b([^>]*)>(.*?)</tr>", tb, re.S):
            ra, body = rm.group(1), rm.group(2)
            tds = re.findall(r"<td\b([^>]*)>(.*?)</td>", body, re.S)
            if not tds or "No titles" in body: continue
            if "data-row=" in ra:
                dr = attr(ra, "data-row"); year = dr.split("_")[-1]
                for grp, trip in (("main", tds[1:4]), ("lower", tds[4:7])):   # a row can hold a main and a lower-level title side by side
                    if len(trip) < 3: continue
                    am = re.search(r'<a href="([^"]*)"[^>]*>(.*?)</a>', trip[2][1], re.S)
                    if not am and not txt(trip[2][1]): continue    # empty side of the row (no title in this group)
                    surf = attr(trip[0][1], "title"); prize = attr(trip[1][1], "title")
                    tit_rows.append([pid, kind, "tournament", year, grp, "", surf, prize, txt(am.group(2)) if am else txt(trip[2][1]), am.group(1) if am else ""] + prov)
            elif re.search(r'data-ykey', body):
                year = txt(tds[0][1])
                tit_rows.append([pid, kind, "year_count", year, "main", txt(tds[1][1]), "", "", "", ""] + prov)
                tit_rows.append([pid, kind, "year_count", year, "lower", txt(tds[2][1]), "", "", "", ""] + prov)
            elif "Total" in txt(tds[0][1]):
                tit_rows.append([pid, kind, "total", "Total", "main", txt(tds[1][1]), "", "", "", ""] + prov)
                tit_rows.append([pid, kind, "total", "Total", "lower", txt(tds[2][1]), "", "", "", ""] + prov)
    # ---- injuries
    i = h.find('id="playerInjuries"')
    if i >= 0:
        tb = h[i:h.find("</table>", i)]
        for rm in re.finditer(r"<tr\b[^>]*>(.*?)</tr>", tb, re.S):
            tds = re.findall(r"<td\b([^>]*)>(.*?)</td>", rm.group(1), re.S)
            if len(tds) < 3 or "noData" in tds[0][0]: continue
            am = re.search(r'<a href="([^"]*)"[^>]*>(.*?)</a>', tds[1][1], re.S)
            fl = re.search(r'class="fl fl-([a-z]+)"', tds[1][1])
            inj_rows.append([pid, txt(tds[0][1]), txt(am.group(2)) if am else txt(tds[1][1]), am.group(1) if am else "", fl.group(1) if fl else "",
                             txt(tds[2][1]), txt(attr(tds[2][0], "title"))] + prov)
    # ---- played matches tabs
    for dm in re.finditer(r'<div id="matches-(\d{4})-(\d)-data"', h):
        year, n = dm.group(1), dm.group(2)
        kind = {"1": "singles", "2": "doubles", "3": "mixed_doubles"}[n]
        tb = h[dm.end():h.find("</table>", dm.end())]
        cur = None
        for rm in re.finditer(r"<tr\b([^>]*)>(.*?)</tr>", tb, re.S):
            ra, body = rm.group(1), rm.group(2)
            if 'class="head' in ra:
                am = re.search(r'<td class="t-name"[^>]*>(.*?)</td>', body, re.S)
                if am:
                    a = re.search(r'<a href="([^"]*)"[^>]*>(.*?)</a>', am.group(1), re.S)
                    fl = re.search(r'class="fl fl-([a-z]+)"', am.group(1)); ty = re.search(r'class="(type-[a-z0-9]+)"', am.group(1))
                    cur = (txt(a.group(2)) if a else txt(am.group(1)), a.group(1) if a else "", fl.group(1) if fl else "", ty.group(1) if ty else "")
                continue
            tds = re.findall(r"<td\b([^>]*)>(.*?)</td>", body, re.S)
            if len(tds) < 5 or cur is None: continue
            date = txt(tds[0][1]); dd = re.fullmatch(r"(\d\d)\.(\d\d)\.", date)
            if dd and (int(year), int(dd.group(2)), int(dd.group(1))) > CUTOFF: continue
            surf = attr(tds[1][1], "title")
            sides = re.findall(r'<a href="([^"]*)"([^>]*)>(.*?)</a>', tds[2][1], re.S)
            s = [(href, attr(a_, "title") or txt(inner), ("<strong>" in inner)) for href, a_, inner in sides]
            if len(s) < 2: continue
            rnd = txt(tds[3][1]); rtitle = attr(tds[3][0], "title")
            sc = re.search(r'<a href="/match-detail/\?id=(\d+)"[^>]*>(.*?)</a>', tds[4][1], re.S)
            mat_rows.append([pid, year, kind, cur[0], cur[1], cur[2], cur[3], date, surf, s[0][1], s[0][0], s[1][1], s[1][0],
                             "1" if s[0][2] else ("2" if s[1][2] else ""), rnd, rtitle, sc.group(1) if sc else "", txt(sc.group(2)) if sc else txt(tds[4][1])] + prov)

PV = ["source_url", "source_file", "retrieved_at"]
SURF = ["summary", "clay", "hard", "indoors", "grass", "not_set"]
def W(name, hdr, rows):
    os.makedirs(DATA, exist_ok=True)
    pth = f"{DATA}/{name}.csv"; opn = open
    gz = sum(len(",".join(r)) for r in rows[:2000]) / max(1, min(len(rows), 2000)) * len(rows) > 3_000_000
    if gz: pth += ".gz"; opn = lambda p, m, **k: gzip.open(p, "wt", **k)
    for old in (f"{DATA}/{name}.csv", f"{DATA}/{name}.csv.gz"):
        if os.path.exists(old): os.remove(old)
    with opn(pth, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(hdr); w.writerows(rows)
    print(f"  {name}: {len(rows)} rows -> {os.path.basename(pth)} ({os.path.getsize(pth)/1e6:.2f} MB)")

W("te_player_year_records", ["player_id", "record_type", "year"] + [f"{s}_{k}" for s in SURF for k in ("text", "wins", "losses")] + PV, yr_rows)
W("te_player_titles", ["player_id", "record_type", "row_kind", "year", "tournament_group", "count_text", "surface", "prize_text", "tournament", "tournament_path"] + PV, tit_rows)
W("te_player_injuries", ["player_id", "period_text", "tournament", "tournament_path", "country_code", "reason", "reason_hover_text"] + PV, inj_rows)
W("te_player_season_matches", ["player_id", "tab_year", "record_type", "tournament", "tournament_path", "country_code", "tournament_type_class", "date_dd_mm", "surface",
                               "side1", "side1_path", "side2", "side2_path", "page_player_side", "round", "round_title", "match_id", "score_text"] + PV, mat_rows)
print("player pages:", len(files))
