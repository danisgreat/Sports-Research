"""Build the improve_data private tables for soccer (18 December 2026).

    OMP_NUM_THREADS=1 python3 -I build_tables.py [part ...]      parts: tm fotmob fbref sdp jl bl m11 intl all

Inputs (nothing fetched here):
- ~/sports_private_data/model_boost_2026_12_17/soccer/tables/games.parquet (the model's games; gid = row number)
- ~/sports_private_data/model_boost_2026_12_17/soccer/improve_data/repo_bulk/: tables copied byte-for-byte with
  `git show` from the repository branch origin/claude/dreamy-ramanujan-t028gt, research/bulk_stats/soccer_r2/data/
  (commit in repo_bulk/SOURCE_COMMIT.txt). Their own receipts, licences and source_type labels are in that branch's
  README.md / RECEIPTS.csv.gz and are carried into every output row (src column).

Outputs (private, ~/sports_private_data/model_boost_2026_12_17/soccer/improve_data/tables/):
- match_<source>.parquet   source game id -> gid, with score agreement and date difference; team_map_<source>.parquet
- lineups.parquet          gid, side (h/a), team key, player id (source-scoped), name, position, captain, starter
- appearances.parquet      gid or source game id, date, team key, player id, minutes, goals, assists (TM only)
- referees.parquet         gid, referee name, source
- xg.parquet               gid, xg_h, xg_a, source
- ht_extra.parquet         gid, ht_h, ht_a, source (games whose games-table half-time score is missing)
- corners_extra.parquet    gid, c_h, c_a, source (games whose games-table corners are missing)
- sched_extra.parquet      team-games in no games-table row (cups etc.): team key, date, comp, source
- checks.csv               every agreement check (derived half-time vs games table, corners vs games table, ...)
"""
from __future__ import annotations

import json
import sys
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import join_lib as J  # noqa: E402

PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
PRIV = PRIV0 / "improve_data"
RB = PRIV / "repo_bulk"
TB = PRIV / "tables"
TB.mkdir(parents=True, exist_ok=True)
CHECKS = []


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def games():
    G = pd.read_parquet(PRIV0 / "tables/games.parquet")
    G["gid"] = np.arange(len(G))
    G["date"] = G["date"].astype("datetime64[ms]")
    return G


def check(source, what, n, agree, note=""):
    CHECKS.append(dict(source=source, check=what, n=int(n), agree=float(agree) if n else np.nan, note=note))
    log(f"check {source} {what}: n={n} agree={agree:.4f} {note}" if n else f"check {source} {what}: n=0")


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def write(df, name):
    df.to_parquet(TB / f"{name}.parquet", index=False)
    log(f"wrote {name}: {len(df):,} rows")


def ht_from_goals(Gm, goals, minute_cut, src):
    """Gm: gid, sid, swapped; goals: sid, minute, side ('h'/'a' in the source's orientation). Half-time score =
    goals with minute <= minute_cut. Returns gid, ht_h, ht_a in games-table orientation."""
    g = goals[goals.minute <= minute_cut]
    c = g.groupby(["sid", "side"]).size().unstack(fill_value=0).reindex(columns=["h", "a"], fill_value=0)
    X = Gm[["sid", "gid", "swapped"]].merge(c, left_on="sid", right_index=True, how="left").fillna({"h": 0, "a": 0})
    X["ht_h"] = np.where(X.swapped, X.a, X.h)
    X["ht_a"] = np.where(X.swapped, X.h, X.a)
    X["src"] = src
    return X[["gid", "ht_h", "ht_a", "src"]]


# ====================================================================================== Transfermarkt (CC0 mirror)
def part_tm(G):
    t = pd.read_csv(RB / "tm_games_1212.csv.gz", low_memory=False)
    c = pd.read_csv(RB / "tm_competitions_1212.csv")
    cmap = {"Türkiye": "turkey", "Korea, South": "korea-republic"}
    c["ctry"] = c.country_name.map(lambda x: None if pd.isna(x) else cmap.get(x, x.lower().replace(" ", "-")))
    t = t.merge(c[["competition_id", "ctry", "competition_type_tm"]], on="competition_id", how="left")
    t = t.dropna(subset=["home_club_goals"])
    S = pd.DataFrame(dict(sid=t.game_id, date=pd.to_datetime(t.date), hid=t.home_club_id, aid=t.away_club_id,
                          hs=t.home_club_goals, as_=t.away_club_goals, ctry=t.ctry))
    Gr = G[G.date >= "2020-06-01"]
    M, T = J.match_source(S, Gr)
    check("tm", "games matched to games table (score agrees)", len(M), M.score_agree.mean(),
          f"{len(M)} of {len(S)} TM games matched")
    M = M[M.score_agree]
    write(M, "match_tm")
    write(T.rename(columns={"tid": "tm_club_id"}), "team_map_tm")
    tmk = T[T.ok].set_index("tid").key
    # ---------------- referees
    R = t[["game_id", "referee"]].merge(M, left_on="game_id", right_on="sid")
    R = R.dropna(subset=["referee"])
    ref_tm = pd.DataFrame(dict(gid=R.gid, referee=R.referee.astype(str).str.strip(), src="tm"))
    # ---------------- schedule: TM games not in the games table (cup ties, ET finals, ...)
    un = t[~t.game_id.isin(M.sid)].copy()
    un["kh"], un["ka"] = un.home_club_id.map(tmk), un.away_club_id.map(tmk)
    rows = []
    for side in ("kh", "ka"):
        x = un.dropna(subset=[side])
        rows.append(pd.DataFrame(dict(team=x[side], date=pd.to_datetime(x.date), comp="tm:" + x.competition_id,
                                      ctype=x.competition_type_tm, src="tm")))
    sched = pd.concat(rows, ignore_index=True)
    # ---------------- lineups
    L = pd.concat([pd.read_csv(RB / f"tm_game_lineups_1212_part0{i}.csv.gz", low_memory=False,
                               usecols=["game_id", "player_id", "club_id", "player_name", "type", "position",
                                        "team_captain"]) for i in range(1, 5)], ignore_index=True)
    L = L.merge(t[["game_id", "home_club_id", "away_club_id"]], on="game_id").merge(M, left_on="game_id", right_on="sid")
    L["src_side"] = np.where(L.club_id == L.home_club_id, "h", np.where(L.club_id == L.away_club_id, "a", None))
    L = L.dropna(subset=["src_side"])
    L["side"] = np.where(L.swapped, L.src_side.map({"h": "a", "a": "h"}), L.src_side)
    L = L.merge(G[["gid", "date", "kh", "ka"]], on="gid")
    L["team"] = np.where(L.side == "h", L.kh, L.ka)
    lin = pd.DataFrame(dict(gid=L.gid, date=L.date, side=L.side, team=L.team, pid="tm:" + L.player_id.astype(str),
                            name=L.player_name, position=L.position, captain=L.team_captain.fillna(0).astype(int),
                            starter=(L["type"] == "starting_lineup").astype(int), src="tm"))
    lin = lin.drop_duplicates(["gid", "pid"])
    # ---------------- appearances (minutes, goals, assists) for every TM game, matched or not
    A = pd.concat([pd.read_csv(RB / f"tm_appearances_1212_part0{i}.csv.gz", low_memory=False,
                               usecols=["game_id", "player_id", "player_club_id", "date", "competition_id",
                                        "goals", "assists", "minutes_played", "yellow_cards", "red_cards"])
                   for i in (1, 2)], ignore_index=True)
    A = A.merge(M[["sid", "gid"]], left_on="game_id", right_on="sid", how="left").drop(columns="sid")
    A["team"] = A.player_club_id.map(tmk)
    app = pd.DataFrame(dict(src_game="tm:" + A.game_id.astype(str), gid=A.gid.astype("Int64"),
                            date=pd.to_datetime(A.date), team=A.team, pid="tm:" + A.player_id.astype(str),
                            comp=A.competition_id, minutes=A.minutes_played, goals=A.goals, assists=A.assists,
                            yellow=A.yellow_cards, red=A.red_cards, src="tm"))
    # ---------------- half-time from goal minutes
    E = pd.concat([pd.read_csv(RB / f"tm_game_events_1212_part0{i}.csv.gz", low_memory=False,
                               usecols=["game_id", "minute", "type", "club_id", "description"]) for i in (1, 2)])
    E = E[E.type == "Goals"].merge(t[["game_id", "home_club_id", "away_club_id", "home_club_goals",
                                      "away_club_goals"]], on="game_id")
    E["side"] = np.where(E.club_id == E.home_club_id, "h", np.where(E.club_id == E.away_club_id, "a", None))
    # goal-count completeness: events must add up to the final score
    cnt = E.groupby(["game_id", "side"]).size().unstack(fill_value=0).reindex(columns=["h", "a"], fill_value=0)
    tt = t.set_index("game_id")[["home_club_goals", "away_club_goals"]].join(cnt).fillna(0)
    complete = tt.index[(tt.h == tt.home_club_goals) & (tt.a == tt.away_club_goals)]
    check("tm", "goal events add up to the final score", len(tt), len(complete) / len(tt))
    goals = E[E.game_id.isin(complete)].rename(columns={"game_id": "sid"})[["sid", "minute", "side"]]
    Mc = M[M.sid.isin(complete)]
    gk = G.set_index("gid")
    best = None
    for cut in (45, 46, 47, 48):
        H = ht_from_goals(Mc, goals, cut, "tm")
        k = gk.loc[H.gid, ["ht_h", "ht_a"]].to_numpy()
        ok = np.isfinite(k[:, 0])
        ag = ((H.ht_h.to_numpy()[ok] == k[ok, 0]) & (H.ht_a.to_numpy()[ok] == k[ok, 1])).mean()
        check("tm", f"derived half-time (goals with minute <= {cut}) equals games-table half-time", ok.sum(), ag)
        if best is None or ag > best[0]:
            best = (ag, cut, H)
    H = best[2]
    k = gk.loc[H.gid, "ht_h"].to_numpy()
    ht = H[~np.isfinite(k)].assign(rule=f"goal minute <= {best[1]}")
    return dict(ref=ref_tm, sched=sched, lin=lin, app=app, ht=ht)


# ====================================================================================== FotMob (original)
def fotmob_stat(TS, key):
    x = TS[(TS.stat_key == key) & (TS.period == "All")]
    v = pd.to_numeric(x.value, errors="coerce")
    return x.assign(v=v).pivot_table(index="match_id", columns="side", values="v", aggfunc="first")


def part_fotmob(G):
    F = pd.read_csv(RB / "fotmob_matches.csv.gz", low_memory=False)
    F = F[F.finished.astype(str) == "True"].dropna(subset=["home_score"])
    F["date"] = pd.to_datetime(F.kickoff_utc, utc=True).dt.tz_localize(None).dt.normalize()
    S = pd.DataFrame(dict(sid=F.match_id, date=F.date, hid="fm:" + F.home_team_id.astype(str),
                          aid="fm:" + F.away_team_id.astype(str), hs=F.home_score, as_=F.away_score, ctry=None))
    M, T = J.match_source(S, G[G.date >= "2024-06-01"])
    check("fotmob", "matches matched (score agrees)", len(M), M.score_agree.mean(), f"{len(M)} of {len(S)}")
    M = M[M.score_agree]
    write(M, "match_fotmob")
    write(T, "team_map_fotmob")
    TS = pd.read_csv(RB / "fotmob_team_stats.csv.gz", low_memory=False,
                     usecols=["match_id", "period", "side", "stat_key", "value"])
    TS["side"] = TS.side.astype(str).str.lower().str[0]
    keys = TS.stat_key.dropna().unique()
    log("fotmob stat keys with xg/corner:", [k for k in keys if "xg" in k.lower() or "corner" in k.lower()
                                             or "expected" in k.lower()])
    out = {}
    xg = fotmob_stat(TS, "expected_goals")
    co = fotmob_stat(TS, "corners")
    X = M.merge(xg, left_on="sid", right_index=True, how="inner")
    out["xg"] = pd.DataFrame(dict(gid=X.gid, xg_h=np.where(X.swapped, X["a"], X["h"]),
                                  xg_a=np.where(X.swapped, X["h"], X["a"]), src="fotmob"))
    C = M.merge(co, left_on="sid", right_index=True, how="inner")
    C = pd.DataFrame(dict(gid=C.gid, c_h=np.where(C.swapped, C["a"], C["h"]), c_a=np.where(C.swapped, C["h"], C["a"]),
                          src="fotmob"))
    gk = G.set_index("gid")
    k = gk.loc[C.gid, ["c_h", "c_a"]].to_numpy()
    ok = np.isfinite(k[:, 0])
    check("fotmob", "corners equal games-table corners", ok.sum(),
          ((C.c_h.to_numpy()[ok] == k[ok, 0]) & (C.c_a.to_numpy()[ok] == k[ok, 1])).mean())
    check("fotmob", "corner total within 1 of games-table total", ok.sum(),
          (np.abs(C.c_h.to_numpy()[ok] + C.c_a.to_numpy()[ok] - k[ok, 0] - k[ok, 1]) <= 1).mean())
    out["corners"] = C[~ok]
    # half-time from the first-half goals stat is not given; use events
    R = F[["match_id", "referee_name"]].merge(M, left_on="match_id", right_on="sid").dropna(subset=["referee_name"])
    out["ref"] = pd.DataFrame(dict(gid=R.gid, referee=R.referee_name.astype(str).str.strip(), src="fotmob"))
    # lineups (starters, bench, unavailable with injury type); post-match columns (rating, events) are not read
    L = pd.read_csv(RB / "fotmob_lineups.csv.gz", low_memory=False,
                    usecols=["match_id", "side", "role", "player_id", "name", "position_id", "is_captain",
                             "unavailability_type"])
    L["src_side"] = L.side.astype(str).str.lower().str[0]
    L = L.merge(M, left_on="match_id", right_on="sid")
    L["side"] = np.where(L.swapped, L.src_side.map({"h": "a", "a": "h"}), L.src_side)
    L = L.merge(G[["gid", "date", "kh", "ka"]], on="gid")
    L = L[L.role.isin(["starter", "sub", "unavailable"])]
    out["lin"] = pd.DataFrame(dict(gid=L.gid, date=L.date, side=L.side, team=np.where(L.side == "h", L.kh, L.ka),
                                   pid="fm:" + L.player_id.astype("Int64").astype(str), name=L.name,
                                   position=L.position_id.astype(str), captain=(L.is_captain.astype(str) == "True")
                                   .astype(int), starter=(L.role == "starter").astype(int),
                                   unavailable=L.unavailability_type.where(L.role == "unavailable"), src="fotmob"))
    # player minutes / goals / assists (post-match, used only for later games' player history)
    P = pd.read_csv(RB / "fotmob_player_stats.csv.gz", low_memory=False, nrows=2)
    cols = [c for c in ("match_id", "player_id", "team_id", "minutes_played", "goals", "assists", "expected_goals",
                        "expected_assists") if c in P.columns]
    P = pd.read_csv(RB / "fotmob_player_stats.csv.gz", low_memory=False, usecols=cols)
    P = P.merge(F[["match_id", "date", "home_team_id", "away_team_id"]], on="match_id")
    tmap = T[T.ok].set_index("tid").key
    out["app"] = pd.DataFrame(dict(src_game="fm:" + P.match_id.astype(str),
                                   gid=P.match_id.map(M.set_index("sid").gid).astype("Int64"), date=P.date,
                                   team=("fm:" + P.team_id.astype("Int64").astype(str)).map(tmap),
                                   pid="fm:" + P.player_id.astype("Int64").astype(str), comp="fotmob",
                                   minutes=pd.to_numeric(P.minutes_played, errors="coerce"),
                                   goals=pd.to_numeric(P.get("goals"), errors="coerce").fillna(0),
                                   assists=pd.to_numeric(P.get("assists"), errors="coerce").fillna(0),
                                   xg=pd.to_numeric(P.get("expected_goals"), errors="coerce"),
                                   xa=pd.to_numeric(P.get("expected_assists"), errors="coerce"), src="fotmob"))
    # half-time from goal events
    E = pd.read_csv(RB / "fotmob_events.csv.gz", low_memory=False, nrows=2) if (RB / "fotmob_events.csv.gz").exists() \
        else None
    return out, M, F


# ====================================================================================== generic helpers for the rest
def by_name(df, prefix, date, home, away, hs, as_, ctry):
    return pd.DataFrame(dict(sid=df.index, date=pd.to_datetime(df[date]).dt.tz_localize(None).dt.normalize()
                             if getattr(pd.to_datetime(df[date]).dt, "tz", None) is not None
                             else pd.to_datetime(df[date]).dt.normalize(),
                             hid=prefix + df[home].astype(str), aid=prefix + df[away].astype(str),
                             hs=df[hs], as_=df[as_], ctry=ctry))


def orient(X, hcol, acol, outh, outa):
    return pd.DataFrame({"gid": X.gid.to_numpy(), outh: np.where(X.swapped, X[acol], X[hcol]),
                         outa: np.where(X.swapped, X[hcol], X[acol])})


def fill_missing(G, D, cols, src, source_name):
    """Keep rows of D (gid + 2 value columns) whose games-table values are missing; check the rest."""
    gk = G.set_index("gid")
    k = gk.loc[D.gid, cols].to_numpy(float)
    v = D[cols].to_numpy(float)
    ok = np.isfinite(k[:, 0]) & np.isfinite(v[:, 0])
    check(source_name, f"{'/'.join(cols)} equal games table", ok.sum(), ((v[ok] == k[ok]).all(1)).mean() if ok.sum() else 0)
    return D[~np.isfinite(k[:, 0]) & np.isfinite(v[:, 0])].assign(src=src)


def ht_check_goals(G, M, goals, src, cuts=(45,)):
    """goals: sid, minute, side. Only games whose goal rows add up to the source final score are used."""
    best = None
    gk = G.set_index("gid")
    for cut in cuts:
        H = ht_from_goals(M, goals, cut, src)
        k = gk.loc[H.gid, ["ht_h", "ht_a"]].to_numpy()
        ok = np.isfinite(k[:, 0])
        ag = ((H.ht_h.to_numpy()[ok] == k[ok, 0]) & (H.ht_a.to_numpy()[ok] == k[ok, 1])).mean() if ok.sum() else 0
        check(src, f"derived half-time (goal minute <= {cut}) equals games-table half-time", ok.sum(), ag)
        if best is None or ag > best[0]:
            best = (ag, cut, H)
    H = best[2]
    return H[~np.isfinite(gk.loc[H.gid, "ht_h"].to_numpy())].assign(rule=f"goal minute <= {best[1]}")


def complete_goals(goals, finals):
    """finals: sid -> (hs, as_); keep goals of games whose rows add up to the final score."""
    c = goals.groupby(["sid", "side"]).size().unstack(fill_value=0).reindex(columns=["h", "a"], fill_value=0)
    f = finals.set_index("sid")[["hs", "as_"]].join(c).fillna(0)
    ok = f.index[(f.h == f.hs) & (f.a == f.as_)]
    return goals[goals.sid.isin(ok)], ok


# ====================================================================================== FBref via worldfootballR_data
def part_fbref(G):
    W = pd.read_csv(RB / "worldfootballr_match_results.csv.gz", low_memory=False)
    W = W[(W.Gender == "M")].dropna(subset=["HomeGoals", "AwayGoals"]).reset_index(drop=True)
    cm = {"ENG": "england", "ESP": "spain", "GER": "germany", "ITA": "italy", "NED": "netherlands",
          "POR": "portugal", "USA": "united-states", "BRA": "brazil", "FRA": "france"}
    W = W[pd.to_datetime(W.Date) >= "2013-07-01"]
    S = by_name(W, "fb:" + W.Country + ":", "Date", "Home", "Away", "HomeGoals", "AwayGoals", W.Country.map(cm))
    M, T = J.match_source(S, G[G.date >= "2013-06-01"])
    check("fbref", "matches matched (score agrees)", len(M), M.score_agree.mean(), f"{len(M)} of {len(S)}")
    M = M[M.score_agree]
    write(M, "match_fbref")
    X = M.merge(W[["Home_xG", "Away_xG"]], left_on="sid", right_index=True).dropna(subset=["Home_xG"])
    xg = orient(X, "Home_xG", "Away_xG", "xg_h", "xg_a").assign(src="fbref")
    R = M.merge(W[["Referee"]], left_on="sid", right_index=True).dropna(subset=["Referee"])
    ref = pd.DataFrame(dict(gid=R.gid, referee=R.Referee.astype(str).str.strip(), src="fbref"))
    return dict(xg=xg, ref=ref)


# ====================================================================================== Premier League SDP (original)
def part_sdp(G):
    P = pd.read_csv(RB / "pl_sdp_matches.csv").dropna(subset=["home_score"]).reset_index(drop=True)
    P["date"] = pd.to_datetime(P.kickoff_utc, utc=True).dt.tz_convert("Europe/London").dt.tz_localize(None)
    S = by_name(P, "sdp:", "date", "home_team_id", "away_team_id", "home_score", "away_score", "england")
    M, T = J.match_source(S, G[G.date >= "2021-06-01"])
    check("pl_sdp", "matches matched (score agrees)", len(M), M.score_agree.mean(), f"{len(M)} of {len(S)}")
    M = M[M.score_agree]
    TS = pd.read_csv(RB / "pl_sdp_team_stats.csv.gz", low_memory=False)
    TS = TS[TS.stat_name == "expectedGoals"]
    TS["side"] = TS.side.str.lower().str[0]
    x = TS.pivot_table(index="match_id", columns="side", values="value", aggfunc="first")
    P2 = P[["match_id"]].join(x, on="match_id")
    X = M.merge(P2, left_on="sid", right_index=True).dropna(subset=["h", "a"])
    xg = orient(X, "h", "a", "xg_h", "xg_a").assign(src="pl_sdp")
    return dict(xg=xg)


# ====================================================================================== J.League Data Site (original)
def part_jl(G):
    Jm = pd.read_csv(RB / "jleague_matches_1212.csv.gz", low_memory=False).dropna(subset=["home_goals"])
    Jm = Jm.reset_index(drop=True)
    S = by_name(Jm, "jl:", "date", "home_team_ja", "away_team_ja", "home_goals", "away_goals", "japan")
    M, T = J.match_source(S, G[G.date >= "2020-12-01"])
    check("jleague", "matches matched (score agrees)", len(M), M.score_agree.mean(), f"{len(M)} of {len(S)}")
    M = M[M.score_agree]
    X = M.merge(Jm[["ht_home", "ht_away", "ck_home", "ck_away", "referee"]], left_on="sid", right_index=True)
    ht = fill_missing(G, orient(X, "ht_home", "ht_away", "ht_h", "ht_a"), ["ht_h", "ht_a"], "jleague", "jleague")
    co = fill_missing(G, orient(X, "ck_home", "ck_away", "c_h", "c_a"), ["c_h", "c_a"], "jleague", "jleague")
    R = X.dropna(subset=["referee"])
    ref = pd.DataFrame(dict(gid=R.gid, referee=R.referee.astype(str).str.replace(r"\s+", " ", regex=True), src="jleague"))
    unmatched = Jm.drop(index=M.sid)
    return dict(ht=ht, corners=co, ref=ref), unmatched


# ====================================================================================== bundesliga.com (original)
def part_bl(G):
    B = pd.read_csv(RB / "bundesliga_matches_1212.csv.gz").dropna(subset=["home_goals"]).reset_index(drop=True)
    B["date"] = pd.to_datetime(B.kickoff_utc, utc=True).dt.tz_convert("Europe/Berlin").dt.tz_localize(None)
    S = by_name(B, "bl:", "date", "home_team", "away_team", "home_goals", "away_goals", "germany")
    M, T = J.match_source(S, G[G.date >= "2021-06-01"])
    check("bundesliga", "matches matched (score agrees)", len(M), M.score_agree.mean(), f"{len(M)} of {len(S)}")
    M = M[M.score_agree]
    X = M.merge(B[["ht_home", "ht_away", "referee"]], left_on="sid", right_index=True)
    ht = fill_missing(G, orient(X, "ht_home", "ht_away", "ht_h", "ht_a"), ["ht_h", "ht_a"], "bundesliga", "bundesliga")
    R = X.dropna(subset=["referee"])
    return dict(ht=ht, ref=pd.DataFrame(dict(gid=R.gid, referee=R.referee.astype(str), src="bundesliga")))


# ====================================================================================== 11v11 (original)
def part_m11(G):
    m = pd.concat([pd.read_csv(RB / "m11_matches.csv"), pd.read_csv(RB / "m11x_matches.csv")], ignore_index=True)
    for c in ("home_score", "away_score"):
        m[c] = pd.to_numeric(m[c], errors="coerce")       # "1 (3)" = penalties: dropped (extra-time games)
    m = m.dropna(subset=["home_score", "away_score"]).drop_duplicates("source_game_id").reset_index(drop=True)
    ctry = m.competition.map({"EFL Championship": "england", "Premier League": "england"})
    S = by_name(m, "m11:", "date", "home_team", "away_team", "home_score", "away_score", ctry)
    S["sid"] = m.source_game_id
    Gs = G[(G.date >= "2021-06-01")]
    M, T = J.match_source(S, Gs)
    check("11v11", "matches matched (score agrees)", len(M), M.score_agree.mean(), f"{len(M)} of {len(S)}")
    M = M[M.score_agree]
    g = pd.concat([pd.read_csv(RB / "m11_goals.csv"), pd.read_csv(RB / "m11x_goals.csv")], ignore_index=True)
    g = g.rename(columns={"source_game_id": "sid"})
    g["side"] = g.side.str[0]
    g["minute"] = pd.to_numeric(g.minute.astype(str).str.extract(r"^(\d+)")[0], errors="coerce")   # 45+2 -> 45
    gg, ok = complete_goals(g[["sid", "minute", "side"]].dropna(), S[["sid", "hs", "as_"]])
    check("11v11", "goal rows add up to the final score", len(S), len(ok) / len(S))
    ht = ht_check_goals(G, M[M.sid.isin(ok)], gg, "11v11", cuts=(45, 46))
    R = m.dropna(subset=["referee"]).merge(M, left_on="source_game_id", right_on="sid")
    ref = pd.DataFrame(dict(gid=R.gid, referee=R.referee.astype(str).str.strip(), src="11v11"))
    return dict(ht=ht, ref=ref)


# ====================================================================================== internationals (martj42, CC0)
def part_intl(G):
    r = pd.read_csv(RB / "martj42_results.csv.gz").dropna(subset=["home_score"])
    r = r[pd.to_datetime(r.date) >= "2005-01-01"].reset_index(drop=True)
    S = by_name(r, "mj:", "date", "home_team", "away_team", "home_score", "away_score", None)
    Gi = G[G.country == "nat"]
    M, T = J.match_source(S, Gi)
    check("martj42", "matches matched (score agrees)", len(M), M.score_agree.mean(), f"{len(M)} of {len(S)}")
    M = M[M.score_agree]
    g = pd.read_csv(RB / "martj42_goalscorers.csv.gz")
    g = g.merge(r.reset_index()[["index", "date", "home_team", "away_team"]], on=["date", "home_team", "away_team"])
    g["sid"] = g["index"]
    g["side"] = np.where(g.team == g.home_team, "h", np.where(g.team == g.away_team, "a", None))
    gg, ok = complete_goals(g.dropna(subset=["side", "minute"])[["sid", "minute", "side"]], S[["sid", "hs", "as_"]])
    check("martj42", "goal rows add up to the final score (2005+)", len(S), len(ok) / len(S))
    ht = ht_check_goals(G, M[M.sid.isin(ok)], gg, "martj42", cuts=(45, 46))
    return dict(ht=ht)


# ====================================================================================== Brasileirao 2021-24 (original)
def part_bra(G):
    b = pd.read_csv(RB / "brasileirao_games.csv").dropna(subset=["home_ft"]).reset_index(drop=True)
    st = pd.read_csv(RB / "brasileirao_team_game_stats.csv")
    S = by_name(b, "br:", "date", "home_team", "away_team", "home_ft", "away_ft", "brazil")
    M, T = J.match_source(S, G[G.date >= "2021-01-01"])
    check("brasileirao", "matches matched (score agrees)", len(M), M.score_agree.mean(), f"{len(M)} of {len(S)}")
    M = M[M.score_agree]
    st = st[st.stats_present == 1]
    h = b.reset_index().merge(st[["source_game_id", "team", "corners"]], left_on=["source_game_id", "home_team"],
                              right_on=["source_game_id", "team"]).set_index("index").corners
    a = b.reset_index().merge(st[["source_game_id", "team", "corners"]], left_on=["source_game_id", "away_team"],
                              right_on=["source_game_id", "team"]).set_index("index").corners
    b["ch"], b["ca"] = h, a
    X = M.merge(b[["ch", "ca"]], left_on="sid", right_index=True).dropna(subset=["ch", "ca"])
    co = fill_missing(G, orient(X, "ch", "ca", "c_h", "c_a"), ["c_h", "c_a"], "brasileirao", "brasileirao")
    return dict(corners=co)


PARTS = {"fbref": part_fbref, "sdp": part_sdp, "bl": part_bl, "m11": part_m11, "intl": part_intl, "bra": part_bra}


# ====================================================================================== combine
def ref_key(name, country):
    """Canonical referee key: country|first initial|surname (ascii, lower). 'Kevin Friend', 'K Friend' and
    'K. Friend' share one key; names without a space (CJK) are kept whole."""
    n = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().strip()
    if not n:
        return f"{country}|{str(name).strip()}"
    n = norm(n)
    parts = n.split()
    if len(parts) == 1:
        return f"{country}|{parts[0]}"
    return f"{country}|{parts[0][0]}|{parts[-1]}"


def combine(G):
    def load(names):
        fr = [pd.read_parquet(TB / f"{n}.parquet") for n in names if (TB / f"{n}.parquet").exists()]
        return pd.concat(fr, ignore_index=True)
    pri = {"tm": 0, "fotmob": 1, "pl_sdp": 1, "fbref": 2, "bundesliga": 3, "jleague": 4, "11v11": 5, "fdcouk": 6,
           "martj42": 0, "brasileirao": 2}
    # referees (+ football-data.co.uk English/Scottish referees joined by the best round)
    R = load(["tm_ref", "fotmob_ref", "fbref_ref", "bl_ref", "jl_ref", "m11_ref"])
    fd = PRIV0 / "best/referee_join.parquet"
    if fd.exists():
        f = pd.read_parquet(fd)
        R = pd.concat([R, pd.DataFrame(dict(gid=f.gid, referee=f.ref, src="fdcouk"))], ignore_index=True)
    R = R[R.referee.astype(str).str.len() > 1]
    R["pri"] = R.src.map(pri)
    R = R.sort_values(["gid", "pri"])
    ctry = G.set_index("gid").country
    R["country"] = R.gid.map(ctry)
    R["ref_key"] = [ref_key(a, b) for a, b in zip(R.referee, R.country)]
    # agreement between sources on the same game (same key)
    D = R.groupby("gid").ref_key.nunique()
    multi = R.groupby("gid").size() > 1
    check("referees", "sources agree on the referee key where 2+ sources name one", int(multi.sum()),
          float((D[multi] == 1).mean()))
    write(R.drop_duplicates("gid")[["gid", "referee", "ref_key", "src"]], "referees")
    X = load(["fotmob_xg", "sdp_xg", "fbref_xg"])
    X["pri"] = X.src.map(pri)
    X["xg_h"], X["xg_a"] = pd.to_numeric(X.xg_h, errors="coerce"), pd.to_numeric(X.xg_a, errors="coerce")
    X = X.dropna(subset=["xg_h", "xg_a"]).sort_values(["gid", "pri"])
    both = X[X.gid.duplicated(keep=False)]
    if len(both):
        w = both.pivot_table(index="gid", columns="src", values="xg_h", aggfunc="first")
        for a, b in (("fotmob", "fbref"), ("pl_sdp", "fbref"), ("fotmob", "pl_sdp")):
            if a in w and b in w:
                z = w[[a, b]].dropna()
                if len(z):
                    check("xg", f"{a} vs {b} home xG: correlation (agree column)", len(z), float(np.corrcoef(z[a], z[b])[0, 1]),
                          f"mean {z[a].mean():.3f} vs {z[b].mean():.3f}")
    write(X.drop_duplicates("gid")[["gid", "xg_h", "xg_a", "src"]], "xg")
    H = load(["tm_ht", "intl_ht", "m11_ht", "jl_ht", "bl_ht"])
    H["pri"] = H.src.map(pri)
    write(H.sort_values(["gid", "pri"]).drop_duplicates("gid")[["gid", "ht_h", "ht_a", "src"]], "ht_extra")
    C = load(["fotmob_corners", "jl_corners", "bra_corners"])
    C["pri"] = C.src.map(pri)
    write(C.sort_values(["gid", "pri"]).drop_duplicates("gid")[["gid", "c_h", "c_a", "src"]], "corners_extra")
    L = load(["tm_lin", "fotmob_lin"])
    write(L, "lineups")
    A = load(["tm_app", "fotmob_app"])
    A["gid"] = A.gid.astype("Int64")
    write(A, "appearances")
    S = load(["tm_sched"])
    write(S, "sched_extra")


def main(parts):
    G = games()
    if "tm" in parts or "all" in parts:
        for k, v in part_tm(G).items():
            write(v, f"tm_{k}")
    if "fotmob" in parts or "all" in parts:
        out, M, F = part_fotmob(G)
        for k, v in out.items():
            write(v, f"fotmob_{k}")
    if "jl" in parts or "all" in parts:
        out, un = part_jl(G)
        for k, v in out.items():
            write(v, f"jl_{k}")
    for name, fn in PARTS.items():
        if name in parts or "all" in parts:
            log("part", name)
            for k, v in fn(G).items():
                write(v, f"{name}_{k}")
    if "combine" in parts or "all" in parts:
        combine(G)
    pd.DataFrame(CHECKS).to_csv(TB / f"checks_{'_'.join(parts)}.csv", index=False)

if __name__ == "__main__":
    main(sys.argv[1:] or ["all"])
