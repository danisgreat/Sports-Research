"""Flat raw-extract tables for the Greek Basket League (GBL) from the league's own site www.esake.gr (source_type=original), 10-11 Dec 2026.
Reads only files already in ../raw/esake_1210 (listed in ../raw/esake_1210/RECEIPTS.csv); no network. Raw pages are untrusted data: they are only
parsed with regular expressions / html.unescape, never executed. Values as the pages print them (header labels renamed to snake_case; "a - b"
shooting cells split into made / attempted; the placeholder "-" and "--:--:--" kept as empty cells); no computed fields.
Pages used (downloaded by scripts/dl_esake_1210.py):
  EsakeResults (round list, one file per championship x phase x series): per game round label, month heading, day, time, venue, TV channel,
      team names/ids, headline score, quarter scores. The month heading ("Οκτώβριος 2026") is the only place the year is printed.
  EsakegameView mode=3 (box score): header, quarter scores, referees/commissioners, per-player rows and per-team total / team rows.
  EsakegameView mode=2 (play by play): the saved HTML holds NO events (the table is drawn by a widget script loaded from widgets.baskethotel.com),
      so there is no events table.
Phase 00000002 pages of 2023-24, 2024-25, 2025-26 take series codes 201-203 (QF1-3), 301/302 (SF), 304 (3rd place), 401-405 (Final); the files with series 01-40
(sent by the first downloader) all show the same 4 QF1 games and are collapsed as duplicates (files with series >= 200 are read first). The real codes were fetched 11 Dec 2026 by dl_esake_playoffs_1211.py.
Dropped by name (none present in these pages): odds, price, spread, ticket, fantasy, betting, prediction fields. The sponsor logo images are not read.
Re-runnable: rewrites data/esake_*.csv[.gz]. Run: cd basketball_r2 && python3 -I scripts/extract_esake.py"""
import csv, collections, glob, gzip, html, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF, banned  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAWD = os.path.join(ROOT, "raw", "esake_1210")
DATA = os.path.join(ROOT, "data")
SOURCE = "esake.gr"
MONTHS = {"Ιανουάριος": 1, "Φεβρουάριος": 2, "Μάρτιος": 3, "Απρίλιος": 4, "Μάϊος": 5, "Μάιος": 5, "Ιούνιος": 6, "Ιούλιος": 7,
          "Αύγουστος": 8, "Σεπτέμβριος": 9, "Οκτώβριος": 10, "Νοέμβριος": 11, "Δεκέμβριος": 12}
MON_ABBR = {"Ιαν": 1, "Φεβ": 2, "Μαρ": 3, "Απρ": 4, "Μαΐ": 5, "Μαι": 5, "Ιουν": 6, "Ιουλ": 7, "Αυγ": 8, "Σεπ": 9, "Οκτ": 10, "Νοε": 11, "Δεκ": 12}
CHAMPS = {"184645B9": "2026-27", "44B80BEB": "2025-26", "4820C134": "2024-25", "C1AF5EF5": "2023-24", "DC917125": "2022-23", "8C367D67": "2021-22"}
PHASE_NAMES = {"00000001": "Α Φάση - Κανονική Περίοδος", "00000002": "Β Φάση"}

STAT_COLS = ["points", "two_pt_made", "two_pt_att", "three_pt_made", "three_pt_att", "ft_made", "ft_att", "rebounds", "def_rebounds",
             "off_rebounds", "assists", "blocks", "blocks_against", "fouls_f", "fouls_m", "steals", "turnovers", "minutes", "rank"]
PROV = ["source", "season", "source_file", "source_url", "retrieved_at"]


def txt(s):
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def num(s):
    s = (s or "").strip()
    return s if re.fullmatch(r"-?\d+", s) else ""


def pair(s):
    m = re.fullmatch(r"\s*(\d+)\s*-\s*(\d+)\s*", s or "")
    return (m.group(1), m.group(2)) if m else ("", "")


def cols_of(seg):
    return [(m.group(1), m.group(2)) for m in re.finditer(r'<div class="col[^"]*text-(right|center|left)"[^>]*>(.*?)</div>', seg, re.S)]


def parse_game_block(seg, icons):
    """Parts shared by the list page chunk and the box page header."""
    d = {}
    h = re.search(r"<h5>(.*?)</h5>", seg, re.S)
    d["round_label"] = txt(h.group(1)) if h else ""
    d["date_text"] = d["time_text"] = d["venue"] = d["tv"] = ""
    for icon, body in re.findall(r'esake-program-game-info one-col">\s*<img src="/skn/([^"]+)"[^>]*>(.*?)</div>', seg, re.S):
        t = txt(body)
        if icon.startswith("clock"):
            m = re.fullmatch(r"(.*?)\s*-?\s*(\d{1,2}:\d{2})", t)
            d["date_text"], d["time_text"] = (m.group(1).strip(" -"), m.group(2)) if m else (t, "")
        elif icon.startswith("pin") or icon.startswith("pointer"):
            d["venue"] = t
        elif icon.startswith("tv"):
            d["tv"] = t
    return d


def parse_teams_score(seg):
    """seg starts at the final-score block; returns home/away team ids, names and the printed score."""
    end = seg.find("esake-program-game-hidden-row")
    seg = seg[:end] if end > 0 else seg[:4000]
    ids = re.findall(r"/dat/esaketeam/([0-9A-Fa-f]{8})/", seg)
    cs = cols_of(seg)
    left = next((txt(c) for p, c in cs if p == "right"), "")
    right = next((txt(c) for p, c in cs if p == "left"), "")
    mid = next((txt(c) for p, c in cs if p == "center"), "")
    m = re.fullmatch(r"(\d+)\s*(?:-|vs)\s*(\d+)", mid)
    return {"home_team_id": ids[0] if len(ids) > 0 else "", "away_team_id": ids[1] if len(ids) > 1 else "", "home_team_name": left,
            "away_team_name": right, "home_score": m.group(1) if m else "", "away_score": m.group(2) if m else "", "score_text": mid}


def parse_quarters(seg):
    m = re.search(r'esake-program-game-half-scores[^>]*>(.*?)</table>', seg, re.S)
    q = {}
    if m:
        for a, lab, b in re.findall(r"<td>([^<]*)</td><td>(Q\d|OT\d?)</td><td>([^<]*)</td>", m.group(1)):
            q[lab] = (num(a), num(b))
    return q


# ---------------------------------------------------------------- list pages
def parse_list_page(page):
    """-> (selected championship option text, [game dicts]) ; each game carries the month heading that precedes it."""
    sel = re.search(r'<select[^>]*id="idchampionship"[^>]*>(.*?)</select>', page, re.S)
    champ_opt = ""
    if sel:
        m = re.search(r'<option value="([0-9A-F]+)"\s+selected="selected"\s*>([^<]*)', sel.group(1))
        champ_opt = txt(m.group(2)) if m else ""
    ph = re.search(r'<select[^>]*id="idseason"[^>]*>(.*?)</select>', page, re.S)
    phase_opt = ""
    if ph:
        m = re.search(r'<option value="([0-9]+)"\s+selected="selected"\s*>([^<]*)', ph.group(1))
        phase_opt = txt(m.group(2)) if m else ""
    heads = [(m.start(), txt(m.group(1))) for m in re.finditer(r'esake-program-series-title">(.*?)</div>', page, re.S)]
    games = []
    marker = 'class="esake-program-game"'
    pos = [m.start() for m in re.finditer(re.escape(marker), page)]
    for i, p in enumerate(pos):
        chunk = page[p: (pos[i + 1] if i + 1 < len(pos) else min(len(page), p + 20000))]
        gid = re.search(r"EsakegameView\?idgame=([0-9A-F]{8})&(?:amp;)?mode=3", chunk)
        if not gid:
            continue
        d = parse_game_block(chunk, True)
        j = chunk.find("esake-program-game-final-score")
        d.update(parse_teams_score(chunk[j:]) if j >= 0 else {})
        d["game_id"] = gid.group(1)
        head = ""
        for hp, ht in heads:
            if hp < p:
                head = ht
        d["month_heading"] = head
        d["quarters"] = parse_quarters(chunk)
        games.append(d)
    return champ_opt, phase_opt, games


def game_date(head, date_text):
    """ISO date from the printed month heading (month + year) and the printed day number; '' when either is unreadable."""
    m = re.fullmatch(r"(\S+)\s+(\d{4})", head or "")
    dm = re.search(r"(\d{1,2})\s+(\S+)$", date_text or "")
    if not m or not dm or m.group(1) not in MONTHS:
        return "", False
    mon, yr, day = MONTHS[m.group(1)], int(m.group(2)), int(dm.group(1))
    ok = MON_ABBR.get(dm.group(2).rstrip("."), mon) == mon
    return f"{yr:04d}-{mon:02d}-{day:02d}", ok


# ---------------------------------------------------------------- box pages
def parse_box_page(page):
    out = {"ok": False}
    i = page.find("esake-gameview-header")
    k = page.find('class="esake-layer"')
    if i < 0 or k < 0:
        return out
    head = page[i:k]
    d = parse_game_block(head, False)
    j = head.find("esake-pgame-view-final-score")
    d.update(parse_teams_score(head[j:]) if j >= 0 else {})
    d["quarters"] = parse_quarters(head)
    refs = {}
    for lab, body in re.findall(r'esake-program-game-referees">\s*<span>(.*?)</span>(.*?)</div>', head, re.S):
        refs[txt(lab)] = txt(body)
    d["referees"] = refs.get("ΔΙΑΙΤΗΤΕΣ", "")
    d["commissioners"] = refs.get("ΚΟΜΙΣΑΡΙΟΙ", "")
    d["other_officials_labels"] = [l for l in refs if l not in ("ΔΙΑΙΤΗΤΕΣ", "ΚΟΜΙΣΑΡΙΟΙ")]
    teams = []
    body = page[k:]
    for part in body.split('class="table-stats-title">')[1:]:
        tm = re.match(r'[^<]*<a href="/el/action/EsaketeamView\?idteam=([0-9A-F]+)&(?:amp;)?mode=1">(.*?)</a>', part, re.S)
        tb = re.search(r"<table[^>]*>(.*?)</table>", part, re.S)
        if not tm or not tb:
            continue
        tbl = tb.group(1)
        tbody = re.search(r"<tbody>(.*?)</tbody>", tbl, re.S)
        foot = re.search(r"<tfoot>(.*?)</tfoot>", tbl, re.S)
        players, bad = [], 0
        for row in re.findall(r"<tr>(.*?)</tr>", tbody.group(1) if tbody else "", re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
            if len(cells) != 17:
                bad += 1
                continue
            a = re.search(r'EsakeplayerView\?idplayer=([0-9A-Fa-f]+)', cells[0])
            c0 = re.sub(r'<div class="table-image-wrapper.*?</div>', "", cells[0], flags=re.S)
            c0 = re.sub(r"<img[^>]*>", "", c0)
            sp = re.search(r"<span>(.*?)</span>", c0, re.S | re.I)
            last = txt(sp.group(1)) if sp else ""
            rest = txt(re.sub(r"<span>.*?</span>", "", c0, flags=re.S | re.I))
            sh = re.match(r"#(\S*)\s*(.*)", rest)
            shirt, first = (sh.group(1), sh.group(2)) if sh else ("", rest)
            players.append({"player_id": a.group(1) if a else "", "shirt_number": shirt, "last_name": last, "first_name": first,
                            "name_as_shown": txt(c0), "cells": [txt(c) for c in cells[1:]]})
        frows = {}
        for row in re.findall(r"<tr>(.*?)</tr>", foot.group(1) if foot else "", re.S):
            ths = [txt(c) for c in re.findall(r"<th[^>]*>(.*?)</th>", row, re.S)]
            if len(ths) == 17:
                frows[ths[0]] = ths[1:]
        teams.append({"team_id": tm.group(1), "team_name": txt(tm.group(2)), "players": players, "foot": frows, "bad_rows": bad})
    d["teams"] = teams
    d["ok"] = len(teams) == 2
    return d


def stat_dict(cells):
    """16 printed cells (P, 2PM-A, 3PM-A, FTM-A, REBS, D.REBS, O.REBS, AST, BLK, BLK-A, FOULS F, FOULS M, STL, TO, TIM.PL., RANK) -> columns."""
    p = cells
    t2, t3, ft = pair(p[1]), pair(p[2]), pair(p[3])
    vals = [num(p[0]), t2[0], t2[1], t3[0], t3[1], ft[0], ft[1], num(p[4]), num(p[5]), num(p[6]), num(p[7]), num(p[8]), num(p[9]),
            num(p[10]), num(p[11]), num(p[12]), num(p[13]), p[14] if re.fullmatch(r"\d{1,3}:\d{2}:\d{2}", p[14]) else "", num(p[15])]
    return dict(zip(STAT_COLS, vals))


def main():
    rec = load_receipts(ROOT, files=(os.path.join("raw", "esake_1210", "RECEIPTS.csv"),))
    rel = lambda p: os.path.relpath(p, ROOT)
    pv = lambda p: rec.get(rel(p), ("", ""))

    # ---- list pages: collapse duplicates (first file by champ, phase, series wins)
    def _lkey(f):  # series codes >= 200 (real playoff codes, fetched 11 Dec) first, so series_param shows the real code
        m_ = re.search(r"idchampionship_([0-9A-F]+)_idteam_idseason_(\d+)_series_(\d+)\.gz$", os.path.basename(f))
        return (m_.groups()[:2] + (0 if int(m_.group(3)) >= 200 else 1, int(m_.group(3)))) if m_ else (f, "", 2, 0)
    lfiles = sorted(glob.glob(os.path.join(RAWD, "www.esake.gr_el_action_EsakeResults_*.gz")), key=_lkey)
    games, dup_diff, dup_same, list_pages, empty_pages, sel_mismatch = {}, [], 0, 0, 0, []
    cnt_pages = collections.Counter()
    for f in lfiles:
        m = re.search(r"idchampionship_([0-9A-F]+)_idteam_idseason_(\d+)_series_(\d+)\.gz$", os.path.basename(f))
        if not m or rel(f) not in rec:
            continue
        champ, phase, series = m.groups()
        with gzip.open(f) as fh:
            page = fh.read().decode("utf-8", "replace")
        list_pages += 1
        copt, popt, gl = parse_list_page(page)
        sm = re.search(r"(\d{4})\s*-\s*(\d{2,4})", copt)
        season = CHAMPS.get(champ, "")
        if sm and season and f"{sm.group(1)}-{sm.group(2)[-2:]}" != season:
            sel_mismatch.append((os.path.basename(f), copt, season))
        if not gl:
            empty_pages += 1
        cnt_pages[(season, phase)] += 1
        url, ts = pv(f)
        for g in gl:
            g.update(season=season, championship_id=champ, phase_id=phase, phase_name=popt or PHASE_NAMES.get(phase, ""), series_param=series,
                     list_source_file=os.path.basename(f), list_source_url=url, list_retrieved_at=ts)
            g["game_date"], g["month_ok"] = game_date(g["month_heading"], g["date_text"])
            if g["game_id"] in games:
                o = games[g["game_id"]]
                key = ("home_team_id", "away_team_id", "home_score", "away_score", "date_text", "time_text", "venue", "round_label", "game_date")
                if all(o[k2] == g[k2] for k2 in key) and o["quarters"] == g["quarters"]:
                    dup_same += 1
                else:
                    dup_diff.append((g["game_id"], os.path.basename(f)))
                continue
            games[g["game_id"]] = g

    # ---- box pages
    boxes, box_fail = {}, []
    for f in sorted(glob.glob(os.path.join(RAWD, "www.esake.gr_el_action_EsakegameView_idgame_*_mode_3.gz"))):
        gid = re.search(r"idgame_([0-9A-F]{8})_mode_3", f).group(1)
        if rel(f) not in rec:
            continue
        with gzip.open(f) as fh:
            page = fh.read().decode("utf-8", "replace")
        b = parse_box_page(page)
        if not b["ok"]:
            box_fail.append((os.path.basename(f), "no two team tables / header"))
            continue
        b["file"] = f
        boxes[gid] = b

    # ---- build tables
    G, T, P = [], [], []
    skipped = collections.Counter()
    checks = collections.Counter()
    bad = collections.defaultdict(list)
    seasons_order = sorted({g["season"] for g in games.values()})
    qlabs = ["Q1", "Q2", "Q3", "Q4"]
    for gid, g in sorted(games.items(), key=lambda kv: (kv[1]["game_date"], kv[1]["time_text"], kv[0])):
        b = boxes.get(gid)
        if not g["game_date"]:
            skipped["no readable date"] += 1
            bad["no readable date"].append(gid)
            continue
        if not g["month_ok"]:
            bad["month abbreviation differs from heading"].append(gid)
        if g["game_date"] > CUTOFF:
            skipped["dated after cutoff"] += 1
            continue
        season = g["season"]
        lq = g["quarters"]
        row = {"game_id": gid, "season": season, "championship_id": g["championship_id"], "phase_id": g["phase_id"], "phase_name": g["phase_name"],
               "series_param": g["series_param"], "round_label": g["round_label"], "month_heading": g["month_heading"], "game_date": g["game_date"],
               "date_text": g["date_text"], "time_text": g["time_text"], "venue": g["venue"], "tv_channel": g["tv"],
               "home_team_id": g["home_team_id"], "home_team_name": g["home_team_name"], "away_team_id": g["away_team_id"],
               "away_team_name": g["away_team_name"], "home_score": g["home_score"], "away_score": g["away_score"]}
        if b:
            bq = b["quarters"]
            qs = {k: bq.get(k) or lq.get(k) for k in qlabs}
            row.update(referees=b["referees"], commissioners=b["commissioners"])
        else:
            qs = {k: lq.get(k) for k in qlabs}
            row.update(referees="", commissioners="")
        for k in qlabs:
            a, c = qs.get(k) or ("", "")
            row[f"home_{k.lower()}"], row[f"away_{k.lower()}"] = a, c
        bf = b["file"] if b else ""
        burl, bts = pv(bf) if bf else ("", "")
        row.update(source=SOURCE, list_source_file=g["list_source_file"], list_source_url=g["list_source_url"], list_retrieved_at=g["list_retrieved_at"],
                   box_source_file=os.path.basename(bf) if bf else "", box_source_url=burl, box_retrieved_at=bts)
        G.append(row)
        if not b:
            continue
        # cross-checks list page vs box page header
        for k in ("home_team_id", "away_team_id", "home_score", "away_score"):
            checks["list_vs_box_header_" + ("ok" if b[k] == g[k] else "diff")] += 1
            if b[k] != g[k]:
                bad["list vs box header"].append((gid, k, g[k], b[k]))
        sides = ["home", "away"]
        # team order in the box tables: the same left / right order as the header
        for side, tm in zip(sides, b["teams"]):
            exp = b["home_team_id"] if side == "home" else b["away_team_id"]
            checks["table_team_id_matches_header_" + ("ok" if tm["team_id"] == exp else "diff")] += 1
            if tm["team_id"] != exp:
                bad["table team id vs header"].append((gid, side, tm["team_id"], exp))
            if tm["bad_rows"]:
                bad["player rows with unexpected cell count"].append((gid, side, tm["bad_rows"]))
            base = {"game_id": gid, "season": season, "team_id": tm["team_id"], "team_name": tm["team_name"], "home_away": side}
            prov = {"source": SOURCE, "source_file": os.path.basename(bf), "source_url": burl, "retrieved_at": bts}
            psum = collections.Counter()
            for pl in tm["players"]:
                sd = stat_dict(pl["cells"])
                r = dict(base, player_id=pl["player_id"], shirt_number=pl["shirt_number"], last_name=pl["last_name"], first_name=pl["first_name"],
                         name_as_shown=pl["name_as_shown"], **sd, **prov)
                P.append(r)
                for c in STAT_COLS[:-2]:
                    psum[c] += int(sd[c] or 0)
            tot = tm["foot"].get("ΣΥΝΟΛΟ")
            tmr = tm["foot"].get("ΟΜΑΔΙΚΑ - ΠΑΓΚΟΣ")
            if tot is None:
                bad["no ΣΥΝΟΛΟ row"].append((gid, side))
                continue
            td = stat_dict(tot)
            T.append(dict(base, row_kind="total", **td, **prov))
            if tmr is not None:
                T.append(dict(base, row_kind="team", **stat_dict(tmr), **prov))
            pts_total = int(td["points"] or -1)
            score = b[f"{side}_score"]
            checks["team_sides"] += 1
            if pts_total == int(psum["points"]) and tm["players"]:
                checks["player_pts_sum_eq_team_total"] += 1
            else:
                bad["player pts sum != team total"].append((gid, side, int(psum["points"]), pts_total))
            if score != "" and pts_total == int(score):
                checks["team_total_eq_headline_score"] += 1
            else:
                bad["team total != headline score"].append((gid, side, pts_total, score))
            if score != "" and int(psum["points"]) == int(score):
                checks["player_pts_sum_eq_headline_score"] += 1
            # per-stat: player column sums vs total row, where total row prints a number
            for c in ("two_pt_made", "two_pt_att", "three_pt_made", "three_pt_att", "ft_made", "ft_att", "assists", "steals", "blocks"):
                if td[c] != "":
                    checks["stat_sum_checked"] += 1
                    if int(td[c]) == psum[c]:
                        checks["stat_sum_eq_total"] += 1
                    else:
                        bad["stat sum != total row"].append((gid, side, c, psum[c], td[c]))
            # rebounds / turnovers: player rows plus the team row (when printed) against the total row
            tmd = stat_dict(tmr) if tmr is not None else {}
            for c in ("rebounds", "def_rebounds", "off_rebounds", "turnovers"):
                if td[c] != "":
                    checks["reb_to_checked"] += 1
                    if int(td[c]) == psum[c] + int(tmd.get(c) or 0):
                        checks["reb_to_players_plus_team_eq_total"] += 1
                    else:
                        bad["rebounds/turnovers players+team != total"].append((gid, side, c, psum[c], tmd.get(c), td[c]))
            # points arithmetic inside the total row
            if all(td[c] != "" for c in ("points", "two_pt_made", "three_pt_made", "ft_made")):
                checks["total_row_2x2+3x3+ft_checked"] += 1
                if 2 * int(td["two_pt_made"]) + 3 * int(td["three_pt_made"]) + int(td["ft_made"]) == pts_total:
                    checks["total_row_2x2+3x3+ft_eq_points"] += 1
                else:
                    bad["total row shot arithmetic"].append((gid, side))
            # quarter sums
            q = [b["quarters"].get(k) for k in qlabs]
            if all(q) and all(x[0 if side == "home" else 1] != "" for x in q):
                qsum = sum(int(x[0 if side == "home" else 1]) for x in q)
                checks["quarter_sum_checked"] += 1
                if score != "" and qsum == int(score):
                    checks["quarter_sum_eq_score"] += 1
                else:
                    bad["quarter sum != score (Q1-Q4 only printed; overtime not shown)"].append((gid, side, qsum, score))

    # ---- write
    gh = ["game_id", "season", "championship_id", "phase_id", "phase_name", "series_param", "round_label", "month_heading", "game_date", "date_text",
          "time_text", "venue", "tv_channel", "home_team_id", "home_team_name", "away_team_id", "away_team_name", "home_score", "away_score"] + \
         [f"{s}_{k.lower()}" for k in qlabs for s in ("home", "away")] + ["referees", "commissioners", "source", "list_source_file", "list_source_url",
          "list_retrieved_at", "box_source_file", "box_source_url", "box_retrieved_at"]
    th = ["game_id", "season", "team_id", "team_name", "home_away", "row_kind"] + STAT_COLS + ["source", "source_file", "source_url", "retrieved_at"]
    ph = ["game_id", "season", "team_id", "team_name", "home_away", "player_id", "shirt_number", "last_name", "first_name", "name_as_shown"] + \
         STAT_COLS + ["source", "source_file", "source_url", "retrieved_at"]
    os.makedirs(DATA, exist_ok=True)
    for name, hdr, rows in (("esake_games", gh, G), ("esake_team_box", th, T), ("esake_player_box", ph, P)):
        w = TableWriter(DATA, name, hdr)
        for r in rows:
            w.writedict(r)
        w.close()

    # ---- report
    print("list pages read", list_pages, "(empty:", empty_pages, ") pages per (season, phase):", dict(sorted(cnt_pages.items())))
    print("unique games listed", len(games), "| duplicate listings identical", dup_same, "| duplicates that differ", len(dup_diff), dup_diff[:5])
    print("selected-option season vs mapping mismatches", len(sel_mismatch), sel_mismatch[:3])
    print("box pages parsed", len(boxes), "failures", len(box_fail), box_fail[:5])
    print("skipped games:", dict(skipped))
    print("tables: esake_games", len(G), "esake_team_box", len(T), "esake_player_box", len(P))
    print("per season (games listed <= cutoff / with headline score / with box / no score yet / score but no box):")
    for s in seasons_order:
        gs = [r for r in G if r["season"] == s]
        sc = [r for r in gs if r["home_score"] != ""]
        bx = [r for r in gs if r["box_source_file"]]
        ns = [r for r in gs if r["home_score"] == ""]
        nb = [r for r in sc if not r["box_source_file"]]
        phs = collections.Counter(r["phase_id"] for r in gs)
        print(f"  {s}: games {len(gs)} (phases {dict(phs)}) score {len(sc)} box {len(bx)} no-score {len(ns)} score-no-box {len(nb)} "
              f"team_box {sum(1 for r in T if r['season'] == s)} player_box {sum(1 for r in P if r['season'] == s)} "
              f"dates {min(r['game_date'] for r in gs)}..{max(r['game_date'] for r in gs)}")
    print("games after cutoff dropped:", skipped.get("dated after cutoff", 0))
    print("checks:", dict(checks))
    for k, v in bad.items():
        print(f"  mismatch [{k}] {len(v)}: {v[:6]}")
    nb_all = [r["game_id"] for r in G if r["home_score"] != "" and not r["box_source_file"]]
    print("scored games without a saved box page:", len(nb_all), nb_all[:10])
    nopl = collections.Counter(p["game_id"] for p in P)
    print("box pages with fewer than 10 player rows:", [g for g in {r["game_id"] for r in G if r["box_source_file"]} if nopl[g] < 10][:10])
    print("columns banned check:", [c for c in gh + th + ph if banned(c)])


if __name__ == "__main__":
    main()
