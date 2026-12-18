"""Assemble the American football training table with receipts (model boost, 17 Dec 2026).

    python data.py            -> ~/sports_private_data/model_boost_2026_12_17/american_football/tables/games.csv
                                 and results/data_receipts.csv, results/data_counts.csv, results/crosscheck.csv here

One row per game, final score including overtime. Sources, one per competition-year:
  NFL (REG + POST)      nflverse nfldata games.csv (raw.githubusercontent.com), every odds/line column dropped at read.
  NFL Preseason         ESPN site API scoreboards, seasontype 1 (owner override of robots), 2009-2026.
                        Cross-checked against the NFL Next Gen Stats schedule mirror (sportsdataverse nfl-ngs-data).
  NCAA FBS / FCS        sportsdataverse cfbfastR-cfb-data schedule tables (ESPN game ids, all divisions), 2011-2026,
                        labelled workaround mirror; cross-checked against ESPN scoreboards fetched here on sample days and
                        against the CollegeFootballData mirror (cfbfastR-data). Division II/III games are kept only as
                        rating links (competition "NCAA D2/D3", never evaluated).
  CFL                   2012-2019 Wikipedia (gap-fill rows, fit_allowed=1); 2016-2026 regular season from the CoderQuan2
                        cache (gap-fill raw, upstream not stated) where Wikipedia has no row; cross-checked 2016-2019.
No price, odds or line is read into the table. Dates are US Eastern (Canada: local) calendar dates.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/american_football")
RAW = os.path.join(PRIV, "raw")
GF = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill")
GFR = os.path.join(GF, "gridiron_baseball/raw")
ET = ZoneInfo("America/New_York")

NFL_FRANCHISE = {"STL": "LA", "SD": "LAC", "OAK": "LV", "LAR": "LA"}
NFL_NAMES = {
    "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens", "BUF": "Buffalo Bills",
    "CAR": "Carolina Panthers", "CHI": "Chicago Bears", "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns",
    "DAL": "Dallas Cowboys", "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
    "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars", "KC": "Kansas City Chiefs",
    "LA": "Los Angeles Rams", "LAC": "Los Angeles Chargers", "LV": "Las Vegas Raiders", "MIA": "Miami Dolphins",
    "MIN": "Minnesota Vikings", "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
    "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers", "SEA": "Seattle Seahawks",
    "SF": "San Francisco 49ers", "TB": "Tampa Bay Buccaneers", "TEN": "Tennessee Titans", "WAS": "Washington Commanders",
}
NFL_ALIASES = {"St. Louis Rams": "LA", "San Diego Chargers": "LAC", "Oakland Raiders": "LV",
               "Washington Redskins": "WAS", "Washington Football Team": "WAS", "Washington": "WAS"}
CFL_CANON = {"BC": "BC Lions", "British Columbia Lions": "BC Lions", "Calgary": "Calgary Stampeders",
             "Edmonton": "Edmonton Elks", "Edmonton Eskimos": "Edmonton Elks", "Edmonton Football Team": "Edmonton Elks",
             "Hamilton": "Hamilton Tiger-Cats", "Montreal": "Montreal Alouettes", "Ottawa": "Ottawa Redblacks",
             "Saskatchewan": "Saskatchewan Roughriders", "Toronto": "Toronto Argonauts",
             "Winnipeg": "Winnipeg Blue Bombers"}
COLS = ["comp", "pool", "season", "date", "home", "away", "home_name", "away_name", "hs", "as_", "neutral", "stage",
        "ot", "div_home", "div_away", "conf_home", "conf_away", "conf_game", "source", "source_ref"]


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def et_date(iso):
    t = pd.to_datetime(iso, utc=True)
    return t.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def nfl():
    d = pd.read_csv(os.path.join(RAW, "nflverse_games.csv"), low_memory=False)
    assert not ({"spread_line", "total_line", "home_moneyline"} & set(d.columns))
    d = d.dropna(subset=["home_score", "away_score"])
    out = pd.DataFrame({
        "comp": "NFL", "pool": "NFL", "season": d.season, "date": d.gameday,
        "home": d.home_team.replace(NFL_FRANCHISE), "away": d.away_team.replace(NFL_FRANCHISE),
        "hs": d.home_score.astype(int), "as_": d.away_score.astype(int),
        "neutral": d.location.eq("Neutral"), "stage": np.where(d.game_type.eq("REG"), "REG", "POST"),
        "ot": d.overtime.fillna(0).astype(int), "div_home": "NFL", "div_away": "NFL", "conf_home": "", "conf_away": "",
        "conf_game": d.div_game.fillna(0).astype(int), "source": "nflverse_games", "source_ref": d.game_id,
        "roof": d.roof})
    out["home_name"] = out.home.map(NFL_NAMES)
    out["away_name"] = out.away.map(NFL_NAMES)
    return out


def nfl_abbr(name):
    for k, v in NFL_NAMES.items():
        if v == name:
            return k
    return NFL_ALIASES.get(name)


def espn_rows(pattern):
    rows = []
    for f in sorted(glob.glob(os.path.join(RAW, pattern))):
        rows += json.load(open(f))["rows"]
    return pd.DataFrame(rows)


def nfl_pre():
    d = espn_rows("espn_nfl_*_1_*_all.json")
    d = d[d.completed.eq(True) & d.season_type.eq(1)].drop_duplicates("event_id")
    d["home"], d["away"] = d.home_name.map(nfl_abbr), d.away_name.map(nfl_abbr)
    d = d.dropna(subset=["home", "away"])  # all-star / foreign sides
    hs, as_ = pd.to_numeric(d.home_score), pd.to_numeric(d.away_score)
    keep = ~((hs == 0) & (as_ == 0))
    d, hs, as_ = d[keep], hs[keep], as_[keep]
    return pd.DataFrame({
        "comp": "NFL Preseason", "pool": "NFL", "season": d.season.astype(int), "date": et_date(d.date_utc),
        "home": d.home, "away": d.away, "home_name": d.home.map(NFL_NAMES), "away_name": d.away.map(NFL_NAMES),
        "hs": hs.astype(int), "as_": as_.astype(int), "neutral": d.neutral.fillna(False).astype(bool), "stage": "PRE",
        "ot": (d.home_periods.map(len) > 4).astype(int), "div_home": "NFL", "div_away": "NFL", "conf_home": "",
        "conf_away": "", "conf_game": 0, "source": "espn_site_api", "source_ref": "espn:" + d.event_id.astype(str)})


_MIRROR = {}


def college():
    parts = []
    for f in sorted(glob.glob(os.path.join(GFR, "espn_cfb_sched/cfb/cfb_schedules/parquet/*.parquet"))):
        parts.append(pd.read_parquet(f))
    d = pd.concat(parts, ignore_index=True)
    d = d[d.completed.eq(True)].dropna(subset=["home_points", "away_points", "home_id", "away_id"])
    d = d.drop_duplicates("game_id")
    hd, ad = d.home_division.fillna("na"), d.away_division.fillna("na")
    d = d[hd.isin(["fbs", "fcs", "ii", "iii"]) | ad.isin(["fbs", "fcs", "ii", "iii"])]
    hd, ad = d.home_division.fillna("na"), d.away_division.fillna("na")
    comp = np.where((hd == "fbs") | (ad == "fbs"), "NCAA FBS",
                    np.where((hd == "fcs") | (ad == "fcs"), "NCAA FCS", "NCAA D2/D3"))
    stype = d.season_type.astype(str).str.lower()
    stage = np.where(stype.str.contains("post"), "POST", "REG")
    zero = (d.home_points == 0) & (d.away_points == 0)
    d, comp, stage = d[~zero], comp[~zero.to_numpy()], stage[~zero.to_numpy()]
    out = pd.DataFrame({
        "comp": comp, "pool": "NCAA", "season": d.season.astype(int), "date": et_date(d.start_date),
        "home": "e" + d.home_id.astype(int).astype(str), "away": "e" + d.away_id.astype(int).astype(str),
        "home_name": d.home_team, "away_name": d.away_team,
        "hs": d.home_points.astype(int), "as_": d.away_points.astype(int),
        "neutral": d.neutral_site.fillna(False).astype(bool), "stage": stage, "ot": -1,
        "div_home": d.home_division.fillna("na"), "div_away": d.away_division.fillna("na"),
        "conf_home": d.home_conference.fillna(""), "conf_away": d.away_conference.fillna(""),
        "conf_game": d.conference_game.fillna(False).astype(int), "source": "cfbfastR_cfb_data_espn_ids",
        "source_ref": "espn:" + d.game_id.astype(str)})
    _MIRROR["college"] = out.copy()
    out = merge_espn_days(out)
    return out


def merge_espn_days(mirror):
    """ESPN scoreboards fetched here (every FBS/FCS game day, groups 80 and 81) are the primary rows; the mirror keeps
    only events ESPN did not list on those days (mostly Division II/III). Divisions come from the mirror's team-season
    table (fallback: the team's nearest season)."""
    e = espn_rows("espnday_collegefootball_*.json")
    if not len(e):
        return mirror
    e = e[e.completed.eq(True)].drop_duplicates("event_id")
    e = e.dropna(subset=["home_id", "away_id", "home_score", "away_score"])
    hs, as_ = pd.to_numeric(e.home_score), pd.to_numeric(e.away_score)
    e = e[~((hs == 0) & (as_ == 0))]
    divs = pd.concat([mirror[["season", "home", "div_home", "conf_home"]].set_axis(["season", "team", "div", "conf"], axis=1),
                      mirror[["season", "away", "div_away", "conf_away"]].set_axis(["season", "team", "div", "conf"], axis=1)])
    divs = divs[divs["div"].ne("na")].drop_duplicates(["season", "team"])
    dmap = {(r.season, r.team): (r.div, r.conf) for r in divs.itertuples()}
    latest = {}
    for r in divs.sort_values("season").itertuples():
        latest.setdefault(r.team, []).append((r.season, r.div, r.conf))

    def div_of(season, team):
        if (season, team) in dmap:
            return dmap[(season, team)]
        hist = latest.get(team)
        if not hist:
            return ("na", "")
        best = min(hist, key=lambda x: abs(x[0] - season))
        return (best[1], best[2])

    rows = []
    for r in e.itertuples():
        season = int(r.season)
        h, a = "e" + str(int(r.home_id)), "e" + str(int(r.away_id))
        dh, ch = div_of(season, h)
        da, ca = div_of(season, a)
        if "fbs" in (dh, da):
            comp = "NCAA FBS"
        elif "fcs" in (dh, da):
            comp = "NCAA FCS"
        else:
            comp = "NCAA D2/D3"
        ot = max(len(r.home_periods), len(r.away_periods)) > 4 if isinstance(r.home_periods, list) else -1
        rows.append(dict(comp=comp, pool="NCAA", season=season, date=None, date_utc=r.date_utc, home=h, away=a,
                         home_name=r.home_location, away_name=r.away_location, hs=int(float(r.home_score)),
                         as_=int(float(r.away_score)), neutral=bool(r.neutral), stage="POST" if r.season_type == 3 else "REG",
                         ot=int(ot), div_home=dh, div_away=da, conf_home=ch, conf_away=ca,
                         conf_game=int(bool(r.conference_game)), source="espn_site_api",
                         source_ref="espn:" + str(r.event_id)))
    ed = pd.DataFrame(rows)
    ed["date"] = et_date(ed.date_utc)
    ed = ed.drop(columns="date_utc")
    rest = mirror[~mirror.source_ref.isin(ed.source_ref)]
    return pd.concat([ed, rest], ignore_index=True)


def cfl():
    g = pd.read_csv(os.path.join(GF, "combined.csv"), low_memory=False)
    g = g[(g.scope == "American Football/CFL") & (g.fit_allowed == 1)].copy()
    wiki = g[g.source_id.eq("wikipedia_en")]
    j = json.load(open(os.path.join(GFR, "cq_cfl/data/cache/cfl_games_2016-26.json")))
    cq = pd.DataFrame(j["games"]).rename(columns={"as": "as_"})
    rows = []
    for r in wiki.itertuples():
        rows.append(("wikipedia_en", r.season, r.date, r.home, r.away, r.home_score, r.away_score,
                     bool(r.neutral == 1 or r.neutral is True), r.stage, r.source_ref))
    have = {(int(r[1]),) for r in rows}
    for r in cq.itertuples():
        if r.season in (2016, 2017, 2018, 2019) and (r.season,) in have:
            continue
        rows.append(("cq_cfl", r.season, r.date, r.home, r.away, r.hs, r.as_,
                     False, "REG", "CoderQuan2/betmodel-v5@b695d89"))
    d = pd.DataFrame(rows, columns=["source", "season", "date", "home", "away", "hs", "as_", "neutral", "stage",
                                    "source_ref"])
    d["home"], d["away"] = d.home.replace(CFL_CANON), d.away.replace(CFL_CANON)
    stage = np.where(d.stage.eq("REG"), "REG", "POST")
    grey = d.stage.eq("FINAL")
    return pd.DataFrame({
        "comp": "CFL", "pool": "CFL", "season": d.season.astype(int), "date": d.date, "home": d.home, "away": d.away,
        "home_name": d.home, "away_name": d.away, "hs": d.hs.astype(int), "as_": d.as_.astype(int),
        "neutral": d.neutral | grey, "stage": stage, "ot": -1, "div_home": "CFL", "div_away": "CFL", "conf_home": "",
        "conf_away": "", "conf_game": 0, "source": d.source, "source_ref": d.source_ref})


def crosschecks(nfl_t, pre_t, col_t, cfl_t):
    out = []
    # 1. NFL preseason ESPN vs NGS schedule mirror
    ngs = pd.concat([pd.read_csv(f, dtype=str) for f in glob.glob(os.path.join(GFR, "ngs_sched/ngs/schedules/csv/*.csv"))])
    ngs = ngs[ngs.season_type.eq("PRE")].dropna(subset=["home_score", "visitor_score"])
    ngs["date"] = pd.to_datetime(ngs.game_date, format="%m/%d/%Y").dt.strftime("%Y-%m-%d")
    ngs["home"] = ngs.home_display_name.map(nfl_abbr)
    m = pre_t.merge(ngs, on=["date", "home"], how="inner")
    agree = ((m.hs == m.home_score.astype(int)) & (m.as_ == m.visitor_score.astype(int))).sum()
    out.append(["NFL Preseason", "espn_site_api", "ngs_sched mirror", len(m), int(agree)])
    # 2. College mirror vs ESPN scoreboards fetched here
    e = espn_rows("espnday_collegefootball_*.json")
    if len(e):
        e = e[e.completed.eq(True)].drop_duplicates("event_id")
        e["source_ref"] = "espn:" + e.event_id.astype(str)
        mir = _MIRROR.get("college", col_t)
        m = mir.merge(e, on="source_ref")
        agree = ((m.hs == pd.to_numeric(m.home_score)) & (m.as_ == pd.to_numeric(m.away_score))
                 & (m.home == "e" + m.home_id.astype(str))).sum()
        out.append(["NCAA", "cfbfastR_cfb_data_espn_ids (mirror)", "espn_site_api (all FBS/FCS game days)", len(m),
                    int(agree)])
        missing = e[~e.source_ref.isin(mir.source_ref)]
        out.append(["NCAA", "espn_site_api (all FBS/FCS game days)", "events also in mirror", len(e),
                    len(e) - len(missing)])
    # 3. College mirror vs CFBD mirror
    cf = pd.concat([pd.read_csv(f) for f in glob.glob(os.path.join(GFR, "cfbd_sched/schedules/csv/*.csv"))])
    cf = cf[cf.completed.eq(True)].dropna(subset=["home_points"])
    cf["source_ref"] = "espn:" + cf.game_id.astype(str)
    m = col_t.merge(cf, on="source_ref")
    agree = ((m.hs == m.home_points) & (m.as_ == m.away_points)).sum()
    out.append(["NCAA", "cfbfastR_cfb_data_espn_ids", "CFBD mirror (cfbfastR-data)", len(m), int(agree)])
    # 4. CFL cq cache vs Wikipedia 2016-2019
    j = json.load(open(os.path.join(GFR, "cq_cfl/data/cache/cfl_games_2016-26.json")))
    cq = pd.DataFrame(j["games"]).rename(columns={"as": "cq_as", "hs": "cq_hs"})
    cq["home"] = cq.home.replace(CFL_CANON)
    w = cfl_t[cfl_t.source.eq("wikipedia_en")]
    m = w.merge(cq, on=["date", "home"])
    agree = ((m.hs == m.cq_hs) & (m.as_ == m.cq_as)).sum()
    out.append(["CFL", "cq_cfl", "wikipedia_en (2016-2019)", len(m), int(agree)])
    # 5. nflverse vs ESPN 2025-2026 regular season
    e = espn_rows("espn_nfl_202[56]_[23]_*_all.json")
    if len(e):
        e = e[e.completed.eq(True)].drop_duplicates("event_id")
        e["date"], e["home"] = et_date(e.date_utc), e.home_name.map(nfl_abbr)
        m = nfl_t.merge(e, on=["date", "home"])
        agree = ((m.hs == pd.to_numeric(m.home_score)) & (m.as_ == pd.to_numeric(m.away_score))).sum()
        out.append(["NFL", "nflverse_games", "espn_site_api 2025-2026", len(m), int(agree)])
    return pd.DataFrame(out, columns=["competition", "source", "checked_against", "games_compared", "games_agree"])


def build():
    os.makedirs(os.path.join(PRIV, "tables"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    a, b, c, f = nfl(), nfl_pre(), college(), cfl()
    d = pd.concat([a, b, c, f], ignore_index=True)
    d["roof"] = d.get("roof")
    d = d[d.home != d.away]
    d = d.drop_duplicates(["pool", "date", "home", "away"], keep="first")
    d = d[d.date <= "2026-12-15"]
    d = d.sort_values(["date", "pool", "home"]).reset_index(drop=True)
    d.to_csv(os.path.join(PRIV, "tables/games.csv"), index=False)
    cnt = d.assign(year=d.date.str[:4]).groupby(["comp", "year"]).size().unstack(0).fillna(0).astype(int)
    cnt.to_csv(os.path.join(HERE, "results/data_counts.csv"))
    rec = []
    for f_ in [os.path.join(RAW, "nflverse_games.csv"),
               *sorted(glob.glob(os.path.join(GFR, "espn_cfb_sched/cfb/cfb_schedules/parquet/*.parquet"))),
               os.path.join(GFR, "cq_cfl/data/cache/cfl_games_2016-26.json"), os.path.join(GF, "combined.csv")]:
        rec.append([os.path.relpath(f_, os.path.expanduser("~")), os.path.getsize(f_), sha(f_)])
    pd.DataFrame(rec, columns=["file_under_home", "bytes", "sha256"]).to_csv(
        os.path.join(HERE, "results/data_receipts.csv"), index=False)
    cc = crosschecks(a, b, c, f)
    cc.to_csv(os.path.join(HERE, "results/crosscheck.csv"), index=False)
    print(cc.to_string())
    print(d.groupby("comp").agg(n=("hs", "size"), first=("date", "min"), last=("date", "max")))
    return d


if __name__ == "__main__":
    build()
