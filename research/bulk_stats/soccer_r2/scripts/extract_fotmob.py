"""Offline: FotMob match pages and league match-list pages (www.fotmob.com, source_type=original) in raw/fotmob_1210/
-> data/fotmob_matches, fotmob_team_stats, fotmob_player_stats, fotmob_lineups, fotmob_events, fotmob_shots
(+ data/_fotmob_checks.csv, _fotmob_coverage_by_league_season.csv, _fotmob_check_mismatches.csv, _fotmob_player_stat_columns.csv).

Raw files raw/fotmob_1210/www.fotmob.com_leagues_<id>_matches_<slug>_season_<s>.clean.gz (league list pages: details + fixtures.allMatches) and
www.fotmob.com_match_<id>.clean.gz (pageProps of /match/<id>: general, header, content{matchFacts, stats, playerStats, lineup, shotmap, weather}).
They are untrusted data: only json-parsed here, never executed. Reads disk only (no network). Run: python3 -I scripts/extract_fotmob.py

Values as recorded; no derived columns (side home/away is the position of the team in header.teams; league/season come from the list page that
names the match id). Odds / bookmaker / betting / fantasy / poll / prediction / market-value fields are not tabled: only whitelisted fields are read,
stat keys and titles are checked against the banned list, and every key name found in a page is checked and reported.
Tolerant of a download that is still growing: unreadable / truncated files are skipped and counted; the tables reflect the files present at run time.
Matches dated after 2026-12-09 are dropped (counted). Tables over 3 MB are gzipped; parts are split at 35 MB compressed.
Extra fields (12 Dec 2026): columns appended after the provenance columns of fotmob_matches / fotmob_lineups / fotmob_events (M_EXTRA, LU_EXTRA, EV_EXTRA) and
new tables fotmob_event_markers, fotmob_momentum, fotmob_attacking_zones, fotmob_top_players, fotmob_top_scorers_section, fotmob_team_form,
fotmob_referee_stats; their checks are written to _fotmob_checks.csv as extra1212_* rows."""
import os, sys, re, gzip, json, csv, glob, time, zlib, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_common as ec
from extract_common import TableWriter, load_receipts, s, CUTOFF, banned

ec.PART_LIMIT = 35_000_000   # keep every file well under 40 MB (TableWriter checks every 20,000 rows)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAWDIR = os.path.join(ROOT, "raw", "fotmob_1210")
DATA = os.path.join(ROOT, "data")
T0 = time.time()
REC = load_receipts(ROOT, files=("raw/fotmob_1210/RECEIPTS.csv",))
SOURCE, STYPE = "FotMob (www.fotmob.com)", "original"
PROV_COLS = ["source", "source_type", "source_file", "source_url", "retrieved_at"]
EXTRA_BAN = re.compile(r"odds|bookmaker|betting|bet365|wager|coupon|tipster|fantasy|poll|predict|insight|market_?value|marketvalue|moneyline", re.I)
UNREADABLE = (OSError, EOFError, zlib.error, ValueError, UnicodeDecodeError, json.JSONDecodeError)


def is_banned(name):
    return banned(name) or bool(EXTRA_BAN.search(name or ""))


def read_json(path):
    """-> (obj, raw_bytes) or raises one of UNREADABLE."""
    with gzip.open(path, "rb") as f:
        raw = f.read()
    return json.loads(raw), raw


def dig(o, *path, default=None):
    for k in path:
        if isinstance(o, dict):
            o = o.get(k)
        elif isinstance(o, list) and isinstance(k, int) and -len(o) <= k < len(o):
            o = o[k]
        else:
            return default
        if o is None:
            return default
    return o


def js(v):
    return "" if v is None else json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def prov_for(path, url_fallback):
    rp = os.path.relpath(path, ROOT)
    url, ts = REC.get(rp, ("", ""))
    return [SOURCE, STYPE, rp, url or url_fallback, ts], bool(url)


KEYRE = re.compile(rb'"([^"\\]{1,80})":')
checks = []          # (check, scope, value, detail)
mismatches = []      # (check, match_id, league, season, detail)


def chk(name, scope, value, detail=""):
    checks.append((name, scope, value, detail))


# ----------------------------------------------------------------------------------------------- list pages
list_files = sorted(glob.glob(os.path.join(RAWDIR, "www.fotmob.com_leagues_*.clean.gz")))
LISTS = []          # dicts per list page
LISTM = {}          # match id -> (round, roundName, group, eliminatedTeamId, pageUrl) as the list page gives them (extra fields 12 Dec 2026)
ID2LIST = {}        # match id -> list index (first wins)
list_dupes, list_unreadable = [], []
for p in list_files:
    try:
        d, _ = read_json(p)
    except UNREADABLE as e:
        list_unreadable.append((os.path.basename(p), repr(e)[:60]))
        continue
    det, am = d.get("details") or {}, dig(d, "fixtures", "allMatches", default=[]) or []
    if not det.get("id") or not isinstance(am, list):
        list_unreadable.append((os.path.basename(p), "no details/fixtures"))
        continue
    pv, _ = prov_for(p, "")
    L = dict(file=pv[2], url=pv[3], ts=pv[4], league_id=det.get("id"), league=det.get("name", ""), season=det.get("selectedSeason", ""),
             country=det.get("country", ""), listed=len(am), fin=0, fin_cut=0, cancelled=0, ids=set(), ids_cut=set(), dropped_after=0)
    for m in am:
        st, mid = m.get("status") or {}, str(m.get("id"))
        if st.get("cancelled"):
            L["cancelled"] += 1
        if st.get("finished"):
            L["fin"] += 1
            if (st.get("utcTime") or "9")[:10] <= CUTOFF:
                L["fin_cut"] += 1
                L["ids_cut"].add(mid)
            else:
                L["dropped_after"] += 1
        L["ids"].add(mid)
        LISTM.setdefault(mid, (m.get("round"), m.get("roundName"), m.get("group"), m.get("eliminatedTeamId"), m.get("pageUrl")))
        if mid in ID2LIST:
            list_dupes.append((mid, LISTS[ID2LIST[mid]]["file"], pv[2]))
        else:
            ID2LIST[mid] = len(LISTS)
    LISTS.append(L)
chk("list_pages", "all", len(LISTS), f"readable list pages; unreadable {len(list_unreadable)}")
for n, e in list_unreadable:
    chk("list_page_unreadable", n, 1, e)
chk("match_ids_in_more_than_one_list_page", "all", len(list_dupes), "; ".join(f"{a} in {b} and {c}" for a, b, c in list_dupes[:10]))

# ----------------------------------------------------------------------------------------------- headers
M_COLS = ["match_id", "league_id", "league", "season", "match_league_id", "match_league_name", "parent_league_id", "country_code", "gender",
          "round", "round_name", "home_team_id", "home_team", "away_team_id", "away_team", "home_score", "away_score", "score_str", "kickoff_utc",
          "started", "finished", "cancelled", "awarded", "status_short", "status_long", "penalties_home", "penalties_away", "aggregated_str",
          "who_lost_on_penalties", "who_lost_on_aggregated", "home_red_cards", "away_red_cards", "first_half_started", "first_half_ended",
          "second_half_started", "second_half_ended", "first_extra_half_started", "second_extra_half_started", "game_ended", "coverage_level",
          "home_is_national_team", "away_is_national_team", "home_formation", "away_formation", "home_lineup_rating", "away_lineup_rating",
          "home_avg_starter_age", "away_avg_starter_age", "stadium_name", "stadium_city", "stadium_country", "stadium_lat", "stadium_long",
          "stadium_capacity", "stadium_surface", "referee_id", "referee_name", "referee_country", "attendance", "away_attendance", "leg_info",
          "potm_player_id", "potm_player_name", "potm_team_id", "weather_temperature", "weather_wind_speed", "weather_wind_direction",
          "weather_humidity", "weather_precipitation", "weather_snow", "weather_cloud_cover", "weather_description", "weather_last_updated",
          "weather_api_used", "has_team_stats", "has_player_stats", "has_lineups", "has_events", "has_shotmap", "in_list_page", "list_page_file"]
TS_COLS = ["match_id", "league_id", "league", "season", "period", "side", "team_id", "group_key", "group_title", "stat_key", "stat_title",
           "value", "total", "format"]
LU_COLS = ["match_id", "league_id", "league", "season", "side", "team_id", "team_name", "formation", "lineup_rating", "avg_starter_age", "role",
           "player_id", "opta_id", "name", "first_name", "last_name", "short_name", "shirt_number", "age", "country_code", "country_name",
           "position_id", "usual_playing_position_id", "is_captain", "horizontal_x", "horizontal_y", "horizontal_width", "horizontal_height",
           "vertical_x", "vertical_y", "vertical_width", "vertical_height", "rating", "player_of_the_match", "substitution_events", "events",
           "unavailability_type", "unavailability_injury_id", "unavailability_expected_return", "national_team_id", "primary_team_id",
           "primary_team_name"]
EV_COLS = ["match_id", "league_id", "league", "season", "list_name", "event_seq", "event_type", "event_id", "minute", "added_minute", "time_str",
           "is_home", "team_id", "team_name", "player_id", "player_name", "assist_player_id", "assist_name", "player_in_id", "player_in_name",
           "player_out_id", "player_out_name", "injured_player_out", "own_goal", "goal_description", "goal_suffix", "card", "card_description",
           "card_reason", "missed_penalty_outcome", "var_decision_key", "var_decision", "var_pending", "is_penalty_shootout_event", "score_home",
           "score_away", "new_score_home", "new_score_away", "shootout_score_home", "shootout_score_away", "shot_id", "shot_xg", "shot_situation",
           "shot_type"]
SH_COLS = ["match_id", "league_id", "league", "season", "shot_id", "team_id", "side", "player_id", "player_name", "event_type", "situation",
           "shot_type", "period", "minute", "minute_added", "x", "y", "is_blocked", "is_on_target", "blocked_x", "blocked_y", "goal_crossed_y",
           "goal_crossed_z", "expected_goals", "expected_goals_on_target", "is_own_goal", "is_saved_off_line", "is_from_inside_box", "keeper_id",
           "on_goal_x", "on_goal_y", "on_goal_zoom"]
PS_BASE = ["match_id", "league_id", "league", "season", "side", "team_id", "team_name", "player_id", "opta_id", "name", "short_name",
           "is_goalkeeper", "shirt_number", "position_id", "usual_position", "is_potm"]
for nm_, cols_ in (("matches", M_COLS), ("team_stats", TS_COLS), ("lineups", LU_COLS), ("events", EV_COLS), ("shots", SH_COLS), ("player_stats", PS_BASE)):
    bad = [c for c in cols_ if is_banned(c)]
    assert not bad, (nm_, bad)

# ---- Extra fields (12 Dec 2026): columns appended AFTER the provenance columns of existing tables (never renamed / removed) and new tables.
M_EXTRA = ["home_fifa_rank", "away_fifa_rank", "has_pass_network", "has_playoff", "heatmap_url", "lineup_type", "lineup_source",
           "match_date_is_correct", "match_date_timezone", "potm_rating", "potm_minutes_played", "potm_role", "potm_is_home_team",
           "weather_valid_time_utc", "has_momentum", "has_attacking_zones", "has_top_players", "has_top_scorers_section", "has_team_form",
           "referee_stat_rows", "list_round", "list_round_name", "list_group", "list_eliminated_team_id", "list_match_page_url"]
LU_EXTRA = ["unavailability_expected_return_date", "top_speed_rank", "top_speed_rank_total_players", "distance_covered_rank",
            "distance_covered_rank_total_players", "season_goals", "season_assists", "season_rating"]
EV_EXTRA = ["home_score_aggregated", "away_score_aggregated"]
MK_COLS = ["match_id", "league_id", "league", "season", "list_name", "marker_seq", "event_type", "event_id", "time", "time_str", "overload_time",
           "overload_time_str", "half_str_short", "half_str_key", "minutes_added", "minutes_added_key", "minutes_added_text", "home_score", "away_score",
           "penalty_score_home", "penalty_score_away", "home_score_aggregated", "away_score_aggregated"]
MO_COLS = ["match_id", "league_id", "league", "season", "model", "point_index", "minute", "value"]
AZ_COLS = ["match_id", "league_id", "league", "season", "side", "team_id", "period", "left", "center", "right"]
TP_COLS = ["match_id", "league_id", "league", "season", "side", "list_order", "player_id", "first_name", "last_name", "full_name", "short_name",
           "player_rating", "player_rating_rounded", "man_of_the_match", "team_id", "position_label", "position_label_key"]
TSC_COLS = ["match_id", "league_id", "league", "season", "section", "section_id", "side", "player_id", "full_name", "last_name", "short_name", "position",
            "matches_with_rating", "goals", "goal_assist", "ontarget_scoring_att", "motm", "games_played", "mins_played", "mins_played_goal",
            "expected_goals", "player_rating", "stats_order", "extra_stat_keys_json"]
TF_COLS = ["match_id", "league_id", "league", "season", "side", "team_id", "list_index", "result", "result_string", "utc_time", "timezone",
           "home_team_id", "home_team", "home_score", "away_team_id", "away_team", "away_score", "score_str", "linked_match_id", "link_to_match"]
RS_COLS = ["match_id", "league_id", "league", "season", "referee_id", "referee_name", "referee_country_code", "referee_country", "ref_league_id",
           "ref_league_name", "stat_type", "value", "value_type", "total", "average", "average_type", "fill_percentage", "average_percentage"]
for nm_, cols_ in (("M_EXTRA", M_EXTRA), ("LU_EXTRA", LU_EXTRA), ("EV_EXTRA", EV_EXTRA), ("MK", MK_COLS), ("MO", MO_COLS), ("AZ", AZ_COLS),
                   ("TP", TP_COLS), ("TSC", TSC_COLS), ("TF", TF_COLS), ("RS", RS_COLS)):
    bad = [c for c in cols_ if is_banned(c)]
    assert not bad, (nm_, bad)

DATA_TMP = os.path.join(DATA, ".fotmob_player_rows.tmp.jsonl.gz")
os.makedirs(DATA, exist_ok=True)
w_ts = TableWriter(DATA, "fotmob_team_stats", TS_COLS + PROV_COLS)
w_lu = TableWriter(DATA, "fotmob_lineups", LU_COLS + PROV_COLS + LU_EXTRA)
w_ev = TableWriter(DATA, "fotmob_events", EV_COLS + PROV_COLS + EV_EXTRA)
w_sh = TableWriter(DATA, "fotmob_shots", SH_COLS + PROV_COLS)
w_mk = TableWriter(DATA, "fotmob_event_markers", MK_COLS + PROV_COLS)
w_mo = TableWriter(DATA, "fotmob_momentum", MO_COLS + PROV_COLS)
w_az = TableWriter(DATA, "fotmob_attacking_zones", AZ_COLS + PROV_COLS)
w_tp = TableWriter(DATA, "fotmob_top_players", TP_COLS + PROV_COLS)
w_tsc = TableWriter(DATA, "fotmob_top_scorers_section", TSC_COLS + PROV_COLS)
w_tf = TableWriter(DATA, "fotmob_team_form", TF_COLS + PROV_COLS)
w_rs = TableWriter(DATA, "fotmob_referee_stats", RS_COLS + PROV_COLS)
x_cnt = collections.Counter()      # extra-field counters / checks
x_form_links = []                  # (match_id, linked_match_id, home_id, home_score, away_id, away_score) for the cross-check against fotmob_matches
x_mom_mismatch = []
tmp_ps = gzip.open(DATA_TMP, "wt", encoding="utf-8", compresslevel=3)

STAT_ORDER, STAT_INFO = [], {}      # player stat column -> info
banned_stat_hits = collections.Counter()
raw_key_counter = collections.Counter()
ps_conflicts = 0
ps_cols_seen = collections.Counter()


def stat_col(key, title):
    if key:
        k = re.sub(r"^matchstats\.headers\.", "", key)
        return re.sub(r"[^A-Za-z0-9_]+", "_", k)
    return re.sub(r"[^a-z0-9]+", "_", (title or "").lower()).strip("_")


mrows = []
match_files = sorted(glob.glob(os.path.join(RAWDIR, "www.fotmob.com_match_*.clean.gz")),
                     key=lambda p: int(re.search(r"_match_(\d+)\.clean", p).group(1)) if re.search(r"_match_(\d+)\.clean", p) else 0)
n_files, unreadable, no_next, dropped_cut, no_receipt = len(match_files), [], [], 0, 0
seen_ids = collections.Counter()
per_ls = collections.defaultdict(lambda: collections.Counter())    # (league_id, season) -> counters
cnt = collections.Counter()
ev_type_skipped, ev_type_kept = collections.Counter(), collections.Counter()
swap_odd = 0
unlisted_ids = []
sumcheck = collections.Counter()

for p in match_files:
    fid = re.search(r"_match_(\d+)\.clean", p)
    fid = fid.group(1) if fid else ""
    try:
        d, raw = read_json(p)
    except UNREADABLE as e:
        unreadable.append((os.path.basename(p), repr(e)[:70]))
        if fid in ID2LIST:
            L = LISTS[ID2LIST[fid]]
            per_ls[(L["league_id"], L["season"])]["unreadable"] += 1
        continue
    if not isinstance(d, dict) or "general" not in d or "header" not in d:
        no_next.append((os.path.basename(p), str(d.get("_note", "no general/header") if isinstance(d, dict) else type(d).__name__)[:70]))
        if fid in ID2LIST:
            L = LISTS[ID2LIST[fid]]
            per_ls[(L["league_id"], L["season"])]["no_pageprops"] += 1
        continue
    gen, hdr, cont = d.get("general") or {}, d.get("header") or {}, d.get("content") or {}
    status = hdr.get("status") or {}
    mid = str(gen.get("matchId") or fid)
    if mid != fid:
        cnt["file_id_differs_from_general_matchId"] += 1
        mismatches.append(("file_id_vs_matchId", fid, "", "", f"general.matchId={mid}"))
    seen_ids[mid] += 1
    kick = status.get("utcTime") or gen.get("matchTimeUTCDate") or ""
    li = ID2LIST.get(mid) if mid in ID2LIST else ID2LIST.get(fid)
    L = LISTS[li] if li is not None else None
    lid, lname, season = (L["league_id"], L["league"], L["season"]) if L else (gen.get("parentLeagueId") or gen.get("leagueId"), gen.get("leagueName", ""), "")
    key = (lid, season)
    if L is None:
        unlisted_ids.append(mid)
    if kick[:10] > CUTOFF:
        dropped_cut += 1
        per_ls[key]["dropped_after_cutoff"] += 1
        continue
    if not kick:
        cnt["no_kickoff_date_kept"] += 1
    per_ls[key]["fetched_parsed_files"] += 1
    pv, had_rec = prov_for(p, f"https://www.fotmob.com/match/{fid}")
    if not had_rec:
        no_receipt += 1
    for k in set(KEYRE.findall(raw)):
        raw_key_counter[k.decode("utf-8", "replace")] += 1
    base = [mid, lid, lname, season]
    teams = hdr.get("teams") or []
    ht, at = (teams + [{}, {}])[:2]
    home_id = ht.get("id") if ht.get("id") is not None else dig(gen, "homeTeam", "id")
    away_id = at.get("id") if at.get("id") is not None else dig(gen, "awayTeam", "id")
    home_name = ht.get("name") if ht.get("name") is not None else dig(gen, "homeTeam", "name")
    away_name = at.get("name") if at.get("name") is not None else dig(gen, "awayTeam", "name")
    side_of = {str(home_id): "home", str(away_id): "away"}
    tname = {"home": home_name, "away": away_name}
    tid = {"home": home_id, "away": away_id}

    # ---- lineups
    lu = cont.get("lineup") or {}
    form, lrate, lage, nstart = {}, {}, {}, {}
    lu_rows = 0
    lu_rating_by_pid, lu_pids = {}, set()
    for sd, tk in (("home", "homeTeam"), ("away", "awayTeam")):
        t = lu.get(tk) or {}
        form[sd], lrate[sd], lage[sd] = t.get("formation"), t.get("rating"), t.get("averageStarterAge")
        tid_l = t.get("id") if t.get("id") is not None else tid[sd]
        nstart[sd] = len(t.get("starters") or [])
        groups = [("starter", t.get("starters")), ("sub", t.get("subs")), ("unavailable", t.get("unavailable")),
                  ("coach", [t["coach"]] if isinstance(t.get("coach"), dict) else [])]
        for role, plist in groups:
            for pl in plist or []:
                if not isinstance(pl, dict):
                    continue
                perf = pl.get("performance") or {}
                hl, vl = pl.get("horizontalLayout") or {}, pl.get("verticalLayout") or {}
                un = pl.get("unavailability") or {}
                w_lu.write([s(x) for x in base + [sd, tid_l, t.get("name"), t.get("formation"), t.get("rating"), t.get("averageStarterAge"), role,
                                                   pl.get("id"), pl.get("optaId"), pl.get("name"), pl.get("firstName"), pl.get("lastName"),
                                                   pl.get("shortName"), pl.get("shirtNumber"), pl.get("age"), pl.get("countryCode"),
                                                   pl.get("countryName"), pl.get("positionId"), pl.get("usualPlayingPositionId"), pl.get("isCaptain"),
                                                   hl.get("x"), hl.get("y"), hl.get("width"), hl.get("height"), vl.get("x"), vl.get("y"),
                                                   vl.get("width"), vl.get("height"), perf.get("rating"), perf.get("playerOfTheMatch"),
                                                   js(perf.get("substitutionEvents")), js(perf.get("events")), un.get("type"), un.get("injuryId"),
                                                   un.get("expectedReturn"), pl.get("nationalTeamId"), pl.get("primaryTeamId"),
                                                   pl.get("primaryTeamName")]] + pv +
                          [s(x) for x in (un.get("expectedReturnDate"), dig(pl, "rankings", "topSpeed", "rank"), dig(pl, "rankings", "topSpeed", "totalPlayers"),
                                          dig(pl, "rankings", "totalDistanceCovered", "rank"), dig(pl, "rankings", "totalDistanceCovered", "totalPlayers"),
                                          perf.get("seasonGoals"), perf.get("seasonAssists"), perf.get("seasonRating"))])
                lu_rows += 1
                lu_rating_by_pid[str(pl.get("id"))] = perf.get("rating")
                if role in ("starter", "sub"):
                    lu_pids.add(str(pl.get("id")))
                for _a, _b in (("topSpeed", "top_speed"), ("totalDistanceCovered", "distance_covered")):
                    _r = dig(pl, "rankings", _a)
                    if isinstance(_r, dict):
                        x_cnt["lineup_rankings_checked"] += 1
                        if not (isinstance(_r.get("rank"), int) and isinstance(_r.get("totalPlayers"), int) and 1 <= _r["rank"] <= _r["totalPlayers"]):
                            x_cnt["lineup_rankings_rank_not_within_1_to_total"] += 1
                            mismatches.append(("lineup_ranking_rank_within_total", mid, lname, season, f"player {pl.get('id')} {_a} {_r}"))
    has_lu = nstart["home"] + nstart["away"] > 0
    if has_lu:
        for sd in ("home", "away"):
            sumcheck["lineup_team_sides_checked"] += 1
            if nstart[sd] != 11:
                sumcheck["lineup_team_sides_not_11_starters"] += 1
                mismatches.append(("lineup_starters_not_11", mid, lname, season, f"{sd} starters={nstart[sd]}"))

    # ---- team stats (long)
    ts_rows = 0
    periods = dig(cont, "stats", "Periods", default={}) or {}
    for per, pv_ in periods.items():
        for grp in (pv_ or {}).get("stats") or []:
            gk, gt = grp.get("key"), grp.get("title")
            for st in grp.get("stats") or []:
                if st.get("type") == "title":
                    continue
                sk, stl = st.get("key"), st.get("title")
                if is_banned(sk) or is_banned(stl):
                    banned_stat_hits[("team", str(sk), str(stl))] += 1
                    continue
                rs, disp = st.get("rawStats") or [], st.get("stats") or []
                for i, sd in enumerate(("home", "away")):
                    r = rs[i] if i < len(rs) else None
                    if isinstance(r, dict):
                        val, tot = r.get("value"), r.get("total")
                    elif i < len(disp) and disp[i] is not None:
                        val, tot = disp[i], None
                    else:
                        continue
                    w_ts.write([s(x) for x in base + [per, sd, tid[sd], gk, gt, sk, stl, val, tot, st.get("format")]] + pv)
                    ts_rows += 1

    # ---- player stats (sparse rows spilled to a temp file; wide header known only after all files are read)
    pstats = cont.get("playerStats") or {}
    psum, ogsum, nplayers = {"home": 0, "away": 0}, {"home": 0, "away": 0}, 0
    for pid, pl in pstats.items():
        if not isinstance(pl, dict):
            continue
        sd = side_of.get(str(pl.get("teamId")), "")
        vals = {}
        for grp in pl.get("stats") or []:
            for title, st in (grp.get("stats") or {}).items():
                sk = st.get("key")
                if is_banned(sk) or is_banned(title):
                    banned_stat_hits[("player", str(sk), str(title))] += 1
                    continue
                col = stat_col(sk, title)
                if is_banned(col):
                    banned_stat_hits[("player", str(sk), str(title))] += 1
                    continue
                sv = st.get("stat") or {}
                if col not in STAT_INFO:
                    STAT_INFO[col] = dict(stat_key=sk, title=title, group=grp.get("key"), type=sv.get("type"))
                    STAT_ORDER.append(col)
                    if is_banned(col + "_total"):
                        banned_stat_hits[("player", col + "_total", title)] += 1
                if col in vals:
                    if vals[col][0] != sv.get("value") or vals[col][1] != sv.get("total"):
                        ps_conflicts += 1
                    continue
                vals[col] = (sv.get("value"), sv.get("total"))
        flat = {}
        for col, (v, t) in vals.items():
            if v is not None:
                flat[col] = v
            if t is not None:
                flat[col + "_total"] = t
                STAT_INFO[col]["has_total"] = True
        for col in flat:
            ps_cols_seen[col] += 1
        nplayers += 1
        if sd:
            psum[sd] += flat.get("goals", 0) or 0
            ogsum["away" if sd == "home" else "home"] += flat.get("owngoal", 0) or 0
        tmp_ps.write(json.dumps([s(x) for x in base + [sd, pl.get("teamId"), pl.get("teamName"), pl.get("id"), pl.get("optaId"), pl.get("name"),
                                                         pl.get("shortName"), pl.get("isGoalkeeper"), pl.get("shirtNumber"), pl.get("positionId"),
                                                         pl.get("usualPosition"), pl.get("isPotm")]] + pv, ensure_ascii=False) + "\t" +
                     json.dumps(flat, ensure_ascii=False) + "\n")

    # ---- shots
    shots = dig(cont, "shotmap", "shots", default=[]) or []
    n_shots = 0
    for sh in shots:
        if not isinstance(sh, dict):
            continue
        og = sh.get("onGoalShot") or {}
        w_sh.write([s(x) for x in base + [sh.get("id"), sh.get("teamId"), side_of.get(str(sh.get("teamId")), ""), sh.get("playerId"),
                                           sh.get("playerName"), sh.get("eventType"), sh.get("situation"), sh.get("shotType"), sh.get("period"),
                                           sh.get("min"), sh.get("minAdded"), sh.get("x"), sh.get("y"), sh.get("isBlocked"), sh.get("isOnTarget"),
                                           sh.get("blockedX"), sh.get("blockedY"), sh.get("goalCrossedY"), sh.get("goalCrossedZ"),
                                           sh.get("expectedGoals"), sh.get("expectedGoalsOnTarget"), sh.get("isOwnGoal"), sh.get("isSavedOffLine"),
                                           sh.get("isFromInsideBox"), sh.get("keeperId"), og.get("x"), og.get("y"), og.get("zoomRatio")]] + pv)
        n_shots += 1

    # ---- events
    evb = dig(cont, "matchFacts", "events", default={}) or {}
    goals_by_side = {"home": 0, "away": 0}
    n_ev = 0
    seq = 0
    x_markers = []
    for lname_, elist in (("events", evb.get("events") or []), ("penaltyShootoutEvents", evb.get("penaltyShootoutEvents") or [])):
        for e in elist:
            if not isinstance(e, dict):
                continue
            et = e.get("type")
            if et in ("Half", "AddedTime", "PenaltyShootout"):
                # marker events (half / added-time announcements / shoot-out score) -> fotmob_event_markers
                ev_type_kept["marker:" + str(et)] += 1
                psc = e.get("penaltyScore") or [None, None]
                w_mk.write([s(x) for x in base + [lname_, len(x_markers) + 1, et, e.get("eventId"), e.get("time"), e.get("timeStr"), e.get("overloadTime"),
                                                   e.get("overloadTimeStr"), e.get("halfStrShort"), e.get("halfStrKey"), e.get("minutesAddedInput"),
                                                   e.get("minutesAddedKey"), e.get("minutesAddedStr"), e.get("homeScore"), e.get("awayScore"),
                                                   psc[0] if len(psc) > 0 else None, psc[1] if len(psc) > 1 else None,
                                                   e.get("homeScoreAggregated"), e.get("awayScoreAggregated")]] + pv)
                x_markers.append((et, e.get("minutesAddedInput"), e.get("minutesAddedStr"), e.get("halfStrShort"), psc))
                continue
            if et not in ("Goal", "Card", "Substitution", "MissedPenalty", "VAR"):
                ev_type_skipped[et] += 1
                continue
            ev_type_kept[et] += 1
            seq += 1
            sd = ("home" if e.get("isHome") else "away") if e.get("isHome") is not None else ""
            pl = e.get("player") or {}
            swap = e.get("swap") or []
            pin = swap[0] if len(swap) > 0 and isinstance(swap[0], dict) else {}
            pout = swap[1] if len(swap) > 1 and isinstance(swap[1], dict) else {}
            sm = e.get("shotmapEvent") or {}
            ns = e.get("newScore") or [None, None]
            pss = e.get("penShootoutScore") or [None, None]
            var = e.get("VAR") or {}
            vd = var.get("decision") or {} if isinstance(var, dict) else {}
            pid_ = e.get("playerId") if e.get("playerId") is not None else pl.get("id")
            if et == "Goal" and not e.get("isPenaltyShootoutEvent") and sd:
                goals_by_side[sd] += 1
            w_ev.write([s(x) for x in base + [lname_, seq, et, e.get("eventId"), e.get("time"), e.get("overloadTime"), e.get("timeStr"),
                                               e.get("isHome"), tid.get(sd, ""), tname.get(sd, ""), pid_,
                                               e.get("nameStr") if e.get("nameStr") is not None else pl.get("name"),
                                               e.get("assistPlayerId"), e.get("assistInput"), pin.get("id"), pin.get("name"), pout.get("id"),
                                               pout.get("name"), e.get("injuredPlayerOut"), e.get("ownGoal"), e.get("goalDescription"),
                                               e.get("suffix"), e.get("card"), e.get("cardDescription"),
                                               (e.get("cardReason") or {}).get("defaultText") if isinstance(e.get("cardReason"), dict) else e.get("cardReason"),
                                               (e.get("missedPenaltyOutcome") or {}).get("defaultText") if isinstance(e.get("missedPenaltyOutcome"), dict) else None,
                                               ";".join(map(str, vd.get("key") or [])) if isinstance(vd, dict) else "",
                                               ";".join(map(str, vd.get("value") or [])) if isinstance(vd, dict) else "",
                                               var.get("pendingDecision") if isinstance(var, dict) else None, e.get("isPenaltyShootoutEvent"),
                                               e.get("homeScore"), e.get("awayScore"), ns[0] if len(ns) > 0 else None, ns[1] if len(ns) > 1 else None,
                                               pss[0] if len(pss) > 0 else None, pss[1] if len(pss) > 1 else None, sm.get("id"),
                                               sm.get("expectedGoals"), sm.get("situation"), sm.get("shotType")]] + pv +
                       [s(x) for x in (e.get("homeScoreAggregated"), e.get("awayScoreAggregated"))])
            n_ev += 1

    # ---- extra tables (12 Dec 2026): marker events were written above; checks on them
    pen_markers = [m_ for m_ in x_markers if m_[0] == "PenaltyShootout"]
    for m_ in x_markers:
        if m_[0] == "AddedTime":
            x_cnt["added_time_markers"] += 1
            mm = re.search(r"\d+", m_[2] or "")
            if m_[1] is None or not mm or int(mm.group(0)) != m_[1]:
                x_cnt["added_time_text_vs_minutes_mismatch"] += 1
                mismatches.append(("added_time_marker_text_vs_minutes", mid, lname, season, f"minutesAddedInput={m_[1]} text={m_[2]!r}"))
    if pen_markers and (status.get("reason") or {}).get("penalties"):
        x_cnt["shootout_marker_vs_header_penalties_checked"] += 1
        last = pen_markers[-1][4]
        if list(last) != list((status.get("reason") or {}).get("penalties")):
            x_cnt["shootout_marker_vs_header_penalties_mismatch"] += 1
            mismatches.append(("shootout_marker_vs_header_penalties", mid, lname, season, f"marker {last} header {(status.get('reason') or {}).get('penalties')}"))
    # momentum (content.momentum, with matchFacts.momentum cross-checked)
    mom = cont.get("momentum") if isinstance(cont.get("momentum"), dict) else {}
    mom_main = mom.get("main") or {}
    mom_data = mom_main.get("data") or []
    for i_, pt in enumerate(mom_data):
        if isinstance(pt, dict):
            w_mo.write([s(x) for x in base + [mom_main.get("debugTitle"), i_, pt.get("minute"), pt.get("value")]] + pv)
    mom2 = dig(cont, "matchFacts", "momentum", "main", "data", default=None)
    if mom_data or mom2:
        x_cnt["momentum_matches"] += 1
        x_cnt["momentum_points"] += len(mom_data)
        if mom2 is not None:
            # content.momentum carries every minute of matchFacts.momentum (plus minute 0 and the last fractional minute): every matchFacts point must be equal
            d1 = {(q.get("minute"), q.get("value")) for q in mom_data if isinstance(q, dict)}
            x_cnt["momentum_matchFacts_points_checked"] += len(mom2)
            miss = [q for q in mom2 if isinstance(q, dict) and (q.get("minute"), q.get("value")) not in d1]
            if miss:
                x_cnt["momentum_matchFacts_points_not_equal_in_content"] += len(miss)
                mismatches.append(("momentum_content_vs_matchFacts", mid, lname, season, f"{len(miss)} of {len(mom2)} matchFacts points differ from content.momentum"))
            if len(mom_data) != len(mom2):
                x_cnt["momentum_content_has_more_points_than_matchFacts"] += 1
    # attacking zones
    az = cont.get("attackingZones") if isinstance(cont.get("attackingZones"), dict) else {}
    n_az = 0
    for sd in ("home", "away"):
        for per, zv in (az.get(sd) or {}).items():
            if isinstance(zv, dict):
                w_az.write([s(x) for x in base + [sd, tid[sd], per, zv.get("left"), zv.get("center"), zv.get("right")]] + pv)
                n_az += 1
                tot_ = sum(v for v in (zv.get("left"), zv.get("center"), zv.get("right")) if isinstance(v, (int, float)))
                x_cnt["attacking_zone_rows"] += 1
                if 98 <= tot_ <= 102:
                    x_cnt["attacking_zone_rows_left_center_right_sum_98_to_102"] += 1
                elif tot_ == 0:
                    x_cnt["attacking_zone_rows_all_zero"] += 1
                else:
                    x_cnt["attacking_zone_rows_sum_other"] += 1
                    mismatches.append(("attacking_zone_sum", mid, lname, season, f"{sd} {per} left+center+right={tot_}"))
    # top players (per match, per team)
    tpl = dig(cont, "matchFacts", "topPlayers", default={}) or {}
    n_tp = 0
    for sd, tk in (("home", "homeTopPlayers"), ("away", "awayTopPlayers")):
        for i_, pl in enumerate(tpl.get(tk) or []):
            if not isinstance(pl, dict):
                continue
            nm = pl.get("name") or {}
            pos = pl.get("positionLabel") or {}
            w_tp.write([s(x) for x in base + [sd, i_ + 1, pl.get("playerId"), nm.get("firstName"), nm.get("lastName"), nm.get("fullName"), pl.get("shortName"),
                                               pl.get("playerRating"), pl.get("playerRatingRounded"), pl.get("manOfTheMatch"), pl.get("teamId"),
                                               pos.get("label"), pos.get("key")]] + pv)
            n_tp += 1
            lr = lu_rating_by_pid.get(str(pl.get("playerId")))
            if lr is not None and pl.get("playerRating") is not None:
                x_cnt["top_player_rating_vs_lineup_rating_checked"] += 1
                # topPlayers carries 2 decimals, lineup performance.rating 1 decimal: compare after rounding to 1 decimal
                if round(float(pl["playerRating"]) + 1e-9, 1) != round(float(lr) + 1e-9, 1) and abs(float(lr) - float(pl["playerRating"])) > 0.0501:
                    x_cnt["top_player_rating_vs_lineup_rating_mismatch"] += 1
                    mismatches.append(("top_player_rating_vs_lineup_rating", mid, lname, season, f"player {pl.get('playerId')} top {pl.get('playerRating')} lineup {lr}"))
            else:
                x_cnt["top_player_not_in_lineup_ratings"] += 1
    # top scorers section (season-to-date line of one player per team, as the page gives it)
    tsc = dig(cont, "matchFacts", "topScorers", default={}) or {}
    n_tsc = 0
    KNOWN_TS = ("expectedGoals", "gamesPlayed", "goalAssist", "goals", "minsPlayed", "minsPlayedGoal", "motm", "ontargetScoringAtt", "playerRating")
    for sd, tk in (("home", "homePlayer"), ("away", "awayPlayer")):
        pl = tsc.get(tk)
        if isinstance(pl, dict):
            st_ = pl.get("stats") or {}
            extra_keys = {k: v for k, v in st_.items() if k not in KNOWN_TS}
            w_tsc.write([s(x) for x in base + [tsc.get("section"), tsc.get("sectionId"), sd, pl.get("playerId"), pl.get("fullName"), pl.get("lastName"),
                                                pl.get("shortName"), pl.get("position"), pl.get("matchesWithRating"), st_.get("goals"), st_.get("goalAssist"),
                                                st_.get("ontargetScoringAtt"), st_.get("motm"), st_.get("gamesPlayed"), st_.get("minsPlayed"),
                                                st_.get("minsPlayedGoal"), st_.get("expectedGoals"), st_.get("playerRating"),
                                                ";".join(map(str, tsc.get("statsOrder") or [])), js(extra_keys) if extra_keys else ""]] + pv)
            n_tsc += 1
            x_cnt["top_scorer_rows"] += 1
            if str(pl.get("playerId")) in lu_pids:
                x_cnt["top_scorer_player_in_match_lineup"] += 1
            if extra_keys:
                x_cnt["top_scorer_rows_with_unlisted_stat_keys"] += 1
    # team form (last results of each team before the match)
    tfm = dig(cont, "matchFacts", "teamForm", default=None)
    n_tf = 0
    if isinstance(tfm, list):
        for li_, lst in enumerate(tfm):
            if not isinstance(lst, list):
                continue
            for i_, r_ in enumerate(lst):
                if not isinstance(r_, dict):
                    continue
                hm, aw, tt = r_.get("home") or {}, r_.get("away") or {}, r_.get("tooltipText") or {}
                our = hm if hm.get("isOurTeam") else (aw if aw.get("isOurTeam") else {})
                side_f = side_of.get(str(our.get("id")), "")
                link = r_.get("linkToMatch") or ""
                lm = re.search(r"#(\d+)$", link)
                w_tf.write([s(x) for x in base + [side_f, our.get("id"), i_ + 1, r_.get("result"), r_.get("resultString"), dig(r_, "date", "utcTime"),
                                                   dig(r_, "date", "timezone"), tt.get("homeTeamId"), tt.get("homeTeam"), tt.get("homeScore"),
                                                   tt.get("awayTeamId"), tt.get("awayTeam"), tt.get("awayScore"), r_.get("score"),
                                                   lm.group(1) if lm else "", link]] + pv)
                n_tf += 1
                x_cnt["team_form_rows"] += 1
                if not side_f:
                    x_cnt["team_form_rows_team_not_matched_to_home_or_away"] += 1
                if lm:
                    x_form_links.append((mid, lm.group(1), tt.get("homeTeamId"), tt.get("homeScore"), tt.get("awayTeamId"), tt.get("awayScore")))
    # referee season statistics (as shown on the match page)
    n_rs = 0
    ref = dig(cont, "matchFacts", "infoBox", "Referee", default={}) or {}
    rst = ref.get("stats") if isinstance(ref, dict) else None
    if isinstance(rst, list):
        for r_ in rst:
            if isinstance(r_, dict):
                w_rs.write([s(x) for x in base + [ref.get("id"), ref.get("text"), ref.get("countryCode"), ref.get("country"), ref.get("leagueId"),
                                                   ref.get("leagueName"), r_.get("type"), r_.get("value"), r_.get("valueType"), r_.get("total"),
                                                   r_.get("average"), r_.get("averageType"), r_.get("fillPercentage"), r_.get("averagePercentage")]] + pv)
                n_rs += 1
        mt = [r_ for r_ in rst if isinstance(r_, dict) and r_.get("type") == "matches"]
        for r_ in rst:
            if isinstance(r_, dict) and r_.get("valueType") == "perMatch" and mt and isinstance(r_.get("total"), (int, float)) and isinstance(r_.get("value"), (int, float)):
                x_cnt["referee_permatch_%s_value_x_matches_vs_total_checked" % r_.get("type")] += 1
                nm_ = mt[0].get("value")
                if isinstance(nm_, (int, float)) and abs(r_["value"] * nm_ - r_["total"]) > max(1.0, 0.01 * r_["total"]) :
                    x_cnt["referee_permatch_%s_value_x_matches_vs_total_mismatch" % r_.get("type")] += 1
                    mismatches.append(("referee_permatch_value_x_matches_vs_total", mid, lname, season, f"referee {ref.get('id')} {r_.get('type')}: value {r_.get('value')} x matches {nm_} vs total {r_.get('total')}"))

    # ---- match row
    info = dig(cont, "matchFacts", "infoBox", default={}) or {}
    stad, ref = info.get("Stadium") or {}, info.get("Referee") or {}
    potm = dig(cont, "matchFacts", "playerOfTheMatch", default={}) or {}
    pn = potm.get("name")
    wx = cont.get("weather") if isinstance(cont.get("weather"), dict) else {}
    reason, halfs = status.get("reason") or {}, status.get("halfs") or {}
    pens = reason.get("penalties") or [None, None]
    hs, as_ = ht.get("score"), at.get("score")
    has_ts, has_ps = ts_rows > 0, nplayers > 0
    mrows.append(([s(x) for x in base + [gen.get("leagueId"), gen.get("leagueName"), gen.get("parentLeagueId"), gen.get("countryCode"), gen.get("gender"),
                                          gen.get("matchRound"), gen.get("leagueRoundName"), home_id, home_name, away_id, away_name, hs, as_,
                                          status.get("scoreStr"), kick, status.get("started"), status.get("finished"), status.get("cancelled"),
                                          status.get("awarded"), reason.get("short"), reason.get("long"), pens[0] if len(pens) > 0 else None,
                                          pens[1] if len(pens) > 1 else None, status.get("aggregatedStr"), status.get("whoLostOnPenalties"),
                                          status.get("whoLostOnAggregated"), status.get("numberOfHomeRedCards"), status.get("numberOfAwayRedCards"),
                                          halfs.get("firstHalfStarted"), halfs.get("firstHalfEnded"), halfs.get("secondHalfStarted"),
                                          halfs.get("secondHalfEnded"), halfs.get("firstExtraHalfStarted"), halfs.get("secondExtraHalfStarted"),
                                          halfs.get("gameEnded"), gen.get("coverageLevel"), ht.get("isNationalTeam"), at.get("isNationalTeam"),
                                          form["home"], form["away"], lrate["home"], lrate["away"], lage["home"], lage["away"], stad.get("name"),
                                          stad.get("city"), stad.get("country"), stad.get("lat"), stad.get("long"), stad.get("capacity"),
                                          stad.get("surface"), ref.get("id"), ref.get("text"), ref.get("country"), info.get("Attendance"),
                                          info.get("AwayAttendance"), js(info.get("legInfo")), potm.get("id"),
                                          pn.get("fullName") if isinstance(pn, dict) else pn, potm.get("teamId"), wx.get("temperature"),
                                          wx.get("windSpeed"), wx.get("windDirectionCardinal"), wx.get("relativeHumidity"), wx.get("precipitation"),
                                          wx.get("snow"), wx.get("cloudCover"), wx.get("description"), wx.get("lastUpdated"), wx.get("apiUsed"),
                                          has_ts, has_ps, has_lu, n_ev > 0, n_shots > 0, L is not None, L["file"] if L else ""]] + pv +
                  [s(x) for x in (ht.get("fifaRank"), at.get("fifaRank"), cont.get("hasPassNetwork"), cont.get("hasPlayoff"), cont.get("heatmapUrl"),
                                  dig(cont, "lineup", "lineupType"), dig(cont, "lineup", "source"), dig(info, "Match Date", "isDateCorrect"),
                                  dig(info, "Match Date", "timezone"), dig(potm, "rating", "num"), potm.get("minutesPlayed"), potm.get("role"),
                                  potm.get("isHomeTeam"), wx.get("validTimeUtc"), bool(mom_data), n_az > 0, n_tp > 0, n_tsc > 0, n_tf > 0, n_rs)] +
                  [s(x) for x in LISTM.get(mid, LISTM.get(fid, (None,) * 5))],
                  dict(ts_rows=ts_rows, nplayers=nplayers, has_lu=has_lu, n_ev=n_ev, n_shots=n_shots, key=key, lname=lname, season=season, mid=mid)))
    cnt["parsed"] += 1
    per_ls[key]["parsed_rows"] += 1
    if not has_ts:
        per_ls[key]["no_team_stats"] += 1
    if not has_ps:
        per_ls[key]["no_player_stats"] += 1
    if not has_lu:
        per_ls[key]["no_lineups"] += 1
    if n_ev == 0:
        per_ls[key]["no_events"] += 1
    if n_shots == 0:
        per_ls[key]["no_shots"] += 1
    if not has_ts and not has_ps:
        per_ls[key]["no_stats_at_all"] += 1

    # ---- cross checks for this match
    if status.get("cancelled") or status.get("awarded") or not status.get("finished"):
        per_ls[key]["cancelled_awarded_or_unfinished"] += 1
    if evb and n_ev and hs is not None and as_ is not None:
        sumcheck["score_vs_goal_events_checked"] += 1
        if (goals_by_side["home"], goals_by_side["away"]) != (hs, as_):
            sumcheck["score_vs_goal_events_mismatch"] += 1
            mismatches.append(("score_vs_goal_events", mid, lname, season, f"score {hs}-{as_} goal events {goals_by_side['home']}-{goals_by_side['away']} status={reason.get('short')}"))
    elif hs is not None and as_ is not None:
        sumcheck["score_vs_goal_events_not_checkable_no_events"] += 1
        if (hs or 0) + (as_ or 0) > 0:
            sumcheck["score_vs_goal_events_mismatch"] += 1
            mismatches.append(("score_vs_goal_events", mid, lname, season, f"score {hs}-{as_} but no goal events, status={reason.get('short')} awarded={status.get('awarded')}"))
    if has_ps and hs is not None and as_ is not None:
        sumcheck["player_goals_vs_team_goals_checked"] += 1
        ok_plain = (psum["home"], psum["away"]) == (hs, as_)
        ok_og = (psum["home"] + ogsum["home"], psum["away"] + ogsum["away"]) == (hs, as_)
        sumcheck["player_goals_equal_team_score"] += ok_plain
        sumcheck["player_goals_plus_opposition_own_goals_equal_team_score"] += ok_og
        if not ok_og:
            mismatches.append(("player_goals_vs_team_goals", mid, lname, season,
                               f"score {hs}-{as_}; sum of player goals {psum['home']}-{psum['away']}; own goals credited {ogsum['home']}-{ogsum['away']}"))

tmp_ps.close()
# ----------------------------------------------------------------------------------------------- finish streamed tables
print("writing tables ...", flush=True)
w_ts.close(); w_lu.close(); w_ev.close(); w_sh.close()
w_mk.close(); w_mo.close(); w_az.close(); w_tp.close(); w_tsc.close(); w_tf.close(); w_rs.close()

# matches (sorted by league, season, kickoff, id)
ki = M_COLS.index("kickoff_utc")
mrows.sort(key=lambda r: (str(r[0][1]), str(r[0][3]), str(r[0][ki]), int(r[0][0]) if str(r[0][0]).isdigit() else 0))
w_m = TableWriter(DATA, "fotmob_matches", M_COLS + PROV_COLS + M_EXTRA)
for r, _ in mrows:
    w_m.write(r)
w_m.close()

# player stats wide table (second stage: header = base + stat columns in first-seen order, value then _total)
ps_cols = []
for c in STAT_ORDER:
    ps_cols.append(c)
    if STAT_INFO[c].get("has_total"):
        ps_cols.append(c + "_total")
assert not [c for c in ps_cols if is_banned(c)]
w_ps = TableWriter(DATA, "fotmob_player_stats", PS_BASE + ps_cols + PROV_COLS)
nb = len(PS_BASE)
with gzip.open(DATA_TMP, "rt", encoding="utf-8") as f:
    for line in f:
        a, b = line.rstrip("\n").split("\t", 1)
        row = json.loads(a)
        flat = json.loads(b)
        w_ps.write(row[:nb] + [s(flat.get(c)) for c in ps_cols] + row[nb:])
w_ps.close()
os.remove(DATA_TMP)

# stat column dictionary
with open(os.path.join(DATA, "_fotmob_player_stat_columns.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["column", "stat_key_as_recorded", "stat_title", "first_group", "value_type", "player_rows_with_value"])
    for c in ps_cols:
        base_c = c[:-6] if c.endswith("_total") and c[:-6] in STAT_INFO else c
        i = STAT_INFO[base_c]
        w.writerow([c, ("" if i["stat_key"] is None else i["stat_key"]) if base_c == c else i["stat_key"], i["title"] + (" (total / denominator)" if base_c != c else ""),
                    i["group"], i["type"], ps_cols_seen[c]])

# ----------------------------------------------------------------------------------------------- checks / coverage
chk("match_files_on_disk_at_start", "all", n_files, "www.fotmob.com_match_*.clean.gz")
chk("match_files_unreadable_or_truncated_skipped", "all", len(unreadable), "; ".join(f"{a}: {b}" for a, b in unreadable[:15]))
chk("match_files_without_pageprops_skipped", "all", len(no_next), "; ".join(f"{a}: {b}" for a, b in no_next[:15]))
chk("matches_dropped_after_cutoff_" + CUTOFF, "all", dropped_cut, "kickoff date later than the cutoff")
chk("matches_parsed_rows_in_fotmob_matches", "all", cnt["parsed"], "")
chk("files_without_receipt_row", "all", no_receipt, "url reconstructed, retrieved_at empty")
chk("file_id_differs_from_general_matchId", "all", cnt["file_id_differs_from_general_matchId"], "")
dup = [k for k, v in seen_ids.items() if v > 1]
chk("match_ids_unique", "all", "yes" if not dup else "NO", f"{len(seen_ids)} distinct match ids over {sum(seen_ids.values())} readable pages; duplicates {dup[:10]}")
chk("matches_fetched_but_not_in_any_list_page", "all", len(unlisted_ids), ",".join(unlisted_ids[:15]))
for k in ("score_vs_goal_events_checked", "score_vs_goal_events_mismatch", "score_vs_goal_events_not_checkable_no_events",
          "player_goals_vs_team_goals_checked", "player_goals_equal_team_score", "player_goals_plus_opposition_own_goals_equal_team_score",
          "lineup_team_sides_checked", "lineup_team_sides_not_11_starters"):
    chk(k, "all", sumcheck[k], "")
chk("player_stat_value_conflicts_between_groups", "all", ps_conflicts, "same stat key in two groups with different value/total (first kept)")
chk("event_types_tabled", "all", sum(v for k, v in ev_type_kept.items() if not str(k).startswith("marker:")), ", ".join(f"{k}={v}" for k, v in ev_type_kept.most_common() if not str(k).startswith("marker:")))
chk("event_types_not_tabled", "all", sum(ev_type_skipped.values()), ", ".join(f"{k}={v}" for k, v in ev_type_skipped.most_common()))
# ---- extra-field checks (12 Dec 2026)
_ix = {c: M_COLS.index(c) for c in ("match_id", "home_team_id", "away_team_id", "home_score", "away_score")}
_byid = {r[0][_ix["match_id"]]: r[0] for r in mrows}
for (mid_, lm_, hid, hsc, aid, asc) in x_form_links:
    r = _byid.get(lm_)
    if r is None:
        x_cnt["team_form_linked_match_not_in_our_tables"] += 1
        continue
    x_cnt["team_form_linked_match_found"] += 1
    if not (str(r[_ix["home_team_id"]]) == str(hid) and str(r[_ix["away_team_id"]]) == str(aid) and str(r[_ix["home_score"]]) == str(hsc) and str(r[_ix["away_score"]]) == str(asc)):
        x_cnt["team_form_linked_match_score_or_teams_differ"] += 1
        mismatches.append(("team_form_vs_own_match_row", mid_, "", "", f"form says {hid} {hsc}-{asc} {aid}; match {lm_} row says {r[_ix['home_team_id']]} {r[_ix['home_score']]}-{r[_ix['away_score']]} {r[_ix['away_team_id']]}"))
for k_ in sorted(x_cnt):
    chk("extra1212_" + k_, "all", x_cnt[k_], "")
chk("extra1212_event_markers_tabled", "all", sum(v for k, v in ev_type_kept.items() if str(k).startswith("marker:")), ", ".join(f"{k}={v}" for k, v in ev_type_kept.items() if str(k).startswith("marker:")))

# banned-name report
hits = collections.Counter()
for k, v in raw_key_counter.items():
    if is_banned(k):
        hits[k] = v
chk("banned_key_names_found_in_pages", "all", len(hits), "; ".join(f"{k} ({v} pages)" for k, v in hits.most_common(40)) + " -- not read, not tabled")
chk("banned_stat_keys_or_titles_hit_in_tabled_sections", "all", sum(banned_stat_hits.values()), "; ".join(f"{a}:{b}/{c} x{v}" for (a, b, c), v in banned_stat_hits.items()) + " -- skipped")
chk("banned_column_names_in_output_tables", "all", 0, "headers asserted clean (extract_common.banned + market value/poll/insight/predict/fantasy/betting/odds/bookmaker)")

cov_rows = []
for L in LISTS:
    k = (L["league_id"], L["season"])
    c = per_ls[k]
    ids_cut = L["ids_cut"]
    cov_rows.append([L["league_id"], L["league"], L["season"], L["file"], L["listed"], L["fin"], L["fin_cut"], L["dropped_after"], L["cancelled"],
                     c["fetched_parsed_files"] + c["dropped_after_cutoff"] + c["unreadable"] + c["no_pageprops"],
                     c["unreadable"] + c["no_pageprops"], c["parsed_rows"], max(0, L["fin_cut"] - (c["fetched_parsed_files"] + c["unreadable"] + c["no_pageprops"])),
                     c["no_team_stats"], c["no_player_stats"], c["no_lineups"], c["no_events"], c["no_shots"], c["no_stats_at_all"],
                     c["cancelled_awarded_or_unfinished"]])
unl = [(k, v) for k, v in per_ls.items() if k not in {(L["league_id"], L["season"]) for L in LISTS} and v["parsed_rows"]]
for k, v in unl:
    cov_rows.append([k[0], "(not in any list page)", k[1], "", "", "", "", "", "", v["fetched_parsed_files"], v["unreadable"] + v["no_pageprops"], v["parsed_rows"], "",
                     v["no_team_stats"], v["no_player_stats"], v["no_lineups"], v["no_events"], v["no_shots"], v["no_stats_at_all"], v["cancelled_awarded_or_unfinished"]])
COV_H = ["league_id", "league", "season", "list_page_file", "listed_matches", "listed_finished", "listed_finished_on_or_before_cutoff", "listed_finished_after_cutoff",
         "listed_cancelled", "match_files_found", "match_files_unreadable", "parsed_into_matches_table", "listed_target_not_yet_fetched",
         "parsed_without_team_stats", "parsed_without_player_stats", "parsed_without_lineups", "parsed_without_goal_card_sub_events",
         "parsed_without_shots", "parsed_without_any_stats", "cancelled_awarded_or_unfinished"]
with open(os.path.join(DATA, "_fotmob_coverage_by_league_season.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(COV_H)
    w.writerows(sorted(cov_rows, key=lambda r: (str(r[1]), str(r[2]))))
tot = lambda i: sum(int(r[i] or 0) for r in cov_rows if str(r[i]) != "")
chk("listed_matches_all_list_pages", "all", tot(4), "")
chk("listed_finished_on_or_before_cutoff", "all", tot(6), "the downloader's target set")
chk("match_files_found", "all", tot(9), "")
chk("parsed_into_matches_table", "all", tot(11), "")
chk("listed_target_not_yet_fetched", "all", tot(12), "download still running")
chk("parsed_without_team_stats", "all", tot(13), "")
chk("parsed_without_player_stats", "all", tot(14), "")
chk("parsed_without_lineups", "all", tot(15), "")
chk("parsed_without_any_stats", "all", tot(18), "no team stats and no player stats")
with open(os.path.join(DATA, "_fotmob_checks.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["check", "scope", "value", "detail"])
    w.writerows(checks)
with open(os.path.join(DATA, "_fotmob_check_mismatches.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["check", "match_id", "league", "season", "detail"])
    w.writerows(mismatches)

print("\n=== checks ===")
for c_ in checks:
    print(f"{c_[0]} [{c_[1]}] = {c_[2]}  {str(c_[3])[:300]}")
print(f"mismatch rows: {len(mismatches)} (data/_fotmob_check_mismatches.csv): " + str(collections.Counter(m[0] for m in mismatches)))
print("\n=== coverage by league/season ===")
print("\t".join(["league", "season", "listed", "fin<=cut", "found", "parsed", "not_fetched", "no_ts", "no_ps", "no_lu", "no_ev", "no_any"]))
for r in sorted(cov_rows, key=lambda r: (str(r[1]), str(r[2]))):
    print("\t".join(str(x) for x in (r[1], r[2], r[4], r[6], r[9], r[11], r[12], r[13], r[14], r[15], r[16], r[18])))
print("\n=== output files ===")
for p in sorted(glob.glob(os.path.join(DATA, "fotmob_*")) + glob.glob(os.path.join(DATA, "_fotmob_*"))):
    print(f"{os.path.basename(p)}\t{os.path.getsize(p) / 1e6:.2f} MB")
print(f"runtime {time.time() - T0:.0f} s")
