"""Closing-line test for the rugby league model (evaluation only; the model is not changed by anything here).

    python closing.py download     # fetch the public Betfair price files (cached, 1.2 s apart, receipts kept)
    python closing.py test         # join to the walk-forward fold predictions and write the results tables
    python closing.py              # both

Owner decision (18 Dec 2026): historical closing lines and prices may be downloaded and stored for EVALUATION only.
They never enter the model, its priors or its selection. Raw price files stay private in
~/sports_private_data/model_boost_2026_12_17/rugby_league/closing/; the repository gets only summary tables
(results/closing_line_test.csv: hit rates, Brier and returns by competition, family and edge;
results/closing_line_summary.csv: closing line vs model MAE, calibration, match rates, run facts). The per-game join
(lines, prices, model probabilities) stays private in closing/closing_joined_private.csv.

Source. aussportsbetting.com (the suggested first source) answers with a Cloudflare bot challenge (HTTP 403), so it
was not used and no copy of it was fetched from elsewhere. Super League odds archives with closing lines were not
found in a public, unchallenged form (oddsportal's archive is disallowed by its robots file and encoded; betexplorer
has no rugby league). The source used is Betfair's own free "Sports and Racing CSV files" for NRL 2021-2026 and NRLW
2021-2025 (https://betfair-datascientists.github.io/data/dataListing/, no login): exchange prices of every runner
in the Handicap (an Asian-handicap ladder), Total Points (an over/under ladder) and Head To Head markets, at 60, 30
and 1 minute before the scheduled start, the last pre-play traded price and matched volumes, plus Betfair's settled
result.

"Closing line" here = the exchange ladder 1 minute before the scheduled start:
* a quote's probability is 1 / mid(best back, best lay) when both exist and lay/back <= 1.15, else 1 / last pre-play
  traded price when at least 50 units were matched on that runner, else none;
* the fair probability of "home covers home line h" averages the home runner's quote and 1 - the away runner's
  quote at the same line (this removes most of the exchange overround);
* each quoted line's fair probability implies a market median through a normal curve (scale 16 points for the
  margin, 13 for the total); the market's median ("fair line") is the median of those implied values over the
  quotes with 0.1 < p < 0.9, which resists stray thin-market quotes; the closing line is the quoted half-point line
  nearest that median, and its own fair probability must be within 0.5 +- 0.15;
* the price to back a side at the closing line is that runner's best back price 1 minute before the start when the
  back/lay spread is tight (lay/back <= 1.15), else its last pre-play traded price; returns are reported before
  commission and after 5% commission on net winnings.
Model probabilities come only from the walk-forward fold (validate.py's final_forecasts.npz: team state from earlier
days, settings chosen on earlier years); if a fold prediction is missing the model's own walk-forward code is re-run.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league"
CDIR = PRIV / "closing"
RAW = CDIR / "raw"
RES = HERE / "results"
LISTING = "https://betfair-datascientists.github.io/data/dataListing/"
ASSETS = "https://betfair-datascientists.github.io/data/assets/"
FILE_RE = re.compile(r"assets/((?:NRL|NRLW)_\d{4}_All_Markets\.csv)")
UA = "sports-research-evaluation/1.0 (closing-line test; 1 request per 1.2 s)"
MARKETS = ("Handicap", "Total Points", "Head To Head")
SPREAD_MAX = 1.15        # lay/back ratio for a "tight" quote
MIN_TRADED = 50.0        # matched volume needed to use the last traded price
LINE_TOL = 0.15          # closing line must have a fair probability within 0.5 +- this
COMMISSION = 0.05
BREAK_EVEN = 0.5238
EDGES = (0.0, 0.03, 0.05, 0.08)
NBOOT = 20000


# ------------------------------------------------------------------ 1. download (re-runnable, cached, receipts)
def _get(url: str) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:      # never retried round a refusal
        return e.code, b""


def download(force: bool = False):
    RAW.mkdir(parents=True, exist_ok=True)
    rec_path = RAW / "receipts.csv"
    new = not rec_path.exists()
    with open(rec_path, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["url", "status", "bytes", "sha256", "fetched_utc", "file"])

        def fetch(url, out):
            st, body = _get(url)
            w.writerow([url, st, len(body), hashlib.sha256(body).hexdigest(),
                        datetime.now(timezone.utc).isoformat(timespec="seconds"), out.name])
            if st == 200:
                out.write_bytes(body)
            time.sleep(1.2)
            return st, body

        lst = RAW / "listing.html"
        if force or not lst.exists():
            fetch(LISTING, lst)
        names = sorted(set(FILE_RE.findall(lst.read_text(errors="ignore"))))
        for n in names:
            out = RAW / n
            if out.exists() and not force:
                continue
            st, _ = fetch(ASSETS + n, out)
            print(n, st)
    return names


# ------------------------------------------------------------------ 2. team aliases (Betfair name -> RLP key)
# Ordered: first match wins (South Sydney before Sydney; "Sydney" alone is the Roosters).
ALIAS = [
    (r"south sydney|rabbitohs|souths", "south-sydney-rabbitohs"),
    (r"brisbane|broncos", "brisbane-broncos"),
    (r"canberra|raiders", "canberra-raiders"),
    (r"canterbury|bulldogs", "canterbury-bankstown-bulldogs"),
    (r"cronulla|sharks", "cronulla"),
    (r"dolphins", "dolphins"),
    (r"gold coast|titans", "gold-coast-titans"),
    (r"manly|sea eagles", "manly-warringah-sea-eagles"),
    (r"melbourne|storm", "melbourne"),
    (r"newcastle|knights", "newcastle-knights"),
    (r"north q|cowboys", "north-queensland-cowboys"),
    (r"parramatta|eels", "parramatta-eels"),
    (r"penrith|panthers", "penrith-panthers"),
    (r"st george|illa|dragons", "st-george-illawarra-dragons"),
    (r"wests tigers|tigers", "wests-tigers"),
    (r"warriors|new zealand|^nz\b", "warriors"),
    (r"sydney|roosters", "sydney-roosters"),
]
WOMEN_KEY = {"cronulla": "cronulla-sutherland-sharks-w", "north-queensland-cowboys": "north-qld-cowboys-cowgirls-w",
             "melbourne": "melbourne-storm-w"}


def team_key(name: str, comp: str) -> str | None:
    s = re.sub(r"\s+", " ", str(name).lower()).strip()
    for pat, key in ALIAS:
        if re.search(pat, s):
            if comp == "NRLW":
                return WOMEN_KEY.get(key, key + "-w")
            return key
    return None


def alias_table() -> pd.DataFrame:
    return pd.DataFrame([dict(pattern=p, rlp_key_men=k, rlp_key_women=WOMEN_KEY.get(k, k + "-w")) for p, k in ALIAS])


# ------------------------------------------------------------------ 3. closing lines from the exchange ladders
COLS = ["EVENT_DATE", "PATH", "EVENT_ID", "MARKET_NAME", "MARKET_ID", "RUNNER_NAME", "HANDICAP", "IS_WINNER",
        "HOME_SCORE", "AWAY_SCORE", "BEST_BACK_PRICE_1_MIN_PRIOR", "BEST_LAY_PRICE_1_MIN_PRIOR",
        "TOTAL_MATCHED_VOLUME", "LAST_PREPLAY_PRICE"]


def load_prices() -> pd.DataFrame:
    parts = []
    for f in sorted(RAW.glob("NRL*_All_Markets.csv")):
        d = pd.read_csv(f, encoding="utf-8-sig", usecols=COLS, low_memory=False)
        d = d[d.MARKET_NAME.isin(MARKETS)].copy()
        d["file"] = f.stem
        parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    d = d.drop_duplicates(["EVENT_ID", "MARKET_ID", "RUNNER_NAME", "HANDICAP"])
    d["PATH"] = d.PATH.astype(str).str.strip()
    d["comp"] = d.PATH.str.split("/").str[0].str.strip()
    return d


def quote(b, l, lpp, vol):
    """Probability implied by one runner's closing quotes (see module doc), and the price a backer could take."""
    tight = np.isfinite(b) & np.isfinite(l) & (b > 1) & (l >= b) & (l / np.where(b > 0, b, 1) <= SPREAD_MAX)
    traded = np.isfinite(lpp) & (lpp > 1) & (np.nan_to_num(vol) >= MIN_TRADED)
    q = np.where(tight, 2.0 / (b + l), np.where(traded, 1.0 / np.where(traded, lpp, 2), np.nan))
    price = np.where(tight, b, np.where(traded, lpp, np.nan))
    return q, price


def events(d: pd.DataFrame) -> pd.DataFrame:
    """One row per Betfair event: teams, date, closing handicap and total line with fair probabilities and prices."""
    out = []
    for eid, e in d.groupby("EVENT_ID", sort=False):
        path = e.PATH.iloc[0]
        comp = e.comp.iloc[0]
        body = path.split("/", 1)[1] if "/" in path else ""
        if " v " not in body or "same game" in body.lower():
            continue
        hn, an = [x.strip() for x in body.split(" v ", 1)]
        kh, ka = team_key(hn, comp), team_key(an, comp)
        rec = dict(event_id=int(eid), comp=comp, file=e.file.iloc[0], bf_date=str(e.EVENT_DATE.iloc[0])[:10],
                   bf_home=hn, bf_away=an, key_home=kh, key_away=ka,
                   bf_home_score=e.HOME_SCORE.iloc[0], bf_away_score=e.AWAY_SCORE.iloc[0])
        b = e.BEST_BACK_PRICE_1_MIN_PRIOR.to_numpy(float)
        l = e.BEST_LAY_PRICE_1_MIN_PRIOR.to_numpy(float)
        q, price = quote(b, l, e.LAST_PREPLAY_PRICE.to_numpy(float), e.TOTAL_MATCHED_VOLUME.to_numpy(float))
        e = e.assign(q=q, price=price)
        # runner -> home / away
        rk = np.array([team_key(r, comp) for r in e.RUNNER_NAME])
        e = e.assign(is_home=(rk == kh), is_away=(rk == ka))
        # ---- handicap: own-runner convention (runner score + HANDICAP vs opponent); home line h
        hc = e[e.MARKET_NAME.eq("Handicap") & (e.is_home | e.is_away)]
        if len(hc) and kh and ka and kh != ka:
            hh = np.where(hc.is_home, hc.HANDICAP, -hc.HANDICAP)
            tab = pd.DataFrame(dict(h=hh, home=hc.is_home.to_numpy(), q=hc.q.to_numpy(), price=hc.price.to_numpy(),
                                    won=hc.IS_WINNER.to_numpy()))
            rec.update(_ladder(tab, "home", "hc"))
        # ---- totals: Over/Under at line L; "first" side = Over
        tp = e[e.MARKET_NAME.eq("Total Points") & e.RUNNER_NAME.isin(["Over", "Under"])]
        if len(tp):
            tab = pd.DataFrame(dict(h=tp.HANDICAP.to_numpy(float), home=tp.RUNNER_NAME.eq("Over").to_numpy(),
                                    q=tp.q.to_numpy(), price=tp.price.to_numpy(), won=tp.IS_WINNER.to_numpy()))
            rec.update(_ladder(tab, "over", "tot", increasing=False, scale=13.0))
        # ---- head to head (winner incl. golden point)
        hth = e[e.MARKET_NAME.eq("Head To Head") & (e.is_home | e.is_away)]
        if len(hth) >= 2 and hth.is_home.any() and hth.is_away.any():
            qh, qa = hth[hth.is_home].q.iloc[0], hth[hth.is_away].q.iloc[0]
            if np.isfinite(qh) and np.isfinite(qa):
                rec.update(h2h_fair_home=qh / (qh + qa), h2h_over_round=qh + qa,
                           h2h_price_home=hth[hth.is_home].price.iloc[0], h2h_price_away=hth[hth.is_away].price.iloc[0])
        out.append(rec)
    return pd.DataFrame(out)


def _ladder(tab: pd.DataFrame, first: str, tag: str, increasing: bool = True, scale: float = 16.0) -> dict:
    """tab: rows (h, home=first-side runner?, q, price, won). Returns the closing line, its fair probability for the
    first side, the market median ("fair line") and the two prices. For handicaps the first side's probability rises with h;
    for totals P(over L) falls with L."""
    recs = []
    for h, grp in tab.groupby("h"):
        a = grp[grp.home]
        z = grp[~grp.home]
        qs = []
        if len(a) and np.isfinite(a.q.iloc[0]):
            qs.append(a.q.iloc[0])
        if len(z) and np.isfinite(z.q.iloc[0]):
            qs.append(1 - z.q.iloc[0])
        if not qs:
            continue
        recs.append(dict(h=h, p=float(np.mean(qs)), nq=len(qs),
                         pr_a=a.price.iloc[0] if len(a) else np.nan, pr_b=z.price.iloc[0] if len(z) else np.nan,
                         won_a=a.won.iloc[0] if len(a) else np.nan))
    if not recs:
        return {}
    L = pd.DataFrame(recs).sort_values("h").reset_index(drop=True)
    # Every quote implies a market median: handicap P(home covers h) = Phi((mu + h)/s) -> mu = s*Phi^-1(p) - h;
    # total P(over L) = Phi((mu - L)/s) -> mu = L + s*Phi^-1(p). The median over quotes with 0.1 < p < 0.9 resists
    # thin-market junk (a stray 50/50 quote far down the ladder).
    from scipy.stats import norm
    ok = (L.p > 0.1) & (L.p < 0.9)
    if not ok.any():
        return {}
    z = norm.ppf(L.p[ok].to_numpy())
    mus = (scale * z - L.h[ok].to_numpy()) if increasing else (L.h[ok].to_numpy() + scale * z)
    mu = float(np.median(mus))
    fair = -mu if increasing else mu
    L["dist"] = (L.h - fair).abs() + 0.01 * (L.nq < 2)
    j = int(L.dist.idxmin())
    if abs(L.p[j] - 0.5) > LINE_TOL:
        return {}
    return {f"{tag}_line": float(L.h[j]), f"{tag}_fair_p_{first}": float(L.p[j]), f"{tag}_fair_line": fair,
            f"{tag}_price_{first}": float(L.pr_a[j]), f"{tag}_price_other": float(L.pr_b[j]),
            f"{tag}_bf_won_{first}": L.won_a[j], f"{tag}_n_lines": len(L)}


# ------------------------------------------------------------------ 4. join to the fold predictions
def model_frame():
    import model
    import validate as V
    g = model.load_table()
    V.set_nmin(g)
    F = dict(np.load(PRIV / "search" / "final_forecasts.npz"))
    return g, F, V, model


def match(ev: pd.DataFrame, g: pd.DataFrame) -> pd.DataFrame:
    """Pass 1: same two teams (either orientation), table date within +-1 day of Betfair's event date.
    Pass 2 (reported separately): Betfair's EVENT_DATE is sometimes the day the event was listed, 2-9 days before
    kick-off; then the table game must be the only meeting of the pair from 1 day before to 10 days after that date,
    not already matched, and Betfair's settled score (when given) must agree with the table's (or at least its margin)."""
    import model
    gg = g[g.pool.isin(["NRL", "NRLW"]) & (g.year >= 2021)]
    idx = {}
    for i, r in gg.iterrows():
        idx.setdefault(frozenset((r.home, r.away)), []).append((r.day, i))
    res = {}
    for r in ev.itertuples():
        if not (isinstance(r.key_home, str) and isinstance(r.key_away, str)):
            res[r.event_id] = (-1, 0, "not a game (no two teams, e.g. Betfair test events)")
            continue
        key = frozenset((model.canon(r.key_home), model.canon(r.key_away)))
        d0 = date.fromisoformat(r.bf_date).toordinal()
        cand = sorted((abs(day - d0), i) for day, i in idx.get(key, []) if abs(day - d0) <= 1)
        res[r.event_id] = (cand[0][1], 1, "date+-1") if cand else (-1, 0, "")
    used = {v[0] for v in res.values() if v[0] >= 0}
    for r in ev.itertuples():
        if res[r.event_id][0] >= 0 or res[r.event_id][2]:
            continue
        key = frozenset((model.canon(r.key_home), model.canon(r.key_away)))
        d0 = date.fromisoformat(r.bf_date).toordinal()
        cand = [i for day, i in idx.get(key, []) if -1 <= day - d0 <= 10 and i not in used]
        why = "no table game of this pair within -1..+10 days"
        if len(cand) == 1:
            i = cand[0]
            hs, as_ = r.bf_home_score, r.bf_away_score
            ok = True
            if np.isfinite(hs) and np.isfinite(as_):
                th, ta = float(g.at[i, "home_score"]), float(g.at[i, "away_score"])
                if model.canon(r.key_home) != g.at[i, "home"]:
                    th, ta = ta, th
                # Betfair's score columns are sometimes shifted (e.g. 7-18 for 4-15); the margin must still agree
                ok = (hs, as_) == (th, ta) or hs - as_ == th - ta
            if ok:
                res[r.event_id] = (i, 2, "listing date, unique game within +10 days")
                used.add(i)
                continue
            why = "score disagrees"
        res[r.event_id] = (-1, 0, why)
    m = pd.DataFrame([dict(event_id=k, g_index=v[0], match_pass=v[1], match_note=v[2]) for k, v in res.items()])
    return ev.merge(m, on="event_id")


def fold_missing_rerun(g, F, need):
    """Re-run the model's own walk-forward (validate.forecasts) if any needed fold prediction is missing."""
    miss = [i for i in need if not (np.isfinite(F["m"][i]) and np.isfinite(F["t"][i]))]
    if not miss:
        return F, 0
    import validate as V
    F2, _ = V.forecasts(g)
    return F2, len(miss)


def _median(x, p):
    o = np.argsort(x)
    return float(x[o][np.searchsorted(np.cumsum(p[o]), 0.5)])


def model_probs(ev: pd.DataFrame, g, F, V, model) -> pd.DataFrame:
    """For each matched event: model P(home covers closing line), P(over closing total), P(home wins), all from the
    year's walk-forward distribution settings (validate.dist_settings on years Y-6..Y-1)."""
    settings = {}
    out = []
    for r in ev[ev.g_index >= 0].itertuples():
        i = int(r.g_index)
        Y = int(g.at[i, "year"])
        pool = g.at[i, "pool"]
        if Y not in settings:
            settings[Y] = V.dist_settings(g, F["m"], F["t"], Y)
        st, lumps = settings[Y]
        s = st[pool]
        mu_m, mu_t = float(F["m"][i]), float(F["t"][i])
        sdm, sdt = V.sd_for(s, np.array([mu_m]), np.array([mu_t]), None)
        lm, _ = lumps["W" if pool in V.WOMEN else "M"]
        Pm = model.pmf(np.array([mu_m]), sdm, model.MGRID, lm)[0]
        Pt = V.mixture_totals(Pm[None, :], [mu_m], [mu_t], sdm, sdt, s)[0]
        swap = model.canon(r.key_home) != g.at[i, "home"]        # Betfair home is the table's away side
        M = -model.MGRID if swap else model.MGRID                   # margin from Betfair-home's view
        am = float(g.at[i, "margin"]) * (-1 if swap else 1)
        at = float(g.at[i, "total"])
        rec = dict(event_id=r.event_id, season=Y, pool=pool, rlp_date=g.at[i, "date"], swap=bool(swap),
                   actual_margin=am, actual_total=at, model_exp_margin=mu_m * (-1 if swap else 1), model_exp_total=mu_t,
                   model_median_margin=_median(M, Pm), model_median_total=_median(model.TGRID, Pt))
        pw, pl = Pm[M > 0].sum(), Pm[M < 0].sum()
        rec["p_home_win"] = pw / max(pw + pl, 1e-12)
        if np.isfinite(getattr(r, "hc_line", np.nan)):
            h = r.hc_line
            pc, pp = Pm[M + h > 0].sum(), Pm[M + h == 0].sum()
            rec.update(p_home_cover=pc / max(1 - pp, 1e-12), home_covered=float(am + h > 0) if am + h != 0 else np.nan)
        if np.isfinite(getattr(r, "tot_line", np.nan)):
            L = r.tot_line
            po, pp = Pt[model.TGRID > L].sum(), Pt[model.TGRID == L].sum()
            rec.update(p_over=po / max(1 - pp, 1e-12), over_won=float(at > L) if at != L else np.nan)
        rec["home_won"] = float(am > 0) if am != 0 else np.nan
        out.append(rec)
    return ev.merge(pd.DataFrame(out), on="event_id", how="left")


# ------------------------------------------------------------------ 5. the test
def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (c - h, c + h)


FAMILIES = {
    # family: (model p of first side, market fair p of first side, outcome of first side, line, price first, other)
    "HANDICAP": ("p_home_cover", "hc_fair_p_home", "home_covered", "hc_line", "hc_price_home", "hc_price_other"),
    "TOTAL": ("p_over", "tot_fair_p_over", "over_won", "tot_line", "tot_price_over", "tot_price_other"),
    "WINNER": ("p_home_win", "h2h_fair_home", "home_won", None, "h2h_price_home", "h2h_price_away"),
}


def long_rows(T: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for fam, (pm, pk, y, ln, pa, pb) in FAMILIES.items():
        sub = T[T[pm].notna() & T[pk].notna()] if pm in T else T.iloc[:0]
        for r in sub.itertuples():
            p, q, out = getattr(r, pm), getattr(r, pk), getattr(r, y)
            first = p > 0.5
            price = getattr(r, pa) if first else getattr(r, pb)
            rows.append(dict(event_id=r.event_id, comp=r.comp, season=r.season, family=fam, p_model=p, p_market=q,
                             y=out, pick_first=first, edge=abs(p - 0.5), hit=(out if first else 1 - out)
                             if np.isfinite(out) else np.nan, price=price))
    return pd.DataFrame(rows)


def boot_ci(stat, games, B=NBOOT, seed=3):
    """Game-level bootstrap of a statistic over per-game arrays (stat takes an index array)."""
    rng = np.random.default_rng(seed)
    ug, inv = np.unique(games, return_inverse=True)
    members = [np.flatnonzero(inv == k) for k in range(len(ug))]
    vals = []
    for _ in range(B):
        pick = rng.integers(0, len(ug), len(ug))
        ix = np.concatenate([members[k] for k in pick])
        vals.append(stat(ix))
    v = np.array(vals)
    return float(np.nanquantile(v, 0.025)), float(np.nanquantile(v, 0.975))


def summary(Lr: pd.DataFrame, T: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    rows, draws = [], 0
    for comp in ["ALL", "NRL", "NRLW"]:
        for fam in ["ALL_LINES", "HANDICAP", "TOTAL", "WINNER"]:
            s = Lr if comp == "ALL" else Lr[Lr.comp == comp]
            s = s[s.family.isin(["HANDICAP", "TOTAL"])] if fam == "ALL_LINES" else s[s.family == fam]
            s = s[s.y.notna()]
            if not len(s):
                continue
            base = dict(table="hit_rate", competition=comp, family=fam, games=s.event_id.nunique(),
                        brier_model=float(((s.p_model - s.y) ** 2).mean()),
                        brier_market=float(((s.p_market - s.y) ** 2).mean()), brier_half=0.25)
            for e in EDGES:
                t = s[s.edge >= e]
                rec = dict(base, min_edge=e, picks=len(t), hits=int(t.hit.sum()))
                rec["hit_rate"] = rec["hits"] / len(t) if len(t) else np.nan
                rec["wilson_lo"], rec["wilson_hi"] = wilson(rec["hits"], len(t))
                rec["break_even"] = BREAK_EVEN
                pr = t[t.price.notna()]
                rec["priced_picks"] = len(pr)
                if len(pr):
                    prof = np.where(pr.hit == 1, pr.price - 1, -1.0)
                    profn = np.where(pr.hit == 1, (pr.price - 1) * (1 - COMMISSION), -1.0)
                    rec["mean_price"] = float(pr.price.mean())
                    rec["price_break_even_net"] = float(np.mean(1 / (1 + (pr.price - 1) * (1 - COMMISSION))))
                    rec["roi_gross"] = float(prof.mean())
                    rec["roi_net_5pc"] = float(profn.mean())
                    if len(pr) >= 10:
                        ev_ = pr.event_id.to_numpy()
                        rec["roi_net_lo"], rec["roi_net_hi"] = boot_ci(lambda ix: profn[ix].mean(), ev_)
                        draws += NBOOT
                    hv = t.hit.to_numpy(float)
                    if len(t) >= 10:
                        rec["hit_boot_lo"], rec["hit_boot_hi"] = boot_ci(lambda ix: hv[ix].mean(), t.event_id.to_numpy())
                        draws += NBOOT
                rows.append(rec)
    # closing line as a forecast vs the model
    M = T[T.g_index >= 0]
    for comp in ["ALL", "NRL", "NRLW"]:
        s = M if comp == "ALL" else M[M.comp == comp]
        a = s[s.hc_fair_line.notna() & s.model_exp_margin.notna()]
        if len(a):
            mkt = -a.hc_fair_line          # home handicap -h means the market expects home by h
            rows.append(dict(table="mae", competition=comp, family="HANDICAP", games=len(a),
                             mae_closing_line=float((mkt - a.actual_margin).abs().mean()),
                             mae_closing_line_traded=float((-a.hc_line - a.actual_margin).abs().mean()),
                             mae_model_mean=float((a.model_exp_margin - a.actual_margin).abs().mean()),
                             mae_model_median=float((a.model_median_margin - a.actual_margin).abs().mean()),
                             rmse_closing_line=float(np.sqrt(((mkt - a.actual_margin) ** 2).mean())),
                             rmse_model_mean=float(np.sqrt(((a.model_exp_margin - a.actual_margin) ** 2).mean())),
                             corr_model_vs_line=float(np.corrcoef(mkt, a.model_exp_margin)[0, 1]),
                             mean_model_minus_line=float((a.model_exp_margin - mkt).mean())))
        a = s[s.tot_fair_line.notna() & s.model_exp_total.notna()]
        if len(a):
            rows.append(dict(table="mae", competition=comp, family="TOTAL", games=len(a),
                             mae_closing_line=float((a.tot_fair_line - a.actual_total).abs().mean()),
                             mae_closing_line_traded=float((a.tot_line - a.actual_total).abs().mean()),
                             mae_model_mean=float((a.model_exp_total - a.actual_total).abs().mean()),
                             mae_model_median=float((a.model_median_total - a.actual_total).abs().mean()),
                             rmse_closing_line=float(np.sqrt(((a.tot_fair_line - a.actual_total) ** 2).mean())),
                             rmse_model_mean=float(np.sqrt(((a.model_exp_total - a.actual_total) ** 2).mean())),
                             corr_model_vs_line=float(np.corrcoef(a.tot_fair_line, a.model_exp_total)[0, 1]),
                             mean_model_minus_line=float((a.model_exp_total - a.tot_fair_line).mean())))
    # calibration (deciles) of the market's head-to-head probability and the model's, on the same games
    w = Lr[(Lr.family == "WINNER") & Lr.y.notna()]
    for who, col in (("market_h2h", "p_market"), ("model", "p_model")):
        b = np.clip((w[col] * 10).astype(int), 0, 9)
        for k, grp in w.groupby(b):
            rows.append(dict(table="calibration_home_win", competition="ALL", family=who, decile=int(k), games=len(grp),
                             mean_pred=float(grp[col].mean()), observed=float(grp.y.mean())))
    # hit rate of the model's side by season (all games, edge >= 0), with the market's base rate for reference
    for fam in ("HANDICAP", "TOTAL"):
        w = Lr[(Lr.family == fam) & Lr.y.notna()]
        for yr, grp in w.groupby("season"):
            lo, hi = wilson(int(grp.hit.sum()), len(grp))
            rows.append(dict(table="by_season", competition="ALL", family=fam, season=int(yr), games=len(grp),
                             hit_rate=float(grp.hit.mean()), wilson_lo=lo, wilson_hi=hi,
                             first_side_rate=float(grp.y.mean()), model_first_side_share=float(grp.pick_first.mean())))
    # calibration of the fair probability at the closing handicap / total line (should be ~0.5 and ~50% observed)
    for fam in ("HANDICAP", "TOTAL"):
        w = Lr[(Lr.family == fam) & Lr.y.notna()]
        rows.append(dict(table="market_at_closing_line", competition="ALL", family=fam, games=len(w),
                         mean_pred=float(w.p_market.mean()), observed=float(w.y.mean())))
    return pd.DataFrame(rows), draws


def test():
    g, F, V, model = model_frame()
    d = load_prices()
    ev = events(d)
    ev = match(ev, g)
    F, reran = fold_missing_rerun(g, F, ev.g_index[ev.g_index >= 0].astype(int).tolist())
    T = model_probs(ev, g, F, V, model)
    T["season_label"] = T.file.str.extract(r"_(\d{4})_")[0]
    # Betfair settlement agreement at the closing lines (our outcomes come from the RLP scores the model is tested on)
    agree = {}
    for fam, y, bw in (("HANDICAP", "home_covered", "hc_bf_won_home"), ("TOTAL", "over_won", "tot_bf_won_over")):
        a = T[T[y].notna() & T[bw].notna()]
        agree[fam] = (int((a[y] == a[bw]).sum()), len(a))
    score_agree = T[(T.g_index >= 0) & T.bf_home_score.notna()]
    sc_ok = int(((score_agree.bf_home_score - score_agree.bf_away_score) == score_agree.actual_margin).sum())
    Lr = long_rows(T[T.g_index >= 0])
    S, draws = summary(Lr, T)
    # match report by competition-season
    mr = T[~T.match_note.str.startswith("not a game")].groupby(["comp", "season_label"]).agg(
                                                 events=("event_id", "size"),
                                                 matched=("g_index", lambda x: int((x >= 0).sum())),
                                                 with_handicap_line=("hc_line", lambda x: int(x.notna().sum())),
                                                 with_total_line=("tot_line", lambda x: int(x.notna().sum())))
    mr = mr.reset_index()
    for r in mr.itertuples():
        S = pd.concat([S, pd.DataFrame([dict(table="match_rate", competition=r.comp, family=r.season_label,
                                             games=r.events, matched=r.matched, with_handicap_line=r.with_handicap_line,
                                             with_total_line=r.with_total_line)])], ignore_index=True)
    facts = [("bootstrap_draws", draws), ("betfair_events", len(T)),
             ("not_games", int(T.match_note.str.startswith("not a game").sum())),
             ("matched_pass1_date_pm1", int((T.match_pass == 1).sum())),
             ("matched_pass2_listing_date", int((T.match_pass == 2).sum())), ("unmatched_games", int(
                 ((T.g_index < 0) & ~T.match_note.str.startswith("not a game")).sum())),
             ("fold_predictions_rerun", int(reran)),
             ("handicap_settlement_agree", agree["HANDICAP"][0]), ("handicap_settlement_n", agree["HANDICAP"][1]),
             ("total_settlement_agree", agree["TOTAL"][0]), ("total_settlement_n", agree["TOTAL"][1]),
             ("score_agree", sc_ok), ("score_n", len(score_agree)),
             ("always_under_hit_rate", float(1 - Lr[(Lr.family == "TOTAL") & Lr.y.notna()].y.mean())),
             ("always_home_cover_hit_rate", float(Lr[(Lr.family == "HANDICAP") & Lr.y.notna()].y.mean()))]
    S = pd.concat([S, pd.DataFrame([dict(table="fact", competition="ALL", family=k, value=v) for k, v in facts])],
                  ignore_index=True)
    RES.mkdir(exist_ok=True)
    # repository: aggregate tables only (no per-game lines or prices). closing_line_test.csv = the test itself
    # (hit rates, Brier, returns by competition, family and minimum edge); closing_line_summary.csv = closing line
    # vs model as forecasts (MAE), calibration, match rates and run facts.
    hit = S[S.table == "hit_rate"].dropna(axis=1, how="all")
    hit.to_csv(RES / "closing_line_test.csv", index=False, float_format="%.5f")
    S[S.table != "hit_rate"].dropna(axis=1, how="all").to_csv(RES / "closing_line_summary.csv", index=False,
                                                               float_format="%.5f")
    T["matched"] = (T.g_index >= 0).astype(int)
    # private full table (with prices and market probabilities)
    CDIR.mkdir(parents=True, exist_ok=True)
    T.to_csv(CDIR / "closing_joined_private.csv", index=False)
    Lr.to_csv(CDIR / "closing_long_private.csv", index=False)
    alias_table().to_csv(CDIR / "alias_table.csv", index=False)
    um = T[T.g_index < 0][["comp", "season_label", "bf_date", "bf_home", "bf_away", "key_home", "key_away", "match_note"]]
    um.to_csv(CDIR / "unmatched.csv", index=False)
    info = dict(events=len(T), matched=int((T.g_index >= 0).sum()), matched_pass2=int((T.match_pass == 2).sum()),
                unmatched=len(um), not_games=int(T.match_note.str.startswith("not a game").sum()),
                reran_missing_folds=reran,
                bootstrap_draws=draws, settlement_agreement=agree, score_agreement=[sc_ok, len(score_agree)])
    (CDIR / "run_info.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))
    pd.set_option("display.width", 250)
    print(S.to_string())
    return T, Lr, S


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("download", "all"):
        download()
    if what in ("test", "all"):
        test()
