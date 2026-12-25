"""Full refit of the bookmaker-free rugby league model from the stored results.

    python refit.py                    refit everything and compare with the shipped files (about 5 minutes)
    python refit.py --out DIR          the same, and write the new parameter files to DIR
    python refit.py --table FILE       a finished results table, such as the one in final_training/

Refitted: both rating systems for every setting in params/rating_settings.json.gz (280) and search.MASSEY (20), the yearly choice among them, the engine ridge, the blend weights,
the spreads, the common-score weights, the UK total correction, and the saved state. Not refitted: the ground, rain and player terms (improve_model/, frozen) and the score weights of joint().

THE TABLE (table.py): the private results of 23 December 2026, the rows of the gap fill and the corrections. NEW RESULTS: this script never opens a web page; add newer rows to a copy of the table yourself. It stops on
rows that name Flashscore, ESPN or ffr13.fr: their terms forbid it. A game counts only if it was over at the cutoff in predict_free.py (22 December 2026, 12:00 AM AEDT = 21 December 2026,
13:00 UTC); with a date only, the last day used is the 20th. No bookmaker number is read."""
import argparse
import csv
import datetime as dt
import gzip
import json
import math
import os
import re
import sys
import time
from pathlib import Path

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "1"                                    # many small systems: more threads make it slower
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import predict_free as F  # noqa: E402

sys.path[:0] = [F.SPORT, os.path.dirname(os.path.dirname(os.path.dirname(F.SPORT)))]
import baseline  # noqa: E402
import export  # noqa: E402
import model  # noqa: E402
import search  # noqa: E402
import table  # noqa: E402
import validate as V  # noqa: E402

if table.FRENCH not in V.SEL_POOLS:
    V.SEL_POOLS = [*V.SEL_POOLS, table.FRENCH]              # a pool of its own; too few games for its own settings yet: it takes those that suit the other men's club leagues

PAR = os.path.join(F.HERE, "params")
CLOSED = r"flashscore|livesport|espn|ffr13"
LAST_DATE = (F.CUTOFF.date() - dt.timedelta(days=1)).isoformat()
FAMILY = dict(NRL="MEN_CLUB", UK="MEN_CLUB", NSW_CUP="MEN_CLUB", QLD_CUP="MEN_CLUB", ORIGIN="MEN_CLUB", INTL="MEN_REP", FR_ELITE1="MEN_CLUB")
FILES = ("params.json", "state_elo.csv", "state_massey.csv", "state_engine.json", "teams.csv")


def ratings(g, cs):
    """model.rating_pass for many settings side by side: expected margin and total of every game, from earlier days only."""
    a = {k: np.array([getattr(c, k) for c in cs]) for k in ("k_m", "k_t", "k_h", "k_mu", "k_off", "boost", "carry_m", "carry_t", "clip", "h0", "new_k", "final_h")}
    n, z, lcm, lct = len(g), np.zeros(len(cs)), np.log(a["carry_m"]) / 365.0, np.log(a["carry_t"]) / 365.0
    pool, grp, D, hf, fin = g.pool.tolist(), g.group.tolist(), g.day.tolist(), g.home_flag.tolist(), g.is_final.tolist()
    hk, ak = (g.pool + ":" + g.home).tolist(), (g.pool + ":" + g.away).tolist()
    hs, as_ = g.home_score.astype(float).tolist(), g.away_score.astype(float).tolist()
    Sx, Tx, N, Lst, TI, H, MU, OFF, NS, NT = ({} for _ in range(10))
    EM, ET = np.empty((n, len(cs)), np.float32), np.empty((n, len(cs)), np.float32)
    i = 0
    while i < n:
        j, d, day = i, D[i], []
        while j < n and D[j] == d:
            j += 1
        for r in range(i, j):
            h, w, G, p = hk[r], ak[r], grp[r], pool[r]
            for k in (h, w):
                if k not in Sx:
                    Sx[k], Tx[k], N[k], Lst[k] = NS.get(p, z).copy(), NT.get(p, z).copy(), 0, d
                gap = d - Lst[k]
                if gap > 30:
                    Sx[k], Tx[k], Lst[k] = Sx[k] * np.exp(lcm * gap), Tx[k] * np.exp(lct * gap), d
            if G not in MU:
                MU[G] = np.full(len(cs), 32.0 if G.startswith("W") else 40.0)
            t1, t2 = (G, G) if G in model.LEAGUE_GROUPS else (TI.get(h, G), TI.get(w, G))
            edge = H.get(G, a["h0"]) * (a["final_h"] if fin[r] else 1.0)
            em = edge * hf[r] + Sx[h] - Sx[w] + (OFF.get(t1, z) - OFF.get(t2, z) if t1 != t2 else 0.0)
            et = MU[G] + Tx[h] + Tx[w]
            EM[r], ET[r] = em, et
            day.append((r, h, w, G, t1, t2, em, et))
        for r, h, w, G, t1, t2, em, et in day:
            rm, rt, p = np.clip(hs[r] - as_[r] - em, -a["clip"], a["clip"]), hs[r] + as_[r] - et, pool[r]
            for k, s in ((h, 1.0), (w, -1.0)):
                kk = 1 + a["boost"] * math.exp(-N[k] / 8.0)
                Sx[k], Tx[k] = Sx[k] + s * a["k_m"] * kk * rm / 2, Tx[k] + a["k_t"] * kk * rt / 2
                N[k] += 1
                Lst[k] = d
                if N[k] == 10:
                    NS[p], NT[p] = NS.get(p, z) + a["new_k"] * (Sx[k] - NS.get(p, z)), NT.get(p, z) + a["new_k"] * (Tx[k] - NT.get(p, z))
            if G in model.LEAGUE_GROUPS:
                TI[h] = TI[w] = G
            if t1 != t2:
                OFF[t1], OFF[t2] = OFF.get(t1, z) + a["k_off"] * rm / 2, OFF.get(t2, z) - a["k_off"] * rm / 2
            H[G], MU[G] = H.get(G, a["h0"]) + a["k_h"] * rm * hf[r], MU[G] + a["k_mu"] * rt
        i = j
    return EM.T, ET.T


def least_squares(g, cfgs, final_h=0.5):
    """model.massey_pass for many (time scale, shrinkage) pairs side by side."""
    n = len(g)
    EM, ET = np.full((len(cfgs), n), np.nan, np.float32), np.full((len(cfgs), n), np.nan, np.float32)
    for pool, ix in g.groupby("pool").indices.items():
        sub = g.iloc[ix]
        teams, grps = pd.Index(sorted(set(sub.home) | set(sub.away))), pd.Index(sorted(set(sub.group)))
        nt, ng = len(teams), len(grps)
        hi, ai, gi = teams.get_indexer(sub.home), teams.get_indexer(sub.away), nt + grps.get_indexer(sub.group)
        hf = sub.home_flag.to_numpy(float) * np.where(sub.is_final.to_numpy(bool), final_h, 1.0)
        mm, tt, days = sub.margin.to_numpy(float), sub.total.to_numpy(float), sub.day.to_numpy()
        prior = 34.0 if pool.startswith("W") or pool == "NRLW" else 40.0
        ud, st = np.unique(days, return_index=True)
        en = np.r_[st[1:], len(days)]
        for tau in sorted({c[0] for c in cfgs}):
            ci = [i for i, c in enumerate(cfgs) if c[0] == tau]
            Rm = np.stack([np.diag([cfgs[i][1]] * nt + [1e-3] * ng) for i in ci])
            Rt, extra = Rm + np.diag([0.0] * nt + [0.5] * ng), np.r_[np.zeros(nt), 0.5 * prior * np.ones(ng)]
            Am, At, bm, bt = np.zeros((nt + ng, nt + ng)), np.zeros((nt + ng, nt + ng)), np.zeros(nt + ng), np.zeros(nt + ng)
            sm, su, last = np.zeros((len(ci), nt + ng)), np.zeros((len(ci), nt + ng)), None
            for d, a, b in zip(ud, st, en):
                if last is not None:
                    q = np.exp(-(d - last) / tau)
                    Am *= q
                    bm *= q
                    At *= q
                    bt *= q
                last = d
                if Am.any():
                    sm = np.linalg.solve(Am + Rm, np.tile(bm[None, :, None], (len(ci), 1, 1)))[..., 0]
                    su = np.linalg.solve(At + Rt, np.tile((bt + extra)[None, :, None], (len(ci), 1, 1)))[..., 0]
                h, v, k = hi[a:b], ai[a:b], gi[a:b]
                EM[np.ix_(ci, ix[a:b])] = np.where(np.diag(Am)[k] > 1e-9, sm[:, k] * hf[a:b] + sm[:, h] - sm[:, v], 4.0 * hf[a:b])
                ET[np.ix_(ci, ix[a:b])] = np.where(np.diag(At)[k] > 1e-9, su[:, k], prior) + su[:, h] + su[:, v]
                for j in range(a, b):
                    I, x = np.array([hi[j], ai[j], gi[j]]), np.array([1.0, -1.0, hf[j]])
                    Am[np.ix_(I, I)] += np.outer(x, x)
                    bm[I] += x * mm[j]
                    At[np.ix_(I, I)] += 1.0
                    bt[I] += tt[j]
    return EM, ET


def engine_ridge(g):
    """The third forecaster, refitted each 1 January."""
    from ml.sport_models import engine
    d = baseline.frame(g)
    x, ok, _ = engine.design("rugby_league", d, [])
    y, known, yr, p = d[["u", "v"]].to_numpy(float), d.known.to_numpy(), g.year.to_numpy(), np.full((len(g), 2), np.nan)
    for Y in range(2006, yr.max() + 1):
        tr, te = ok & (known <= dt.date(Y, 1, 1).toordinal()) & ~g.bounded.to_numpy(), ok & (yr == Y)
        if tr.sum() >= 100 and te.any():
            p[te] = engine.predict(engine.fit("rugby_league", x[tr], y[tr]), x[te])
    return p


def ground_term(g, resid):
    """The ground term as improve_model fits it, on the errors of earlier years: only the UK total correction reads it. Rows without ground facts count as a usual home ground."""
    f = pd.read_csv(os.path.join(PAR, "grounds.csv.gz"), dtype={"match_id": str}).drop_duplicates("match_id").set_index("match_id").reindex(g.match_id).fillna(0.0)
    fam = np.array([FAMILY.get(p, "WOMEN") for p in g.pool])
    at_theirs = (f.a_share.to_numpy(float) >= 0.3) & (g.home_flag.to_numpy(float) == 1)
    X = np.column_stack([c * (fam == k) for k in ("MEN_CLUB", "MEN_REP", "WOMEN") for c in (f.away_ground.to_numpy(float), at_theirs.astype(float), f.neutral.to_numpy(float))]).astype(float)
    yr, has, out = g.year.to_numpy(), np.isfinite(resid), np.zeros(len(g))
    for Y in range(2005, yr.max() + 1):
        tr, te = has & (yr >= 1998) & (yr < Y), has & (yr == Y)
        if tr.sum() >= 100:
            A, pen = np.column_stack([X[tr], np.ones(tr.sum())]), np.eye(X.shape[1] + 1) * 30.0
            pen[-1, -1] = 0
            out[te] = X[te] @ np.linalg.solve(A.T @ A + pen, A.T @ resid[tr])[:-1]
    return out


def uk_total(g, bm, bt, mu):
    """{year: level, per 10 points of expected total above 42, per 10 points of expected winning margin}, from the errors of earlier years (half-life two years, penalty 50)."""
    k, yr, r = (g.pool == "UK").to_numpy() & np.isfinite(mu), g.year.to_numpy(), g.total.to_numpy(float) - bt
    A, out = np.column_stack([np.ones(len(g)), (bt - 42) / 10, np.minimum(np.abs(mu), 40) / 10]), {}
    for Y in range(2013, 2028):
        z = k & (yr < Y)
        w = 0.5 ** ((dt.date(Y, 1, 1).toordinal() - g.day.to_numpy()[z]) / 365.25 / 2)
        out[str(Y)] = [round(float(v), 4) for v in np.linalg.solve((A[z] * w[:, None]).T @ A[z] + 50 * np.eye(3), (A[z] * w[:, None]).T @ r[z])]
    return out


def means(g, cs, say=print):
    """(the dated games, blended margin, blended total, choices): all rows move the ratings, bounded rows are then dropped, so that no choice or error reads them."""
    V.set_nmin(g)
    t0, k = time.time(), ~g.bounded.to_numpy()
    E, Q, p = ratings(g, [model.Params(**c) for c in cs]), least_squares(g, search.MASSEY), engine_ridge(g)[k]
    say("ratings", round(time.time() - t0), "s", flush=True)
    g, V.NMIN = g[k].reset_index(drop=True), V.NMIN[k]
    e_m, e_t, s_e = V.select_topk(g, E[0][:, k], E[1][:, k], K=3)
    q_m, q_t, s_q = V.select_topk(g, Q[0][:, k], Q[1][:, k], K=1)
    bm, bt, s_b = V.blend(g, [e_m, q_m, p[:, 0]], [e_t, q_t, p[:, 1]])
    return g, bm, bt, dict(elo=s_e, massey=s_q, blend=s_b, elo_configs=cs, massey_configs=search.MASSEY)


def fit(g):
    """(selection, UK total correction) for every year from 2016; 2027 is the served one."""
    with gzip.open(os.path.join(PAR, "rating_settings.json.gz"), "rt", encoding="utf8") as f:
        cs = json.load(f)
    g, bm, bt, S = means(g, cs)
    d = {Y: V.dist_settings(g, bm, bt, Y) for Y in range(2016, 2028)}
    sel = V.selection_json(g, None, S, {Y: v[0] for Y, v in d.items()}, {Y: v[1] for Y, v in d.items() if Y < 2027}, *d[2027])
    return json.loads(json.dumps(sel)), uk_total(g, bm, bt, bm + ground_term(g, g.margin.to_numpy(float) - bm))


def numbers(path):
    """{name: number} of a parameter file."""
    if str(path).endswith(".csv"):
        with open(path, encoding="utf8") as f:
            rows = list(csv.reader(f))
        text = {"cfg", "key", "tier", "pool", "kind", "name", "names"}
        c = [i for i, k in enumerate(rows[0]) if k not in text]
        return {"|".join(x for i, x in enumerate(r) if i not in c) + "|" + rows[0][i]: float(r[i]) for r in rows[1:] for i in c if r[i] != ""}
    out = {}

    def walk(o, p):
        if isinstance(o, (dict, list)):
            for k, v in (o.items() if isinstance(o, dict) else enumerate(o)):
                walk(v, f"{p}/{k}")
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            out[p] = float(o)
    with open(path, encoding="utf8") as f:
        walk(json.load(f), "")
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--table")
    a.add_argument("--out")
    a = a.parse_args()
    t0 = time.time()
    raw = table.rows(a.table)
    if raw.source_url.str.contains(CLOSED, flags=re.I).any() or (raw.source_url.str.strip() == "").any():
        sys.exit("stopped: a row names no source, or one whose terms forbid this use")
    g = table.load(a.table)
    late = int((g.date > LAST_DATE).sum())
    g = g[g.date <= LAST_DATE].reset_index(drop=True)
    print(f"{len(g)} results, {g.date.min()} to {g.date.max()}; {late} left out because they may have ended after the cutoff; nothing is fetched", flush=True)
    sel, uk = fit(g)
    sel["note"] = "Final refit of 25 December 2026 on the completed table, on " + F.KNOWN + ". Settings of each year chosen on earlier years only; 2027 is the served one. No bookmaker number was used."
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "params"
        out.mkdir()
        export.PARAMS, export.STATE_DATE, V.HERE = out, dt.date.fromordinal(F.STATE_DAY).isoformat(), Path(tmp)
        V.write_teams(g)
        export.write(sel, export.build_state(g, sel, 2027), keep_since_day=dt.date(2019, 1, 1).toordinal())
        par = dict(F._par(), uk_total=uk, built="2026-12-25", through="2026-12-21T13:00Z (22 December 2026, 12:00 AM AEDT)")
        (out / "free_params.json").write_text(json.dumps(par, ensure_ascii=False), encoding="utf8", newline="\n")
        for name in (*FILES, "free_params.json"):
            if not os.path.exists(os.path.join(PAR, name)):
                print(name, "is not in params/ yet")
                continue
            u, v = numbers(os.path.join(PAR, name)), numbers(out / name)
            d = [abs(u[k] - v[k]) for k in u if k in v]
            print(f"{name}: {len(set(u) ^ set(v))} numbers on one side only, {sum(x > 1e-6 for x in d)} of {len(d)} differ by more than 1e-6, largest {max(d, default=0):.3g}")
        if a.out:
            os.makedirs(a.out, exist_ok=True)
            for f in out.iterdir():
                (Path(a.out) / f.name).write_bytes(f.read_bytes())
    print(round(time.time() - t0), "seconds")


if __name__ == "__main__":
    main()
