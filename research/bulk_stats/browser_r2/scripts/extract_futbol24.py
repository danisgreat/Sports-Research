"""Offline: futbol24 match pages (www.futbol24.com, server-rendered by the browser crawl; source_type=original) in raw/futbol24/match/**.html.gz
-> data/ tables. Each page embeds its data as the Nuxt payload (<script id="__NUXT_DATA__" type="application/json">, devalue-encoded JSON); this
script decodes that JSON with its own resolver (no page script is run) and reads only data.matchDetails.details. The site's betting-tips store in
the same payload is never read.
  f24_matches     one row per match (league, season, date, status, teams, FT score1 / HT score2 as shown, venue, weather, officials, coaches, formations)
  f24_events      match actions (goals, cards, substitutions, VAR, ... with minute + added-time correction, player, related player, side, running score)
  f24_lineups     starters and bench per side (jersey, position, field slot, nationality, substitution links with minute)
  f24_match_stats team statistics as published (code, name, home, away; includes the site's 'Expected Goals (xG)' as given)
  f24_sidelined   injured / suspended players listed on the match page
Extra fields (12 Dec 2026): f24_matches gets columns appended after the provenance columns (M_EXTRA); new tables f24_commentary, f24_dominance (from the match
pages), f24_league_tables, f24_league_table_zones, f24_league_table_form (standings tables of the league `table.html.gz` pages) and f24_results_listing (the
results lists of league `results` pages and team `results` pages). The site's betting-tips store and the `under_over` flags are never read.
Matches dated after 2026-12-09 are dropped.
Run: python3 -I scripts/extract_futbol24.py"""
import gzip, json, os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, banned, s, CUTOFF

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw", "futbol24", "match"), os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
PAY = re.compile(r'<script type="application/json" data-nuxt-data="nuxt-app"[^>]*>(.*?)</script>', re.S)
WRAP = ("ShallowReactive", "Reactive", "Ref", "ShallowRef", "EmptyRef", "EmptyShallowRef", "NuxtError")


def devalue(arr):
    memo = {}

    def h(i):
        if i in memo:
            return memo[i]
        v = arr[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in WRAP:
                r = h(v[1]) if len(v) > 1 and isinstance(v[1], int) else None
                memo[i] = r
                return r
            if v and isinstance(v[0], str) and v[0] in ("Set", "Map"):
                r = [h(x) for x in v[1:] if isinstance(x, int)]
                memo[i] = r
                return r
            if v and isinstance(v[0], str) and v[0] == "Date":
                return v[1]
            out = []
            memo[i] = out
            out.extend(h(x) if isinstance(x, int) else x for x in v)
            return out
        if isinstance(v, dict):
            out = {}
            memo[i] = out
            for k, x in v.items():
                out[k] = h(x) if isinstance(x, int) else x
            return out
        return v

    return h


def g(o, *ks):
    for k in ks:
        if not isinstance(o, dict):
            return ""
        o = o.get(k)
    return "" if o is None else o


PROV = ["source_type", "source_url", "retrieved_at"]
MH = ["match_id", "match_slug", "category", "league", "league_short", "season", "subleague", "date", "status", "status_is_ended", "team1", "team1_slug",
      "team1_country", "team2", "team2_slug", "team2_country", "score1", "score2", "two_legs", "penalty", "penalty_shootout", "home_formation",
      "away_formation", "home_coach", "away_coach", "referee", "assistant_1", "assistant_2", "fourth_official", "var_officials", "venue_name",
      "venue_city", "venue_country", "venue_capacity", "venue_surface", "weather_type", "weather_description", "weather_temperature", "weather_wind_speed",
      "weather_wind_direction", "weather_humidity", "weather_clouds", "weather_pressure", "n_actions", "n_stats"] + PROV
EH = ["match_id", "seq", "kind", "status", "minute", "minute_correction", "type_id", "type", "type_is_score", "side", "player", "player_type",
      "related_player", "related_player_type", "score", "time_added"] + PROV
LH = ["match_id", "side", "role", "person", "jersey", "position", "field", "nationality", "position_name", "sub_player", "sub_minute",
      "sub_minute_correction", "sub_order"] + PROV
SH = ["match_id", "code", "name", "home", "away"] + PROV
DH = ["match_id", "side", "person", "nationality", "category", "reason", "start_date", "end_date", "games_missed", "completed"] + PROV
M_EXTRA = ["league_id", "league_sub_id", "category_id", "status_id", "match_info", "host_guest", "two_legs_aggregated", "two_legs_first", "two_legs_team1_score",
           "two_legs_team2_score", "home_coach_nationality", "away_coach_nationality", "referees_json", "venue_address", "venue_country_code",
           "weather_feels_like", "weather_description_id", "team1_red_cards_json", "team2_red_cards_json", "n_comments", "n_dominance_points"]
CH = ["match_id", "comment_order", "minute", "minute_correction", "type", "is_important", "text"] + PROV
DOMH = ["match_id", "minute", "home", "away"] + PROV
wc = TableWriter(DATA, "f24_commentary", CH)
wdom = TableWriter(DATA, "f24_dominance", DOMH)
assert not [c for c in M_EXTRA + CH + DOMH if banned(c)]
wm, we, wl, ws, wd = (TableWriter(DATA, "f24_matches", MH + M_EXTRA), TableWriter(DATA, "f24_events", EH), TableWriter(DATA, "f24_lineups", LH),
                      TableWriter(DATA, "f24_match_stats", SH), TableWriter(DATA, "f24_sidelined", DH))
XBAN = re.compile(r"\bodds\b|\bbetting\b|\bwager|bookmaker|tipster|\bprediction", re.I)
x_cnt = collections.Counter()
x_match_score = {}
seen, nopay, nodetail = set(), [], []
per = collections.Counter()
goal_mis, goal_chk = [], 0
stat_codes = collections.Counter()
for p in sorted(glob.glob(os.path.join(RAW, "**", "*.html.gz"), recursive=True)):
    rp = os.path.relpath(p, ROOT)
    url, ts = REC.get(rp, ("", ""))
    pv = ["original", url, ts]
    with gzip.open(p, "rt", encoding="utf-8", errors="replace") as f:
        t = f.read()
    m = PAY.search(t)
    if not m:
        nopay.append(rp); continue
    arr = json.loads(m.group(1))
    root = devalue(arr)(0)
    d = g(root, "data", "matchDetails", "details")
    if not isinstance(d, dict) or not d.get("match"):
        nodetail.append(rp); continue
    mt = d["match"]
    if (mt.get("date") or "")[:10] > CUTOFF:
        continue
    mid = d.get("id")
    if mid in seen:
        continue
    seen.add(mid)
    lg = d.get("league") or {}
    season = (lg.get("slug") or "").rstrip("/").split("/")[-1]
    refs = d.get("referees") or []
    rname = lambda code: "; ".join(g(r, "person", "name") for r in refs if g(r, "type", "code") == code)
    var = "; ".join(f"{g(r, 'type', 'name')}: {g(r, 'person', 'name')}" for r in refs if g(r, "type", "code") not in ("REFEREE", "REFEREE_TWO", "REFEREE_THREE", "REFEREE_FOUR"))
    co = d.get("coaches") or {}
    lu = d.get("lineups") or {}
    ve, we_ = d.get("venue") or {}, d.get("weather") or {}
    t1, t2 = mt.get("team1") or {}, mt.get("team2") or {}
    wm.write([mid, mt.get("slug"), g(d, "category", "name"), lg.get("name", ""), lg.get("name_short", ""), season, s(g(d, "subleague", "name")),
              mt.get("date"), g(d, "status", "name"), s(g(d, "status", "is_ended")), t1.get("name", ""), t1.get("slug", ""), g(t1, "country", "name"),
              t2.get("name", ""), t2.get("slug", ""), g(t2, "country", "name"), s(mt.get("score1")), s(mt.get("score2")), s(mt.get("two_legs")),
              s(mt.get("penalty")), json.dumps(d.get("penalty_shootout"), ensure_ascii=False) if d.get("penalty_shootout") else "",
              g(lu, "home", "formation"), g(lu, "away", "formation"), "; ".join(g(c, "person", "name") for c in co.get("home") or []),
              "; ".join(g(c, "person", "name") for c in co.get("away") or []), rname("REFEREE"), rname("REFEREE_TWO"), rname("REFEREE_THREE"),
              rname("REFEREE_FOUR"), var, s(ve.get("name")), s(ve.get("city_name")), s(ve.get("country_name")), s(ve.get("capacity")), s(ve.get("surface")),
              s(we_.get("type")), s(we_.get("description")), s(we_.get("temperature")), s(we_.get("wind_speed")), s(we_.get("wind_direction")),
              s(we_.get("humidity")), s(we_.get("clouds")), s(we_.get("pressure")), len(d.get("actions") or []), len(d.get("stats") or [])] + pv +
             [s(x) for x in (mt.get("league_id"), mt.get("league_sub_id"), mt.get("category_id"), mt.get("status_id"), mt.get("info"), mt.get("host_guest"),
                             g(mt, "two_legs", "aggregated"), g(mt, "two_legs", "first"), g(mt, "two_legs", "team1_score"), g(mt, "two_legs", "team2_score"),
                             "; ".join(f"{g(c, 'person', 'name')} ({s(c.get('nationality'))})" for c in co.get("home") or []),
                             "; ".join(f"{g(c, 'person', 'name')} ({s(c.get('nationality'))})" for c in co.get("away") or []),
                             json.dumps([{"type": g(r_, "type", "name"), "name": g(r_, "person", "name"), "nationality": r_.get("nationality")} for r_ in refs],
                                        ensure_ascii=False) if refs else "",
                             ve.get("address"), ve.get("country_code"), we_.get("feels_like"), we_.get("description_id"),
                             json.dumps(t1.get("red_card"), ensure_ascii=False) if t1.get("red_card") else "",
                             json.dumps(t2.get("red_card"), ensure_ascii=False) if t2.get("red_card") else "",
                             len(d.get("comments") or []), len(d.get("dominance") or []))])
    per[(g(d, "category", "name"), lg.get("name", ""), season)] += 1
    goals = collections.Counter()
    for i, a in enumerate(d.get("actions") or [], 1):
        we.write([mid, i, a.get("kind"), g(a, "status", "name"), s(g(a, "minute", "value")), s(g(a, "minute", "correction")), s(g(a, "type", "id")),
                  g(a, "type", "name"), s(g(a, "type", "score")), s(a.get("host_guest")), g(a, "player", "name"), s(g(a, "player", "type")),
                  g(a, "related", "name") if isinstance(a.get("related"), dict) else s(a.get("related")),
                  s(g(a, "related", "type")) if isinstance(a.get("related"), dict) else "", s(a.get("score")), s(a.get("time_added"))] + pv)
        if a.get("kind") == "action" and g(a, "type", "score") is True and "shootout" not in str(g(a, "status", "name")).lower():
            goals[a.get("host_guest")] += 1
    for side in ("home", "away"):
        x = lu.get(side) or {}
        for role, key, subkey in (("starter", "lineups", "in"), ("bench", "bench", "out")):
            for pl in x.get(key) or []:
                subs = pl.get(subkey) or [None]
                for sb in subs:
                    sb = sb or {}
                    wl.write([mid, side, role, g(pl, "person", "name"), s(pl.get("jersey")), s(pl.get("position")), s(pl.get("field")), s(pl.get("nationality")),
                              s(pl.get("position_name")), g(sb, "person", "name"), s(g(sb, "minute", "value")), s(g(sb, "minute", "correction")),
                              s(sb.get("order"))] + pv)
        for sd in (d.get("sidelined") or {}).get(side) or []:
            wd.write([mid, side, g(sd, "person", "name"), s(sd.get("nationality")), s(sd.get("category")), s(sd.get("reason")), s(sd.get("start_date")),
                      s(sd.get("end_date")), s(sd.get("games_missed")), s(sd.get("completed"))] + pv)
    for c in d.get("comments") or []:
        txt_ = c.get("text") or ""
        if XBAN.search(txt_):
            x_cnt["commentary_rows_skipped_banned_word"] += 1
            continue
        wc.write([mid, s(c.get("order")), s(g(c, "minute", "value")), s(g(c, "minute", "correction")), s(c.get("type")), s(c.get("is_important")), txt_] + pv)
        x_cnt["commentary_rows"] += 1
    for dm in d.get("dominance") or []:
        wdom.write([mid, s(dm.get("minute")), s(dm.get("home")), s(dm.get("away"))] + pv)
        x_cnt["dominance_rows"] += 1
    x_match_score[mid] = (mt.get("score1"), mt.get("score2"), mt.get("date"))
    for st in d.get("stats") or []:
        if banned(st.get("code") or "") or banned(st.get("name") or ""):
            continue
        ws.write([mid, st.get("code"), st.get("name"), s(st.get("home")), s(st.get("away"))] + pv)
        stat_codes[st.get("code")] += 1
    sc = re.match(r"(\d+)-(\d+)", str(mt.get("score1") or ""))
    if sc and g(d, "status", "is_ended") is True and d.get("actions"):
        goal_chk += 1
        if (goals["host"], goals["guest"]) != (int(sc.group(1)), int(sc.group(2))):
            goal_mis.append((mid, mt.get("slug"), dict(goals), mt.get("score1")))
for w in (wm, we, wl, ws, wd, wc, wdom):
    w.close()
print("pages without payload:", len(nopay), nopay[:3])
print("pages without match details:", len(nodetail), nodetail[:3])
print("CHECK matches per category / league / season:")
for k, v in sorted(per.items()):
    print("   ", k, v)
print(f"CHECK scoring actions vs score1: {goal_chk} ended matches with actions, {len(goal_mis)} differ", goal_mis[:5])
print("CHECK stat codes (matches carrying each):", dict(stat_codes.most_common()))

# ======================================================================================================================================
# Extra tables from the league / team pages (12 Dec 2026). Same payload decoder; the site's betting-tips store and the `under_over` flags are never read.
#   f24_league_tables       standings rows of league `table.html.gz` pages (rank = list order): played, points, won, drawn, lost, goals for / against, goal difference
#   f24_league_table_zones  the page's position markers (qualification / relegation zones) with the 0-based row positions the page lists
#   f24_league_table_form   the last matches shown in each standings row (id, date, teams, FT score string, w/d/l flag)
#   f24_results_listing     results lists of league `results.html.gz` pages and team `results.html.gz` pages (id, date, slug, teams, score strings, status flag)
# ======================================================================================================================================
LROOT = os.path.join(ROOT, "raw", "futbol24")
XP = ["source_type", "source_file", "source_url", "retrieved_at"]


def xprov(p):
    rp = os.path.relpath(p, ROOT)
    url, ts = REC.get(rp, ("", ""))
    return ["original", rp, url, ts]


def load_payload(p):
    with gzip.open(p, "rt", encoding="utf-8", errors="replace") as f:
        t_ = f.read()
    m_ = PAY.search(t_)
    if not m_:
        return None
    return devalue(json.loads(m_.group(1)))(0)


wlt = TableWriter(DATA, "f24_league_tables", ["league_slug", "season", "table_group", "table_info", "table_line", "rank", "team", "team_slug", "played", "points",
                                              "won", "drawn", "lost", "goals_for", "goals_against", "goal_difference"] + XP)
wlz = TableWriter(DATA, "f24_league_table_zones", ["league_slug", "season", "table_group", "zone_name", "zone_description", "zone_color", "zone_positions_0based"] + XP)
wlf = TableWriter(DATA, "f24_league_table_form", ["league_slug", "season", "table_group", "rank", "team", "form_order", "match_id", "date", "slug", "team1", "team2",
                                                   "score1", "score2", "score_status", "pair_slug"] + XP)
wrl = TableWriter(DATA, "f24_results_listing", ["page_kind", "page_slug", "match_id", "date", "slug", "league_slug", "team1", "team2", "score1", "score2", "team1_score",
                                                 "team2_score", "score_status", "pair_slug"] + XP)
tbl_checked = tbl_bad_gd = tbl_bad_wdl = tbl_bad_pts = tbl_order_bad = n_tbl_rows = n_tbl_pages = 0
both_checked = both_equal = 0
form_rows = form_in_matches = form_score_equal = 0
n_list = list_in_matches = list_score_equal = list_checked = 0
list_ids = set()
for p in sorted(glob.glob(os.path.join(LROOT, "national", "*", "*", "*", "table.html.gz")) + glob.glob(os.path.join(LROOT, "international", "*", "*", "*", "table.html.gz"))):
    root = load_payload(p)
    if not root:
        continue
    dd = g(root, "data")
    key = next((k for k in dd if k.startswith("leagueTableData")), None)
    if not key or not (dd[key].get("table") or []):
        continue
    meta = dd[key].get("leagueMeta") or {}
    slug, season = meta.get("slug", ""), meta.get("season") or (meta.get("slug", "").rstrip("/").split("/")[-1])
    pv = xprov(p)
    n_tbl_pages += 1
    for grp in dd[key]["table"]:
        rows_ = grp.get("table") or []
        for i, r_ in enumerate(rows_, 1):
            tm = r_.get("team") or {}
            wlt.write([slug, season, s(grp.get("name")), s(grp.get("info")), s(grp.get("line")), i, tm.get("name", ""), tm.get("slug", ""), s(r_.get("gp")), s(r_.get("pts")),
                       s(r_.get("w")), s(r_.get("d")), s(r_.get("l")), s(r_.get("gf")), s(r_.get("ga")), s(r_.get("gd"))] + pv)
            n_tbl_rows += 1
            tbl_checked += 1
            if r_.get("gd") != (r_.get("gf") or 0) - (r_.get("ga") or 0):
                tbl_bad_gd += 1
            if (r_.get("w") or 0) + (r_.get("d") or 0) + (r_.get("l") or 0) != r_.get("gp"):
                tbl_bad_wdl += 1
            if (r_.get("w") or 0) * 3 + (r_.get("d") or 0) != r_.get("pts"):
                tbl_bad_pts += 1
            if i > 1 and (rows_[i - 2].get("pts") or 0) < (r_.get("pts") or 0):
                tbl_order_bad += 1
            for j, fm in enumerate(r_.get("form") or [], 1):
                form_rows += 1
                wlf.write([slug, season, s(grp.get("name")), i, tm.get("name", ""), j, s(fm.get("id")), fm.get("date", ""), fm.get("slug", ""), g(fm, "team1", "name"),
                           g(fm, "team2", "name"), s(fm.get("score1")), s(fm.get("score2")), s(fm.get("score_status")), s(fm.get("pair_slug"))] + pv)
                if fm.get("id") in x_match_score:
                    form_in_matches += 1
                    if str(x_match_score[fm.get("id")][0]).split(" ")[0] == str(fm.get("score1")).split(" ")[0]:
                        form_score_equal += 1
        for z in grp.get("position") or []:
            wlz.write([slug, season, s(grp.get("name")), z.get("name", ""), z.get("description", ""), z.get("color", ""), json.dumps(z.get("positions"))] + pv)
    # the same standings also sit in the league main page (<season>.html.gz): compare when both are saved
    mp_ = os.path.join(os.path.dirname(p) + ".html.gz")
    if os.path.exists(mp_):
        r2 = load_payload(mp_)
        d2 = g(r2, "data") if r2 else {}
        k2 = next((k for k in d2 if k.startswith("leagueTableData")), None) if d2 else None
        if k2 and d2[k2].get("table"):
            both_checked += 1
            a = [[(x.get("team") or {}).get("slug"), x.get("gp"), x.get("pts"), x.get("gf"), x.get("ga")] for x in dd[key]["table"][0].get("table") or []]
            b = [[(x.get("team") or {}).get("slug"), x.get("gp"), x.get("pts"), x.get("gf"), x.get("ga")] for x in d2[k2]["table"][0].get("table") or []]
            both_equal += int(a == b)
for kind, pat in (("league_results", os.path.join(LROOT, "*", "*", "*", "*", "results.html.gz")), ("team_results", os.path.join(LROOT, "team", "*", "*", "results.html.gz"))):
    for p in sorted(glob.glob(pat)):
        root = load_payload(p)
        if not root:
            continue
        dd = g(root, "data")
        pv = xprov(p)
        items, pslug = [], ""
        for k, v in dd.items():
            if k.startswith("leagueStats-") and isinstance(v, dict) and isinstance(v.get("results"), dict):
                pslug = g(v, "leagueMeta", "slug")
                for day, lst in v["results"].items():
                    items += lst or []
            elif k.startswith("teamStats_teamResultsView") and isinstance(v, dict):
                pslug = g(v, "teamMetaData", "slug")
                items += v.get("results") or []
        for m_ in items:
            if m_.get("date", "")[:10] > CUTOFF:
                x_cnt["results_listing_rows_dropped_after_cutoff"] += 1
                continue
            wrl.write([kind, pslug, s(m_.get("id")), m_.get("date", ""), m_.get("slug", ""), g(m_, "league", "slug"), g(m_, "team1", "name"), g(m_, "team2", "name"),
                       s(m_.get("score1")), s(m_.get("score2")), s(m_.get("team1Score")), s(m_.get("team2Score")), s(m_.get("score_status")), s(m_.get("pair_slug"))] + pv)
            n_list += 1
            list_ids.add(m_.get("id"))
            if m_.get("id") in x_match_score:
                list_checked += 1
                list_score_equal += int(str(x_match_score[m_.get("id")][0]).split(" ")[0] == str(m_.get("score1")).split(" ")[0])
for w in (wlt, wlz, wlf, wrl):
    w.close()
print(f"CHECK extra: commentary rows {x_cnt['commentary_rows']} (skipped for banned words {x_cnt['commentary_rows_skipped_banned_word']}), dominance rows {x_cnt['dominance_rows']}")
print(f"CHECK extra: standings pages {n_tbl_pages}, rows {n_tbl_rows}; goal difference != goals for - against: {tbl_bad_gd}; won+drawn+lost != played: {tbl_bad_wdl}; "
      f"points != 3*won+drawn: {tbl_bad_pts} (as recorded); rows with more points than the row above: {tbl_order_bad}")
print(f"CHECK extra: league table page vs main league page standings equal (team, played, points, GF, GA): {both_equal} of {both_checked}")
print(f"CHECK extra: standings form rows {form_rows}; found in f24_matches {form_in_matches}, first score token (the regulation/AET score before any ' p.x-y' / ' AET' label) equal {form_score_equal}")
print(f"CHECK extra: results listing rows {n_list} ({len(list_ids)} distinct match ids); found in f24_matches {list_checked}, first score token equal {list_score_equal}")
