"""Out-of-time checks for the best rugby league model (predict_best.py), 18 December 2026.

    python validate_best.py market      # part A: Betfair NRL/NRLW 2021-2026, what to do with and without prices
    python validate_best.py info        # part B: score-model information ablations on the 2016-2026 walk-forward
    python validate_best.py lineups     # part C: team lists and referee (RLP match pages, lineups.py), NRL 2014-2026
    python validate_best.py weather     # part D: weather / ground (NRL.com match centre, nrlcom.py), NRL 2021-2026
    python validate_best.py consistency # predict_best itself reproduces the validation rows
    python validate_best.py params      # writes params_best.json from the frozen choices of A-D
    python build_requirements.py        # (separate script) REQUIREMENTS.md and requirements.json from results/
    python validate_best.py all

Part A uses the market split of market/REPORT_MARKET.md: development = Betfair events before 11 Aug 2024, test =
11 Aug 2024 to the end of NRL 2026. Every choice (which candidate to use in each information state, any fitted
weight) is made on development; the test years are reported once. The score-model probabilities are the walk-forward
fold predictions (settings from earlier years, team state from earlier days), so nothing in A sees its own result.

Part B and C use the score model's walk-forward fold forecasts for 2016-2026 (validate.py), the same games and
metrics as REPORT.md section 4. A residual adjustment for year Y is fitted on years before Y only.

Outputs (aggregates only): results/best_market.csv, best_altlines.csv, best_ablation.csv, best_lineups.csv,
best_lineups_market.csv, best_weather.csv, best_rules.csv, best_consistency.csv, best_choice.json. Private per-event rows: ~/sports_private_data/model_boost_2026_12_17/rugby_league/best/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RL = HERE.parent
sys.path.insert(0, str(RL))
sys.path.insert(0, str(RL / "market"))
sys.path.insert(0, str(RL.parents[2]))
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league"
BPRIV = PRIV / "best"
RES = HERE / "results"
SPLIT = "2024-08-11"
SEED = 20261218

import predict_best as PB  # noqa: E402


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def br(p, y):
    return (np.asarray(p, float) - y) ** 2


def boot_diff(a, b, n=4000, seed=SEED):
    """95% interval of mean(a - b) resampling events."""
    d = np.asarray(a, float) - np.asarray(b, float)
    rng = np.random.default_rng(seed)
    k = rng.integers(0, len(d), (n, len(d)))
    m = d[k].mean(1)
    return float(d.mean()), float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_shrink(pm, y):
    """logit p = c + b * logit(p_model) by Newton (no penalty)."""
    X = np.column_stack([np.ones(len(pm)), logit(pm)])
    w = np.zeros(2)
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ w))
        g = X.T @ (p - y)
        H = (X * (p * (1 - p))[:, None]).T @ X + 1e-9 * np.eye(2)
        s = np.linalg.solve(H, g)
        w -= s
        if np.abs(s).max() < 1e-10:
            break
    return w


# ------------------------------------------------------------------ part A: market states (Betfair)
class Dist:
    """Walk-forward distribution machinery per (season, pool), as in market.model_pmfs (settings from earlier years)."""

    def __init__(self):
        import closing as C
        g, F, V, model = C.model_frame()
        self.g, self.F, self.V, self.model = g, F, V, model
        self.cache = {}

    def settings(self, Y):
        if Y not in self.cache:
            self.cache[Y] = self.V.dist_settings(self.g, self.F["m"], self.F["t"], Y)
        return self.cache[Y]

    def margin(self, Y, pool, mu_m, mu_t):
        st, lumps = self.settings(Y)
        s = st[pool]
        sdm, _ = self.V.sd_for(s, np.array([mu_m]), np.array([mu_t]), None)
        lm, _ = lumps["W" if pool in self.V.WOMEN else "M"]
        return self.model.pmf(np.array([mu_m]), np.ravel(sdm), self.model.MGRID, lm)[0]

    def total(self, Y, pool, mu_m, mu_t):
        st, lumps = self.settings(Y)
        s = st[pool]
        sdm, sdt = self.V.sd_for(s, np.array([mu_m]), np.array([mu_t]), None)
        Pm = self.margin(Y, pool, mu_m, mu_t)
        return self.V.mixture_totals(Pm[None, :], [mu_m], [mu_t], np.ravel(sdm), np.ravel(sdt), s)[0]


def market_rows():
    T = pd.read_csv(PRIV / "market" / "events_private.csv")
    Z = np.load(PRIV / "market" / "pmfs_private.npz")
    PM, PT, MG, TG = Z["PM"].astype(float), Z["PT"].astype(float), Z["MGRID"], Z["TGRID"]
    D = Dist()
    assert np.allclose(D.settings(2023)[1]["M"][0], D.settings(2023)[1]["M"][0][::-1]), "margin lumps not symmetric"
    rows, alt = [], []
    for k, r in enumerate(T.itertuples()):
        Y, pool = int(r.season), r.pool
        part = "dev" if r.date < SPLIT else "test"
        mm, mt = float(r.model_m), float(r.model_t)
        am, at = float(r.actual_margin), float(r.actual_total)
        dm = lambda mu: D.margin(Y, pool, mu, mt)          # noqa: E731
        dt_ = lambda mu, m0=mm: D.total(Y, pool, m0, mu)    # noqa: E731
        base = dict(event_id=r.event_id, date=r.date, season=Y, comp=r.comp, part=part)
        # ---- handicap at the 1-minute (closing) line and at the 60-minute line
        for t in (1, 60):
            L, pf = getattr(r, f"hc_line_{t}"), getattr(r, f"hc_fair_p_home_{t}")
            if np.isfinite(L) and np.isfinite(pf) and am + L != 0:
                y = float(am + L > 0)
                rec = dict(base, family="HANDICAP", snap=t, line=L, y=y,
                           p_model=PB.decided(PM[k], MG, "HANDICAP", "HOME", L), p_mkt=pf, p_half=0.5)
                if t == 1 and np.isfinite(r.hc_line_60) and np.isfinite(r.hc_fair_p_home_60):
                    mu60 = PB.implied_mu(dm, MG, "HANDICAP", r.hc_line_60, r.hc_fair_p_home_60, -90, 90)
                    rec["p_open_implied"] = PB.decided(dm(mu60), MG, "HANDICAP", "HOME", L)
                    rec["move"] = -(r.hc_fair_line_1 - r.hc_fair_line_60)
                rows.append(rec)
        # ---- totals
        for t in (1, 60):
            L, pf = getattr(r, f"tot_line_{t}"), getattr(r, f"tot_fair_p_over_{t}")
            if np.isfinite(L) and np.isfinite(pf) and at != L:
                y = float(at > L)
                rec = dict(base, family="TOTAL", snap=t, line=L, y=y,
                           p_model=PB.decided(PT[k], TG, "TOTAL", "OVER", L), p_mkt=pf, p_half=0.5)
                if t == 1 and np.isfinite(r.tot_line_60) and np.isfinite(r.tot_fair_p_over_60):
                    mu60 = PB.implied_mu(dt_, TG, "TOTAL", r.tot_line_60, r.tot_fair_p_over_60, 5, 160)
                    rec["p_open_implied"] = PB.decided(dt_(mu60), TG, "TOTAL", "OVER", L)
                rows.append(rec)
        # ---- head to head (home win; draws left out), with handicap-line information
        if am != 0:
            y = float(am > 0)
            rec = dict(base, family="WINNER", snap=1, line=0.0, y=y,
                       p_model=PB.decided(PM[k], MG, "WINNER", "HOME", 0.0),
                       p_mkt=r.h2h_fair_home_1 if np.isfinite(r.h2h_fair_home_1) else np.nan, p_half=np.nan)
            if np.isfinite(r.hc_line_1) and np.isfinite(r.hc_fair_p_home_1):
                mu_c = PB.implied_mu(dm, MG, "HANDICAP", r.hc_line_1, r.hc_fair_p_home_1, -90, 90)
                mu_a = PB.implied_mu(dm, MG, "HANDICAP", r.hc_line_1, 0.5, -90, 90)
                rec["p_hc_price"] = PB.decided(dm(mu_c), MG, "WINNER", "HOME", 0.0)
                rec["p_line_centred"] = PB.decided(dm(mu_a), MG, "WINNER", "HOME", 0.0)
                rec["mu_line"], rec["mu_model"] = mu_a, mm
                for w in (0.25, 0.5, 0.75, 0.9):
                    rec[f"p_mean_{w}"] = PB.decided(dm(w * mu_a + (1 - w) * mm), MG, "WINNER", "HOME", 0.0)
            rows.append(rec)
        # ---- alternate lines: the request's line differs from the line the price is for
        if np.isfinite(r.hc_line_1) and np.isfinite(r.hc_fair_p_home_1):
            mu_c = PB.implied_mu(dm, MG, "HANDICAP", r.hc_line_1, r.hc_fair_p_home_1, -90, 90)
            Pc = dm(mu_c)
            for d in (-6, -4, -2, -1, 1, 2, 4, 6):
                L2 = r.hc_line_1 + d
                if am + L2 == 0:
                    continue
                alt.append(dict(base, family="HANDICAP", d=d, y=float(am + L2 > 0),
                                p_model=PB.decided(PM[k], MG, "HANDICAP", "HOME", L2),
                                p_market_implied=PB.decided(Pc, MG, "HANDICAP", "HOME", L2), p_half=0.5))
        if np.isfinite(r.tot_line_1) and np.isfinite(r.tot_fair_p_over_1):
            mu_c = PB.implied_mu(dt_, TG, "TOTAL", r.tot_line_1, r.tot_fair_p_over_1, 5, 160)
            Pc = dt_(mu_c)
            for d in (-6, -4, -2, -1, 1, 2, 4, 6):
                L2 = r.tot_line_1 + d
                if at == L2:
                    continue
                alt.append(dict(base, family="TOTAL", d=d, y=float(at > L2),
                                p_model=PB.decided(PT[k], TG, "TOTAL", "OVER", L2),
                                p_market_implied=PB.decided(Pc, TG, "TOTAL", "OVER", L2), p_half=0.5))
    R, A = pd.DataFrame(rows), pd.DataFrame(alt)
    BPRIV.mkdir(parents=True, exist_ok=True)
    R.to_csv(BPRIV / "market_states_private.csv", index=False)
    A.to_csv(BPRIV / "altlines_private.csv", index=False)
    return R, A


def summarise_market(R, A):
    out, choice = [], {}

    def add(state, fam, snap, part, name, p, y, ref=None, ref_name=""):
        ok = np.isfinite(p) & np.isfinite(y)
        rec = dict(state=state, family=fam, snap=snap, part=part, candidate=name, n=int(ok.sum()),
                   logloss=float(ll(p[ok], y[ok]).mean()) if ok.any() else np.nan,
                   brier=float(br(p[ok], y[ok]).mean()) if ok.any() else np.nan)
        if ref is not None and ok.any():
            ok2 = ok & np.isfinite(ref)
            d, lo, hi = boot_diff(ll(p[ok2], y[ok2]), ll(ref[ok2], y[ok2]))
            rec.update(vs=ref_name, d_logloss=d, d_lo=lo, d_hi=hi)
        out.append(rec)
        return rec

    # 1. no price, contract at the market's line: score model vs 0.5 vs shrink (fitted on development)
    for fam in ("HANDICAP", "TOTAL"):
        S = R[(R.family == fam) & (R.snap == 1)]
        dv, te = S[S.part == "dev"], S[S.part == "test"]
        w = fit_shrink(dv.p_model.to_numpy(), dv.y.to_numpy())
        res = {}
        for part, P in (("dev", dv), ("test", te)):
            y = P.y.to_numpy()
            half = np.full(len(P), 0.5)
            shrink = 1 / (1 + np.exp(-(w[0] + w[1] * logit(P.p_model.to_numpy()))))
            for name, p in (("score model", P.p_model.to_numpy()), ("0.5 at the line", half),
                            ("shrink (dev fit)", shrink)):
                res[(part, name)] = add("no price, line = market line", fam, 1, part, name, p, y, half, "0.5 at the line")
        best = min(("score model", "0.5 at the line", "shrink (dev fit)"), key=lambda n: res[("dev", n)]["logloss"])
        choice[f"no_price_{fam}"] = dict(choice=best, shrink=[float(w[0]), float(w[1])],
                                         dev={n: res[("dev", n)]["logloss"] for n in ("score model", "0.5 at the line",
                                                                                     "shrink (dev fit)")},
                                         test={n: res[("test", n)]["logloss"] for n in ("score model", "0.5 at the line",
                                                                                       "shrink (dev fit)")})
    # 2. price at the line: market's de-margined p vs score model vs 0.5
    for fam in ("HANDICAP", "TOTAL"):
        S = R[(R.family == fam) & (R.snap == 1)]
        for part in ("dev", "test"):
            P = S[S.part == part]
            y = P.y.to_numpy()
            mk = P.p_mkt.to_numpy()
            for name, p in (("market price", mk), ("score model", P.p_model.to_numpy()),
                            ("0.5 at the line", np.full(len(P), 0.5))):
                add("price at the line (close)", fam, 1, part, name, p, y, mk, "market price")
    # 3. opening price only (60 minutes): at its own line, and carried to the closing line
    for fam in ("HANDICAP", "TOTAL"):
        S = R[(R.family == fam) & (R.snap == 60)]
        for part in ("dev", "test"):
            P = S[S.part == part]
            y = P.y.to_numpy()
            mk = P.p_mkt.to_numpy()
            for name, p in (("opening price", mk), ("score model", P.p_model.to_numpy()),
                            ("0.5 at the line", np.full(len(P), 0.5))):
                add("opening price (60 min) at its line", fam, 60, part, name, p, y, mk, "opening price")
        S = R[(R.family == fam) & (R.snap == 1) & R.p_open_implied.notna()]
        for part in ("dev", "test"):
            P = S[S.part == part]
            y = P.y.to_numpy()
            half = np.full(len(P), 0.5)
            for name, p in (("opening-implied at the close line", P.p_open_implied.to_numpy()),
                            ("0.5 at the line", half), ("score model", P.p_model.to_numpy()),
                            ("closing price", P.p_mkt.to_numpy())):
                add("request line = close line, only an opening price", fam, 1, part, name, p, y, half, "0.5 at the line")
    # 4. head to head
    S = R[R.family == "WINNER"]
    dv = S[(S.part == "dev") & S.p_line_centred.notna()]
    wbest = min((0.25, 0.5, 0.75, 0.9), key=lambda w: ll(dv[f"p_mean_{w}"], dv.y).mean())
    res = {}
    for part in ("dev", "test"):
        P = S[(S.part == part) & S.p_line_centred.notna()]
        y = P.y.to_numpy()
        lc = P.p_line_centred.to_numpy()
        for name, p in (("score model", P.p_model.to_numpy()), ("read off the handicap line (50:50)", lc),
                        (f"mean blend w={wbest} (dev fit)", P[f"p_mean_{wbest}"].to_numpy()),
                        ("read off the handicap price", P.p_hc_price.to_numpy()),
                        ("head-to-head price", P.p_mkt.to_numpy())):
            res[(part, name)] = add("head to head", "WINNER", 1, part, name, p, y, lc, "read off the handicap line (50:50)")
    cands = ("score model", "read off the handicap line (50:50)", f"mean blend w={wbest} (dev fit)")
    best = min(cands, key=lambda n: res[("dev", n)]["logloss"])
    choice["no_price_WINNER"] = dict(choice=best, w=wbest, dev={n: res[("dev", n)]["logloss"] for n in cands},
                                     test={n: res[("test", n)]["logloss"] for n in cands})
    pe = ("read off the handicap price", "head-to-head price")
    choice["price_WINNER"] = dict(dev={n: res[("dev", n)]["logloss"] for n in pe},
                                  test={n: res[("test", n)]["logloss"] for n in pe})
    M = pd.DataFrame(out)
    # 5. alternate lines
    alt = []
    for fam in ("HANDICAP", "TOTAL"):
        for part in ("dev", "test", "all"):
            for dd in (None, 1, 2, 4, 6):
                P = A[(A.family == fam) & ((A.part == part) if part != "all" else True)]
                if dd is not None:
                    P = P[P.d.abs() == dd]
                y = P.y.to_numpy()
                mi = P.p_market_implied.to_numpy()
                for name, p in (("market-implied distribution", mi), ("score model", P.p_model.to_numpy()),
                                ("0.5 at the request line", P.p_half.to_numpy())):
                    d, lo, hi = boot_diff(ll(p, y), ll(mi, y))
                    alt.append(dict(family=fam, part=part, abs_shift=dd if dd else "all", candidate=name, n=len(P),
                                    logloss=float(ll(p, y).mean()), brier=float(br(p, y).mean()),
                                    d_vs_market_implied=d, d_lo=lo, d_hi=hi))
    AL = pd.DataFrame(alt)
    return M, AL, choice


def rule_h2h_vs_handicap(R):
    """R11 (registered here, 18 Dec 2026, before its test years were looked at): the head-to-head price against the
    probability read off the handicap price. Back the head-to-head side whose expected return after 5% exchange
    commission exceeds a threshold chosen on development (0, 0.02, 0.05, 0.08; at least 30 bets, return > 0).
    Prices: Betfair best back 1 minute before the start. Return per 1 unit staked; game bootstrap."""
    T = pd.read_csv(PRIV / "market" / "events_private.csv")[["event_id", "h2h_price_home_1", "h2h_price_away_1"]]
    W = R[(R.family == "WINNER") & R.p_hc_price.notna()].merge(T, on="event_id")
    W = W[W.h2h_price_home_1.gt(1) & W.h2h_price_away_1.gt(1)].copy()
    q = W.p_hc_price.to_numpy()
    ph, pa = W.h2h_price_home_1.to_numpy(), W.h2h_price_away_1.to_numpy()
    ev_h = q * (ph - 1) * 0.95 - (1 - q)
    ev_a = (1 - q) * (pa - 1) * 0.95 - q
    W["side"] = np.where(ev_h >= ev_a, "HOME", "AWAY")
    W["ev"] = np.maximum(ev_h, ev_a)
    W["ret"] = np.where(W.side == "HOME", np.where(W.y == 1, (ph - 1) * 0.95, -1.0), np.where(W.y == 0, (pa - 1) * 0.95, -1.0))
    W["dog"] = np.where(W.side == "HOME", ph > pa, pa > ph)
    rows, best = [], None
    for thr in (0.0, 0.02, 0.05, 0.08):
        for part in ("dev", "test"):
            B = W[(W.part == part) & (W.ev > thr)]
            r = B.ret.to_numpy()
            if len(r):
                rng = np.random.default_rng(SEED)
                bs = r[rng.integers(0, len(r), (20000, len(r)))].mean(1)
                lo, hi = float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))
            else:
                lo = hi = np.nan
            rows.append(dict(rule="R11 head-to-head price vs handicap-implied", thr=thr, part=part, bets=len(r),
                             hit=float((r > 0).mean()) if len(r) else np.nan, share_underdog=float(B.dog.mean()) if len(r) else np.nan,
                             ret=float(r.mean()) if len(r) else np.nan, lo=lo, hi=hi))
        dv = rows[-2]
        if dv["bets"] >= 30 and dv["ret"] > 0 and (best is None or dv["ret"] > best[1]):
            best = (thr, dv["ret"])
    Rr = pd.DataFrame(rows)
    Rr["chosen_on_dev"] = Rr.thr.eq(best[0]) if best else False
    return Rr, (best[0] if best else None)


def part_a():
    cache = BPRIV / "market_states_private.csv"
    if cache.exists() and (BPRIV / "altlines_private.csv").exists():
        R, A = pd.read_csv(cache), pd.read_csv(BPRIV / "altlines_private.csv")
    else:
        R, A = market_rows()
    M, AL, choice = summarise_market(R, A)
    RES.mkdir(exist_ok=True)
    M.to_csv(RES / "best_market.csv", index=False)
    AL.to_csv(RES / "best_altlines.csv", index=False)
    Rr, thr = rule_h2h_vs_handicap(R)
    Rr.to_csv(RES / "best_rules.csv", index=False)
    print(Rr.to_string())
    choice["R11"] = dict(threshold=thr, test=Rr[(Rr.thr == thr) & (Rr.part == "test")].to_dict("records") if thr is not None
                         else "no threshold had a positive development return with 30+ bets: rule not frozen")
    _merge_choice({"market": choice})
    print(M.to_string())
    print(AL[AL.abs_shift == "all"].to_string())
    print(json.dumps(choice, indent=1))


# ------------------------------------------------------------------ part B: score-model information ablations
def _walk():
    import model
    import validate as V
    g = model.load_table()
    V.set_nmin(g)
    F = dict(np.load(PRIV / "search" / "final_forecasts.npz"))
    return g, F, V, model


def _eval(g, V, m, t, mask, name, info, ref=None):
    """Margin/total threshold log loss and winner Brier on `mask` (probs re-derived with widths from earlier years)."""
    PM, PT, TK, LL, _, _ = V.probs(g, m, t, ix_only=mask)
    mm, tt = g.margin.to_numpy(float), g.total.to_numpy(float)
    ym = (mm[:, None] > V.MARGIN_K[None, :]).astype(float)
    yt = (tt[:, None] > TK).astype(float)
    llm, _ = V.scores(PM, ym)
    llt, _ = V.scores(PT, yt)
    j0 = list(V.MARGIN_K).index(0.0)
    brw = (PM[:, j0] - ym[:, j0]) ** 2
    lm, lt = llm.mean(1), llt.mean(1)
    rec = dict(info=info, candidate=name, games=int(mask.sum()), margin_mae=float(np.abs(mm - m)[mask].mean()),
               total_mae=float(np.abs(tt - t)[mask].mean()), margin_logloss=float(lm[mask].mean()),
               total_logloss=float(lt[mask].mean()), winner_brier=float(brw[mask].mean()))
    if ref is not None:
        day = g.day.to_numpy()[mask]
        for k, a, b in (("margin", ref["lm"], lm), ("total", ref["lt"], lt)):
            d, lo, hi = V.bootstrap_delta(a[mask], b[mask], day)
            rec.update({f"d_{k}_logloss": d, f"d_{k}_lo": lo, f"d_{k}_hi": hi})
    return rec, dict(lm=lm, lt=lt)


def _home_deltas():
    """Home edge the committed model adds (mu_m with home_flag 1 minus 0), and the finals reduction, per pool/group."""
    B = PB._base()
    st = B._load_committed()
    out = {}
    for pool, grp, comp in (("NRL", "NRL", "NRL"), ("INTL", "INTL", "Test"), ("ORIGIN", "ORIGIN", "State of Origin"),
                            ("UK", "SL", "Super League"), ("NSW_CUP", "NSW_CUP", "NSW Cup"), ("QLD_CUP", "QLD_CUP", "QLD Cup"),
                            ("NRLW", "NRLW", "NRLW"), ("W_INTL", "W_INTL", "Women's Test"), ("W_ORIGIN", "W_ORIGIN", "Women's Origin")):
        tm = [k for k, _, _ in st["teams"].get(pool, [])][:2]
        if len(tm) < 2:
            continue
        day = st["last_day"]
        f1 = B.forecast(pool, grp, tm[0], tm[1], day, 1.0, False, st)["mu_m"]
        f0 = B.forecast(pool, grp, tm[0], tm[1], day, 0.0, False, st)["mu_m"]
        ff = B.forecast(pool, grp, tm[0], tm[1], day, 1.0, True, st)["mu_m"]
        out[pool] = dict(home=f1 - f0, final_cut=f1 - ff)
    return out


def rest_days(g):
    last, rh, ra = {}, np.full(len(g), np.nan), np.full(len(g), np.nan)
    for i, (d, h, a) in enumerate(zip(g.day.to_numpy(), g.home.to_numpy(), g.away.to_numpy())):
        rh[i] = d - last[h] if h in last else np.nan
        ra[i] = d - last[a] if a in last else np.nan
        last[h] = d
        last[a] = d
    return rh, ra


def part_b():
    g, F, V, model = _walk()
    yr = g.year.to_numpy()
    m, t = F["m"].copy(), F["t"].copy()
    ok = np.isfinite(m) & np.isfinite(t) & (yr >= 2016)
    pool = g.pool.to_numpy()
    hf = g.home_flag.to_numpy()
    fin = g.is_final.to_numpy(bool)
    D = _home_deltas()
    rows = []
    # (1) Venue: neutral games. Without the "(neutral)" information the model would give the full home edge.
    msk = ok & (hf == 0)
    base, ref = _eval(g, V, m, t, msk, "neutral flag used (as validated)", "venue (neutral)")
    m2 = m.copy()
    for p, d in D.items():
        m2[msk & (pool == p)] += d["home"]
    alt, _ = _eval(g, V, m2, t, msk, "neutral ignored: full home edge", "venue (neutral)", ref)
    base.update({"note": "home edge added when ignored: " + ", ".join(f"{p} {d['home']:+.1f}" for p, d in D.items())})
    rows += [base, alt]
    # (2) Round: finals (reduced home edge) - finals and Magic Round with a nominal home team
    msk = ok & fin & (hf == 1)
    base, ref = _eval(g, V, m, t, msk, "finals flag used (as validated)", "round (finals)")
    m2 = m.copy()
    for p, d in D.items():
        m2[msk & (pool == p)] += d["final_cut"]
    alt, _ = _eval(g, V, m2, t, msk, "finals ignored: full home edge", "round (finals)", ref)
    rows += [base, alt]
    # (3) Rest: walk-forward residual regression (fitted on 2010..Y-1, applied to Y)
    rh, ra = rest_days(g)
    rhc, rac = np.clip(np.nan_to_num(rh, nan=14), 3, 14), np.clip(np.nan_to_num(ra, nan=14), 3, 14)
    x1 = (rhc - rac) / 7.0
    x2 = (rhc <= 5).astype(float) - (rac <= 5).astype(float)
    x3 = ((rhc <= 5) | (rac <= 5)).astype(float)
    men = np.isin(pool, ["NRL", "UK", "NSW_CUP", "QLD_CUP", "NRLW"])
    m3, t3 = m.copy(), t.copy()
    coefs = []
    for Y in range(2016, 2027):
        tr = np.isfinite(m) & np.isfinite(t) & (yr >= 2010) & (yr < Y) & men
        X = np.column_stack([x1, x2])[tr]
        b = np.linalg.lstsq(np.column_stack([X, np.ones(len(X))]), (g.margin.to_numpy(float) - m)[tr], rcond=None)[0]
        bt = np.linalg.lstsq(np.column_stack([x3[tr], np.ones(tr.sum())]), (g.total.to_numpy(float) - t)[tr], rcond=None)[0]
        te = (yr == Y) & men
        m3[te] = m[te] + b[0] * x1[te] + b[1] * x2[te]
        t3[te] = t[te] + bt[0] * x3[te]
        coefs.append(dict(year=Y, rest_per_week=b[0], short_turn=b[1], total_short=bt[0]))
    msk = ok & men
    base, ref = _eval(g, V, m, t, msk, "score model (rest not used)", "rest")
    alt, _ = _eval(g, V, m3, t3, msk, "with rest adjustment (walk-forward)", "rest", ref)
    alt["note"] = "coefficients 2026: " + json.dumps({k: round(v, 3) for k, v in coefs[-1].items() if k != "year"})
    rows += [base, alt]
    A = pd.DataFrame(rows)
    A.to_csv(RES / "best_ablation.csv", index=False)
    print(A.to_string())
    _merge_choice({"info": dict(home_deltas=D, rest_coefs=coefs)})


# ------------------------------------------------------------------ part C: team lists (RLP match pages)
LFEATS = {"out": ["d_out"], "out+spine": ["d_out", "d_spine"], "all": ["d_out", "d_spine", "d_new_spine", "d_exp"]}


def lineup_frame(g):
    Fl = pd.read_csv(BPRIV / "lineup_features_private.csv", dtype={"match_id": str})
    Fl = Fl.dropna(subset=["home_out_reg", "away_out_reg"])
    Fl = Fl[(Fl.home_n_hist >= 3) & (Fl.away_n_hist >= 3)]
    Fl["d_out"] = Fl.home_out_reg - Fl.away_out_reg
    Fl["s_out"] = Fl.home_out_reg + Fl.away_out_reg
    Fl["d_spine"] = Fl.home_out_spine - Fl.away_out_spine
    Fl["d_new_spine"] = Fl.home_new_spine - Fl.away_new_spine
    Fl["d_exp"] = (Fl.home_exp17 - Fl.away_exp17) / 50.0
    idx = pd.Series(np.arange(len(g)), index=g.match_id.astype(str))
    Fl = Fl[Fl.match_id.isin(idx.index)]
    X = pd.DataFrame(np.nan, index=np.arange(len(g)), columns=["d_out", "s_out", "d_spine", "d_new_spine", "d_exp"])
    X.loc[idx[Fl.match_id].to_numpy(), X.columns] = Fl[X.columns].to_numpy()
    return X


def part_c(first_fit=2015, first_test=2017):
    g, F, V, model = _walk()
    yr = g.year.to_numpy()
    m, t = F["m"].copy(), F["t"].copy()
    X = lineup_frame(g)
    has = X.d_out.notna().to_numpy() & np.isfinite(m) & np.isfinite(t) & (g.pool.to_numpy() == "NRL")
    print("NRL games with team-list features by year:", pd.Series(yr[has]).value_counts().sort_index().to_dict())
    rm, rt = g.margin.to_numpy(float) - m, g.total.to_numpy(float) - t
    rows, coefs = [], {}
    adj = {}
    for name, cols in LFEATS.items():
        m2, t2 = m.copy(), t.copy()
        cs = []
        for Y in range(first_test, 2027):
            tr = has & (yr >= first_fit) & (yr < Y)
            te = has & (yr == Y)
            if tr.sum() < 150 or not te.any():
                continue
            A = np.column_stack([X[cols].to_numpy()[tr], np.ones(tr.sum())])
            b = np.linalg.lstsq(A, rm[tr], rcond=None)[0]
            bt = np.linalg.lstsq(np.column_stack([X.s_out.to_numpy()[tr], np.ones(tr.sum())]), rt[tr], rcond=None)[0]
            m2[te] = m[te] + X[cols].to_numpy()[te] @ b[:-1]
            t2[te] = t[te] + bt[0] * X.s_out.to_numpy()[te]
            cs.append(dict(year=Y, n_fit=int(tr.sum()), **{c: float(v) for c, v in zip(cols, b[:-1])}, total_s_out=float(bt[0])))
        coefs[name] = cs
        adj[name] = (m2, t2)
    for part, lo, hi in (("dev 2017-2022", first_test, 2022), ("test 2023-2026", 2023, 2026), ("all", first_test, 2026)):
        msk = has & (yr >= lo) & (yr <= hi)
        base, ref = _eval(g, V, m, t, msk, "score model", "team lists")
        base["part"] = part
        rows.append(base)
        for name in LFEATS:
            r, _ = _eval(g, V, adj[name][0], adj[name][1], msk, f"+ team lists ({name}), walk-forward", "team lists", ref)
            r["part"] = part
            rows.append(r)
    Lr = pd.DataFrame(rows)
    Lr.to_csv(RES / "best_lineups.csv", index=False)
    print(Lr.to_string())
    # dev choice (2017-2022): the variant with the lowest margin log loss, if it beats the score model by >= 0.001
    dv = Lr[Lr.part == "dev 2017-2022"]
    b0 = float(dv[dv.candidate == "score model"].margin_logloss.iloc[0])
    cand = dv[dv.candidate != "score model"].sort_values("margin_logloss").iloc[0]
    chosen = cand.candidate if b0 - cand.margin_logloss >= 0.001 else None
    te = Lr[Lr.part == "test 2023-2026"]
    test_ok = None
    if chosen:
        test_ok = bool(te[te.candidate == chosen].margin_logloss.iloc[0] <= te[te.candidate == "score model"].margin_logloss.iloc[0])
    name = chosen.split("(")[1].split(")")[0] if chosen else None
    # deployment coefficients: fitted on all seasons with features (2015-2026), for the chosen variant
    dep = None
    if name:
        tr = has & (yr >= first_fit)
        cols = LFEATS[name]
        b = np.linalg.lstsq(np.column_stack([X[cols].to_numpy()[tr], np.ones(tr.sum())]), rm[tr], rcond=None)[0]
        dep = {c: float(v) for c, v in zip(cols, b[:-1])}
    _merge_choice({"lineups": dict(dev_choice=chosen, test_no_worse=test_ok, coefs=coefs, deploy=dep)})
    # referee (same pages): walk-forward shrunken mean of each referee's earlier total residuals (k = 30 games)
    M = pd.read_csv(BPRIV / "lineup_pages_private.csv", dtype={"match_id": str})
    M["ref"] = M.referee.fillna("").str.replace(r"\s*\(.*\)", "", regex=True).str.strip()
    rmap = dict(zip(M.match_id, M.ref))
    ref = np.array([rmap.get(str(x), "") for x in g.match_id])
    t3 = t.copy()
    for Y in range(first_test, 2027):
        tr = has & (yr >= first_fit) & (yr < Y) & (ref != "")
        dfr = pd.DataFrame(dict(r=ref[tr], e=rt[tr])).groupby("r").e.agg(["sum", "count"])
        eff = (dfr["sum"] / (dfr["count"] + 30.0)).to_dict()
        te = has & (yr == Y)
        t3[te] = t[te] + np.array([eff.get(x, 0.0) for x in ref[te]])
    for part, lo, hi in (("dev 2017-2022", first_test, 2022), ("test 2023-2026", 2023, 2026)):
        msk = has & (yr >= lo) & (yr <= hi) & (ref != "")
        base, refl = _eval(g, V, m, t, msk, "score model", "referee")
        r, _ = _eval(g, V, m, t3, msk, "+ referee total effect (walk-forward, shrunk)", "referee", refl)
        base["part"] = r["part"] = part
        rows += [base, r]
    Lr = pd.DataFrame(rows)
    Lr.to_csv(RES / "best_lineups.csv", index=False)
    print(Lr.tail(4).to_string())
    np.savez_compressed(BPRIV / "lineup_adjusted_forecasts.npz", **{f"{k}_m": v[0] for k, v in adj.items()},
                        **{f"{k}_t": v[1] for k, v in adj.items()})
    return Lr


def part_c_market():
    """Do team lists add to the Betfair price? logit p = logit(p_market) + c * d_out, c fitted on development
    (events before 11 Aug 2024), at the 60-minute and the 1-minute line; test years once."""
    g, F, V, model = _walk()
    X = lineup_frame(g)
    T = pd.read_csv(PRIV / "market" / "events_private.csv")[["event_id", "g_index", "swap"]]
    R = pd.read_csv(BPRIV / "market_states_private.csv")
    R = R[R.family.isin(["HANDICAP", "WINNER"])].merge(T, on="event_id")
    d = X.d_out.to_numpy()[R.g_index.astype(int)]
    R["d_out"] = np.where(R.swap, -d, d)
    R = R[np.isfinite(R.d_out) & np.isfinite(R.p_mkt)]
    rows = []
    for fam, snap in (("HANDICAP", 60), ("HANDICAP", 1), ("WINNER", 1)):
        S = R[(R.family == fam) & (R.snap == snap)]
        dv, te = S[S.part == "dev"], S[S.part == "test"]
        off = logit(dv.p_mkt)
        c = 0.0
        for _ in range(50):
            p = 1 / (1 + np.exp(-(off + c * dv.d_out)))
            gr = ((p - dv.y) * dv.d_out).sum()
            h = (p * (1 - p) * dv.d_out ** 2).sum() + 1e-9
            c -= gr / h
        for part, P in (("dev (in-sample)", dv), ("test", te)):
            pm = P.p_mkt.to_numpy()
            pa = 1 / (1 + np.exp(-(logit(pm) + c * P.d_out.to_numpy())))
            dd, lo, hi = boot_diff(ll(pa, P.y), ll(pm, P.y))
            rows.append(dict(family=fam, snap_min=snap, part=part, n=len(P), coef_per_regular=c,
                             logloss_market=float(ll(pm, P.y).mean()), logloss_market_plus_lists=float(ll(pa, P.y).mean()),
                             d=dd, d_lo=lo, d_hi=hi))
    Q = pd.DataFrame(rows)
    Q.to_csv(RES / "best_lineups_market.csv", index=False)
    print(Q.to_string())
    _merge_choice({"lineups_market": rows})


def consistency(n=12):
    """predict_best itself (owner request text, as_of the day before) against the validation rows for random test
    events: the head-to-head read off the request's handicap line, and the handicap/total at a priced line."""
    from datetime import date, timedelta
    from ml.one_chat_ops import contracts_for, parse_message
    T = pd.read_csv(PRIV / "market" / "events_private.csv")
    R = pd.read_csv(BPRIV / "market_states_private.csv")
    W = R[(R.family == "WINNER") & (R.part == "test") & R.p_line_centred.notna()].sample(n, random_state=3)
    rows = []
    for w in W.itertuples():
        e = T[T.event_id == w.event_id].iloc[0]
        d = date.fromisoformat(e.date)
        hl = float(e.hc_line_1)
        comp = "NRLW" if e.comp == "NRLW" else "NRL"
        txt = (f"Upcoming Rugby League Game: {e.bf_home} vs {e.bf_away}, {comp},\n"
               f"Estimated Game Time Start: {d.day} {d.strftime('%B %Y')}, 7:35 PM AEDT\n\n"
               f"{e.bf_home} {hl:+g}\n{e.bf_away} {-hl:+g}\n{e.bf_home} ML\n{e.bf_away} ML\n")
        g = parse_message(txt)
        out = PB.predict(g, contracts_for(g), as_of=(d - timedelta(days=1)).isoformat())
        r = next(x for x in out if x["family"] == "WINNER" and x["side"] == "HOME")
        p = r["p"] / (1 - r["p_push"])
        rows.append(dict(event_id=w.event_id, date=e.date, predict_best=p, validation=w.p_line_centred,
                         diff=p - w.p_line_centred))
    C = pd.DataFrame(rows)
    C.to_csv(RES / "best_consistency.csv", index=False)
    print(C.to_string(), "\nmax abs diff", C["diff"].abs().max())


# ------------------------------------------------------------------ part D: weather and ground (NRL.com, 2021-2026)
def nrlcom_frame(g):
    """Join NRL.com match facts to the table: NRL game within 1 day of the kick-off date with the same score."""
    import re
    rows = [json.loads(l) for l in (BPRIV / "nrlcom_private.jsonl").open()]
    nrl = g[g.pool == "NRL"]
    key = {}
    for i, r in zip(nrl.index, nrl.itertuples()):
        key.setdefault((int(r.home_score), int(r.away_score)), []).append((r.day, i))
        key.setdefault((int(r.away_score), int(r.home_score)), []).append((r.day, i))
    W = pd.DataFrame(np.nan, index=g.index, columns=["rain", "wet_ground"])
    n = 0
    for r in rows:
        if r.get("home_score") is None or not r.get("startTime"):
            continue
        d = pd.Timestamp(r["startTime"]).tz_convert("Australia/Sydney").toordinal()
        c = [i for day, i in key.get((int(r["home_score"]), int(r["away_score"])), []) if abs(day - d) <= 1]
        if len(c) != 1:
            continue
        w = (r.get("weather") or "").lower()
        gr = (r.get("groundConditions") or "").lower()
        W.loc[c[0], "rain"] = float(bool(re.search(r"rain|shower|wet|storm|drizzle", w))) if w else np.nan
        W.loc[c[0], "wet_ground"] = float(bool(re.search(r"wet|heavy|soft", gr))) if gr else np.nan
        n += 1
    print("NRL.com matches joined", n, "of", len(rows))
    return W


def part_d():
    g, F, V, model = _walk()
    yr = g.year.to_numpy()
    m, t = F["m"].copy(), F["t"].copy()
    W = nrlcom_frame(g)
    x = np.nan_to_num(W.rain.to_numpy(), nan=0.0) + np.nan_to_num(W.wet_ground.to_numpy(), nan=0.0)
    x = np.clip(x, 0, 1)                                  # rain or a wet ground
    has = (W.rain.notna() | W.wet_ground.notna()).to_numpy() & np.isfinite(m) & np.isfinite(t)
    rt = g.total.to_numpy(float) - t
    t2 = t.copy()
    cs = []
    for Y in range(2022, 2027):
        tr = has & (yr >= 2021) & (yr < Y)
        b = np.linalg.lstsq(np.column_stack([x[tr], np.ones(tr.sum())]), rt[tr], rcond=None)[0]
        te = has & (yr == Y)
        t2[te] = t[te] + b[0] * x[te]
        cs.append(dict(year=Y, wet_effect_points=float(b[0]), share_wet=float(x[tr].mean())))
    rows = []
    for part, lo, hi in (("dev 2022-2023", 2022, 2023), ("test 2024-2026", 2024, 2026)):
        msk = has & (yr >= lo) & (yr <= hi)
        base, ref = _eval(g, V, m, t, msk, "score model", "weather / ground")
        r, _ = _eval(g, V, m, t2, msk, "+ rain or wet ground (walk-forward)", "weather / ground", ref)
        base["part"] = r["part"] = part
        rows += [base, r]
    # against the Betfair total price (1 minute and 60 minutes): logit p = logit(p_mkt) + c * wet, c fitted on dev
    T = pd.read_csv(PRIV / "market" / "events_private.csv")[["event_id", "g_index"]]
    R = pd.read_csv(BPRIV / "market_states_private.csv")
    R = R[R.family == "TOTAL"].merge(T, on="event_id")
    R["wet"] = x[R.g_index.astype(int)]
    R = R[has[R.g_index.astype(int)]]
    for snap in (60, 1):
        S = R[R.snap == snap]
        dv, te = S[S.part == "dev"], S[S.part == "test"]
        off = logit(dv.p_mkt)
        c = 0.0
        for _ in range(50):
            p = 1 / (1 + np.exp(-(off + c * dv.wet)))
            c -= ((p - dv.y) * dv.wet).sum() / ((p * (1 - p) * dv.wet ** 2).sum() + 1e-9)
        for part, P in (("dev (in-sample)", dv), ("test", te)):
            pm = P.p_mkt.to_numpy()
            pa = 1 / (1 + np.exp(-(logit(pm) + c * P.wet.to_numpy())))
            dd, lo_, hi_ = boot_diff(ll(pa, P.y), ll(pm, P.y))
            rows.append(dict(info="weather / ground vs market", candidate=f"market + wet (snap {snap} min)", part=part,
                             games=len(P), total_logloss=float(ll(pa, P.y).mean()), market_logloss=float(ll(pm, P.y).mean()),
                             d_total_logloss=dd, d_total_lo=lo_, d_total_hi=hi_, coef=c, wet_share=float(P.wet.mean())))
    # R12 (hypothesis, not frozen: development has too few wet games): back the under when rain or a wet ground
    # is reported, at the 60-minute and the 1-minute price, after 5% commission
    E = pd.read_csv(PRIV / "market" / "events_private.csv")
    Rr = []
    for snap in (60, 1):
        S = R[(R.snap == snap) & (R.wet == 1)].merge(E[["event_id", f"tot_price_other_{snap}"]], on="event_id")
        S = S[S[f"tot_price_other_{snap}"] > 1]
        for part in ("dev", "test"):
            P = S[S.part == part]
            ret = np.where(P.y == 0, (P[f"tot_price_other_{snap}"] - 1) * 0.95, -1.0)
            if len(ret):
                rng = np.random.default_rng(SEED)
                bs = ret[rng.integers(0, len(ret), (20000, len(ret)))].mean(1)
                lo_, hi_ = float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))
            else:
                lo_ = hi_ = np.nan
            Rr.append(dict(rule="R12 under when rain or a wet ground is reported", snap_min=snap, part=part, bets=len(ret),
                           hit=float((ret > 0).mean()) if len(ret) else np.nan, ret=float(ret.mean()) if len(ret) else np.nan,
                           lo=lo_, hi=hi_))
    Rr = pd.DataFrame(Rr)
    print(Rr.to_string())
    old = pd.read_csv(RES / "best_rules.csv") if (RES / "best_rules.csv").exists() else pd.DataFrame()
    old = old[~old.rule.astype(str).str.startswith("R12")] if len(old) else old
    pd.concat([old, Rr], ignore_index=True).to_csv(RES / "best_rules.csv", index=False)
    D = pd.DataFrame(rows)
    D.to_csv(RES / "best_weather.csv", index=False)
    print(D.to_string())
    dv = D[(D["info"] == "weather / ground") & (D["part"] == "dev 2022-2023")]
    tv = D[(D["info"] == "weather / ground") & (D["part"] == "test 2024-2026")]
    gain_dev = float(dv.total_logloss.iloc[0] - dv.total_logloss.iloc[1])
    gain_test = float(tv.total_logloss.iloc[0] - tv.total_logloss.iloc[1])
    tr = np.isfinite(t) & (yr >= 2021) & ((W.rain.notna() | W.wet_ground.notna()).to_numpy())
    b = np.linalg.lstsq(np.column_stack([x[tr], np.ones(tr.sum())]), rt[tr], rcond=None)[0]
    _merge_choice({"weather": dict(coefs=cs, gain_dev=gain_dev, gain_test=gain_test,
                                   use=bool(gain_dev >= GAIN and gain_test >= GAIN), deploy_points=float(b[0]),
                                   deploy_fit="NRL 2021-2026, rain (weather) or wet/heavy/soft ground (NRL.com)")})


# ------------------------------------------------------------------ params_best.json (frozen choices)
GAIN = 0.001     # a piece enters p only if chosen on development AND its test log loss is lower by at least this


def write_params():
    import model
    ch = json.loads((RES / "best_choice.json").read_text())
    mk = ch["market"]
    mode = {"no_price": {}}
    for fam in ("HANDICAP", "TOTAL"):
        c = mk[f"no_price_{fam}"]
        gain = c["test"]["0.5 at the line"] - c["test"][c["choice"]]
        mode["no_price"][fam] = "shrink" if (c["choice"] == "shrink (dev fit)" and gain >= GAIN) else "half"
    c = mk["no_price_WINNER"]
    mode["no_price"]["WINNER"] = "line_centred" if c["choice"].startswith("read off") else "model"
    g = model.load_table()
    od = {"M": sorted(g.loc[g.pool.eq("ORIGIN"), "date"].unique().tolist()),
          "W": sorted(g.loc[g.pool.eq("W_ORIGIN"), "date"].unique().tolist())}
    par = dict(mode=mode, gain_rule=f"chosen on development and test log loss lower by >= {GAIN}",
               rules={"R11_threshold": mk["R11"]["threshold"]}, origin_dates=od,
               lineups=dict(use=False, window=5, min_share=3, spine=["FB", "FE", "HB", "HK"], coef_m=0.0))
    lu = ch.get("lineups")
    if lu and lu.get("dev_choice") and lu.get("test_no_worse") and lu.get("deploy"):
        dep = lu["deploy"]
        if set(dep) == {"d_out"}:
            par["lineups"].update(use=True, coef_m=dep["d_out"], variant=lu["dev_choice"])
    par["lineups"]["validation"] = {k: lu.get(k) for k in ("dev_choice", "test_no_worse")} if lu else None
    wt = ch.get("weather") or {}
    par["weather"] = dict(use=bool(wt.get("use")), points=wt.get("deploy_points", 0.0), fit=wt.get("deploy_fit"),
                          gain_dev=wt.get("gain_dev"), gain_test=wt.get("gain_test"))
    par["watch_rules"] = ["R4", "R6", "R7", "R11", "R12"]
    par["passed_rules"] = []
    # recent team lists for every NRL team (names and positions of the last 5 games), for request team lists
    p = BPRIV / "lineups_private.csv"
    if p.exists():
        L = pd.read_csv(p).sort_values(["date", "match_id", "jersey"])
        tl = {}
        for team, T in L[L.pool == "NRL"].groupby("team"):
            last = T.match_id.drop_duplicates().tolist()[-5:]
            tl[f"NRL:{team}"] = dict(games=[[[" ".join(n.split()).title(), pos] for n, pos in
                                             zip(T[T.match_id == m].player, T[T.match_id == m].pos)] for m in last],
                                     last_date=str(T.date.max()))
        par["team_lists"] = tl
    (HERE / "params_best.json").write_text(json.dumps(par, indent=1))
    print(json.dumps({k: v for k, v in par.items() if k not in ("team_lists", "origin_dates")}, indent=1))


def _merge_choice(d):
    p = RES / "best_choice.json"
    cur = json.loads(p.read_text()) if p.exists() else {}
    cur.update(d)
    p.write_text(json.dumps(cur, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("market", "all"):
        part_a()
    if cmd in ("info", "all"):
        part_b()
    if cmd in ("lineups", "all"):
        part_c()
        part_c_market()
    if cmd in ("weather", "all"):
        part_d()
    if cmd in ("consistency", "all"):
        consistency()
    if cmd in ("params", "all"):
        write_params()
