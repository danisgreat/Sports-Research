"""Independent re-computation checks of the player-year tables (pure Python csv/gzip, no pandas aggregation).

Usage: python3 -I verify_player_year.py [source ...]
For each source:
  1. re-reads the game-level source rows with its own (separate) parsing code, applies the date window,
  2. CONSERVATION: total of every counting stat in the output table == total over the game-level rows,
  3. HAND CHECK: 20 random output rows (seed 20261212) are rebuilt from the game-level rows and every column compared.
Writes verify/handcheck_<source>.csv and verify/conservation_<source>.csv, verify/verify_<source>.log
"""
import csv
import gzip
import io
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbcommon as C  # noqa: E402  (only paths, constants and the table reader are used)

R2D, FOX, CUTOFF, FIRST = C.R2D, C.FOX, C.CUTOFF, C.FIRST_DATE
csv.field_size_limit(10 ** 9)


def rd(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            yield r


def fl(x):
    x = (x or "").strip()
    if x in ("", "-"):
        return None
    try:
        return float(x)
    except ValueError:
        return None


_iso = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
_us = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def date(s):
    s = (s or "").strip()
    m = _iso.match(s)
    if m:
        return "%s-%s-%s" % m.groups()
    m = _us.match(s)
    if m:
        return "%s-%02d-%02d" % (m.group(3), int(m.group(1)), int(m.group(2)))
    return ""


def mmss(s):
    m = re.match(r"^(\d+)(\.\d+)?:(\d{1,2})$", (s or "").strip())
    return int(m.group(1)) * 60 + int(m.group(3)) if m else None


def hms(s):
    m = re.match(r"^(\d+):(\d{2}):(\d{2})$", (s or "").strip())
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) if m else None


def decmin(s):
    v = fl(s)
    return None if v is None else v * 60.0


def madeatt(s, k):
    m = re.match(r"^(\d+)-(\d+)$", (s or "").strip())
    return float(m.group(k + 1)) if m else None


def pick(r, mapping):
    return {o: fl(r[s]) for o, s in mapping.items()}


ESPN = {"points": "points", "fgm": "field_goals_made", "fga": "field_goals_attempted", "fg3m": "three_point_field_goals_made",
        "fg3a": "three_point_field_goals_attempted", "ftm": "free_throws_made", "fta": "free_throws_attempted",
        "oreb": "offensive_rebounds", "dreb": "defensive_rebounds", "reb": "rebounds", "ast": "assists", "stl": "steals",
        "blk": "blocks", "tov": "turnovers", "pf": "fouls"}


# ------------------------------------------------------------------ row iterators: dict(date, season, comp, stage, tkey, pkey, pid, sec, started, s, pm)
def it_gleague():
    g = {r["game_id"]: r for r in rd(os.path.join(R2D, "gleague_games.csv"))}
    for r in rd(os.path.join(R2D, "gleague_player_box.csv.gz")):
        gg = g.get(r["game_id"])
        yield dict(date=date(r["game_date"]), season=gg["season"] if gg else "", comp="NBA G League",
                   stage=gg["season_type"] if gg else "(game not in games table)", tkey=r["team_id"], pkey=r["player_id"], pid=r["player_id"],
                   sec=mmss(r["min"]), started=r["start_position"] != "", gid=r["game_id"],
                   s=pick(r, {"points": "pts", "fgm": "fgm", "fga": "fga", "fg3m": "fg3m", "fg3a": "fg3a", "ftm": "ftm", "fta": "fta",
                              "oreb": "oreb", "dreb": "dreb", "reb": "reb", "ast": "ast", "stl": "stl", "blk": "blk", "tov": "to", "pf": "pf"}),
                   pm=fl(r["plus_minus"]))


def it_acb():
    g = {}
    for r in rd(os.path.join(R2D, "acb_games.csv")):
        g[r["match_id"]] = r
    club = {}
    for r in g.values():
        club[(r["match_id"], r["home_team_id"])] = r["home_club_id"]
        club[(r["match_id"], r["away_team_id"])] = r["away_club_id"]
    comp = {"1": "Liga Endesa (ACB)", "2": "Copa del Rey (ACB)", "3": "Supercopa (ACB)"}
    for r in rd(os.path.join(R2D, "acb_player_box.csv.gz")):
        gg = g[r["match_id"]]
        cid = gg["competition_id"]
        yield dict(date=date(gg["start_utc"]), season=gg["season"], comp=comp.get(cid, "ACB competition_id %s (name not given by the source)" % cid),
                   stage="", tkey=club[(r["match_id"], r["team_id"])], pkey=r["player_id"], pid=r["player_id"], sec=mmss(r["play_time"]),
                   started=r["is_starter"] == "1", gid=r["match_id"],
                   s=pick(r, {"points": "points", "ftm": "free_throws_made", "fta": "free_throws_attempted", "fg2m": "two_pointers_made",
                              "fg2a": "two_pointers_attempted", "fg3m": "three_pointers_made", "fg3a": "three_pointers_attempted",
                              "ast": "assists", "oreb": "off_rebounds", "dreb": "def_rebounds", "reb": "total_rebounds", "stl": "steals",
                              "tov": "turnovers", "blk": "blocks", "blocks_received": "received_blocks", "dunks": "dunks",
                              "pf": "personal_fouls", "fouls_drawn": "fouls_drawn"}), pm=fl(r["plus_minus"]))


def it_esake():
    g = {r["game_id"]: r for r in rd(os.path.join(R2D, "esake_games.csv"))}
    stg = {"00000001": "Regular season (phase 1)", "00000002": "Playoffs (phase 2, 'B Phase')"}
    for r in rd(os.path.join(R2D, "esake_player_box.csv.gz")):
        gg = g.get(r["game_id"])
        yield dict(date=date(gg["game_date"]) if gg else "", season=r["season"], comp="Greek Basket League (ESAKE)",
                   stage=stg.get(gg["phase_id"], "phase " + gg["phase_id"]) if gg else "phase ?", tkey=r["team_id"], pkey=r["player_id"],
                   pid=r["player_id"], sec=hms(r["minutes"]), started=None, gid=r["game_id"],
                   s=pick(r, {"points": "points", "fg2m": "two_pt_made", "fg2a": "two_pt_att", "fg3m": "three_pt_made", "fg3a": "three_pt_att",
                              "ftm": "ft_made", "fta": "ft_att", "reb": "rebounds", "dreb": "def_rebounds", "oreb": "off_rebounds",
                              "ast": "assists", "blk": "blocks", "blocks_against": "blocks_against", "fouls_f": "fouls_f",
                              "fouls_m": "fouls_m", "stl": "steals", "tov": "turnovers"}), pm=None)


def it_nbl():
    d = {r["game_id"]: r["date"] for r in rd(os.path.join(R2D, "nbl_games.csv"))}
    lab = {r["game_id"]: r["round_label"] for r in rd(os.path.join(R2D, "nbl_game_info.csv"))}
    for r in rd(os.path.join(R2D, "nbl_player_box.csv")):
        l = lab.get(r["game_id"], "")
        if l.startswith("Round") or l == "":
            st = "Regular season"
        elif l.startswith("Play-in"):
            st = "Play-in"
        elif l.startswith(("Semi-final", "Grand Final")):
            st = "Finals series (semi-finals / grand final)"
        else:
            st = l
        yield dict(date=date(d.get(r["game_id"], "")), season=r["season"], comp="Australia NBL", stage=st, tkey=r["team"], pkey=r["player"],
                   pid="", sec=decmin(r["minutes"]), started=(r["starter"] == "True") and (r["played"] == "True"), gid=r["game_id"],
                   s=pick(r, {"points": "pts", "reb": "reb", "oreb": "oreb", "dreb": "dreb", "ast": "ast", "stl": "stl", "blk": "blk",
                              "tov": "tov", "pf": "pf", "fgm": "fgm", "fga": "fga", "fg3m": "tpm", "fg3a": "tpa", "ftm": "ftm", "fta": "fta"}),
                   pm=fl(r["plus_minus"]))


def _it_espn(files, comp, stagemap, pmflag):
    for f in files:
        for r in rd(os.path.join(R2D, f)):
            if r["athlete_id"] == "":
                continue
            m = fl(r["minutes"])
            yield dict(date=date(r["game_date"]), season=r["season"], comp=comp, stage=stagemap.get(r["season_type"], "season_type " + r["season_type"]),
                       tkey=r["team_id"], pkey=r["athlete_id"], pid=r["athlete_id"], sec=None if m is None else m * 60.0,
                       started=r["starter"] == "TRUE", gid=r["game_id"], s=pick(r, ESPN), pm=fl(r["plus_minus"]) if pmflag else None)


def it_espn_nba():
    return _it_espn(["sdv_nba_player_box.csv.gz"], "NBA", {"2": "Regular season", "3": "Postseason (playoffs)", "5": "Play-in"}, True)


def it_espn_wnba():
    return _it_espn(["sdv_wnba_player_box.csv.gz"], "WNBA", {"2": "Regular season", "3": "Postseason (playoffs)"}, True)


def it_espn_mbb():
    return _it_espn(["sdv_mbb_player_box_part01.csv.gz", "sdv_mbb_player_box_part02.csv.gz"], "NCAA Division I men's basketball (ESPN)",
                    {"2": "Regular season", "3": "Postseason"}, False)


def it_ncaa_mbb():
    import pandas as pd
    cols = ["game_date", "team", "player", "mins", "pts", "orb", "drb", "ast", "stl", "blk", "tov", "pf", "fgm", "fga", "tpm", "tpa",
            "ftm", "fta", "contest_id", "team_ncaa_team_id", "player_id", "season"]
    rows = []
    for f in ["sdv_ncaa_mbb_player_box_part01.csv.gz", "sdv_ncaa_mbb_player_box_part02.csv.gz"]:
        rows.extend(rd(os.path.join(R2D, f)))
    raw = C.read_parquet_gz(os.path.join(C.R2, "raw", "probe3", "nbastats_player_box_parquet_ncaa_mbb_player_box_2026.parquet.gz"))[cols]
    for rec in raw.to_dict("records"):
        out = {}
        for k, v in rec.items():
            if v is None or (isinstance(v, float) and math.isnan(v)):
                out[k] = ""
            elif isinstance(v, float) and k in ("contest_id", "team_ncaa_team_id", "player_id", "season") and v == int(v):
                out[k] = str(int(v))
            else:
                out[k] = str(v)
        rows.append(out)
    cnt = defaultdict(Counter)
    first = {}
    for r in rows:
        if r["player_id"]:
            k = (r["team"], r["season"], r["player_id"])
            cnt[k][r["player"]] += 1
            first.setdefault(k, {}).setdefault(r["player"], len(first.get(k, {})))
    canon = {}
    for k, c in cnt.items():
        best = max(c.values())
        canon[k] = min((n for n, v in c.items() if v == best), key=lambda n: first[k][n])
    for r in rows:
        if r["player"] == "UNKNOWN.TEAM":
            continue
        nm = canon.get((r["team"], r["season"], r["player_id"]), r["player"]) if r["player_id"] else r["player"]
        pk = nm.strip().strip(".").upper()
        if pk == "":
            continue
        m = fl(r["mins"])
        yield dict(date=date(r["game_date"]), season=r["season"], comp="NCAA men's basketball (stats.ncaa.org)", stage="", tkey=r["team"],
                   pkey=pk, pid=r["player_id"], sec=None if m is None else m * 60.0, started=None, gid=r["contest_id"],
                   s=pick(r, {"points": "pts", "oreb": "orb", "dreb": "drb", "ast": "ast", "stl": "stl", "blk": "blk", "tov": "tov", "pf": "pf",
                              "fgm": "fgm", "fga": "fga", "fg3m": "tpm", "fg3a": "tpa", "ftm": "ftm", "fta": "fta"}), pm=None)


def it_fox_nba():
    g = {r["game_id"]: r for r in rd(os.path.join(FOX, "games.csv"))}
    for r in rd(os.path.join(FOX, "player_game_stats.csv.gz")):
        gg = g.get(r["game_id"])
        m = fl(r["MIN"])
        s = pick(r, {"points": "PTS", "oreb": "OFF", "dreb": "DEF", "reb": "REB", "ast": "AST", "stl": "STL", "blk": "BLK", "tov": "TO", "pf": "PF"})
        s.update(fgm=madeatt(r["FG"], 0), fga=madeatt(r["FG"], 1), fg3m=madeatt(r["3FG"], 0), fg3a=madeatt(r["3FG"], 1),
                 ftm=madeatt(r["FT"], 0), fta=madeatt(r["FT"], 1))
        yield dict(date=date(gg["date"] if gg else r["date"]), season=r["season"], comp="NBA", stage=gg["game_type"] if gg else "",
                   tkey=r["team_abbr"], pkey=r["player_uri"], pid=r["player_uri"], sec=None if m is None else m * 60.0,
                   started=r["starter"] == "Y", gid=r["game_id"], s=s, pm=None)


ITER = {"gleague": it_gleague, "acb": it_acb, "esake": it_esake, "nbl": it_nbl, "espn_nba": it_espn_nba, "espn_wnba": it_espn_wnba,
        "espn_mbb": it_espn_mbb, "ncaa_mbb": it_ncaa_mbb, "fox_nba": it_fox_nba}
# how an output row identifies its team / player (same value as tkey / pkey above)
OUTKEY = {"gleague": ("team_id", "player_id"), "acb": ("team_id", "player_id"), "esake": ("team_id", "player_id"),
          "nbl": ("team_name", "player_name"), "espn_nba": ("team_id", "player_id"), "espn_wnba": ("team_id", "player_id"),
          "espn_mbb": ("team_id", "player_id"), "ncaa_mbb": ("team_name", "player_key"), "fox_nba": ("team_id", "player_id")}
PLAY = ["points", "fgm", "fga", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "ast", "stl", "blk", "tov", "pf"]


def new_state():
    return dict(n=0, played=0, started=0, sec=None, msg=0, s={}, pm=None, pmg=0, d0="9999", d1="", seasons=set(), pids=set())


def add(st, r):
    st["n"] += 1
    played = (r["sec"] or 0) > 0 or any((v or 0) > 0 for k, v in r["s"].items() if k in PLAY)
    st["played"] += played
    st["started"] += bool(r["started"]) and played
    if r["sec"] is not None:
        st["sec"] = (st["sec"] or 0) + r["sec"]
    elif played:
        st["msg"] += 1
    for k, v in r["s"].items():
        if v is not None:
            st["s"][k] = st["s"].get(k, 0) + v
    if r["pm"] is not None:
        st["pm"] = (st["pm"] or 0) + r["pm"]
        st["pmg"] += played
    st["d0"] = min(st["d0"], r["date"])
    st["d1"] = max(st["d1"], r["date"])
    st["seasons"].add(r["season"])
    if r["pid"]:
        st["pids"].add(r["pid"])


def verify(src):
    out = C.read_table(src + "_player_year")
    tk, pk = OUTKEY[src]
    n_out = len(out)
    rnd = random.Random(20261212)
    sample = sorted(rnd.sample(range(n_out), 20))
    want = {}
    for i in sample:
        r = out.iloc[i]
        key = (r["competition"], r["stage"], int(r["calendar_year"]), r[tk], r[pk])
        want[key] = (i, new_state())
    glob = new_state()
    glob_rows = 0
    dropped = Counter()
    anomalies = []
    for r in ITER[src]():
        if r["date"] == "":
            dropped["no_date"] += 1
            continue
        if r["date"] > CUTOFF:
            dropped["after_cutoff"] += 1
            continue
        if r["date"] < FIRST:
            dropped["before_2021"] += 1
            continue
        if not r["pkey"]:
            dropped["no_identity"] += 1
            continue
        glob_rows += 1
        add(glob, r)
        if r["sec"] is not None and r["sec"] > 70 * 60:
            anomalies.append(dict(game_id=r["gid"], game_date=r["date"], team=r["tkey"], player=r["pkey"], minutes=round(r["sec"] / 60.0, 2),
                                  points=r["s"].get("points")))
        elif r["sec"] is None and (r["s"].get("points") or 0) > 0:
            anomalies.append(dict(game_id=r["gid"], game_date=r["date"], team=r["tkey"], player=r["pkey"], minutes="(blank or unparseable)",
                                  points=r["s"].get("points")))
        key = (r["comp"], r["stage"], int(r["date"][:4]), r["tkey"], r["pkey"])
        if key in want:
            add(want[key][1], r)
    lines = ["source %s: output rows %d; game-level rows used %d; dropped %s" % (src, n_out, glob_rows, dict(dropped))]
    # ---------------- conservation
    cons = []

    def colsum(c):
        if c not in out:
            return None
        v = out[c].replace("", math.nan).astype(float)
        return None if v.notna().sum() == 0 else float(v.sum())
    ok_all = True
    checks = [("games_listed", glob["n"]), ("games_played", glob["played"])]
    if "games_started" in out:
        checks.append(("games_started", glob["started"]))
    checks.append(("minutes_missing_games", glob["msg"]))
    for k, v in glob["s"].items():
        checks.append((k, v))
    if "plus_minus_total" in out and glob["pm"] is not None:
        checks += [("plus_minus_total", glob["pm"]), ("plus_minus_games", glob["pmg"])]
    if "seconds_total" in out:
        checks.append(("seconds_total", glob["sec"]))
    for c, exp in checks:
        got = colsum(c)
        ok = got is not None and abs(got - exp) < 1e-6
        ok_all &= ok
        cons.append(dict(column=c, game_level_total=exp, output_total=got, equal="yes" if ok else "NO"))
    got = colsum("minutes_total")
    exp = (glob["sec"] or 0) / 60.0
    ok = got is not None and abs(got - exp) <= 0.0051 * n_out
    ok_all &= ok
    cons.append(dict(column="minutes_total (rounded to 2 dp per row, tolerance 0.005 x rows)", game_level_total=round(exp, 2), output_total=got, equal="yes" if ok else "NO"))
    # ---------------- hand check
    hand = []
    nrows_ok = 0
    for key, (i, st) in want.items():
        r = out.iloc[i]
        diffs = []
        ncmp = 0

        def cmp(col, exp, tol=1e-6):
            nonlocal ncmp
            if col not in out.columns:
                return
            ncmp += 1
            got = r[col]
            if exp is None or exp == "":
                if got != "":
                    diffs.append("%s expected blank got %s" % (col, got))
                return
            if isinstance(exp, str):
                if got != exp:
                    diffs.append("%s expected %s got %s" % (col, exp, got))
                return
            try:
                if abs(float(got) - float(exp)) > tol:
                    diffs.append("%s expected %s got %s" % (col, exp, got))
            except ValueError:
                diffs.append("%s expected %s got %r" % (col, exp, got))
        cmp("games_listed", st["n"])
        cmp("games_played", st["played"])
        cmp("games_started", st["started"])
        cmp("minutes_missing_games", st["msg"])
        cmp("minutes_total", None if st["sec"] is None else round(st["sec"] / 60.0, 2), 0.0051)
        cmp("seconds_total", None if st["sec"] is None else int(round(st["sec"])))
        for k in PLAY + ["blocks_received", "dunks", "fouls_drawn", "blocks_against", "fouls_f", "fouls_m"]:
            if k in out.columns:
                cmp(k, st["s"].get(k))
        if "plus_minus_total" in out.columns:
            cmp("plus_minus_total", st["pm"])
            cmp("plus_minus_games", st["pmg"])
        cmp("first_game_date", st["d0"])
        cmp("last_game_date", st["d1"])
        cmp("season_labels", ";".join(sorted(st["seasons"])))
        if src != "nbl":
            cmp("player_id", ";".join(sorted(st["pids"])))
        ok = (not diffs) and st["n"] > 0
        nrows_ok += ok
        hand.append(dict(sample_no=len(hand) + 1, output_row_index=i, competition=key[0], stage=key[1], calendar_year=key[2],
                         team=r["team_name"], player=r["player_name"], game_rows_found=st["n"], columns_compared=ncmp,
                         result="OK" if ok else "DIFF", first_difference=diffs[0] if diffs else ""))
    import pandas as pd
    os.makedirs(C.VER, exist_ok=True)
    pd.DataFrame(hand).to_csv(os.path.join(C.VER, "handcheck_%s.csv" % src), index=False)
    pd.DataFrame(anomalies, columns=["game_id", "game_date", "team", "player", "minutes", "points"]).to_csv(os.path.join(C.VER, "minutes_anomalies_%s.csv" % src), index=False)
    lines.append("minutes anomalies (a player-game over 70 minutes, or points scored with blank/unparseable minutes), recorded as is: %d rows, %d games -> verify/minutes_anomalies_%s.csv" % (len(anomalies), len({a["game_id"] for a in anomalies}), src))
    pd.DataFrame(cons).to_csv(os.path.join(C.VER, "conservation_%s.csv" % src), index=False)
    lines.append("conservation: %d/%d column totals equal (%s)" % (sum(c["equal"] == "yes" for c in cons), len(cons), "ALL OK" if ok_all else "SEE conservation_%s.csv" % src))
    lines.append("hand check: %d/20 random output rows rebuilt from the game-level rows with every column equal" % nrows_ok)
    for h in hand:
        if h["result"] != "OK":
            lines.append("  DIFF sample %d %s | %s | %s: %s" % (h["sample_no"], h["competition"], h["team"], h["player"], h["first_difference"]))
    with open(os.path.join(C.VER, "verify_%s.log" % src), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)
    return nrows_ok, ok_all


if __name__ == "__main__":
    for s in (sys.argv[1:] or list(ITER)):
        verify(s)
