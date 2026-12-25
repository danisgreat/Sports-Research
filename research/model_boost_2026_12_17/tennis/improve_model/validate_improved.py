"""Out-of-time validation of the tennis improved model (predict_improved.py) against the best model (18 December 2026).

Run order (private outputs in ~/sports_private_data/model_boost_2026_12_17/tennis/improve_model/; at most 2 processes,
OMP_NUM_THREADS=1):
  python3 -I improve.py build            # frame (base_qf fold predictions + v2 features + stage-1 features + ranks)
  python3 -I improve.py dev              # development 2018-2022, variants in improve.VARIANTS (first pass)
  python3 -I improve.py dev2             # development 2018-2022, variants added later (improve.VARIANTS_R2; counted)
  python3 -I improve.py datafeat         # the DATA agent's per-match facts (../improve_data/features.py) per frame row
  python3 -I improve.py dev3             # development 2018-2022, variant using them (improve.VARIANTS_R3; counted)
  python3 -I improve.py freeze           # the rule in improve.choose() -> results/improve_frozen.json
  python3 -I improve.py test             # 2023-01-01..2026-12-15, touched once -> results/improve_test.csv
  python3 -I improve.py live             # live layer fit -> params_improved.json (+ ranks_2026.csv.gz, recent_log.csv.gz)
  python3 -I validate_improved.py consistency   # predict_improved's per-request layer == the validated pipeline
  python3 -I validate_improved.py compare       # results/improve_compare.csv + verdict (acceptance rule)
  python3 -I validate_improved.py booklines     # owner's logged lines Jul-Dec 2026 (final exam, assumed 1.91)

The comparison is on exactly the entries validate_best scores: walk-forward test matches 2023-01-01..2026-12-15, every
P(margin > k) / P(total > k) threshold whose committed base p is in (0.1, 0.9), the same base_qf fold predictions; the
best model's p is base_qf + the frozen v2 layer (edge.apply_frozen, fixed tier labels), reproduced here and checked
against results/best_ablation.csv. Intervals are match-level bootstraps of the paired difference.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
for _p in (str(HERE), str(TENNIS), str(TENNIS / "edge"), str(TENNIS / "best")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import improve as I  # noqa: E402

RES = HERE / "results"


def consistency(n=400, seed=5):
    """The per-request layer (predict_improved.v3, one threshold at a time, plain Python) against the vectorised
    pipeline (improve.predict_variant) on random test entries, with the same fitted coefficients (each test year's
    walk-forward fit). The base distribution is predict_best's own code (its consistency was checked in ../best)."""
    import predict_improved as PI
    js = json.loads((RES / "improve_frozen.json").read_text())
    fr = I.load_frame()
    out = {}
    for market in ("m", "t"):
        fits = json.loads((I.PRIV / f"test_fits_{market}.json").read_text())
        te_mask = (fr.year.to_numpy() >= 2023) & (fr.day_ord.to_numpy() <= I.TEST_END)
        te = fr[te_mask].reset_index(drop=True)
        mi, kj, p, y, k = I.stack(te, market, src="b", band_src="o")
        rng = np.random.default_rng(seed)
        pick = rng.choice(len(mi), n, replace=False)
        vname = js["pick"][market]
        diffs = []
        unc = I.uncertainty(te)
        sc = I.sched_cols(te, market)
        s1c = I.s1_cols(te, market)
        rk = I.rank_cols(te, market)
        dc = I.data_cols(te, market) if "df_a_ret_prev" in te else {}
        for j in pick:
            yv = str(int(te.year.iloc[mi[j]]))
            f = fits[yv]
            npar = len(f["names"])
            prm = dict(PI.params())
            prm[f"flags_{market}"] = I.VARIANTS[vname]
            prm[f"names_{market}"] = f["names"]
            prm[f"beta_{market}"] = f["beta"][:npar]
            prm[f"cat_{market}"] = f["beta"][npar:]
            r = te.iloc[mi[j]]
            ctx = {"lg": int(r.lg), "w": int(r.tour == "W"), "bo": int(r.best_of), "mu_m": float(r.b_mu_m),
                   "mu_t": float(r.b_mu_t), "unc": {kk: float(v[mi[j]]) for kk, v in unc.items()},
                   f"sched_{market}": {kk: float(v[mi[j]]) for kk, v in sc.items()},
                   f"s1_{market}": {kk: float(v[mi[j]]) for kk, v in s1c.items()},
                   f"rank_{market}": {kk: float(v[mi[j]]) for kk, v in rk.items()},
                   f"data_{market}": {kk: float(v[mi[j]]) for kk, v in dc.items()}}
            q1 = PI.v3(float(p[j]), market, float(k[j]), ctx, prm=prm)
            fit = {"names": f["names"], "beta": np.array(f["beta"]), "ncat": f["ncat"]}
            q0 = I.predict_variant(te, market, vname, fit, mi[j:j + 1], kj[j:j + 1], p[j:j + 1], k[j:j + 1])[0]
            diffs.append(abs(q1 - q0))
        out[market] = {"entries": n, "max_abs_diff": float(np.max(diffs)), "mean_abs_diff": float(np.mean(diffs))}
        print(market, out[market], flush=True)
    (RES / "improve_consistency.json").write_text(json.dumps(out, indent=1))


def compare():
    """results/improve_compare.csv: best vs improved on the same entries, both families, with the acceptance rule."""
    t = pd.read_csv(RES / "improve_test.csv")
    js = json.loads((RES / "improve_frozen.json").read_text())
    fam = {"m": "HANDICAP (games margin)", "t": "TOTAL (games)"}
    rows = []
    for _, r in t[t.model == "v3"].iterrows():
        b = t[(t.market == r.market) & (t.slice == r.slice) & (t.model == "best")].iloc[0]
        rows.append({"family": fam[r.market], "slice": r.slice, "entries": int(r.entries), "matches": int(r.matches),
                     "logloss_best": b.logloss, "logloss_improved": r.logloss, "d_logloss": r.d_ll_vs_best,
                     "d_logloss_lo": r.d_ll_vs_best_lo, "d_logloss_hi": r.d_ll_vs_best_hi,
                     "brier_best": b.brier, "brier_improved": r.brier, "d_brier": r.d_brier_vs_best,
                     "d_brier_lo": r.d_brier_vs_best_lo, "d_brier_hi": r.d_brier_vs_best_hi,
                     "variant": js["pick"][r.market]})
    df = pd.DataFrame(rows)
    allr = df[df.slice == "all"]
    better = (allr.d_logloss_hi < 0) | (allr.d_brier_hi < 0)
    worse = (allr.d_logloss_lo > 0) | (allr.d_brier_lo > 0)
    verdict = ("SWITCH: better in at least one family (interval below 0) and not worse in any"
               if better.any() and not worse.any() else "KEEP BEST: acceptance rule not met")
    df["verdict"] = verdict
    df.to_csv(RES / "improve_compare.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(df.round(5).to_string())
    print(verdict)
    # reproduction of validate_best's numbers for the best model
    ab = pd.read_csv(TENNIS / "best/results/best_ablation.csv")
    ref = ab[(ab.model == "best (base_qf + frozen edge)") & (ab.slice == "all")].set_index("market").logloss
    for m, f in fam.items():
        mine = float(allr[allr.family == f].logloss_best.iloc[0])
        print("best reproduced", m, round(mine, 6), "validate_best", round(float(ref[m]), 6))
    return verdict


def _wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    ph = k / n
    d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return float(c - h), float(c + h)


def booklines():
    """Final exam (never used to fit or choose anything): the owner's logged tennis lines, July-December 2026.
    Same evaluation days and the same frozen v2 features as ../edge (query rows: only matches on earlier days enter);
    stage-1 features of the query rows recomputed by the online ratings with results known before the evaluation day;
    base = the 2026 fold of base_qf (fitted on data known by 1 Jan 2026); best = base + frozen v2; improved = base +
    v3 fitted on 2016-2025 (the 2026 walk-forward fit of the test step). Prices are not recorded on the cards: returns
    use an ASSUMED 1.91."""
    import edge as E
    import model as M
    import predict_best as PB
    import validate as V
    from datetime import date
    js = json.loads((RES / "improve_frozen.json").read_text())
    rows = pd.read_csv(TENNIS / "results/booklines_rows.csv")
    rows = rows[rows.variant == "full_ixcal"].reset_index(drop=True)
    cards = pd.read_csv(TENNIS / "results/booklines_cards.csv")
    q = cards.dropna(subset=["key_home", "key_away"]).reset_index(drop=True)
    t = V.load_table()
    n0 = len(t)
    ps = pd.DataFrame({
        "tour": q.tour, "pa": q.key_home.str.split("|").str[1], "pb": q.key_away.str.split("|").str[1],
        "day_ord": pd.to_datetime(q.eval_day).map(pd.Timestamp.toordinal).astype(int), "known_ord": 10 ** 7,
        "ga": 0, "gb": 0, "n_tb": 0, "nsets": 0, "a_won": 0, "complete": False, "winner_conflict": False,
        "surface": q.surface.fillna(""), "level": q.level, "row_id": -1 - np.arange(len(q))})
    for c in ["a_1stWon", "a_2ndWon", "b_1stWon", "b_2ndWon", "a_svpt", "b_svpt"]:
        ps[c] = np.nan
    cols = list(ps.columns)
    ta = pd.concat([t[cols], ps], ignore_index=True)
    first = np.r_[np.ones(n0, int), np.zeros(len(ps), int)]  # query rows before every real match of their day
    order = np.lexsort((ta.row_id.to_numpy(), first, ta.day_ord.to_numpy()))
    ta = ta.iloc[order].reset_index(drop=True)
    X, _ = M.run_online(ta, V.TUNED)
    qi = np.flatnonzero(ta.row_id.to_numpy() < 0)
    S1 = {int(-1 - ta.row_id.iloc[i]): dict(zip(M.FEATURES, X[i])) for i in qi}
    del X, ta
    Fq = pd.read_parquet(I.ORIG / "edge/booklines_query_features.parquet").set_index("card_id")
    # ranks: latest table row of each player with a tournament start on or before the evaluation day, <= 60 days old
    tr = pd.read_parquet(I.ORIG / "table.parquet", columns=["tour", "pa", "pb", "tdate", "a_rank", "b_rank"])
    tr = tr[tr.tdate >= "2026-01-01"]
    rk = pd.concat([pd.DataFrame({"key": tr.tour + "|" + tr.pa, "tdate": tr.tdate, "rank": tr.a_rank}),
                    pd.DataFrame({"key": tr.tour + "|" + tr.pb, "tdate": tr.tdate, "rank": tr.b_rank})])
    rk["d"] = pd.to_datetime(rk.tdate).map(pd.Timestamp.toordinal)
    rk["rank"] = rk["rank"].fillna(-1)
    rk = rk.sort_values(["key", "d"])
    fp = pd.read_csv(I.PRIV.parent / "best/fold_params_full_ix.csv")
    names = [c for c in json.loads((TENNIS / "best/params_best.json").read_text())["names"]]
    theta = fp[(fp.variant == "full_ix") & (fp.year == 2026)][names].to_numpy(float)[0]
    s3 = [r for r in json.loads((I.PRIV.parent / "best/stage3_params_full_ixcal.json").read_text()) if r["year"] == 2026][0]
    s3json = {k[2:]: v for k, v in s3.items() if k.startswith("bo")}
    pv = json.loads((TENNIS / "edge/params_v2.json").read_text())
    fits = {m: json.loads((I.PRIV / f"test_fits_{m}.json").read_text())["2026"] for m in ("m", "t")}
    sys.path.insert(0, str(TENNIS / "improve_data"))
    import features as FT
    tdat = FT.load_table(improved=True)
    import predict_improved as PI
    prm = dict(PI.params()) if (HERE / "params_improved.json").exists() else {"tgrid": {str(k): v for k, v in I.TGRID.items()}}
    for m in ("m", "t"):
        npar = len(fits[m]["names"])
        prm[f"flags_{m}"] = I.VARIANTS[js["pick"][m]]
        prm[f"names_{m}"], prm[f"beta_{m}"], prm[f"cat_{m}"] = (fits[m]["names"], fits[m]["beta"][:npar],
                                                                 fits[m]["beta"][npar:])
    out = []
    for ci, c in q.iterrows():
        s1 = S1[ci]
        lg = M.LEVEL_GROUP.get(c.level, 1)
        info = {"tour": c.tour, "level": c.level, "surface": c.surface if isinstance(c.surface, str) else "",
                "best_of": int(c.best_of), "tb_at": 6}
        joint, a_wins, _ = PB.joint_from_features(s1, info, theta=theta, s3json=s3json)
        jn = joint / joint.sum()
        g = np.arange(joint.shape[0])
        mg, tt = g[:, None] - g[None, :], g[:, None] + g[None, :]
        f = Fq.loc[c.card_id] if c.card_id in Fq.index else None
        fa = {k: float(f[f"a_{k}"]) for k in I.SCHED} if f is not None else None
        fb = {k: float(f[f"b_{k}"]) for k in I.SCHED} if f is not None else None
        day = date.fromisoformat(c.eval_day).toordinal()
        rvals = []
        for k in (c.key_home, c.key_away):
            h = rk[(rk.key == k) & (rk.d <= day)]
            rvals.append(int(h["rank"].iloc[-1]) if len(h) and day - h.d.iloc[-1] <= 60 else None)
        ctx = {"lg": lg, "w": int(c.tour == "W"), "bo": int(c.best_of), "mu_m": float((jn * mg).sum()),
               "mu_t": float((jn * tt).sum()),
               "unc": PI.uncertainty(s1, bool(info["surface"]), True, {"neutral": {}}),
               "sched_m": PI.sched(fa, fb, "m", {"scale": I.SCALE, "clip": I.CLIP}) if fa else {},
               "sched_t": PI.sched(fa, fb, "t", {"scale": I.SCALE, "clip": I.CLIP}) if fa else {},
               "s1_m": PI.s1_terms(s1, "m", True, prm), "s1_t": PI.s1_terms(s1, "t", True, prm)}
        dd = {}
        for side_, k in (("a", c.key_home), ("b", c.key_away)):
            dd[side_] = FT.player_recent(tdat, k, day, info["surface"], float("nan"))
            dd[side_]["ret_recent"] = np.exp(-dd[side_]["ret_days"] / 30.0)
        ctx["data_m"] = {f"nd_{x}": (dd["a"][x] - dd["b"][x]) / I.DATA_SC.get(x, 1.0) for x in I.DATA_NEW}
        ctx["data_t"] = {f"ns_{x}": (dd["a"][x] + dd["b"][x]) / I.DATA_SC.get(x, 1.0) for x in I.DATA_NEW}
        ctx["data_t"].update(n_indoor=0.0, n_outdoor_known=0.0, n_carpet=float(info["surface"] == "Carpet"))
        for m in ("m", "t"):
            zero = {"m": {"r_lgap": 0.0, "r_miss": 0.0}, "t": {"r_absgap": 0.0, "r_nmiss": 0.0, "r_sum": 0.0}}[m]
            if None in rvals:
                ctx[f"rank_{m}"] = zero
            else:
                ma, mb = rvals[0] <= 0, rvals[1] <= 0
                la = 0.0 if ma else np.log(rvals[0]) - 5.0
                lb = 0.0 if mb else np.log(rvals[1]) - 5.0
                ctx[f"rank_{m}"] = ({"r_lgap": (lb - la) / 2 if not (ma or mb) else 0.0, "r_miss": float(ma) - float(mb)}
                                    if m == "m" else {"r_absgap": abs(la - lb) / 2 if not (ma or mb) else 0.0,
                                                      "r_nmiss": float(ma) + float(mb), "r_sum": (la + lb) / 4})
        for r in rows[rows.card_id == c.card_id].itertuples(index=False):
            if r.family not in ("HANDICAP", "TOTAL") or fa is None:
                continue
            L = float(r.line)
            if r.family == "HANDICAP":
                mm = mg if r.side == "HOME" else -mg
                p, push = float(joint[mm + L > 0].sum()), float(joint[mm + L == 0].sum())
            else:
                p = float(joint[tt > L].sum() if r.side == "OVER" else joint[tt < L].sum())
                push = float(joint[tt == L].sum())
            pdec = p / (1 - push)
            if not 0.03 < pdec < 0.97:
                pb_, pi_ = pdec, pdec
            elif r.family == "HANDICAP":
                a, b = (fa, fb) if r.side == "HOME" else (fb, fa)
                pb_ = float(P2corr(pdec, "m", a, b, lg, pv))
                pi_ = PI.v3(pdec, "m", -L, ctx, prm=prm) if r.side == "HOME" else 1 - PI.v3(1 - pdec, "m", L, ctx, prm=prm)
            else:
                po = pdec if r.side == "OVER" else 1 - pdec
                qo = float(P2corr(po, "t", fa, fb, lg, pv))
                pb_ = qo if r.side == "OVER" else 1 - qo
                qi_ = PI.v3(po, "t", L, ctx, prm=prm)
                pi_ = qi_ if r.side == "OVER" else 1 - qi_
            out.append({"card_id": r.card_id, "game_key": r.game_key, "family": r.family, "side": r.side,
                        "line": L, "synthetic_side": r.synthetic_side, "result": r.result, "p_base": pdec,
                        "p_best": pb_, "p_improved": pi_})
    o = pd.DataFrame(out)
    o.to_csv(I.PRIV / "booklines_improved_rows.csv", index=False)  # private per-row
    dec = o[o.result.isin(["WIN", "LOSS"])].copy()
    dec["y"] = (dec.result == "WIN").astype(float)
    rng = np.random.default_rng(17)
    summ, draws = [], 0
    for setname, d0 in (("logged sides", dec[dec.synthetic_side == 0]), ("all rows", dec)):
        for col in ("p_base", "p_best", "p_improved"):
            for rule, thr in (("side p>0.5", 0.5), ("EV>0 at assumed 1.91 (p>0.5236)", 1 / 1.91)):
                # each row is a possible bet on its side; the complement row (if present) is the other side
                pk = d0[d0[col] > thr]
                hit = pk.y.to_numpy()
                ret = np.where(hit == 1, 0.91, -1.0)
                g = pk.game_key.to_numpy()
                ug, gi = np.unique(g, return_inverse=True)
                lo, hi = _wilson(hit.sum(), len(hit))
                if len(ug):
                    rs = np.bincount(gi, weights=ret, minlength=len(ug))
                    cs = np.bincount(gi, minlength=len(ug))
                    B = 20000
                    sidx = rng.integers(0, len(ug), (B, len(ug)))
                    bt = rs[sidx].sum(1) / np.maximum(cs[sidx].sum(1), 1)
                    rlo, rhi = np.quantile(bt, [0.025, 0.975])
                    draws += B * len(ug)
                else:
                    rlo = rhi = float("nan")
                summ.append({"set": setname, "model": col[2:], "rule": rule, "bets": len(hit), "games": len(ug),
                             "hit": float(hit.mean()) if len(hit) else np.nan, "wilson_lo": lo, "wilson_hi": hi,
                             "return_at_1.91": float(ret.mean()) if len(ret) else np.nan, "return_lo": float(rlo),
                             "return_hi": float(rhi), "brier_all_rows": float(((d0[col] - d0.y) ** 2).mean()),
                             "rows": len(d0)})
    sm = pd.DataFrame(summ)
    sm.to_csv(RES / "improve_booklines.csv", index=False)
    print(sm.round(4).to_string())
    sim = RES / "simulation.json"
    prev = json.loads(sim.read_text()) if sim.exists() else {}
    prev["booklines_bootstrap_draws"] = int(draws)
    prev["draws"] = int(sum(v for kk, v in prev.items() if kk.endswith("_draws")))
    sim.write_text(json.dumps(prev, indent=1))


def P2corr(pdec, market, a, b, lg, pv):
    import predict_v2 as P2
    return P2.corrected(pdec, market, a, b, lg, pv)


if __name__ == "__main__":
    {"consistency": consistency, "compare": compare, "booklines": booklines}[sys.argv[1]]()
