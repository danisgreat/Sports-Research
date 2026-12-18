"""Closing-line test for the cricket model (evaluation only; the model, its parameters and results are not changed).

Owner decision, 18 December 2026: historical closing lines and prices may be downloaded and stored for EVALUATION
only. Nothing here feeds a fit, feature, prior or selection; the model was chosen before this test was run.

What could be tested
--------------------
The cricket model prices TEAM_TOTAL (a side's first-innings runs at 20/50 overs or all out) and PERIOD (runs at the
end of over 6 / over 10 / 25 balls). No public archive of closing lines for those markets was found (searched
18 Dec 2026: football-data-style CSV sites, aussportsbetting (403 to this client), Betfair historical data
(login only), Kaggle/GitHub/Hugging Face odds sets, OddsPortal via OddsHarvester (no cricket odds table), The Odds
API and OddsPapi (paid historical add-ons)). So the like-for-like test cannot be run.

The only public cricket closing data found is match-winner closing probabilities:
    Bet Better (betbetter.world), "Cricket favourites 2023-2026", CC BY 4.0,
    https://betbetter.world/studies/data/cricket-favourites-2023-2026.csv
    (424 matches 9 Jan 2023 - 27 Oct 2026: men's ODIs, men's T20Is (Sep-Oct 2026), CPL, the Hundred men/women;
     margin-free closing chance averaged over >= 3 books, about 8 on average; prices themselves are not given).
The same file is deposited on Mendeley Data (doi 10.17632/5mygfmbjsj.1), whose download sits behind a
Cloudflare challenge for this client and was not pursued.

Match-winner is NOT the market the model was built for. The model's implied P(win) comes from its own innings
simulation (simulate.py chase model): the side batting first posts T from its walk-forward total model; the chaser's
unconstrained innings U is drawn from its batting-first model plus the chase shift, correlated rho; the chaser wins
if U > T (U == T is a tie, excluded like the data's ties). Everything is labelled "match-winner, not like-for-like".

Out of time: each game uses the walk-forward total model of its calendar year (fitted on earlier years only), the
residual distribution of that year (earlier years' out-of-time residuals only), and features built from innings
dated before the game day (model.build_table). Primary probability: the actual batting order (the toss happens
before the closing price). Secondary: pre-toss (average of both orders).

    python research/model_boost_2026_12_17/cricket/closing.py            # download if absent, join, test
    python research/model_boost_2026_12_17/cricket/closing.py --refresh  # re-download

Outputs: results/closing_line_test.csv (hit-rate / return table), results/closing_line_summary.csv (headline
metrics, match rates, calibration). Raw files and the per-game joined table stay private in
~/sports_private_data/model_boost_2026_12_17/cricket/closing/.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
import simulate as S  # noqa: E402
from validate import PRIV, RES, load_table, prepare  # noqa: E402

CLOSE = PRIV / "closing"
RAW = CLOSE / "raw"
SRC_URL = "https://betbetter.world/studies/data/cricket-favourites-2023-2026.csv"
SRC_PAGE = "https://betbetter.world/studies/cricket-favourites-2023-2026"
SRC_FILE = RAW / "betbetter_cricket_favourites_2023_2026.csv"
BREAK_EVEN = 1 / 1.91
AVG_MARGIN = 0.0535  # the source's stated average bookmaker margin, used only for an approximate average price
N_DRAWS = 100_000    # per game and batting order
N_BOOT = 20_000
SEED = S.SEED + 1218

# data source competition -> Cricsheet competition (model.py 'comp')
COMP = {
    "One-day internationals (ODI)": "Men's ODI",
    "T20 internationals": "Men's T20I",
    "Caribbean Premier League (T20)": "CPL",
    "The Hundred (men)": "Hundred Men",
    "The Hundred (women)": "Hundred Women",
}
# explicit team alias table: data source name -> Cricsheet name (identical names are not listed)
ALIAS = {
    "Antigua & Barbuda Falcons": "Antigua and Barbuda Falcons",
    "St Kitts & Nevis Patriots": "St Kitts and Nevis Patriots",
    "Saint Lucia Kings": "St Lucia Kings",
}


# ------------------------------------------------------------------------------------------------ download
def download(refresh=False):
    RAW.mkdir(parents=True, exist_ok=True)
    rec_path = CLOSE / "receipts.json"
    rec = json.loads(rec_path.read_text()) if rec_path.exists() else {}
    if refresh or not SRC_FILE.exists():
        req = urllib.request.Request(SRC_URL, headers={"User-Agent": "research-client/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
        if not body.startswith(b"date,format,gender,team1"):
            raise SystemExit("unexpected content from the source; not saved")
        SRC_FILE.write_bytes(body)
        time.sleep(1)
        rec["betbetter"] = {"url": SRC_URL, "page": SRC_PAGE, "licence": "CC BY 4.0, credit Bet Better (betbetter.world)",
                            "fetched_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    rec.setdefault("betbetter", {"url": SRC_URL, "page": SRC_PAGE})
    rec["betbetter"]["sha256"] = hashlib.sha256(SRC_FILE.read_bytes()).hexdigest()
    rec["betbetter"]["bytes"] = SRC_FILE.stat().st_size
    rec["mendeley_copy"] = {"doi": "10.17632/5mygfmbjsj.1",
                            "status": "file download behind a Cloudflare challenge for this client; not pursued"}
    rec_path.write_text(json.dumps(rec, indent=1))
    return pd.read_csv(SRC_FILE), rec


# ------------------------------------------------------------------------------------------------ join
def join(src, t):
    """One Cricsheet match per source row: same competition, both teams, date within +-1 day, unique."""
    t1 = t[t.inns.eq(1)]
    t2 = t[t.inns.eq(2)].drop_duplicates("match_id").set_index("match_id")
    t1 = t1.drop_duplicates("match_id")
    rows = []
    for i, r in src.iterrows():
        comp = COMP.get(r.format)
        a, b = ALIAS.get(r.team1, r.team1), ALIAS.get(r.team2, r.team2)
        d0 = pd.Timestamp(r.date)
        sex = "female" if str(r.gender).lower().startswith("w") else "male"
        cand = t1[t1.comp.eq(comp) & t1.gender.eq(sex) & ((t1.date - d0).abs() <= pd.Timedelta(days=1)) &
                  (((t1.bat == a) & (t1.bowl == b)) | ((t1.bat == b) & (t1.bowl == a)))]
        out = dict(src_row=i, date=r.date, format=r.format, season=r.date[:4], team1=r.team1, team2=r.team2,
                   p_mkt1=float(r.team1_chance), books=int(r.books), team1_won=int(r.team1_won),
                   toss_winner_src=r.toss_winner)
        if len(cand) > 1:  # same sides on consecutive days: nearest date
            dd = (cand.date - d0).abs()
            cand = cand[dd == dd.min()]
        if len(cand) != 1:
            rows.append(dict(out, status=f"unmatched ({len(cand)} candidates)"))
            continue
        c = cand.iloc[0]
        if c.match_id not in t2.index:
            rows.append(dict(out, status="unmatched (no second innings in Cricsheet)"))
            continue
        c2 = t2.loc[c.match_id]
        cs_winner = str(c.winner)
        agree = (cs_winner == (a if r.team1_won == 1 else b))
        rows.append(dict(out, status="matched", match_id=c.match_id, cs_date=str(c.date.date()), i1=int(c.name),
                         i2=int(t[(t.match_id == c.match_id) & t.inns.eq(2)].index[0]), bat_first=c.bat,
                         team1_bats_first=int(c.bat == a), fmt=c.fmt, year=int(c.year), cs_winner=cs_winner,
                         result_agrees=bool(agree), method=str(c.method),
                         toss_agrees=bool(ALIAS.get(r.toss_winner, r.toss_winner) == c.toss_winner),
                         reduced=bool(str(c.method) != "" or (np.isfinite(c2.target_overs) and
                                                              c2.target_overs < c.sched_overs)),
                         y1=float(c.total), y1_valid=bool(c.valid_total)))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------ model P(win)
class WinModel:
    def __init__(self, t):
        self.t = t
        P = json.loads((HERE / "params" / "model_params.json").read_text())
        self.chosen, self.chase = P["chosen"], P["chase"]
        self.dists = json.loads((PRIV / "wf_dists.json").read_text())
        self.rng = np.random.default_rng(SEED)
        self.draws = 0
        self.cache = {}

    def wf(self, key, year):
        if (key, year) not in self.cache:
            f = PRIV / "wf_models" / f"{key}_{year}.json"
            if not f.exists() or str(year) not in self.dists[key]:
                raise SystemExit(f"walk-forward fold {key} {year} missing: re-run validate.py --refit for that year")
            self.cache[(key, year)] = json.loads(f.read_text())[self.chosen[key]]
        return self.cache[(key, year)]

    def mu(self, key, year, idx):
        m = self.wf(key, year)
        return M.predict_mean(m, self.t.loc[idx, m["cols"]].to_numpy(float))

    def p_chaser(self, key, year, mu_t, mu_u):
        """P(chaser wins | decided), P(tie) for arrays of (first-innings mean, chaser's batting-first mean)."""
        d = self.dists[key][str(year)]
        ch = self.chase["ODI" if key.startswith("ODI") else "T20"]
        out_w, out_t = np.empty(len(mu_t)), np.empty(len(mu_t))
        for s in range(0, len(mu_t), 20):
            mt, mu_ = mu_t[s:s + 20], mu_u[s:s + 20]
            m = len(mt)
            ua, ub = S.gauss_pair(m * N_DRAWS, ch["rho"], self.rng)
            zt = S.zdraw(d, ua).reshape(m, N_DRAWS)
            zu = S.zdraw(d, ub).reshape(m, N_DRAWS)
            T = np.rint(mt[:, None] + M.sd_of(d, mt)[:, None] * zt).clip(0)
            muu = mu_ + ch["shift"]
            U = np.rint(muu[:, None] + M.sd_of(d, muu)[:, None] * zu).clip(0)
            w, tie = (U > T).mean(1), (U == T).mean(1)
            out_w[s:s + 20], out_t[s:s + 20] = w / (1 - tie), tie
            self.draws += 2 * m * N_DRAWS
        return out_w, out_t

    def score(self, j):
        j = j.copy()
        for c in ("p_model1", "p_model1_pretoss", "p_tie", "mu_bat_first", "mu_chaser_as_first"):
            j[c] = np.nan
        ok = j.status.eq("matched")
        for (fmt, year), g in j[ok].groupby(["fmt", "year"]):
            year = int(year)
            key = "ODI_total" if fmt == "ODI" else "T20_total"
            mu1 = self.mu(key, year, g.i1.to_numpy().astype(int))   # side batting first
            mu2 = self.mu(key, year, g.i2.to_numpy().astype(int))   # side batting second, read as if batting first
            pc, tie = self.p_chaser(key, year, mu1, mu2)          # actual order
            pc_sw, _ = self.p_chaser(key, year, mu2, mu1)         # swapped order (for the pre-toss average)
            p_first_wins = 1 - pc                                  # side that actually batted first
            p_first_wins_pre = 0.5 * ((1 - pc) + pc_sw)            # that side, batting order unknown
            t1f = g.team1_bats_first.to_numpy() == 1
            j.loc[g.index, "p_model1"] = np.where(t1f, p_first_wins, 1 - p_first_wins)
            j.loc[g.index, "p_model1_pretoss"] = np.where(t1f, p_first_wins_pre, 1 - p_first_wins_pre)
            j.loc[g.index, "p_tie"] = tie
            j.loc[g.index, "mu_bat_first"] = mu1
            j.loc[g.index, "mu_chaser_as_first"] = mu2
        return j


# ------------------------------------------------------------------------------------------------ statistics
def wilson(k, n, z=1.96):
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def boot_ci(x, rng, n=N_BOOT):
    x = np.asarray(x, float)
    if len(x) == 0:
        return (math.nan, math.nan), 0
    b = x[rng.integers(0, len(x), size=(n, len(x)))].mean(1)
    return (float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))), n * len(x)


def logloss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def logistic_fit(X, y, iters=50):
    """Plain Newton-Raphson logistic regression with intercept (evaluation only)."""
    X = np.column_stack([np.ones(len(X)), X])
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ b))
        W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + 1e-9 * np.eye(X.shape[1])
        step = np.linalg.solve(H, X.T @ (y - p))
        b += step
        if np.abs(step).max() < 1e-10:
            break
    return b


def bet_rows(e, pcol, rng):
    """Hit-rate and return rows for one probability column over the games in e."""
    rows, draws = [], 0
    pm, pk, y = e[pcol].to_numpy(), e.p_mkt1.to_numpy(), e.team1_won.to_numpy().astype(float)
    # (A) the model's favourite, as in the book-line test (not a 1.91 market: labelled)
    fav1 = pm >= 0.5
    pf = np.where(fav1, pm, 1 - pm)
    wf = np.where(fav1, y, 1 - y)
    mk = np.where(fav1, pk, 1 - pk)
    for thr in (0.0, 0.03, 0.05, 0.08):
        s = (pf - 0.5) >= thr
        k, n = int(wf[s].sum()), int(s.sum())
        lo, hi = wilson(k, n)
        fair = wf[s] / mk[s] - 1
        approx = wf[s] / (mk[s] * (1 + AVG_MARGIN)) - 1
        (flo, fhi), d1 = boot_ci(fair, rng)
        (alo, ahi), d2 = boot_ci(approx, rng)
        draws += d1 + d2
        rows.append(dict(framing="A_model_favourite", prob=pcol, threshold=thr, n=n, wins=k,
                         hit=round(k / n, 4) if n else None, wilson_lo=round(lo, 4), wilson_hi=round(hi, 4),
                         above_52_38=bool(n and lo > BREAK_EVEN), market_expected_hit=round(float(mk[s].mean()), 4)
                         if n else None, roi_fair_price=round(float(fair.mean()), 4) if n else None,
                         roi_fair_lo=round(flo, 4), roi_fair_hi=round(fhi, 4),
                         roi_avg_book_price_approx=round(float(approx.mean()), 4) if n else None,
                         roi_avg_lo=round(alo, 4), roi_avg_hi=round(ahi, 4)))
    # (B) value side: the side the model rates above the closing market, by edge size
    edge1 = pm - pk
    side1 = edge1 >= 0
    edge = np.abs(edge1)
    ws = np.where(side1, y, 1 - y)
    mk = np.where(side1, pk, 1 - pk)
    for thr in (0.0, 0.03, 0.05, 0.08):
        s = edge >= thr
        k, n = int(ws[s].sum()), int(s.sum())
        lo, hi = wilson(k, n)
        fair = ws[s] / mk[s] - 1
        approx = ws[s] / (mk[s] * (1 + AVG_MARGIN)) - 1
        (flo, fhi), d1 = boot_ci(fair, rng)
        (alo, ahi), d2 = boot_ci(approx, rng)
        draws += d1 + d2
        rows.append(dict(framing="B_value_side_vs_close", prob=pcol, threshold=thr, n=n, wins=k,
                         hit=round(k / n, 4) if n else None, wilson_lo=round(lo, 4), wilson_hi=round(hi, 4),
                         above_52_38=bool(n and lo > BREAK_EVEN),
                         market_expected_hit=round(float(mk[s].mean()), 4) if n else None,
                         roi_fair_price=round(float(fair.mean()), 4) if n else None,
                         roi_fair_lo=round(flo, 4), roi_fair_hi=round(fhi, 4),
                         roi_avg_book_price_approx=round(float(approx.mean()), 4) if n else None,
                         roi_avg_lo=round(alo, 4), roi_avg_hi=round(ahi, 4)))
    return rows, draws


def evaluate(j):
    rng = np.random.default_rng(SEED + 1)
    for c in ("result_agrees", "toss_agrees", "reduced", "y1_valid"):
        j[c] = j[c].fillna(False).astype(bool)
    e = j[j.status.eq("matched") & j.result_agrees & j.p_model1.notna()].copy()
    summ, tests, draws = [], [], 0
    # match rate by competition-season
    for (f, s), g in j.groupby(["format", "season"]):
        summ.append(dict(section="match_rate", competition=f, season=s, n_source=len(g),
                         n_matched=int(g.status.eq("matched").sum()),
                         n_toss_agrees=int(g.toss_agrees.sum()),
                         n_result_disagrees=int((g.status.eq("matched") & ~g.result_agrees).sum()),
                         n_used=int(g.index.isin(e.index).sum()),
                         unmatched_reasons="; ".join(f"{k}: {v}" for k, v in
                                                     g[g.status.ne("matched")].status.value_counts().items())))
    # headline metrics by competition and overall
    groups = [("ALL", e)] + [(f, g) for f, g in e.groupby("format")] + \
             [("ALL excl. reduced (DLS) games", e[~e.reduced])]
    for name, g in groups:
        y = g.team1_won.to_numpy(float)
        pm, pp, pk = g.p_model1.to_numpy(), g.p_model1_pretoss.to_numpy(), g.p_mkt1.to_numpy()
        diff = (pm - y) ** 2 - (pk - y) ** 2
        (dlo, dhi), d = boot_ci(diff, rng)
        draws += d
        row = dict(section="metrics", competition=name, n_games=len(g),
                   brier_model=round(float(np.mean((pm - y) ** 2)), 4),
                   brier_model_pretoss=round(float(np.mean((pp - y) ** 2)), 4),
                   brier_close=round(float(np.mean((pk - y) ** 2)), 4), brier_coinflip=0.25,
                   brier_model_minus_close=round(float(diff.mean()), 4), bmc_lo=round(dlo, 4), bmc_hi=round(dhi, 4),
                   logloss_model=round(logloss(pm, y), 4), logloss_close=round(logloss(pk, y), 4),
                   corr_model_close=round(float(np.corrcoef(pm, pk)[0, 1]), 3) if len(g) > 2 else None,
                   mean_abs_model_minus_close=round(float(np.abs(pm - pk).mean()), 4),
                   model_fav_hit=round(float(np.mean((pm >= 0.5) == (y == 1))), 4),
                   close_fav_hit=round(float(np.mean((pk >= 0.5) == (y == 1))), 4),
                   close_fav_priced=round(float(np.mean(np.maximum(pk, 1 - pk))), 4))
        summ.append(row)
    # encompassing regression (does the model add anything to the closing price?), with game bootstrap
    y = e.team1_won.to_numpy(float)
    X = np.column_stack([logit(e.p_mkt1.to_numpy()), logit(e.p_model1.to_numpy())])
    b = logistic_fit(X, y)
    bs = np.array([logistic_fit(X[ix], y[ix]) for ix in rng.integers(0, len(y), size=(2000, len(y)))])
    draws += 2000 * len(y)
    for nm, k in (("intercept", 0), ("logit_close", 1), ("logit_model", 2)):
        summ.append(dict(section="encompassing_logit", competition="ALL", term=nm, coef=round(float(b[k]), 3),
                         coef_lo=round(float(np.quantile(bs[:, k], 0.025)), 3),
                         coef_hi=round(float(np.quantile(bs[:, k], 0.975)), 3)))
    # calibration deciles of the close and the model (team1 orientation randomised-free: favourite orientation)
    for nm, col in (("close", "p_mkt1"), ("model", "p_model1")):
        p = e[col].to_numpy()
        fav = np.where(p >= 0.5, p, 1 - p)
        won = np.where(p >= 0.5, y, 1 - y)
        bins = [0.5, 0.55, 0.6, 0.65, 0.7, 0.8, 1.0001]
        for lo_, hi_ in zip(bins[:-1], bins[1:]):
            s = (fav >= lo_) & (fav < hi_)
            if s.sum():
                summ.append(dict(section=f"calibration_{nm}", competition="ALL", bin=f"{lo_:.2f}-{min(hi_, 1):.2f}",
                                 n_games=int(s.sum()), mean_p=round(float(fav[s].mean()), 4),
                                 won=round(float(won[s].mean()), 4)))
    # hit-rate / return table
    for pcol in ("p_model1", "p_model1_pretoss"):
        r, d = bet_rows(e, pcol, rng)
        tests += [dict(competition="ALL", **x) for x in r]
        draws += d
    for f, g in e.groupby("format"):
        r, d = bet_rows(g, "p_model1", rng)
        tests += [dict(competition=f, **x) for x in r]
        draws += d
    # reference strategies that need no model (context for the value-side returns): always the closing favourite /
    # always the closing underdog, at the margin-free closing price
    for name, g in [("ALL", e)] + [(f, g) for f, g in e.groupby("format")]:
        pk, y = g.p_mkt1.to_numpy(), g.team1_won.to_numpy(float)
        for strat, take1 in (("always_close_favourite", pk >= 0.5), ("always_close_underdog", pk < 0.5)):
            pw = np.where(take1, pk, 1 - pk)
            w = np.where(take1, y, 1 - y)
            r = w / pw - 1
            (lo_, hi_), d = boot_ci(r, rng)
            draws += d
            summ.append(dict(section="reference_no_model", competition=name, term=strat, n_games=len(g),
                             hit=round(float(w.mean()), 4), market_expected_hit=round(float(pw.mean()), 4),
                             roi_fair_price=round(float(r.mean()), 4), roi_fair_lo=round(lo_, 4),
                             roi_fair_hi=round(hi_, 4)))
    # the model's own first-innings total error on these games (no closing total exists to compare with)
    v = e[e.y1_valid]
    summ.append(dict(section="first_innings_total_mae_model_only", competition="ALL", n_games=len(v),
                     mae_model=round(float(np.abs(v.mu_bat_first - v.y1).mean()), 2),
                     note="no closing first-innings or powerplay line exists in any public source found; "
                          "closing-line MAE cannot be computed"))
    return pd.DataFrame(summ), pd.DataFrame(tests), draws, e


def main():
    refresh = "--refresh" in sys.argv
    src, rec = download(refresh)
    t = prepare(load_table())
    j = join(src, t)
    wm = WinModel(t)
    j = wm.score(j)
    summ, tests, d_boot, e = evaluate(j)
    draws = wm.draws + d_boot
    summ = pd.concat([summ, pd.DataFrame([dict(section="simulation", competition="ALL", draws_win_sim=wm.draws,
                                               draws_bootstrap=d_boot, draws_total=draws, seed=SEED)])])
    CLOSE.mkdir(parents=True, exist_ok=True)
    j.to_csv(CLOSE / "closing_joined_private.csv", index=False)   # per-game prices: private only
    summ.to_csv(RES / "closing_line_summary.csv", index=False)
    tests.to_csv(RES / "closing_line_test.csv", index=False)
    print(summ.to_string())
    print(tests.to_string())
    print(json.dumps({"draws": draws, "sha256": rec["betbetter"]["sha256"]}))


if __name__ == "__main__":
    main()
