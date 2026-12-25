"""Builds one table per sport: menu, reference chances, new-model chances, link and results. python prep.py <sport>

New-model forecasts are the project's own stored walk-forward forecasts (refitted each 1 January, team state from earlier days).
Reference forecasts come from ref.py. No price is read anywhere. Reads training/ only. Writes work/<sport>.parquet."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
import ref

HERE = Path(__file__).resolve().parent
T = HERE.parents[1] / "training/model_boost_2026_12_17"
SPLIT, END = pd.Timestamp("2025-07-01"), pd.Timestamp("2026-12-15")
BANK, MIN_POOL, MIN_BIN = 3000, 250, 400
ordinal = lambda s: pd.to_datetime(s).map(pd.Timestamp.toordinal).to_numpy()  # noqa: E731


def slots(date):
    """(name, games to price, earliest residual, first day that may not be used) - residuals always end before the games start."""
    for y in range(2012, 2026):
        a, b = pd.Timestamp(f"{y}-01-01"), min(pd.Timestamp(f"{y + 1}-01-01"), SPLIT)
        yield f"C1-{y}", (date >= a) & (date < b), a - pd.DateOffset(years=3), a
    yield "C2", (date >= SPLIT) & (date <= END), SPLIT - pd.DateOffset(years=3), SPLIT


def shares(date, pool, group, mean, y, line):
    """Exact shares over the bank of past forecast errors: P(first over its line), P(second over), P(both over). mean, y, line: n x 2."""
    n = len(date); out = np.full((n, 3), np.nan); size = np.zeros(n)
    good = np.isfinite(mean).all(1) & np.isfinite(y).all(1); need = np.isfinite(mean).all(1) & np.isfinite(line).all(1)
    err = y - mean; date = pd.DatetimeIndex(date)
    for _, now, lo, hi in slots(date):
        old = good & (date >= lo) & (date < hi); now = now & need
        if not now.any(): continue
        for p in pd.unique(pool[now]):
            g = np.flatnonzero(now & (pool == p)); past = np.flatnonzero(old & (pool == p))
            if len(past) < MIN_POOL: past = np.flatnonzero(old & (group == group[g[0]]))
            if len(past) < MIN_POOL: continue
            assert date[past].max() < date[g].min()
            # only errors from games with a similar expected margin: a favourite's big win moves the total, so the link depends on who is favoured
            edge = np.quantile(mean[past, 0], np.linspace(0, 1, max(1, min(5, len(past) // MIN_BIN)) + 1)[1:-1])
            bp, bg = np.searchsorted(edge, mean[past, 0]), np.searchsorted(edge, mean[g, 0])
            for z in range(len(edge) + 1):
                h, gz = past[bp == z], g[bg == z]
                if len(h) > BANK: h = h[np.linspace(0, len(h) - 1, BANK).astype(int)]
                e1, e2 = err[h, 0].astype(np.float32), err[h, 1].astype(np.float32)
                for s in range(0, len(gz), 1500):
                    k = gz[s:s + 1500]; gap = (line[k] - mean[k]).astype(np.float32)
                    u, v = e1[None] > gap[:, :1], e2[None] > gap[:, 1:]
                    out[k, 0], out[k, 1], out[k, 2] = u.mean(1), v.mean(1), (u & v).mean(1)
                size[gz] = len(h)
    return out, size


def two_kinds(d, ref_mean, new_mean, line, names, new_single=None):
    """d: date, comp, pool, group and y1, y2. Returns the standard table for a sport with two kinds of line."""
    date = pd.DatetimeIndex(d.date); y = d[["y1", "y2"]].to_numpy(float)
    pool, group = d.pool.to_numpy(object), d.group.to_numpy(object)
    r, nr = shares(date, pool, group, ref_mean, y, line)
    m, nm = shares(date, pool, group, new_mean, y, line)
    out = pd.DataFrame(dict(date=date, comp=d.comp.to_numpy(object), group=group, src=d.src.to_numpy(object)))
    out["kind1"], out["kind2"] = names
    for i in (0, 1):
        out[f"line{i + 1}"] = line[:, i]; out[f"r{i + 1}"] = r[:, i]
        out[f"n{i + 1}"] = m[:, i] if new_single is None else new_single[:, i]
        out[f"y{i + 1}"] = np.where(np.isfinite(y[:, i]), (y[:, i] > line[:, i]).astype(float), np.nan)
    from rules import odds_ratio
    out["link12"] = np.log(odds_ratio(m[:, 0], m[:, 1], m[:, 2], floor=1e-3))
    out["bank"] = np.minimum(nr, nm)
    ok = out[["r1", "r2", "n1", "n2", "y1", "y2", "link12"]].notna().all(axis=1) & (date <= END)
    return out[ok].reset_index(drop=True), int(((date >= SPLIT) & (date <= END)).sum())


def score_sport(g, new_mean, scale=1.0):
    """Handicap and total at the half-point nearest the reference."""
    day = ordinal(g.date); m, t = (g.h - g.a).to_numpy(float), (g.h + g.a).to_numpy(float)
    home = 1.0 - g.neutral.astype(float).to_numpy()
    rm = ref.rate_margins(day, g.comp, g.home, g.away, m, home)
    rt, _ = ref.rate_totals(day, g.comp, g.home, g.away, t, float(np.nanmedian(t[:500])))
    line = np.c_[ref.half_point(rm), ref.half_point(rt)]
    return two_kinds(g.assign(y1=m, y2=t), np.c_[rm, rt], new_mean, line, ("HANDICAP", "TOTAL"))


def basketball():
    g = pd.read_parquet(T / "basketball/tables/oot_ctx.parquet", columns=["date", "competition", "home", "away", "hs", "as_", "neutral", "kl", "gbm_m", "gbm_t"])
    s = pd.read_parquet(T / "basketball/tables/games.parquet", columns=["source"])
    g = g.assign(src=s.source.to_numpy(object), comp=g.competition, pool=g.competition, group=g.kl, h=g.hs, a=g.as_).sort_values("date", kind="stable").reset_index(drop=True)
    return score_sport(g, g[["gbm_m", "gbm_t"]].to_numpy(float))


def american_football():
    g = pd.read_csv(T / "american_football/tables/games.csv", low_memory=False)
    s = pd.read_parquet(T / "american_football/folds/stage2.parquet", columns=["ens_m", "ens_t"]); assert len(s) == len(g)
    g = g.assign(src=g.source, pool=g["comp"], group="all", h=g.hs, a=g.as_, m=s.ens_m.to_numpy(), t=s.ens_t.to_numpy()).sort_values("date", kind="stable").reset_index(drop=True)
    return score_sport(g, g[["m", "t"]].to_numpy(float))


def australian_rules():
    f = pd.read_csv(T / "australian_rules/folds/walk_predictions.csv.gz")
    g = f.assign(src="afl tables / official", pool=f["comp"], group=f["comp"], h=f.hs, a=f.as_, neutral=0).sort_values("date", kind="stable").reset_index(drop=True)
    return score_sport(g, g[["boost_m", "boost_t"]].to_numpy(float))


def rugby_union():
    g = pd.read_csv(T / "rugby_union/games.csv", low_memory=False); g = g[g.fit_ok.eq(1)].copy()
    g["day"] = ordinal(g.date)
    g = g.sort_values(["day", "kickoff_utc", "source_ref"], na_position="first").reset_index(drop=True)
    z = np.load(T / "rugby_union/fold_predictions.npz"); assert len(g) == len(z["pm"])
    ok = np.where(z["test"], 1.0, np.nan)  # only the seasons that the sport's own code marks as out of time (2016 on)
    g = g.assign(m=z["pm"] * ok, t=z["pt"] * ok, src=g.source, comp=g.competition, pool=g.competition, h=g.home_score, a=g.away_score)
    g = g[g.lane.eq("15s")].reset_index(drop=True)
    women = g.competition.str.contains("Women|W15|WXV", case=False, regex=True)
    return score_sport(g.assign(group=np.where(women, "women", "men")), g[["m", "t"]].to_numpy(float))


def rugby_league():
    sys.path.insert(0, str(HERE.parents[1] / "repo/research/model_boost_2026_12_17/rugby_league")); sys.dont_write_bytecode = True
    import model
    g = model.load_table(T / "rugby_league/tables/GAMES.csv"); z = np.load(T / "rugby_league/improve_model/score_final.npz"); assert len(g) == len(z["m"])
    women = g.group.astype(str).str.startswith("W_") | g.group.isin(["NRLW"])
    g = g.assign(m=z["m"], t=z["t"], src="rugbyleagueproject", comp=g.group, pool=g.group, group=np.where(women, "women", "men"), h=g.home_score, a=g.away_score, neutral=1 - g.home_flag.fillna(1.0))
    return score_sport(g, g[["m", "t"]].to_numpy(float))


def ice_hockey():
    import pickle
    g = pd.read_csv(T / "ice_hockey/tables/games.csv", low_memory=False)
    W = pickle.loads((T / "ice_hockey/improve_model/walk_tuned_hier.pkl").read_bytes()); assert len(W["PMF"]) == len(g)
    pm, pt = W["PMF"].astype(float), W["PTF"].astype(float); km, kt = np.arange(pm.shape[1]) - pm.shape[1] // 2, np.arange(pt.shape[1])
    day = ordinal(g.date); m, t = (g.hg - g.ag).to_numpy(float), (g.hg + g.ag).to_numpy(float)
    assert (np.diff(day) >= 0).all()
    rm = ref.rate_margins(day, g.comp, g.home, g.away, m, 1.0 - g.neutral.to_numpy(float)); rt, _ = ref.rate_totals(day, g.comp, g.home, g.away, t, 6.0)
    mean = ref.past_mean(day, g.comp, t)
    line = np.c_[np.where(rm >= 0, 1.5, -1.5), np.where(np.isfinite(mean), np.where(mean < 6.0, 5.5, 6.5), np.nan)]
    new = np.c_[pm @ km, pt @ kt]
    with np.errstate(invalid="ignore"):
        one = np.c_[(pm * (km[None] > line[:, :1])).sum(1), (pt * (kt[None] > line[:, 1:])).sum(1)]
    one[~np.isfinite(new).all(1)] = np.nan
    d = g.assign(y1=m, y2=t, pool=g["comp"], src=g.source, group=np.where(g["comp"].str.contains("Women|PWHL|WHL Women", regex=True), "women", "men"))
    return two_kinds(d, np.c_[rm, rt], new, line, ("HANDICAP", "TOTAL"), one)


def baseball():
    g = pd.read_parquet(T / "baseball/games.parquet", columns=["comp", "season", "date", "home", "away", "hs", "as_", "neutral", "source", "gid"]).sort_values("date", kind="stable").reset_index(drop=True)
    f = pd.read_parquet(T / "baseball/work/folds_final.parquet", columns=["gid", "mean_margin", "mean_total", "margin", "total", "p_home_-1.5", "p_home_+1.5", "p_total_lo", "p_total_mid", "p_total_hi", "y_total_lo", "y_total_mid", "y_total_hi"])
    f = f.drop_duplicates("gid", keep=False)
    day = ordinal(g.date); m, t = (g.hs - g.as_).to_numpy(float), (g.hs + g.as_).to_numpy(float)
    rm = ref.rate_margins(day, g.comp, g.home, g.away, m, 1.0 - g.neutral.to_numpy(float)); rt, _ = ref.rate_totals(day, g.comp, g.home, g.away, t, 9.0)
    mean = ref.past_mean(day, g.comp, t); lm, lt = np.where(rm >= 0, 1.5, -1.5), ref.half_point(mean)
    g = g.assign(o=np.arange(len(g))).merge(f, on="gid", how="left", validate="many_to_one").sort_values("o")
    # the three stored total lines per competition and season follow from the median of the three earlier seasons
    med = {}
    for y in range(2011, 2027):
        for c, v in g[g.season.between(y - 3, y - 1)].groupby("comp").apply(lambda x: (x.hs + x.as_).median(), include_groups=False).items(): med[c, y] = v
    base = np.floor([med.get((c, y), 8.0) for c, y in zip(g.comp, g.season)])
    p2 = np.full(len(g), np.nan); seen = g.p_total_mid.notna().to_numpy(); agree = seen.copy()
    for col, off in (("lo", -0.5), ("mid", 0.5), ("hi", 1.5)):
        agree &= (g[f"y_total_{col}"].to_numpy() == (t > base + off)) | ~seen
        k = lt == base + off; p2[k] = g[f"p_total_{col}"].to_numpy()[k]
    print("baseball: stored total lines agree with the rebuilt line on", round((agree & seen).sum() / seen.sum(), 4)); p2[~agree] = np.nan
    one = np.c_[np.where(lm > 0, g["p_home_-1.5"], g["p_home_+1.5"]), p2]
    shut = g["comp"].str.contains("CPBL|Chinese Professional|Taiwan", regex=True).to_numpy() & g.season.isin([2012, 2013, 2014, 2020, 2021, 2022]).to_numpy()
    d = g.assign(y1=np.where(shut, np.nan, m), y2=np.where(shut, np.nan, t), pool=g["comp"], group="all", src=g.source)
    return two_kinds(d, np.c_[rm, rt], g[["mean_margin", "mean_total"]].to_numpy(float), np.c_[lm, lt], ("HANDICAP", "TOTAL"), one)


def tennis():
    g = pd.read_parquet(T / "tennis/table.parquet", columns=["row_id", "tour", "level", "source", "tourney_name", "day", "known", "best_of", "complete", "pa", "pb", "ga", "gb"])
    g = g[g.complete & (g.day >= "2011-01-01") & g.best_of.isin([3, 5])].sort_values(["day", "row_id"], kind="stable").reset_index(drop=True)
    f = pd.read_parquet(T / "tennis/fold_pred_full_ixcal.parquet"); f.columns = [c.replace("full_ixcal_", "") for c in f.columns]
    g = g.merge(f.drop(columns="year"), on="row_id", how="left", validate="one_to_one")
    day, known = ordinal(g.day), ordinal(g.known); known = np.maximum(known, day + 1)
    key = (g.tour.astype(str) + "|" + g.best_of.astype(str)).to_numpy(object); m, t = (g.ga - g.gb).to_numpy(float), (g.ga + g.gb).to_numpy(float)
    a, b = g.tour + ":" + g.pa, g.tour + ":" + g.pb
    rm = ref.rate_margins(day, key, a, b, m, np.zeros(len(g)), known); rt, _ = ref.rate_totals(day, key, a, b, t, 22.0, known)
    five = g.best_of.eq(5).to_numpy()
    lm = np.clip(ref.half_point(rm), -6.5, 6.5); lt = np.where(five, np.clip(ref.half_point(rt), 31.5, 44.5), np.clip(ref.half_point(rt), 17.5, 26.5))
    P = g[[f"pm_{k + 0.5}" for k in range(-7, 7)]].to_numpy(float); Q = g[[f"pt_{j}" for j in range(14)]].to_numpy(float)
    r = np.arange(len(g)); one = np.c_[P[r, (lm + 6.5).astype(int)], Q[r, np.where(five, lt - 31.5, lt - 17.5).astype(int)]]
    d = pd.DataFrame(dict(date=g.day, comp=g.tour + " " + g.level.astype(str) + " best of " + g.best_of.astype(str), pool=key, group=key, src=g.source, y1=m, y2=t))
    return two_kinds(d, np.c_[rm, rt], g[["mu_m", "mu_t"]].to_numpy(float), np.c_[lm, lt], ("HANDICAP", "TOTAL"), one)


def cricket():
    """First innings of Twenty20 games: runs after 6 overs and innings total, for the side that bats first."""
    t = pd.read_parquet(T / "cricket/features.parquet", columns=["match_id", "date", "fmt", "gender", "comp", "inns", "bat", "bowl", "valid_total", "y_total", "valid_o6", "y_o6"])
    t = t[t.date <= "2026-12-16"].reset_index(drop=True)
    oos = np.load(T / "cricket/oos.npz", allow_pickle=True)["oos"].item(); pick = pd.read_csv(HERE.parents[1] / "repo/research/model_boost_2026_12_17/cricket/results/selection.csv")
    pick = pick.loc[pick.groupby("target").dev_mae.idxmin()].set_index("target").kind  # the sport's own choice, made on 2012-2017
    new = np.c_[oos["T20_p"][pick["T20_p"]], oos["T20_total"][pick["T20_total"]]]; assert len(new) == len(t)
    k = (t.fmt.eq("T20") & t.inns.eq(1)).to_numpy(); g, new = t[k].copy(), new[k]
    o = g.date.argsort(kind="stable").to_numpy(); g, new = g.iloc[o].reset_index(drop=True), new[o]
    day = ordinal(g.date); sexed = g.gender + ":" + g.bat, g.gender + ":" + g.bowl
    y1 = np.where(g.valid_o6.astype(bool), g.y_o6, np.nan).astype(float); y2 = np.where(g.valid_total.astype(bool), g.y_total, np.nan).astype(float)
    r1 = ref.rate_totals(day, g["comp"], sexed[0] + "|bat", sexed[1] + "|bowl", y1, 45.0)[0]; r2 = ref.rate_totals(day, g["comp"], sexed[0] + "|bat", sexed[1] + "|bowl", y2, 155.0)[0]
    d = g.assign(y1=y1, y2=y2, pool=g["comp"], group=g.gender, src="cricsheet")
    return two_kinds(d, np.c_[r1, r2], new, np.c_[ref.half_point(r1), ref.half_point(r2)], ("FIRST_6_OVERS", "INNINGS_TOTAL"))


def soccer():
    c = ["comp", "date", "kh", "ka", "ft_h", "ft_a", "ht_h", "ht_a", "c_h", "c_a", "women", "src"]
    g = pd.read_parquet(T / "soccer/tables/games.parquet", columns=c); g["gid"] = np.arange(len(g))
    p = pd.read_parquet(T / "soccer/improve_model/improved_probs.parquet", columns=["gid", "family", "imp_mean", "imp_p0.5", "imp_p2.5", "imp_p10.5"])
    f = {k: v.set_index("gid") for k, v in p.groupby("family")}
    keep = f["fh"].index.intersection(f["corners"].index).intersection(f["ft"].index)
    comps = set(g["comp"].to_numpy(object)[keep]); g = g[g["comp"].isin(comps) & (g.date >= "2008-01-01")].sort_values(["date", "gid"], kind="stable").reset_index(drop=True)
    day = ordinal(g.date); ys = dict(corners=(g.c_h + g.c_a).to_numpy(float), ft=(g.ft_h + g.ft_a).to_numpy(float), fh=(g.ht_h + g.ht_a).to_numpy(float))
    lines = dict(corners=10.5, ft=2.5, fh=0.5); out = pd.DataFrame(dict(date=g.date, comp=g["comp"].to_numpy(object), group=np.where(g.women, "women", "men"), src=g.src.to_numpy(object)))
    date = pd.DatetimeIndex(g.date); scored = g.gid.isin(keep).to_numpy()
    for i, (k, start) in enumerate((("corners", 10.0), ("ft", 2.65), ("fh", 1.17)), 1):
        mu = np.maximum(ref.rate_totals(day, g["comp"], g.kh, g.ka, ys[k], start)[0], 0.15 * start); r = np.full(len(g), np.nan)
        for _, now, lo, hi in slots(date):  # spread of the count around the reference, from the three years before
            old = np.asarray((date >= lo) & (date < hi)) & np.isfinite(ys[k]); now = np.asarray(now) & scored
            if old.sum() < 1000 or not now.any(): continue
            v = np.mean((ys[k][old] - mu[old]) ** 2 / mu[old])
            r[now] = stats.poisson.sf(int(lines[k]), mu[now]) if v <= 1.01 else stats.nbinom.sf(int(lines[k]), mu[now] / (v - 1), 1 / v)
        out[f"kind{i}"] = {"corners": "CORNERS", "ft": "GOALS_90", "fh": "HALF_GOALS"}[k]; out[f"line{i}"] = lines[k]; out[f"r{i}"] = r
        out[f"n{i}"] = f[k][f"imp_p{lines[k]}"].reindex(g.gid).to_numpy(); out[f"mean{i}"] = f[k]["imp_mean"].reindex(g.gid).to_numpy()
        out[f"y{i}"] = np.where(np.isfinite(ys[k]), (ys[k] > lines[k]).astype(float), np.nan)
    # goals: first half and second half as two Poisson counts with the new model's means, summed exactly
    m1, m2 = out.mean3.to_numpy(), np.maximum(out.mean2.to_numpy() - out.mean3.to_numpy(), 0.05)
    both = sum(stats.poisson.pmf(u, m1) * stats.poisson.sf(2 - u, m2) for u in (1, 2)) + stats.poisson.sf(2, m1)
    from rules import odds_ratio
    out["link12"] = 0.0; out["link13"] = 0.0
    out["link23"] = np.log(odds_ratio(stats.poisson.sf(2, m1 + m2), stats.poisson.sf(0, m1), both, floor=1e-3)); out["bank"] = 0
    ok = scored & out[["r1", "r2", "r3", "n1", "n2", "n3", "y1", "y2", "y3", "link23"]].notna().all(axis=1).to_numpy() & np.asarray(date <= END)
    return out[ok].reset_index(drop=True), int((scored & np.asarray((date >= SPLIT) & (date <= END))).sum())


if __name__ == "__main__":
    import time
    for s in sys.argv[1:]:
        t0 = time.time(); d, n = globals()[s](); d.insert(0, "sport", s); d["set"] = np.where(d.date >= SPLIT, "C2", "C1")
        d.to_parquet(HERE / f"work/{s}.parquet")
        # only counts are printed for C2: no hit rate, no score
        print(s, "rows", d.groupby("set").size().to_dict(), "| C2 games in the table", n, "|", d.date.min().date(), d.date.max().date(), "|", round(time.time() - t0), "s", flush=True)
