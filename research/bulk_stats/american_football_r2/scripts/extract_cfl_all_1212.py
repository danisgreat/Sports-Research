#!/usr/bin/env python3
"""CFL per-player game logs for ALL players whose stats.cfl.ca pages are saved (gap fill 12 Dec 2026; source_type=original, robots ALLOWED).
Offline. Reads raw/cfl_stats_1210 (player pages from the 2026 lists + the 2021-2025 category lists fetched by dl_cfl_back_1212.py / dl_cfl_back2_1212.py).
Existing tables are NOT changed. New tables in data/:
  cfl_player_game_logs_2021_2026_all   one row per player x fixture, seasons 2021..2026 (the pages list whole careers; earlier seasons are dropped here), same
                                       layout as cfl_player_game_logs_2026 (stat columns = source keys in snake_case, empty where the CFL recorded none)
  cfl_players_all                      bio row per saved player page (same columns as cfl_players_2026 minus the 2026-list columns) + seasons_listed
  cfl_player_lists_2021_2026           (player_id, season, category slug, team) from every saved category list page
  cfl_game_coverage_2021_2026          per season: fixtures with at least one player line, players, rows
Run: cd american_football_r2 && python3 -I scripts/extract_cfl_all_1212.py"""
import glob, gzip, json, os, re, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import extract_common as ec
ec.PART_LIMIT = 30_000_000
import importlib.util
spec = importlib.util.spec_from_file_location("e26", os.path.join(HERE, "extract_cfl_2026.py")); e26 = importlib.util.module_from_spec(spec); spec.loader.exec_module(e26)
ROOT = os.path.dirname(HERE); RAW = os.path.join(ROOT, "raw"); DATA = os.path.join(ROOT, "data"); PL = os.path.join(RAW, "cfl_stats_1210")
CUT = ec.CUTOFF
snake, nuxt_data, rd = e26.snake, e26.nuxt_data, e26.rd
prec = ec.load_receipts(PL)
# ---- lists ----
LST = []
for f in sorted(glob.glob(os.path.join(PL, "stats.cfl.ca_stats_players_*_20[0-9][0-9].gz"))):
    m = re.search(r"players_(.+)_(20\d\d)\.gz", os.path.basename(f)); cat, season = m.group(1), m.group(2)
    data = nuxt_data(rd(f)); url, ret = prec.get("raw/cfl_stats_1210/" + os.path.basename(f), ("", ""))
    for k, v in data.items():
        if k.startswith("player-stats-") and isinstance(v, list):
            for p in v:
                if p.get("player_id") is not None:
                    LST.append([p["player_id"], season, cat, p.get("team_id"), p.get("team"), "raw/cfl_stats_1210/" + os.path.basename(f), url, ret])
ec.write_table(DATA, "cfl_player_lists_2021_2026", ["player_id", "season", "category", "team_id", "team", "source_file", "source_url", "retrieved_at"], LST)
listed = collections.defaultdict(set)
for r in LST: listed[r[0]].add(r[1])
# ---- pages ----
P, GL, defs, cols, chk = [], [], collections.OrderedDict(), collections.OrderedDict(), collections.Counter()
BASE = ["player_id", "fixture_id", "season", "season_id", "week", "start_at", "team_id", "team_abbreviation", "opponent_team_id", "opponent_team_abbreviation"]
for f in sorted(glob.glob(os.path.join(PL, "stats.cfl.ca_stats_player_[0-9]*.gz"))):
    bn = os.path.basename(f); pid = int(re.search(r"player_(\d+)\.gz", bn).group(1))
    url, ret = prec.get("raw/cfl_stats_1210/" + bn, ("", ""))
    try: data = nuxt_data(rd(f))
    except Exception: chk["unparsable_page"] += 1; continue
    bio = [v for v in data.values() if isinstance(v, dict) and "firstname" in v and "birthdate" in v]
    gl = [v for v in data.values() if isinstance(v, dict) and "fixtures" in v]
    sd = [v for v in data.values() if isinstance(v, list) and v and isinstance(v[0], dict) and "stat_key" in v[0]]
    if len(bio) != 1 or len(gl) != 1: chk["page_structure_unexpected"] += 1; continue
    b, g = bio[0], gl[0]
    for d in (sd[0] if sd else []): defs.setdefault(d["stat_key"], d)
    n = 0
    for x in g["fixtures"]:
        if not (2021 <= int(x.get("season") or 0) <= 2026): continue
        if (x.get("start_at") or "")[:10] > CUT: chk["rows_after_cutoff"] += 1; continue
        st = x.get("stats") or {}
        stats = {snake("stats_record_id" if k == "id" else k): v for k, v in st.items() if not ec.banned(snake(k))}
        for k in stats: cols.setdefault(k, 1)
        GL.append((x["season"], pid, x.get("start_at") or "", x.get("fixture_id"), [pid, x.get("fixture_id"), x.get("season"), x.get("season_id"), x.get("week"), x.get("start_at"), x.get("team_id"),
                   x.get("team_abbreviation"), x.get("opponent_team_id"), x.get("opponent_team_abbreviation")], stats, ("raw/cfl_stats_1210/" + bn, url, ret)))
        n += 1
    P.append([b["ID"], b.get("firstname"), b.get("middlenames"), b.get("lastname"), b.get("position"), b.get("jersey_no"), b.get("height_ft"), b.get("height_in"), b.get("weight_lbs"),
              b.get("birthdate"), b.get("birthplace"), b.get("nationality"), b.get("college_id"), b.get("draft_year"), b.get("draft_round"), b.get("draft_overall_pick"), b.get("draft_team"),
              b.get("eligibility"), b.get("veteran_status"), ";".join(sorted(listed.get(pid, []))), n, "raw/cfl_stats_1210/" + bn, url, ret])
ec.write_table(DATA, "cfl_players_all", ["player_id", "firstname", "middlenames", "lastname", "position", "jersey_no", "height_ft", "height_in", "weight_lbs", "birthdate", "birthplace", "nationality",
               "college_id", "draft_year", "draft_round", "draft_overall_pick", "draft_team", "eligibility", "veteran_status", "seasons_listed", "game_log_rows_2021_2026", "source_file", "source_url", "retrieved_at"],
               [[ec.s(v) for v in r] for r in sorted(P)])
GL.sort(key=lambda t: (t[0], t[1], t[2], t[3]))
hdr = BASE + list(cols) + ["source_file", "source_url", "retrieved_at"]
rows = [[ec.s(v) for v in t[4]] + [ec.s(t[5].get(k)) for k in cols] + list(t[6]) for t in GL]
ec.write_table(DATA, "cfl_player_game_logs_2021_2026_all", hdr, rows)
cov = collections.defaultdict(lambda: [set(), set(), 0])
for t in GL: c = cov[t[0]]; c[0].add(t[3]); c[1].add(t[1]); c[2] += 1
ec.write_table(DATA, "cfl_game_coverage_2021_2026", ["season", "fixtures_with_player_lines", "players", "rows"], [[s, len(c[0]), len(c[1]), c[2]] for s, c in sorted(cov.items())])
print("players", len(P), "game-log rows", len(GL), dict(chk)); [print(s, len(c[0]), "fixtures", len(c[1]), "players", c[2], "rows") for s, c in sorted(cov.items())]
