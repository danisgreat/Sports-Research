"""Out-of-time checks for the improved rugby league model (predict_improved.py), 18 December 2026 (MODEL agent).

    python validate_improved.py features   # per-game features: player values (final 17), venue familiarity, weather
    python validate_improved.py score      # part S: score-model candidates, walk-forward 2016-2026
    python validate_improved.py market     # part M: shape of the market-implied distribution (Betfair NRL/NRLW)
    python validate_improved.py params     # params_improved.json from the frozen development choices
    python validate_improved.py compare    # results/improve_compare.csv: predict_improved vs predict_best, held-out games
    python validate_improved.py consistency  # predict_improved itself reproduces the validation rows
    python validate_improved.py players_market  # player values added to the Betfair handicap price (not used in p)
    python validate_improved.py all

Protocol (fixed before any test-year number was looked at):
  * Score model (part S): the best model's walk-forward fold forecasts (settings from earlier years, team state from
    earlier days). Every new piece is a walk-forward adjustment fitted for year Y on years before Y only.
    Development years 2016-2021 choose; test years 2022-2026 are reported once. A piece is kept only if it lowers the
    development log loss of its family (margin or total thresholds) by at least 0.0005, added greedily in a fixed
    order: spread model, venue, player values, weather, lump power (calibration near the line).
  * Market (part M): Betfair NRL/NRLW 1-minute ladders, the split of market/REPORT_MARKET.md (development = events
    before 11 Aug 2024). The width of the market-implied distribution (handicap and total) is a multiple k of the
    score model's width, k chosen on development log loss of alternate lines and the head to head read off the
    handicap; test reported once.
  * Acceptance (IMPROVE_SPEC.md): on the same held-out games, the improved p must be better in at least one family
    (game-bootstrap interval of the difference below 0) and not worse in any (interval includes 0 or better).
  * Betting: no new rule is tried (0 rules). The watch rules of predict_best are kept unchanged; nothing says "BET".

Outputs (aggregates only, committed): results/improve_score.csv, improve_market.csv, improve_compare.csv,
improve_choice.json, improve_consistency.csv. Private per-game rows: ~/sports_private_data/model_boost_2026_12_17/
rugby_league/improve_model/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import imp_lib as L  # noqa: E402

RL = L.RL
RES = HERE / "results"
RES.mkdir(exist_ok=True)
IPRIV = L.IPRIV
SPLIT = "2024-08-11"
DEV = (2016, 2021)
TEST = (2022, 2026)
KEEP = 0.0005                     # development gain needed to keep a score-model piece
SEED = 20261218
DATA_DIR = RL / "improve_data"

PV_KW = dict(lam=100.0, half_life_days=540.0, w_bench=0.45, w_spine=1.5, rookie_games=8)


def _choice(update: dict | None = None) -> dict:
    p = RES / "improve_choice.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    if update:
        d.update(update)
        p.write_text(json.dumps(d, indent=1, default=float))
    return d


# ------------------------------------------------------------------ features
def data_features():
    """improve_data/features.py (DATA agent), if present: weather and lineup tables keyed on RLP match_id."""
    f = DATA_DIR / "features.py"
    if not f.exists():
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location("rl_improve_data_features", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def weather_frame(g):
    """Per game: wet (rain at the game or a wet ground) and wind/temperature where known.
    Source order: improve_data weather_table (station observations, 2014-2026, NRL/NRLW/Origin/Super League) when it
    has rows; else NRL.com match centre (NRL 2021-2026) as in best/validate_best.py part D."""
    W = pd.DataFrame(np.nan, index=g.index, columns=["wet", "wind", "temp", "src"])
    FX = data_features()
    used = "none"
    if FX is not None:
        try:
            T = FX.weather_table()
        except Exception:
            T = pd.DataFrame()
        if len(T) and T.game_wet.notna().sum() > 500:
            T = T.drop_duplicates("match_id").set_index(T.match_id.astype(str))
            mid = g.match_id.astype(str)
            ok = mid.isin(T.index).to_numpy()
            sub = T.loc[mid[ok]]
            wet = sub.game_wet.to_numpy(float)
            pre = sub.pre_wet.to_numpy(float) if "pre_wet" in sub else np.full(len(sub), np.nan)
            W.loc[ok, "wet"] = np.where(np.isfinite(wet), np.fmax(wet, np.nan_to_num(pre, nan=0.0)), pre)
            W.loc[ok, "wind"] = sub.ko_wspd.to_numpy(float)
            W.loc[ok, "temp"] = sub.ko_temp.to_numpy(float)
            W.loc[ok, "src"] = 1.0
            used = "improve_data weather_table (station observations)"
    if used == "none":
        sys.path.insert(0, str(RL / "best"))
        import validate_best as VB
        N = VB.nrlcom_frame(g)
        x = np.clip(np.nan_to_num(N.rain.to_numpy(), nan=0.0) + np.nan_to_num(N.wet_ground.to_numpy(), nan=0.0), 0, 1)
        has = (N.rain.notna() | N.wet_ground.notna()).to_numpy()
        W.loc[has, "wet"] = x[has]
        W.loc[has, "src"] = 2.0
        used = "NRL.com match centre (rain / wet ground), NRL 2021-2026"
    return W, used


def features(force=False):
    f = IPRIV / "features.pkl"
    if f.exists() and not force:
        return pd.read_pickle(f)
    g, F, V, _ = L.load()
    X = L.lineup_strength_features(g, **PV_KW)
    Vn = L.venue_features(g)
    W, used = weather_frame(g)
    out = pd.concat([X, Vn, W], axis=1)
    out.attrs["weather_source"] = used
    out.to_pickle(f)
    _choice({"weather_source": used})
    return out


# ------------------------------------------------------------------ walk-forward residual adjustments
def walk_adjust(X, resid, has, years, first_fit, lam=0.0):
    """For each year Y in `years`: ridge of resid on X over rows with has & first_fit <= year < Y; applied to year Y.
    Returns (adjustment per row, coefficients per year)."""
    g, *_ = L.load()
    yr = g.year.to_numpy()
    adj = np.zeros(len(g))
    co = {}
    for Y in years:
        tr = has & (yr >= first_fit) & (yr < Y) & np.isfinite(resid)
        te = has & (yr == Y)
        if tr.sum() < 100:
            continue
        A = np.column_stack([X[tr], np.ones(tr.sum())])
        P = np.eye(A.shape[1]) * lam
        P[-1, -1] = 0.0
        b = np.linalg.solve(A.T @ A + P, A.T @ resid[tr])
        adj[te] = X[te] @ b[:-1]
        co[int(Y)] = [float(v) for v in b[:-1]]
    return adj, co


def venue_design(g, Xf):
    """Venue columns by family: men's club (away_ground, home side at the opponent's ground), representative men
    (neutral listing), women (away_ground, neutral)."""
    pool = g.pool.to_numpy()
    fam = np.array([L.FAMILY.get(p, "MEN_CLUB") for p in pool])
    ag = np.nan_to_num(Xf.away_ground.to_numpy(float))
    ash = (np.nan_to_num(Xf.a_share.to_numpy(float)) >= 0.3).astype(float) * (g.home_flag.to_numpy(float) == 1)
    neu = np.nan_to_num(Xf.neutral.to_numpy(float))
    cols, names = [], []
    for f in ("MEN_CLUB", "MEN_REP", "WOMEN"):
        z = (fam == f).astype(float)
        cols += [ag * z, ash * z, neu * z]
        names += [f"{f}:away_ground", f"{f}:at_opponent_ground", f"{f}:neutral"]
    return np.column_stack(cols), names


ALL_YEARS = range(2005, 2027)


def score_candidates(Xf):
    """Walk-forward mean adjustments (margin, total) for each piece. Fitted for every year 2005-2026 so the spread
    model's earlier windows see adjusted residuals as well."""
    g, F, V, _ = L.load()
    m, t = F["m"], F["t"]
    rm, rt = g.margin.to_numpy(float) - m, g.total.to_numpy(float) - t
    yr = g.year.to_numpy()
    ok = np.isfinite(m) & np.isfinite(t)
    out = {}
    # venue
    Xv, names = venue_design(g, Xf)
    adj, co = walk_adjust(Xv, rm, ok, ALL_YEARS, 1998, lam=30.0)
    out["venue"] = dict(dm=adj, dt=np.zeros(len(g)), coefs=co, names=names)
    # player values (NRL final 17)
    has = ok & Xf.dS.notna().to_numpy() & (Xf.n_hist.fillna(0).to_numpy() >= 3)
    for nm, cols in (("players_change", ["dS"]), ("players_change+level", ["dS", "sS"])):
        adj, co = walk_adjust(Xf[cols].to_numpy(float), rm, has, ALL_YEARS, 2014, lam=10.0)
        out[nm] = dict(dm=adj, dt=np.zeros(len(g)), coefs=co, names=cols)
    # weather on the total
    hw = ok & Xf.wet.notna().to_numpy()
    wet = np.nan_to_num(Xf.wet.to_numpy(float))
    adj, co = walk_adjust(wet[:, None], rt, hw, ALL_YEARS, 2010, lam=5.0)
    out["weather_wet"] = dict(dm=np.zeros(len(g)), dt=adj, coefs=co, names=["wet"])
    wind = Xf.wind.to_numpy(float)
    hw2 = hw & np.isfinite(wind)
    if hw2.sum() > 500:
        Xw = np.column_stack([wet, np.clip(np.nan_to_num(wind) - 15, 0, None) / 10.0])
        adj, co = walk_adjust(Xw, rt, hw2, ALL_YEARS, 2010, lam=5.0)
        adj = np.where(hw2, adj, out["weather_wet"]["dt"])
        out["weather_wet+wind"] = dict(dm=np.zeros(len(g)), dt=adj, coefs=co, names=["wet", "wind_over_15kmh_per10"])
    return out


def sd_walk(m_adj, variant="slope+tier", k_shrink=300.0, years=range(2016, 2027)):
    g, *_ = L.load()
    yr, pool = g.year.to_numpy(), g.pool.to_numpy()
    tp = L.top_pair(g)
    sdg = np.full(len(g), np.nan)
    pars = {}
    for Y in years:
        par = L.fit_sd_model(m_adj, Y, variant, k_shrink)
        pars[int(Y)] = par
        for p in par:
            te = (yr == Y) & (pool == p) & np.isfinite(m_adj)
            sdg[te] = L.sd_from_model(par, p, m_adj[te], tp[te])
    return sdg, pars


def _eval_all(m, t, sdg, lump_pow, mask):
    return L.losses(*L.probs2(m, t, mask, sdm_game=sdg, lump_pow=lump_pow))


def part_score():
    g, F, V, _ = L.load()
    Xf = features()
    m0, t0 = F["m"].copy(), F["t"].copy()
    yr, pool, day = g.year.to_numpy(), g.pool.to_numpy(), g.day.to_numpy()
    ok = np.isfinite(m0) & np.isfinite(t0) & (yr >= 2016)
    dev = ok & (yr >= DEV[0]) & (yr <= DEV[1])
    test = ok & (yr >= TEST[0]) & (yr <= TEST[1])
    C = score_candidates(Xf)
    base = _eval_all(m0, t0, None, 1.0, ok)
    rows, log = [], []

    def summary(name, los, ref, fams=("lm", "lt", "lw"), extra=None):
        for part, msk0 in (("dev", dev), ("test", test)):
            for P in ["ALL", "NRL", "UK", "INTL", "ORIGIN", "NRLW", "W_INTL", "W_STATE", "W_SL", "NSW_CUP", "QLD_CUP"]:
                msk = msk0 & ((pool == P) if P != "ALL" else True)
                if not msk.any():
                    continue
                rec = dict(candidate=name, part=part, pool=P, games=int(msk.sum()))
                for f in fams:
                    a, b = ref[f][msk], los[f][msk]
                    okk = np.isfinite(a) & np.isfinite(b)
                    rec[f"{f}_ref"] = float(a[okk].mean())
                    rec[f"{f}_new"] = float(b[okk].mean())
                    d, lo, hi = L.week_boot(a[okk], b[okk], day[msk][okk])
                    rec.update({f"{f}_d": d, f"{f}_lo": lo, f"{f}_hi": hi})
                if extra:
                    rec.update(extra)
                rows.append(rec)

    def dev_gain(los, ref, f):
        return float(np.nanmean(ref[f][dev]) - np.nanmean(los[f][dev]))

    # greedy, fixed order; each step compared with the current state on development only
    cur = dict(m=m0.copy(), t=t0.copy(), sdg=None, lp=1.0)
    cur_los = base
    chosen = []
    steps = [("spread: slope+tier (INTL tier-one, hierarchical)", "sd", "slope+tier"),
             ("spread: slope (no tier)", "sd", "slope"),
             ("venue familiarity / neutral", "mean", "venue"),
             ("player values: lineup change (final 17)", "mean", "players_change"),
             ("player values: change + lineup level", "mean", "players_change+level"),
             ("weather: wet", "mean", "weather_wet"),
             ("weather: wet + wind", "mean", "weather_wet+wind"),
             ("lump power 0.5 (near-line calibration)", "lp", 0.5),
             ("lump power 1.5 (near-line calibration)", "lp", 1.5)]
    n_tried = 0
    for name, kind, key in steps:
        if kind == "mean" and key not in C:
            continue
        if kind == "sd" and any(c[1] == "sd" for c in chosen):
            continue
        if kind == "lp" and any(c[1] == "lp" for c in chosen):
            continue
        if kind == "mean" and key.startswith("players") and any(str(c[2]).startswith("players") for c in chosen):
            continue
        if kind == "mean" and key.startswith("weather") and any(str(c[2]).startswith("weather") for c in chosen):
            continue
        n_tried += 1
        trial = dict(cur)
        if kind == "sd":
            trial["sdg"], _ = sd_walk(cur["m"], key)
        elif kind == "mean":
            trial["m"] = cur["m"] + C[key]["dm"]
            trial["t"] = cur["t"] + C[key]["dt"]
            if cur["sdg"] is not None:                 # refit the spread on the adjusted means (earlier years only)
                sdkey = next(c[2] for c in chosen if c[1] == "sd")
                trial["sdg"], _ = sd_walk(trial["m"], sdkey)
        else:
            trial["lp"] = key
        los = _eval_all(trial["m"], trial["t"], trial["sdg"], trial["lp"], ok)
        fam = "lt" if (kind == "mean" and key.startswith("weather")) else "lm"
        gain = dev_gain(los, cur_los, fam)
        keep = gain >= KEEP
        log.append(dict(step=name, family=fam, dev_gain=gain, kept=keep))
        print(f"{name:55s} dev gain {fam} {gain:+.5f} -> {'KEEP' if keep else 'drop'}", flush=True)
        summary("step: " + name, los, cur_los, extra=dict(kept=keep))
        if keep:
            cur, cur_los = trial, los
            chosen.append((name, kind, key))
    summary("improved score model (all kept pieces) vs best", cur_los, base)
    S = pd.DataFrame(rows)
    S.to_csv(RES / "improve_score.csv", index=False)
    np.savez_compressed(IPRIV / "score_final.npz", m=cur["m"], t=cur["t"],
                        sdg=cur["sdg"] if cur["sdg"] is not None else np.full(len(g), np.nan))
    _choice({"score": dict(steps=log, chosen=[c[2] for c in chosen], n_candidates_tried=n_tried,
                           keep_rule=f"development (2016-2021) log loss lower by >= {KEEP}",
                           coefs={k: dict(names=C[k]["names"], by_year=C[k]["coefs"]) for k in C})})
    T = S[(S.candidate.str.startswith("improved")) & (S.pool == "ALL")]
    print(T.to_string())
    return S


# ------------------------------------------------------------------ part M: width of the market-implied distribution
K_GRID = (0.8, 0.85, 0.9, 0.95, 1.0, 1.05)


def market_events():
    T = pd.read_csv(L.PRIV / "market" / "events_private.csv")
    return T[T.g_index.notna()].reset_index(drop=True)


def _market_rows(k_m, k_t, sd_mode, score=None):
    """Rows (one per event x line) of the served probabilities when the price is for the closing line:
    HC_ALT/TOT_ALT alternate lines, H2H_HCPRICE (read off the handicap price), H2H_LINE (read off the handicap line at
    50:50, no price). sd_mode 'best' (the best model's widths) or 'improved' (part S spread model + adjusted means)."""
    import predict_best as PB
    g, F, V, model = L.load()
    MG, TG = model.MGRID, model.TGRID
    T = market_events()
    tp = L.top_pair(g)
    rows = []
    for r in T.itertuples():
        Y, pool, gi = int(r.season), r.pool, int(r.g_index)
        st, lumps = L.settings(Y)
        s = st[pool]
        lm = lumps["W" if pool in V.WOMEN else "M"][0]
        mm, mt = float(r.model_m), float(r.model_t)
        if sd_mode == "improved" and score is not None:
            mm, mt = float(score["m"][gi]), float(score["t"][gi])
            spar = score["sdpar"].get(Y, {}).get(pool)
        else:
            spar = None

        def sdm_of(mu):
            if spar is not None:
                return float(np.exp(spar["a"] + spar["b"] * abs(mu) / 10.0 + spar.get("c", 0.0) * tp[gi]))
            return float(V.sd_for(s, np.array([mu]), np.array([mt]), None)[0][0])
        sdt0 = float(V.sd_for(s, np.array([mm]), np.array([mt]), None)[1][0])
        am, at = float(r.actual_margin), float(r.actual_total)
        part = "dev" if r.date < SPLIT else "test"
        base = dict(event_id=r.event_id, part=part, pool=pool, date=r.date)

        def dm(mu, k=k_m):
            return model.pmf(np.array([mu]), np.array([k * sdm_of(mu)]), MG, lm)[0]
        if np.isfinite(r.hc_line_1) and np.isfinite(r.hc_fair_p_home_1):
            mu_c = PB.implied_mu(dm, MG, "HANDICAP", r.hc_line_1, r.hc_fair_p_home_1, -90, 90)
            P = dm(mu_c)
            for d in (-6, -4, -2, -1, 1, 2, 4, 6):
                L2 = r.hc_line_1 + d
                if am + L2 != 0:
                    rows.append(dict(base, fam="HC_ALT", d=d, y=float(am + L2 > 0),
                                     p=PB.decided(P, MG, "HANDICAP", "HOME", L2)))
            if am != 0:
                rows.append(dict(base, fam="H2H_HCPRICE", d=0, y=float(am > 0), p=PB.decided(P, MG, "WINNER", "HOME", 0.0)))
                mu_a = PB.implied_mu(dm, MG, "HANDICAP", r.hc_line_1, 0.5, -90, 90)
                rows.append(dict(base, fam="H2H_LINE", d=0, y=float(am > 0),
                                 p=PB.decided(dm(mu_a), MG, "WINNER", "HOME", 0.0)))
            # p_model at the closing handicap line (score model only)
            if am + r.hc_line_1 != 0:
                rows.append(dict(base, fam="PMODEL_HC", d=0, y=float(am + r.hc_line_1 > 0),
                                 p=PB.decided(dm(mm, 1.0), MG, "HANDICAP", "HOME", r.hc_line_1)))
        if np.isfinite(r.tot_line_1) and np.isfinite(r.tot_fair_p_over_1):
            sdm_mm = sdm_of(mm)
            Pm0 = model.pmf(np.array([mm]), np.array([sdm_mm]), MG, lm)

            def dt_(mu, k=k_t):
                return V.mixture_totals(Pm0, [mm], [mu], np.array([sdm_mm]), np.array([sdt0 * k]), s)[0]
            mu_c = PB.implied_mu(dt_, TG, "TOTAL", r.tot_line_1, r.tot_fair_p_over_1, max(5.0, r.tot_line_1 - 45),
                                  r.tot_line_1 + 45, iters=24)
            P = dt_(mu_c)
            for d in (-6, -4, -2, -1, 1, 2, 4, 6):
                L2 = r.tot_line_1 + d
                if at != L2:
                    rows.append(dict(base, fam="TOT_ALT", d=d, y=float(at > L2), p=PB.decided(P, TG, "TOTAL", "OVER", L2)))
            if at != r.tot_line_1:
                rows.append(dict(base, fam="PMODEL_TOT", d=0, y=float(at > r.tot_line_1),
                                 p=PB.decided(dt_(mt, 1.0), TG, "TOTAL", "OVER", r.tot_line_1)))
    return pd.DataFrame(rows)


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def event_boot(a, b, ev, n=4000, seed=SEED):
    """mean(b - a) with a 95% interval resampling events (games): all lines of one game move together."""
    d = np.asarray(b, float) - np.asarray(a, float)
    u, inv = np.unique(ev, return_inverse=True)
    s = np.bincount(inv, d, minlength=len(u))
    c = np.bincount(inv, minlength=len(u))
    rng = np.random.default_rng(seed)
    k = rng.integers(0, len(u), (n, len(u)))
    st = s[k].sum(1) / c[k].sum(1)
    return float(d.mean()), float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))


def _score_for_market():
    f = IPRIV / "score_final.npz"
    if not f.exists():
        return None
    Z = dict(np.load(f))
    ch = _choice().get("score", {})
    sdkey = next((c for c in ch.get("chosen", []) if c in ("slope", "slope+tier")), None)
    sdpar = {}
    if sdkey:
        for Y in range(2021, 2027):
            sdpar[Y] = L.fit_sd_model(Z["m"], Y, sdkey, 300.0)
    return dict(m=Z["m"], t=Z["t"], sdpar=sdpar)


def market_compute(mode, ks):
    """Private rows for one width mode and the given k values (cached pickles)."""
    score = _score_for_market() if mode == "improved" else None
    for k in ks:
        f = IPRIV / f"market_rows_{mode}_{k}.pkl"
        if not f.exists():
            _market_rows(k, k, mode, score).to_pickle(f)
            print(mode, k, "done", flush=True)


def part_market():
    """k chosen on development (log loss of HC_ALT + H2H_HCPRICE + H2H_LINE for k_m; TOT_ALT for k_t). The best
    model is the reference at k = 1; the improved mode is the deployment candidate."""
    market_compute("best", [1.0])
    market_compute("improved", list(K_GRID))
    out, cache = [], {}
    for mode in ("best", "improved"):
        for k in K_GRID:
            f = IPRIV / f"market_rows_{mode}_{k}.pkl"
            if not f.exists():
                continue
            R = pd.read_pickle(f)
            R["ll"] = _ll(R.p, R.y)
            cache[(mode, k)] = R
            for (fam, part), G in R.groupby(["fam", "part"]):
                out.append(dict(mode=mode, k=k, fam=fam, part=part, n=len(G), logloss=float(G.ll.mean()),
                                brier=float(((G.p - G.y) ** 2).mean())))
    M = pd.DataFrame(out)
    choice = {}
    for mode in sorted({m for m, _ in cache}):
        if len({k for m, k in cache if m == mode}) < 2:
            continue
        D = M[(M["mode"] == mode) & (M.part == "dev")]
        hm = D[D.fam.isin(["HC_ALT", "H2H_HCPRICE", "H2H_LINE"])].groupby("k").apply(
            lambda x: np.average(x.logloss, weights=x.n), include_groups=False)
        tt = D[D.fam == "TOT_ALT"].set_index("k").logloss
        choice[mode] = dict(k_m=float(hm.idxmin()), k_t=float(tt.idxmin()), dev_hc=hm.round(5).to_dict(),
                            dev_tot=tt.round(5).to_dict())
    M.to_csv(RES / "improve_market.csv", index=False)
    print(M[M.part == "dev"].pivot_table(index=["mode", "fam"], columns="k", values="logloss").round(5).to_string())
    # (the test-part rows are in results/improve_market.csv; the choice uses development only)
    print(json.dumps(choice, indent=1))
    _choice({"market": choice})
    return M, choice


# ------------------------------------------------------------------ comparison table (acceptance)
def part_compare():
    ch = _choice()
    rows = []
    # (1) market-served families: best = mode 'best' k=1 (predict_best), improved = chosen mode and k (dev choice)
    mk = ch.get("market", {})
    imp_mode = "improved" if "improved" in mk else "best"
    km, kt = mk[imp_mode]["k_m"], mk[imp_mode]["k_t"]
    A = pd.read_pickle(IPRIV / "market_rows_best_1.0.pkl")
    Bm = pd.read_pickle(IPRIV / f"market_rows_{imp_mode}_{km}.pkl")
    Bt = pd.read_pickle(IPRIV / f"market_rows_{imp_mode}_{kt}.pkl")
    Pm_imp = pd.read_pickle(IPRIV / "market_rows_improved_1.0.pkl") if imp_mode == "improved" else A
    fams = {"HC_ALT": ("p", "handicap at another line than the price (read off the market-implied distribution)", Bm),
            "TOT_ALT": ("p", "total at another line than the price", Bt),
            "H2H_HCPRICE": ("p", "head to head read off the handicap price", Bm),
            "H2H_LINE": ("p", "head to head, no price: read off the request's handicap line at 50:50", Bm),
            "PMODEL_HC": ("p_model", "score model at the closing handicap line", Pm_imp),
            "PMODEL_TOT": ("p_model", "score model at the closing total line", Pm_imp)}
    for fam, (what, desc, B) in fams.items():
        a = A[A.fam == fam].reset_index(drop=True)
        b = B[B.fam == fam].reset_index(drop=True)
        assert len(a) == len(b) and (a.event_id.values == b.event_id.values).all()
        for part in ("dev", "test"):
            s = (a.part == part).to_numpy()
            y = a.y.to_numpy()[s]
            la, lb = _ll(a.p[s], y), _ll(b.p[s], y)
            ba, bb = (a.p[s] - y) ** 2, (b.p[s] - y) ** 2
            d, lo, hi = event_boot(la, lb, a.event_id.to_numpy()[s])
            db, blo, bhi = event_boot(ba, bb, a.event_id.to_numpy()[s])
            rows.append(dict(source="Betfair NRL/NRLW 2021-2026 (1-minute ladders)", family=fam, served=what,
                             description=desc, part=part + (" (before 11 Aug 2024)" if part == "dev" else
                                                            " (11 Aug 2024 - 2026)"),
                             rows=int(s.sum()), games=int(a.event_id[s].nunique()), logloss_best=float(la.mean()),
                             logloss_improved=float(lb.mean()), d_logloss=d, d_lo=lo, d_hi=hi, brier_best=float(ba.mean()),
                             brier_improved=float(bb.mean()), d_brier=db, d_brier_lo=blo, d_brier_hi=bhi))
    for fam, desc in (("HC_AT_PRICE", "handicap at the priced line (de-margined price; unchanged)"),
                      ("TOT_AT_PRICE", "total at the priced line (unchanged)"),
                      ("NO_PRICE_LINE", "handicap / total with no price (0.5 at the request's line; unchanged)")):
        rows.append(dict(source="by construction", family=fam, served="p", description=desc, part="dev and test",
                         d_logloss=0.0, d_lo=0.0, d_hi=0.0, d_brier=0.0, d_brier_lo=0.0, d_brier_hi=0.0))
    # (2) score model (p_model) on the 2016-2026 walk-forward thresholds
    S = pd.read_csv(RES / "improve_score.csv")
    S = S[S.candidate.str.startswith("improved")]
    for r in S.itertuples():
        for f, desc in (("lm", "margin / handicap thresholds"), ("lt", "total thresholds"),
                        ("lw", "head to head (served as p when no price and no handicap line is given)")):
            rows.append(dict(source="score-model walk-forward 2016-2026 (all pools)",
                             family="H2H_SCORE_MODEL" if f == "lw" else f"PMODEL_{f.upper()}",
                             served="p and p_model" if f == "lw" else "p_model",
                             description=f"{desc}, pool {r.pool}", part=r.part, rows=r.games,
                             games=r.games, logloss_best=getattr(r, f"{f}_ref"), logloss_improved=getattr(r, f"{f}_new"),
                             d_logloss=getattr(r, f"{f}_d"), d_lo=getattr(r, f"{f}_lo"), d_hi=getattr(r, f"{f}_hi")))
    rows += best_weather_reference()
    C = pd.DataFrame(rows)
    C.to_csv(RES / "improve_compare.csv", index=False)
    # acceptance on the test part of the served p families
    T = C[C.served.isin(["p", "p and p_model"]) & C.part.str.startswith("test") &
          (~C.description.str.contains(", pool ") | C.description.str.endswith("pool ALL"))]
    better = T[T.d_hi < 0].family.tolist()
    worse = T[T.d_lo > 0].family.tolist()
    acc = dict(better_families=better, worse_families=worse, accept=bool(better) and not worse,
               improved_mode=imp_mode, k_m=km, k_t=kt)
    Tm = C[C.served.isin(["p_model", "p and p_model"]) & C.part.str.startswith("test")]
    acc["p_model_better"] = [f"{a}: {b}" for a, b in zip(Tm[Tm.d_hi < 0].family, Tm[Tm.d_hi < 0].description)]
    acc["p_model_worse"] = [f"{a}: {b}" for a, b in zip(Tm[Tm.d_lo > 0].family, Tm[Tm.d_lo > 0].description)]
    _choice({"acceptance": acc})
    print(C.to_string())
    print(json.dumps(acc, indent=1))
    return C, acc


def best_weather_reference():
    """predict_best moves p_model's total by its NRL.com rain / wet-ground shift when a Weather line is given
    (validate_best part D: walk-forward fit on NRL 2021..Y-1, applied 2022-2026). The score-part baseline has no
    weather, so for the total family the fair reference on NRL games is the best model WITH that shift."""
    sys.path.insert(0, str(RL / "best"))
    import validate_best as VB
    g, F, V, _ = L.load()
    yr, day, pool = g.year.to_numpy(), g.day.to_numpy(), g.pool.to_numpy()
    m, t = F["m"].copy(), F["t"].copy()
    N = VB.nrlcom_frame(g)
    x = np.clip(np.nan_to_num(N.rain.to_numpy(), nan=0.0) + np.nan_to_num(N.wet_ground.to_numpy(), nan=0.0), 0, 1)
    has = (N.rain.notna() | N.wet_ground.notna()).to_numpy() & np.isfinite(m) & np.isfinite(t)
    rt = g.total.to_numpy(float) - t
    t2 = t.copy()
    for Y in range(2022, 2027):
        tr = has & (yr >= 2021) & (yr < Y)
        b = np.linalg.lstsq(np.column_stack([x[tr], np.ones(tr.sum())]), rt[tr], rcond=None)[0]
        te = has & (yr == Y)
        t2[te] = t[te] + b[0] * x[te]
    Z = dict(np.load(IPRIV / "score_final.npz"))
    msk = np.isfinite(m) & np.isfinite(t) & (pool == "NRL") & (yr >= 2022)
    a = L.losses(*L.probs2(m, t2, msk, years=range(2022, 2027)))
    b = L.losses(*L.probs2(Z["m"], Z["t"], msk, years=range(2022, 2027)))
    out = []
    for nm, sub in (("NRL 2022-2026, all games", msk), ("NRL 2022-2026, games with NRL.com weather", msk & has)):
        d, lo, hi = L.week_boot(a["lt"][sub], b["lt"][sub], day[sub])
        out.append(dict(source="score-model walk-forward (NRL)", family="PMODEL_LT_VS_BEST_WITH_WEATHER", served="p_model",
                        description=f"total thresholds against predict_best including its weather shift, {nm}",
                        part="test", rows=int(sub.sum()), games=int(sub.sum()), logloss_best=float(np.nanmean(a["lt"][sub])),
                        logloss_improved=float(np.nanmean(b["lt"][sub])), d_logloss=d, d_lo=lo, d_hi=hi))
    return out


# ------------------------------------------------------------------ player values against the Betfair price
def part_players_market():
    """Does the final-17 player-value change add to the Betfair handicap price? logit p = logit(p_market) + c * dS
    (dS in the market's home orientation), c fitted on development events (before 11 Aug 2024), at the 60-minute
    and 1-minute (closing) handicap line; test once. One candidate (registered with the score pieces)."""
    g, F, V, _ = L.load()
    Xf = features()
    T = market_events()
    P = pd.read_csv(L.PRIV / "best" / "market_states_private.csv")
    P = P[(P.family == "HANDICAP")].merge(T[["event_id", "g_index", "swap"]], on="event_id")
    d = Xf.dS.to_numpy(float)[P.g_index.astype(int)]
    nh = Xf.n_hist.to_numpy(float)[P.g_index.astype(int)]
    P["dS"] = np.where(P.swap.astype(bool), -d, d)
    P = P[np.isfinite(P.dS) & (nh >= 3) & np.isfinite(P.p_mkt)]
    rows = []
    for snap in (60, 1):
        S = P[P.snap == snap]
        dv, te = S[S.part == "dev"], S[S.part == "test"]
        lg = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))  # noqa: E731
        c = 0.0
        for _ in range(50):
            p = 1 / (1 + np.exp(-(lg(dv.p_mkt.to_numpy()) + c * dv.dS.to_numpy())))
            c -= ((p - dv.y) * dv.dS).sum() / ((p * (1 - p) * dv.dS ** 2).sum() + 1e-9)
        for part, Q in (("dev (in-sample)", dv), ("test", te)):
            pm = Q.p_mkt.to_numpy()
            pa = 1 / (1 + np.exp(-(lg(pm) + c * Q.dS.to_numpy())))
            dd, lo, hi = event_boot(_ll(pm, Q.y.to_numpy()), _ll(pa, Q.y.to_numpy()), Q.event_id.to_numpy())
            rows.append(dict(snap_min=snap, part=part, events=len(Q), coef_per_point=c,
                             logloss_market=float(_ll(pm, Q.y.to_numpy()).mean()),
                             logloss_market_plus_players=float(_ll(pa, Q.y.to_numpy()).mean()), d=dd, d_lo=lo, d_hi=hi))
    R = pd.DataFrame(rows)
    R.to_csv(RES / "improve_players_market.csv", index=False)
    print(R.to_string())
    _choice({"players_market": rows})
    return R


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd == "features":
        features(force=True)
    elif cmd == "score":
        part_score()
    elif cmd == "market":
        part_market()
    elif cmd == "market_rows":                      # python validate_improved.py market_rows improved 0.8,0.85
        market_compute(sys.argv[2], [float(x) for x in sys.argv[3].split(",")])
    elif cmd == "compare":
        part_compare()
    elif cmd == "players_market":
        part_players_market()
    elif cmd == "params":
        import build_params
        build_params.main()
    elif cmd == "consistency":
        import build_params
        build_params.consistency()
    elif cmd == "all":
        features(force=True)
        part_score()
        part_market()
        import build_params
        build_params.main()
        part_compare()
        build_params.consistency()
        part_players_market()
