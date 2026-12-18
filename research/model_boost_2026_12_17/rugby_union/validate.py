"""Walk-forward validation, calibration, Monte Carlo and the book-line test for the rugby union lane.

Run (repository root): OMP_NUM_THREADS=2 python3 research/model_boost_2026_12_17/rugby_union/validate.py
Writes results/*.csv and results/simulation.json here; fold predictions go to the private folder.
Every prediction for a game uses only games known before it (date + 1 day); learned stages refit each 1 January.
Book lines are used only here, after every model choice was made, and never enter a fit.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]))
import model as M  # noqa: E402
import baseline as B  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union"
RES = HERE / "results"
BOOK = Path("/tmp/claude-0/s/040641852826/scratchpad/book_lines/BOOK_LINES.csv")
TEST_YEARS = range(2016, 2027)
FIRST_DIST_YEAR = 2010


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (c - h, c + h)


def logloss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def predictions(d, P):
    """Out-of-time point predictions of the boosted model and of the current approach."""
    pm, pt, extra = M.predict_points(d, P)
    _, bpred, _ = B.run(d, years=range(2008, 2027))
    return pm, pt, bpred, extra


def dist_by_year(d, pm, pt, years, use_keys=True):
    """Distribution parameters for each test year fitted on earlier years' out-of-time predictions only."""
    y = d.date.str[:4].astype(int).to_numpy()
    comp = (d.lane + "/" + d.competition).to_numpy()
    m, t = d.margin.to_numpy(float), d.total.to_numpy(float)
    out = {}
    for yr in years:
        tr = (y >= FIRST_DIST_YEAR) & (d.day.to_numpy() + 1 <= date(yr, 1, 1).toordinal()) & np.isfinite(pm) & np.isfinite(pt)
        out[yr] = M.fit_dist(pm[tr], pt[tr], m[tr], t[tr], comp[tr], use_keys=use_keys)
    return out


def main():
    t0 = time.time()
    P = json.loads((HERE / "params/config.json").read_text())
    d = M.load_games()
    y = d.date.str[:4].astype(int).to_numpy()
    comp = (d.lane + "/" + d.competition).to_numpy()
    m, t = d.margin.to_numpy(float), d.total.to_numpy(float)
    pm, pt, bpred, extra = predictions(d, P)
    test = np.isin(y, list(TEST_YEARS)) & np.isfinite(pm)
    common = test & np.isfinite(bpred[:, 0]) & (d.lane.eq("15s").to_numpy())

    # ---------------- point metrics on the same games
    rows = []
    for name, a, b in (("boost", pm, pt), ("current_approach", bpred[:, 0], bpred[:, 1])):
        for yr in ["ALL", *TEST_YEARS]:
            k = common & ((y == yr) if yr != "ALL" else True)
            rows.append(dict(model=name, year=yr, games=int(k.sum()), margin_mae=np.abs(a - m)[k].mean(),
                             margin_rmse=np.sqrt(((a - m) ** 2)[k].mean()), total_mae=np.abs(b - t)[k].mean(),
                             total_rmse=np.sqrt(((b - t) ** 2)[k].mean())))
        for per, lo, hi in (("2016-2020 (selection period for the ridge features)", 2016, 2020),
                            ("2021-2026 (confirmation)", 2021, 2026)):
            k = common & (y >= lo) & (y <= hi)
            rows.append(dict(model=name, year=per, games=int(k.sum()), margin_mae=np.abs(a - m)[k].mean(),
                             margin_rmse=np.sqrt(((a - m) ** 2)[k].mean()), total_mae=np.abs(b - t)[k].mean(),
                             total_rmse=np.sqrt(((b - t) ** 2)[k].mean())))
        k = test & d.lane.eq("7s").to_numpy() & np.isfinite(a) & np.isfinite(bpred[:, 0])
        rows.append(dict(model=name, year="7s lane 2016-2026", games=int(k.sum()), margin_mae=np.abs(a - m)[k].mean(),
                         margin_rmse=np.sqrt(((a - m) ** 2)[k].mean()), total_mae=np.abs(b - t)[k].mean(),
                         total_rmse=np.sqrt(((b - t) ** 2)[k].mean())))
    pts = pd.DataFrame(rows)
    pts.to_csv(RES / "walkforward_points.csv", index=False)
    rows = []
    for c in sorted(set(comp[common])):
        k = common & (comp == c)
        rows.append(dict(competition=c, games=int(k.sum()),
                         margin_mae_boost=np.abs(pm - m)[k].mean(), margin_mae_current=np.abs(bpred[:, 0] - m)[k].mean(),
                         total_mae_boost=np.abs(pt - t)[k].mean(), total_mae_current=np.abs(bpred[:, 1] - t)[k].mean()))
    pd.DataFrame(rows).to_csv(RES / "walkforward_by_competition.csv", index=False)

    # ---------------- probabilities at a threshold grid near typical lines
    dists = dist_by_year(d, pm, pt, TEST_YEARS)
    # pseudo lines: half-point rounding of the mean of the two models' point predictions (symmetric, uses no market data)
    Lm = np.floor((pm + bpred[:, 0]) / 2) + 0.5
    Lt = np.floor((pt + bpred[:, 1]) / 2) + 0.5
    offs_m = np.array([-10, -5, 0, 5, 10])
    offs_t = np.array([-10, -5, 0, 5, 10])
    ix = np.flatnonzero(common)
    lm = Lm[ix, None] + offs_m[None, :]
    lt = Lt[ix, None] + offs_t[None, :]
    lm = np.column_stack([lm, np.full(len(ix), 0.0)])     # last column: home win (margin > 0; draws excluded below)
    # boosted model probabilities
    pbm = np.zeros(lm.shape)
    pbt = np.zeros(lt.shape)
    draw_b = np.zeros(len(ix))
    for yr in TEST_YEARS:
        k = y[ix] == yr
        if not k.any():
            continue
        fm, ft = M.pmfs(dists[yr], pm[ix][k], pt[ix][k], comp[ix][k])
        for j in range(lm.shape[1]):
            pbm[k, j] = M.prob_over(fm, M.MGRID, lm[k, j])[0]
        for j in range(lt.shape[1]):
            pbt[k, j] = M.prob_over(ft, M.TGRID, lt[k, j])[0]
        draw_b[k] = fm[:, M.MGRID == 0][:, 0]
    pbm[:, -1] = pbm[:, -1] / np.clip(1 - draw_b, 1e-9, None)
    # current approach probabilities (engine kernel)
    cm, ct = B.probabilities(B.frame(d), bpred, common, np.column_stack([Lm[:, None] + offs_m[None, :], np.zeros(len(d))]),
                             Lt[:, None] + offs_t[None, :], y)
    cm, ct = cm[ix], ct[ix]
    # P(home win | decided) for the kernel: P(margin > 0) / (1 - P(margin == 0)) is not available; use P(m>0)/(P(m>0)+P(m<0))
    cneg_m, _ = B.probabilities(B.frame(d), bpred, common, np.full((len(d), 1), -0.5), Lt[:, None], y)
    # cneg_m holds P(margin > -0.5) = P(margin >= 0); P(margin < 0) = 1 - that
    pos = cm[:, -1]
    neg = 1 - cneg_m[ix, 0]
    cm[:, -1] = pos / np.clip(pos + neg, 1e-9, None)
    ok = np.isfinite(cm).all(1) & np.isfinite(ct).all(1)
    om = (m[ix, None] > lm).astype(float)
    ot = (t[ix, None] > lt).astype(float)
    decided = m[ix] != 0
    rows = []
    for fam, pb, pc, o, offs in (("HANDICAP", pbm[:, :-1], cm[:, :-1], om[:, :-1], offs_m), ("TOTAL", pbt, ct, ot, offs_t)):
        for j, off in enumerate(offs):
            k = ok
            rows.append(dict(family=fam, offset_from_pseudo_line=off, games=int(k.sum()),
                             logloss_boost=logloss(pb[k, j], o[k, j]).mean(), logloss_current=logloss(pc[k, j], o[k, j]).mean(),
                             brier_boost=((pb[k, j] - o[k, j]) ** 2).mean(), brier_current=((pc[k, j] - o[k, j]) ** 2).mean(),
                             base_rate=o[k, j].mean()))
    k = ok & decided
    rows.append(dict(family="WINNER", offset_from_pseudo_line=np.nan, games=int(k.sum()),
                     logloss_boost=logloss(pbm[k, -1], om[k, -1]).mean(), logloss_current=logloss(cm[k, -1], om[k, -1]).mean(),
                     brier_boost=((pbm[k, -1] - om[k, -1]) ** 2).mean(), brier_current=((cm[k, -1] - om[k, -1]) ** 2).mean(),
                     base_rate=om[k, -1].mean()))
    prob = pd.DataFrame(rows)
    prob.to_csv(RES / "walkforward_probabilities.csv", index=False)
    # paired bootstrap (by game) of the log-loss difference at the pseudo line, both families pooled
    rng = np.random.default_rng(7)
    diff = (logloss(pbm[ok, 2], om[ok, 2]) - logloss(cm[ok, 2], om[ok, 2]) + logloss(pbt[ok, 2], ot[ok, 2])
            - logloss(ct[ok, 2], ot[ok, 2])) / 2
    bs = np.array([diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(2000)])
    boot = dict(mean_logloss_diff_boost_minus_current=float(diff.mean()), ci95=[float(np.quantile(bs, 0.025)),
                                                                                 float(np.quantile(bs, 0.975))])

    # ---------------- calibration deciles (boost) at the pseudo line and winner
    cal = []
    for fam, p_, o_ in (("HANDICAP_at_pseudo_line", pbm[ok, 2], om[ok, 2]), ("TOTAL_at_pseudo_line", pbt[ok, 2], ot[ok, 2]),
                        ("WINNER", pbm[ok & decided, -1], om[ok & decided, -1]),
                        ("HANDICAP_all_offsets", pbm[ok, :-1].ravel(), om[ok, :-1].ravel()),
                        ("TOTAL_all_offsets", pbt[ok].ravel(), ot[ok].ravel())):
        q = np.clip((p_ * 10).astype(int), 0, 9)
        for b in range(10):
            k = q == b
            if k.any():
                cal.append(dict(family=fam, decile=b, n=int(k.sum()), mean_p=p_[k].mean(), observed=o_[k].mean()))
    pd.DataFrame(cal).to_csv(RES / "calibration.csv", index=False)

    # ---------------- Monte Carlo: simulate complete outcomes for every held-out game from its predictive pmfs
    draws_per_game = int(P.get("mc_draws_per_game", 4000))
    rng = np.random.default_rng(2026)
    total_draws, cover_m, cover_t, sim_err = 0, [], [], []
    for yr in TEST_YEARS:
        k = np.flatnonzero(test & (y == yr))
        if not len(k):
            continue
        for c0 in range(0, len(k), 500):
            kk = k[c0:c0 + 500]
            fm, ft = M.pmfs(dists[yr], pm[kk], pt[kk], comp[kk])
            cdm, cdt = np.cumsum(fm, 1), np.cumsum(ft, 1)
            u1 = rng.random((len(kk), draws_per_game))
            u2 = rng.random((len(kk), draws_per_game))
            sm = M.MGRID[np.minimum(np.array([np.searchsorted(cdm[i], u1[i]) for i in range(len(kk))]), len(M.MGRID) - 1)]
            st = M.TGRID[np.minimum(np.array([np.searchsorted(cdt[i], u2[i]) for i in range(len(kk))]), len(M.TGRID) - 1)]
            total_draws += sm.size + st.size
            lo_m, hi_m = np.quantile(sm, [0.1, 0.9], axis=1)
            lo_t, hi_t = np.quantile(st, [0.1, 0.9], axis=1)
            cover_m.append(((m[kk] >= lo_m) & (m[kk] <= hi_m)).astype(float))
            cover_t.append(((t[kk] >= lo_t) & (t[kk] <= hi_t)).astype(float))
            sim_err.append(np.abs((sm > Lm[kk, None]).mean(1) - M.prob_over(fm, M.MGRID, Lm[kk])[0]))
    cover_m, cover_t, sim_err = map(np.concatenate, (cover_m, cover_t, sim_err))

    # ---------------- final fit (committed files), then the book-line test (each row refits on rows before its date)
    fit_and_save(P)
    bl = book_line_test(d, P, rng)

    sim = dict(draws=int(total_draws + bl.get("bootstrap_draws", 0)), outcome_draws=int(total_draws),
               draws_per_game=draws_per_game, games_simulated=int(test.sum()),
               central80_coverage_margin=float(cover_m.mean()), central80_coverage_total=float(cover_t.mean()),
               max_abs_sim_vs_exact_prob=float(sim_err.max()), book_line_bootstrap_draws=int(bl.get("bootstrap_draws", 0)),
               seconds=round(time.time() - t0, 1))
    (RES / "simulation.json").write_text(json.dumps(sim, indent=1))
    summary = dict(points=pts[pts.year.eq("ALL")].to_dict("records"), probabilities=prob.to_dict("records"),
                   paired_bootstrap=boot, book_lines=bl, simulation=sim)
    (RES / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    np.savez_compressed(PRIV / "fold_predictions.npz", pm=pm, pt=pt, bpred=bpred, test=test, common=common)
    print(json.dumps(summary, indent=1, default=float))


THROUGH = "2026-12-15"
HIST_COLS = ["date", "kickoff_utc", "source_ref", "lane", "competition", "home", "away", "home_key", "away_key",
             "home_score", "away_score", "neutral", "tries_home", "tries_away", "pens_home", "pens_away"]


def _jsonable(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def fit_and_save(P):
    """Final parameters and the team state as of 15 Dec 2026 (games dated on or before it), committed as compact files."""
    import gzip
    d = M.load_games(through=THROUGH)
    P2, S = M.fit_final(d, P, THROUGH)
    (HERE / "params/params.json").write_text(json.dumps(P2, default=_jsonable, separators=(",", ":")), encoding="utf8")
    (HERE / "params/state.json.gz").write_bytes(gzip.compress(json.dumps(S, default=_jsonable, separators=(",", ":"))
                                                              .encode("utf8"), mtime=0))
    h = d[HIST_COLS].copy()
    for c in ("home_score", "away_score", "tries_home", "tries_away", "pens_home", "pens_away"):
        h[c] = h[c].astype("Int64")
    (HERE / "params/history.csv.gz").write_bytes(gzip.compress(h.to_csv(index=False).encode("utf8"), mtime=0))
    # readable team table (ratings as of 15 Dec 2026)
    E, T = S["engines"]["margin"], S["engines"]["total"]
    rows = []
    for k, v in S["teams"].items():
        rows.append(dict(team_key=k, name=v["name"], last_game=str(date.fromordinal(v["last"])),
                         competitions="|".join(sorted(v["comps"])), games=E["ngames"].get(k, 0),
                         margin_att=E["att"].get(k), margin_def=E["dfn"].get(k), net_rating=E["att"].get(k, 0) - E["dfn"].get(k, 0),
                         team_home_edge=E["th"].get(k, 0.0), total_att=T["att"].get(k), total_def=T["dfn"].get(k)))
    pd.DataFrame(rows).sort_values("net_rating", ascending=False).round(3).to_csv(HERE / "params/team_ratings_2026_12_15.csv",
                                                                                   index=False)
    return P2


def _hit_block(o, rng, B_=20000):
    """Hit rates of the side the model prefers (p > 0.5) at edge thresholds, Wilson intervals, game-level bootstrap."""
    res = dict(rows=int(len(o)), games=int(o.game.nunique()),
               brier=float(((o.p_side - o.y) ** 2).mean()) if len(o) else np.nan, brier_coinflip=0.25)
    for thr in (0.0, 0.03, 0.05, 0.08):
        k = (o.p_side > 0.5) & ((o.p_side - 0.5).abs() >= thr)
        n, w = int(k.sum()), int(o.y[k].sum())
        lo, hi = wilson(w, n)
        res[f"edge_ge_{thr}"] = dict(n=n, wins=w, hit=w / n if n else np.nan, wilson95=[lo, hi], break_even=0.5238)
    pick = o[o.p_side > 0.5]
    if len(pick):
        g = pick.groupby("game").y.agg(["sum", "count"])
        gs, gc = g["sum"].to_numpy(float), g["count"].to_numpy(float)
        ix = rng.integers(0, len(g), (B_, len(g)))
        bs = gs[ix].sum(1) / np.maximum(gc[ix].sum(1), 1)
        res["game_bootstrap_hit_ci95"] = [float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))]
        res["bootstrap_draws"] = int(B_ * len(g))
    return res


def book_line_test(d, P, rng):
    """Final exam on the owner's logged lines. Rows dated by a reporting-date upper bound use results dated at least
    4 days (the README's maximum lag for rugby) before the row date, so the game itself can never be in the state."""
    if not BOOK.exists():
        return dict(status="BOOK_LINES.csv not present", rows=0)
    from datetime import timedelta
    from predict import predict  # noqa: E402
    b = pd.read_csv(BOOK)
    b = b[b.sport.eq("Rugby Union")].copy()
    out = []
    for _, r in b.iterrows():
        as_of = str(r.date)
        if str(r.date_basis) == "REPORTING_DATE_UPPER_BOUND":
            as_of = str(date.fromisoformat(str(r.date)) - timedelta(days=4))
        game = dict(sport="Rugby Union", competition=r.competition, home=r.home, away=r.away,
                    scheduled_start=str(r.date), neutral=bool(r.neutral) if pd.notna(r.neutral) else False)
        line = "" if pd.isna(r.line) else str(r.line)
        con = dict(label="L", family=r.family, side=r.side, line=line, period="FULL_GAME", endpoint="FULL_GAME_80_MINUTES")
        # only games dated before as_of enter the state
        p = predict(game, [con], as_of=as_of)[0]
        pw = p["p"] / max(1e-9, 1 - p.get("p_push", 0.0)) if r.family != "WINNER" else p["p"]
        res = {"WIN": 1.0, "LOSS": 0.0}.get(str(r.result).upper(), np.nan)
        out.append(dict(card_id=r.card_id, date=r.date, as_of=as_of, date_basis=r.date_basis, competition=r.competition,
                        home=r.home, away=r.away, family=r.family, side=r.side, line=r.line, result=r.result, p_side=pw,
                        y=res, synthetic_side=int(r.synthetic_side), game=r.game_key, basis=p["basis"]))
    o = pd.DataFrame(out)
    o.to_csv(RES / "book_lines_rugby_union.csv", index=False)
    o = o[o.y.notna()]
    res = dict(all_rows=_hit_block(o, rng), logged_sides_only=_hit_block(o[o.synthetic_side.eq(0)], rng))
    res["bootstrap_draws"] = res["all_rows"].get("bootstrap_draws", 0) + res["logged_sides_only"].get("bootstrap_draws", 0)
    return res


if __name__ == "__main__":
    main()
