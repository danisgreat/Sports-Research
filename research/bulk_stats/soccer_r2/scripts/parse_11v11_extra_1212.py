"""Offline: www.11v11.com saved match pages (raw/11v11/matches, untrusted HTML, only regex-parsed) -> NEW tables (12 Dec 2026). The existing m11_* tables
(scripts/parse_11v11.py) cover only Premier League, Championship and Champions League pages and stay untouched. Same page parsing, same columns, new tables:
  m11x_matches / m11x_lineups / m11x_subs / m11x_goals / m11x_cards   the pages parse_11v11.py leaves raw-only: UEFA Europa League, FIFA World Cup, UEFA Euro,
                                                                       Copa America (competition_code UEFA-EL, WORLD-WC, UEFA-EURO, CONMEBOL-CA)
 m11_own_goal_rows_old_competitions  goal rows of PL / Championship / CL pages that parse_11v11.py skips (its row pattern is <tr> only; own goals are <tr class="own-goal">):
                                                                       same columns as m11_goals + row_class. Add them to m11_goals when counting goals.
  m11_captains                                                        every lineup player a page marks "(captain)", for ALL saved pages (also PL / CH / CL)
  m11_fifa_world_ranking                                              the sentence "FIFA world ranking: <team> <n>, <team> <n>" where a page states it (text as written + the two numbers)
Not tabled: the free-text match notes / trivia paragraphs (editorial text). Values as written; nothing derived; no team-name mapping. Rows dated after 2026-12-09 dropped.
Checks -> data/_11v11_extra_1212_checks.csv. Run: cd soccer_r2 && python3 -I scripts/parse_11v11_extra_1212.py"""
import csv, glob, gzip, html, os, re, sys, collections, time
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF
T0 = time.time()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DATA = os.path.join(ROOT, "data"); REC = load_receipts(ROOT)
B = "https://www.11v11.com"
COMP_OLD = {"premier-league": "ENG-PL", "league-championship": "ENG-CH", "uefa-champions-league": "UEFA-CL"}
COMP_NEW = {"uefa-europa-league": ("UEFA-EL", "UEFA Europa League"), "fifa-world-cup": ("WORLD-WC", "FIFA World Cup"),
            "uefa-european-championship": ("UEFA-EURO", "UEFA Euro"), "copa-america": ("CONMEBOL-CA", "Copa America")}
PROV = ["source_type", "provider", "licence", "source_file", "source_url", "retrieved_at"]


def clean(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def sect(t, cls):
    m = re.search(r'<div class="%s">(.*?)<!-- end \.%s' % (cls, cls), t, flags=re.S)
    return m.group(1) if m else ""


def halves(s):
    h = re.search(r'<div class="home">(.*?)(?=<div class="away">)', s, flags=re.S)
    a = re.search(r'<div class="away">(.*)', s, flags=re.S)
    return (h.group(1) if h else ""), (a.group(1) if a else "")


PL_RE = re.compile(r'<span class="position">(.*?)</span>\s*<a href="[^"]*">(.*?)</a>(.*?)(?=<span class="position">|</div>)', re.S)
PL_RE2 = re.compile(r'<a href="[^"]*">(.*?)</a>\s*<span class="position">(.*?)</span>(.*?)(?=<a href="/players|</div>)', re.S)


def players(s):
    """(position, name, captain_flag): the page writes span.position + a (either order) inside div.player; ' (captain)' follows the name."""
    out = []
    for blk in re.findall(r'<div class="player[^"]*"[^>]*>(.*?)</div>', s, flags=re.S):
        pm = re.search(r'<span class="position">(.*?)</span>', blk, flags=re.S); am = re.search(r'<a href="[^"]*">(.*?)</a>', blk, flags=re.S)
        if pm and am:
            out.append((clean(pm.group(1)), clean(am.group(1)), "(captain)" in blk))
    return out


GOAL_RE = re.compile(r"(<tr[^>]*>)\s*<td>(.*?)</td>\s*<td class=\"goal-qualifiers\">(.*?)</td>\s*<td class=\"time\">(.*?)</td>\s*<td class=\"type\">(.*?)</td>", re.S)
CARD_RE = re.compile(r"<tr[^>]*>\s*<td>(.*?)</td>\s*<td class=\"time\">(.*?)</td>\s*<td class=\"type\">(.*?)</td>", re.S)


def prov(rp):
    url, ts = REC.get(rp, ("", ""))
    return ["original", "www.11v11.com", "see site terms (robots allowed for all agents at download)", rp, url, ts]


tm_ = TableWriter(DATA, "m11x_matches", ["competition_code", "competition", "season", "source_game_id", "date", "kickoff_as_written", "home_team", "away_team", "home_score",
                                         "away_score", "home_manager", "away_manager", "referee", "venue", "attendance", "score_as_written", "competition_as_written"] + PROV)
tl_ = TableWriter(DATA, "m11x_lineups", ["competition_code", "season", "source_game_id", "date", "team", "side", "role", "order", "player", "position", "is_captain"] + PROV)
ts_ = TableWriter(DATA, "m11x_subs", ["competition_code", "season", "source_game_id", "date", "team", "side", "player_on", "player_off", "minute"] + PROV)
tg_ = TableWriter(DATA, "m11x_goals", ["competition_code", "season", "source_game_id", "date", "team", "side", "player", "qualifier", "minute", "type_title", "row_class"] + PROV)
tgo = TableWriter(DATA, "m11_own_goal_rows_old_competitions", ["competition_code", "season", "source_game_id", "date", "team", "side", "player", "qualifier", "minute", "type_title", "row_class"] + PROV)
tc_ = TableWriter(DATA, "m11x_cards", ["competition_code", "season", "source_game_id", "date", "team", "side", "player", "minute", "card"] + PROV)
tcap = TableWriter(DATA, "m11_captains", ["competition_slug", "season_year_in_path", "source_game_id", "date", "team", "side", "role", "order", "player", "position"] + PROV)
tfr = TableWriter(DATA, "m11_fifa_world_ranking", ["competition_slug", "season_year_in_path", "source_game_id", "date", "home_team", "away_team", "ranking_text_as_written",
                                                   "rank_first_team", "rank_second_team", "first_team_name_as_written", "second_team_name_as_written"] + PROV)
cnt = collections.Counter(); chk = []
sc_ok = sc_n = st11 = st_n = goals_n = goals_ok = 0
per = collections.Counter()
seen_ids = set()
for p in sorted(glob.glob(os.path.join(ROOT, "raw", "11v11", "matches", "*", "*.html.gz"))):
    rp = os.path.relpath(p, ROOT)
    comp_slug, y = os.path.basename(os.path.dirname(p)).rsplit("_", 1)
    new = comp_slug in COMP_NEW
    if not new and comp_slug not in COMP_OLD:
        cnt["page_competition_not_known_skipped"] += 1; continue
    fn = os.path.basename(p)[:-8]; mid = fn.rsplit("-", 1)[1]
    t = gzip.open(p).read().decode("utf-8", "replace")
    t = re.sub(r"[ \t]*\n[ \t\n]*", "\n", t)
    h1 = re.search(r"<h1>(.*?)</h1>", t, flags=re.S)
    hd = re.search(r'<div class="headers">(.*?)<!-- end \.headers', t, flags=re.S)
    if not h1 or not hd:
        cnt["page_without_title_or_header_skipped"] += 1; continue
    title = clean(h1.group(1)); dm = re.search(r"(\d{1,2} \w+ \d{4})$", title)
    date = datetime.strptime(dm.group(1), "%d %B %Y").date().isoformat() if dm else ""
    if date > CUTOFF:
        cnt["dropped_after_cutoff"] += 1; continue
    pv = prov(rp)
    basic = {clean(a): clean(b) for a, b in re.findall(r"<tr><td><b>(.*?)</b></td><td>(.*?)</td></tr>", t, flags=re.S)}
    hh, aa = halves(hd.group(1))

    def team(x):
        sc = re.search(r'<span class="score">(.*?)</span>', x, flags=re.S); nm = re.search(r'<a [^>]*>(.*?)</a>', x, flags=re.S) or re.search(r'</span>(.*?)</h2>', x, flags=re.S)
        mg = re.search(r"Manager:\s*<b>(.*?)</b>", x, flags=re.S)
        return (clean(nm.group(1)) if nm else ""), (clean(sc.group(1)) if sc else ""), (clean(mg.group(1)) if mg else "")
    ht, hs, hm = team(hh); at, as_, am = team(aa)
    if new:
        code, cname = COMP_NEW[comp_slug]
        season = y if comp_slug in ("fifa-world-cup", "uefa-european-championship", "copa-america") else f"{int(y) - 1}-{str(y)[2:]}"
        kick = re.search(r"Kick-off:\s*([^\n]*)", t)
        tm_.write([code, cname, season, mid, date, clean(kick.group(1)) if kick else "", ht, at, hs, as_, hm, am, basic.get("Referee", ""), basic.get("Venue", ""),
                   basic.get("Attendance", "").replace(",", ""), basic.get("Score", ""), basic.get("Competition", "")] + pv)
        per[(code, season)] += 1
        cnt["matches_new_competitions"] += 1
        hn, an = re.match(r"\d+", hs), re.match(r"\d+", as_)   # header scores can read '1 (3)' after a penalty shoot-out: leading integer only
        sw = basic.get("Score", "")
        mm_ = re.match(r"(\d+)-(\d+)(?:.*? to (.+))?$", sw)
        if hn and an and mm_:
            # the Score cell lists the winner's goals first ("2-0 to Uruguay"); a draw is "1-1" (with ' :: penalties ...' after a shoot-out)
            sc_n += 1
            a_, b_ = int(mm_.group(1)), int(mm_.group(2)); win = (mm_.group(3) or "").strip()
            exp = (a_, b_) if (not win or win == ht or (win != at and a_ == b_)) else (b_, a_)
            sc_ok += int(exp == (int(hn.group()), int(an.group())))
    n_start = {"home": 0, "away": 0}
    for lm in re.finditer(r'<div class="lineup">(.*?)<!-- end \.lineup[^>]*-->', t, flags=re.S):
        blk = lm.group(1); kind = "starter" if "Starting lineup" in blk else "bench"
        a, b = halves(blk)
        for side, part, tn in (("home", a, ht), ("away", b, at)):
            for i, (pos, nm, cap) in enumerate(players(part), 1):
                if new:
                    tl_.write([code, season, mid, date, tn, side, kind, i, nm, pos, "TRUE" if cap else "FALSE"] + pv)
                    cnt["lineup_rows_new"] += 1
                if kind == "starter":
                    n_start[side] += 1
                if cap:
                    tcap.write([comp_slug, y, mid, date, tn, side, kind, i, nm, pos] + pv)
                    cnt["captain_rows"] += 1
    if new:
        if "Starting lineup" in t:
            st_n += 1
            st11 += int(n_start["home"] == 11 and n_start["away"] == 11)
        ss = sect(t, "substitutions"); a, b = halves(ss)
        for side, part, tn in (("home", a, ht), ("away", b, at)):
            for m in re.finditer(r'<span class="substitute">(.*?)</span>\s*for\s*<span class="substituted">(.*?)</span>.*?<td class="time">(.*?)</td>', part, flags=re.S):
                ts_.write([code, season, mid, date, tn, side, clean(m.group(1)), clean(m.group(2)), clean(m.group(3))] + pv); cnt["sub_rows_new"] += 1
        gs = sect(t, "goals"); a, b = halves(gs); ng = {"home": 0, "away": 0}
        for side, part, tn in (("home", a, ht), ("away", b, at)):
            for m in GOAL_RE.finditer(part):
                tg_.write([code, season, mid, date, tn, side, clean(m.group(2)), clean(m.group(3)), clean(m.group(4)), ",".join(re.findall(r'title="([^"]*)"', m.group(5))),
                           re.sub(r'.*class="([^"]*)".*', r"\1", m.group(1)) if "class=" in m.group(1) else ""] + pv)
                ng[side] += 1; cnt["goal_rows_new"] += 1
        hn2, an2 = re.match(r"\d+", hs), re.match(r"\d+", as_)
        if hn2 and an2 and "(" not in hs and '<div class="goals">' in t:
            goals_n += 1
            goals_ok += int((ng["home"], ng["away"]) == (int(hn2.group()), int(an2.group())))
        cs = sect(t, "cards"); a, b = halves(cs)
        for side, part, tn in (("home", a, ht), ("away", b, at)):
            for m in CARD_RE.finditer(part):
                tc_.write([code, season, mid, date, tn, side, clean(m.group(1)), clean(m.group(2)), clean(m.group(3))] + pv); cnt["card_rows_new"] += 1
    if not new:
        code_o = COMP_OLD[comp_slug]; season_o = f"{int(y) - 1}-{str(y)[2:]}"
        gs = sect(t, "goals"); a, b = halves(gs)
        for side, part, tn in (("home", a, ht), ("away", b, at)):
            for m in GOAL_RE.finditer(part):
                if "class=" in m.group(1):
                    tgo.write([code_o, season_o, mid, date, tn, side, clean(m.group(2)), clean(m.group(3)), clean(m.group(4)), ",".join(re.findall(r'title="([^"]*)"', m.group(5))),
                               re.sub(r'.*class="([^"]*)".*', r"\1", m.group(1))] + pv)
                    cnt["own_goal_rows_old_competitions"] += 1
    fr = re.search(r"FIFA world ranking:\s*([^\n<]*)", t)
    if fr:
        txt = clean(fr.group(1)).rstrip(".")
        mm = re.match(r"(.+?)\s+(\d+),\s*(.+?)\s+(\d+)$", txt)
        tfr.write([comp_slug, y, mid, date, ht, at, "FIFA world ranking: " + txt, mm.group(2) if mm else "", mm.group(4) if mm else "", mm.group(1) if mm else "",
                   mm.group(3) if mm else ""] + pv)
        cnt["fifa_rank_rows"] += 1
        cnt["fifa_rank_rows_parsed"] += int(bool(mm))
    cnt["pages_read"] += 1
for w in (tm_, tl_, ts_, tg_, tgo, tc_, tcap, tfr):
    w.close()
chk += [("pages_read", cnt["pages_read"], f"dropped after cutoff {cnt['dropped_after_cutoff']}; skipped without title/header {cnt['page_without_title_or_header_skipped']}"),
        ("m11x_matches_rows", cnt["matches_new_competitions"], "; ".join(f"{k[0]} {k[1]}: {v}" for k, v in sorted(per.items()))),
        ("m11x_score_cell_equals_header_score", f"{sc_ok} of {sc_n}", "Score cell (winner first, 'a-b to X') vs the header scores; mismatches left as recorded"),
        ("m11x_matches_with_11_starters_each_side", f"{st11} of {st_n}", "pages that have a lineup section"),
        ("m11x_goal_rows_per_side_equal_header_score", f"{goals_ok} of {goals_n}", "pages that have a goals section and no shoot-out: goals listed per side vs the header score (own goals may be listed under the scorer's side); as recorded"),
        ("m11x_lineup_rows", cnt["lineup_rows_new"], ""), ("m11x_sub_rows", cnt["sub_rows_new"], ""), ("m11x_goal_rows", cnt["goal_rows_new"], ""), ("m11x_card_rows", cnt["card_rows_new"], ""),
        ("m11_own_goal_rows_old_competitions", cnt["own_goal_rows_old_competitions"], "PL / CH / CL rows missing from m11_goals (tr class=own-goal)"),
        ("m11_captain_rows", cnt["captain_rows"], "all competitions"), ("m11_fifa_world_ranking_rows", cnt["fifa_rank_rows"], f"numbers parsed from the sentence: {cnt['fifa_rank_rows_parsed']}")]
with open(os.path.join(DATA, "_11v11_extra_1212_checks.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["check", "value", "detail"]); w.writerows(chk)
for c in chk:
    print("CHECK", *c)
print(f"runtime {time.time() - T0:.0f} s")
