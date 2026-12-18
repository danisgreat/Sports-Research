"""Soccer improve_data feature module (18 December 2026). Pure functions, no network.

Interface for the MODEL agent (kept stable):

    import features as F
    GF = F.load_game_features()            # gid + every column in F.FEATURES (walk-forward: each value uses only games
                                           # dated before the game's own date); NaN where the source has no data
    ST = F.load_state()                    # latest state (data end) for live requests: referees, team xG form, players
    x  = F.live_features(game, ST)         # same columns for one request dict: home, away (team keys), date,
                                           # info={"referee": ..., "lineups": {"home": [...], "away": [...]}}
    p2 = F.apply_logit(p, X, coefs)        # logit(p) + sum_j coefs[j] * X[j] (NaN features count as 0)
    F.COEFS                                # coefficients fitted on development years only (see eval_features.py),
                                           # per family ("ft", "fh", "corners"); {} until eval_features.py has run

FEATURES (all pre-game; h = games-table home side, a = away):
- ref_res_ft, ref_res_fh, ref_res_c : referee's shrunk mean residual (actual minus stage-1 model mean) of 90-minute
  goals, first-half goals and corners in his earlier games, sum / (n + K_REF). Referee from TM, FotMob, FBref,
  football-data.co.uk, bundesliga.com, J.League, 11v11 (tables/referees.parquet).
- ref_n : number of earlier games of that referee with a residual.
- xg_tot : xG-based expected total = (xgf_h + xga_a + xgf_a + xga_h) / 2 from exponentially weighted team xG form
  (half-life XG_HL games), only when both teams have at least XG_MIN xG games in the last 240 days.
- xg_gap : log(xg_tot / g_tot), where g_tot is the same construction from actual goals on the same games (how far the
  teams' recent xG runs ahead of their goals).
- xg_diff : (xgf_h - xga_h) - (xgf_a - xga_a), xG-form strength difference.
- lu_att_h, lu_att_a : starting XI attacking value minus the team's typical XI value: sum over starters of shrunk
  (goals + assists) per 90 in the last 365 days (same source's appearances), minus the mean of the team's previous
  LU_TYP XIs. Needs the XI (TM / FotMob tables, or the request's Lineups line).
- lu_reg_h, lu_reg_a : mean over starters of their minutes for this team in the last 365 days / 90 (full games played
  for the team), minus the team's typical value (negative = rotated or weakened XI).
- lu_gk_h, lu_gk_a : 1 if the starting goalkeeper did not start the team's previous game in the same source.
- lu_chg_h, lu_chg_a : number of starters who did not start the team's previous game in the same source.
- rest_h, rest_a : days since the team's previous game counting cup / continental games that are missing from the
  games table (tables/sched_extra.parquet), capped at 14; g14_h, g14_a : games in the previous 14 days, same schedule.
- xrest_h, xrest_a : 1 if the completed schedule changes the team's rest days compared with the games table alone.
"""
from __future__ import annotations

import json
import math
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer/improve_data"
K_REF = 30.0
XG_HL = 8.0
XG_MIN = 5
LU_WINDOW = 365
LU_PRIOR_MIN = 900.0      # prior minutes for the per-90 shrinkage
LU_TYP = 10
FEATURES = ["ref_res_ft", "ref_res_fh", "ref_res_c", "ref_n", "xg_tot", "xg_gap", "xg_diff",
            "lu_att_h", "lu_att_a", "lu_reg_h", "lu_reg_a", "lu_gk_h", "lu_gk_a", "lu_chg_h", "lu_chg_a",
            "rest_h", "rest_a", "g14_h", "g14_a", "xrest_h", "xrest_a"]
_coef_file = HERE / "results/feature_coefs.json"
COEFS = json.loads(_coef_file.read_text()) if _coef_file.exists() else {}


# ----------------------------------------------------------------------------------------------- small helpers
def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def ref_key(name, country):
    """Canonical referee key country|initial|surname (see build_tables.ref_key; identical)."""
    n = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().strip()
    if not n:
        return f"{country}|{str(name).strip()}"
    parts = norm(n).split()
    if len(parts) == 1:
        return f"{country}|{parts[0]}"
    return f"{country}|{parts[0][0]}|{parts[-1]}"


def apply_logit(p, X, coefs):
    """p: array of probabilities; X: DataFrame/dict of feature arrays; coefs: {feature: beta}. NaN features add 0."""
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    z = np.log(p / (1 - p))
    for k, b in (coefs or {}).items():
        v = np.asarray(X[k], float)
        z = z + b * np.where(np.isfinite(v), v, 0.0)
    return 1 / (1 + np.exp(-z))


# ----------------------------------------------------------------------------------------------- referee
def referee_residuals(R, K=K_REF):
    """R: DataFrame gid, date, ref_key, r_ft, r_fh, r_c (residual = actual - walk-forward model mean, NaN if
    unknown). Returns DataFrame gid, ref_res_ft, ref_res_fh, ref_res_c, ref_n using only earlier dates (games on the
    same day do not see each other)."""
    R = R.sort_values("date").reset_index(drop=True)
    out = np.full((len(R), 4), np.nan)
    acc = {}
    for _, grp in R.groupby("date", sort=True):
        idx = grp.index.to_numpy()
        for i, k in zip(idx, grp.ref_key.to_numpy()):
            a = acc.get(k)
            if a is None:
                out[i] = (0.0, 0.0, 0.0, 0)
            else:
                out[i] = (a[0] / (a[3] + K), a[1] / (a[4] + K), a[2] / (a[5] + K), a[3])
        for k, rf, rh, rc in zip(grp.ref_key.to_numpy(), grp.r_ft.to_numpy(), grp.r_fh.to_numpy(), grp.r_c.to_numpy()):
            a = acc.setdefault(k, [0.0, 0.0, 0.0, 0, 0, 0])
            if np.isfinite(rf):
                a[0] += rf; a[3] += 1
            if np.isfinite(rh):
                a[1] += rh; a[4] += 1
            if np.isfinite(rc):
                a[2] += rc; a[5] += 1
    return pd.DataFrame(dict(gid=R.gid, ref_res_ft=out[:, 0], ref_res_fh=out[:, 1], ref_res_c=out[:, 2],
                             ref_n=out[:, 3])), acc


# ----------------------------------------------------------------------------------------------- xG form
def team_xg_form(X, hl=XG_HL, min_games=XG_MIN, window_days=240):
    """X: DataFrame gid, date, kh, ka, xg_h, xg_a, g_h, g_a (one row per game with xG). Returns per (gid, side)
    pre-game EW means xgf, xga, gf, ga, and n recent games, plus the final state per team."""
    rows = []
    for side, t, o in (("h", "kh", "ka"), ("a", "ka", "kh")):
        f = "h" if side == "h" else "a"
        g = "a" if side == "h" else "h"
        rows.append(pd.DataFrame(dict(gid=X.gid, date=X.date, side=side, team=X[t], xgf=X["xg_" + f],
                                      xga=X["xg_" + g], gf=X["g_" + f], ga=X["g_" + g])))
    T = pd.concat(rows).sort_values(["team", "date", "gid"]).reset_index(drop=True)
    lam = 0.5 ** (1 / hl)
    res = np.full((len(T), 5), np.nan)
    state = {}
    for team, grp in T.groupby("team", sort=False):
        idx = grp.index.to_numpy()
        d = grp.date.to_numpy("datetime64[D]").astype(np.int64)
        v = grp[["xgf", "xga", "gf", "ga"]].to_numpy(float)
        s = np.zeros(4); w = 0.0
        for j in range(len(idx)):
            recent = np.sum((d[:j] >= d[j] - window_days))
            if w > 0 and recent >= min_games:
                res[idx[j], :4] = s / w
            res[idx[j], 4] = recent
            # same-day duplicates are impossible for one team; update after use
            s = lam * s + v[j]; w = lam * w + 1.0
        state[team] = dict(xgf=s[0] / w, xga=s[1] / w, gf=s[2] / w, ga=s[3] / w, last=str(grp.date.iloc[-1].date()),
                           n_recent=int(np.sum(d >= d[-1] - window_days)))
    T[["xgf_pre", "xga_pre", "gf_pre", "ga_pre", "n_recent"]] = res
    return T, state


def xg_game_features(T):
    """T from team_xg_form; returns gid, xg_tot, xg_gap, xg_diff."""
    h = T[T.side == "h"].set_index("gid")
    a = T[T.side == "a"].set_index("gid")
    j = h.join(a, lsuffix="_h", rsuffix="_a", how="inner")
    return xg_from_forms(j.xgf_pre_h, j.xga_pre_h, j.gf_pre_h, j.ga_pre_h,
                         j.xgf_pre_a, j.xga_pre_a, j.gf_pre_a, j.ga_pre_a).assign(gid=j.index.to_numpy())


def xg_from_forms(xgf_h, xga_h, gf_h, ga_h, xgf_a, xga_a, gf_a, ga_a):
    xgf_h, xga_h, gf_h, ga_h, xgf_a, xga_a, gf_a, ga_a = (np.atleast_1d(np.asarray(v, float)) for v in
                                                          (xgf_h, xga_h, gf_h, ga_h, xgf_a, xga_a, gf_a, ga_a))
    xt = (np.asarray(xgf_h, float) + np.asarray(xga_a, float) + np.asarray(xgf_a, float) + np.asarray(xga_h, float)) / 2
    gt = (np.asarray(gf_h, float) + np.asarray(ga_a, float) + np.asarray(gf_a, float) + np.asarray(ga_h, float)) / 2
    with np.errstate(divide="ignore", invalid="ignore"):
        gap = np.log(np.clip(xt, 0.2, None) / np.clip(gt, 0.2, None))
    diff = (np.asarray(xgf_h, float) - np.asarray(xga_h, float)) - (np.asarray(xgf_a, float) - np.asarray(xga_a, float))
    return pd.DataFrame(dict(xg_tot=xt, xg_gap=gap, xg_diff=diff))


# ----------------------------------------------------------------------------------------------- lineups
def player_window(app, keys, window=LU_WINDOW):
    """app: appearances pid, date, team, minutes, ga (goals+assists). keys: DataFrame pid, date, team (one row per
    starter). Returns arrays (minutes_all, ga_all, minutes_team) over [date - window, date) per key row."""
    app = app.sort_values(["pid", "date"])
    keys = keys.reset_index(drop=True)
    out = np.zeros((len(keys), 3))
    ap = {pid: g for pid, g in app.groupby("pid", sort=False)}
    for pid, kg in keys.groupby("pid", sort=False):
        g = ap.get(pid)
        if g is None:
            continue
        d = g.date.to_numpy("datetime64[D]").astype(np.int64)
        cm = np.concatenate([[0], np.cumsum(g.minutes.to_numpy(float))])
        cg = np.concatenate([[0], np.cumsum(g.ga.to_numpy(float))])
        tm = g.team.to_numpy()
        kd = kg.date.to_numpy("datetime64[D]").astype(np.int64)
        hi = np.searchsorted(d, kd, side="left")
        lo = np.searchsorted(d, kd - window, side="left")
        out[kg.index, 0] = cm[hi] - cm[lo]
        out[kg.index, 1] = cg[hi] - cg[lo]
        mins = g.minutes.to_numpy(float)
        for r, (l_, h_, team) in enumerate(zip(lo, hi, kg.team.to_numpy())):
            out[kg.index[r], 2] = mins[l_:h_][tm[l_:h_] == team].sum()
    return out


def lineup_values(minutes_all, ga_all, minutes_team, prior_rate):
    """Per starter: shrunk G+A per 90 and minutes for the team (share of 365 days of 90-minute games is applied by
    the caller)."""
    rate = (ga_all + prior_rate * LU_PRIOR_MIN / 90.0) / (minutes_all / 90.0 + LU_PRIOR_MIN / 90.0)
    return rate, minutes_team


# ----------------------------------------------------------------------------------------------- rest / schedule
def rest_features(team_games, extra, cap=14):
    """team_games: gid, side, team, date (games table). extra: team, date (team-games missing from the games
    table). Returns gid-side rows with rest (days, capped), g14 (games in previous 14 days) and xrest flag."""
    base = team_games[["team", "date"]].assign(x=0)
    allg = pd.concat([base, extra[["team", "date"]].assign(x=1)], ignore_index=True)
    allg = allg.drop_duplicates(["team", "date"]).sort_values(["team", "date"])
    out = []
    by_all = {t: g.date.to_numpy("datetime64[D]").astype(np.int64) for t, g in allg.groupby("team")}
    by_base = {t: g.date.to_numpy("datetime64[D]").astype(np.int64)
               for t, g in base.drop_duplicates(["team", "date"]).sort_values(["team", "date"]).groupby("team")}
    tg = team_games.reset_index(drop=True)
    rest = np.full(len(tg), np.nan); rest0 = np.full(len(tg), np.nan); g14 = np.zeros(len(tg))
    for t, kg in tg.groupby("team", sort=False):
        kd = kg.date.to_numpy("datetime64[D]").astype(np.int64)
        da = by_all.get(t, np.array([], np.int64)); db = by_base.get(t, np.array([], np.int64))
        ia = np.searchsorted(da, kd, side="left"); ib = np.searchsorted(db, kd, side="left")
        ra = np.where(ia > 0, kd - da[np.maximum(ia - 1, 0)], cap).astype(float)
        rb = np.where(ib > 0, kd - db[np.maximum(ib - 1, 0)], cap).astype(float)
        rest[kg.index] = np.minimum(ra, cap); rest0[kg.index] = np.minimum(rb, cap)
        g14[kg.index] = ia - np.searchsorted(da, kd - 14, side="left")
    tg["rest"], tg["g14"], tg["xrest"] = rest, g14, (rest != rest0).astype(float)
    return tg


# ----------------------------------------------------------------------------------------------- model design
def design(D, fam):
    """Feature groups used by eval_features.py -> dict name -> DataFrame of model columns aligned with D.
    D: DataFrame with the FEATURES columns and "mean" (the base model's predicted mean for the family, same units as
    the family: 90-minute goals, first-half goals or corners). fam: "ft", "fh" or "corners".
    Apply a group with apply_logit(p, design(D, fam)[group], COEFS[fam][group]["coefs"])."""
    mean = D["mean"].to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        xvm = np.log(np.clip(D.xg_tot.to_numpy(float), 0.2, None)) - np.log(np.clip(mean, 0.05, None))
        if fam == "fh":
            xvm = np.log(np.clip(D.xg_tot.to_numpy(float) * 0.45, 0.1, None)) - np.log(np.clip(mean, 0.05, None))
    rf = {"ft": "ref_res_ft", "fh": "ref_res_fh", "corners": "ref_res_c"}[fam]
    g = {
        "referee": pd.DataFrame({"ref": D[rf]}),
        "xg_form": pd.DataFrame({"xg_vs_model": xvm, "xg_gap": D.xg_gap, "abs_xg_diff": D.xg_diff.abs()}),
        "lineups": pd.DataFrame({"lu_att": D.lu_att_h + D.lu_att_a, "lu_reg": D.lu_reg_h + D.lu_reg_a,
                                 "lu_gk": D.lu_gk_h + D.lu_gk_a, "lu_chg": D.lu_chg_h + D.lu_chg_a}),
        "lineups_att_only": pd.DataFrame({"lu_att": D.lu_att_h + D.lu_att_a}),
        "rest_completed_schedule": pd.DataFrame({"rest": D.rest_h.fillna(7) + D.rest_a.fillna(7) - 14,
                                                 "g14": D.g14_h.fillna(2) + D.g14_a.fillna(2) - 4}),
    }
    # rest is only defined where at least one side has extra (cup) games in the schedule
    g["rest_completed_schedule"][~(D.rest_h.notna() | D.rest_a.notna()).to_numpy()] = np.nan
    g["xg_vs_model_only"] = g["xg_form"][["xg_vs_model"]]
    g["lineups_att+xg_vs_model"] = pd.concat([g["lineups_att_only"], g["xg_form"][["xg_vs_model"]]], axis=1)
    return g


def recommended(fam):
    """Groups whose frozen development-year coefficients improved test-year log loss (interval below 0)."""
    return {k: v for k, v in COEFS.get(fam, {}).items() if v.get("recommended")}



# ----------------------------------------------------------------------------------------------- loading
def load_game_features(columns=None):
    """gid + features (walk-forward) from the private table written by build_features.py."""
    f = PRIV / "tables/game_features.parquet"
    G = pd.read_parquet(f)
    if columns:
        G = G[["gid"] + [c for c in columns if c in G.columns]]
    return G


def augmented_games(games=None):
    """The games table with half-time scores and corners filled from tables/ht_extra.parquet and
    tables/corners_extra.parquet where the games table has none. Adds ht_src / c_src ("games" or the filling source)
    so a refit can weight or drop them. games: the games table (gid = row number) or None to read it."""
    G = pd.read_parquet(PRIV.parent / "tables/games.parquet") if games is None else games.copy()
    if "gid" not in G:
        G["gid"] = np.arange(len(G))
    G["ht_src"] = np.where(G.ht_h.notna(), "games", None)
    G["c_src"] = np.where(G.c_h.notna(), "games", None)
    H = pd.read_parquet(PRIV / "tables/ht_extra.parquet").set_index("gid")
    C = pd.read_parquet(PRIV / "tables/corners_extra.parquet").set_index("gid")
    ih = G.gid.isin(H.index) & G.ht_h.isna()
    G.loc[ih, "ht_h"] = G.loc[ih, "gid"].map(H.ht_h).astype(float)
    G.loc[ih, "ht_a"] = G.loc[ih, "gid"].map(H.ht_a).astype(float)
    G.loc[ih, "ht_src"] = G.loc[ih, "gid"].map(H.src)
    ic = G.gid.isin(C.index) & G.c_h.isna()
    G.loc[ic, "c_h"] = G.loc[ic, "gid"].map(C.c_h).astype(float)
    G.loc[ic, "c_a"] = G.loc[ic, "gid"].map(C.c_a).astype(float)
    G.loc[ic, "c_src"] = G.loc[ic, "gid"].map(C.src)
    return G


def load_state():
    """Latest state for live requests (written by build_features.py): dict with 'referees' {ref_key: [sum_ft, sum_fh,
    sum_c, n_ft, n_fh, n_c]}, 'xg_form' {team: {...}}, 'players' DataFrame (pid, name_norm, team, minutes_all,
    ga_all, minutes_team, last), 'team_typ' {team: {'att': .., 'reg': ..}}, 'data_end'."""
    import gzip
    cf, cp = HERE / "params/live_state.json.gz", HERE / "params/live_players.csv.gz"
    if cf.exists():                                   # committed copy (preferred: what predict code may rely on)
        with gzip.open(cf, "rt") as fh:
            st = json.load(fh)
        st["players"] = pd.read_csv(cp) if cp.exists() else None
        return st
    f = PRIV / "tables/state.json"
    if not f.exists():
        return None
    st = json.loads(f.read_text())
    pf = PRIV / "tables/state_players.parquet"
    st["players"] = pd.read_parquet(pf) if pf.exists() else None
    return st


def live_features(game, ST, country=None):
    """game: dict with home, away (team keys), date (YYYY-MM-DD), info {referee, lineups {home: [...], away: [...]},
    optional goalkeepers {home: name, away: name}}. Lineup values use the players' last 365 days before the state's
    data end (not before the request date), so they approximate the walk-forward values.
    Returns a dict of FEATURES (NaN where not computable). Uses only the state, never the network."""
    out = {k: np.nan for k in FEATURES}
    if ST is None:
        return out
    info = game.get("info") or {}
    ref = info.get("referee") or info.get("Referee")
    if ref:
        k = ref_key(ref, country or game.get("country", ""))
        a = ST["referees"].get(k)
        if a is not None:
            out.update(ref_res_ft=a[0] / (a[3] + K_REF), ref_res_fh=a[1] / (a[4] + K_REF), ref_res_c=a[2] / (a[5] + K_REF),
                       ref_n=a[3])
        else:
            out.update(ref_res_ft=0.0, ref_res_fh=0.0, ref_res_c=0.0, ref_n=0)
    xf = ST.get("xg_form", {})
    h, a = xf.get(game.get("home")), xf.get(game.get("away"))
    if h and a and h["n_recent"] >= XG_MIN and a["n_recent"] >= XG_MIN:
        r = xg_from_forms(h["xgf"], h["xga"], h["gf"], h["ga"], a["xgf"], a["xga"], a["gf"], a["ga"]).iloc[0]
        out.update(xg_tot=r.xg_tot, xg_gap=r.xg_gap, xg_diff=r.xg_diff)
    lu = info.get("lineups") or {}
    P = ST.get("players")
    for side, team in (("h", game.get("home")), ("a", game.get("away"))):
        names = lu.get("home" if side == "h" else "away")
        typ = ST.get("team_typ", {}).get(team)
        if not names or P is None or typ is None:
            continue
        Pt = P[(P.team == team) & (P.src == typ["src"])]           # same source as the team's typical XI
        vals, regs, pids = [], [], []
        for nm in names:
            nn = norm(nm)
            m = Pt[Pt.name_norm == nn]
            if m.empty and nn:
                m = Pt[Pt.name_norm.str.endswith(" " + nn.split()[-1]) | (Pt.name_norm == nn.split()[-1])]
            if len(m) >= 1:
                r = m.sort_values("minutes_team", ascending=False).iloc[0]
                vals.append(lineup_values(r.minutes_all, r.ga_all, r.minutes_team, typ["prior"])[0])
                regs.append(r.minutes_team); pids.append(r.pid)
            else:
                vals.append(typ["prior"]); regs.append(0.0); pids.append(None)
        out[f"lu_att_{side}"] = float(np.sum(vals) - typ["att"])
        out[f"lu_reg_{side}"] = float(np.mean(regs) / 90.0 - typ["reg"])
        if typ.get("last_xi"):
            out[f"lu_chg_{side}"] = float(len(set(p for p in pids if p) - set(typ["last_xi"])) + pids.count(None))
        gk = (info.get("goalkeepers") or {}).get("home" if side == "h" else "away")
        if gk and typ.get("last_gk"):
            m = Pt[Pt.name_norm == norm(gk)]
            out[f"lu_gk_{side}"] = float(m.empty or m.iloc[0].pid != typ["last_gk"])
    return out
