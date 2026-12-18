"""Raw files -> matches.csv for the American football and baseball gap fill (deterministic).

Run: python3 -I normalize.py     (needs pandas, pyarrow, pyreadr; reads only the private raw folder)
Writes matches.csv and undated.csv to the private folder and coverage.csv, conflicts.csv,
crosscheck_summary.csv and still_open.csv next to this script.
No odds, spreads, lines or salaries are read into the output: only ids, dates, teams, scores and stage.
"""
import glob
import json
import re
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PRIV = Path.home() / "sports_private_data/audit_20261217/gap_fill/gridiron_baseball"
RAW = PRIV / "raw"
START, END = "2011-12-16", "2026-12-15"
COLS = "scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref".split(",")
AF, BB = "American Football", "Baseball"
ALLY = list(range(2011, 2027))
# Gap scope-years copied from GAPS.csv (17 Dec 2026): only these calendar years are written.
GAPS = {
    "American Football/CFL": list(range(2011, 2021)),
    "American Football/MEAC/SWAC Challenge": ALLY,
    "American Football/NCAA FBS": list(range(2011, 2021)),
    "American Football/NCAA FCS": list(range(2011, 2021)),
    "American Football/NFL Preseason": list(range(2011, 2025)),
    "Baseball/CPBL": list(range(2011, 2021)) + [2026],
    "Baseball/KBO": list(range(2011, 2021)),
    "Baseball/MLB": [2011],
    "Baseball/Mexico LMB": [y for y in ALLY if y != 2021],
    "Baseball/NPB": list(range(2011, 2021)),
    "Baseball/Triple-A Pacific Coast League": ALLY,
}
# Honest reasons for scope-years that end up with no rows (written to still_open.csv).
REASONS = {
    ("American Football/CFL", 2011): "OUT_OF_WINDOW: the 2011 season ended 27 Nov 2011, before the window opens on 16 Dec 2011",
    ("American Football/CFL", 2012): "NO_GITHUB_HOSTED_SOURCE: no dated 2012 CFL results file found on GitHub (searched repositories and code)",
    ("American Football/CFL", 2020): "COMPETITION_NOT_HELD: 2020 CFL season cancelled",
    ("American Football/MEAC/SWAC Challenge", 2011): "OUT_OF_WINDOW: played 4 Sep 2011 (row exists in espn_cfb_sched), before the window opens",
    ("American Football/MEAC/SWAC Challenge", 2020): "COMPETITION_NOT_HELD: 2020 game cancelled (from memory, not from a source file); no labelled row in either schedule table",
    ("American Football/NCAA FCS", 2011): "SOURCE_GAP: espn_cfb_sched has no FCS playoff rows for the 2011 season (semi-finals 16-17 Dec 2011), the only FCS games inside the window that year",
    ("American Football/NFL Preseason", 2011): "OUT_OF_WINDOW: 2011 preseason was played in Aug-Sep 2011, before the window opens",
    ("American Football/NFL Preseason", 2013): "SOURCE_HAS_NO_SCORES: ngs_sched lists the 65 preseason games of 2013 but both score fields are empty",
    ("American Football/NFL Preseason", 2020): "COMPETITION_NOT_HELD: no 2020 preseason (ngs_sched has no PRE rows for 2020)",
    ("Baseball/KBO", 2011): "OUT_OF_WINDOW: 2011 season ended in Oct 2011, before the window opens",
    ("Baseball/NPB", 2011): "OUT_OF_WINDOW: 2011 season ended in Nov 2011, before the window opens",
    ("Baseball/MLB", 2011): "OUT_OF_WINDOW: no MLB game is played between 16 and 31 Dec 2011",
    ("Baseball/Mexico LMB", 2011): "OUT_OF_WINDOW: 2011 season ended in Aug 2011, before the window opens",
    ("Baseball/Mexico LMB", 2020): "COMPETITION_NOT_HELD: 2020 season cancelled; armstjc_milb has no 2020 Triple-A schedule file",
    ("Baseball/Triple-A Pacific Coast League", 2011): "OUT_OF_WINDOW: 2011 season ended in Sep 2011, before the window opens",
    ("Baseball/Triple-A Pacific Coast League", 2020): "COMPETITION_NOT_HELD: 2020 minor league season cancelled; no 2020 file in the source release",
}
for _y in (2012, 2013, 2014, 2015, 2016, 2018, 2023):
    REASONS[("American Football/MEAC/SWAC Challenge", _y)] = (
        "SOURCE_NOT_LABELLED: neither college schedule table carries a MEAC/SWAC Challenge note for this year; "
        "the game was not picked out by guessing teams or dates")
for _y in (2022, 2023, 2024):
    REASONS[("Baseball/Mexico LMB", _y)] = (
        "NO_GITHUB_HOSTED_SOURCE: the Triple-A schedule release stops carrying the Mexican League after 2019; "
        "no other dated LMB results file for this year found on GitHub")
for _y in range(2011, 2021):
    REASONS[("Baseball/CPBL", _y)] = (
        "NO_GITHUB_HOSTED_SOURCE: only season totals (ldkrsi/cpbl-opendata standings and player lines) found for these "
        "years, no dated game results" if _y > 2011 else
        "OUT_OF_WINDOW: 2011 season ended in Oct 2011; and no dated game file found anyway")

rows, undated, conflicts, xsum = [], [], [], []


def add(scope, sport, season, date, home, away, hs, as_, neutral, stage, endpoint, sid, ref):
    if not (isinstance(home, str) and isinstance(away, str) and home.strip() and away.strip()):
        raise ValueError(f"unnamed side in {sid}: {ref}")
    rows.append([scope, sport, str(season), date, str(home).strip(), str(away).strip(), int(hs), int(as_),
                 neutral, stage, endpoint, sid, ref])


def conflict(scope, date, home, away, sa, va, sb, vb, kind, note=""):
    conflicts.append([scope, date, home, away, sa, va, sb, vb, kind, note])


# ---------------------------------------------------------------- college football (FBS, FCS, MEAC/SWAC)
def college():
    e = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(RAW / "espn_cfb_sched/cfb/cfb_schedules/parquet/*.parquet")))],
                  ignore_index=True)
    c = pd.concat([pd.read_csv(f, low_memory=False) for f in sorted(glob.glob(str(RAW / "cfbd_sched/schedules/csv/*.csv")))],
                  ignore_index=True)
    ts = pd.to_datetime(e.start_date, utc=True, format="ISO8601")
    e["date"] = ts.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    stage_map = {"regular": "REG", "postseason": "POST", "spring_regular": "REG_SPRING", "spring_postseason": "POST_SPRING"}
    skipped = {"not_completed": 0, "no_score": 0, "zero_zero": 0, "offseason_allstar": 0, "cancelled_or_postponed": 0}
    for r in e.itertuples(index=False):
        if r.season_type not in stage_map:
            skipped["offseason_allstar"] += 1
            continue
        if r.status in ("STATUS_CANCELED", "STATUS_POSTPONED"):
            skipped["cancelled_or_postponed"] += 1
            continue
        if not bool(r.completed):
            skipped["not_completed"] += 1
            continue
        if pd.isna(r.home_points) or pd.isna(r.away_points):
            skipped["no_score"] += 1
            continue
        if r.home_points == 0 and r.away_points == 0:
            skipped["zero_zero"] += 1
            continue
        hd = r.home_division if isinstance(r.home_division, str) else ""
        ad = r.away_division if isinstance(r.away_division, str) else ""
        note = r.notes if isinstance(r.notes, str) else ""
        neutral = "" if pd.isna(r.neutral_site) else str(int(bool(r.neutral_site)))
        ref = f"game_id={r.game_id} | start_date_utc={r.start_date} | divisions={hd or '?'}/{ad or '?'}" + (f" | notes={note}" if note else "")
        scopes = []
        if "fbs" in (hd, ad):
            scopes.append("American Football/NCAA FBS")
        elif "fcs" in (hd, ad):
            scopes.append("American Football/NCAA FCS")
        if re.search(r"MEAC/SWAC CHALLENGE", note, re.I):
            scopes.append("American Football/MEAC/SWAC Challenge")
        for s in scopes:
            add(s, AF, r.season, r.date, r.home_team, r.away_team, r.home_points, r.away_points, neutral,
                stage_map[r.season_type], "FINAL_INCL_OT", "espn_cfb_sched", ref)
    xsum.append(["espn_cfb_sched", "skipped_rows", json.dumps(skipped)])
    # cross-check against the CFBD table on game_id
    m = e.merge(c, on="game_id", suffixes=("_e", "_c"))
    both = m[m.home_points_e.notna() & m.home_points_c.notna()]
    bad = both[(both.home_points_e != both.home_points_c) | (both.away_points_e != both.away_points_c)]
    swapped = both[(both.home_team_e != both.home_team_c)]
    for r in bad.itertuples(index=False):
        conflict("American Football/NCAA (college)", r.date, r.home_team_e, r.away_team_e, "espn_cfb_sched",
                 f"{int(r.home_points_e)}-{int(r.away_points_e)}", "cfbd_sched", f"{int(r.home_points_c)}-{int(r.away_points_c)}",
                 "SCORE", f"game_id={r.game_id}; season {r.season_e}; no third source, no winner picked")
    xsum.append(["espn_cfb_sched vs cfbd_sched", "games_in_both_with_scores", len(both)])
    xsum.append(["espn_cfb_sched vs cfbd_sched", "score_disagreements", len(bad)])
    xsum.append(["espn_cfb_sched vs cfbd_sched", "home_team_name_differs", len(swapped)])
    xsum.append(["espn_cfb_sched vs cfbd_sched", "start_date_differs", int((m.start_date_e != m.start_date_c).sum())])
    xsum.append(["espn_cfb_sched vs cfbd_sched", "cfbd_game_ids_missing_from_espn_table", int((~c.game_id.isin(e.game_id)).sum())])


# ---------------------------------------------------------------- NFL preseason
def nfl_pre():
    n = pd.concat([pd.read_csv(f, dtype=str) for f in sorted(glob.glob(str(RAW / "ngs_sched/ngs/schedules/csv/*.csv")))],
                  ignore_index=True)
    p = n[n.season_type == "PRE"]
    noscore = noname = zero = 0
    for r in p.itertuples(index=False):
        if not (isinstance(r.home_score, str) and isinstance(r.visitor_score, str)):
            noscore += 1
            continue
        if not (isinstance(r.home_display_name, str) and isinstance(r.visitor_display_name, str)):
            noname += 1  # 2014 Hall of Fame game: scores present, both team fields empty -> not written, not guessed
            continue
        if r.home_score == "0" and r.visitor_score == "0":
            zero += 1  # 2016 Hall of Fame game is listed FINAL 0-0; a 0-0 football final is treated as not played
            continue
        mm, dd, yy = r.game_date.split("/")
        stage = "PRE_HOF" if r.week_name_abbr == "HOF" else f"PRE_{r.week_name_abbr}"
        add("American Football/NFL Preseason", AF, r.season, f"{yy}-{mm}-{dd}", r.home_display_name, r.visitor_display_name,
            r.home_score, r.visitor_score, "", stage, "FINAL_INCL_OT", "ngs_sched",
            f"game_id={r.game_id} | phase={r.phase if isinstance(r.phase, str) else ''}")
    xsum.append(["ngs_sched", "preseason_rows_without_scores", noscore])
    xsum.append(["ngs_sched", "preseason_rows_with_scores_but_no_team_names", noname])
    xsum.append(["ngs_sched", "preseason_rows_final_0_0_left_out", zero])


# ---------------------------------------------------------------- CFL
def cfl():
    d = pd.read_csv(RAW / "daattali_cfl/cfl/data/cfl_games_trim.csv", dtype=str)
    pre = 0
    for r in d.itertuples(index=False):
        if r.game_status != "Final":
            continue
        if r.week_name.startswith("Pre-Season"):
            pre += 1
            continue
        hs = sum(int(x) for x in (r.home_score1, r.home_score2, r.home_score3, r.home_score4, r.home_scoreOT) if isinstance(x, str) and x.isdigit())
        as_ = sum(int(x) for x in (r.away_score1, r.away_score2, r.away_score3, r.away_score4, r.away_scoreOT) if isinstance(x, str) and x.isdigit())
        wk = r.week_name
        stage = "FINAL" if wk.startswith("Grey Cup") else "PLAYOFF_DIV_SEMI" if "Semi" in wk else "PLAYOFF_DIV_FINAL" if "Finals" in wk else "REG"
        add("American Football/CFL", AF, r.game_date[:4], r.game_date[:10], r.home_team, r.away_team, hs, as_, "", stage,
            "FINAL_INCL_OT", "daattali_cfl", f"id={r.id} | {wk} | score = sum of quarter and OT columns")
    xsum.append(["daattali_cfl", "preseason_rows_left_out", pre])
    j = json.load(open(RAW / "cq_cfl/data/cache/cfl_games_2016-26.json"))
    for i, g in enumerate(j["games"]):
        add("American Football/CFL", AF, g["season"], g["date"], g["home"], g["away"], g["hs"], g["as"], "", "",
            "UNKNOWN_OT", "cq_cfl", f"row={i} | stage not given by source (81 per season = regular season size)")


# ---------------------------------------------------------------- KBO / NPB (dentearl)
def asia(lg, scope):
    sid = f"dentearl_{lg}"
    for f in sorted(glob.glob(str(RAW / f"{sid}/data/{lg}/20??.json"))):
        j = json.load(open(f))
        for g in j["games"]:
            st = g["status"]["detailedState"]
            h, a = g["teams"]["home"], g["teams"]["away"]
            if st != "Final" or h.get("score") is None or a.get("score") is None:
                continue
            stage = "POST" if g.get("isPostseason") else "REG"
            add(scope, BB, j["season"], g["officialDate"], h["team"]["name"], a["team"]["name"], h["score"], a["score"], "",
                stage, "FINAL_INCL_EXTRA", sid, f"gamePk={g['gamePk']}" + (" | tie" if g.get("isTie") else ""))


def npb_crosscheck():
    a = pd.concat([pd.read_csv(f, dtype=str) for f in sorted(glob.glob(str(RAW / "armstjc_npb/schedules/*.csv")))], ignore_index=True)
    a = a[a.game_kind_id.isin(["1", "2", "26"]) & a.home_score.notna() & a.away_score.notna()]
    und = a[(a.home_team_name_en == "undecided") | (a.away_team_name_en == "undecided")]
    a = a.drop(und.index)
    undset = {}
    for r in und.itertuples(index=False):
        undset.setdefault((r.game_date[:10], int(r.home_score), int(r.away_score)), 0)
        undset[(r.game_date[:10], int(r.home_score), int(r.away_score))] += 1
    nick = lambda s: re.sub(r"[^a-z]", "", s.lower())
    amap = {(r.game_date[:10], nick(r.home_team_name_en), nick(r.away_team_name_en)): (int(r.home_score), int(r.away_score))
            for r in a.itertuples(index=False)}
    d = [r for r in rows if r[11] == "dentearl_npb" and "2018" <= r[3][:4] <= "2020"]
    full = {"carp": "hiroshimatoyocarp", "dragons": "chunichidragons", "swallows": "tokyoyakultswallows", "giants": "yomiurigiants",
            "baystars": "yokohamadenabaystars", "buffaloes": "orixbuffaloes", "hawks": "fukuokasoftbankhawks",
            "lions": "saitamaseibulions", "fighters": "hokkaidonipponhamfighters", "marines": "chibalottemarines",
            "tigers": "hanshintigers", "goldeneagles": "tohokurakutengoldeneagles"}
    inv = {v: k for k, v in full.items()}
    seen, agree, miss, undok = set(), 0, 0, 0
    for r in d:
        k = (r[3], inv[nick(r[4])], inv[nick(r[5])])
        seen.add(k)
        if k not in amap and undset.get((r[3], r[6], r[7]), 0) > 0:
            undset[(r[3], r[6], r[7])] -= 1
            undok += 1
        elif k not in amap:
            miss += 1
            conflict("Baseball/NPB", r[3], r[4], r[5], "dentearl_npb", f"{r[6]}-{r[7]}", "armstjc_npb", "", "MISSING_IN_B", r[12])
        elif amap[k] != (r[6], r[7]):
            conflict("Baseball/NPB", r[3], r[4], r[5], "dentearl_npb", f"{r[6]}-{r[7]}", "armstjc_npb",
                     f"{amap[k][0]}-{amap[k][1]}", "SCORE", r[12] + "; no third source, no winner picked")
        else:
            agree += 1
    extra = [k for k in amap if k not in seen]
    for k in sorted(extra):
        conflict("Baseball/NPB", k[0], k[1], k[2], "dentearl_npb", "", "armstjc_npb", f"{amap[k][0]}-{amap[k][1]}", "MISSING_IN_A",
                 "regular-season kind 1/2/26 game in armstjc_npb with no dentearl row on that date")
    xsum.append(["dentearl_npb vs armstjc_npb 2018-2020", "agree", agree])
    xsum.append(["dentearl_npb vs armstjc_npb 2018-2020", "agree_on_date_and_score_but_armstjc_team_names_are_undecided", undok])
    xsum.append(["dentearl_npb vs armstjc_npb 2018-2020", "in_dentearl_only", miss])
    xsum.append(["dentearl_npb vs armstjc_npb 2018-2020", "in_armstjc_only", len(extra)])


# ---------------------------------------------------------------- Triple-A (PCL) and Mexican League 2012-2019 (armstjc_milb)
def milb():
    stage_map = {"R": "REG", "F": "PLAYOFF", "D": "PLAYOFF", "L": "PLAYOFF", "W": "FINAL"}
    base = RAW / "armstjc_milb"
    counts = {}
    for f in sorted(glob.glob(str(base / "release_schedule/*_aaa_schedule.csv"))):
        y = Path(f).name[:4]
        tf = base / f"release_teams/{y}_teams.csv"
        if not tf.exists():
            xsum.append(["armstjc_milb", f"no_teams_file_{y}", 1])
            continue
        t = pd.read_csv(tf, low_memory=False)
        lg = dict(zip(t.team_id, t.league_name))
        d = pd.read_csv(f, low_memory=False)
        for r in d.itertuples(index=False):
            hl, al = lg.get(r.teams_home_team_id), lg.get(r.teams_away_team_id)
            pcl = ("Pacific Coast League", "Triple-A West")
            if r.game_type not in stage_map:
                continue
            if hl in pcl and al in pcl:
                scope, stage = "Baseball/Triple-A Pacific Coast League", stage_map[r.game_type]
            elif r.game_type == "R" and (hl in pcl) != (al in pcl) and {hl, al} <= set(pcl) | {"International League", "Triple-A East"}:
                scope, stage = "Baseball/Triple-A Pacific Coast League", "REG_INTERLEAGUE"
            elif hl == "Mexican League" and al == "Mexican League":
                scope, stage = "Baseball/Mexico LMB", stage_map[r.game_type]
            else:
                continue
            k = (scope, y, r.status_detailed_state)
            counts[k] = counts.get(k, 0) + 1
            if r.status_coded_game_state != "F" or pd.isna(r.teams_home_score) or pd.isna(r.teams_away_score):
                continue
            ref = f"gamePk={r.game_pk} | game_type={r.game_type} | leagues={hl}/{al} | state={r.status_detailed_state}"
            if r.double_header != "N":
                ref += f" | doubleheader={r.double_header} game_number={r.game_number}"
            add(scope, BB, r.season, r.official_date, r.teams_home_team_name, r.teams_away_team_name, r.teams_home_score,
                r.teams_away_score, "", stage, "FINAL_INCL_EXTRA", "armstjc_milb", ref)
    notfinal = {}
    for (scope, y, st), n in counts.items():
        if not st.startswith(("Final", "Completed")):
            notfinal[st] = notfinal.get(st, 0) + n
    xsum.append(["armstjc_milb", "rows_not_final_left_out", json.dumps(notfinal, sort_keys=True)])


# ---------------------------------------------------------------- Mexican League 2025-2026 (pickgold) with axelmora cross-check
def lmb_recent():
    keep = ["game_id", "date", "season", "home_team", "away_team", "home_runs_total", "away_runs_total", "status_completed",
            "status_description"]  # odds / moneyline / closing columns are never loaded
    p = pd.read_csv(RAW / "pickgold_lmb/src/data/lmb/raw/lmb_advanced_history.csv", usecols=keep, low_memory=False)
    not_lmb = {"SF", "ZS", "ZN", "Mexico National Team", "LMB All-Stars"}
    left = {"not_statsapi_id_winter_rows": 0, "exhibition_or_allstar": 0, "before_opening_day": 0, "not_final": 0}
    opening = {2025: "2025-04-17", 2026: "2026-04-16"}  # first date in the axelmora regular-season logs of each year
    pk = {}
    for r in p.itertuples(index=False):
        if len(str(r.game_id)) < 6:
            left["not_statsapi_id_winter_rows"] += 1
            continue
        if r.home_team in not_lmb or r.away_team in not_lmb:
            left["exhibition_or_allstar"] += 1
            continue
        if r.date < opening[int(r.season)]:
            left["before_opening_day"] += 1
            continue
        if r.status_description not in ("Final", "Completed Early") or pd.isna(r.home_runs_total):
            left["not_final"] += 1
            continue
        add("Baseball/Mexico LMB", BB, r.season, r.date, r.home_team, r.away_team, r.home_runs_total, r.away_runs_total, "", "",
            "FINAL_INCL_EXTRA", "pickgold_lmb", f"gamePk={r.game_id} | state={r.status_description} | regular/playoff not marked by source")
        pk[int(r.game_id)] = (r.date, int(r.home_runs_total), int(r.away_runs_total), r.home_team, r.away_team)
    xsum.append(["pickgold_lmb", "rows_left_out", json.dumps(left)])
    import pyreadr
    agree = miss = n = 0
    for f in ("logs_2025", "game_logs"):
        a = pyreadr.read_r(str(RAW / f"axelmora_lmb/cache/{f}.rds"))[None]
        for r in a.itertuples(index=False):
            m = re.search(r"gameday/(\d+)/", str(r[9]))
            if not m or pd.isna(r[2]) or pd.isna(r[4]):
                continue
            n += 1
            g = int(m.group(1))
            if g not in pk:
                miss += 1
                conflict("Baseball/Mexico LMB", str(r[0]), re.sub(r" \(.*", "", r[3]), re.sub(r" \(.*", "", r[1]), "pickgold_lmb", "",
                         "axelmora_lmb", f"{int(r[4])}-{int(r[2])}", "MISSING_IN_A", f"gamePk={g}")
            elif (pk[g][0], pk[g][1], pk[g][2]) != (str(r[0]), int(r[4]), int(r[2])):
                conflict("Baseball/Mexico LMB", pk[g][0], pk[g][3], pk[g][4], "pickgold_lmb", f"{pk[g][1]}-{pk[g][2]}", "axelmora_lmb",
                         f"{int(r[4])}-{int(r[2])} on {r[0]}", "SCORE_OR_DATE", f"gamePk={g}; no third source, no winner picked")
            else:
                agree += 1
    xsum.append(["pickgold_lmb vs axelmora_lmb (2025 to 6 Jul, 2026 to 10 May)", "axelmora_games", n])
    xsum.append(["pickgold_lmb vs axelmora_lmb (2025 to 6 Jul, 2026 to 10 May)", "agree_date_and_score", agree])
    xsum.append(["pickgold_lmb vs axelmora_lmb (2025 to 6 Jul, 2026 to 10 May)", "missing_in_pickgold", miss])


# ---------------------------------------------------------------- CPBL 2026
def cpbl():
    stage_map = {"A": "REG", "C": "FINAL", "E": "PLAYOFF"}

    def load(sid, pat):
        out = {}
        for f in sorted(glob.glob(str(RAW / sid / pat))):
            for x in json.load(open(f))["Data"]["Games"]:
                if x["KindCode"] in stage_map and x["GameStatus"] == "FINISHED":
                    out[x["GameId"]] = (x["PreExeDate"][:10], x["Home"]["Team"]["Name"], x["Visiting"]["Team"]["Name"],
                                        x["Home"]["Score"], x["Visiting"]["Score"], x["KindCode"], x.get("InningSeq"))
        return out
    lo, de = load("lokcyi_cpbl", "data/schedule/*.json"), load("derek_cpbl", "schedule/*.json")
    for sid, src, skip in (("lokcyi_cpbl", lo, {}), ("derek_cpbl", de, lo)):
        for gid, v in sorted(src.items()):
            if gid in skip:
                continue
            add("Baseball/CPBL", BB, gid[:4], v[0], v[1], v[2], v[3], v[4], "", stage_map[v[5]], "FINAL_INCL_EXTRA", sid,
                f"GameId={gid} | innings={v[6]}" + (" | only in derek_cpbl (lokcyi_cpbl files stop on 2026-10-24)" if skip else ""))
    agree = 0
    for gid in sorted(set(lo) & set(de)):
        if lo[gid][:5] == de[gid][:5]:
            agree += 1
        else:
            conflict("Baseball/CPBL", lo[gid][0], lo[gid][1], lo[gid][2], "lokcyi_cpbl", f"{lo[gid][3]}-{lo[gid][4]}", "derek_cpbl",
                     f"{de[gid][3]}-{de[gid][4]} on {de[gid][0]}", "SCORE_OR_DATE", f"GameId={gid}; no third source, no winner picked")
    xsum.append(["lokcyi_cpbl vs derek_cpbl 2026", "finished_in_both_and_agree", agree])
    xsum.append(["lokcyi_cpbl vs derek_cpbl 2026", "finished_only_in_lokcyi", len(set(lo) - set(de))])
    xsum.append(["lokcyi_cpbl vs derek_cpbl 2026", "finished_only_in_derek", len(set(de) - set(lo))])


def main():
    college()
    nfl_pre()
    cfl()
    asia("kbo", "Baseball/KBO")
    asia("npb", "Baseball/NPB")
    npb_crosscheck()
    milb()
    lmb_recent()
    cpbl()
    d = pd.DataFrame(rows, columns=COLS)
    n0 = len(d)
    d = d[d.date.between(START, END)]
    xsum.append(["all", "rows_outside_window_dropped", n0 - len(d)])
    yr = d.date.str[:4].astype(int)
    ingap = [y in GAPS.get(s, []) for s, y in zip(d.scope, yr)]
    xsum.append(["all", "rows_in_years_that_are_not_gaps_dropped", len(d) - sum(ingap)])
    d = d[ingap].copy()
    # second game of a same-day doubleheader gets a _DH2/_DH3 stage suffix so that the row key stays unique
    d = d.sort_values(["scope", "date", "home", "away", "source_id", "source_ref"], kind="stable").reset_index(drop=True)
    k = d.groupby(["scope", "date", "home", "away", "source_id"]).cumcount()
    d.loc[k > 0, "stage"] = (d.loc[k > 0, "stage"] + "_DH" + (k[k > 0] + 1).astype(str)).str.lstrip("_")
    xsum.append(["all", "doubleheader_later_games_tagged", int((k > 0).sum())])
    d = d.sort_values(["scope", "date", "home", "away", "source_id", "stage"], kind="stable")
    d.to_csv(PRIV / "matches.csv", index=False)
    pd.DataFrame(undated, columns=COLS).to_csv(PRIV / "undated.csv", index=False)
    d["year"] = d.date.str[:4]
    cov = d.groupby(["scope", "year", "source_id"]).agg(
        rows=("date", "size"), first_date=("date", "min"), last_date=("date", "max"),
        endpoint_mix=("endpoint", lambda s: ";".join(f"{a}={b}" for a, b in sorted(s.value_counts().items())))).reset_index()
    cov.to_csv(HERE / "coverage.csv", index=False)
    pd.DataFrame(conflicts, columns="scope,date,home,away,source_a,score_a,source_b,score_b,kind,note".split(",")).to_csv(
        HERE / "conflicts.csv", index=False)
    pd.DataFrame(xsum, columns=["check", "item", "value"]).to_csv(HERE / "crosscheck_summary.csv", index=False)
    filled = set(zip(cov.scope, cov.year.astype(int)))
    so = []
    for s, ys in GAPS.items():
        by = {}
        for y in ys:
            if (s, y) not in filled:
                by.setdefault(REASONS.get((s, y), "REASON_NOT_RECORDED"), []).append(str(y))
        for reason, yy in by.items():
            so.append([s, " ".join(yy), reason])
    pd.DataFrame(so, columns=["scope", "years", "reason"]).to_csv(HERE / "still_open.csv", index=False)
    print(len(d), "rows;", len(filled), "scope-years filled;", sum(len(r[1].split()) for r in so), "still open;", len(conflicts), "conflict rows")


if __name__ == "__main__":
    main()
