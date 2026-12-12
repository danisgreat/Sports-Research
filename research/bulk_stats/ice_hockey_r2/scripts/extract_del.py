"""DEL (Deutsche Eishockey Liga) extract, offline from raw/www.del.org_* pages (source_type=original, 2026-27 regular season).
Run: python3 -I scripts/extract_del.py      (writes data/del_*.csv ; existing tables untouched)

Per game (4 pages each: main, /boxscore, /playbyplay, /shots):
  del_games            header: Spieltag, kickoff, teams, final score, scoreboard (period goals as printed), Ort, Zuschauer, Schiedsrichter, Linesperson
  del_game_periods     the scoreboard table cell by cell (team, period label, goals)
  del_events           play-by-play rows (period tab, game time, team where the page shows a team logo, raw text, parsed type/player/number/assists/reason, running score)
  del_event_summary    the 'Zusammenfassung' table of the main page (goals, penalties WITH penalty minutes, timeouts, period start/end; team on every row)
  del_player_games     boxscore page: one row per listed skater / goalie (G A PTS +/- PIM SOG BLKS FOW FOL FO% Shifts TOI PP TOI SH TOI; goalie GT Saves SV% Min)
  del_team_comparison  'Vergleich' block of the playbyplay page (label, home value, away value as printed)
Per season (season pages): del_schedule (spielplan pages, rows dated up to the 9 Dec 2026 cutoff only), del_standings (tabelle + archive page),
  del_attendance (zuschauer), del_team_shots (teamstats_schuesse), del_player_season (playerstats_basis), del_goalie_season (goaliestats_basis),
  del_leaders (top-spieler pages: leader boxes, category as printed)
Values are stored as printed (text); nothing is computed. The shots pages contain no data (only the page shell) and are not tabled.
xGF / xGA columns of the standings page are values stated by the source (a model output of the source); they are kept as columns named xgf/xga and
flagged in the README so the owner can drop them."""
import gzip, html as H, json, os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
PRE = "www.del.org_"
PROV = ["source_type", "source_url", "retrieved_at"]


def prov(fn):
    url, ts = REC.get("raw/" + fn, ("", ""))
    return ["original", url, ts]


def rd(fn):
    return gzip.open(os.path.join(RAW, fn), "rt", encoding="utf-8", errors="replace").read()


def tx(x, sep=" | "):
    x = re.sub(r"<script.*?</script>|<style.*?</style>", "", x, flags=re.S)
    x = re.sub(r"<br\s*/?>", sep, x)
    x = re.sub(r"<[^>]+>", " ", x)
    x = re.sub(r"\s+", " ", H.unescape(x)).strip()
    return x.replace("﻿", "").strip()


def trs(html):
    return re.findall(r"<tr[^>]*>.*?</tr>", html, re.S)


def tds(tr):
    return re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)


def date_iso(slug):
    d = re.match(r"(\d{2})(\d{2})(\d{4})_", slug)
    return f"{d.group(3)}-{d.group(2)}-{d.group(1)}"


# ---------------------------------------------------------------- event text parser
RE_GOAL = re.compile(r"^Tor(?: \((?P<strength>[A-Z]+\d*)\))?(?: (?P<qual>ins leere Tor|mit Extra-Angreifer))?(?: (?P<qual2>ins leere Tor|mit Extra-Angreifer))? von (?P<p>.+?) \(#(?P<n>\d+)\)"
                     r"(?: (?:\|)? ?auf Vorlage von (?P<a1>.+?) \(#(?P<a1n>\d+)\)(?: und (?P<a2>.+?) \(#(?P<a2n>\d+)\))?)?\s*$")
RE_PEN = re.compile(r"^(?:(?P<min>\d+) Min\. )?(?P<kind>Strafe |Penaltyschuss )?gegen (?P<p>.+?) \(#(?P<n>\d+)\)(?: angetreten von (?P<s>.+?) \(#(?P<sn>\d+)\))?(?: \|)? wegen (?P<r>.+?)\s*$")
RE_TEAMPEN = re.compile(r"^(?P<min>\d+)(?: Min\.)?(?: \|)? wegen (?P<r>\S+)\s*$")
RE_BENCH = re.compile(r"^(?:(?P<min>\d+) Min\. )?Bankstrafe angetreten von (?P<p>.+?) \(#(?P<n>\d+)\)(?: \|)? wegen (?P<r>.+?)\s*$")
RE_PS = re.compile(r"^Penalty von (?P<p>.+?) \(#(?P<n>\d+)\) gg\. (?P<g>.+?) \(#(?P<gn>\d+)\) - (?P<res>.+?)\s*$")
RE_GK = re.compile(r"^Torhüter (?P<d>ins|aus dem) Tor : (?P<p>.+?) \(#(?P<n>\d+)\)\s*$")
EV_H = ["etype", "strength", "qualifier", "player", "player_no", "assist1", "assist1_no", "assist2", "assist2_no", "penalty_minutes", "penalty_served_by",
        "penalty_served_by_no", "reason", "opponent_goalie", "opponent_goalie_no", "result"]


def parse_event(t):
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s*\|$", "", t).strip()
    o = dict.fromkeys(EV_H, "")
    if t.startswith("Tor"):
        m = RE_GOAL.match(t.replace(" | ", " "))
        if m:
            o.update(etype="goal", strength=m["strength"] or "", qualifier=" + ".join(x for x in (m["qual"], m["qual2"]) if x), player=m["p"], player_no=m["n"],
                     assist1=m["a1"] or "", assist1_no=m["a1n"] or "", assist2=m["a2"] or "", assist2_no=m["a2n"] or "")
            return o
    m = RE_PEN.match(t.replace(" | ", " "))
    if m:
        o.update(etype="penalty_shot_awarded" if (m["kind"] or "").startswith("Penaltyschuss") else "penalty", penalty_minutes=m["min"] or "", player=m["p"], player_no=m["n"], penalty_served_by=m["s"] or "", penalty_served_by_no=m["sn"] or "", reason=m["r"])
        return o
    m = RE_TEAMPEN.match(t)
    if m:
        o.update(etype="team_penalty", penalty_minutes=m["min"], reason=m["r"])
        return o
    m = RE_BENCH.match(t.replace(" | ", " "))
    if m:
        o.update(etype="bench_penalty", penalty_minutes=m["min"] or "", player=m["p"], player_no=m["n"], reason=m["r"])
        return o
    m = RE_PS.match(t)
    if m:
        o.update(etype="penalty_shot", player=m["p"], player_no=m["n"], opponent_goalie=m["g"], opponent_goalie_no=m["gn"], result=m["res"])
        return o
    m = RE_GK.match(t)
    if m:
        o.update(etype="goalie_in" if m["d"] == "ins" else "goalie_out", player=m["p"], player_no=m["n"])
        return o
    for k, v in (("Drittelstart", "period_start"), ("Drittelende", "period_end"), ("Auszeit", "timeout")):
        if t.replace(" |", "").strip() == k:
            o["etype"] = v
            return o
    o["etype"] = "other"
    return o


# ---------------------------------------------------------------- game pages
idx = [json.loads(l) for l in open(os.path.join(DATA, "del_games_index.jsonl"), encoding="utf-8")]
G_H = (["season", "phase", "game_id", "slug", "game_date", "spieltag", "weekday_date_text", "kickoff", "home_team", "away_team", "home_goals", "away_goals", "scoreboard_headers",
        "home_period_goals", "away_period_goals", "venue", "attendance_text", "referees", "linespersons", "game_info_other"] + PROV)
GP_H = ["season", "game_id", "slug", "team", "side", "period_label", "goals"] + PROV
EV_COLS = ["season", "game_id", "slug", "game_date", "period_tab", "row_no", "game_time", "team", "event_text"] + EV_H + ["score_home", "score_away"] + PROV
SUM_COLS = ["season", "game_id", "slug", "game_date", "row_no", "game_time", "team", "event_text"] + EV_H + ["score_home", "score_away"] + PROV
PG_H = ["season", "game_id", "slug", "game_date", "team", "side", "position_group", "player_no", "player_name", "player_id", "player_id_from", "player_url_path", "starting_six", "captain_mark",
        "g", "a", "pts", "plus_minus", "pim", "sog", "blks", "fow", "fol", "fo_pct", "shifts", "toi", "pp_toi", "sh_toi",
        "gt", "saves", "sv_pct", "min"] + PROV
TC_H = ["season", "game_id", "slug", "game_date", "label", "home_value", "away_value", "home_team", "away_team"] + PROV
tw = {n: TableWriter(DATA, n, h) for n, h in [("del_games", G_H), ("del_game_periods", GP_H), ("del_events", EV_COLS), ("del_event_summary", SUM_COLS),
                                              ("del_player_games", PG_H), ("del_team_comparison", TC_H)]}
late = 0
for r in sorted(idx, key=lambda r: r["slug"]):
    slug = r["slug"]
    gdate = date_iso(slug)
    if gdate > CUTOFF:
        late += 1
        continue
    gid = slug.rsplit("_", 1)[1]
    season = r["season"]
    fm = PRE + "statistik_spieldetails_" + slug + ".gz"
    if not os.path.exists(os.path.join(RAW, fm)):
        continue
    m = rd(fm)
    pm = prov(fm)
    # header
    head = tx(m[:m.find("Scoreboard")] if "Scoreboard" in m else m)
    hm = re.search(r"Spieltag\s+(\S+)\s+([^,]+,\s*[0-9.]+)\s+(\d{1,2}:\d{2})", head)
    sb = re.search(r'<table class="table table-thead-color alc-event-box-score__scoreboard-table">.*?</table>', m, re.S)
    rows = trs(sb.group(0))
    hdr = [tx(c) for c in tds(rows[0])]
    teams = []
    for tr in rows[1:]:
        c = [tx(x) for x in tds(tr)]
        teams.append(c)
    home, away = teams[0], teams[1]
    info = dict(re.findall(r'alc-event-info__title">(.*?)</span>\s*<span class="alc-event-info__value">(.*?)</span>', m, re.S))
    info = {tx(k): tx(v) for k, v in info.items()}
    known = {"Datum", "Zeit", "Ort", "Zuschauer", "Schiedsrichter", "Linesperson"}
    other = "; ".join(f"{k}={v}" for k, v in info.items() if k not in known)
    tw["del_games"].write([season, r["phase"], gid, slug, gdate, hm.group(1) if hm else "", hm.group(2) if hm else "", hm.group(3) if hm else "",
                           home[0], away[0], home[-1], away[-1], "|".join(hdr[1:]), "|".join(home[1:-1]), "|".join(away[1:-1]),
                           info.get("Ort", ""), info.get("Zuschauer", ""), info.get("Schiedsrichter", ""), info.get("Linesperson", ""), other] + pm)
    for side, c in (("home", home), ("away", away)):
        for lab, v in zip(hdr[1:], c[1:]):
            tw["del_game_periods"].write([season, gid, slug, c[0], side, lab, v] + pm)
    # summary events of main page
    i = m.find("alc-table-stats__play-by-play")
    if i >= 0:
        tb = m[i:m.find("</table>", i)]
        n = 0
        for tr in trs(tb):
            if 'class="event' not in tr[:40]:
                continue
            c = tds(tr)
            if len(c) < 3:
                continue
            n += 1
            alt = re.search(r'alt="([^"]+)" class="alc-team-img"', tr)
            text = tx(c[2])
            p = parse_event(text)
            sc = [tx(x) for x in c[3:5]] + ["", ""]
            tw["del_event_summary"].write([season, gid, slug, gdate, n, tx(c[0]), H.unescape(alt.group(1)) if alt else "", text] + [p[k] for k in EV_H] + sc[:2] + pm)
    # boxscore
    fb = PRE + "statistik_spieldetails_" + slug + "_boxscore.gz"
    if os.path.exists(os.path.join(RAW, fb)):
        b = rd(fb)
        pb = prov(fb)
        segs = re.split(r'<h6 class="team-meta__name">', b)[1:]
        for si, seg in enumerate(segs[:2]):
            team = tx(seg[:seg.find("</h6>")])
            side = "home" if si == 0 else "away"
            group = ""
            for tr in trs(seg):
                th = re.search(r'<th class="alc-highlight" colspan="\d+">(.*?)</th>', tr, re.S)
                if th:
                    group = tx(th.group(1))
                    continue
                c = tds(tr)
                if len(c) < 5 or "<th" in tr:
                    continue
                nm = re.search(r'alc-player-info__name">(.*?)</div>', tr, re.S)
                href = re.search(r'href="(/statistik/spielerdetails/[^"]+)"', tr)
                name_raw = tx(nm.group(1)) if nm else tx(c[2])
                star = "*" in name_raw
                cap = "(C)" in name_raw
                name = re.sub(r"\s*\(C\)|\s*\*", "", name_raw).strip()
                pid = re.search(r"-(\d+)/details", href.group(1)).group(1) if href else ""
                pidf = "profile link" if pid else ""
                if not pid:
                    im = re.search(r'csm_(\d+)_[0-9a-f]+\.', c[1])
                    if im:
                        pid, pidf = im.group(1), "photo file name csm_<id>_"
                vals = [tx(x) for x in c[3:]]
                if group == "Torhüter":
                    sk, gk = [""] * 14, (vals + [""] * 4)[:4]
                else:
                    sk, gk = (vals + [""] * 14)[:14], [""] * 4
                tw["del_player_games"].write([season, gid, slug, gdate, team, side, group, tx(c[0]), name, pid, pidf, href.group(1) if href else "", "yes" if star else "",
                                              "yes" if cap else ""] + sk + gk + pb)
    # play-by-play
    fp = PRE + "statistik_spieldetails_" + slug + "_playbyplay.gz"
    if os.path.exists(os.path.join(RAW, fp)):
        p_ = rd(fp)
        pp = prov(fp)
        for mt in re.finditer(r'id="tab-period-(\w+)"', p_):
            st = mt.start()
            e = p_.find("</table>", st)
            n = 0
            for tr in trs(p_[st:e]):
                c = tds(tr)
                if len(c) < 4 or "<th" in tr:
                    continue
                n += 1
                alt = re.search(r'alt="([^"]+)" class="alc-team-img"', tr)
                text = tx(c[1])
                pe = parse_event(text)
                tw["del_events"].write([season, gid, slug, gdate, mt.group(1), n, tx(c[0]), H.unescape(alt.group(1)) if alt else "", text] + [pe[k] for k in EV_H] +
                                       [tx(c[2]), tx(c[3])] + pp)
        j = p_.find('table-card-header__title">Vergleich')
        if j >= 0:
            e = p_.find("</table>", j)
            names = re.findall(r'<img alt="([^"]*)"', p_[j:j + 1200])
            hn, an = (names + ["", ""])[:2]
            for tr in trs(p_[j:e]):
                c = tds(tr)
                if len(c) == 3 and "<th" not in tr:
                    tw["del_team_comparison"].write([season, gid, slug, gdate, tx(c[0]), tx(c[1]), tx(c[2]), H.unescape(hn), H.unescape(an)] + pp)

for w in tw.values():
    w.close()
print("game tables:", {n: w.rows for n, w in tw.items()}, "games after cutoff skipped:", late)

# ---------------------------------------------------------------- season pages
logo_team = {}


def collect_logos(html):
    for src, alt in re.findall(r'<img[^>]*?src="(/fileadmin/images/teams/\d+/team_\d+\.svg)"[^>]*?alt="([^"]+)"', html):
        logo_team[src.rsplit("/", 1)[1]] = H.unescape(alt)
    for alt, src in re.findall(r'<img alt="([^"]+)"[^>]*?src="(/fileadmin/images/teams/\d+/team_\d+\.svg)"', html):
        logo_team[src.rsplit("/", 1)[1]] = H.unescape(alt)


def season_of(fn):
    m = re.search(r"saison-(\d{4})-(\d{2})_(\w+?)_", fn)
    if m:
        return f"{m.group(1)}-{m.group(2)}", m.group(3)
    m = re.search(r"saison_(\d{4})-(\d{4})_(\w+?)_", fn)
    return (f"{m.group(1)}-{m.group(2)[2:]}", m.group(3)) if m else ("", "")


files = sorted(os.path.basename(f) for f in glob.glob(os.path.join(RAW, PRE + "statistik_saison-*")) + glob.glob(os.path.join(RAW, PRE + "spiele.gz")) +
               glob.glob(os.path.join(RAW, PRE + "statistik_archiv*")))
for fn in files:
    collect_logos(rd(fn))

SCH = ["season", "phase", "source_page", "game_date", "kickoff", "spieltag", "home_team", "away_team", "result_text", "home_goals", "away_goals", "period_scores_text", "game_id", "game_slug"] + PROV
ST = ["season", "phase", "source_page", "rank"]
w_sch = TableWriter(DATA, "del_schedule", SCH)
seen = set()
sch_late = 0
for fn in files:
    if "spielplan" not in fn and fn != PRE + "spiele.gz":
        continue
    t = rd(fn)
    se, ph = season_of(fn)
    if fn == PRE + "spiele.gz":
        se, ph = "2026-27", "hauptrunde"
    pv = prov(fn)
    for tr in trs(t):
        c = tds(tr)
        if len(c) < 8 or "team-schedule__date" not in tr:
            continue
        dm = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", tx(c[0]))
        if not dm:
            continue
        iso = f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}"
        if iso > CUTOFF:
            sch_late += 1
            continue
        res = tx(c[6])
        sm = re.match(r"(\d+) : (\d+)", res)
        pm_ = re.search(r"\(([^)]*)\)", res)
        href = re.search(r'href="/statistik/spieldetails/([^"]+)"', c[6])
        slug = href.group(1) if href else ""
        key = (iso, tx(c[1]), tx(c[3]), tx(c[4]))
        if key in seen:
            continue
        seen.add(key)
        w_sch.write([se, ph, fn[len(PRE):-3], iso, tx(c[1]), tx(c[2]), tx(c[3]), tx(c[4]), re.sub(r"\s*\|.*", "", res), sm.group(1) if sm else "", sm.group(2) if sm else "",
                     pm_.group(1) if pm_ else "", slug.rsplit("_", 1)[-1] if slug else "", slug] + pv)
w_sch.close()
print("del_schedule", w_sch.rows, "future fixtures dropped:", sch_late)


def generic(fn, name_w, extra_first, skip_cols=()):
    pass


# standings (tabelle + archive)
w_st = None
hdrs_st = None
rows_st = []
for fn in files:
    if not (fn.endswith("_tabelle.gz") or fn.endswith("statistik_archiv.gz")):
        continue
    t = rd(fn)
    pv = prov(fn)
    if fn.endswith("statistik_archiv.gz"):
        ti = re.search(r"<title>(.*?)</title>", t, re.S)
        lab = tx(ti.group(1)) if ti else ""
        sm = re.search(r"Saison (\d{4})/(\d{4}) - (\w+)", lab)
        se, ph = (f"{sm.group(1)}-{sm.group(2)[2:]}", sm.group(3).lower()) if sm else ("", "")
    else:
        se, ph = season_of(fn)
        lab = ""
    tb = re.search(r"<table.*?</table>", t, re.S).group(0)
    R = trs(tb)
    hh = [tx(x) for x in tds(R[0])]
    for tr in R[1:]:
        c = tds(tr)
        if len(c) < len(hh):
            continue
        full = re.search(r'title="([^"]+)"|alt="([^"]+)"', c[1])
        rows_st.append((se, ph, fn[len(PRE):-3], hh, [tx(x) for x in c], (H.unescape(full.group(1) or full.group(2)) if full else ""), pv))
ALLH = ["rank", "team", "team_full_name_if_given", "gp", "w", "otw", "sow", "uo", "otl", "sol", "l", "p", "p_gp", "p_pct", "gf", "ga", "gdiff", "td", "xgf", "xga"]
norm = {"#": "rank", "Team": "team", "GP": "gp", "W": "w", "OTW": "otw", "SOW": "sow", "UO": "uo", "OTL": "otl", "SOL": "sol", "L": "l", "P": "p", "P/GP": "p_gp", "P%": "p_pct",
        "GF": "gf", "GA": "ga", "GDIFF": "gdiff", "TD": "td", "xGF": "xgf", "xGA": "xga"}
w_st = TableWriter(DATA, "del_standings", ["season", "phase", "source_page"] + ALLH + PROV)
for se, ph, sp, hh, c, full, pv in rows_st:
    d = {norm.get(h, h): v for h, v in zip(hh, c)}
    d["team_full_name_if_given"] = full
    w_st.write([se, ph, sp] + [d.get(k, "") for k in ALLH] + pv)
w_st.close()
print("del_standings", w_st.rows)


def simple_table(fn_suffix, name, header_map, extra_h=()):
    out = None
    for fn in files:
        if not fn.endswith(fn_suffix):
            continue
        t = rd(fn)
        pv = prov(fn)
        se, ph = season_of(fn)
        tb = re.search(r"<table.*?</table>", t, re.S).group(0)
        R = trs(tb)
        hh = [tx(x) for x in tds(R[0])]
        if out is None:
            out = TableWriter(DATA, name, ["season", "phase", "source_page"] + [header_map[i] if i in header_map else f"col{i}" for i in range(len(hh))] + list(extra_h) + PROV)
        for tr in R[1:]:
            c = tds(tr)
            if len(c) < len(hh):
                continue
            yield out, se, ph, fn[len(PRE):-3], hh, c, tr, pv
    if out:
        out.close()
        print(name, out.rows)


# attendance
w = None
for out, se, ph, sp, hh, c, tr, pv in simple_table("_zuschauer.gz", "del_attendance", {0: "rank", 1: "team", 2: "home_games", 3: "attendance_total_text", 4: "attendance_avg_text"}):
    out.write([se, ph, sp] + [tx(x) for x in c] + pv)
# team shots
H_TS = {0: "rank", 1: "team", 2: "s_plus", 3: "sog_plus", 4: "sog_pct_plus", 5: "sv_pct_plus", 6: "s_minus", 7: "sog_minus", 8: "sog_pct_minus", 9: "sv_pct_minus", 10: "s_diff", 11: "sog_diff"}
for out, se, ph, sp, hh, c, tr, pv in simple_table("_teamstats_schuesse.gz", "del_team_shots", H_TS):
    out.write([se, ph, sp] + [tx(x) for x in c] + pv)
# player season
H_PS = {0: "rank", 1: "team_logo_file_as_team", 2: "jersey_no", 3: "player", 4: "nat", 5: "pos", 6: "gp", 7: "g", 8: "a", 9: "p", 10: "pim", 11: "plus", 12: "minus", 13: "plus_minus", 14: "fow_of_fo_text", 15: "fow_pct_text"}
for out, se, ph, sp, hh, c, tr, pv in simple_table("_playerstats_basis.gz", "del_player_season", H_PS, ("player_id", "player_url_path", "team_name_from_logo")):
    logo = re.search(r'/(team_\d+\.svg)', c[1])
    href = re.search(r'href="(/statistik/spielerdetails/[^"]+)"', tr)
    out.write([se, ph, sp] + [tx(x) for x in c] + [re.search(r"-(\d+)/details", href.group(1)).group(1) if href else "", href.group(1) if href else "",
                                                    logo_team.get(logo.group(1), "") if logo else ""] + pv)
H_GS = {0: "rank", 1: "team_logo_file_as_team", 2: "jersey_no", 3: "player", 4: "nat", 5: "pos", 6: "gp", 7: "min", 8: "s_wins", 9: "n_losses", 10: "so", 11: "gt", 12: "gts", 13: "sv", 14: "sv_pct"}
for out, se, ph, sp, hh, c, tr, pv in simple_table("_goaliestats_basis.gz", "del_goalie_season", H_GS, ("player_id", "player_url_path", "team_name_from_logo", "header_labels_as_printed")):
    logo = re.search(r'/(team_\d+\.svg)', c[1])
    href = re.search(r'href="(/statistik/spielerdetails/[^"]+)"', tr)
    out.write([se, ph, sp] + [tx(x) for x in c] + [re.search(r"-(\d+)/details", href.group(1)).group(1) if href else "", href.group(1) if href else "",
                                                   logo_team.get(logo.group(1), "") if logo else "", "|".join(hh)] + pv)

# leaders
w_l = TableWriter(DATA, "del_leaders", ["season", "phase", "source_page", "box_no", "category", "rank", "player", "player_id", "jersey_no", "position", "team", "value_text"] + PROV)
for fn in files:
    if not fn.endswith("_top-spieler.gz"):
        continue
    t = rd(fn)
    pv = prov(fn)
    se, ph = season_of(fn)
    for bi, tb in enumerate(re.findall(r"<table.*?</table>", t, re.S), 1):
        cat = tx(re.search(r'<th class="alc-points">(.*?)</th>', tb, re.S).group(1))
        for rk, tr in enumerate(re.findall(r"<tr\s+data-image.*?</tr>", tb, re.S), 1):
            a = dict(re.findall(r'data-(\w+)="([^"]*)"', tr[:tr.find(">")]))
            href = re.search(r"-(\d+)/details", tr)
            val = tx(re.findall(r'<td class="alc-highlight">(.*?)</td>', tr, re.S)[-1])
            w_l.write([se, ph, fn[len(PRE):-3], bi, cat, rk, (a.get("firstname", "") + " " + a.get("lastname", "")).strip(), href.group(1) if href else "", a.get("jersey", ""),
                       a.get("position", ""), H.unescape(a.get("teamname", "")), val] + pv)
w_l.close()
print("del_leaders", w_l.rows)
