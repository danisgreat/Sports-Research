"""Do the filled KBO and CPBL games improve held-out forecasts? Tests G1 and G2 of plan_20261223.md, amendment 1.
    python gap_test.py  -> results/gap_test.csv   (needs data/baseball/work/bb_games.parquet from winter.py prep)
G1 and G3 cannot be repeated: their rows were withdrawn on 23 December 2026, because the sources do not permit it. The refit does not use them."""
import numpy as np
import pandas as pd

import winter as W

R, V, model, FD = W.R, W.R.V, W.R.model, W.R.FD
B = W.SW / "data/baseball"


def derive(d):
    """The same derived columns as validate.load."""
    d = d.sort_values(["date", "comp", "gid"]).reset_index(drop=True)
    d["day"] = model.day_index(d.date)
    d["reg_ok"] = d.reg_h.notna() & d.reg_a.notna()
    d["yh"], d["ya"] = np.where(d.reg_ok, d.reg_h, d.hs), np.where(d.reg_ok, d.reg_a, d.as_)
    s = d.sched_inn.to_numpy(float)
    d["exp_h"] = np.where(d.h_bat.notna(), np.clip(d.h_bat / s, 0.3, 1.0), np.where(d.hs > d.as_, model.NO_LINE_HOME_WIN_EXPOSURE, 1.0))
    d["exp_a"] = np.where(d.a_bat.notna(), np.clip(d.a_bat / s, 0.3, 1.0), 1.0)
    d["margin"], d["total"] = d.hs - d.as_, d.hs + d.as_
    return d


def arm(d, st, rest, comp, years, prm):
    """Ratings of one competition walked through d; pmf of total and margin for the games of `years`, without and with named starters."""
    d = derive(d)
    F, _ = model.run_ratings(d, st, prm)
    w = prm["w_sp"]
    bare = pd.DataFrame(dict(eta_h=F.eta_h - w * (F.sp_a - F.esp_a), eta_a=F.eta_a - w * (F.sp_h - F.esp_h)))
    D = pd.concat([d, rest], ignore_index=True)
    E = pd.concat([F[["eta_h", "eta_a"]], np.log(rest[["lam_h", "lam_a"]]).set_axis(["eta_h", "eta_a"], axis=1)], ignore_index=True)
    out = {}
    for y in years:
        k = np.where(d.season.eq(y))[0]
        dp = V.dist_params(D, E, y, [comp])[comp]
        tab = {s: FD.tables(dp, s, 0.0) for s in sorted(d.sched_inn.iloc[k].unique())}
        for name, e in (("bare", bare), ("named", F)):
            lh, la, s = np.exp(e.eta_h.to_numpy()[k]), np.exp(e.eta_a.to_numpy()[k]), d.sched_inn.to_numpy()[k]
            T, M = np.zeros((len(k), 81)), np.zeros((len(k), 81))
            for v in tab:
                i = s == v
                T[i], M[i] = FD.look(tab[v][0], lh[i], la[i]), FD.look(tab[v][1], lh[i], la[i])
            out[y, name] = (d.iloc[k].reset_index(drop=True), T, M)
    return out


def judge(tag, base, new, name="bare", level=97.5):
    """Paired log-loss difference (new - base) at the base's lines."""
    d, T, M = base
    q, T1, M1 = new
    key = lambda x: x.date.astype(str) + x.home + x.away + x.hs.astype(int).astype(str) + "-" + x.as_.astype(int).astype(str)
    a, b = key(d), key(q)
    a, b = a + "#" + a.groupby(a).cumcount().astype(str), b + "#" + b.groupby(b).cumcount().astype(str)
    pos = pd.Series(np.arange(len(q)), index=b)
    i = np.where(a.isin(b))[0]
    j = pos[a[i]].to_numpy()
    d, T, M, T1, M1 = d.iloc[i].reset_index(drop=True), T[i], M[i], T1[j], M1[j]
    Lt = R.lines_of(T, M, None)
    P0, P1 = R.probs(T, M, Lt), R.probs(T1, M1, Lt)
    k = np.arange(len(d))
    p0, y = W.flat(d, P0, P0, Lt, k)
    p1, _ = W.flat(d, P1, P0, Lt, k)
    out = []
    for fam, c in (("ALL", slice(None)), ("TOTAL", slice(0, 5)), ("RUN LINE", slice(5, 9)), ("WINNER", slice(9, 10))):
        x0, x1 = W.ll(p0, y)[:, c], W.ll(p1, y)[:, c]
        m, lo, hi = W.boot(x1 - x0, level if fam == "ALL" else 95)
        out.append(dict(test=tag, request=name, family=fam, games=len(d), base=round(np.nanmean(x0), 5), diff=round(m, 5), lo=round(lo, 5), hi=round(hi, 5), level=level if fam == "ALL" else 95,
                        slope_base=round(W.slope(p0[:, c].ravel()[:, None], y[:, c].ravel()[:, None]), 2), slope_new=round(W.slope(p1[:, c].ravel()[:, None], y[:, c].ravel()[:, None]), 2)))
    return out


def join(x, ys, name):
    return tuple(pd.concat([x[y, name][0] for y in ys], ignore_index=True) if i == 0 else np.concatenate([x[y, name][i] for y in ys]) for i in range(3))


def main():
    d = pd.read_parquet(W.WORK / "bb_games.parquet")
    d = d.loc[d.date.astype(str).str[:10] <= R.LAST]
    st = pd.read_parquet(W.data.PRIVATE / "starters.parquet")
    n = pd.read_csv(B / "gap_fill_games.csv.gz", dtype={"home_sp": str, "away_sp": str})
    n[["home_sp", "away_sp"]] = n[["home_sp", "away_sp"]].fillna("")
    s2 = pd.read_csv(B / "gap_fill_starters.csv.gz")
    prm, col, out = V.params(), [c for c in n.columns if c != "fills"], []
    d["date"] = d.date.astype(str).str[:10]
    # G1
    k0 = d.loc[d.comp.eq("KBO"), col]
    k1 = pd.concat([k0, n.loc[n.comp.eq("KBO"), col]], ignore_index=True)
    rest, sk = d.loc[d.comp.ne("KBO")], st.loc[st.gid.isin(k0.gid)]
    a, b = arm(k0, sk, rest, "KBO", range(2023, 2027), prm), arm(k1, sk, rest, "KBO", range(2023, 2027), prm)
    for ys, t in (((2023, 2024), "G1 KBO choosing 2023-24"), ((2025, 2026), "G1 KBO later 2025-26"), ((2023,), "G1 KBO 2023 alone")):
        out += judge(t, join(a, ys, "bare"), join(b, ys, "bare"))
    # G2: in the arm "as served" the year Y and the year before it are final scores only
    c0 = d.loc[d.comp.eq("CPBL") & d.season.le(2019), col]
    f = n.loc[n.comp.eq("CPBL") & n.season.ge(2023), col]       # G2 as first run: 2023 on
    poor = f.assign(reg_h=np.nan, reg_a=np.nan, h_bat=np.nan, a_bat=np.nan, home_sp="", away_sp="")
    rest, a, b = d.loc[d.comp.ne("CPBL")], {}, {}
    for y in (2024, 2025, 2026):
        a.update(arm(pd.concat([c0, poor.loc[poor.season.isin([y - 1, y])]], ignore_index=True), None, rest, "CPBL", [y], prm))
        b.update(arm(pd.concat([c0, f.loc[f.season.le(y)]], ignore_index=True), s2, rest, "CPBL", [y], prm))
    for ys, t in (((2024, 2025), "G2 CPBL choosing 2024-25"), ((2026,), "G2 CPBL later 2026"), ((2024, 2025, 2026), "G2 CPBL all three")):
        for name in ("bare", "named"):
            out += judge(t, join(a, ys, "bare"), join(b, ys, name), name)
    # G3 (all CPBL seasons) was run once and removed: its extra rows were withdrawn, see plan_20261223.md amendment 3. Its results stay in gap_test.csv.
    T = pd.DataFrame(out)
    T.to_csv(W.RES / "gap_test.csv", index=False)
    print(T.to_string())


if __name__ == "__main__":
    main()
