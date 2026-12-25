#!/usr/bin/env python3
"""Out-of-time checks for the ice hockey best model (BEST_SPEC.md, 18 December 2026).

Subcommands (at most 2 processes, OMP_NUM_THREADS=1; private inputs under ~/sports_private_data/...):

  components  vectorised checks of every piece predict_best.py can use, on the years each piece was tested:
                * NHL markets (moneyline, puck line, total; closing and opening): v4 model, the no-price
                  recalibration layer, the de-margined price, the fitted blends. Test = the Hugging Face consensus
                  seasons 2025-26 and 2026-27 (untouched by every fit and choice); development = SBR 2016-2022
                  (the market layer was fitted there, so its development rows are in-sample: reported, not used
                  for choice).
                * starting goalies (edge round walk-forward distributions): v4 vs v4 + actual starter and
                  v4 + predicted starter, development 2016-2022, test 2023-01-01..2026-12-15.
                * rest days, all 17 competitions: v4 with the rest flags as known from the schedule vs the same
                  model with the rest flags unknown (set to a normal 2-3 day gap), 2016-2019 and untouched 2020-2026.
              The NHL market rows form the decision table: a piece changes p in predict_best only if the pooled
              out-of-time interval (development rows out of sample for the piece + test) is entirely below 0
              (row note "DECISION: used"). -> results/best_components.csv
  e2e         predict_best.predict itself, game by game, on the 1,924 NHL test games (as_of = the game's UTC date;
              the base model replays only results dated before it), with info lines built from the test prices:
              none / +Price / +Opening / +Rest / +Goalies / all. -> results/best_e2e_ablation.csv
  repro       predict_best (no info) against the stored walk-forward fold predictions on a random sample of
              non-NHL untouched games (2020-2026): it must reproduce the v4 component. -> results/best_repro.csv

Bootstrap intervals resample games (20,000 draws per interval).
"""
from __future__ import annotations

import json
import os
import pickle
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(SPORT, "../../.."))
for p in (SPORT, ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey")
BP = os.path.join(PRIV, "best")
RES = os.path.join(HERE, "results")
os.makedirs(BP, exist_ok=True)
os.makedirs(RES, exist_ok=True)
SEED = 20261218
NB = 20000
DRAWS = {"n": 0}


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-z))


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(diff, rng, B=NB):
    """Game bootstrap 95% interval of the mean of a per-game quantity."""
    diff = np.asarray(diff, float)
    n = len(diff)
    out = np.empty(B)
    step = max(1, 2_000_000 // max(n, 1))
    for s in range(0, B, step):
        k = min(step, B - s)
        idx = rng.integers(0, n, size=(k, n))
        out[s:s + k] = diff[idx].mean(axis=1)
    DRAWS["n"] += B * n
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def row(rng, check, period, games, name, ref, l_new, l_ref, b_new=None, b_ref=None, note=""):
    d = l_new - l_ref
    lo, hi = boot(d, rng)
    r = dict(check=check, period=period, games=int(len(d)), candidate=name, reference=ref,
             ll_candidate=float(np.mean(l_new)), ll_reference=float(np.mean(l_ref)), ll_diff=float(np.mean(d)),
             ll_diff_lo=lo, ll_diff_hi=hi, better=bool(hi < 0), worse=bool(lo > 0), note=note)
    if b_new is not None:
        r["brier_candidate"], r["brier_reference"] = float(np.mean(b_new)), float(np.mean(b_ref))
    return r


# ------------------------------------------------------------------ 1. NHL market pieces
def _fit_logit(X, y, lam=1.0):
    from scipy.optimize import minimize
    Z = np.column_stack([np.ones(len(X)), X])

    def f(w):
        z = Z @ w
        v = np.mean(np.logaddexp(0, z) - y * z) + lam * (w[1:] @ w[1:]) / len(y)
        g = Z.T @ (sig(z) - y) / len(y)
        g[1:] += 2 * lam * w[1:] / len(y)
        return v, g
    w0 = np.zeros(Z.shape[1])
    w0[1:] = 1.0 / max(1, X.shape[1])
    return minimize(f, w0, jac=True, method="L-BFGS-B").x


INNER = range(2018, 2023)  # development inner walk: fit SBR 2016..y-1, predict y (as the market round did)


def _pieces_frame(g, P):
    """Per market: per-game outcome and candidate probabilities (side A = home / over). Fitted pieces get development
    inner-walk predictions (out of sample) and test predictions from the deployed development-fitted parameters."""
    out = {}
    specs = {
        "ML": dict(y="y_ml", v4="m_ml", mkt="q_ml_c", mko="q_ml_o", ok=lambda s: np.isfinite(s.y_ml) & np.isfinite(s.q_ml_c)),
        "PL": dict(y="y_pl", v4="m_pl", mkt="q_pl_c", mko=None,
                   ok=lambda s: np.isfinite(s.y_pl) & np.isfinite(s.q_pl_c) & (s.pl_h.abs() == 1.5)),
        "TOT": dict(y="y_tot", v4="m_tot", mkt="q_tot_c", mko=None, ok=lambda s: np.isfinite(s.y_tot) & np.isfinite(s.q_tot_c)),
        "TOTO": dict(y="y_tot_o", v4="m_tot_o", mkt=None, mko="q_tot_o",
                     ok=lambda s: np.isfinite(s.y_tot_o) & np.isfinite(s.m_tot_o) & np.isfinite(s.to)),
    }
    for mk, sp in specs.items():
        s = g[sp["ok"](g).to_numpy()].copy()
        s = s[(s.source == "HF") | ((s.source == "SBR") & (s.tdate >= "2016-01-01"))]
        y = s[sp["y"]].to_numpy(float)
        v4 = s[sp["v4"]].to_numpy(float)
        F = pd.DataFrame(dict(source=s.source.to_numpy(), year=s.year.to_numpy(), y=y, v4=v4))
        if sp["mkt"]:
            F["mkt"] = s[sp["mkt"]].to_numpy(float)
        if sp["mko"]:
            F["mko"] = s[sp["mko"]].fillna(0.5).to_numpy(float)  # HF has no opening total price: assumed 50/50
        pk = {"TOTO": "TOT"}.get(mk, mk)
        cands = {"recal": ["v4"]}
        if "mkt" in F:
            cands["blend"] = ["mkt", "v4"]
        if mk == "ML" or mk == "TOTO":
            cands["openbl"] = ["mko", "v4"]
        for name, cols in cands.items():
            X = np.column_stack([logit(F[c]) for c in cols])
            pr = np.full(len(F), np.nan)
            sbr = (F.source == "SBR").to_numpy()
            for yv in INNER:
                tr, te = sbr & (F.year.to_numpy() < yv), sbr & (F.year.to_numpy() == yv)
                if te.any():
                    w = _fit_logit(X[tr], F.y.to_numpy()[tr])
                    pr[te] = sig(w[0] + X[te] @ w[1:])
            hf = (F.source == "HF").to_numpy()
            if name == "recal":
                c = P["models"][pk]["MODEL"]
                pr[hf] = sig(c["intercept"] + c["logit_p_model"] * X[hf, 0])
            elif name == "blend":
                c = P["models"][pk]["BLEND"]
                pr[hf] = sig(c["intercept"] + c["logit_p_mkt"] * X[hf, 0] + c["logit_p_model"] * X[hf, 1])
            else:
                c = P["models"][{"ML": "ML_OPEN", "TOTO": "TOT_OPEN"}[mk]]["OPENBL"]
                pr[hf] = sig(c["intercept"] + c["logit_p_mkt_open"] * X[hf, 0] + c["logit_p_model"] * X[hf, 1])
            F[name] = pr
        out[mk] = F
    return out


DECISIONS = (  # (market, what the request carries, candidate, reference)
    ("ML", "no price", "recal", "v4"), ("PL", "no price", "recal", "v4"), ("TOT", "no price", "recal", "v4"),
    ("ML", "Price", "mkt", "v4"), ("PL", "Price", "mkt", "v4"), ("TOT", "Price", "mkt", "v4"),
    ("ML", "Price", "blend", "mkt"), ("PL", "Price", "blend", "mkt"), ("TOT", "Price", "blend", "mkt"),
    ("ML", "Opening", "mko", "v4"), ("ML", "Opening", "openbl", "mko"), ("ML", "Opening", "openbl", "v4"),
    ("TOTO", "Opening", "mko", "v4"), ("TOTO", "Opening", "openbl", "v4"),
    # against what predict_best uses without the line (no-price total = recalibration; moneyline with an opener = OPENBL)
    ("TOT", "Price", "mkt", "recal"), ("TOTO", "Opening", "openbl", "recal"), ("ML", "Price", "mkt", "openbl"),
)
FITTED = {"recal", "blend", "openbl"}


def market_pieces(rng):
    """Decision table for the NHL market pieces: out-of-time log loss difference candidate - reference per period
    (development SBR rows out of sample for the piece; test HF 2025-26/2026-27) and pooled. Rule used by
    predict_best: a piece changes p only if the pooled out-of-time interval is entirely below 0."""
    P = json.load(open(os.path.join(SPORT, "market", "params_market.json")))
    g = pd.read_pickle(os.path.join(PRIV, "market", "games.pkl")).drop_duplicates(["source", "row"])
    frames = _pieces_frame(g, P)
    rows = []
    names = {"v4": "v4", "recal": "recalibration (MODEL)", "mkt": "de-margined closing price", "blend": "BLEND",
             "mko": "de-margined opening price", "openbl": "OPENBL"}
    mkname = {"ML": "moneyline", "PL": "puck line +-1.5", "TOT": "total", "TOTO": "total at the opening line"}
    for mk, what, cand, ref in DECISIONS:
        F = frames[mk]
        fitted = cand in FITTED or ref in FITTED
        dev = (F.source == "SBR").to_numpy() & (F.year.isin(list(INNER)).to_numpy() if fitted else True)
        dev &= np.isfinite(F[cand]).to_numpy() & np.isfinite(F[ref]).to_numpy()
        tst = (F.source == "HF").to_numpy()
        diffs = {}
        for per, sel in (("dev 2016-2022 SBR" + (" (inner walk 2018-2022)" if fitted else ""), dev),
                         ("test 2025-10..2026-12 HF", tst)):
            y = F.y.to_numpy()[sel]
            lc, lr = ll(F[cand].to_numpy()[sel], y), ll(F[ref].to_numpy()[sel], y)
            diffs[per] = lc - lr
            rows.append(row(rng, f"NHL {mkname[mk]}, {what}: {names[cand]} vs {names[ref]}", per, int(sel.sum()),
                            names[cand], names[ref], lc, lr, (F[cand].to_numpy()[sel] - y) ** 2,
                            (F[ref].to_numpy()[sel] - y) ** 2,
                            note="HF opening total price assumed 50/50" if (mk == "TOTO" and "mko" in (cand, ref)) else ""))
        d = np.concatenate(list(diffs.values()))
        lo, hi = boot(d, rng)
        rows.append(dict(check=f"NHL {mkname[mk]}, {what}: {names[cand]} vs {names[ref]}", period="POOLED out-of-time",
                         games=int(len(d)), candidate=names[cand], reference=names[ref], ll_diff=float(d.mean()),
                         ll_diff_lo=lo, ll_diff_hi=hi, better=bool(hi < 0), worse=bool(lo > 0),
                         note="DECISION: used" if hi < 0 else "DECISION: not used"))
    return rows


def ml_recal_all_nhl(rng):
    """The no-price moneyline recalibration on every NHL test game 2023-2026 (no price needed), from fold predictions."""
    P = json.load(open(os.path.join(SPORT, "market", "params_market.json")))
    fp = pd.read_csv(os.path.join(PRIV, "fold_predictions.csv.gz"), usecols=["date", "comp", "hg", "ag", "b_m-0.5"])
    rows = []
    for period, lo_, hi_ in (("test 2023-01-01..2026-12-15 (all NHL games)", "2023-01-01", "2026-12-15"),):
        m = fp[(fp.comp == "NHL") & (fp.date >= lo_) & (fp.date <= hi_) & np.isfinite(fp["b_m-0.5"])]
        y = (m.hg > m.ag).to_numpy(float)
        v4 = m["b_m-0.5"].to_numpy()
        c = P["models"]["ML"]["MODEL"]
        cal = sig(c["intercept"] + c["logit_p_model"] * logit(v4))
        rows.append(row(rng, "ML no price: recalibration vs v4", period, len(y), "MODEL recal", "v4", ll(cal, y), ll(v4, y), (cal - y) ** 2, (v4 - y) ** 2))
    return rows


# ------------------------------------------------------------------ 2. starting goalies (edge round walk-forward)
def goalie_pieces(rng):
    import model as M
    B = pickle.load(open(os.path.join(PRIV, "edge", "tables", "base_inputs.pkl"), "rb"))
    res = pickle.load(open(os.path.join(PRIV, "edge", "tables", "model_dists_full.pkl"), "rb"))
    nhl = B["nhl"]
    mg = (nhl.hg - nhl.ag).to_numpy()
    tt = (nhl.hg + nhl.ag).to_numpy()

    def per_game(pm, pt):
        ls = []
        for k in (-1.5, -0.5, 0.5, 1.5):
            ls.append(ll(M.p_margin_gt(pm, np.full(len(pm), k)), (mg > k).astype(float)))
        for k in (4.5, 5.5, 6.5):
            ls.append(ll(M.p_total_gt(pt, np.full(len(pt), k)), (tt > k).astype(float)))
        return np.mean(ls, axis=0)

    L = {k: per_game(v[0], v[1]) for k, v in res.items()}
    dates = nhl.date.astype(str).to_numpy()
    rows = []
    for period, a, b in (("dev 2016-2022", "2016-01-01", "2022-12-31"), ("test 2023-01-01..2026-12-15", "2023-01-01", "2026-12-15")):
        sel = (dates >= a) & (dates <= b)
        for name, note in (("v4+goalie_act", "actual starter: optimistic upper bound (known only near puck drop)"),
                           ("v4+goalie_pred", "starter predicted from the schedule (no Goalies line needed)"),
                           ("v4+travel", "travel from the schedule")):
            rows.append(row(rng, f"Goalies/travel: {name} vs v4 (mean ll of 7 margin/total events)", period, int(sel.sum()),
                            name, "v4", L[name][sel], L["v4"][sel], note=note))
    return rows


# ------------------------------------------------------------------ 3. rest days (all competitions)
def rest_pieces(rng):
    import model as M
    import validate as V
    d = V.load()
    params = json.load(open(os.path.join(PRIV, "rater_params.json")))
    f = M.rate(d, params)
    X = M.rest_features(f, d.stage.to_numpy())
    cached = pickle.load(open(os.path.join(PRIV, "walk_cals.pkl"), "rb"))
    assert cached.get("key") == V._cal_cache_key(d, params)
    cals = cached["cals"]
    X0 = X.copy()
    X0[:, :4] = 0.0  # rest unknown: no back-to-back / long-rest flags (a normal 2-3 day gap)
    comps = d.comp.to_numpy()
    yr = d.year.to_numpy()
    u = (d.hg - d.ag).to_numpy(float)
    v = (d.hg + d.ag).to_numpy(float)
    fp = pd.read_csv(os.path.join(PRIV, "fold_predictions.csv.gz"), usecols=["b_m-0.5", "b_t5.5"])
    rows = []
    out = {}
    for y in range(2016, 2027):
        ix = np.where(yr == y)[0]
        res = []
        for XX in (X, X0):
            pm, pt, _ = V.apply_cal(cals[y], comps[ix], f["lh"][ix], f["la"][ix], XX[ix], f["mu"][ix])
            ls = [ll(M.p_margin_gt(pm, np.full(len(ix), k)), (u[ix] > k).astype(float)) for k in V.KM]
            ls += [ll(M.p_total_gt(pt, np.full(len(ix), k)), (v[ix] > k).astype(float)) for k in V.KT]
            res.append((np.mean(ls, axis=0), M.p_margin_gt(pm, np.zeros(len(ix)))))
        # reproduction check against the stored fold predictions (rest known = the v4 walk-forward)
        out[y] = (ix, res[0][0], res[1][0], float(np.nanmax(np.abs(res[0][1] - fp["b_m-0.5"].to_numpy()[ix]))))
    flags = (X[:, :4].sum(axis=1) > 0)
    for period, ys in (("2016-2019 (choice years)", range(2016, 2020)), ("untouched 2020-2026", range(2020, 2027))):
        ix = np.concatenate([out[y][0] for y in ys])
        lk = np.concatenate([out[y][1] for y in ys])
        lu = np.concatenate([out[y][2] for y in ys])
        rep = max(out[y][3] for y in ys)
        for c in (None, "NHL", "KHL", "AHL"):
            s = np.ones(len(ix), bool) if c is None else comps[ix] == c
            rows.append(row(rng, f"Rest known vs unknown ({c or 'all 17 competitions'})", period, int(s.sum()), "rest known",
                            "rest unknown", lk[s], lu[s], note=f"max |P(home win)| difference to the stored fold predictions {rep:.1e}"))
            s2 = s & flags[ix]
            rows.append(row(rng, f"Rest known vs unknown, games with a back-to-back or 4+ day gap ({c or 'all'})", period,
                            int(s2.sum()), "rest known", "rest unknown", lk[s2], lu[s2]))
    return rows


def cmd_components():
    rng = np.random.default_rng(SEED)
    t0 = time.time()
    rows = market_pieces(rng)
    print("market pieces", round(time.time() - t0), "s", flush=True)
    rows += ml_recal_all_nhl(rng)
    rows += goalie_pieces(rng)
    print("goalie pieces", round(time.time() - t0), "s", flush=True)
    rows += rest_pieces(rng)
    print("rest pieces", round(time.time() - t0), "s", flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "best_components.csv"), index=False)
    with pd.option_context("display.width", 250, "display.max_colwidth", 70):
        print(out[["check", "period", "games", "ll_diff", "ll_diff_lo", "ll_diff_hi", "better", "worse"]].to_string())
    _sim("components", DRAWS["n"])


# ------------------------------------------------------------------ 4. predict_best end to end (NHL test seasons)
def _dec(q, m):
    return 1 / (min(max(q, 1e-4), 1 - 1e-4) * (1 + m))


def _requests(g, nhl, mg, rest):
    """One request per HF test game: game dict, contracts and the info lines of each ablation variant."""
    out = []
    for r in g.itertuples():
        t = nhl.loc[int(r.row)]
        home, away = str(t.home), str(t.away)
        game = dict(sport="Ice Hockey", competition="NHL" + (" playoffs" if str(t.stage) == "PLAYOFF" else ""),
                    home=home, away=away, scheduled_start=f"{r.tdate}T12:00:00+00:00", neutral=False, lines=[])
        cons = [dict(label="L2", family="HANDICAP", side="HOME", line="-0.5", endpoint="FULL_GAME_INCL_OT_SO"),
                dict(label="L2", family="HANDICAP", side="AWAY", line="0.5", endpoint="FULL_GAME_INCL_OT_SO"),
                dict(label="L3", family="TOTAL", side="OVER", line=f"{r.tc:g}", endpoint="FULL_GAME_INCL_OT_SO"),
                dict(label="L3", family="TOTAL", side="UNDER", line=f"{r.tc:g}", endpoint="FULL_GAME_INCL_OT_SO")]
        price = [f"{home} ML @ {_dec(r.q_ml_c, mg['ml_c']):.4f}", f"{away} ML @ {_dec(1 - r.q_ml_c, mg['ml_c']):.4f}",
                 f"Over {r.tc:g} @ {_dec(r.q_tot_c, mg['tot_c']):.4f}", f"Under {r.tc:g} @ {_dec(1 - r.q_tot_c, mg['tot_c']):.4f}"]
        if np.isfinite(r.pl_h) and abs(r.pl_h) == 1.5:
            cons += [dict(label="L1", family="HANDICAP", side="HOME", line=f"{r.pl_h:+g}", endpoint="FULL_GAME_INCL_OT_SO"),
                     dict(label="L1", family="HANDICAP", side="AWAY", line=f"{-r.pl_h:+g}", endpoint="FULL_GAME_INCL_OT_SO")]
            price += [f"{home} {r.pl_h:+g} @ {_dec(r.q_pl_c, mg['pl_c']):.4f}", f"{away} {-r.pl_h:+g} @ {_dec(1 - r.q_pl_c, mg['pl_c']):.4f}"]
        fair = 1 / (0.5 * (1 + mg["tot_o"]))
        opening = [f"{home} ML @ {_dec(r.q_ml_o, mg['ml_o']):.4f}", f"{away} ML @ {_dec(1 - r.q_ml_o, mg['ml_o']):.4f}",
                   f"Over {r.to:g} @ {fair:.4f}", f"Under {r.to:g} @ {fair:.4f}"]
        rh, ra = rest[int(r.row)]  # the gaps the v4 walk-forward itself used (its schedule includes preseason games)
        rest_line = [f"{home} {int(rh) - 1}; {away} {int(ra) - 1}"]
        out.append((r, game, cons, dict(price=["; ".join(price)], opening=["; ".join(opening)], rest=rest_line)))
    return out


VARIANTS = (("no info (state fresh)", (), False), ("no info, state stale (rest unknown)", (), True),
            ("+Rest, state stale", ("rest",), True), ("+Price", ("price",), False), ("+Opening", ("opening",), False),
            ("+Price +Opening +Rest, state stale", ("price", "opening", "rest"), True))


def cmd_e2e_report():
    g = pd.read_pickle(os.path.join(PRIV, "market", "games.pkl"))
    g = g[(g.source == "HF") & np.isfinite(g.q_ml_c) & np.isfinite(g.q_tot_c) & np.isfinite(g.tc)]
    _e2e_report(pd.read_csv(os.path.join(BP, "e2e_predictions.csv.gz")), g)


def cmd_e2e():
    sys.path.insert(0, HERE)
    import predict_best as PB
    t0 = time.time()
    P = json.load(open(os.path.join(SPORT, "market", "params_market.json")))
    mg = P["margins"]
    g = pd.read_pickle(os.path.join(PRIV, "market", "games.pkl"))
    g = g[(g.source == "HF") & np.isfinite(g.q_ml_c) & np.isfinite(g.q_tot_c) & np.isfinite(g.tc)].sort_values("tdate")
    B = pickle.load(open(os.path.join(PRIV, "edge", "tables", "base_inputs.pkl"), "rb"))
    nhl = B["nhl"]
    import model as M
    import validate as V
    d = V.load()
    f = M.rate(d, json.load(open(os.path.join(PRIV, "rater_params.json"))))
    gi = nhl.gi.to_numpy()
    rest = {k: (f["rest_h"][gi[k]], f["rest_a"][gi[k]]) for k in range(len(nhl))}
    reqs = _requests(g, nhl, mg, rest)
    recs = []
    for n, (r, game, cons, info) in enumerate(reqs):
        for vname, keys, stale in VARIANTS:
            gm = dict(game, info={k: info[k] for k in keys})
            rows = PB.predict(gm, cons, as_of=r.tdate, _force_stale=stale)
            for x in rows:
                recs.append(dict(row=int(r.row), tdate=r.tdate, variant=vname, label=x["label"], side=x["side"],
                                 line=x["line"], p=x["p"], p_push=x.get("p_push", 0.0), p_model=x["p_model"],
                                 market_p=x["market_p"], bet=x["bet"], quality=x["quality"]))
        if n % 100 == 0:
            print("e2e", n, len(reqs), round(time.time() - t0), "s", flush=True)
    E = pd.DataFrame(recs)
    E.to_csv(os.path.join(BP, "e2e_predictions.csv.gz"), index=False)
    _e2e_report(E, g)


def _e2e_report(E, g):
    rng = np.random.default_rng(SEED + 1)
    dup = int(g.row.duplicated().sum())
    if dup:
        print("duplicate source rows for the same game, kept once:", dup, flush=True)
    g = g.drop_duplicates("row").set_index("row")
    E = E.drop_duplicates(["row", "variant", "label", "side"])
    rows = []
    for lab, side, y_col, comp_cols in (("L2", "HOME", "y_ml", dict(v4="m_ml", MKT_close="q_ml_c", MKT_open="q_ml_o")),
                                        ("L1", "HOME", "y_pl", dict(v4="m_pl", MKT_close="q_pl_c")),
                                        ("L3", "OVER", "y_tot", dict(v4="m_tot", MKT_close="q_tot_c"))):
        e = E[(E.label == lab) & (E.side == side)]
        piv = e.assign(pc=e.p / (1 - e.p_push)).pivot_table(index="row", columns="variant", values="pc")
        pm = e[e.variant == VARIANTS[0][0]].set_index("row")
        pm = (pm.p_model / (1 - pm.p_push)).reindex(piv.index)
        yy = g.loc[piv.index, y_col].to_numpy(float)
        ok = np.isfinite(yy)
        piv, yy, pm = piv[ok], yy[ok], pm[ok]
        comps = {k: g.loc[piv.index, c].to_numpy(float) for k, c in comp_cols.items()}
        rep = float(np.nanmax(np.abs(pm.to_numpy() - comps["v4"])))
        mk = {"L2": "moneyline", "L1": "puck line +-1.5", "L3": "total (push games out)"}[lab]
        for vname, _, _ in VARIANTS:
            lb = ll(piv[vname].to_numpy(), yy)
            for cname, cp in comps.items():
                rows.append(row(rng, f"predict_best [{vname}] vs component {cname}", f"NHL test 2025-10..2026-12, {mk}",
                                len(yy), f"predict_best {vname}", cname, lb, ll(cp, yy),
                                (piv[vname].to_numpy() - yy) ** 2, (cp - yy) ** 2,
                                note=f"p_model vs stored v4: max diff {rep:.1e}"))
            rows.append(row(rng, f"predict_best [{vname}] vs [no info (state fresh)]", f"NHL test 2025-10..2026-12, {mk}",
                            len(yy), f"predict_best {vname}", "predict_best no info", lb,
                            ll(piv[VARIANTS[0][0]].to_numpy(), yy)))
    w = E[E.bet.str.startswith("WATCH")]
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "best_e2e_ablation.csv"), index=False)
    # WATCH firings in the end-to-end run (the frozen opener rule; prices assumed as in the market test)
    wt = []
    for vname in sorted(set(w.variant)):
        x = w[w.variant == vname]
        y = []
        for t in x.itertuples():
            gg = g.loc[t.row]
            tot = gg.hg + gg.ag
            L = float(t.line)
            if tot == L:
                continue
            y.append(float((tot > L) == (t.side == "OVER")))
        wt.append(dict(variant=vname, watch_rows=len(x), decided=len(y), hit_rate=float(np.mean(y)) if y else None))
    pd.DataFrame(wt).to_csv(os.path.join(RES, "best_e2e_watch.csv"), index=False)
    with pd.option_context("display.width", 250, "display.max_colwidth", 80):
        print(out[["check", "period", "games", "ll_diff", "ll_diff_lo", "ll_diff_hi", "better", "worse"]].to_string())
        print(pd.DataFrame(wt).to_string())
    _sim("e2e", DRAWS["n"])


# ------------------------------------------------------------------ 5. reproduction on other competitions
def cmd_repro(n=400):
    sys.path.insert(0, HERE)
    import predict_best as PB
    import validate as V
    d = V.load()
    fp = pd.read_csv(os.path.join(PRIV, "fold_predictions.csv.gz"), usecols=["b_m-0.5", "b_t5.5", "b_m1.5"])
    rng = np.random.default_rng(SEED + 2)
    cand = np.where((d.comp != "NHL").to_numpy() & (d.year >= 2020).to_numpy() & np.isfinite(fp["b_m-0.5"]).to_numpy())[0]
    pick = np.sort(rng.choice(cand, size=n, replace=False))
    recs = []
    for i in pick:
        t = d.iloc[i]
        comp = str(t.comp) + (" playoffs" if t.stage == "PLAYOFF" else "")
        game = dict(sport="Ice Hockey", competition=comp, home=t.home, away=t.away,
                    scheduled_start=f"{t.date}T12:00:00+00:00", neutral=False, lines=[], info={})
        cons = [dict(label="L2", family="HANDICAP", side="HOME", line="-0.5", endpoint="FULL_GAME_INCL_OT_SO"),
                dict(label="L1", family="HANDICAP", side="HOME", line="-1.5", endpoint="FULL_GAME_INCL_OT_SO"),
                dict(label="L3", family="TOTAL", side="OVER", line="5.5", endpoint="FULL_GAME_INCL_OT_SO")]
        r = PB.predict(game, cons, as_of=str(t.date))
        recs.append(dict(i=int(i), comp=t.comp, date=t.date, home=t.home, away=t.away, basis=r[0]["basis"], p_win=r[0]["p"], v4_win=fp["b_m-0.5"].iloc[i],
                         p_m15=r[1]["p"], v4_m15=fp["b_m1.5"].iloc[i], p_o55=r[2]["p"], v4_o55=fp["b_t5.5"].iloc[i],
                         bet=r[0]["bet"], quality=r[0]["quality"]))
    R = pd.DataFrame(recs)
    R.to_csv(os.path.join(BP, "repro_rows.csv"), index=False)
    for a, b in (("p_win", "v4_win"), ("p_m15", "v4_m15"), ("p_o55", "v4_o55")):
        R[f"diff_{a}"] = (R[a] - R[b]).abs()
    summ = R.groupby("comp").agg(games=("i", "size"), max_diff_win=("diff_p_win", "max"),
                                 max_diff_m15=("diff_p_m15", "max"), max_diff_o55=("diff_p_o55", "max")).reset_index()
    summ.loc[len(summ)] = ["ALL", len(R), R.diff_p_win.max(), R.diff_p_m15.max(), R.diff_p_o55.max()]
    summ.to_csv(os.path.join(RES, "best_repro.csv"), index=False)
    print(summ.to_string())
    print("bets:", R.bet.value_counts().to_dict(), "quality:", R.quality.value_counts().to_dict())


def _sim(stage, n):
    p = os.path.join(RES, "best_simulation.json")
    s = json.load(open(p)) if os.path.exists(p) else {}
    s[stage] = dict(game_bootstrap_draws=int(n), replicates_per_interval=NB, at=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()))
    s["total_draws"] = int(sum(v["game_bootstrap_draws"] for k, v in s.items() if isinstance(v, dict)))
    json.dump(s, open(p, "w"), indent=1)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "components"
    {"components": cmd_components, "e2e": cmd_e2e, "e2e_report": cmd_e2e_report, "repro": cmd_repro}[cmd]()
