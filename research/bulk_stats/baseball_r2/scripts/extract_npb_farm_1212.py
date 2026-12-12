"""Gap fill 12 Dec 2026: NPB FARM league (ファーム) box pages /scores_farm/YYYY/MMDD/<id>/box.html, same parser as extract_npb.py (copied, outputs npb_farm_*). Original docstring: flat raw-extract tables for NPB from npb.jp box.html pages (host has no robots rules file,
NO_RULES_FILE; source_type=original), 10 Dec 2026. Reads only ../raw/npb.jp_scores_*_box.html.gz (listed in ../RECEIPTS.csv);
no network. Names are kept in Japanese exactly as on the page (no transliteration); team codes are the site's own codes
(from the game URL and the line-score flag class). Values as recorded; no derived fields. Re-runnable: rewrites data/npb_*.
Run: python3 -I scripts/extract_npb.py"""
import csv, glob, gzip, html, os, re, collections
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw", "npb_farm_1212"), os.path.join(ROOT, "data")
CUTOFF = "2026-12-09"
MAXINN = 12


def load_receipts():
    rec = {}
    for r in csv.DictReader(open(os.path.join(RAW, "RECEIPTS.csv"), newline="", encoding="utf-8")):
        if r["http_status"] == "200" and r["raw_path"]:
            rec[os.path.basename(r["raw_path"])] = (r["url"], r["retrieved_at"])
    return rec


def write_table(name, header, rows, limit=90 * 1024 * 1024):
    os.makedirs(DATA, exist_ok=True)
    for old in glob.glob(os.path.join(DATA, name + ".csv")) + glob.glob(os.path.join(DATA, name + ".csv.gz")) + glob.glob(os.path.join(DATA, name + "_part*.csv*")):
        os.remove(old)
    p = os.path.join(DATA, name + ".csv")
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    if os.path.getsize(p) <= 3 * 1024 * 1024:
        return [p]
    with open(p, "rb") as fi, gzip.open(p + ".gz", "wb", compresslevel=9) as fo:
        fo.write(fi.read())
    os.remove(p)
    if os.path.getsize(p + ".gz") <= limit:
        return [p + ".gz"]
    nparts = os.path.getsize(p + ".gz") // limit + 2
    os.remove(p + ".gz")
    out, part, chunk = [], 1, max(1, -(-len(rows) // nparts))
    for i in range(0, len(rows), chunk):
        q = os.path.join(DATA, f"{name}_part{part:02d}.csv.gz")
        with gzip.open(q, "wt", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(header); w.writerows(rows[i:i + chunk])
        out.append(q); part += 1
    return out


class Tables(HTMLParser):
    """Collects tables by id: rows of cells {tag, text, href, cls, sub:[texts of nested cells], spans:[classes]}."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.stack = {}, []   # stack of [id, rows, current_row, current_cell, section]
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            if self.stack and self.stack[-1]["cell"] is not None:
                self.stack[-1]["cell"]["nested"] += 1; self.depth += 1; return
            self.stack.append({"id": a.get("id") or f"_anon{len(self.tables)}", "rows": [], "row": None, "cell": None, "sec": ""})
            return
        if not self.stack:
            return
        t = self.stack[-1]
        c = t["cell"]
        if c is not None and c["nested"]:
            if tag in ("td", "th"):
                c["sub"].append("")
            return
        if tag in ("thead", "tbody", "tfoot"):
            t["sec"] = tag
        elif tag == "tr":
            t["row"] = {"sec": t["sec"], "cls": a.get("class") or "", "cells": []}; t["rows"].append(t["row"])
        elif tag in ("td", "th") and t["row"] is not None:
            t["cell"] = {"tag": tag, "text": "", "href": None, "cls": a.get("class") or "", "sub": [], "nested": 0, "spans": []}
            t["row"]["cells"].append(t["cell"])
        elif tag == "a" and c is not None and c["href"] is None:
            c["href"] = a.get("href")
        elif tag == "span" and c is not None:
            c["spans"].append(a.get("class") or "")
        elif tag == "br" and c is not None:
            c["text"] += "\n"

    def handle_endtag(self, tag):
        if not self.stack:
            return
        t = self.stack[-1]
        c = t["cell"]
        if tag == "table":
            if c is not None and c["nested"]:
                c["nested"] -= 1; self.depth -= 1; return
            self.tables[t["id"]] = t["rows"]; self.stack.pop(); return
        if c is not None and c["nested"]:
            return
        if tag in ("td", "th"):
            t["cell"] = None

    def handle_data(self, d):
        if self.stack and self.stack[-1]["cell"] is not None:
            c = self.stack[-1]["cell"]
            if c["nested"]:
                if c["sub"]:
                    c["sub"][-1] += d
            else:
                c["text"] += d


def clean(s):
    return re.sub(r"[ \t\r\n]+", " ", (s or "").replace("\xa0", " ")).strip()


BAT_MAP = {"守備": "position", "選手": "player_name", "打数": "ab", "得点": "r", "安打": "h", "打点": "rbi", "盗塁": "sb"}
PIT_MAP = {"投手": "player_name", "投球数": "pitches", "打者": "batters_faced", "投球回": "ip", "安打": "h", "本塁打": "hr", "四球": "bb",
           "死球": "hbp", "三振": "so", "暴投": "wp", "ボーク": "bk", "失点": "r", "自責点": "er"}
BAT_COLS = ["ab", "r", "h", "rbi", "sb"]
PIT_COLS = ["pitches", "batters_faced", "h", "hr", "bb", "hbp", "so", "wp", "bk", "r", "er"]


def pid(href):
    m = re.search(r"/bis/players/(\w+)\.html", href or "")
    return m.group(1) if m else ""


def parse_batting(rows):
    head = [c for r in rows if r["sec"] == "thead" for c in r["cells"]]
    names = [clean(c["text"]) for c in head]
    fixed = {}
    inn_labels = []
    for i, n in enumerate(names):
        if n in BAT_MAP:
            fixed[BAT_MAP[n]] = i
        elif "inn" in head[i]["cls"]:
            inn_labels.append((i, n if n else (inn_labels[-1][1] if inn_labels else "")))
    out, total = [], None
    for r in rows:
        cells = r["cells"]
        if r["sec"] == "tfoot":
            total = {k: clean(cells[i]["text"]) for k, i in fixed.items() if i < len(cells)}
            continue
        if r["sec"] != "tbody" or len(cells) < len(fixed):
            continue
        d = {k: clean(cells[i]["text"]) for k, i in fixed.items() if i < len(cells)}
        d["order"] = clean(cells[0]["text"])
        d["player_id"] = pid(cells[fixed["player_name"]]["href"]) if "player_name" in fixed else ""
        pas = []
        for i, lab in inn_labels:
            if i < len(cells):
                v = clean(cells[i]["text"].replace("\n", " / "))
                if v and v != "-":
                    pas.append(f"{lab}:{v}")
        d["pa_results"] = ";".join(pas)
        out.append(d)
    return out, total


def parse_pitching(rows):
    head = [c for r in rows if r["sec"] == "thead" for c in r["cells"]]
    names = [clean(c["text"]) for c in head]
    fixed = {PIT_MAP[n]: i for i, n in enumerate(names) if n in PIT_MAP}
    out, total = [], None
    for r in rows:
        cells = r["cells"]
        if r["sec"] not in ("tbody", "tfoot") or len(cells) < len(fixed):
            continue
        d = {k: clean(cells[i]["text"]) for k, i in fixed.items() if i < len(cells) and k != "ip"}
        ipc = cells[fixed["ip"]] if "ip" in fixed and fixed["ip"] < len(cells) else None
        sub = [clean(x) for x in (ipc["sub"] if ipc else [])]
        d["ip_whole"] = sub[0] if sub else clean(ipc["text"]) if ipc else ""
        d["ip_fraction"] = sub[1] if len(sub) > 1 else ""
        if r["sec"] == "tfoot":
            d["player_name"] = clean(cells[1]["text"]) if len(cells) > 1 else ""
            total = d; continue
        d["decision"] = clean(cells[0]["text"])
        d["player_id"] = pid(cells[fixed["player_name"]]["href"]) if "player_name" in fixed else ""
        out.append(d)
    return out, total


def toint(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def main():
    rec = load_receipts()
    files = sorted(glob.glob(os.path.join(RAW, "npb.jp_scores_farm_*_box.html.gz")))
    G, BAT, PIT = [], [], []
    fails, checks, bad = [], collections.Counter(), []
    stat = collections.Counter()
    for f in files:
        base = os.path.basename(f)
        url, ts = rec.get(base, ("", ""))
        m = re.match(r"npb\.jp_scores_farm_(\d{4})_(\d{2})(\d{2})_([a-z]+)-([a-z]+)-(\d+)_box\.html\.gz", base)
        if not m:
            fails.append((base, "name")); continue
        y, mo, dd, hcode, vcode, gno = m.groups()
        date = f"{y}-{mo}-{dd}"
        if date > CUTOFF:
            continue
        s = gzip.open(f).read().decode("utf-8", "replace")
        try:
            p = Tables(); p.feed(s); p.close()
        except Exception as e:
            fails.append((base, type(e).__name__)); continue
        tit = re.search(r'<div class="game_tit">(.*?)</div>', s, re.S)
        tt = tit.group(1) if tit else ""
        date_text = clean(html.unescape(re.sub(r"<[^>]+>", "", (re.search(r"<time>(.*?)</time>", tt, re.S) or [None, ""])[1])))
        venue = clean(html.unescape((re.search(r'<span class="place">(.*?)</span>', tt, re.S) or [None, ""])[1]))
        h3 = clean(html.unescape(re.sub(r"<[^>]+>", "", (re.search(r"<h3>(.*?)</h3>", tt, re.S) or [None, ""])[1])))
        lg = re.match(r"【([^】]*)】\s*(.*)$", h3)
        competition, matchup = (lg.group(1), lg.group(2)) if lg else ("", h3)
        gi = re.search(r'<p class="game_info">(.*?)</p>', s, re.S)
        info = clean(html.unescape(re.sub(r"<[^>]+>", "", gi.group(1)))) if gi else ""
        status = (re.match(r"【([^】]*)】", info) or [None, ""])[1]
        def grab(lbl):
            mm = re.search("◇" + lbl + r"\s*([^◇]+)", info)
            return clean(mm.group(1)) if mm else ""
        start, end, dur, att = grab("開始"), grab("終了"), grab("試合時間"), grab("入場者")
        stat[status or "(none)"] += 1
        ls = p.tables.get("tablefix_ls")
        line = {}
        inn_hdr = []
        if ls:
            hdr = [clean(c["text"]) for r in ls if r["sec"] == "thead" for c in r["cells"]]
            inn_hdr = [h for h in hdr[1:] if h not in ("計", "H", "E")]
            for r in ls:
                if r["sec"] != "tbody":
                    continue
                side = "visitor" if "top" in r["cls"] else ("home" if "bottom" in r["cls"] else r["cls"])
                c0 = r["cells"][0]
                code = ""
                for sp in c0["spans"]:
                    mm = re.match(r"flag_([a-z]+)_\d+", sp)
                    if mm: code = mm.group(1)
                vals = [clean(c["text"]) for c in r["cells"][1:]]
                n = len(inn_hdr)
                line[side] = {"code": code, "innings": vals[:n], "R": vals[n] if len(vals) > n else "", "H": vals[n + 1] if len(vals) > n + 1 else "",
                              "E": vals[n + 2] if len(vals) > n + 2 else "", "label": clean(c0["text"])}
        # full / short team names from the line score row spans
        for side, cls in (("visitor", "top"), ("home", "bottom")):
            mm = re.search(r'<tr class="' + cls + r'">\s*<th>\s*<span class="flag_[^"]*"><span class="hide_sp">([^<]*)</span><span class="hide_pc">([^<]*)</span>', s)
            if side in line and mm:
                line[side]["full"], line[side]["short"] = html.unescape(mm.group(1)).strip(), html.unescape(mm.group(2)).strip()
            elif side in line:  # 2021-22 pages: one span with the full name only
                mm = re.search(r'<tr class="' + cls + r'">\s*<th>\s*<span class="flag_[^"]*">([^<]*)</span>', s)
                if mm:
                    line[side]["full"], line[side]["short"] = html.unescape(mm.group(1)).strip(), ""
        gid = f"{y}{mo}{dd}_{hcode}-{vcode}-{gno}"
        hv = {side: line.get(side, {}) for side in ("home", "visitor")}
        innc = []
        for side in ("visitor", "home"):
            inns = hv[side].get("innings", [])
            innc += [inns[i] if i < len(inns) else "" for i in range(MAXINN)]
        G.append([gid, int(y), date, date_text, competition, matchup, venue, status, start, end, dur, att,
                  hcode, hv["home"].get("code", ""), hv["home"].get("full", ""), hv["home"].get("short", ""),
                  vcode, hv["visitor"].get("code", ""), hv["visitor"].get("full", ""), hv["visitor"].get("short", ""), int(gno),
                  hv["visitor"].get("R", ""), hv["visitor"].get("H", ""), hv["visitor"].get("E", ""),
                  hv["home"].get("R", ""), hv["home"].get("H", ""), hv["home"].get("E", ""), len(inn_hdr), info] + innc +
                 [("|".join(inn_hdr[MAXINN:]) if len(inn_hdr) > MAXINN else ""), base, url, ts])
        if len(inn_hdr) > MAXINN:
            bad.append((gid, "more than 12 innings in line score"))
        # batting / pitching (top = visitor, bottom = home)
        for side, tb, tp in (("visitor", "tablefix_t_b", "tablefix_t_p"), ("home", "tablefix_b_b", "tablefix_b_p")):
            tcode = hv[side].get("code", "") or (vcode if side == "visitor" else hcode)
            tname = hv[side].get("full", "")
            if tb in p.tables:
                rows, tot = parse_batting(p.tables[tb])
                for i, d in enumerate(rows, 1):
                    BAT.append([gid, date, side, tcode, tname, i, d.get("order"), d.get("position"), d.get("player_id"), d.get("player_name")] +
                               [d.get(k) for k in BAT_COLS] + [d.get("pa_results"), base, url, ts])
                if tot:
                    BAT.append([gid, date, side, tcode, tname, len(rows) + 1, "", "", "", tot.get("player_name", "チーム計")] +
                               [tot.get(k) for k in BAT_COLS] + ["", base, url, ts])
                    checks["batting_sides"] += 1
                    ok = all(sum(toint(d.get(k)) or 0 for d in rows) == toint(tot.get(k)) for k in BAT_COLS)
                    if ok: checks["batting_rows_sum_eq_team_total"] += 1
                    else: bad.append((gid, side, "batting sum != team total"))
                    if toint(tot.get("r")) == toint(hv[side].get("R")): checks["batting_runs_eq_linescore_R"] += 1
                    else: bad.append((gid, side, "batting R", tot.get("r"), "line R", hv[side].get("R")))
                    if toint(tot.get("h")) == toint(hv[side].get("H")): checks["batting_hits_eq_linescore_H"] += 1
                    else: bad.append((gid, side, "batting H", tot.get("h"), "line H", hv[side].get("H")))
                    li = [int(mm.group(0)) for mm in (re.match(r"\d+", x) for x in hv[side].get("innings", [])) if mm]  # "1x" = walk-off inning
                    if sum(li) == toint(hv[side].get("R")): checks["linescore_innings_sum_eq_R"] += 1
                    else: bad.append((gid, side, "innings sum", sum(li), "R", hv[side].get("R")))
            if tp in p.tables:
                rows, tot = parse_pitching(p.tables[tp])
                for i, d in enumerate(rows, 1):
                    PIT.append([gid, date, side, tcode, tname, i, d.get("decision"), d.get("player_id"), d.get("player_name"), d.get("ip_whole"), d.get("ip_fraction")] +
                               [d.get(k) for k in PIT_COLS] + [base, url, ts])
                if tot:
                    PIT.append([gid, date, side, tcode, tname, len(rows) + 1, "", "", tot.get("player_name"), tot.get("ip_whole"), tot.get("ip_fraction")] +
                               [tot.get(k) for k in PIT_COLS] + [base, url, ts])
                    checks["pitching_sides"] += 1
                    # team earned runs may legitimately differ from the sum of pitchers' ER (scoring rule 9.16(i)), so ER is checked apart
                    diff = [k for k in PIT_COLS if sum(toint(d.get(k)) or 0 for d in rows) != toint(tot.get(k))]
                    if not [k for k in diff if k != "er"]: checks["pitching_rows_sum_eq_team_total_excl_er"] += 1
                    else: bad.append((gid, side, "pitching sum != team total", diff))
                    if "er" in diff: checks["pitching_er_sum_differs_from_team_er (allowed)"] += 1
                    opp = "home" if side == "visitor" else "visitor"
                    if toint(tot.get("r")) == toint(hv[opp].get("R")): checks["pitching_runs_allowed_eq_opponent_R"] += 1
                    else: bad.append((gid, side, "pitching R", tot.get("r"), "opp R", hv[opp].get("R")))
        if status and ("終了" in status or "コールド" in status):
            checks["completed_games"] += 1
            if not (tb in p.tables and tp in p.tables):
                bad.append((gid, "completed but no box tables"))
    prov = ["source_file", "source_url", "retrieved_at"]
    gh = ["game_key", "year", "game_date", "date_text", "competition", "matchup_text", "venue", "status", "start_time", "end_time", "duration_text", "attendance_text",
          "home_code_url", "home_code", "home_team", "home_team_short", "visitor_code_url", "visitor_code", "visitor_team", "visitor_team_short", "url_game_no",
          "visitor_r", "visitor_h", "visitor_e", "home_r", "home_h", "home_e", "innings_in_linescore", "game_info_text"] + \
         [f"visitor_inn{i:02d}" for i in range(1, MAXINN + 1)] + [f"home_inn{i:02d}" for i in range(1, MAXINN + 1)] + ["extra_inning_labels"] + prov
    bh = ["game_key", "game_date", "home_visitor", "team_code", "team", "row_no", "batting_order", "position", "player_id", "player_name"] + BAT_COLS + ["pa_results"] + prov
    ph = ["game_key", "game_date", "home_visitor", "team_code", "team", "row_no", "decision", "player_id", "player_name", "ip_whole", "ip_fraction"] + PIT_COLS + prov
    out = {"npb_farm_games": write_table("npb_farm_games", gh, G), "npb_farm_batting_box": write_table("npb_farm_batting_box", bh, BAT), "npb_farm_pitching_box": write_table("npb_farm_pitching_box", ph, PIT)}
    print("pages", len(files), "games", len(G), "batting rows", len(BAT), "pitching rows", len(PIT))
    print("files:", {k: [os.path.basename(x) for x in v] for k, v in out.items()})
    print("status:", dict(stat))
    per = collections.Counter((r[1], r[4]) for r in G)
    for k in sorted(per): print("  ", k, per[k])
    print("checks:", dict(checks)); print("mismatches", len(bad)); [print("  ", b) for b in bad[:30]]
    print("parse failures", len(fails), fails[:20])


if __name__ == "__main__":
    main()
