#!/usr/bin/env python3
"""Extract tables from the saved AFL Tables pages (afltables.com, raw/ + RECEIPTS.csv; no network; added 12 Dec 2026).
Pure text parsing of the saved HTML (regex; nothing is executed). Values are as printed on the page, empty cell -> ''.
Game pages (raw/afltables.com_afl_stats_games_<YYYY>_<code>.html.gz, 1,280 games 2021-2026):
  afltables_games, afltables_team_quarters, afltables_umpires, afltables_player_stats, afltables_team_totals,
  afltables_player_details, afltables_scoring_progression
Season pages: afltables_season_games (seas/<y>), afltables_crowds (crowds/<y>), afltables_brownlow (brownlow<y>),
  afltables_brownlow_rbr_votes (brownlow<y>rbr -> per-game player stat rows incl. BR votes), afltables_season_player_totals
  (stats/<y> and <y>a), afltables_season_team_totals (stats/<y>s), afltables_team_game_stats (stats/<y>t "for-against" pairs).
Nothing is computed: every number is a printed cell. Rows dated after 2026-12-09 are dropped (none exist).
Run: cd afl_r2 && python3 -I scripts/extract_afltables.py"""
import os, re, csv, gzip, glob, html, sys, time
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data")
CUTOFF = "2026-12-09"
BANNED = re.compile(r"odds|price|spread|ticket|fantasy|bookmaker|predict|\btips?\b|market|salary|poll", re.I)
PART = 34_000_000  # bytes of plain CSV per part (gz parts are far smaller; plain files stay < 40 MB)

REC = {}
with open(os.path.join(ROOT, "RECEIPTS.csv"), newline="") as f:
    for r in csv.DictReader(f):
        if r["http_status"] == "200" and r["raw_path"]:
            REC[r["raw_path"]] = (r["url"], r["retrieved_at"])


def prov(rp):
    u, t = REC[rp]
    return {"source_url": u, "source_file": rp, "retrieved_at": t}


def write_table(name, cols, rows):
    assert not any(BANNED.search(c) for c in cols), name
    for old in glob.glob(os.path.join(OUT, name + ".csv*")) + glob.glob(os.path.join(OUT, name + "_part*.csv*")):
        os.remove(old)
    plain = os.path.join(OUT, name + ".csv")
    with open(plain, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c, "") for c in cols])
    sz = os.path.getsize(plain)
    if sz <= 3_000_000:
        return plain, len(rows)
    with open(plain, "rb") as fi, gzip.open(plain + ".gz", "wb", compresslevel=9) as fo:
        fo.write(fi.read())
    os.remove(plain)
    assert os.path.getsize(plain + ".gz") < 40_000_000, name
    return plain + ".gz", len(rows)


def rd(rp):
    with gzip.open(os.path.join(ROOT, rp), "rt", encoding="utf-8", errors="replace") as f:
        return re.sub(r"\s+", " ", f.read())


def txt(x):
    x = re.sub(r"<br\s*/?>", " ", x, flags=re.I)
    x = re.sub(r"<[^>]+>", "", x)
    x = html.unescape(x).replace("\xa0", " ")
    return re.sub(r"\s+", " ", x).strip()


def tables(h):
    """list of (header_th_texts_first_row, full table html)"""
    out = []
    for m in re.finditer(r"<table\b[^>]*>((?:(?!<table\b).)*?)</table>", h, flags=re.S):
        out.append(m.group(1))
    return out


def rows_of(t):
    """-> list of rows; row = list of (colspan, text, rawhtml, is_th); sections tagged by thead/tbody/tfoot"""
    res = []
    sect = "body"
    pos = 0
    for m in re.finditer(r"<(/?)(thead|tbody|tfoot)\b|<tr\b[^>]*>(.*?)(?=<tr\b|</thead|</tbody|</tfoot|$)", t, flags=re.S):
        if m.group(2):
            sect = {"tbody": "body", "tfoot": "foot", "thead": "head"}[m.group(2)] if not m.group(1) else sect
            continue
        row = m.group(3)
        cells = []
        for cm in re.finditer(r"<t([dh])\b([^>]*)>(.*?)(?=<t[dh]\b|</tr>|$)", row, flags=re.S):
            cs = re.search(r"colspan=\"?(\d+)", cm.group(2))
            raw = re.sub(r"</t[dh]>\s*$", "", cm.group(3))
            cells.append((int(cs.group(1)) if cs else 1, txt(raw), raw, cm.group(1) == "h"))
        if cells:
            res.append((sect, cells))
    return res


def expand(cells):
    out = []
    for cs, tx, raw, th in cells:
        out.append(tx)
        out.extend([None] * (cs - 1))
    return out


def link(raw):
    m = re.search(r'href="([^"]+)"', raw)
    return m.group(1) if m else ""


STATS = ["KI", "MK", "HB", "DI", "GL", "BH", "HO", "TK", "RB", "IF", "CL", "CG", "FF", "FA", "BR", "CP", "UP", "CM", "MI", "1%", "BO", "GA", "%P"]
SC = [("kicks", "KI"), ("marks", "MK"), ("handballs", "HB"), ("disposals", "DI"), ("goals", "GL"), ("behinds", "BH"),
      ("hit_outs", "HO"), ("tackles", "TK"), ("rebound_50s", "RB"), ("inside_50s", "IF"), ("clearances", "CL"),
      ("clangers", "CG"), ("frees_for", "FF"), ("frees_against", "FA"), ("brownlow_votes", "BR"),
      ("contested_possessions", "CP"), ("uncontested_possessions", "UP"), ("contested_marks", "CM"),
      ("marks_inside_50", "MI"), ("one_percenters", "1%"), ("bounces", "BO"), ("goal_assists", "GA"),
      ("pct_played", "%P")]
PROV = ["source_url", "source_file", "retrieved_at"]

# ---------------------------------------------------------------- game pages
G_COLS = ["season", "game_code", "round", "venue", "venue_url", "date_text", "date", "start_time_text", "attendance",
          "home_team", "away_team", "home_q1_g", "home_q1_b", "home_q1_total", "home_q2_g", "home_q2_b", "home_q2_total",
          "home_q3_g", "home_q3_b", "home_q3_total", "home_final_g", "home_final_b", "home_final_total",
          "away_q1_g", "away_q1_b", "away_q1_total", "away_q2_g", "away_q2_b", "away_q2_total",
          "away_q3_g", "away_q3_b", "away_q3_total", "away_final_g", "away_final_b", "away_final_total",
          "qrt_margin_text", "qrt_scores_text", "field_umpires_text", "home_rushed_behinds", "away_rushed_behinds",
          "home_biggest_lead", "home_biggest_lead_when", "away_biggest_lead", "away_biggest_lead_when", "game_time_text",
          "prev_game_code", "next_game_code"] + PROV
Q_COLS = ["season", "game_code", "team", "side", "quarter", "goals", "behinds", "total", "qtr_margin_text", "qtr_scores_text"] + PROV
U_COLS = ["season", "game_code", "umpire", "umpire_url", "career_games_at_game", "order"] + PROV
P_COLS = ["season", "game_code", "team", "side", "jumper", "sub_flag", "player", "player_url"] + [k for k, _ in SC] + PROV
T_COLS = ["season", "game_code", "team", "side", "row_type", "rushed_behinds"] + [k for k, _ in SC] + PROV
D_COLS = ["season", "game_code", "team", "side", "jumper", "player", "player_url", "age_text", "career_games_text",
          "career_goals_text", "team_games_text", "team_goals_text"] + PROV
S_COLS = ["season", "game_code", "quarter", "quarter_length_text", "seq", "scoring_side", "team", "scorer_text", "event_type",
          "time_text", "home_goals", "home_behinds", "home_total", "away_goals", "away_behinds", "away_total"] + PROV

SCORE = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def parse_game(rp, season, code):
    h = rd(rp)
    ts = tables(h)
    p = prov(rp)
    # header table
    t0 = rows_of(ts[0])
    hdr_raw = t0[0][1]
    hdr_txt = " ".join(c[1] for c in hdr_raw if "Round:" in c[1])
    m = re.search(r"Round:\s*(.*?)\s*Venue:\s*(.*?)\s*Date:\s*(.*?)\s*(?:Attendance:\s*(\S*))?$", hdr_txt)
    rnd, venue, datetxt, att = m.groups() if m else ("", "", "", "")
    att = att or ""
    venue_url = ""
    for c in hdr_raw:
        if "Venue:" in c[2]:
            venue_url = link(c[2].split("Venue:")[1])
    dm = re.match(r"\w+,?\s+(\d+)-(\w+)-(\d{4})\s*(.*)", datetxt)
    iso, tm = "", ""
    if dm:
        mon = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}[dm.group(2)[:3]]
        iso = "%s-%02d-%02d" % (dm.group(3), mon, int(dm.group(1)))
        tm = dm.group(4)
    prev_c = next_c = ""
    l = re.search(r'href="\.\./\d{4}/(\d+)\.html"[^>]*>&larr;', hdr_raw[0][2]) if hdr_raw else None
    allhdr = ts[0]
    pl = re.search(r'href="[^"]*?/(\d+)\.html"[^>]*>&larr;', allhdr)
    nx = re.search(r'href="[^"]*?/(\d+)\.html"[^>]*>&rarr;', allhdr)
    prev_c = pl.group(1) if pl else ""
    next_c = nx.group(1) if nx else ""
    teams = []
    qtr_margin = qtr_scores = umps_txt = ""
    umps = []
    for sect, cells in t0[1:]:
        lab = cells[0][1]
        if len(cells) >= 5 and SCORE.search(cells[1][1]) and lab not in ("Qrt margin", "Qrt scores"):
            teams.append((lab, [SCORE.search(c[1]).groups() for c in cells[1:5]]))
        elif lab == "Qrt margin":
            qtr_margin = " | ".join(c[1] for c in cells[1:])
        elif lab == "Qrt scores":
            qtr_scores = " | ".join(c[1] for c in cells[1:])
        elif lab == "Field umpires":
            umps_txt = cells[1][1]
            for um in re.finditer(r'<a href="([^"]*)">([^<]*)(?:<a/>|</a>)?\s*</?a?>?\s*\((\d+)\)', cells[1][2]):
                umps.append((um.group(2).strip(), um.group(1), um.group(3)))
    # fall back umpire parse
    if not umps and umps_txt:
        for i, um in enumerate(re.finditer(r"([^,()]+?)\s*\((\d+)\)", umps_txt)):
            umps.append((um.group(1).strip(), "", um.group(2)))
    (home, hs), (away, as_) = teams[0], teams[1]
    # match statistics + player details
    stat_tabs, det_tabs, prog = [], [], None
    for t in ts[1:]:
        rows = rows_of(t)
        if not rows:
            continue
        first = rows[0][1][0][1]
        if " Match Statistics" in first:
            stat_tabs.append((first.split(" Match Statistics")[0], rows))
        elif first.endswith("Player Details"):
            det_tabs.append((first[: -len(" Player Details")], rows))
        elif first == "Scoring progression":
            prog = rows
    side_of = {home: "home", away: "away"}
    P, T, D, S, Q, U = [], [], [], [], [], []
    rushed = {}
    for team, rows in stat_tabs:
        side = side_of.get(team, "")
        hdr = [c[1] for c in rows[1][1]]
        assert hdr[:2] == ["#", "Player"] and hdr[2:] == STATS, (rp, hdr)
        for sect, cells in rows[2:]:
            if sect == "foot":
                ex = expand(cells)
                lab = ex[0]
                if lab == "Rushed":
                    # value sits under the BH column
                    vals = [x for x in ex[1:] if x not in (None, "")]
                    rushed[team] = vals[0] if vals else ""
                    T.append(dict(season=season, game_code=code, team=team, side=side, row_type="rushed_behinds",
                                  rushed_behinds=rushed[team], **p))
                elif lab in ("Totals", "Opposition"):
                    vals = ex[2:]
                    assert len(vals) == 23, (rp, lab, len(vals))
                    d = dict(season=season, game_code=code, team=team, side=side, row_type=lab.lower(), **p)
                    for (k, _), v in zip(SC, vals):
                        d[k] = v or ""
                    T.append(d)
                continue
            if sect != "body" or len(cells) != 25:
                continue
            jt = cells[0][1]
            sub = "on" if "↑" in jt else ("off" if "↓" in jt else "")
            jn = re.sub(r"[↑↓]", "", jt).strip()
            d = dict(season=season, game_code=code, team=team, side=side, jumper=jn, sub_flag=sub, player=cells[1][1],
                     player_url=link(cells[1][2]), **p)
            for (k, _), c in zip(SC, cells[2:]):
                d[k] = c[1]
            P.append(d)
    for team, rows in det_tabs:
        side = side_of.get(team, "")
        for sect, cells in rows[2:]:
            if len(cells) != 7 or sect != "body":
                continue
            D.append(dict(season=season, game_code=code, team=team, side=side, jumper=cells[0][1], player=cells[1][1],
                          player_url=link(cells[1][2]), age_text=cells[2][1], career_games_text=cells[3][1],
                          career_goals_text=cells[4][1], team_games_text=cells[5][1], team_goals_text=cells[6][1], **p))
    # quarters
    qm = [x.strip() for x in qtr_margin.split("|")]
    qs = [x.strip() for x in qtr_scores.split("|")]
    for team, sc, side in ((home, hs, "home"), (away, as_, "away")):
        for qi, (g, b, tt) in enumerate(sc):
            Q.append(dict(season=season, game_code=code, team=team, side=side, quarter=qi + 1, goals=g, behinds=b, total=tt,
                          qtr_margin_text=qm[qi] if qi < len(qm) else "", qtr_scores_text=qs[qi] if qi < len(qs) else "", **p))
    for i, (n, u, cg) in enumerate(umps):
        U.append(dict(season=season, game_code=code, umpire=n, umpire_url=u, career_games_at_game=cg, order=i + 1, **p))
    # scoring progression
    bl = {"home": ("", ""), "away": ("", "")}
    gt = ""
    if prog:
        quarter, qlen, seq = 0, "", 0
        for sect, cells in prog[2:]:
            if len(cells) == 1 and "quarter" in cells[0][1]:
                mq = re.match(r"(\w+) quarter \(([^)]*)\)", cells[0][1])
                quarter = {"1st": 1, "2nd": 2, "3rd": 3, "4th": 4}.get(mq.group(1), 0) if mq else 0
                qlen = mq.group(2) if mq else ""
                continue
            if len(cells) != 5:
                continue
            if cells[0][1].startswith("Biggest lead") or "Biggest lead" in cells[3][1]:
                def bg(s):
                    mm = re.match(r"Biggest lead:\s*(\d+)\s*(?:\(([^)]*)\))?", s)
                    return (mm.group(1), mm.group(2) or "") if mm else ("", "")
                bl["home"], bl["away"] = bg(cells[0][1]), bg(cells[3][1])
                gt = cells[2][1].replace("Game time:", "").strip()
                continue
            sm = re.findall(r"(\d+)\.(\d+)\.<b>(\d+)", cells[2][2])
            if len(sm) != 2:
                sm = [SCORE.search(x).groups() for x in re.split(r"\s-\s", cells[2][1])]
            if cells[0][1]:
                ss, who, tm_ = "home", cells[0][1], cells[1][1]
            else:
                ss, who, tm_ = "away", cells[4][1], cells[3][1]
            et = "rushed behind" if who.lower() == "rushed behind" else ("goal" if who.endswith(" goal") else ("behind" if who.endswith(" behind") else ""))
            seq += 1
            S.append(dict(season=season, game_code=code, quarter=quarter, quarter_length_text=qlen, seq=seq, scoring_side=ss,
                          team=home if ss == "home" else away, scorer_text=who, event_type=et, time_text=tm_,
                          home_goals=sm[0][0], home_behinds=sm[0][1], home_total=sm[0][2],
                          away_goals=sm[1][0], away_behinds=sm[1][1], away_total=sm[1][2], **p))
    g = dict(season=season, game_code=code, round=rnd, venue=venue, venue_url=venue_url, date_text=datetxt, date=iso,
             start_time_text=tm, attendance=att, home_team=home, away_team=away, qtr_margin_text=qtr_margin,
             qrt_margin_text=qtr_margin, qrt_scores_text=qtr_scores, field_umpires_text=umps_txt,
             home_rushed_behinds=rushed.get(home, ""), away_rushed_behinds=rushed.get(away, ""),
             home_biggest_lead=bl["home"][0], home_biggest_lead_when=bl["home"][1],
             away_biggest_lead=bl["away"][0], away_biggest_lead_when=bl["away"][1], game_time_text=gt,
             prev_game_code=prev_c, next_game_code=next_c, **p)
    for pre, sc in (("home", hs), ("away", as_)):
        for qi, nm in enumerate(["q1", "q2", "q3", "final"]):
            g[f"{pre}_{nm}_g"], g[f"{pre}_{nm}_b"], g[f"{pre}_{nm}_total"] = sc[qi]
    return g, Q, U, P, T, D, S


def run_games():
    files = sorted(glob.glob(os.path.join(ROOT, "raw", "afltables.com_afl_stats_games_*.html.gz")))
    allr = defaultdict(list)
    for fp in files:
        rp = "raw/" + os.path.basename(fp)
        m = re.match(r"afltables\.com_afl_stats_games_(\d{4})_(\d+)\.html\.gz", os.path.basename(fp))
        season, code = m.group(1), m.group(2)
        g, Q, U, P, T, D, S = parse_game(rp, season, code)
        if g["date"] and g["date"] > CUTOFF:
            continue
        for k, v in zip(["g", "q", "u", "p", "t", "d", "s"], [[g], Q, U, P, T, D, S]):
            allr[k].extend(v)
    res = {}
    res["afltables_games"] = write_table("afltables_games", G_COLS, allr["g"])
    res["afltables_team_quarters"] = write_table("afltables_team_quarters", Q_COLS, allr["q"])
    res["afltables_umpires"] = write_table("afltables_umpires", U_COLS, allr["u"])
    res["afltables_player_stats"] = write_table("afltables_player_stats", P_COLS, allr["p"])
    res["afltables_team_totals"] = write_table("afltables_team_totals", T_COLS, allr["t"])
    res["afltables_player_details"] = write_table("afltables_player_details", D_COLS, allr["d"])
    res["afltables_scoring_progression"] = write_table("afltables_scoring_progression", S_COLS, allr["s"])
    return res, allr


# ---------------------------------------------------------------- season-level pages
def season_games(season):
    rp = f"raw/afltables.com_afl_seas_{season}.html.gz"
    h = rd(rp)
    p = prov(rp)
    out = []
    rnd = ""
    for t in tables(h):
        rows = rows_of(t)
        if len(rows) == 1 and (rows[0][1][0][1].startswith("Round") or "Final" in rows[0][1][0][1]):
            rnd = re.sub(r"\s*\*.*$", "", rows[0][1][0][1]).strip()
            continue
        if len(rows) == 2 and len(rows[0][1]) >= 4 and len(rows[1][1]) >= 4:
            a, b = rows[0][1], rows[1][1]
            code = re.search(r"games/\d{4}/(\d+)\.html", b[3][2])
            att = re.search(r"Att:\s*([\d,]*)", a[3][1])
            ven = re.search(r"Venue:\s*(.*)$", a[3][1])
            dt = re.match(r"(.*?)\s*Att:", a[3][1])
            out.append(dict(season=season, round=rnd, team_a=a[0][1], team_b=b[0][1], a_quarters_text=a[1][1], b_quarters_text=b[1][1],
                            a_total=a[2][1], b_total=b[2][1], date_time_text=dt.group(1) if dt else a[3][1],
                            attendance=(att.group(1).replace(",", "") if att else ""), venue=ven.group(1).strip() if ven else "",
                            venue_url=link(a[3][2]), result_text=b[3][1], game_code=code.group(1) if code else "", **p))
    return out


SG_COLS = ["season", "round", "team_a", "team_b", "a_quarters_text", "b_quarters_text", "a_total", "b_total", "date_time_text",
           "attendance", "venue", "venue_url", "result_text", "game_code"] + PROV


def crowds(season):
    rp = f"raw/afltables.com_afl_crowds_{season}.html.gz"
    h = rd(rp)
    p = prov(rp)
    out = []
    ts = tables(h)
    rows = rows_of(ts[0])
    for sect, cells in rows:
        if sect != "body" or len(cells) != 13:
            continue
        v = [c[1] for c in cells]
        out.append(dict(season=season, team=v[0], home_attendance=v[1], home_games=v[2], home_average=v[3], away_attendance=v[4],
                        away_games=v[5], away_average=v[6], ha_total_attendance=v[7], ha_games=v[8], ha_average=v[9],
                        finals_attendance=v[10], finals_games=v[11], finals_average=v[12], **p))
    # other tables on the crowds page (highest attendances etc.)
    other = []
    for t in ts[1:]:
        rr = rows_of(t)
        for k, (sect, cells) in enumerate(rr):
            other.append(dict(season=season, table_no=ts.index(t), row_no=k, cells_text=" | ".join(c[1] for c in cells), **p))
    return out, other


CR_COLS = ["season", "team", "home_attendance", "home_games", "home_average", "away_attendance", "away_games", "away_average",
           "ha_total_attendance", "ha_games", "ha_average", "finals_attendance", "finals_games", "finals_average"] + PROV
CRO_COLS = ["season", "table_no", "row_no", "cells_text"] + PROV


def brownlow(season):
    rp = f"raw/afltables.com_afl_brownlow_brownlow{season}.html.gz"
    h = rd(rp)
    p = prov(rp)
    ts = tables(h)
    rows = rows_of(ts[0])
    hd = [c[1] for c in rows[0][1]]
    gi = hd.index("GM")
    out = []
    for sect, cells in rows[1:]:
        if len(cells) != len(hd):
            continue
        v = [c[1] for c in cells]
        d = dict(season=season, player=v[0], player_url=link(cells[0][2]), team=v[1], total_votes=v[2], **p)
        for i in range(3, gi):
            d[f"round_{hd[i]}"] = v[i]
        d["games_played"] = v[gi]
        d["three_vote_games"], d["two_vote_games"], d["one_vote_games"], d["games_with_votes"] = v[gi + 1:gi + 5]
        out.append(d)
    return out


BR_COLS = ["season", "player", "player_url", "team", "total_votes"] + [f"round_{i}" for i in range(1, 29)] + [
    "games_played", "three_vote_games", "two_vote_games", "one_vote_games", "games_with_votes"] + PROV


def brownlow_rbr(season):
    rp = f"raw/afltables.com_afl_brownlow_brownlow{season}rbr.html.gz"
    h = rd(rp)
    p = prov(rp)
    out = []
    for t in tables(h):
        rows = rows_of(t)
        if not rows or not rows[0][1][0][1].startswith("Round"):
            continue
        rnd = rows[0][1][0][1]
        hdr = [c[1] for c in rows[1][1]]
        game = gcode = ""
        for sect, cells in rows[2:]:
            if len(cells) == 1 and cells[0][3]:
                game = cells[0][1]
                gm = re.search(r"games/\d{4}/(\d+)\.html", cells[0][2])
                gcode = gm.group(1) if gm else ""
                continue
            if len(cells) != len(hdr):
                continue
            d = dict(season=season, round=rnd, game_text=game, game_code=gcode, player=cells[0][1],
                     player_url=link(cells[0][2]), team=cells[1][1], **p)
            for (k, a), c in zip(SC[:], cells[2:]):
                pass
            for hn, c in zip(hdr[2:], cells[2:]):
                d["s_" + hn] = c[1]
            out.append(d)
    return out


BRR_COLS = ["season", "round", "game_text", "game_code", "player", "player_url", "team"] + ["s_" + a for _, a in SC] + PROV


def season_player_totals(season, kind):
    """kind '' = stats/<y>.html (per team tables) ; 'a' = all players"""
    rp = f"raw/afltables.com_afl_stats_{season}{kind}.html.gz"
    h = rd(rp)
    p = prov(rp)
    out = []
    nall = 0
    for t in tables(h):
        rows = rows_of(t)
        if len(rows) < 2:
            continue
        top = rows[0][1]
        team = ""
        hi = 0
        if len(top) == 1 and top[0][3]:  # team caption row
            team = txt(re.sub(r"\[.*", "", top[0][2]))
            hi = 1
        hdr = [c[1] for c in rows[hi][1]]
        if "GM" not in hdr or "KI" not in hdr:
            continue
        if kind == "a":
            tk = "all_players_totals" if nall == 0 else "all_players_averages"  # page tabs: 'By totals', 'By averages'
            nall += 1
        else:
            tk = "team_players_totals"
        for sect, cells in rows[hi + 1:]:
            if len(cells) != len(hdr):
                continue
            d = dict(season=season, table_kind=tk, team=team, **p)
            for hn, c in zip(hdr, cells):
                if hn == "Player":
                    d["player"] = c[1]
                    d["player_url"] = link(c[2])
                elif hn == "TM":
                    d["team"] = c[1]
                elif hn == "#":
                    d["jumper"] = c[1]
                else:
                    d["s_" + hn] = c[1]
            out.append(d)
    return out


SPT_COLS = ["season", "table_kind", "team", "jumper", "player", "player_url", "s_GM"] + ["s_" + a for _, a in SC[:4]] + ["s_DA"] + [
    "s_" + a for _, a in SC[4:]] + ["s_SU"] + PROV


def season_team_totals(season):
    rp = f"raw/afltables.com_afl_stats_{season}s.html.gz"
    h = rd(rp)
    p = prov(rp)
    out = []
    for ti, t in enumerate(tables(h)):
        rows = rows_of(t)
        if not rows:
            continue
        hdr = [c[1] for c in rows[0][1]]
        if len(hdr) < 5 or not hdr[0].startswith("Team Totals"):
            continue
        which = "for" if "For" in hdr[0] else ("against" if "Against" in hdr[0] else hdr[0])
        for sect, cells in rows[1:]:
            if len(cells) != len(hdr):
                continue
            d = dict(season=season, table=which, team=cells[0][1], **p)
            for hn, c in zip(hdr[1:], cells[1:]):
                d["s_" + hn] = c[1]
            out.append(d)
    return out


STT_COLS = ["season", "table", "team"] + ["s_" + a for a in ["KI", "MK", "HB", "DI", "GL", "BH", "HO", "TK", "RB", "IF", "CL", "CG", "FF", "FA", "BR", "CP", "UP", "CM", "MI", "1%", "BO", "GA"]] + PROV


def team_game_stats(season):
    rp = f"raw/afltables.com_afl_stats_{season}t.html.gz"
    h = rd(rp)
    p = prov(rp)
    merged = {}
    order = []
    for t in tables(h):
        rows = rows_of(t)
        if len(rows) < 3:
            continue
        top = rows[0][1]
        if len(top) != 1 or "Team Statistics" not in top[0][1]:
            continue
        team = top[0][1].split(" Team Statistics")[0]
        hdr = [c[1] for c in rows[1][1]]
        for sect, cells in rows[2:]:
            if len(cells) != len(hdr):
                continue
            gm = re.search(r"games/\d{4}/(\d+)\.html", cells[0][2])
            key = (team, gm.group(1) if gm else cells[0][1])
            if key not in merged:
                merged[key] = dict(season=season, team=team, game_code=gm.group(1) if gm else "", round=cells[0][1],
                                   opponent=cells[1][1], **p)
                order.append(key)
            for hn, c in zip(hdr[2:], cells[2:]):
                merged[key]["s_" + hn] = c[1]
    return [merged[k] for k in order]


TGS_COLS = ["season", "team", "game_code", "round", "opponent"] + ["s_" + a for a in ["KI", "MK", "HB", "DI", "GL", "BH", "HO", "TK", "RB", "IF", "CL", "CG", "FF", "FA", "BR", "CP", "UP", "CM", "MI", "1%", "BO", "GA"]] + PROV


def run_seasons():
    res = {}
    seasons = [str(y) for y in range(2021, 2027)]
    SG, CR, CRO, BR, BRR, SPT, STT, TGS = ([] for _ in range(8))
    for s in seasons:
        SG += season_games(s)
        a, b = crowds(s)
        CR += a
        CRO += b
        BR += brownlow(s)
        BRR += brownlow_rbr(s)
        SPT += season_player_totals(s, "")
        SPT += season_player_totals(s, "a")
        STT += season_team_totals(s)
        TGS += team_game_stats(s)
    res["afltables_season_games"] = write_table("afltables_season_games", SG_COLS, SG)
    res["afltables_crowds"] = write_table("afltables_crowds", CR_COLS, CR)
    res["afltables_crowds_other_tables"] = write_table("afltables_crowds_other_tables", CRO_COLS, CRO)
    res["afltables_brownlow"] = write_table("afltables_brownlow", BR_COLS, BR)
    res["afltables_brownlow_rbr_votes"] = write_table("afltables_brownlow_rbr_votes", BRR_COLS, BRR)
    res["afltables_season_player_totals"] = write_table("afltables_season_player_totals", SPT_COLS, SPT)
    res["afltables_season_team_totals"] = write_table("afltables_season_team_totals", STT_COLS, STT)
    res["afltables_team_game_stats"] = write_table("afltables_team_game_stats", TGS_COLS, TGS)
    return res


if __name__ == "__main__":
    t0 = time.time()
    r1, _ = run_games()
    r2 = run_seasons() if "--games-only" not in sys.argv else {}
    for k, (path, n) in {**r1, **r2}.items():
        print(k, n, os.path.basename(path), os.path.getsize(path))
    print("seconds", round(time.time() - t0, 1))
