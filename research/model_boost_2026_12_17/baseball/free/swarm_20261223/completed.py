"""Final refit of the no-odds baseball model on the completed data (last section of plan_20261223.md). No price is read.
    python completed.py table     # data/baseball/final_training from final_training_before_gap_fill and gap_fill
    python completed.py walk      # walk-forward expected runs on the full table                                 (about 2 minutes)
    python completed.py price     # score tables, one league after the other, saved as they go                  (about 10 minutes)
    python completed.py score     # results/completed.csv: release (S), retrain of 23 December (R), full refit (N), same games
    python completed.py check     # the shipped state of 15 December against the walk: expected runs of the first games after it
The served files are written by retrain.py final and new_leagues.py final, both with BB_TABLE = final_training."""
import os
import shutil
import sys

import numpy as np
import pandas as pd

import retrain as Q

B = Q.W.SW / "data/baseball"
BEFORE, FT = B / "final_training_before_gap_fill", B / "final_training"
OWN = {"Liga Profesional de Beisbol Colombiano", "NCAA Division I baseball", "Serie Nacional de Beisbol (Cuba)", "WBSC Premier12"}      # leagues with their own pool
DAY = ["date", "home", "away"]
TERMS = {"wikipedia_dump": "Wikipedia, CC BY-SA 4.0"}


def _key(x):
    k = x[["comp", *DAY, "hs", "as_"]].astype(str).agg("|".join, axis=1)
    return k + "#" + k.groupby(k).cumcount().astype(str)


def table():
    text = {"home_sp": str, "away_sp": str, "park": str}
    o = pd.read_csv(BEFORE / "games.csv.gz", dtype=text)
    left = pd.read_csv(BEFORE / "rows_left_out.csv.gz").gid
    p = pd.read_parquet(Q.T / "games.parquet")
    p = p.loc[p.gid.isin(left)]
    assert len(p) == len(left)
    g = pd.concat([o, p.assign(date=p.date.astype(str).str[:10])], ignore_index=True)
    n = pd.read_csv(B / "gap_fill/new_rows.csv.gz", dtype=text, low_memory=False)
    n["date"], n["home"], n["away"] = n.date.str[:10], n.home.replace("Orix Buffaloes", "ORIX Buffaloes"), n.away.replace("Orix Buffaloes", "ORIX Buffaloes")
    n["source"] = n.source.replace(TERMS)
    n["proof"] = n.proof.fillna(n.terms_note)
    n["pool"] = np.where(n.comp.isin(OWN), n.comp, "main")
    for c in ("hs", "as_"):
        assert (n[c] == n[c].round()).all()
        n[c], g[c] = n[c].astype(int), g[c].astype(int)
    g["pool"], g["proof"], g["source_url"], g["order"] = "main", None, None, np.arange(len(g))
    # rows of closed sites give way to the same game (day, clubs, score) from a permitted source; nothing but the source changes
    r = n[n.comp.isin(["NPB", "CPBL"])].copy()
    g["k"], r["k"] = _key(g), _key(r)
    assert g.k.is_unique and r.k.is_unique
    m = r.set_index("k")
    hit = g.k.isin(m.index) & g.source.str.contains("npb_official|flashscore")
    for c in ("source", "proof", "source_url"):
        g.loc[hit, c] = m.loc[g.k[hit], c].to_numpy()
    bad = r[~r.k.isin(g.k)]
    near = bad.merge(g.loc[g.comp.isin(["NPB", "CPBL"]), [*DAY, "hs", "as_"]], on=DAY, how="left", suffixes=("", "_kept"))
    near[["comp", *DAY, "hs", "as_", "hs_kept", "as__kept", "stage", "proof", "source_url"]].to_csv(B / "gap_fill/new_rows_that_contradict_the_league.csv", index=False)
    for c, x in g[g.comp.isin(["NPB", "CPBL"])].groupby("comp"):
        a, b = int((hit & g.comp.eq(c)).sum()), int(x.source.str.contains("npb_official|flashscore").sum())
        print(f"{c}: {a} rows now from a permitted source with the same day, clubs and score; rows of the closed site left {b}; new rows dropped because the league's record differs {int(bad.comp.eq(c).sum())}")
    print("closed rows left by season:", g[g.source.str.contains("npb_official|flashscore")].groupby(["comp", "season"]).size().to_dict())
    # new games
    e = n[~n.comp.isin(["NPB", "CPBL"])].copy()
    assert not e.merge(g, on=["comp", *DAY, "hs", "as_"]).shape[0], "a new game is already on file"
    held = {(c, t) for c, t in zip(g.comp, g.home)} | {(c, t) for c, t in zip(g.comp, g.away)}
    for c, x in e[e.pool.eq("main")].groupby("comp"):
        t = set(x.home) | set(x.away)
        print(c, "| new games", len(x), "| clubs", len(t), "with an existing key", sum((c, u) in held for u in t))
    two = e.comp.eq("Liga Mexicana del Pacifico") & e.duplicated(["comp", *DAY], keep=False)
    e.loc[two & e.sched_inn.isna(), "sched_inn"] = 7                                     # doubleheader games of this league are scheduled for 7 innings
    e["sched_inn"] = e.sched_inn.fillna(9).astype(int)
    who = "new:" + e.comp + ":" + e.date + ":" + e.away + "@" + e.home
    e["gid"] = e.gid.fillna(who + "#" + who.groupby(who).cumcount().astype(str))
    home = {"Doosan Bears": "Jamsil", "LG Twins": "Jamsil|Seoul Sports", "Kiwoom Heroes": "Gocheok|Mokdong", "KT Wiz": "Suwon"}
    e["neutral"] = [bool(c == "KBO" and isinstance(q, str) and h in home and not pd.Series([str(q)]).str.contains(home[h]).iat[0]) for c, h, q in zip(e.comp, e.home, e.park)]
    print("KBO play-off games in a named park that is not the home club's:", int(e.neutral.sum()))
    own = g[~g.neutral.astype(bool)].groupby(["comp", "season", "home"]).park.agg(lambda s: s.value_counts().index[0])
    for i in e.index[e.pool.eq("main") & ~e.park.fillna("").str.match("v:|t:")]:          # the home club's usual park in the nearest season on file
        s = own.xs((e.comp[i], e.home[i]), level=("comp", "home"))
        e.loc[i, "park"] = s.iloc[np.abs(s.index.to_numpy() - e.season[i]).argmin()]
    e["park"] = e.park.fillna("t:" + e.home)
    e[["home_sp", "away_sp"]] = e[["home_sp", "away_sp"]].fillna("")
    x = pd.concat([g, e[[c for c in e.columns if c in g.columns]]], ignore_index=True).drop(columns=["k", "order"])
    x[["home_sp", "away_sp", "stage"]] = x[["home_sp", "away_sp", "stage"]].fillna("")
    assert x.gid.is_unique and x.date.max() < Q.CUT and x.source.notna().all() and not (x.comp.eq("CPBL") & x.season.isin([2012, 2013, 2014, 2020, 2021, 2022])).any()
    bad = x.reg_h.notna() & ((x.reg_h > x.hs) | (x.reg_a > x.as_))
    assert not bad.any(), x[bad].T
    hide = x.source.str.contains("npb_official|flashscore")
    x.loc[hide, ["gid", "comp", "season", "source"]].to_csv(FT / "rows_left_out.csv.gz", index=False)
    x.loc[~hide].to_csv(FT / "games.csv.gz", index=False)
    for f in ("starters.csv.gz", "after_cutoff.csv.gz", "pitcher_names.csv.gz", "mlb_inputs.parquet", "tune.json", "proof_release_refit.json"):
        shutil.copy(BEFORE / f, FT / f)
    print(len(x), "games,", int(hide.sum()), "of them only in the private table |", x.date.min(), x.date.max())
    print(x.groupby(["pool", "comp", "source"]).agg(n=("gid", "size"), first=("date", "min"), last=("date", "max")).to_string())


def _table():
    Q.OUT = FT
    return Q.table(FT)


def walk():
    d, st = _table()
    prm = Q.settings()
    Q.OUT = FT                                       # MLB inputs from the folder
    _, lh, la, _, _, x, y = Q.means(d, st, prm)
    d.assign(pre_h=lh, pre_a=la, x=x, y=y).to_parquet(B / "retrain/arm_N.parquet", index=False)
    r = pd.read_parquet(B / "retrain/arm_R.parquet")
    z = r[["gid", "comp", "x", "y"]].merge(d[["gid"]].assign(x=x, y=y), on="gid", suffixes=("_r", ""))
    assert len(z) == len(r)
    z["gap"] = np.maximum((z.x / z.x_r - 1).abs(), (z.y / z.y_r - 1).abs()) * 100
    print("expected runs, full refit against the retrain of 23 December, %:\n", z.groupby("comp").gap.agg(["size", "mean", "max"]).round(3).to_string())


def price():
    Q.OUT = B / "retrain"
    (Q.OUT / "cache").mkdir(exist_ok=True)
    for c in pd.read_parquet(Q.OUT / "arm_N.parquet", columns=["comp"]).comp.value_counts().index:
        Q.log(*Q._price(("N", c)))


def score():
    Q.OUT = B / "retrain"
    a = {k: pd.read_parquet(Q.OUT / f"arm_{k}.parquet") for k in "SRN"}
    a = {k: v.loc[v.season.between(2016, 2026) & v.date.le("2026-12-15")].reset_index(drop=True) for k, v in a.items()}
    key = {k: Q.keyed(v) for k, v in a.items()}
    use = key["S"].isin(key["R"]) & key["S"].isin(key["N"])
    TS, DS = Q.pmf(a["S"], a["S"].x.to_numpy(float), a["S"].y.to_numpy(float), "S")
    i = np.where(use)[0]
    print("served games", len(use), "| common to all three", len(i), "| not common", a["S"][~use].groupby(["comp", "season"]).size().to_dict())
    Lt = Q.R.lines_of(TS, DS, None)[i]
    PS, d, k = Q.R.probs(TS[i], DS[i], Lt), a["S"].loc[i].reset_index(drop=True), np.arange(len(i))
    P, y = Q.W.flat(d, PS, PS, Lt, k)
    L = {"S": Q.W.ll(P, y)}
    for q in "RN":
        t, m = Q.pmf(a[q], a[q].x.to_numpy(float), a[q].y.to_numpy(float), q)
        j = pd.Series(np.arange(len(a[q])), index=key[q])[key["S"][i]].to_numpy()
        L[q] = Q.W.ll(Q.W.flat(d, Q.R.probs(t[j], m[j], Lt), PS, Lt, k)[0], y)
    G, sea, rows, ok = np.array([Q.R.group(c) for c in d.comp]), d.season.to_numpy(), [], []
    where = [("all games", np.ones(len(d), bool))] + [(g, G == g) for g in Q.GR] + [(c, d.comp.eq(c).to_numpy()) for c in sorted(d.comp.unique())]
    for new, old in (("N", "S"), ("N", "R"), ("R", "S")):
        for w, m in where:
            for per, s in (("2016-26", sea >= 2016), ("2023-26", sea >= 2023)):
                z = (L[new] - L[old])[m & s]
                if len(z) < 50:
                    continue
                e, lo, hi = Q.boot(z)
                rows.append(dict(new=new, old=old, where=w, years=per, games=len(z), old_loss=round(float(np.nanmean(L[old][m & s])), 5), diff=round(e, 5), lo=round(lo, 5), hi=round(hi, 5)))
                if (new, old, per) == ("N", "S", "2016-26") and w in ("all games", *Q.GR):
                    ok.append(bool(lo <= 0 and e <= 0.0005))
    x = pd.DataFrame(rows)
    x.to_csv(Q.W.RES / "completed.csv", index=False)
    print(x.to_string())
    print("FULL REFIT:", "serve" if all(ok) else "do not serve as it is", ok)


def check():
    """Every league's first games after the state of 15 December 2026 (winter leagues, no starters on file); the ridge on recent misses belongs to the last state only, so before it."""
    import predict_free as P
    x = pd.read_parquet(B / "retrain/arm_N.parquet")
    x = x[x.date.gt("2026-12-15")].sort_values("date")
    first = pd.concat([x[["comp", "date", "home"]].set_axis(["comp", "date", "t"], axis=1), x[["comp", "date", "away"]].set_axis(["comp", "date", "t"], axis=1)]).groupby(["comp", "t"]).date.min()
    x = x[[first[c, h] == d == first[c, a] for c, d, h, a in zip(x.comp, x.date, x.home, x.away)]]
    seen, keep = [], P.FD.joint_final
    P.FD.joint_final = lambda lh, la, *r: (seen.append((lh[0], la[0])), keep(lh, la, *r))[1]
    gap = []
    for g in x[x.date.eq("2026-12-16")].itertuples():
        P._build(dict(competition=g.comp, home=g.home, away=g.away, scheduled_start=g.date, scheduled_innings=g.sched_inn, neutral=bool(g.neutral)))
        gap.append(max(abs(seen[-1][0] / g.pre_h - 1), abs(seen[-1][1] / g.pre_a - 1)) * 100)
    P.FD.joint_final = keep
    print("games of 16 December from the shipped state against the walk, largest difference in expected runs, %:", round(max(gap), 3), "over", len(gap), "games")


if __name__ == "__main__":
    for step in sys.argv[1:]:
        globals()[step]()
