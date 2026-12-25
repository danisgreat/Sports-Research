"""Market-anchored rugby union models (18 December 2026). Re-runnable:

    OMP_NUM_THREADS=1 python3 market.py build   # private per-game market table + per-book rows + price histories
    OMP_NUM_THREADS=1 python3 market.py run     # every pre-registered rule/model, dev then test; writes results/
    OMP_NUM_THREADS=1 python3 market.py         # both

Owner decisions (typed 18 Dec 2026, "Sure" to both): bookmaker closing lines/prices may be stored AND used as model
inputs/priors. Raw price files and per-game tables stay private in ~/sports_private_data/model_boost_2026_12_17/
rugby_union/market/; the repository gets aggregate tables (results/market_*.csv) and fitted coefficients only.

Data (already downloaded by ../closing.py; nothing new is fetched here):
* Kaggle archangel0x01/rugby-results-closing-odds-and-match-stats (MIT, public aggregation of bookmaker closing prices,
  labelled workaround): closing_odds.parquet (per game x bookmaker x line, up to ~15 books; handicap/total from 2016,
  1x2 from 2008), odds_history.parquet (bet365 / William Hill / bwin: first and later quotes at a FIXED line, i.e. price
  moves, 2016-2026), games.parquet.
* Our walk-forward model predictions (fold_predictions.npz via ../closing.py joined_private.csv: margin/total
  projections and P(cover)/P(over) at the consensus close, each from games dated before the game).

Protocol (MARKET_SPEC.md): development = games dated up to 2022-12-31 (handicap/total prices start in 2016, so dev is
2016-2022 = 7 of 11 priced seasons, 64%; 1x2 dev is 2008-2022). Test = 2023-01-01 .. 2026-12-15, touched once by
`run` with rules and models frozen from dev. Every rule and model tried is listed in results/market_rules_tried.csv.
Returns: flat 1-unit stakes at prices one could have taken (closing average price; closing best price across books;
opening price for the opening-price rules), pushes refunded, 95% intervals from a game bootstrap.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
UP = HERE.parent
sys.path.insert(0, str(UP))
sys.path.insert(0, str(UP.parents[2]))

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union"
KAG = PRIV / "closing/raw/kaggle_archangel0x01_rugby"
OUT = PRIV / "market"
RES = HERE / "results"
PARAMS = HERE / "params"
DEV_END, TEST_START, TEST_END = "2022-12-31", "2023-01-01", "2026-12-15"
B_BOOT = 10000
SEED = 20261218
OVERROUND = (1.00, 1.20)          # a book's two-way overround outside this is treated as a data error (fixed a priori)

COMP_ALIAS = {
    "Aviva Premiership Rugby": "Premiership", "Premiership Rugby": "Premiership", "Prem Rugby": "Premiership",
    "United Rugby Championship": "United Rugby Championship", "Pro 12": "United Rugby Championship",
    "Guinness Pro12": "United Rugby Championship", "Guinness Pro14": "United Rugby Championship",
    "Magners League": "United Rugby Championship", "European Rugby Champions Cup": "Champions Cup",
    "Heineken Cup": "Champions Cup", "Challenge Cup": "Challenge Cup", "European Rugby Challenge Cup": "Challenge Cup",
    "Top 14": "Top 14", "French Top 14": "Top 14", "Pro D2": "Pro D2", "Super Rugby": "Super Rugby",
    "Super Rugby Pacific": "Super Rugby", "Super Rugby AU": "Super Rugby", "Super Rugby Aotearoa": "Super Rugby",
    "League One": "Japan League One", "Top League": "Japan League One",
    "Mitre 10 Cup": "NPC", "ITM Cup": "NPC", "Bunnings NPC": "NPC", "NPC": "NPC", "Six Nations": "Six Nations",
    "World Cup": "Rugby World Cup", "Rugby World Cup": "Rugby World Cup", "Rugby Championship": "The Rugby Championship",
    "The Rugby Championship": "The Rugby Championship", "Tri Nations": "The Rugby Championship",
    "Friendly International": "Tests", "International Test Match": "Tests", "British and Irish Lions Tour": "Tests",
    "Nations Championship": "Tests", "Currie Cup": "Currie Cup", "Major League Rugby": "Major League Rugby",
    "Anglo-Welsh Cup": "Anglo-Welsh Cup", "URBA Top 14": "URBA Top 14",
}
# competitions with their own coefficient in the residual models (the rest share "Other")
MODEL_COMPS = ["Top 14", "United Rugby Championship", "Premiership", "Super Rugby", "Pro D2", "NPC",
               "Japan League One", "Champions Cup", "Challenge Cup", "Tests"]


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-np.asarray(z, float)))


# =============================================================================================================== build
def _book_rows(c):
    rows = []
    for mkt, a, b in (("spread", "home_odds", "away_odds"), ("total", "over_odds", "under_odds")):
        s = c[c.market.eq(mkt) & (c[a] > 1) & (c[b] > 1) & c.line.notna()][["game_id", "bookmaker", "line", a, b,
                                                                              "last_update_utc"]]
        rows.append(s.rename(columns={a: "pa", b: "pb"}).assign(mkt=mkt))
    bk = pd.concat(rows, ignore_index=True).drop_duplicates(["game_id", "mkt", "bookmaker", "line"])
    bk["ovr"] = 1 / bk.pa + 1 / bk.pb
    bk = bk[bk.ovr.between(*OVERROUND)].copy()
    bk["pnv"] = (1 / bk.pa) / bk.ovr
    return bk


def _consensus(bk):
    """Per game x market: consensus main line, prices there, dispersion of the books' main lines."""
    bk = bk.assign(dist=(bk.pnv - 0.5).abs())
    main = bk.sort_values(["game_id", "mkt", "bookmaker", "dist", "line"]).groupby(["game_id", "mkt", "bookmaker"]).head(1)
    disp = main.groupby(["game_id", "mkt"]).agg(main_sd=("line", "std"), main_med=("line", "median"),
                                                main_books=("bookmaker", "nunique")).reset_index()
    cnt = main.groupby(["game_id", "mkt", "line"]).size().rename("nb").reset_index().merge(disp, on=["game_id", "mkt"])
    cnt["mx"] = cnt.groupby(["game_id", "mkt"]).nb.transform("max")
    cnt = (cnt[cnt.nb.eq(cnt.mx)].assign(dm=lambda t: (t.line - t.main_med).abs())
           .sort_values(["game_id", "mkt", "dm", "line"]).groupby(["game_id", "mkt"]).head(1))
    at = bk.merge(cnt[["game_id", "mkt", "line"]], on=["game_id", "mkt", "line"])
    agg = at.groupby(["game_id", "mkt"]).agg(line=("line", "first"), n_at=("bookmaker", "nunique"), avg_a=("pa", "mean"),
                                             avg_b=("pb", "mean"), best_a=("pa", "max"), best_b=("pb", "max"),
                                             pmkt=("pnv", "mean"), ovr=("ovr", "mean")).reset_index()
    agg = agg.merge(disp, on=["game_id", "mkt"])
    wide = []
    for m, k in (("spread", "sp"), ("total", "to")):
        w = agg[agg.mkt.eq(m)].drop(columns="mkt").set_index("game_id")
        wide.append(w.add_prefix(k + "_"))
    return pd.concat(wide, axis=1).reset_index()


def _h2h(c):
    x = c[c.market.eq("1x2") & (c.home_odds > 1) & (c.away_odds > 1) & (c.draw_odds > 1)].copy()
    x = x.drop_duplicates(["game_id", "bookmaker"])
    s = 1 / x.home_odds + 1 / x.draw_odds + 1 / x.away_odds
    x = x[s.between(1.0, 1.30)]
    s = 1 / x.home_odds + 1 / x.draw_odds + 1 / x.away_odds
    x["ph"], x["pdr"], x["pa_"] = (1 / x.home_odds) / s, (1 / x.draw_odds) / s, (1 / x.away_odds) / s
    return x.groupby("game_id").agg(h_ph=("ph", "mean"), h_pd=("pdr", "mean"), h_pa=("pa_", "mean"),
                                     h_avg_h=("home_odds", "mean"), h_avg_a=("away_odds", "mean"),
                                     h_best_h=("home_odds", "max"), h_best_a=("away_odds", "max"),
                                     h_books=("bookmaker", "nunique")).reset_index()


def _history(g):
    h = pd.read_parquet(KAG / "odds_history.parquet")
    h = h[h.game_id.isin(g.game_id) & h.market.isin(["spread", "total"])].merge(g[["game_id", "start_time_utc"]],
                                                                                 on="game_id")
    a = np.where(h.market.eq("spread"), h.home_odds, h.over_odds)
    b = np.where(h.market.eq("spread"), h.away_odds, h.under_odds)
    h = h.assign(pa=a, pb=b)
    h = h[(h.pa > 1) & (h.pb > 1)].sort_values(["game_id", "bookmaker", "market", "sequence"])
    h["hrs"] = (h.start_time_utc - h.quote_time_utc).dt.total_seconds() / 3600
    grp = h.groupby(["game_id", "bookmaker", "market"])
    o = grp.agg(line=("line", "first"), line_last=("line", "last"), pa0=("pa", "first"), pb0=("pb", "first"),
                pa1=("pa", "last"), pb1=("pb", "last"), hrs0=("hrs", "first"), hrs1=("hrs", "last"),
                nq=("pa", "size")).reset_index()
    return o[o.line.eq(o.line_last) & (o.nq >= 2)].drop(columns="line_last")


def build():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    g = pd.read_parquet(KAG / "games.parquet")
    g = g[g.sport.eq("union")].copy()
    c = pd.read_parquet(KAG / "closing_odds.parquet")
    c = c[c.game_id.isin(g.game_id) & c.line_active.ne(False).fillna(True)]
    bk = _book_rows(c)
    cons = _consensus(bk)
    h2h = _h2h(c)
    G = g.merge(cons, on="game_id", how="left").merge(h2h, on="game_id", how="left")
    G = G[G.sp_line.notna() | G.to_line.notna() | G.h_ph.notna()].copy()
    # our walk-forward model + 80-minute scores where the game is in the fit table
    J = pd.read_csv(PRIV / "closing/joined_private.csv", usecols=["game_id", "ix", "flipped", "comp", "margin", "total",
                                                                   "pm", "pt", "p_home_cover", "p_sp_push", "p_over",
                                                                   "p_to_push", "p_home_win", "our_date"])
    G = G.merge(J, on="game_id", how="left")
    G["matched"] = G.ix.notna()
    G["flipped"] = G.flipped.fillna(False).astype(bool)
    import model as M
    d = M.load_games()
    rest = M.rest_days(d)
    ix = G.ix.fillna(-1).astype(int).to_numpy()
    ok = ix >= 0
    for k, col in ((0, "rest_h"), (1, "rest_a")):
        G[col] = np.where(ok, rest[np.clip(ix, 0, None), k], np.nan)
    G["neutral"] = np.where(ok, d.neutral.to_numpy(float)[np.clip(ix, 0, None)], np.nan)
    G["extra_time"] = np.where(ok, d.extra_time.to_numpy(float)[np.clip(ix, 0, None)], np.nan)
    G["comp_k"] = G.competition.map(COMP_ALIAS).fillna("Other")
    G["comp"] = G.comp.fillna(G.comp_k)
    G["date"] = np.where(G.matched, G.our_date, G.date)
    G["year"] = G.date.str[:4].astype(int)
    # Kaggle-orientation outcome: ours (80 minutes) where matched, else the source's score
    f = np.where(G.flipped, -1.0, 1.0)
    G["kmargin"] = np.where(G.matched, G.margin * f, G.home_score.astype(float) - G.away_score.astype(float))
    G["ktotal"] = np.where(G.matched, G.total, G.home_score.astype(float) + G.away_score.astype(float))
    G = G.drop(columns=["margin", "total", "our_date", "has_match_stats", "has_lineup"])
    G.to_pickle(OUT / "games_market.pkl")
    bk.to_pickle(OUT / "book_rows.pkl")
    H = _history(g)
    H.to_pickle(OUT / "history.pkl")
    print(f"build: {len(G)} games, {len(bk)} book rows, {len(H)} price histories, {time.time() - t0:.0f}s")


# ============================================================================================================ helpers
DEV_ONLY = __import__("os").environ.get("MARKET_DEV_ONLY") == "1"    # debugging runs: test years hidden


def period(dates):
    dates = pd.Series(dates).astype(str).to_numpy()
    test = "hidden" if DEV_ONLY else "test"
    return np.where(dates <= DEV_END, "dev", np.where((dates >= TEST_START) & (dates <= TEST_END), test, "out"))


def orient(G):
    """Our orientation (games.csv home; Kaggle orientation where unmatched): swap sides of flipped rows."""
    O = G.copy()
    f = O.flipped.to_numpy()
    O["L"] = np.where(f, -O.sp_line, O.sp_line)                     # home handicap
    for k in ("avg", "best"):
        O[f"sp_{k}_h"] = np.where(f, O[f"sp_{k}_b"], O[f"sp_{k}_a"])
        O[f"sp_{k}_aw"] = np.where(f, O[f"sp_{k}_a"], O[f"sp_{k}_b"])
    O["sp_p_h"] = np.where(f, 1 - O.sp_pmkt, O.sp_pmkt)
    O["margin"] = np.where(f, -O.kmargin, O.kmargin)
    O["total"] = O.ktotal
    O["h2h_ph"] = np.where(f, O.h_pa, O.h_ph)
    O["h2h_pa"] = np.where(f, O.h_ph, O.h_pa)
    for k in ("avg", "best"):
        O[f"h2h_{k}_h"] = np.where(f, O[f"h_{k}_a"], O[f"h_{k}_h"])
        O[f"h2h_{k}_a"] = np.where(f, O[f"h_{k}_h"], O[f"h_{k}_a"])
    O["neutral"] = O.neutral.fillna(O.comp.eq("Rugby World Cup").astype(float))
    O["per"] = period(O.date)
    # model, decided probabilities (pushes removed) at the consensus lines
    O["pmod_h"] = O.p_home_cover / (1 - O.p_sp_push).clip(lower=1e-9)
    O["pmod_o"] = O.p_over / (1 - O.p_to_push).clip(lower=1e-9)
    O["rest_diff"] = (O.rest_h - O.rest_a).clip(-14, 14)
    return O


def settle(x):
    """x = margin + line (side a covers if > 0) -> 1 / 0 / nan (push)."""
    x = np.asarray(x, float)
    return np.where(x > 0, 1.0, np.where(x < 0, 0.0, np.nan))


def profit(y, price):
    y, price = np.asarray(y, float), np.asarray(price, float)
    return np.where(np.isnan(y), 0.0, np.where(y == 1, price - 1, -1.0))


class Boot:
    def __init__(self):
        self.rng = np.random.default_rng(SEED)
        self.draws = 0

    def roi(self, prof, games):
        prof = np.asarray(prof, float)
        n = len(prof)
        if n == 0:
            return dict(bets=0, roi=np.nan, roi_lo=np.nan, roi_hi=np.nan)
        s = pd.Series(prof).groupby(np.asarray(games)).agg(["sum", "count"])
        gs, gc = s["sum"].to_numpy(), s["count"].to_numpy(float)
        if len(gs) < 2:
            return dict(bets=n, roi=float(prof.mean()), roi_lo=np.nan, roi_hi=np.nan)
        idx = self.rng.integers(0, len(gs), (B_BOOT, len(gs)))
        bs = gs[idx].sum(1) / gc[idx].sum(1)
        self.draws += idx.size
        return dict(bets=n, roi=float(prof.mean()), roi_lo=float(np.quantile(bs, 0.025)),
                    roi_hi=float(np.quantile(bs, 0.975)))


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (c - h, c + h)


def summarise(B, rule, per, y, prices, games, extra=None):
    """prices: dict name -> array. One output row per price type."""
    y = np.asarray(y, float)
    dec = ~np.isnan(y)
    w, n = int(np.nansum(y)), int(dec.sum())
    lo, hi = wilson(w, n)
    rows = []
    for pk, pr in prices.items():
        pr = np.asarray(pr, float)
        k = np.isfinite(pr)
        r = dict(rule=rule, period=per, price=pk, decided=n, wins=w, hit=w / n if n else np.nan, hit_lo=lo, hit_hi=hi,
                 mean_price=float(np.nanmean(pr)) if k.any() else np.nan,
                 break_even_hit=float(np.nanmean(1 / pr[k & dec])) if (k & dec).any() else np.nan)
        r.update(B.roi(profit(y[k], pr[k]), np.asarray(games)[k]))
        r["beats_book"] = "yes" if (r["roi_lo"] > 0) else "no"
        if extra:
            r.update(extra)
        rows.append(r)
    return rows


# ================================================================================================= A: market calibration
def market_calibration(O):
    rows = []
    for fam in ("HANDICAP", "TOTAL"):
        if fam == "HANDICAP":
            s = O[O.L.notna()]
            y, p = settle(s.margin + s.L), s.sp_p_h
            yf = settle(np.where(s.L < 0, s.margin + s.L, -(s.margin + s.L)))   # favourite covers
            fav = s.L.ne(0)
        else:
            s = O[O.to_line.notna()]
            y, p = settle(s.total - s.to_line), s.to_pmkt
            yf, fav = y, np.ones(len(s), bool)
        for per in ("dev", "test"):
            for comp in ["ALL"] + sorted(s.comp.unique()):
                k = (s.per.eq(per) & (s.comp.eq(comp) if comp != "ALL" else True)).to_numpy() & ~np.isnan(y)
                if k.sum() < 30:
                    continue
                yy, pp = y[k], np.asarray(p)[k]
                kf = k & fav.to_numpy() if hasattr(fav, "to_numpy") else k & fav
                kf = kf & ~np.isnan(yf)
                lo, hi = wilson(int(yf[kf].sum()), int(kf.sum()))
                rows.append(dict(family=fam, period=per, competition=comp, n=int(k.sum()), mean_p_mkt=float(pp.mean()),
                                 rate_side_a=float(yy.mean()),
                                 logloss_mkt=float(-np.mean(yy * np.log(pp) + (1 - yy) * np.log(1 - pp))),
                                 brier_mkt=float(np.mean((pp - yy) ** 2)),
                                 fav_or_over_rate=float(yf[kf].mean()), fav_or_over_lo=lo, fav_or_over_hi=hi,
                                 note="side a = home cover (HANDICAP) / over (TOTAL); fav_or_over = favourite covers "
                                      "(HANDICAP) / over (TOTAL)"))
    return pd.DataFrame(rows)


# ===================================================================================================== B: bias rules
def bias_bets(O):
    """Pre-registered market-only rules. Returns long table of bets: rule, game_id, per, comp, y, price_avg, price_best."""
    out = []
    s = O[O.L.notna() & O.sp_avg_h.notna()]
    cov = (s.margin + s.L).to_numpy()
    yh, ya = settle(cov), settle(-cov)
    home_true = s.neutral.fillna(0).eq(0).to_numpy()
    Lh = s.L.to_numpy()

    def add(rule, k, y, pa, pb, fam):
        out.append(pd.DataFrame(dict(rule=rule, family=fam, game_id=s.game_id.to_numpy()[k], per=s.per.to_numpy()[k],
                                     comp=s.comp.to_numpy()[k], y=y[k], price_avg=pa[k], price_best=pb[k])))
    pah, paa, pbh, pba = (s[c].to_numpy() for c in ("sp_avg_h", "sp_avg_aw", "sp_best_h", "sp_best_aw"))
    fav_home = Lh < 0
    dog_home = Lh > 0
    y_fav = np.where(fav_home, yh, ya)
    y_dog = np.where(fav_home, ya, yh)
    pf_a, pf_b = np.where(fav_home, pah, paa), np.where(fav_home, pbh, pba)
    pd_a, pd_b = np.where(fav_home, paa, pah), np.where(fav_home, pba, pbh)
    nz = Lh != 0
    add("B1 handicap favourite", nz, y_fav, pf_a, pf_b, "HANDICAP")
    add("B2 handicap underdog", nz, y_dog, pd_a, pd_b, "HANDICAP")
    add("B3 home underdog (not neutral)", dog_home & home_true, yh, pah, pbh, "HANDICAP")
    add("B4 away underdog (not neutral)", fav_home & home_true, ya, paa, pba, "HANDICAP")
    add("B5 big underdog |line|>=15", nz & (np.abs(Lh) >= 15), y_dog, pd_a, pd_b, "HANDICAP")
    add("B6 small favourite |line|<=5", nz & (np.abs(Lh) <= 5), y_fav, pf_a, pf_b, "HANDICAP")
    add("B7 home side (not neutral)", home_true, yh, pah, pbh, "HANDICAP")
    s = O[O.to_line.notna() & O.to_avg_a.notna()]
    d = (s.total - s.to_line).to_numpy()
    yo, yu = settle(d), settle(-d)
    T = s.to_line.to_numpy()
    po, pu, bo, bu = (s[c].to_numpy() for c in ("to_avg_a", "to_avg_b", "to_best_a", "to_best_b"))
    al = np.ones(len(s), bool)
    add("B8 over", al, yo, po, bo, "TOTAL")
    add("B9 under", al, yu, pu, bu, "TOTAL")
    add("B10 under on high totals (line>=55)", T >= 55, yu, pu, bu, "TOTAL")
    add("B11 over on low totals (line<=40)", T <= 40, yo, po, bo, "TOTAL")
    # WINNER on the 3-way market: draw loses a 2-way bet here (1x2 prices)
    s = O[O.h2h_ph.notna()]
    m = s.margin.to_numpy()
    yh, ya = (m > 0).astype(float), (m < 0).astype(float)
    ph, pa_ = s.h2h_ph.to_numpy(), s.h2h_pa.to_numpy()
    favh = ph >= pa_
    yf, yd = np.where(favh, yh, ya), np.where(favh, ya, yh)
    pfa, pfb = np.where(favh, s.h2h_avg_h, s.h2h_avg_a), np.where(favh, s.h2h_best_h, s.h2h_best_a)
    pda, pdb = np.where(favh, s.h2h_avg_a, s.h2h_avg_h), np.where(favh, s.h2h_best_a, s.h2h_best_h)
    pfav = np.maximum(ph, pa_)
    add("B12 winner favourite p>=0.80 (1x2 price)", pfav >= 0.80, yf, pfa, pfb, "WINNER")
    add("B13 winner longshot p<=0.20 (1x2 price)", pfav >= 0.80, yd, pda, pdb, "WINNER")
    add("B14 winner favourite 0.55-0.80", (pfav >= 0.55) & (pfav < 0.80), yf, pfa, pfb, "WINNER")
    add("B15 winner home (not neutral)", s.neutral.fillna(0).eq(0).to_numpy(), yh, s.h2h_avg_h.to_numpy(),
        s.h2h_best_h.to_numpy(), "WINNER")
    return pd.concat(out, ignore_index=True)


def bias_rules(O, B):
    bb = bias_bets(O)
    rows = []
    for rule, s in bb.groupby("rule", sort=False):
        for per in ("dev", "test"):
            t = s[s.per.eq(per)]
            rows += summarise(B, rule, per, t.y, {"avg": t.price_avg, "best": t.price_best}, t.game_id,
                              dict(competition="ALL", family=t.family.iloc[0] if len(t) else ""))
    # by competition (handicap/total rules only, the main five)
    for rule in ("B1 handicap favourite", "B2 handicap underdog", "B3 home underdog (not neutral)", "B8 over", "B9 under"):
        s = bb[bb.rule.eq(rule)]
        for comp, sc in s.groupby("comp"):
            if (sc.per.eq("dev")).sum() < 100:
                continue
            for per in ("dev", "test"):
                t = sc[sc.per.eq(per)]
                rows += summarise(B, rule, per, t.y, {"avg": t.price_avg, "best": t.price_best}, t.game_id,
                                  dict(competition=comp, family=t.family.iloc[0] if len(t) else ""))
    R = pd.DataFrame(rows)
    # pre-registered selection: a (rule, competition, price) goes to test only if its DEV interval is above zero
    dev = R[R.period.eq("dev")].set_index(["rule", "competition", "price"])
    sel = dev.index[dev.roi_lo > 0]
    R["selected_on_dev"] = [("yes" if (r, c, p) in sel else "no") for r, c, p in zip(R.rule, R.competition, R.price)]
    return R


# ================================================================================================= C: line shopping
def shopping(G, bk, B):
    """Every book's price at every line, valued against the leave-one-out consensus no-vig probability at that line.
    Rule S1(thr): per game x market, take the single largest EV >= thr (EV = price * p_loo - 1), with p_loo from >= 3
    other books at the same line, p_loo in [0.25, 0.75] and EV <= 0.25 (larger is treated as a data error)."""
    x = bk.merge(G[["game_id", "date", "kmargin", "ktotal", "comp"]], on="game_id")
    grp = x.groupby(["game_id", "mkt", "line"]).pnv
    x["n_line"] = grp.transform("size")
    x["s_line"] = grp.transform("sum")
    x = x[x.n_line >= 4].copy()
    x["p_loo"] = (x.s_line - x.pnv) / (x.n_line - 1)
    x = x[x.p_loo.between(0.25, 0.75)]
    ev_a, ev_b = x.pa * x.p_loo - 1, x.pb * (1 - x.p_loo) - 1
    side_a = ev_a >= ev_b
    x["ev"] = np.where(side_a, ev_a, ev_b)
    x["price"] = np.where(side_a, x.pa, x.pb)
    xa = np.where(x.mkt.eq("spread"), x.kmargin + x.line, x.ktotal - x.line)
    x["y"] = np.where(side_a, settle(xa), settle(-xa))
    x["p_fair"] = np.where(side_a, x.p_loo, 1 - x.p_loo)
    x["per"] = period(x.date)
    x = x[x.ev <= 0.25]
    rows, keep = [], {}
    for thr in (0.0, 0.02, 0.04, 0.06, 0.08):
        s = x[x.ev >= thr].sort_values("ev", ascending=False).groupby(["game_id", "mkt"]).head(1)
        keep[thr] = s
        for fam, mk in (("HANDICAP", "spread"), ("TOTAL", "total"), ("BOTH", None)):
            sf = s if mk is None else s[s.mkt.eq(mk)]
            for per in ("dev", "test"):
                t = sf[sf.per.eq(per)]
                r = summarise(B, f"S1 shop EV>={thr:.2f} vs leave-one-out consensus", per, t.y, {"taken": t.price},
                              t.game_id, dict(family=fam, mean_ev_claimed=float(t.ev.mean()) if len(t) else np.nan,
                                              mean_p_fair=float(t.p_fair.mean()) if len(t) else np.nan))
                rows += r
    # S0: no-information bets on both sides at the consensus line: best vs average price (the margin you save)
    return pd.DataFrame(rows), x


def shopping_noinfo(O, B):
    rows = []
    s = O[O.L.notna() & O.sp_avg_h.notna()]
    cov = (s.margin + s.L).to_numpy()
    for fam, y1, y2, a1, a2, b1, b2, gid, per in (
            ("HANDICAP", settle(cov), settle(-cov), s.sp_avg_h, s.sp_avg_aw, s.sp_best_h, s.sp_best_aw, s.game_id, s.per),):
        for p in ("dev", "test"):
            k = (per == p).to_numpy()
            y = np.r_[y1[k], y2[k]]
            g = np.r_[gid[k], gid[k]]
            rows += summarise(B, "S0 every side at consensus line", p, y,
                              {"avg": np.r_[a1[k], a2[k]], "best": np.r_[b1[k], b2[k]]}, g, dict(family=fam))
    s = O[O.to_line.notna() & O.to_avg_a.notna()]
    d = (s.total - s.to_line).to_numpy()
    for p in ("dev", "test"):
        k = s.per.eq(p).to_numpy()
        y = np.r_[settle(d)[k], settle(-d)[k]]
        g = np.r_[s.game_id[k], s.game_id[k]]
        rows += summarise(B, "S0 every side at consensus line", p, y,
                          {"avg": np.r_[s.to_avg_a[k], s.to_avg_b[k]], "best": np.r_[s.to_best_a[k], s.to_best_b[k]]},
                          g, dict(family="TOTAL"))
    return pd.DataFrame(rows)


# ========================================================================================= D: market-residual models
def residual_frame(O, fam):
    """Rows with a consensus line, a model prediction and prices. Our orientation; side a = home cover / over."""
    if fam == "HANDICAP":
        s = O[O.L.notna() & O.pmod_h.notna() & O.sp_avg_h.notna()].copy()
        s["y"] = settle(s.margin + s.L)
        s["z_mkt"] = logit(s.sp_p_h)
        s["z_mod"] = logit(s.pmod_h)
        s["pts_edge"] = (s.pm + s.L) / 10            # model's projected cover margin, in 10s of points
        s["line_size"] = s.L.abs() / 10
        s["line_sgn"] = np.sign(s.L)                 # +1: home is the underdog
        s["home_dog"] = ((s.L > 0) & s.neutral.eq(0)).astype(float)
        s["key"] = s.L.abs().isin([2.5, 3.5, 6.5, 7.5]).astype(float) * np.sign(s.L)
        s["pa_avg"], s["pb_avg"], s["pa_best"], s["pb_best"] = s.sp_avg_h, s.sp_avg_aw, s.sp_best_h, s.sp_best_aw
        s["disp"], s["books"] = s.sp_main_sd.fillna(0), s.sp_main_books.fillna(1) / 10
    else:
        s = O[O.to_line.notna() & O.pmod_o.notna() & O.to_avg_a.notna()].copy()
        s["y"] = settle(s.total - s.to_line)
        s["z_mkt"] = logit(s.to_pmkt)
        s["z_mod"] = logit(s.pmod_o)
        s["pts_edge"] = (s.pt - s.to_line) / 10
        s["line_size"] = (s.to_line - 47) / 10
        s["line_sgn"] = 0.0
        s["home_dog"] = 0.0
        s["key"] = 0.0
        s["pa_avg"], s["pb_avg"], s["pa_best"], s["pb_best"] = s.to_avg_a, s.to_avg_b, s.to_best_a, s.to_best_b
        s["disp"], s["books"] = s.to_main_sd.fillna(0), s.to_main_books.fillna(1) / 10
    s["neutral_f"] = s.neutral.fillna(0)
    s["rest_f"] = s.rest_diff.fillna(0) / 7
    for c in MODEL_COMPS:
        s["c_" + c] = s.comp.eq(c).astype(float)
    return s[~np.isnan(s.y)].reset_index(drop=True)


DEPLOY_X = ["z_mkt", "z_mod", "pts_edge", "line_size", "line_sgn", "home_dog", "key", "neutral_f", "rest_f"] + \
           ["c_" + c for c in MODEL_COMPS]
VARIANTS = {
    "V0 market only": ["z_mkt"],
    "V1 blend (market + model)": ["z_mkt", "z_mod"],
    "V2 residual logistic (deployable features)": DEPLOY_X,
    "V2b residual logistic + market microstructure": DEPLOY_X + ["disp", "books"],
    "V3 gradient boosting (deployable features)": DEPLOY_X,
}
C_GRID = (0.003, 0.01, 0.03, 0.1, 1.0)
EV_GRID = (0.0, 0.02, 0.04, 0.06)


def _fit(name, X, y, C):
    from sklearn.linear_model import LogisticRegression
    if name.startswith("V3"):
        from sklearn.ensemble import HistGradientBoostingClassifier
        cst = [0] * X.shape[1]
        cst[0], cst[1], cst[2] = 1, 1, 1            # monotone in market, model and model edge
        m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.03, max_iter=int(C), l2_regularization=1.0,
                                           min_samples_leaf=80, monotonic_cst=cst, random_state=0)
        return m.fit(X, y)
    if name.startswith("V0") or name.startswith("V1"):
        return LogisticRegression(C=1e6, max_iter=2000).fit(X, y)
    return LogisticRegression(C=C, max_iter=5000).fit(X, y)


def _ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def residual_models(O, B):
    rows, tried, frozen, test_bets = [], [], {}, []
    for fam in ("HANDICAP", "TOTAL"):
        s = residual_frame(O, fam)
        dev, tst = s[s.per.eq("dev")].reset_index(drop=True), s[s.per.eq("test")].reset_index(drop=True)
        yrs = sorted(dev.year.unique())
        best = None
        for name, cols in VARIANTS.items():
            grid = (200, 400) if name.startswith("V3") else (C_GRID if name.startswith("V2") else (None,))
            for C in grid:
                oof = np.full(len(dev), np.nan)
                for yr in yrs:      # leave-one-year-out inside the development years
                    tr, te = dev.year.ne(yr).to_numpy(), dev.year.eq(yr).to_numpy()
                    m = _fit(name, dev.loc[tr, cols].to_numpy(float), dev.y[tr].to_numpy(), C)
                    oof[te] = m.predict_proba(dev.loc[te, cols].to_numpy(float))[:, 1]
                pm_ = sig(dev.z_mkt)
                r = dict(family=fam, variant=name, C=C, dev_n=len(dev), dev_logloss=_ll(oof, dev.y),
                         dev_logloss_market=_ll(pm_, dev.y), dev_brier=float(np.mean((oof - dev.y) ** 2)),
                         dev_brier_market=float(np.mean((pm_ - dev.y) ** 2)))
                r["dev_logloss_gain"] = r["dev_logloss_market"] - r["dev_logloss"]
                # bet rule on dev OOF: EV at the average closing price >= thr
                for thr in EV_GRID:
                    pa = oof * dev.pa_avg - 1
                    pb = (1 - oof) * dev.pb_avg - 1
                    k = np.maximum(pa, pb) >= thr
                    y = np.where(pa >= pb, dev.y, 1 - dev.y)[k]
                    pr = np.where(pa >= pb, dev.pa_avg, dev.pb_avg)[k]
                    st = B.roi(profit(y, pr), dev.game_id[k])
                    r[f"dev_roi_ev{thr:.2f}"], r[f"dev_lo_ev{thr:.2f}"], r[f"dev_bets_ev{thr:.2f}"] = st["roi"], st["roi_lo"], st["bets"]
                rows.append(r)
                tried.append(dict(family=fam, rule=f"{name} C={C}", count=1 + len(EV_GRID)))
                if not name.startswith("V0") and (best is None or r["dev_logloss"] < best[2]["dev_logloss"]):
                    best = (name, C, r)
        # frozen choice: lowest dev OOF log loss among V1-V3 (pre-registered); the bet threshold with the best dev ROI.
        # Pre-registered before the test run: if that variant does not beat V0 (market only) on dev OOF log loss, the
        # deployed model is the market itself (no bets); the chosen variant is still scored on test for information.
        v0 = [x for x in rows if x.get("family") == fam and str(x.get("variant", "")).startswith("V0")][0]
        name, C, r = best
        deploy_market_only = r["dev_logloss"] >= v0["dev_logloss"]
        if len(tst) == 0:
            tst = dev.iloc[:0]
            rows.append(dict(family=fam, variant=name, C=C, kind="FROZEN_TEST", note="test hidden"))
            frozen[fam] = dict(variant=name, C=C, ev_threshold=max(EV_GRID, key=lambda t: (r[f"dev_roi_ev{t:.2f}"] if r[f"dev_bets_ev{t:.2f}"] >= 100 else -9)), cols=VARIANTS[name], model=None)
            continue
        thr = max(EV_GRID, key=lambda t: (r[f"dev_roi_ev{t:.2f}"] if r[f"dev_bets_ev{t:.2f}"] >= 100 else -9))
        cols = VARIANTS[name]
        m = _fit(name, dev[cols].to_numpy(float), dev.y.to_numpy(), C)
        p = m.predict_proba(tst[cols].to_numpy(float))[:, 1]
        pm_ = sig(tst.z_mkt)
        out = dict(family=fam, variant=name, C=C, ev_threshold=thr, deployed=("market only (no bets)" if deploy_market_only else name), dev_logloss=r["dev_logloss"],
                   dev_logloss_market=r["dev_logloss_market"], test_n=len(tst), test_logloss=_ll(p, tst.y),
                   test_logloss_market=_ll(pm_, tst.y), test_brier=float(np.mean((p - tst.y) ** 2)),
                   test_brier_market=float(np.mean((pm_ - tst.y) ** 2)))
        # paired bootstrap of the log-loss difference on test
        dl = (-(tst.y * np.log(np.clip(p, 1e-6, 1)) + (1 - tst.y) * np.log(np.clip(1 - p, 1e-6, 1)))
              + (tst.y * np.log(pm_) + (1 - tst.y) * np.log(1 - pm_))).to_numpy()
        idx = B.rng.integers(0, len(dl), (B_BOOT, len(dl)))
        bs = dl[idx].mean(1)
        B.draws += idx.size
        out["test_logloss_diff"], out["test_logloss_diff_lo"], out["test_logloss_diff_hi"] = float(dl.mean()), float(
            np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))
        pa, pb = p * tst.pa_avg - 1, (1 - p) * tst.pb_avg - 1
        k = (np.maximum(pa, pb) >= thr).to_numpy()
        sa = (pa >= pb).to_numpy()
        y = np.where(sa, tst.y, 1 - tst.y)
        for pk in ("avg", "best"):
            pr = np.where(sa, tst[f"pa_{pk}"], tst[f"pb_{pk}"])
            st = B.roi(profit(y[k], pr[k]), tst.game_id[k])
            out[f"test_roi_{pk}"], out[f"test_roi_{pk}_lo"], out[f"test_roi_{pk}_hi"] = st["roi"], st["roi_lo"], st["roi_hi"]
        out["test_bets"] = int(k.sum())
        out["test_hit"] = float(np.nanmean(y[k])) if k.any() else np.nan
        frozen[fam] = dict(variant=name, C=C, ev_threshold=thr, cols=cols, model=m, market_only=deploy_market_only)
        # coefficients of the interpretable blend (encompassing test) on all dev years
        mb = _fit("V1", dev[["z_mkt", "z_mod"]].to_numpy(float), dev.y.to_numpy(), None)
        out["blend_a_market"], out["blend_b_model"], out["blend_c"] = float(mb.coef_[0][0]), float(mb.coef_[0][1]), float(mb.intercept_[0])
        rows.append(dict(out, kind="FROZEN_TEST"))
        test_bets.append(tst.assign(p_final=p, bet=k, side_a=sa, family=fam))
    return pd.DataFrame(rows), tried, frozen, (pd.concat(test_bets, ignore_index=True) if test_bets else pd.DataFrame())


# ========================================================================================= E: opening prices and CLV
def opening(O, H, B):
    """bet365 / William Hill / bwin first-quote vs last-quote prices at a fixed line (Kaggle orientation)."""
    import closing as CL
    import model as M
    x = H.merge(O[["game_id", "ix", "flipped", "year", "date", "per", "kmargin", "ktotal", "comp", "matched"]], on="game_id")
    x = x[x.matched].copy()
    x["pnv0"] = (1 / x.pa0) / (1 / x.pa0 + 1 / x.pb0)
    x["pnv1"] = (1 / x.pa1) / (1 / x.pa1 + 1 / x.pb1)
    # model probability at the book's own line (walk-forward, distributions fitted on earlier years only)
    d = M.load_games()
    f = np.load(PRIV / "fold_predictions.npz")
    d["pm"], d["pt"] = f["pm"], f["pt"]
    sp = x.market.eq("spread")
    z = pd.DataFrame(dict(ix=x.ix.astype(int), year=x.year, L=np.where(sp, np.where(x.flipped, -x.line, x.line), np.nan),
                          total_line=np.where(sp, np.nan, x.line)))
    z = CL.model_probs(z, d)
    ph = z.p_home_cover / (1 - z.p_sp_push).clip(lower=1e-9)       # our-home orientation
    ph = np.where(x.flipped, 1 - ph, ph)                            # back to Kaggle home
    po = z.p_over / (1 - z.p_to_push).clip(lower=1e-9)
    x["pmod_a"] = np.where(sp, ph, po)
    xa = np.where(sp, x.kmargin + x.line, x.ktotal - x.line)
    x["ya"] = settle(xa)
    x = x[x.pmod_a.notna()]
    rows = []
    # E1: does the model predict the price move?  slope of (pnv1 - pnv0) on (pmod - pnv0), dev only and test
    for per in ("dev", "test"):
        for fam, mk in (("HANDICAP", "spread"), ("TOTAL", "total")):
            s = x[x.per.eq(per) & x.market.eq(mk)]
            if len(s) < 30:
                continue
            e = (s.pmod_a - s.pnv0).to_numpy()
            mv = (s.pnv1 - s.pnv0).to_numpy()
            slope = float(np.polyfit(e, mv, 1)[0])
            side_a = e >= 0
            toward = np.where(side_a, mv > 0, mv < 0)
            moved = mv != 0
            lo, hi = wilson(int(toward[moved].sum()), int(moved.sum()))
            rows.append(dict(analysis="E1 move vs model edge", family=fam, period=per, n=len(s), slope=slope,
                             moved_share=float(moved.mean()), clv_toward_model=float(toward[moved].mean()) if moved.any() else np.nan,
                             clv_lo=lo, clv_hi=hi, mean_hours_open=float(s.hrs0.median())))
    R = pd.DataFrame(rows)
    out = []
    for thr in (0.03, 0.05, 0.08):
        for per in ("dev", "test"):
            for fam, mk in (("HANDICAP", "spread"), ("TOTAL", "total")):
                s = x[x.per.eq(per) & x.market.eq(mk)]
                pa, pb = s.pmod_a * s.pa0 - 1, (1 - s.pmod_a) * s.pb0 - 1
                k = np.maximum(pa, pb) >= thr
                sa = pa >= pb
                y = np.where(sa, s.ya, 1 - s.ya)[k]
                pr0 = np.where(sa, s.pa0, s.pb0)[k]
                pr1 = np.where(sa, s.pa1, s.pb1)[k]
                gid = s.game_id.to_numpy()[k]
                # one bet per game x market (several books may quote): keep the first book alphabetically
                u = ~pd.DataFrame(dict(g=gid)).duplicated().to_numpy()
                out += summarise(B, f"O1 model side at OPENING price, EV>={thr:.2f}", per, y[u],
                                 {"opening": pr0[u], "closing_same_book": pr1[u]}, gid[u], dict(family=fam))
    # O2 follow the move: at the close, back the side whose no-vig rose by >= 0.02 since the open (closing price)
    for per in ("dev", "test"):
        for fam, mk in (("HANDICAP", "spread"), ("TOTAL", "total")):
            s = x[x.per.eq(per) & x.market.eq(mk)]
            mv = s.pnv1 - s.pnv0
            k = (mv.abs() >= 0.02).to_numpy()
            sa = (mv > 0).to_numpy()
            y = np.where(sa, s.ya, 1 - s.ya)[k]
            gid = s.game_id.to_numpy()[k]
            u = ~pd.DataFrame(dict(g=gid)).duplicated().to_numpy()
            out += summarise(B, "O2 follow the price move (>=0.02 no-vig) at closing price", per, y[u],
                             {"closing_same_book": np.where(sa, s.pa1, s.pb1)[k][u],
                              "opening_hindsight_not_bettable": np.where(sa, s.pa0, s.pb0)[k][u]}, gid[u], dict(family=fam))
    return R, pd.DataFrame(out)


# ============================================================================================== F: pre-registered hints
def hints(O, B):
    rows = []
    for fam in ("HANDICAP", "TOTAL"):
        s = residual_frame(O, fam)
        pa = s.z_mod.pipe(sig)
        sa = np.asarray(pa) >= 0.5
        y = np.where(sa, s.y, 1 - s.y)
        for comp in ("Japan League One", "Tests"):
            for per in ("dev", "test"):
                k = (s.comp.eq(comp) & s.per.eq(per)).to_numpy()
                rows += summarise(B, f"H model side at consensus close: {comp}", per, y[k],
                                  {"avg": np.where(sa, s.pa_avg, s.pb_avg)[k], "best": np.where(sa, s.pa_best, s.pb_best)[k]},
                                  s.game_id[k], dict(family=fam, competition=comp))
    return pd.DataFrame(rows)


# ===================================================================================================== WINNER blend
def winner_blend(O, B):
    """logit P(home wins | not drawn) = a*logit(market 2-way no-vig) + b*logit(model) + c, dev fit, test once."""
    s = O[O.h2h_ph.notna() & O.p_home_win.notna()].copy()
    s = s[s.margin.ne(0)]
    s["y"] = (s.margin > 0).astype(float)
    pm2 = s.h2h_ph / (s.h2h_ph + s.h2h_pa)
    s["z_mkt"], s["z_mod"] = logit(pm2), logit(s.p_home_win / s.p_home_win.add(1e-9).clip(upper=1))
    # p_home_win is P(margin > 0) from the model pmf; the draw is ~2-3%, so condition on not-drawn approximately
    s["z_mod"] = logit(s.p_home_win.clip(1e-4, 1 - 1e-4))
    dev, tst = s[s.per.eq("dev")], s[s.per.eq("test")]
    from sklearn.linear_model import LogisticRegression
    m = LogisticRegression(C=1e6, max_iter=2000).fit(dev[["z_mkt", "z_mod"]], dev.y)
    if len(tst) == 0:
        return pd.DataFrame([dict(family="WINNER", a_market=float(m.coef_[0][0]), b_model=float(m.coef_[0][1]),
                                  note="test hidden")]), m
    p = m.predict_proba(tst[["z_mkt", "z_mod"]])[:, 1]
    pmk = sig(tst.z_mkt)
    r = dict(family="WINNER", variant="V1 blend (market + model), 1x2 de-margined to 2-way", dev_n=len(dev), test_n=len(tst),
             a_market=float(m.coef_[0][0]), b_model=float(m.coef_[0][1]), c=float(m.intercept_[0]),
             test_logloss=_ll(p, tst.y), test_logloss_market=_ll(pmk, tst.y),
             test_brier=float(np.mean((p - tst.y) ** 2)), test_brier_market=float(np.mean((pmk - tst.y) ** 2)))
    y = tst.y.to_numpy()
    dl = (-(y * np.log(p) + (1 - y) * np.log(1 - p)) + (y * np.log(pmk) + (1 - y) * np.log(1 - pmk))).to_numpy() \
        if hasattr(pmk, "to_numpy") else (-(y * np.log(p) + (1 - y) * np.log(1 - p)) + (y * np.log(pmk) + (1 - y) * np.log(1 - pmk)))
    idx = B.rng.integers(0, len(dl), (B_BOOT, len(dl)))
    bs = dl[idx].mean(1)
    B.draws += idx.size
    r.update(test_logloss_diff=float(dl.mean()), test_logloss_diff_lo=float(np.quantile(bs, 0.025)),
             test_logloss_diff_hi=float(np.quantile(bs, 0.975)))
    return pd.DataFrame([r]), m


# ============================================================================================================= run
def run():
    t0 = time.time()
    global RES
    if DEV_ONLY:
        RES = OUT / "dev_only_results"
    RES.mkdir(parents=True, exist_ok=True)
    PARAMS.mkdir(parents=True, exist_ok=True)
    G = pd.read_pickle(OUT / "games_market.pkl")
    bk = pd.read_pickle(OUT / "book_rows.pkl")
    H = pd.read_pickle(OUT / "history.pkl")
    O = orient(G)
    B = Boot()
    tried = []
    # data coverage
    cov = O.assign(has_hcp=O.L.notna(), has_tot=O.to_line.notna(), has_h2h=O.h2h_ph.notna(),
                   has_model=O.pm.notna()).groupby(["per", "comp"])[["has_hcp", "has_tot", "has_h2h", "has_model"]].sum()
    cov.reset_index().to_csv(RES / "market_coverage.csv", index=False)
    A = market_calibration(O)
    A.to_csv(RES / "market_calibration.csv", index=False)
    print("A done", time.time() - t0)
    R = bias_rules(O, B)
    R.to_csv(RES / "market_bias_rules.csv", index=False)
    tried += [dict(family=f, rule=f"{r} [{c}]", count=2) for (r, c, f) in
              R[R.period.eq("dev")][["rule", "competition", "family"]].drop_duplicates().itertuples(index=False)]
    print("B done", time.time() - t0)
    S, x = shopping(G, bk, B)
    S0 = shopping_noinfo(O, B)
    pd.concat([S0, S], ignore_index=True).to_csv(RES / "market_line_shopping.csv", index=False)
    tried += [dict(family="HANDICAP+TOTAL", rule="S0 every side best vs average", count=1)]
    tried += [dict(family=f, rule=f"S1 shop EV>={t:.2f}", count=1) for t in (0.0, 0.02, 0.04, 0.06, 0.08)
              for f in ("HANDICAP", "TOTAL")]
    print("C done", time.time() - t0)
    D, tr, frozen, tb = residual_models(O, B)
    D.to_csv(RES / "market_residual_models.csv", index=False)
    tried += tr
    print("D done", time.time() - t0)
    E1, E2 = opening(O, H, B)
    E1.to_csv(RES / "market_opening_moves.csv", index=False)
    E2.to_csv(RES / "market_opening_rules.csv", index=False)
    tried += [dict(family=f, rule=f"O1 opening EV>={t}", count=2) for t in (0.03, 0.05, 0.08) for f in ("HANDICAP", "TOTAL")]
    tried += [dict(family=f, rule="O2 follow move", count=1) for f in ("HANDICAP", "TOTAL")]
    print("E done", time.time() - t0)
    F = hints(O, B)
    F.to_csv(RES / "market_hints.csv", index=False)
    tried += [dict(family=f, rule=f"H {c}", count=2) for c in ("Japan League One", "Tests") for f in ("HANDICAP", "TOTAL")]
    W, wm = winner_blend(O, B)
    W.to_csv(RES / "market_winner_blend.csv", index=False)
    tried += [dict(family="WINNER", rule="V1 blend", count=1)]
    T = pd.DataFrame(tried)
    T.to_csv(RES / "market_rules_tried.csv", index=False)
    # frozen parameters for predict_market.py (coefficients only; no prices)
    fp = dict(as_of="2026-12-18", dev_end=DEV_END, features=DEPLOY_X, model_comps=MODEL_COMPS, families={})
    from sklearn.linear_model import LogisticRegression
    for fam in ("HANDICAP", "TOTAL"):
        s = residual_frame(O, fam)
        dev = s[s.per.eq("dev")]
        fz = frozen[fam]
        # the deployable model is always the logistic family on DEPLOY_X, refitted at the frozen C (V2); if the frozen
        # dev choice was V1 the blend is stored; V2b/V3 are research-only (need book data / no compact coefficients)
        if fz.get("market_only"):
            fp["families"][fam] = dict(chosen_on_dev=fz["variant"], deployed="V0", cols=["z_mkt"], coef=[1.0], intercept=0.0,
                                       ev_threshold=None, note="no variant beat the market on dev log loss: p = market_p")
            continue
        if fz["variant"].startswith("V1"):
            cols, C = VARIANTS["V1 blend (market + model)"], 1e6
        else:
            cols, C = DEPLOY_X, (fz["C"] if fz["variant"].startswith("V2 ") else 0.03)
        m = LogisticRegression(C=C, max_iter=5000).fit(dev[cols].to_numpy(float), dev.y.to_numpy())
        fp["families"][fam] = dict(chosen_on_dev=fz["variant"], deployed=("V1" if cols != DEPLOY_X else "V2"), C=C,
                                   ev_threshold=fz["ev_threshold"], cols=cols, coef=m.coef_[0].tolist(),
                                   intercept=float(m.intercept_[0]), dev_n=int(len(dev)))
    fp["families"]["WINNER"] = dict(deployed="V1", cols=["z_mkt", "z_mod"], coef=wm.coef_[0].tolist(),
                                    intercept=float(wm.intercept_[0]))
    # Deployment rule, stated after the single test pass (REPORT_MARKET.md): a family's fitted model is the default
    # only if its frozen test log loss is no worse than the market's; otherwise predict_market returns p = market_p and
    # keeps the fitted coefficients under "research_failed_test" (opt-in only).
    tl = {f: (float(D[D.kind.eq("FROZEN_TEST") & D.family.eq(f)].test_logloss.iloc[0]),
              float(D[D.kind.eq("FROZEN_TEST") & D.family.eq(f)].test_logloss_market.iloc[0])) for f in ("HANDICAP", "TOTAL")}
    tl["WINNER"] = (float(W.test_logloss.iloc[0]), float(W.test_logloss_market.iloc[0]))
    for fam, (lm, lk) in tl.items():
        fp["families"][fam]["test_logloss"], fp["families"][fam]["test_logloss_market"] = lm, lk
        if lm > lk and fp["families"][fam]["deployed"] != "V0":
            fp["families"][fam] = dict(deployed="V0", cols=["z_mkt"], coef=[1.0], intercept=0.0, ev_threshold=None,
                                       test_logloss=lm, test_logloss_market=lk,
                                       note="dev-chosen model was worse than the market on test: p = market_p",
                                       research_failed_test=fp["families"][fam])
    if DEV_ONLY:
        print("dev-only run: params not written"); return
    (PARAMS / "market_params.json").write_text(json.dumps(fp, indent=1))
    if len(tb):
        tb.drop(columns=[c for c in tb.columns if c.startswith("c_")]).to_pickle(OUT / "residual_test_bets.pkl")
    x.to_pickle(OUT / "shopping_rows.pkl")
    summ = dict(bootstrap_draws=int(B.draws), rules_and_models_tried=int(T["count"].sum()), seconds=round(time.time() - t0))
    (RES / "market_simulation.json").write_text(json.dumps(summ, indent=1))
    print(summ)


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    if arg in ("build", "all"):
        build()
    if arg in ("run", "all"):
        run()
