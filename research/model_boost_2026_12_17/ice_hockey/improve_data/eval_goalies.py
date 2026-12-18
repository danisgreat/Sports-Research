#!/usr/bin/env python3
"""Value of ANNOUNCED (NHL.com projected, timestamped) starting goalies on top of v4, against the schedule-predicted
starter and the actual starter (improve round, DATA agent, 18 Dec 2026).

Frozen pieces reused read-only from ../edge/: base_inputs.pkl (v4 rates per NHL game, walk-forward), dists(), the
goalie-quality hyper-parameters chosen on 2016-2022 (half-life 365 d, prior 1,500 attempts) and the per-year
coefficients of 'goalie_act' and 'goalie_pred' (fitted each 1 January on NHL 2013..year-1 with ACTUAL / predicted
starters; results/edge_coefficients.csv). Nothing is refitted here: the announced starter is plugged into the
goalie_act coefficients of its year (a starter named before puck drop stands in for the actual one).

Games: NHL games 2023-10-10..2026-12-15 with an NHL.com projected-lineups article last modified before puck drop
(pre_game_ok = 1) for which both actual starters are known. Metric: mean log loss over home margin > -1.5, -0.5, 0.5,
1.5 and total > 4.5, 5.5, 6.5 (edge metric). 95% game-bootstrap intervals (20,000 resamples) of the difference.
Outputs: results/goalie_eval.csv, results/goalie_coverage.csv; private tables/goalie_features_ann.csv.
"""
import json, os, pickle, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(SPORT, "edge"))
sys.path.insert(0, SPORT)
import features as FT  # noqa: E402
import edge as E  # noqa: E402

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey")
TAB = os.path.join(PRIV, "improve_data", "tables")
SEED, NB = 20261218, 20000


def main():
    B = pickle.load(open(os.path.join(PRIV, "edge", "tables", "base_inputs.pkl"), "rb"))
    nhl = B["nhl"]
    gg = pd.read_csv(os.path.join(PRIV, "edge", "tables", "goalie_games.csv"))
    pv = pd.read_csv(os.path.join(TAB, "nhl_previews.csv"))
    ann = FT.announced_goalies(pv)
    hyp = json.load(open(os.path.join(PRIV, "edge", "tables", "frozen_hyper.json")))
    G = FT.goalie_quality_features(nhl, gg, ann, hyp["half_life"], hyp["prior"])
    pd.concat([nhl[["date", "ts", "home", "away"]], G], axis=1).to_csv(os.path.join(TAB, "goalie_features_ann.csv"),
                                                                        index=False)
    # reproduction check against the edge round's own features (actual and predicted starter quality)
    ef = E.load_feat(hyp["half_life"], hyp["prior"])
    rep = {c: float(np.nanmax(np.abs(G[c].to_numpy() - ef[c].to_numpy()))) for c in
           ("q_act_h", "q_act_a", "q_pred_h", "q_pred_a", "q_norm_h", "q_norm_a")}
    co = pd.read_csv(os.path.join(SPORT, "edge", "results", "edge_coefficients.csv"))
    cof = {(r.model, int(r.year)): np.array(json.loads(r.coefs)) for r in co.itertuples()}
    yr = nhl.year.to_numpy()

    def adj(kind):
        dh, da = np.zeros(len(nhl)), np.zeros(len(nhl))
        for y in sorted(set(yr)):
            s = yr == y
            if kind == "v4" or (("goalie_act" if kind in ("act", "ann") else "goalie_pred"), y) not in cof:
                continue
            if kind == "pred":
                c = cof[("goalie_pred", y)]
                Xh = np.column_stack([G.q_pred_a - G.q_norm_a, G.new_pred_a])
                Xa = np.column_stack([G.q_pred_h - G.q_norm_h, G.new_pred_h])
            else:
                c = cof[("goalie_act", y)]
                k = "act" if kind == "act" else "ann"
                Xh = np.column_stack([G[f"q_{k}_a"] - G.q_norm_a, G[f"new_{k}_a"], G[f"yday_{k}_a"]])
                Xa = np.column_stack([G[f"q_{k}_h"] - G.q_norm_h, G[f"new_{k}_h"], G[f"yday_{k}_h"]])
            Xh, Xa = np.nan_to_num(Xh.astype(float)), np.nan_to_num(Xa.astype(float))
            dh[s], da[s] = Xh[s] @ c, Xa[s] @ c
        return dh, da

    # key the announced table on the NHL rows
    key = nhl.date + "|" + nhl.home + "|" + nhl.away
    ak = ann.assign(key=ann.date + "|" + ann.home + "|" + ann.away).set_index("key")
    pre_ok = key.map(ak.pre_game_ok).fillna(0).to_numpy() == 1
    have = (G.have_h.to_numpy() == 1) & (G.have_a.to_numpy() == 1)
    both_ann = (G.ann_ok_h.to_numpy() == 1) & (G.ann_ok_a.to_numpy() == 1)
    test = (nhl.date.to_numpy() >= "2023-10-01") & (nhl.date.to_numpy() <= "2026-12-15") & (nhl.comp == "NHL").to_numpy()
    sel = test & pre_ok & have & both_ann
    ll = {}
    for kind in ("v4", "pred", "ann", "act"):
        dh, da = adj(kind)
        pm, pt, _ = E.dists(nhl.l1.to_numpy()[sel], nhl.l2.to_numpy()[sel], B["theta"][sel], B["beta"][sel],
                            nhl.mu.to_numpy()[sel], B["ntheta"], dh[sel], da[sel])
        sub = nhl[sel]
        mg, tt = (sub.hg - sub.ag).to_numpy(), (sub.hg + sub.ag).to_numpy()
        L = []
        for k in (-1.5, -0.5, 0.5, 1.5):
            p = np.clip(E.M.p_margin_gt(pm, np.full(len(pm), k)), 1e-9, 1 - 1e-9)
            y = (mg > k).astype(float)
            L.append(-(y * np.log(p) + (1 - y) * np.log(1 - p)))
        for k in (4.5, 5.5, 6.5):
            p = np.clip(E.M.p_total_gt(pt, np.full(len(pt), k)), 1e-9, 1 - 1e-9)
            y = (tt > k).astype(float)
            L.append(-(y * np.log(p) + (1 - y) * np.log(1 - p)))
        ll[kind] = np.mean(L, axis=0)
        ll[kind + "_win"] = L[1]
    rng = np.random.default_rng(SEED)
    rows = []
    gs = G[sel]
    differs = ((np.abs(gs.q_ann_h - gs.q_pred_h) > 1e-12) | (np.abs(gs.q_ann_a - gs.q_pred_a) > 1e-12)).to_numpy()
    for subset, m in (("all evaluated games", np.ones(int(sel.sum()), bool)),
                      ("announced starter differs from schedule-predicted (either side)", differs)):
      n = int(m.sum())
      for a, b in (("ann", "v4"), ("pred", "v4"), ("act", "v4"), ("ann", "pred"), ("act", "ann")):
        for metric in ("", "_win"):
            d = (ll[a + metric] - ll[b + metric])[m]
            bs = np.concatenate([d[rng.integers(0, n, (500, n))].mean(axis=1) for _ in range(NB // 500)])
            rows.append(dict(subset=subset, candidate="v4+goalie_" + a if a != "v4" else "v4",
                             reference="v4+goalie_" + b if b != "v4" else "v4",
                             metric="mean ll, 7 events" if not metric else "ll, home win (margin > -0.5)",
                             games=n, ll_candidate=round(float(ll[a + metric][m].mean()), 6),
                             ll_reference=round(float(ll[b + metric][m].mean()), 6), diff=round(float(d.mean()), 6),
                             lo95=round(float(np.quantile(bs, 0.025)), 6), hi95=round(float(np.quantile(bs, 0.975)), 6)))
    r = pd.DataFrame(rows)
    r.to_csv(os.path.join(HERE, "results", "goalie_eval.csv"), index=False)
    # coverage and accuracy of the announcement
    t = test & have
    s_ann = np.r_[G.ann_is_act_h.to_numpy()[sel], G.ann_is_act_a.to_numpy()[sel]]
    s_pred = np.r_[G.pred_ok_h.to_numpy()[sel], G.pred_ok_a.to_numpy()[sel]]
    hb = key.map(ak.hours_before_mod).to_numpy()[sel]
    conf = np.r_[key.map(ak.h_status_confirmed).to_numpy()[sel], key.map(ak.a_status_confirmed).to_numpy()[sel]]
    cov = dict(nhl_games_2023_10_to_2026_12_15=int(t.sum()), games_with_preview=int((t & key.isin(ak.index).to_numpy()).sum()),
               games_preview_modified_before_puck_drop=int((t & pre_ok).sum()), games_evaluated=int(sel.sum()),
               announced_equals_actual=round(float(np.nanmean(s_ann)), 4),
               schedule_predicted_equals_actual=round(float(np.nanmean(s_pred)), 4),
               announced_equals_actual_when_status_confirms=round(float(np.nanmean(s_ann[conf == 1])), 4),
               share_status_confirms=round(float(np.nanmean(conf)), 4),
               median_hours_before_puck_drop=round(float(np.nanmedian(hb)), 2),
               p10_hours_before_puck_drop=round(float(np.nanquantile(hb, 0.1)), 2),
               reproduction_max_abs_diff_vs_edge=json.dumps(rep))
    pd.DataFrame([cov]).T.rename(columns={0: "value"}).to_csv(os.path.join(HERE, "results", "goalie_coverage.csv"))
    print(r.to_string())
    print(pd.Series(cov).to_string())


if __name__ == "__main__":
    main()
