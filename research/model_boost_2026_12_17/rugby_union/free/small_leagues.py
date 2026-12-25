"""Rugby union leagues with ratings of their own: the English Championship, Italy's Serie A Elite, Portugal's Divisao de Honra (Super XV), Premiership Women's Rugby and women's internationals. No bookmaker number is read.

    dist = distribution(competition, home, away, day, cut=None, neutral=False)     raises free_lib.Refuse when it cannot answer

Attack/defence ratings of the main engine (its settings from before 23 December 2026, as tested) on these leagues' own results only (params/results.csv.gz), so no forecast of the main model can move.
A league's scoring level and home edge start at the average of the main club leagues and give way to its own results; its spread is the main spread formula times a
league factor pulled to 1. Only the leagues listed under "served" in params/small_params.json are answered (they passed the test of plan_20261223.md); the rest are refused.
Eight other leagues were answered for a few hours on 23 December 2026. Their results came from a site whose terms forbid copying by programs, so they were taken out again.
Italy and Portugal came back on 25 December 2026 with results from other sources (data/rugby_union/gap_fill_r3). Bounded rows (no day known) move ratings and never count for a spread."""
import json
import os
import re

import numpy as np

import table as T

HERE = os.path.dirname(os.path.abspath(__file__))
CLUB = ("Premiership", "Top 14", "United Rugby Championship", "Pro D2", "Super Rugby", "NPC", "Currie Cup", "Japan League One", "Major League Rugby")
_C = {}


def history():
    """All stored games of the small leagues, sorted by day; `day` is an ordinal."""
    if "h" not in _C:
        _C["h"] = T.small(T.load())
    return _C["h"]


def starts(main, day, M, P):
    """{engine: start values}: average level and home edge of the main club leagues before `day`, and the weight of that start in games."""
    out, h = {}, main[main.day < day]
    for e in ("margin", "total"):
        o, st = M.run_ratings(h, M.Params(**P["engines"][e]), return_state=True)
        k = (h.day > day - 3650).to_numpy() & h.competition.isin(CLUB).to_numpy()
        rh, ra = (h.home_score.to_numpy(float) - o[:, 0])[k], (h.away_score.to_numpy(float) - o[:, 1])[k]
        mu, ho = (np.array([st[k]["15s/" + c] for c in CLUB if "15s/" + c in st[k]]) for k in ("mu", "home"))
        # games of evidence one league average is worth: noise of one game against the difference between leagues
        out[e] = dict(mu0=float(mu.mean()), home0=float(ho.mean()), n_mu=float(((rh + ra) / 2).var() / mu.var(ddof=1)), n_home=float((rh - ra).var() / ho.var(ddof=1)))
    return out


def run(h, p, s, M, wide=1.0, known=True):
    """Expected home and away points of every game from earlier days only, and the final state in the main engine's layout."""
    att, dfn, Pa, Pd, last, ng, mu, home, n = {}, {}, {}, {}, {}, {}, {}, {}, {}
    out = np.empty((len(h), 4))
    cols = list(zip(h.home_key, h.away_key, "15s/" + h.competition, h.day, h.neutral.astype(bool), h.home_score, h.away_score))
    i = 0
    while i < len(cols):
        j = i
        while j < len(cols) and cols[j][3] == cols[i][3]:
            j += 1
        for g in range(i, j):
            a, b, c, d, neu, _, _ = cols[g]
            mu.setdefault(c, s["mu0"]), home.setdefault(c, s["home0"]), n.setdefault(c, [0, 0])
            for t in (a, b):
                if t not in att:
                    att[t], dfn[t], Pa[t], Pd[t], last[t], ng[t] = p.new_att, p.new_def, p.P0 * wide, p.P0 * wide, d, 0
                gap = d - last[t]
                if gap > 0:
                    if gap > 60:
                        att[t], dfn[t], Pa[t], Pd[t] = att[t] * p.shrink_break, dfn[t] * p.shrink_break, Pa[t] + p.q_break, Pd[t] + p.q_break
                    Pa[t], Pd[t], last[t] = Pa[t] + p.q * gap, Pd[t] + p.q * gap, d
            e = 0.0 if neu else home[c] / 2
            out[g] = (mu[c] + e + att[a] + dfn[b], mu[c] - e + att[b] + dfn[a], ng[a], ng[b]) if known else (mu[c] + e, mu[c] - e, ng[a], ng[b])
        for g in range(i, j):
            a, b, c, d, neu, x, y = cols[g]
            rh, ra = x - out[g, 0], y - out[g, 1]
            for q, r, v in ((a, b, rh), (b, a, ra)):
                S = Pa[q] + Pd[r] + p.R
                ka, kd = Pa[q] / S, Pd[r] / S
                att[q], dfn[r], Pa[q], Pd[r] = att[q] + ka * v, dfn[r] + kd * v, Pa[q] * (1 - ka), Pd[r] * (1 - kd)
            n[c][0] += 1
            mu[c] += max(p.k_mu, 1 / (n[c][0] + s["n_mu"])) * (rh + ra) / 2
            if not neu:
                n[c][1] += 1
                home[c] += max(p.k_home, 1 / (n[c][1] + s["n_home"])) * (rh - ra)
            for t in (a, b):
                ng[t], last[t] = ng[t] + 1, d + 1
        i = j
    zero = dict.fromkeys(att, 0.0)
    return out, dict(att=att, dfn=dfn, Pa=Pa, Pd=Pd, last=last, ngames=ng, form=zero, mu=mu, home=home, th={})


def spread(main_fit, pm, pt, m, t, comp, M, pull=300.0):
    """The main spread formula and key numbers with one factor per small league, from earlier errors."""
    d = dict(main_fit, cm={}, ct={})
    if len(pm):
        vm, vt = (v ** 2 for v in M.sds(d, pm, pt, comp))
        for c in np.unique(comp):
            k = comp == c
            w = k.sum() / (k.sum() + pull)
            d["cm"][c] = float(w * ((m - pm)[k] ** 2).mean() / vm[k].mean() + 1 - w)
            d["ct"][c] = float(w * ((t - pt)[k] ** 2).mean() / vt[k].mean() + 1 - w)
    return d


def recent(h, days=1096):
    """Earlier games of the two sides of every game in the last three years."""
    d, out = {}, np.zeros((len(h), 2), int)
    for i, (a, b, day) in enumerate(zip(h.home_key, h.away_key, h.day)):
        out[i] = [sum(day - days <= v < day for v in d.get(t, ())) for t in (a, b)]
        for t in (a, b):
            d.setdefault(t, []).append(day)
    return out


def main_errors(h, M, P):
    """The main results, with the walk-forward ratings-only forecasts that the spread is fitted on: with the clubs' ratings, and with the league's level and home edge only."""
    h = h[h.lane == "15s"].sort_values(["day", "source_ref"], kind="stable").reset_index(drop=True)
    h["margin"], h["total"] = h.home_score - h.away_score, h.home_score + h.away_score
    om, ot = (M.run_ratings(h, M.Params(**P["engines"][e])) for e in ("margin", "total"))
    return h, dict(known=(om[:, 0] - om[:, 1], ot[:, 0] + ot[:, 1]), blank=(np.where(h.neutral.to_numpy(float) > 0, 0, om[:, 9]), 2 * ot[:, 8]))


def main_fit(h, e, cut, M):
    k = (h.day.to_numpy() < cut) & (h.day.to_numpy() >= 733773)                      # 1 January 2010
    return M.fit_dist(e[0][k], e[1][k], h.margin.to_numpy(float)[k], h.total.to_numpy(float)[k], ("15s/" + h.competition).to_numpy()[k])


def slopes(base, m, comp, tr, want, pull=300.0):
    """{league: slope of the expected margin} from earlier errors, pulled to the slope of all small leagues together."""
    f = lambda k: float((base[k] * m[k]).sum() / (base[k] ** 2).sum())  # noqa: E731
    if tr.sum() <= 100:
        return dict.fromkeys(want, 1.0)
    out = {}
    for c in want:
        k = tr & (comp == c)
        w = k.sum() / (k.sum() + pull)
        out[c] = w * f(k) + (1 - w) * f(tr) if k.any() else f(tr)
    return out


def fit(h, main, M, P, starts_, variant):
    """State and spread after every game of `h` (small leagues) and `main` (main results)."""
    wide = 4.0 if variant in ("S2", "S3") else 1.0
    r = {e: run(h, M.Params(**P["engines"][e]), starts_[e], M, wide) for e in ("margin", "total")}
    pm, pt = r["margin"][0][:, 0] - r["margin"][0][:, 1], r["total"][0][:, 0] + r["total"][0][:, 1]
    ok, comp, m, t = (recent(h).min(1) >= 3) & ~h.bounded.to_numpy(bool), ("15s/" + h.competition).to_numpy(), h.margin.to_numpy(float), h.total.to_numpy(float)
    b = slopes(pm, m, comp, ok, np.unique(comp)) if variant == "S3" else {}
    pm = pm * np.array([b.get(c, 1.0) for c in comp])
    mh, me = main_errors(main, M, P)
    d = spread(main_fit(mh, me["known"], 10 ** 9, M), pm[ok], pt[ok], m[ok], t[ok], comp[ok], M)
    return dict(engines={e: v[1] for e, v in r.items()}, dist=d, slope=b)


def params():
    if "p" not in _C:
        with open(os.path.join(HERE, "params", "small_params.json"), encoding="utf8") as f:
            _C["p"] = json.load(f)
    return _C["p"]


def league(text, plain):
    """Small league of a competition text, else None. Rounds after a dash are ignored; the country has to be named where the name alone is used elsewhere."""
    t = plain(re.split(r"\s+-\s+", str(text))[0])
    return next((c for c, v in params()["leagues"].items() if t in v["names"]), None)


def side(raw, comp, h, day, L, need=3, span=1096):
    """(club of the league, its games in the last three years); only the league's own spelling or a listed alias counts, never another club or another kind of side."""
    v, name = params()["leagues"][comp], L.plain(raw)
    women = "Women" in comp
    h = h[h.competition.map(T.POOL) == T.POOL[comp]]
    names = {L.plain(n): n for n in set(h.home) | set(h.away)}
    if women:                                              # the stored women's sides carry no "W"
        name = re.sub(r" (?:women|ladies|w|\(w\))$", "", name)
    club = names.get(name) or v["aliases"].get(name)
    d = h.day[(h.home == club) | (h.away == club)]
    n = int(((d < day) & (d >= day - span)).sum())
    if club is None or n < need:
        raise L.Refuse(f"{raw!r} is not a side of the stored {comp} results or has too few games there ({n} in the last three years, {need} needed)", [f"earlier results of {raw} ({n} stored in the last three years, {need} needed)"])
    return club, n


def distribution(comp, home, away, day, cut, neutral, L, M, base):
    """Margin and total distribution of one game. `cut`: None for the saved state, else only results before that day. `base`: (settings, main results before the cut)."""
    v = params()["leagues"][comp]
    if not v["served"]:
        raise L.Refuse(f"{comp} is stored but did not pass its test, so no number is given ({v['why']})", [f"more results of {comp}"])
    h = history()
    a, b = (side(x, comp, h[h.day <= params()["state_day"]] if cut is None else h[h.day < cut], day, L) for x in (home, away))
    if a[0] == b[0]:
        raise L.Refuse(f"both sides read as {a[0]}")
    P = base()[0]
    if ("s", cut) not in _C:
        if cut is None:
            import gzip
            with gzip.open(os.path.join(HERE, "params", "small_state.json.gz"), "rt", encoding="utf8") as f:
                _C["s", cut] = json.load(f)
        else:
            _C["s", cut] = fit(h[h.day < cut].reset_index(drop=True), base()[1], M, P, params()["starts"], params()["variant"])
    s, c = _C["s", cut], "15s/" + comp
    p = {e: M.Params(**dict(P["engines"][e], P0=P["engines"][e]["P0"] * (4.0 if params()["variant"] != "S1" else 1.0))) for e in ("margin", "total")}
    r = {e: M.engine_row(s["engines"][e], p[e], f"{T.POOL[comp]}:{a[0]}", f"{T.POOL[comp]}:{b[0]}", c, day, neutral) for e in p}
    pm, pt = float(r["margin"][0] - r["margin"][1]) * s["slope"].get(c, 1.0), float(r["total"][0] + r["total"][1])
    fm, ft = M.pmfs(s["dist"], [pm], [pt], [c])
    return fm[0], ft[0], pm, pt, a, b
