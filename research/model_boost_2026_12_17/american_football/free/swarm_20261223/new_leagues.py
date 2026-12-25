"""Leagues with their own rating pool (GFL and others), last section of plan_20261223.md. Nothing is shared with the NFL, college or CFL ratings. No price is read.
    python new_leagues.py walk      # walk-forward test against the simple baseline, results/new_leagues.csv        (seconds)
Neither is served: GFL failed the slope rule, the ELF passed but has not played since 2025. So there is no fitted file."""
import sys

import numpy as np
import pandas as pd

import completed as D
import lines as Z

M, T, FT = D.M, D.T, D.FT
import final as FI  # noqa: E402

SLOT = "CFL"                                                  # model.py knows only its own pool names; each league gets a rater of its own, so this slot is empty
MIN, OVER = 300, {"ELF"}                                     # the ELF stopped after 2025


def load(pool):
    """Dated games, and games known only to lie in a range of days: these count on the last possible day."""
    g = pd.read_csv(FT + "/games.csv.gz", low_memory=False, dtype=D.ID)
    b = pd.read_csv(FT + "/bounded_rows.csv.gz", low_memory=False, dtype=D.ID)
    g, b = g[g.pool == pool].assign(exact=True), b[b.pool == pool].assign(exact=False)
    b["date"] = b.date_to
    d = pd.concat([g, b[[c for c in b if c in g]]], ignore_index=True)
    d["day"] = (pd.to_datetime(d.date) - M.EPOCH).dt.days.astype(int)
    d["neutral"] = d.neutral.astype(str).isin(["True", "1", "1.0"])
    return d.sort_values(["day", "exact", "home", "away"], ascending=[True, False, True, True]).reset_index(drop=True)


def rate(d):
    """Rating margin and total before each game; results enter after the day. The level starts at the first season's average, and that season is never scored."""
    R = M.Rater({SLOT: T.E.stage1_params()["NCAA"]})
    first = d[d.season == d.season.min()]
    R.mu[SLOT] = float((first.hs + first["as_"]).mean() / 2)
    out, pend, cur = np.empty((len(d), 2)), [], None
    for i, (h, a, s, day, neu, hs, as_) in enumerate(zip(d.home, d.away, d.season, d.day, d.neutral, d.hs, d["as_"])):
        if day != cur:
            for x in pend:
                R.update(*x)
            pend, cur = [], day
        th, ta, mu, hg, eh, ea = R.features(SLOT, h, a, "na", "na", s, day, neu)
        out[i] = eh - ea + hg, 2 * mu + eh + ea
        for t in (th, ta):
            t.n, t.games, t.last = t.n + 1, t.games + 1, day
        pend.append((SLOT, th, ta, mu, hg, eh, ea, hs, as_))
    for x in pend:
        R.update(*x)
    return out, R


def correction(r, y, day, at):
    """Ridge on rating margin and total (penalty and half-life of the main model)."""
    from sklearn.linear_model import Ridge
    m, s = r.mean(0), r.std(0) + 1e-9
    w = 0.5 ** ((at - day) / 365.25 / FI.HALF_LIFE)
    f = [Ridge(alpha=3.0).fit((r - m) / s, y[:, j] - r[:, j], sample_weight=w) for j in range(2)]
    return dict(mean=m.tolist(), sd=s.tolist(), coef=[x.coef_.tolist() for x in f], intercept=[float(x.intercept_) for x in f])


def means(r, c):
    z = (r - np.array(c["mean"])) / np.array(c["sd"])
    return r + z @ np.array(c["coef"]).T + np.array(c["intercept"])


def out_of_time(d, r):
    """Corrected means of each season's dated games from earlier seasons only; the plain rating while fewer than 60 dated games came before."""
    y, day = np.column_stack([d.hs - d["as_"], d.hs + d["as_"]]).astype(float), d.day.to_numpy()
    mu, ex, yr = np.full((len(d), 2), np.nan), d.exact.to_numpy(), d.season.to_numpy()
    for Y in sorted(set(yr))[1:]:
        tr, te = ex & (yr < Y) & (yr > yr.min()), ex & (yr == Y)
        mu[te] = means(r[te], correction(r[tr], y[tr], day[tr], (pd.Timestamp(f"{Y}-01-01") - M.EPOCH).days)) if tr.sum() >= 60 else r[te]
    return mu, y


def spread(e, nu):
    return float(np.sqrt((e ** 2).mean() * (nu - 2) / nu))


def pmf(mu, s, nu, sup, no_tie=False):
    p = M.t_pdf((sup[None, :] - np.asarray(mu)[:, None]) / s, nu)
    if no_tie:
        p = np.where(sup == 0, 0.0, p)
    return p / p.sum(1, keepdims=True)


def walk():
    rows = []
    for pool in ("GFL", "ELF"):
        d = load(pool)
        r, _ = rate(d)
        mu, y = out_of_time(d, r)
        yr, ex, P, B, O = d.season.to_numpy(), d.exact.to_numpy(), [], [], []
        for Y in sorted(set(yr)):
            old, te = np.isfinite(mu[:, 0]) & (yr < Y), ex & (yr == Y)
            past = yr < Y
            if old.sum() < 60:
                continue
            s = [spread((y - mu)[old, j], n) for j, n in enumerate((FI.NU_M, FI.NU_T))]
            b = [spread(y[past, j] - y[past, j].mean(), n) for j, n in enumerate((FI.NU_M, FI.NU_T))]
            c = np.repeat(y[past].mean(0)[None], te.sum(), 0)
            Q = d[te]
            for L, m, v in ((P, mu[te], s), (B, c, b)):
                p, km, kt = Z.at_lines(pmf(m[:, 0], v[0], FI.NU_M, M.MR, True), pmf(m[:, 1], v[1], FI.NU_T, M.TR), c[:, 0], c[:, 1])
                L.append(p)
            O.append(Z.outcomes(Q, km, kt))
        P, B, O = np.vstack(P), np.vstack(B), np.vstack(O)
        L = Z.ll(P, O) - Z.ll(B, O)
        for f in ("ALL", "HANDICAP", "TOTAL", "WINNER"):
            j = np.ones(11, bool) if f == "ALL" else Z.FAM == f
            e, lo, hi = Z.boot(L[:, j])
            k = np.isfinite(O[:, j])
            rows.append(dict(league=pool, family=f, games=len(L), baseline=round(float(np.nanmean(Z.ll(B, O)[:, j])), 4), diff=round(e, 4), lo=round(lo, 4), hi=round(hi, 4), slope=round(Z.slope(P[:, j].ravel(), O[:, j].ravel())[0], 2),
                             mean_p=round(P[:, j][k].mean(), 3), rate=round(O[:, j][k].mean(), 3)))
        x = {q["family"]: q for q in rows[-4:]}
        good = len(L) >= MIN and x["ALL"]["hi"] < 0 and all(0.8 <= x[f]["slope"] <= 1.25 for f in ("HANDICAP", "TOTAL"))
        print(pool, "passes" if good else "fails", "| still plays:", pool not in OVER, "| ties on file:", int((y[:, 0] == 0).sum()), "of", len(y))
    R = pd.DataFrame(rows)
    R.to_csv(Z.RES + "/new_leagues.csv", index=False)
    print(R.to_string())


if __name__ == "__main__":
    for step in sys.argv[1:]:
        globals()[step]()
