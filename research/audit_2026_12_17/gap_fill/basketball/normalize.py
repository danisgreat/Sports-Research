"""Raw basketball gap-fill files -> matches.csv (+ undated.csv), coverage.csv, conflicts.csv.

Run: python3 -I normalize.py
Reads  ~/sports_private_data/audit_20261217/gap_fill/basketball/raw/<source_id>/...
Writes ~/sports_private_data/audit_20261217/gap_fill/basketball/matches.csv and undated.csv (private),
       coverage.csv and conflicts.csv next to this script.
Deterministic: no network, no clock, rows sorted. Only scope-years listed as missing in scope_gaps.csv are kept.
No betting columns are read from any source (the ESPN schedule files carry none that are used here; the LKL
file's model/prediction blocks and the hoopR betting tables are never opened).
Needs pandas + pyarrow (parquet) and pyreadr (the EuroLeague .rds file).
"""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
import pyreadr

HERE = Path(__file__).resolve().parent
PRIV = Path.home() / "sports_private_data/audit_20261217/gap_fill/basketball"
RAW = PRIV / "raw"
START, END = "2011-12-16", "2026-12-15"
COLS = "scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref".split(",")
OT = "FINAL_INCL_OT"

GAPS = {}
for r in csv.DictReader((HERE / "scope_gaps.csv").open(encoding="utf-8")):
    GAPS[r["competition"]] = set(r["missing_slices"].split())

rows, undated, conflicts = [], [], []
xcheck = Counter()


def emit(scope, season, date, home, away, hs, as_, neutral, stage, endpoint, source_id, ref):
    rows.append([scope, "Basketball", str(season), date, str(home).strip(), str(away).strip(), int(hs), int(as_),
                 neutral, stage, endpoint, source_id, str(ref)])


def nflag(v):
    if v is True or str(v) in ("True", "1"):
        return "1"
    if v is False or str(v) in ("False", "0"):
        return "0"
    return ""


# ---------------------------------------------------------------- ESPN schedules (sportsdataverse)
def espn(source_id, stem, scope_fn):
    for f in sorted((RAW / source_id).glob(f"*{stem}_*.parquet")):
        d = pd.read_parquet(f)
        d = d[d.status_type_name == "STATUS_FINAL"]
        for r in d.itertuples(index=False):
            hit = scope_fn(r)
            if not hit:
                continue
            scope, stage = hit
            emit(scope, r.season, str(r.game_date)[:10], r.home_display_name, r.away_display_name, r.home_score,
                 r.away_score, nflag(r.neutral_site), stage, OT, source_id, f"ESPN:{r.game_id}")


def nba_scope(r):
    note = str(r.notes_headline or "")
    if "In-Season Tournament" not in note and "NBA Cup" not in note:
        return None
    low = note.lower()
    stage = ("FINAL" if "championship" in low else "SF" if "semifinal" in low else "QF" if "quarterfinal" in low
             else "GROUP" if "group" in low else "")
    return "Basketball/NBA Cup", stage


def mbb_scope(r):
    if str(r.type_abbreviation) == "EXH":      # exhibition games are not Division I results
        return None
    return "Basketball/NCAA Division I Men", "POST" if int(r.season_type) == 3 else "REG"


def wnba_scope(r):
    if str(r.type_abbreviation) == "ALLSTAR" or "all-star" in str(r.notes_headline or "").lower():
        return None
    return "Basketball/WNBA", "PLAYOFF" if int(r.season_type) == 3 else "REG"


espn("sdv_espn_nba", "nba_schedule", nba_scope)
espn("sdv_espn_mbb", "mbb_schedule", mbb_scope)
espn("sdv_espn_wnba", "wnba_schedule", wnba_scope)

# ---------------------------------------------------------------- NBL Australia (nblR)
d = pd.read_csv(RAW / "nblr_results/results_wide.csv", dtype=str, keep_default_na=False)
d = d[d.match_status == "COMPLETE"]
for r in d.itertuples(index=False):
    if not (r.home_score_string.isdigit() and r.away_score_string.isdigit()):
        continue
    emit("Basketball/NBL", r.season, r.match_time[:10], r.home_team_name, r.away_team_name, r.home_score_string,
         r.away_score_string, nflag(r.at_neutral_venue) if r.at_neutral_venue in ("0", "1") else "",
         "REG" if r.match_type == "REGULAR" else "FINALS", OT, "nblr_results", f"NBL:{r.match_id}")

# ---------------------------------------------------------------- EuroLeague (euroleagueR)
EL_STAGE = {"RS": "REG", "TS": "TOP16", "PO": "PLAYOFF", "FF": "FINAL4", "PI": "PLAYIN"}
el = pyreadr.read_r(str(RAW / "euroleaguer_results/euroleague_match_results.rds"))[None]
el_by_code = {}
for r in el.itertuples(index=False):
    hs, as_ = int(float(r.score_home)), int(float(r.score_away))
    if hs + as_ == 0:                 # unplayed fixtures are stored as 0-0
        continue
    el_by_code[(str(r.season_code), int(float(r.code)))] = (str(r.date)[:10], r.name_home, r.name_away, hs, as_)
    emit("Basketball/EuroLeague", r.season_alias, str(r.date)[:10], r.name_home, r.name_away, hs, as_, "",
         EL_STAGE.get(str(r.phase_type_code), str(r.phase_type_code)), OT, "euroleaguer_results",
         f"{r.season_code}:{int(float(r.code))}")


# ---------------------------------------------------------------- octonion (undated; EuroCup + EuroLeague cross-check)
def octonion(comp):
    games = defaultdict(dict)
    for f in sorted((RAW / "octonion").glob(f"{comp}__csv__games_*.csv")):
        for r in csv.reader(f.open(encoding="utf-8", errors="replace")):
            if len(r) < 11 or not r[0].isdigit():
                continue
            m = re.search(r"gamecode=(\d+)&seasoncode=([EU]\d{4})", r[7])
            if not m or not (r[9].isdigit() and r[10].isdigit()):
                continue
            g = games[(m.group(2), int(m.group(1)))]
            g["score"] = (int(r[9]), int(r[10]))          # file order is home score, away score
            g["away" if r[4] == "home" else "home"] = r[5]  # the opponent of the home side is the away team
    return games


for (season, code), g in sorted(octonion("euroleague").items()):
    mine = el_by_code.get((season, code))
    if mine and int(season[1:]) >= 2011 and mine[0] >= START and mine[0][:4] in GAPS["Basketball/EuroLeague"]:
        xcheck["EuroLeague euroleaguer_results vs octonion (season+gamecode)"] += 1
        if (mine[3], mine[4]) != g["score"]:
            conflicts.append(["Basketball/EuroLeague", mine[0], mine[1], mine[2], "euroleaguer_results",
                              f"{mine[3]}-{mine[4]}", "octonion", f"{g['score'][0]}-{g['score'][1]}",
                              f"{season}:{code}", "score differs; no third source, not resolved"])
for (season, code), g in sorted(octonion("eurocup").items()):
    if int(season[1:]) >= 2011 and "home" in g and "away" in g:
        undated.append(["Basketball/EuroCup", "Basketball", f"{season[1:]}-{str(int(season[1:]) + 1)[2:]}", "",
                        g["home"], g["away"], g["score"][0], g["score"][1], "", "", OT, "octonion", f"{season}:{code}"])

# ---------------------------------------------------------------- Israel Super League (PlusMinus IL)
il = json.loads((RAW / "plusminus_il/data.json").read_text(encoding="utf-8"))
il_names, il_any = {}, {}
for season, blk in il["seasons"].items():
    for t in blk["teams"] + blk.get("playoffs", {}).get("teams", []):
        il_names[(season, str(t["id"]))] = t["label"]
        il_any.setdefault(str(t["id"]), t["label"])
IL_STAGE = {"regular": "REG", "quarterfinal": "QF", "semifinal": "SF", "final": "FINAL"}
for f in sorted((RAW / "plusminus_il").glob("games__*__index.json")):
    idx = json.loads(f.read_text(encoding="utf-8"))
    for g in idx["games"]:
        if g.get("status") != "final":
            continue
        h, a = str(g["home"]["team_id"]), str(g["away"]["team_id"])
        hn = il_names.get((idx["season"], h)) or il_any.get(h)
        an = il_names.get((idx["season"], a)) or il_any.get(a)
        if not hn or not an:      # no team name in the source for this id: do not guess
            undated.append(["Basketball/Israel Super League", "Basketball", idx["season"], g["date"], f"team_id:{h}",
                            f"team_id:{a}", g["home"]["pts"], g["away"]["pts"], "", "", OT, "plusminus_il",
                            f"basket.co.il:{g['id']} | UNNAMED_TEAM_ID"])
            continue
        emit("Basketball/Israel Super League", idx["season"], g["date"], hn, an, g["home"]["pts"], g["away"]["pts"], "",
             IL_STAGE.get(g["stage"], g["stage"].upper()), OT, "plusminus_il", f"basket.co.il:{g['id']}")

# ---------------------------------------------------------------- LKL 2026-27 (krepsinis)
js = (RAW / "krepsinis_lkl/lkl__js__data.js").read_text(encoding="utf-8")
dec = json.JSONDecoder()
teams, _ = dec.raw_decode(js, js.index("const TEAMS = ") + len("const TEAMS = "))
games, _ = dec.raw_decode(js, js.index("const GAMES = ") + len("const GAMES = "))
season = re.search(r'const SEASON = "([^"]+)"', js).group(1)
tn = {str(t["id"]): t["fullName"] for t in teams}
for g in games:
    sc = g.get("score")
    if not sc or len(sc) != 2 or sc[0] is None or sc[1] is None or sc[0] + sc[1] == 0:
        continue
    emit("Basketball/Lithuania LKL", season, g["date"][:10], tn[str(g["home"])], tn[str(g["away"])], sc[0], sc[1], "",
         "REG", OT, "krepsinis_lkl", f"lkl.lt:{g['code']}")

# ---------------------------------------------------------------- FIBA Women's World Cup 2026
WWC_STAGE = {"Group": "GROUP", "QR": "QUALIFICATION_TO_QF", "QF": "QF", "SF": "SF", "3rd": "THIRD_PLACE", "Final": "FINAL"}
for line in (RAW / "wwc2026_viewer/src__data__games.js").read_text(encoding="utf-8").splitlines():
    m = re.match(r"\s*\{ num: (\d+), stage: '([^']+)'", line)
    if not m:
        continue
    t1, t2 = re.search(r"t1: '([^']*)'", line), re.search(r"t2: '([^']*)'", line)
    sc = re.search(r"score: \[(\d+), (\d+)\]", line)
    dt = re.search(r"ko: '(\d{4}-\d{2}-\d{2})T", line) or re.search(r"date: '(\d{4}-\d{2}-\d{2})'", line)
    eid = re.search(r"espnId: '(\d+)'", line)
    if not (t1 and t2 and sc and dt):
        continue
    host = "Germany" in (t1.group(1), t2.group(1))     # every game is in Berlin; only Germany is not on neutral ground
    emit("Basketball/FIBA Women's World Cup", "2026", dt.group(1), t1.group(1), t2.group(1), sc.group(1), sc.group(2),
         "" if host else "1", WWC_STAGE.get(m.group(2), m.group(2)), OT, "wwc2026_viewer",
         f"game {m.group(1)}" + (f" ESPN:{eid.group(1)}" if eid else ""))

# ---------------------------------------------------------------- EuroLeague Women 2026-27 (partial)
fe = json.loads((RAW / "francaises_europe/data__games.json").read_text(encoding="utf-8"))
for g in fe["games"]:
    if g["competition"] != "ELW" or not g.get("final"):
        continue
    qual = "Path" in g["round"]
    emit("Basketball/EuroLeague Women Qualifiers" if qual else "Basketball/EuroLeague Women", fe["season"], g["date"],
         g["home"]["name"], g["away"]["name"], g["home"]["score"], g["away"]["score"], "", g["round"], OT,
         "francaises_europe", g["id"])

# ---------------------------------------------------------------- WNBL
vass = {}
for r in csv.DictReader((RAW / "vass_wnbl/data__results2020.csv").open(encoding="utf-8")):
    dd, mm, yy = r["timestamp"].split(" ")[0].split("/")
    vass[r["id"]] = (r["home_team"], r["away_team"], int(r["home_score"]), int(r["away_score"]))
    emit("Basketball/WNBL", "2020", f"{yy}-{int(mm):02d}-{int(dd):02d}", r["home_team"], r["away_team"], r["home_score"],
         r["away_score"], "", "", OT, "vass_wnbl", f"wnbl.basketball:{r['id']}")
seen_wnblr = set()
for f in sorted((RAW / "wnblr").glob("*.csv")):
    for r in csv.DictReader(f.open(encoding="utf-8")):
        if r["home_away_flag"] != "home":
            continue
        pid = r["page_id"]
        seen_wnblr.add(pid)
        undated.append(["Basketball/WNBL", "Basketball", r["season"], "", r["team_name"], r["team_name_opp"],
                        int(r["points_total"]), int(r["points_total_opp"]), "", "", OT, "wnblr", f"livestats:{pid}"])
        v = vass.get(pid)
        if v:
            xcheck["WNBL 2020 vass_wnbl vs wnblr (game id)"] += 1
        if v and (v[2], v[3]) != (int(r["points_total"]), int(r["points_total_opp"])):
            conflicts.append(["Basketball/WNBL", "2020 (date from vass_wnbl only)", v[0], v[1], "vass_wnbl", f"{v[2]}-{v[3]}",
                              "wnblr", f"{r['points_total']}-{r['points_total_opp']}", pid,
                              "score differs; no third source, not resolved"])

# ---------------------------------------------------------------- filter, de-duplicate, write
out, dropped = [], Counter()
seen = {}
for r in sorted(rows, key=lambda r: (r[0], r[3], r[4], r[5], r[11], r[12])):
    scope, date = r[0], r[3]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) or not (START <= date <= END):
        dropped["outside_window"] += 1
        continue
    if date[:4] not in GAPS.get(scope, ()):
        dropped["year_not_a_gap"] += 1
        continue
    if r[6] < 0 or r[7] < 0 or not r[4] or not r[5] or r[4] == r[5]:
        dropped["bad_row"] += 1
        continue
    key = (scope, date, r[4], r[5], r[11])
    if key in seen:           # same pairing twice on one day in one source: keep the first row only, report
        dropped["duplicate_key"] += 1
        first = seen[key]
        same = (first[6], first[7]) == (r[6], r[7])
        conflicts.append([scope, date, r[4], r[5], r[11], f"{first[6]}-{first[7]}", r[11], f"{r[6]}-{r[7]}",
                          f"{first[12]} vs {r[12]}",
                          "same game listed under two ids in one source, " + ("same score" if same else "DIFFERENT score")
                          + "; first id kept in matches.csv, second dropped"])
        continue
    seen[key] = r
    if min(r[6], r[7]) <= 2:  # 2-0 / 20-1 style lines are awarded or forfeit results, not played scores; keep, but label
        r[10] = "TECHNICAL_RESULT_SUSPECTED"
    out.append(r)

PRIV.mkdir(parents=True, exist_ok=True)
with (PRIV / "matches.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(COLS)
    w.writerows(out)
with (PRIV / "undated.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(COLS)
    w.writerows(sorted(undated, key=lambda r: [str(x) for x in r]))

cov = defaultdict(lambda: [0, "9999", "0000", Counter()])
for r in out:
    c = cov[(r[0], r[3][:4], r[11])]
    c[0] += 1
    c[1], c[2] = min(c[1], r[3]), max(c[2], r[3])
    c[3][r[10]] += 1
with (HERE / "coverage.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow("scope,year,source_id,rows,first_date,last_date,endpoint_mix".split(","))
    for (scope, year, sid), c in sorted(cov.items()):
        w.writerow([scope, year, sid, c[0], c[1], c[2], ";".join(f"{k}={v}" for k, v in sorted(c[3].items()))])
with (HERE / "conflicts.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow("scope,date,home,away,source_a,score_a,source_b,score_b,ref,note".split(","))
    w.writerows(sorted(conflicts, key=lambda r: [str(x) for x in r]))

print("matches", len(out), "undated", len(undated), "conflicts", len(conflicts), "dropped", dict(dropped))
print("games cross-checked:", dict(xcheck))
print("scope-years filled:", len({(r[0], r[3][:4]) for r in out}))
