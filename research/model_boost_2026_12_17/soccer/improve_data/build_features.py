"""Compute the walk-forward game features and the live state from the improve_data tables.

    OMP_NUM_THREADS=1 python3 -I build_features.py

Reads tables/*.parquet (build_tables.py), the games table and folds/model.parquet (walk-forward stage-1 means m1_*,
used only for referee residuals). Writes tables/game_features.parquet, tables/state.json, tables/state_players.parquet.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402

PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
TB = F.PRIV / "tables"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def main():
    G = pd.read_parquet(PRIV0 / "tables/games.parquet", columns=["date", "kh", "ka", "country", "ft_h", "ft_a",
                                                                   "ht_h", "ht_a", "c_h", "c_a"])
    G["gid"] = np.arange(len(G))
    G["date"] = G.date.astype("datetime64[ms]")
    M1 = pd.read_parquet(PRIV0 / "folds/model.parquet", columns=["gid", "m1_ft", "m1_fh", "m1_corners"])
    G = G.merge(M1, on="gid")
    state = {"data_end": str(G.date.max().date())}
    parts = []

    # ------------------------------------------------------------------ referees
    R = pd.read_parquet(TB / "referees.parquet")[["gid", "ref_key"]].merge(G, on="gid")
    R["r_ft"] = R.ft_h + R.ft_a - R.m1_ft
    R["r_fh"] = R.ht_h + R.ht_a - R.m1_fh
    R["r_c"] = R.c_h + R.c_a - R.m1_corners
    RF, acc = F.referee_residuals(R[["gid", "date", "ref_key", "r_ft", "r_fh", "r_c"]])
    state["referees"] = {k: [float(x) for x in v] for k, v in acc.items()}
    parts.append(RF)
    log("referee features", len(RF))

    # ------------------------------------------------------------------ xG form
    X = pd.read_parquet(TB / "xg.parquet").merge(G[["gid", "date", "kh", "ka", "ft_h", "ft_a"]], on="gid")
    X = X.rename(columns={"ft_h": "g_h", "ft_a": "g_a"})
    T, xst = F.team_xg_form(X)
    state["xg_form"] = xst
    XF = F.xg_game_features(T)
    parts.append(XF)
    log("xG features (both teams with form)", int(np.isfinite(XF.xg_tot).sum()))

    # ------------------------------------------------------------------ lineups
    L = pd.read_parquet(TB / "lineups.parquet")
    A = pd.read_parquet(TB / "appearances.parquet")
    A["ga"] = A.goals.fillna(0) + A.assists.fillna(0)
    A = A.dropna(subset=["minutes"])
    LF = []
    players = []
    typ_state = {}
    for src in ("tm", "fotmob"):
        Ls = L[(L.src == src) & (L.starter == 1)].dropna(subset=["team"]).copy()
        As = A[A.src == src].dropna(subset=["team"])
        prior = float(As.ga.sum() / (As.minutes.sum() / 90.0))
        w = F.player_window(As[["pid", "date", "team", "minutes", "ga"]], Ls[["pid", "date", "team"]])
        Ls = Ls.reset_index(drop=True)
        rate, mteam = F.lineup_values(w[:, 0], w[:, 1], w[:, 2], prior)
        Ls["rate"], Ls["mteam"] = rate, mteam
        Ls["gk"] = Ls.position.astype(str).isin(["Goalkeeper", "11.0", "11"])
        agg = Ls.groupby(["gid", "side", "team", "date"]).agg(att=("rate", "sum"), reg=("mteam", "mean"),
                                                             n=("pid", "size")).reset_index()
        agg["reg"] = agg.reg / 90.0
        agg = agg[agg.n.between(10, 11)].sort_values(["team", "date", "gid"]).reset_index(drop=True)
        sets = Ls.groupby(["gid", "side"]).pid.apply(frozenset)
        gks = Ls[Ls.gk].groupby(["gid", "side"]).pid.first()
        att_dev, reg_dev, chg, gkc = (np.full(len(agg), np.nan) for _ in range(4))
        for team, grp in agg.groupby("team", sort=False):
            idx = grp.index.to_numpy()
            a_, r_ = grp.att.to_numpy(), grp.reg.to_numpy()
            keys = list(zip(grp.gid, grp.side))
            for j in range(len(idx)):
                if j >= 3:
                    lo = max(0, j - F.LU_TYP)
                    att_dev[idx[j]] = a_[j] - a_[lo:j].mean()
                    reg_dev[idx[j]] = r_[j] - r_[lo:j].mean()
                if j >= 1:
                    chg[idx[j]] = len(sets[keys[j]] - sets[keys[j - 1]])
                    g0, g1 = gks.get(keys[j - 1]), gks.get(keys[j])
                    gkc[idx[j]] = float(g0 != g1) if (g0 is not None and g1 is not None) else np.nan
            lo = max(0, len(idx) - F.LU_TYP)
            if src == "tm" or team not in typ_state or grp.date.iloc[-1] > pd.Timestamp(typ_state[team]["last"]):
                typ_state[team] = dict(att=float(a_[lo:].mean()), reg=float(r_[lo:].mean()), prior=prior,
                                       last=str(grp.date.iloc[-1].date()), src=src,
                                       last_xi=sorted(sets[keys[-1]]), last_gk=gks.get(keys[-1]))
        agg["att_dev"], agg["reg_dev"], agg["chg"], agg["gkc"] = att_dev, reg_dev, chg, gkc
        agg["src"] = src
        LF.append(agg)
        # live player state: last 365 days before the data end, per player and team
        end = As.date.max()
        Aw = As[As.date >= end - pd.Timedelta(days=F.LU_WINDOW)]
        pl = Aw.groupby(["pid", "team"]).agg(minutes_team=("minutes", "sum")).reset_index()
        tot = Aw.groupby("pid").agg(minutes_all=("minutes", "sum"), ga_all=("ga", "sum"), last=("date", "max"))
        pl = pl.join(tot, on="pid")
        nm = L[L.src == src].drop_duplicates("pid").set_index("pid").name
        pl["name_norm"] = pl.pid.map(nm).map(F.norm)
        pl["src"] = src
        players.append(pl)
        log(f"lineup features {src}: {len(agg)} team-games, prior G+A/90 = {prior:.3f}")
    LF = pd.concat(LF, ignore_index=True)
    LF["pri"] = (LF.src != "tm").astype(int)
    LF = LF.sort_values(["gid", "side", "pri"]).drop_duplicates(["gid", "side"])
    wide = LF.pivot(index="gid", columns="side", values=["att_dev", "reg_dev", "chg", "gkc"])
    wide.columns = [f"lu_{ {'att_dev': 'att', 'reg_dev': 'reg', 'chg': 'chg', 'gkc': 'gk'}[a]}_{b}" for a, b in wide.columns]
    wide = wide.reset_index()
    parts.append(wide)
    state["team_typ"] = typ_state
    P = pd.concat(players, ignore_index=True)
    P["last"] = P["last"].astype(str)
    P.to_parquet(TB / "state_players.parquet", index=False)

    # ------------------------------------------------------------------ rest with the completed schedule
    Gs = G[G.date >= "2015-01-01"]
    tg = pd.concat([pd.DataFrame(dict(gid=Gs.gid, side="h", team=Gs.kh, date=Gs.date)),
                    pd.DataFrame(dict(gid=Gs.gid, side="a", team=Gs.ka, date=Gs.date))], ignore_index=True)
    ex = pd.read_parquet(TB / "sched_extra.parquet")
    ex["date"] = ex.date.astype("datetime64[ms]")
    rr = F.rest_features(tg, ex)
    teams_x = set(ex.team)
    rr = rr[rr.team.isin(teams_x)]
    rw = rr.pivot(index="gid", columns="side", values=["rest", "g14", "xrest"])
    rw.columns = [f"{a}_{b}" for a, b in rw.columns]
    parts.append(rw.reset_index())
    log("rest features (teams with extra games)", len(rw))

    GF = None
    for p in parts:
        GF = p if GF is None else GF.merge(p, on="gid", how="outer")
    for c in F.FEATURES:
        if c not in GF:
            GF[c] = np.nan
    GF = GF[["gid"] + F.FEATURES].sort_values("gid")
    GF.to_parquet(TB / "game_features.parquet", index=False)
    (TB / "state.json").write_text(json.dumps(state))
    # committed compact copy for live use (derived values only: referee residual sums, team xG/goal form, typical XI
    # values, and per-player minutes and goals+assists in the last 365 days before each source's data end)
    PAR = HERE / "params"
    PAR.mkdir(exist_ok=True)
    import gzip
    with gzip.open(PAR / "live_state.json.gz", "wt") as fh:
        json.dump(state, fh)
    keep = P[(P.minutes_team > 0)][["pid", "name_norm", "team", "minutes_team", "minutes_all", "ga_all", "last", "src"]]
    keep.to_csv(PAR / "live_players.csv.gz", index=False, float_format="%.0f")
    log("wrote game_features", GF.shape, {c: int(GF[c].notna().sum()) for c in F.FEATURES})


if __name__ == "__main__":
    main()
