"""Basketball improvement round, DATA agent: feature module for the MODEL agent (pure functions, no network).

Stable interface (FEATURES_VERSION "1"; later versions only ADD functions or optional arguments):

  Prediction time (one request)
    nba_availability(home, away, game_date, out_values=None, as_of=None, cache_dir=None) -> dict
        The edge round's NBA availability correction, usable without a live call.  Information, best first:
          1. the request's "Out:" lines (official-report rule, rep_day coefficients);
          2. the newest CACHED official NBA injury report for that game date (refresh_daily.py), issued before as_of
             (rep_day coefficients if issued on game day, rep_eve if the day before);
          3. the lagged rule "played in the team's last game" from the newest CACHED player state
             (refresh_daily.py applies each new box score), else the committed seed state.
        Returns {"applied", "variant", "source", "adj_margin", "adj_total", "lag_adj_margin", "lag_adj_total",
                 "D_home", "D_away", "state_date", "report", "notes"}.  adj_* are points added to the score model's
        home margin / total means (0 when not applied).
    nba_availability_from_game(game, home, away, as_of=None, cache_dir=None) -> same, reading game["info"]["out"]
        (game as ml.one_chat_ops.parse_message returns it; home/away are the score model's resolved team names).
    ncaa_rest_travel(home, away, game_date, neutral=False, venue=None, history=None) -> dict
        rest days, back-to-back, games in last 7 days, travel km since each team's previous game, time-zone shift,
        and the home-minus-away differences; from the committed NCAA venue table and recent schedule.
    parse_out(values, home, away) -> ({"HOME": [(name, w_avail)], "AWAY": [...]}, notes)
  Added in FEATURES_VERSION "2" (18 Dec 2026, second pass; nothing above changed):
    ncaa_rest_travel(...) also returns km_home, home_alt per side, diff_km_home, diff_tz_abs, alt_edge and
        travel_adj_margin (points added to the home margin; walk-forward ridge refit 1 Jan 2026; totals: none).
    ncaa_rest_travel_recent(home, away, game_date, neutral=False, venue=None, extra=None) -> same, history from the
        committed ../params/recent_games.csv.gz + params/ncaa_last_site.csv (no network); "history_through" = last date.
    league_rating(competition, home, away, game_date=None, neutral=False) -> {"applied", "mu_margin", "mu_total",
        "sd_margin", "sd_total", "p_home_win", "state_date", ...} for Japan B.LEAGUE (B1 / PREMIER) and Korea KBL from
        the committed params/league_ratings.json (league_ratings.py; out-of-time check in results/).
    league_of(text) -> "Basketball/Japan B.LEAGUE" | "Basketball/KBL" | None
    as_of_et(as_of) -> as_of in US Eastern 'YYYY-MM-DDTHH:MM' (report clock); timestamps with an offset are converted.

  Training (historical tables, private parquet; each keyed by game_id "espn:<id>" plus date/home/away)
    load_table(name) -> pandas.DataFrame for name in TABLES (see below); raises FileNotFoundError if not built.

  State helpers
    latest_player_state(as_of=None, cache_dir=None) -> (players_nba-format dict, source string)
    latest_injury_report(game_date, as_of=None, cache_dir=None) -> dict or None

Leakage rules kept here: a player state is used only when its state_date is before the game date and before as_of; a
cached injury report only when issued before as_of (when given) and before the game date's end; history tables carry
only information dated before each game (see each table's note in coverage_summary.csv / REPORT_IMPROVE.md).
"""
from __future__ import annotations

import gzip
import json
import math
import os
import re
import unicodedata
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

FEATURES_VERSION = "2"
HERE = Path(__file__).resolve().parent
BB = HERE.parent
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball/improve_data"
DEFAULT_CACHE = Path(os.environ.get("BB_IMPROVE_CACHE", str(PRIV / "cache")))
FRESH_DAYS = 4            # same rule as best/predict_best.py
LISTED_DAYS = 10          # back from a listed injury (edge rule)
RATES = ("gs", "pm", "pts")

TABLES = {
    # NBA availability deltas per team-game (edge round, all information sets), home/away wide
    "nba_availability": PRIV / "tables/nba_availability.parquet",
    # NCAA rest / travel per game (venues geocoded from ESPN venue city/state, Census gazetteer)
    "ncaa_rest_travel": PRIV / "tables/ncaa_rest_travel.parquet",
    # NCAA consensus open/close spread and total per game 2021-22 .. 2024-25 (ESPN core odds; private prices)
    "ncaa_lines": PRIV / "tables/ncaa_lines.parquet",
    # NBL lines 2026-27 (if any free source has them)
    "nbl_lines": PRIV / "tables/nbl_lines.parquet",
    # results of leagues missing from the boost table
    "bleague_results": PRIV / "tables/bleague_results.parquet",
    "kbl_results": PRIV / "tables/kbl_results.parquet",
}


# ------------------------------------------------------------------------------------------------ names
def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace(".", "").replace("'", "").replace("-", " ")
    return " ".join(t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v"))


def report_name(s):
    """official report 'Last Jr., First' -> normalized 'first last'"""
    if "," in s:
        last, first = s.split(",", 1)
        s = first.strip() + " " + last.strip()
    return norm_name(s)


def _words(s):
    return set(norm_name(s).split())


def team_match(name, candidates):
    """resolve a team name ('Spurs', 'LA Clippers', 'Los Angeles Clippers') to one of candidates, or None"""
    n = norm_name(name)
    c = {norm_name(x): x for x in candidates}
    if n in c:
        return c[n]
    alias = {"la clippers": "los angeles clippers", "los angeles clippers": "la clippers"}
    if alias.get(n) in c:
        return c[alias[n]]
    w = _words(name)
    hits = [x for x in candidates if w and (w <= _words(x) or _words(x) <= w)]
    if len(hits) == 1:
        return hits[0]
    last = n.split()[-1:] if n else []
    hits = [x for x in candidates if norm_name(x).split()[-1:] == last]
    return hits[0] if len(hits) == 1 else None


# ------------------------------------------------------------------------------------------------ Out lines
def parse_out(values, home, away):
    """'Spurs: Victor Wembanyama, Dylan Harper (questionable); Raptors: none' -> {side: [(name, w_avail)]}.
    Out/Doubtful = 0, '(questionable)'/'(gtd)' = 0.5, '(probable)'/'(available)' = 1."""
    out, notes = {}, []
    if isinstance(values, str):
        values = [values]
    for v in values or []:
        for part in str(v).split(";"):
            if ":" not in part:
                if part.strip():
                    notes.append(f"Out entry '{part.strip()}' has no 'Team:' prefix; ignored")
                continue
            team, plist = part.split(":", 1)
            side = {home: "HOME", away: "AWAY"}.get(team_match(team, [home, away]))
            if side is None:
                notes.append(f"Out team '{team.strip()}' is neither side; ignored")
                continue
            names = []
            for nm in plist.split(","):
                nm = nm.strip()
                if not nm or nm.lower() in ("none", "nil", "-", "no one", "nobody"):
                    continue
                w = 0.0
                m = re.search(r"\(([^)]*)\)", nm)
                if m:
                    tag = m.group(1).lower()
                    if tag.startswith(("q", "gtd", "game-time", "game time")):
                        w = 0.5
                    elif tag.startswith(("prob", "avail")):
                        w = 1.0
                    nm = nm[:m.start()].strip()
                names.append((nm, w))
            out.setdefault(side, []).extend(names)
    return out, notes


# ------------------------------------------------------------------------------------------------ state / cache
def _read_gz_json(p):
    with gzip.open(p, "rt", encoding="utf8") as fh:
        return json.load(fh)


def _dated(files, rx):
    out = []
    for f in files:
        m = re.search(rx, f.name)
        if m:
            out.append((m.group(1), f))
    return sorted(out)


def latest_player_state(as_of=None, cache_dir=None, before=None):
    """Newest NBA player state (players_nba.json.gz format) whose state_date is before `before` (the game date) and
    before as_of.  Order: cache_dir/nba_players_<date>.json.gz (refresh_daily.py), then the committed seed exported
    from params/nba_acc_state_<date>.json.gz, then best/params/players_nba.json.gz.  Returns (state, source) or
    (None, reason)."""
    as_of = as_of_et(as_of)
    lim = min([x for x in (as_of and str(as_of)[:10], before and str(before)[:10]) if x] or ["9999-12-31"])
    cands = []
    cd = Path(cache_dir) if cache_dir else DEFAULT_CACHE
    if cd.exists():
        cands += [(d, f, "cache") for d, f in _dated(cd.glob("nba_players_*.json.gz"), r"nba_players_(\d{4}-\d\d-\d\d)")]
    cands += [(d, f, "seed") for d, f in _dated((HERE / "params").glob("nba_acc_state_*.json.gz"),
                                                r"nba_acc_state_(\d{4}-\d\d-\d\d)")]
    bp = BB / "best/params/players_nba.json.gz"
    if bp.exists():
        cands.append(("0000", bp, "best"))         # date read from the file
    cands = [c for c in cands if c[0] == "0000" or c[0] < lim]
    cands.sort(key=lambda c: (c[0], {"cache": 2, "seed": 1, "best": 0}[c[2]]), reverse=True)
    for d, f, kind in cands:
        try:
            st = _read_gz_json(f)
        except Exception:
            continue
        if kind == "seed":
            st = _export_acc(st)
        if st.get("state_date") and st["state_date"] < lim:
            return st, f"{kind}:{f.name} (state {st['state_date']})"
    return None, f"no NBA player state before {lim}"


def _export_acc(acc_state):
    import sys
    sys.path.insert(0, str(HERE))
    import nba_state as NS
    return NS.export_players_nba(acc_state)


def latest_injury_report(game_date, as_of=None, cache_dir=None):
    """Newest cached official NBA injury report (refresh_daily.py writes nba_injury_<YYYY-MM-DD>_<HHMM>.json, ET issue
    time) that covers game_date, issued on game_date or the day before, and (if as_of is a full timestamp) issued
    before it.  Returns {"issued": "YYYY-MM-DDTHH:MM", "file":..., "rows": [{"gdate","team","player","status",
    "w_avail","matchup","gtime"}]} or None."""
    cd = Path(cache_dir) if cache_dir else DEFAULT_CACHE
    if not cd.exists():
        return None
    as_of = as_of_et(as_of)
    gd = str(game_date)[:10]
    prev = (date.fromisoformat(gd) - timedelta(days=1)).isoformat()
    best = None
    for f in cd.glob("nba_injury_*.json"):
        m = re.search(r"nba_injury_(\d{4}-\d\d-\d\d)_(\d\d)(\d\d)", f.name)
        if not m or m.group(1) not in (gd, prev):
            continue
        issued = f"{m.group(1)}T{m.group(2)}:{m.group(3)}"
        if as_of is not None and len(str(as_of)) > 10 and issued >= str(as_of)[:16]:
            continue
        if as_of is not None and len(str(as_of)) <= 10 and m.group(1) >= str(as_of)[:10]:
            continue
        if best is None or issued > best[0]:
            best = (issued, f)
    if best is None:
        return None
    rep = json.loads(best[1].read_text())
    rows = [r for r in rep.get("rows", []) if r.get("gdate") == gd]
    if not rows and not rep.get("teams_by_date", {}).get(gd):
        return None
    return {"issued": best[0], "file": best[1].name, "rows": rows,
            "teams": rep.get("teams_by_date", {}).get(gd, sorted({r["team"] for r in rows}))}


def as_of_et(as_of):
    """as_of with a UTC offset or 'Z' -> 'YYYY-MM-DDTHH:MM' US Eastern (the report names' clock); a naive timestamp or a
    bare date is returned unchanged (taken as ET)."""
    if as_of is None:
        return None
    s = str(as_of).strip()
    if len(s) <= 10:
        return s
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return s
    if t.tzinfo is None:
        return t.strftime("%Y-%m-%dT%H:%M")
    from zoneinfo import ZoneInfo
    return t.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%dT%H:%M")


@lru_cache(maxsize=1)
def availability_coef():
    """the edge round's coefficients refit 1 Jan 2026 (committed in best/params/best_params.json)"""
    return json.loads((BB / "best/params/best_params.json").read_text())["availability_coef_2026"]


# ------------------------------------------------------------------------------------------------ deltas
def team_delta(plist, base):
    """sum of avail x expected minutes x per-minute rate over the roster minus the team's baseline"""
    out = {}
    for k in ("min",) + RATES:
        s = 0.0
        for p in plist:
            s += p["avail"] * p["expmin"] * (1.0 if k == "min" else p["q_" + k])
        b = base.get(k)
        out[k] = (s - b) if b is not None else 0.0
    return out


def adjustment(Dh, Da, coef):
    m = {"m_min": (Dh["min"] - Da["min"]) / 10, "m_gs": (Dh["gs"] - Da["gs"]) / 10}
    t = {"t_min": (Dh["min"] + Da["min"]) / 10, "t_pts": (Dh["pts"] + Da["pts"]) / 10,
         "t_gs": (Dh["gs"] + Da["gs"]) / 10}
    return (sum(coef["margin"][k] * v for k, v in m.items()), sum(coef["total"][k] * v for k, v in t.items()))


def _find(roster, name):
    """exact normalized name; else same last name AND same first initial (never the last name alone: 'Moritz Wagner'
    must not hit Franz Wagner when Moritz is not on the recent roster); else a one-word name matching one last name"""
    n = norm_name(name)
    hit = [p for p in roster if norm_name(p["name"]) == n]
    if not hit and n:
        w = n.split()
        if len(w) >= 2:
            hit = [p for p in roster if norm_name(p["name"]).split()[-1:] == w[-1:]
                   and norm_name(p["name"])[:1] == w[0][:1]]
            if not hit:   # compact surnames ('Finney Smith' / 'Finney-Smith', 'Vanvleet')
                c = "".join(w)
                hit = [p for p in roster if "".join(norm_name(p["name"]).split()) == c]
        else:
            hit = [p for p in roster if norm_name(p["name"]).split()[-1:] == w]
    return hit[0] if len(hit) == 1 else None


def _avail_listed(t, listed, gday, notes, team_label):
    """roster with avail from a listed set [(name, w)]: listed -> w; else played last game, or listed within
    LISTED_DAYS (back from injury) -> 1; else 0 (edge rule)"""
    roster = [dict(p) for p in t["players"]]
    ws = {}
    for nm, w in listed:
        p = _find(roster, nm)
        if p is None:
            notes.append(f"'{nm}' not in {team_label}'s recent roster; ignored")
        else:
            ws[p["id"]] = w
    for p in roster:
        if p["id"] in ws:
            p["avail"] = ws[p["id"]]
        elif p["played_last"]:
            p["avail"] = 1.0
        else:
            ll = p.get("last_listed")
            back = ll is not None and 0 < (date.fromisoformat(gday) - date.fromisoformat(ll)).days <= LISTED_DAYS
            p["avail"] = 1.0 if back else 0.0
    return roster


def _report_listed(report, team_name):
    """[(name 'first last', w)] for team_name from a cached report, or None when the team is not in it"""
    teams = report.get("teams") or []
    tm = team_match(team_name, teams) if teams else None
    if tm is None:
        return None
    return [(report_name(r["player"]), float(r["w_avail"])) for r in report["rows"] if r["team"] == tm]


def nba_availability(home, away, game_date, out_values=None, as_of=None, cache_dir=None, state=None, report=None,
                     use_cached_report=True, fresh_days=FRESH_DAYS):
    gday = str(game_date)[:10]
    res = {"applied": False, "variant": None, "source": None, "adj_margin": 0.0, "adj_total": 0.0,
           "lag_adj_margin": 0.0, "lag_adj_total": 0.0, "D_home": None, "D_away": None, "state_date": None,
           "report": None, "notes": []}
    notes = res["notes"]
    if state is None:
        state, src = latest_player_state(as_of=as_of, cache_dir=cache_dir, before=gday)
        if state is None:
            notes.append(f"availability: {src}; not applied")
            return res
        res["state_source"] = src
    res["state_date"] = state["state_date"]
    rec = {}
    for side, nm in (("HOME", home), ("AWAY", away)):
        tn = team_match(nm, list(state["teams"]))
        if tn is None:
            notes.append(f"availability: no player state for {nm}; not applied")
            return res
        t = state["teams"][tn]
        gap = (date.fromisoformat(gday) - date.fromisoformat(t["last_game"])).days
        complete = (date.fromisoformat(gday) - date.fromisoformat(state["state_date"])).days <= 1
        if gap > fresh_days and not complete:   # complete: the state holds every game day before this one
            notes.append(f"availability: {tn}'s last game in the state is {t['last_game']} ({gap} days before this "
                         f"game), it may have played since; not applied (run refresh_daily.py)")
            return res
        if gap <= 0:
            notes.append(f"availability: state for {tn} already includes {t['last_game']} (not before the game); "
                         f"not applied")
            return res
        rec[side] = (tn, t)
    outs, onotes = parse_out(out_values or [], home, away)
    notes += onotes
    variant, source = "lag", "played-last-game rule"
    listed = {}
    if outs:
        variant, source = "rep_day", "request Out line"
        listed = {s: outs.get(s) for s in ("HOME", "AWAY")}
    elif use_cached_report:
        rep = report if report is not None else latest_injury_report(gday, as_of=as_of, cache_dir=cache_dir)
        if rep is not None:
            lh, la = _report_listed(rep, rec["HOME"][0]), _report_listed(rep, rec["AWAY"][0])
            if lh is not None or la is not None:
                variant = "rep_day" if rep["issued"][:10] == gday else "rep_eve"
                source = f"cached official report {rep['file']} (issued {rep['issued']} ET)"
                listed = {"HOME": lh, "AWAY": la}
                res["report"] = rep["file"]
    D, Dlag = {}, {}
    for side, (tn, t) in rec.items():
        lst = listed.get(side)
        if lst is not None:
            roster = _avail_listed(t, lst, gday, notes, tn)
        else:
            roster = [{**p, "avail": 1.0 if p["played_last"] else 0.0} for p in t["players"]]
        D[side] = team_delta(roster, t["baseline"])
        Dlag[side] = team_delta([{**p, "avail": 1.0 if p["played_last"] else 0.0} for p in t["players"]],
                                t["baseline"])
    co = availability_coef()
    am, at = adjustment(D["HOME"], D["AWAY"], co[variant])
    lm, lt = adjustment(Dlag["HOME"], Dlag["AWAY"], co["lag"])
    res.update({"applied": True, "variant": variant, "source": source, "adj_margin": am, "adj_total": at,
                "lag_adj_margin": lm, "lag_adj_total": lt, "D_home": D["HOME"], "D_away": D["AWAY"]})
    notes.append(f"availability ({source}): margin {am:+.2f}, total {at:+.2f} (player state {state['state_date']})")
    return res


def nba_availability_from_game(game, home, away, as_of=None, cache_dir=None):
    info = game.get("info") or {}
    out = list(info.get("out", [])) + list(info.get("injuries", []))
    ss = str(game.get("scheduled_start") or "")
    # a start with a UTC offset is converted to the US Eastern date (a 7:30 pm ET tip is 00:30Z the next day)
    gday = (as_of_et(ss)[:10] if len(ss) > 10 else ss[:10]) or (as_of and as_of_et(as_of)[:10])
    if not gday:
        return {"applied": False, "notes": ["availability: no game date"], "adj_margin": 0.0, "adj_total": 0.0}
    return nba_availability(home, away, gday, out_values=out, as_of=as_of, cache_dir=cache_dir)


# ------------------------------------------------------------------------------------------------ NCAA rest/travel
@lru_cache(maxsize=1)
def ncaa_venues():
    """committed params/ncaa_venues.csv: team, lat, lon, tz_offset (hours, standard time), venue city/state"""
    import csv
    p = HERE / "params/ncaa_venues.csv"
    if not p.exists():
        return {}
    with p.open() as fh:
        return {r["team"]: r for r in csv.DictReader(fh)}


def haversine_km(a, b):
    (la1, lo1), (la2, lo2) = a, b
    r = math.pi / 180
    h = (math.sin((la2 - la1) * r / 2) ** 2 + math.cos(la1 * r) * math.cos(la2 * r) * math.sin((lo2 - lo1) * r / 2) ** 2)
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h)))


def _loc(team):
    v = ncaa_venues().get(team)
    if v is None or v.get("lat") in (None, ""):
        return None
    return (float(v["lat"]), float(v["lon"]), float(v.get("tz") or 0))


def ncaa_rest_travel(home, away, game_date, neutral=False, venue=None, history=None):
    """history: iterable of earlier games (date, home, away, neutral, venue_lat, venue_lon) - e.g. the committed
    ../params/recent_games.csv.gz rows or the cache; venue=(lat, lon) for a neutral site if known.
    Returns per side rest_days (capped 10), b2b, g7 (games in previous 7 days), travel_km (from the previous game's
    site; first game of the season: from home), tz_shift (hours vs previous site), and diff_* = home - away."""
    gd = date.fromisoformat(str(game_date)[:10])
    hl, al = _loc(home), _loc(away)
    site = venue if venue is not None else (None if neutral else (hl[:2] if hl else None))
    site_tz = None
    if site is not None:
        site_tz = round(site[1] / 15.0) if venue is not None else (hl[2] if hl else None)
    out = {}
    hist = sorted([h for h in (history or []) if str(h[0])[:10] < str(gd)], key=lambda h: h[0])
    for side, team, own in (("home", home, hl), ("away", away, al)):
        prev = [h for h in hist if team in (h[1], h[2])]
        rec = {"rest_days": 10.0, "b2b": 0, "g7": 0, "travel_km": None, "tz_shift": None}
        if prev:
            last = prev[-1]
            rd = (gd - date.fromisoformat(str(last[0])[:10])).days
            rec["rest_days"] = float(min(rd, 10))
            rec["b2b"] = int(rd == 1)
            rec["g7"] = sum(1 for h in prev if (gd - date.fromisoformat(str(h[0])[:10])).days <= 7)
            if len(last) >= 6 and last[4] not in (None, "") and last[5] not in (None, ""):
                pl = (float(last[4]), float(last[5]))
                ptz = round(pl[1] / 15.0)
            else:
                ph = _loc(last[1]) if not (len(last) > 3 and last[3]) else None
                pl, ptz = (ph[:2], ph[2]) if ph else (None, None)
        else:
            pl, ptz = (own[:2], own[2]) if own else (None, None)
        if pl is not None and site is not None:
            rec["travel_km"] = round(haversine_km(pl, site), 1)
            if site_tz is not None and ptz is not None:
                rec["tz_shift"] = float(site_tz - ptz)
        out[side] = rec
    diff = {}
    for k in ("rest_days", "b2b", "g7", "travel_km", "tz_shift"):
        a, b = out["home"][k], out["away"][k]
        diff["diff_" + k] = (a - b) if a is not None and b is not None else None
    # added (FEATURES_VERSION 2): distance from home base, altitude edge, |tz| difference and the margin correction
    # with the walk-forward ridge coefficients refit 1 Jan 2026 (results/ncaa_travel_coefficients.csv; test 2023-26
    # margin MAE -0.005, interval -0.0095 to -0.001; totals not corrected: no gain)
    site_alt = None
    if site is not None:
        site_alt = 200.0 if venue is not None else (_alt(home) if hl else None)
    for side, own, team in (("home", hl, home), ("away", al, away)):
        out[side]["km_home"] = round(haversine_km(own[:2], site), 1) if own and site is not None else None
        out[side]["home_alt"] = _alt(team) if own else None
    dk = out["home"]["km_home"], out["away"]["km_home"]
    diff["diff_km_home"] = dk[0] - dk[1] if None not in dk else None
    tz = out["home"]["tz_shift"], out["away"]["tz_shift"]
    diff["diff_tz_abs"] = abs(tz[0]) - abs(tz[1]) if None not in tz else None
    ha = out["home"]["home_alt"], out["away"]["home_alt"]
    diff["alt_edge"] = (max(site_alt - ha[1], 0) - max(site_alt - ha[0], 0)) if site_alt is not None and None not in ha \
        else None
    co = travel_coef()
    xs = {"diff_travel_km": (diff["diff_travel_km"] or 0) / 1000, "diff_tz_abs": diff["diff_tz_abs"] or 0,
          "alt_edge": (diff["alt_edge"] or 0) / 1000, "diff_km_home": (diff["diff_km_home"] or 0) / 1000}
    adj = sum(co.get("m_" + k, 0.0) * v for k, v in xs.items()) if co else 0.0
    return {**out, **diff, "site_known": site is not None, "travel_adj_margin": round(adj, 4),
            "travel_coef_year": co.get("year") if co else None}


def _alt(team):
    v = ncaa_venues().get(team)
    try:
        return float(v["alt"]) if v and v.get("alt") not in (None, "") else 200.0
    except ValueError:
        return 200.0


@lru_cache(maxsize=1)
def travel_coef():
    """newest row of results/ncaa_travel_coefficients.csv (margin ridge on GBM residuals, per 1000 km / hour / km)"""
    import csv
    p = HERE / "results/ncaa_travel_coefficients.csv"
    if not p.exists():
        return {}
    with p.open() as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return {}
    r = max(rows, key=lambda x: int(x["year"]))
    return {k: (int(v) if k == "year" else float(v)) for k, v in r.items()}


@lru_cache(maxsize=1)
def _ncaa_last_sites():
    import csv
    p = HERE / "params/ncaa_last_site.csv"
    if not p.exists():
        return {}
    with p.open() as fh:
        return {(r["team"], r["date"]): (float(r["lat"]), float(r["lon"])) for r in csv.DictReader(fh)
                if r.get("lat") not in (None, "")}


def ncaa_recent_history(game_date, extra=None):
    """earlier NCAA games for ncaa_rest_travel: the committed ../params/recent_games.csv.gz (boost round, through its
    state date), params/ncaa_last_site.csv (each team's last game site, incl. neutral sites) and `extra` rows
    (date, home, away, neutral[, lat, lon]) the caller knows of (e.g. from a request).  Returns history rows."""
    import csv
    gd = str(game_date)[:10]
    rows = []
    p = BB / "params/recent_games.csv.gz"
    if p.exists():
        with gzip.open(p, "rt", encoding="utf8", newline="") as fh:
            for r in csv.DictReader(fh):
                if r["competition"] == "Basketball/NCAA Division I Men" and r["date"] < gd:
                    ll = _ncaa_last_sites().get((r["home"], r["date"])) or _ncaa_last_sites().get((r["away"], r["date"]))
                    rows.append((r["date"], r["home"], r["away"], int(float(r.get("neutral") or 0)),
                                 ll[0] if ll else None, ll[1] if ll else None))
    for e in extra or []:
        if str(e[0])[:10] < gd:
            rows.append(tuple(e) + (None,) * (6 - len(e)))
    return rows


def ncaa_rest_travel_recent(home, away, game_date, neutral=False, venue=None, extra=None):
    """ncaa_rest_travel with the committed recent schedule as history (no network).  Rest is exact only while the
    committed schedule reaches the day before the game: 'history_through' says how far it goes."""
    h = ncaa_recent_history(game_date, extra)
    r = ncaa_rest_travel(home, away, game_date, neutral=neutral, venue=venue, history=h)
    r["history_through"] = max((x[0] for x in h), default=None)
    return r


# ------------------------------------------------------------------------------------------------ tables
def load_table(name):
    import pandas as pd
    p = TABLES[name]
    if not p.exists():
        raise FileNotFoundError(f"{name}: {p} not built yet (see improve_data/REPORT_IMPROVE.md)")
    return pd.read_parquet(p)


def available_tables():
    return {k: v.exists() for k, v in TABLES.items()}


# ------------------------------------------------------------------------------------------------ B.LEAGUE / KBL
LEAGUE_ALIASES = {
    "Basketball/Japan B.LEAGUE": ("b.league", "bleague", "b league", "b1", "b.league b1", "b.league premier",
                                  "japan b.league", "japan b1", "japan b.league b1", "japan b.league premier"),
    "Basketball/KBL": ("kbl", "korea kbl", "korean basketball league", "south korea kbl"),
}


@lru_cache(maxsize=1)
def league_ratings():
    """committed params/league_ratings.json (league_ratings.py export): per league k_m, k_t, carry, sd, hca, mu_t,
    team ratings r (margin) and t (total) after the last game in the results tables"""
    p = HERE / "params/league_ratings.json"
    return json.loads(p.read_text()) if p.exists() else {"leagues": {}}


def league_of(text):
    """'B.League' / 'Japan B.LEAGUE B1' / 'KBL' -> the league key, else None"""
    t = norm_name(str(text).replace("Basketball/", "")).replace("b league", "bleague")
    for k, al in LEAGUE_ALIASES.items():
        if t in {norm_name(a).replace("b league", "bleague") for a in al} or t == norm_name(k.split("/")[1]):
            return k
    return None


def league_rating(competition, home, away, game_date=None, neutral=False):
    """Margin / total forecast for a B.LEAGUE or KBL game from the committed ratings (no network).
    Returns {"applied", "league", "home", "away" (resolved names), "mu_margin", "mu_total", "sd_margin", "sd_total",
    "p_home_win" (normal approximation), "state_date", "stale_days", "notes"}.  Out-of-time check (test 2023-2026,
    results/league_ratings_value.csv): margin MAE B.LEAGUE 10.36 vs 12.33 for the league-only prior, KBL 9.78 vs 10.35.
    A team the ratings do not know gets 0 (a newly promoted club: below-average is likely; noted)."""
    lg = league_of(competition) or (competition if competition in league_ratings()["leagues"] else None)
    res = {"applied": False, "league": lg, "notes": []}
    if lg is None or lg not in league_ratings()["leagues"]:
        res["notes"].append(f"league ratings: '{competition}' is not B.LEAGUE or KBL")
        return res
    L = league_ratings()["leagues"][lg]
    names = list(L["r"])
    rec = {}
    for side, nm in (("home", home), ("away", away)):
        tn = nm if nm in L["r"] else team_match(nm, names)
        if tn is None:
            res["notes"].append(f"league ratings: '{nm}' unknown in {lg}; rating 0 (league average)")
        rec[side] = tn
    rh, ra = L["r"].get(rec["home"], 0.0), L["r"].get(rec["away"], 0.0)
    th, ta = L["t"].get(rec["home"], 0.0), L["t"].get(rec["away"], 0.0)
    mu_m = (0.0 if neutral else L["hca"]) + rh - ra
    mu_t = L["mu_t"] + th + ta
    sd_m, sd_t = L["sd_margin"], L["sd_total"]
    p = 0.5 * (1 + math.erf(mu_m / (sd_m * math.sqrt(2))))
    stale = None
    if game_date:
        stale = (date.fromisoformat(str(game_date)[:10]) - date.fromisoformat(L["state_date"])).days
        if stale > 10:
            res["notes"].append(f"league ratings are {stale} days old (state {L['state_date']}); run "
                                f"leagues.py kbl|bleague, leagues.py tables, league_ratings.py export")
    res.update({"applied": True, "home": rec["home"], "away": rec["away"], "mu_margin": round(mu_m, 3),
                "mu_total": round(mu_t, 3), "sd_margin": round(sd_m, 3), "sd_total": round(sd_t, 3),
                "p_home_win": round(p, 4), "state_date": L["state_date"], "stale_days": stale,
                "n_games_home": L["n"].get(rec["home"], 0) if rec["home"] else 0,
                "n_games_away": L["n"].get(rec["away"], 0) if rec["away"] else 0})
    return res
