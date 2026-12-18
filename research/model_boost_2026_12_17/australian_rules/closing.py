#!/usr/bin/env python3
"""Australian rules CLOSING-LINE TEST (owner decision, 18 December 2026). Evaluation only.

The model is NOT changed here: the walk-forward fold predictions (folds/walk_predictions.csv.gz, the chosen "boost") and
the model's own per-year residual distributions (validate.boost_probs, fitted on games before 1 January of each test year)
give P(side covers) at the market's closing line. Market data never enters a fit, a prior or a choice.

    python3 closing.py download   # Betfair Hub AFL/AFLW CSVs 2021-2026 + Squiggle "Punters" tips 2016-2026 (cached)
    python3 closing.py extract    # per game: closing handicap / total line, prices, match-odds probability (private)
    python3 closing.py test       # join, simulate, write results/closing_line_test.csv and closing_line_summary.csv
    python3 closing.py all

Sources (all public, no login; raw files stay private in ~/sports_private_data/.../australian_rules/closing/raw):
- Betfair Data Scientists "Sports and Racing CSV Files" (betfair-datascientists.github.io/data/dataListing, "free to download,
  no login required"): Betfair Exchange AFL 2021-2026 and AFLW 2021-2026, every market with best back/lay 60/30/1 minute
  before the start and the last pre-play traded price. The Handicap and Total Points markets are ladders of half-point lines.
- Squiggle API tips, source 5 "Punters" (an aggregate of bookmaker head-to-head odds): AFL only, a home margin and a home
  win probability per game, no prices and no total. Used only as a second market yardstick for 2016-2020.
- aussportsbetting.com's AFL workbook was the first choice but answers with a Cloudflare challenge (403); footywire's betting
  pages answer with a Turnstile CAPTCHA (503). Neither was got round, and no mirror of either was used.

How the closing line is read from the exchange ladder: every runner quoted with both a back and a lay price (lay/back <= 1.30)
at 1 minute before the start (else 30, else 60 minutes) gives a point (x, P(home margin > x)) or (x, P(total > x)) at the
mid-price. A weighted logistic fit through the points with 0.10 <= P <= 0.90 gives the market median; the closing line
used for the test is the half-point line nearest to that median (no pushes possible). The closing price of a side is its
best back price 1 minute before the start, else its last pre-play traded price.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../.."))
sys.path[:0] = [HERE, ROOT]
import validate as V  # noqa: E402  (the model's own walk-forward code: _fold, boost_probs, wilson)

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules/closing")
RAW = os.path.join(PRIV, "raw")
RES = os.path.join(HERE, "results")
UA = "Mozilla/5.0 (sports-research evaluation)"
BF_BASE = "https://betfair-datascientists.github.io/data/assets/"
BF_FILES = ["AFL_2021", "AFL_2022", "AFL_2023", "AFL_2024", "AFL_2025", "AFL_2026", "AFLW_2021", "AFLW_2022_(S6)",
            "AFLW_2022_(S7)", "AFLW_2023", "AFLW_2024", "AFLW_2025", "AFLW_2026"]
SQ_YEARS = range(2016, 2027)
DRAWS = 100_000
BOOT = 20_000
COMMISSION = 0.05          # Betfair base commission on net winnings, for the net-return line
BREAK_EVEN = 0.5238        # standard -110 / 1.91 line
THRS = (0.0, 0.03, 0.05, 0.08)

# ------------------------------------------------------------------ explicit alias table (Betfair / Squiggle -> games table)
ALIAS = {
    "Adelaide": "Adelaide", "Adelaide Crows": "Adelaide",
    "Brisbane": "Brisbane Lions", "Brisbane Lions": "Brisbane Lions",
    "Carlton": "Carlton", "Collingwood": "Collingwood", "Essendon": "Essendon", "Fremantle": "Fremantle",
    "Geelong": "Geelong", "Geelong Cats": "Geelong",
    "Gold Coast": "Gold Coast", "Gold Coast SUNS": "Gold Coast", "Gold Coast Suns": "Gold Coast",
    "GWS": "Greater Western Sydney", "GWS GIANTS": "Greater Western Sydney", "GWS Giants": "Greater Western Sydney",
    "Greater Western Sydney": "Greater Western Sydney",
    "Hawthorn": "Hawthorn", "Melbourne": "Melbourne", "North Melbourne": "North Melbourne", "Kangaroos": "North Melbourne",
    "Port Adelaide": "Port Adelaide", "Richmond": "Richmond", "St Kilda": "St Kilda",
    "Sydney": "Sydney", "Sydney Swans": "Sydney",
    "West Coast": "West Coast", "West Coast Eagles": "West Coast",
    "Western Bulldogs": "Western Bulldogs", "Footscray": "Western Bulldogs",
}
NOT_CLUBS = {"Victoria", "Western Australia"}   # AFL Origin / State games: not in the games table


def club(name) -> str | None:
    if not isinstance(name, str):
        return None
    t = re.sub(r"^v\s+", "", name.strip())
    t = re.sub(r"\s*\(W\)\s*$", "", t).strip()
    return ALIAS.get(t)


# ------------------------------------------------------------------ download
_last: dict[str, float] = {}


def get(url: str, path: str, min_gap: float = 1.5) -> str:
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    host = url.split("/")[2]
    wait = _last.get(host, 0) + min_gap - time.time()
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r:
        body = r.read()
        ctype = r.headers.get("Content-Type", "")
    if b"challenges.cloudflare.com" in body[:4000]:
        raise RuntimeError(f"bot challenge at {url}: not got round")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "wb") as f:
        f.write(body)
    os.replace(path + ".part", path)
    with open(os.path.join(RAW, "receipts.tsv"), "a") as f:
        f.write(f"{datetime.now(timezone.utc).isoformat()}\t{url}\t{len(body)}\t{ctype}\t{os.path.basename(path)}\n")
    return path


def cmd_download():
    os.makedirs(RAW, exist_ok=True)
    for f in BF_FILES:
        name = f + "_All_Markets.csv"
        url = BF_BASE + name.replace("(", "%28").replace(")", "%29")
        p = get(url, os.path.join(RAW, name))
        print(name, os.path.getsize(p))
    for y in SQ_YEARS:
        p = get(f"https://api.squiggle.com.au/?q=tips;year={y};source=5", os.path.join(RAW, f"squiggle_punters_{y}.json"))
        print("squiggle", y, len(json.load(open(p))["tips"]))


# ------------------------------------------------------------------ extract the closing line from the exchange ladder
def _mid_points(s: pd.DataFrame, home: str, kind: str):
    """(x, P(home margin > x) or P(total > x), weight) from two-sided quotes; latest snapshot per runner."""
    pts = []
    for r in s.itertuples():
        p = None
        for b, l in ((r.BEST_BACK_PRICE_1_MIN_PRIOR, r.BEST_LAY_PRICE_1_MIN_PRIOR),
                     (r.BEST_BACK_PRICE_30_MIN_PRIOR, r.BEST_LAY_PRICE_30_MIN_PRIOR),
                     (r.BEST_BACK_PRICE_60_MIN_PRIOR, r.BEST_LAY_PRICE_60_MIN_PRIOR)):
            if pd.notna(b) and pd.notna(l) and b > 1 and l >= b and l / b <= 1.30:
                p = 0.5 * (1 / b + 1 / l)
                w = 1.0 / max(1 / b - 1 / l, 0.005)
                break
        if p is None:
            continue
        h = float(r.HANDICAP)
        if kind == "HANDICAP":
            if club(r.RUNNER_NAME) == home:      # home covers if margin + h > 0  ->  P(margin > -h)
                pts.append((-h, p, w))
            else:                                # away covers if -margin + h > 0 ->  P(margin > h) = 1 - p
                pts.append((h, 1 - p, w))
        else:
            if str(r.RUNNER_NAME).strip().lower() == "over":
                pts.append((h, p, w))
            elif str(r.RUNNER_NAME).strip().lower() == "under":
                pts.append((h, 1 - p, w))
    return pts


def _fit_median(pts):
    """Weighted least squares on logit(P) = a + b x over points with 0.10 <= P <= 0.90; median = -a/b (b < 0)."""
    P = [(x, p, w) for x, p, w in pts if 0.10 <= p <= 0.90]
    if len(P) < 2:
        return None
    x = np.array([q[0] for q in P])
    if np.ptp(x) == 0:
        return None
    p = np.array([q[1] for q in P])
    w = np.array([q[2] for q in P])
    y = np.log(p / (1 - p))
    X = np.column_stack([np.ones_like(x), x])
    a, b = np.linalg.lstsq(X * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)[0]
    if b >= 0:
        return None
    m = -a / b
    if m < x.min() - 10 or m > x.max() + 10:
        return None
    return float(m), float(a), float(b), int(len(P))


def _status(r) -> int | None:
    """Settlement from RUNNER_STATUS (IS_WINNER is 1 for every runner in much of the 2022 AFL file)."""
    st = str(r.RUNNER_STATUS).upper()
    return 1 if st == "WINNER" else (0 if st == "LOSER" else None)


def _price(s, runner_pred, h, other_pred, h_other):
    """Closing back price of one side of a line. Own best back if the runner was two-sided (lay/back <= 1.30) at 1 minute
    (else 30 minutes) before the start; otherwise the equivalent of laying the opposite runner of the same line,
    L/(L-1), if that runner was two-sided. Stale one-sided quotes (e.g. 1.01 or 1000) are not prices anyone could close at."""
    own = s[(s.HANDICAP == h) & s.RUNNER_NAME.map(runner_pred)]
    opp = s[(s.HANDICAP == h_other) & s.RUNNER_NAME.map(other_pred)]
    status = _status(own.iloc[0]) if len(own) else None
    for bcol, lcol in (("BEST_BACK_PRICE_1_MIN_PRIOR", "BEST_LAY_PRICE_1_MIN_PRIOR"),
                       ("BEST_BACK_PRICE_30_MIN_PRIOR", "BEST_LAY_PRICE_30_MIN_PRIOR")):
        if len(own):
            b, l = own.iloc[0][bcol], own.iloc[0][lcol]
            if pd.notna(b) and pd.notna(l) and b > 1 and l >= b and l / b <= 1.30:
                return float(b), status
        if len(opp):
            b, l = opp.iloc[0][bcol], opp.iloc[0][lcol]
            if pd.notna(b) and pd.notna(l) and b > 1 and l >= b and l / b <= 1.30:
                return float(l / (l - 1)), status
    return np.nan, status


def _mo_prob(s, home, away):
    """De-vigged P(home win) from Match Odds mid prices 1 minute before (else 30/60, else last traded)."""
    pr = {}
    for r in s.itertuples():
        p = None
        for b, l in ((r.BEST_BACK_PRICE_1_MIN_PRIOR, r.BEST_LAY_PRICE_1_MIN_PRIOR),
                     (r.BEST_BACK_PRICE_30_MIN_PRIOR, r.BEST_LAY_PRICE_30_MIN_PRIOR),
                     (r.BEST_BACK_PRICE_60_MIN_PRIOR, r.BEST_LAY_PRICE_60_MIN_PRIOR)):
            if pd.notna(b) and pd.notna(l) and b > 1 and l >= b:
                p = 0.5 * (1 / b + 1 / l)
                break
        if p is None and pd.notna(r.LAST_PREPLAY_PRICE) and r.LAST_PREPLAY_PRICE > 1:
            p = 1 / r.LAST_PREPLAY_PRICE
        c = club(r.RUNNER_NAME)
        key = "H" if c == home else ("A" if c == away else "D")
        if p is not None:
            pr[key] = p
    if "H" not in pr or "A" not in pr:
        return np.nan
    return pr["H"] / (pr["H"] + pr["A"])


def cmd_extract():
    rows, unmapped = [], []
    cols = ["EVENT_DATE", "PATH", "EVENT_ID", "MARKET_ID", "MARKET_NAME", "RUNNER_NAME", "HANDICAP", "IS_WINNER", "RUNNER_STATUS", "HOME_TEAM",
            "AWAY_TEAM", "HOME_SCORE", "AWAY_SCORE", "BEST_BACK_PRICE_60_MIN_PRIOR", "BEST_LAY_PRICE_60_MIN_PRIOR",
            "BEST_BACK_PRICE_30_MIN_PRIOR", "BEST_LAY_PRICE_30_MIN_PRIOR", "BEST_BACK_PRICE_1_MIN_PRIOR",
            "BEST_LAY_PRICE_1_MIN_PRIOR", "TOTAL_MATCHED_VOLUME", "LAST_PREPLAY_PRICE"]
    for fn in BF_FILES:
        path = os.path.join(RAW, fn + "_All_Markets.csv")
        d = pd.read_csv(path, encoding="utf-8-sig", low_memory=False, usecols=cols)
        d = d[d.MARKET_NAME.isin(["Handicap", "Total Points", "Match Odds"])]
        comp = "AFLW" if fn.startswith("AFLW") else "AFL"
        file_season = fn.split("_")[1]
        for eid, g in d.groupby("EVENT_ID"):
            g0 = g.iloc[0]
            prefix = str(g0.PATH).split("/")[0]
            home, away = club(g0.HOME_TEAM), club(g0.AWAY_TEAM)
            if home is None or away is None:
                unmapped.append(dict(comp=comp, file=fn, path=g0.PATH, home=g0.HOME_TEAM, away=g0.AWAY_TEAM, prefix=prefix))
                continue
            ed = str(g0.EVENT_DATE)
            day = date.fromisoformat(ed[:10]) if re.match(r"\d{4}-", ed) else datetime.strptime(ed, "%d/%m/%Y").date()
            rec = dict(comp=comp, file=fn, file_season=file_season, path_prefix=prefix, event_id=int(eid), bf_date=day.isoformat(),
                       bf_home=home, bf_away=away, bf_hs=g0.HOME_SCORE, bf_as=g0.AWAY_SCORE)
            # handicap ladder (one market per event; if several, the one with most quoted runners)
            for mname, kind in (("Handicap", "HANDICAP"), ("Total Points", "TOTAL")):
                s_all = g[g.MARKET_NAME == mname]
                if s_all.empty:
                    continue
                best = None
                for mid, s in s_all.groupby("MARKET_ID"):
                    pts = _mid_points(s, home, kind)
                    fit = _fit_median(pts)
                    if fit and (best is None or fit[3] > best[1][3]):
                        best = (s, fit)
                if best is None:
                    rec[f"{kind}_n_points"] = 0
                    continue
                s, (m, a, b, npts) = best
                x = math.floor(m) + 0.5
                pm = 1 / (1 + math.exp(-(a + b * x)))
                if kind == "HANDICAP":
                    is_h, is_a = (lambda n: club(n) == home), (lambda n: club(n) == away)
                    ph, wh = _price(s, is_h, -x, is_a, x)
                    pa, wa = _price(s, is_a, x, is_h, -x)
                    rec.update(hc_median=m, hc_line=x, hc_mkt_p_home=pm, hc_price_home=ph, hc_price_away=pa,
                               hc_winner_home=wh, hc_winner_away=wa, HANDICAP_n_points=npts)
                else:
                    is_o, is_u = (lambda n: str(n).strip().lower() == "over"), (lambda n: str(n).strip().lower() == "under")
                    po, wo = _price(s, is_o, x, is_u, x)
                    pu, wu = _price(s, is_u, x, is_o, x)
                    rec.update(tot_median=m, tot_line=x, tot_mkt_p_over=pm, tot_price_over=po, tot_price_under=pu,
                               tot_winner_over=wo, tot_winner_under=wu, TOTAL_n_points=npts)
            mo = g[g.MARKET_NAME == "Match Odds"]
            if not mo.empty:
                rec["mo_p_home"] = _mo_prob(mo, home, away)
            rows.append(rec)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(PRIV, "market_games.csv"), index=False)
    pd.DataFrame(unmapped).to_csv(os.path.join(PRIV, "unmapped_events.csv"), index=False)
    print(out.groupby(["comp", "file_season"]).agg(events=("event_id", "size"), hc=("hc_line", "count"), tot=("tot_line", "count"),
                                                   mo=("mo_p_home", "count")).to_string())
    print("unmapped events:", len(unmapped))


# ------------------------------------------------------------------ join + test
def _match(mk: pd.DataFrame, d: pd.DataFrame, date_col: str, h_col: str, a_col: str, comp_col: str | None,
           comp_fixed: str | None = None, score_cols: tuple[str, str] | None = None):
    """Row index in the games table. Stage 1: same competition, same club pair (either order), date within +-1 day;
    nearest wins. Stage 2 (Betfair only; its EVENT_DATE is sometimes the day the market was listed, up to 12 days early):
    same competition and pair, the game up to 14 days AFTER the listed date, and the identical final score."""
    gi, flip, basis = [], [], []
    key = {}
    for i, r in enumerate(d[["comp", "home", "away", "day"]].itertuples(index=False)):
        key.setdefault((r.comp, frozenset((r.home, r.away))), []).append((r.day, i))
    for r in mk.itertuples():
        comp = comp_fixed or getattr(r, comp_col)
        day = date.fromisoformat(getattr(r, date_col)).toordinal()
        h, a = getattr(r, h_col), getattr(r, a_col)
        pool = key.get((comp, frozenset((h, a))), [])
        cands = [(abs(dd - day), i) for dd, i in pool if abs(dd - day) <= 1]
        b = "date+-1"
        if not cands and score_cols is not None:
            hs, as_ = getattr(r, score_cols[0]), getattr(r, score_cols[1])
            if pd.notna(hs) and pd.notna(as_):
                cands = [(dd - day, i) for dd, i in pool if 0 <= dd - day <= 14 and
                         ((d.home.iat[i] == h and d.hs.iat[i] == hs and d.as_.iat[i] == as_) or
                          (d.home.iat[i] == a and d.hs.iat[i] == as_ and d.as_.iat[i] == hs))]
                b = "score+listed_date<=14d_before"
        if not cands:
            gi.append(-1)
            flip.append(False)
            basis.append("unmatched")
            continue
        i = min(cands)[1]
        gi.append(i)
        flip.append(d.home.iat[i] != h)
        basis.append(b)
    return np.array(gi), np.array(flip), np.array(basis)


def _boot_ci(game_ids, vals, rng, B=BOOT, stat="mean"):
    """Game-level bootstrap 95% interval of the mean of vals (rows of one game resampled together)."""
    if len(vals) == 0:
        return (np.nan, np.nan)
    codes, inv = np.unique(game_ids, return_inverse=True)
    G = len(codes)
    s = np.bincount(inv, weights=vals, minlength=G)
    n = np.bincount(inv, minlength=G).astype(float)
    ix = rng.integers(0, G, (B, G))
    r = s[ix].sum(axis=1) / n[ix].sum(axis=1)
    return (float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975)))


def cmd_test(draws=DRAWS, seed=20261218):
    d, f = V._fold()
    mu = f[["boost_m", "boost_t"]].to_numpy()
    _, models = V.boost_probs(d, mu)
    mk = pd.read_csv(os.path.join(PRIV, "market_games.csv"))
    gi, flip, basis = _match(mk, d, "bf_date", "bf_home", "bf_away", "comp", score_cols=("bf_hs", "bf_as"))
    mk["gi"], mk["flip"], mk["match_basis"] = gi, flip, basis
    # ---- match report by competition-season
    mk["season"] = mk.bf_date.str[:4].astype(int)
    match_rep = mk.groupby(["comp", "season", "path_prefix"]).agg(events=("event_id", "size"), matched=("gi", lambda s: int((s >= 0).sum()))).reset_index()
    unm = pd.read_csv(os.path.join(PRIV, "unmapped_events.csv")) if os.path.getsize(os.path.join(PRIV, "unmapped_events.csv")) > 1 else pd.DataFrame()
    m = mk[mk.gi >= 0].copy()
    # games in the table (2021-2026) without a Betfair event
    tbl = d[(d.year >= 2021)]
    have = set(m.gi)
    miss = tbl[~tbl.index.isin(have)].groupby(["comp", "year"]).size().rename("games_without_market").reset_index()
    # ---- orientation: everything in the games table's home/away
    flipm = m.flip.to_numpy()
    sgn = np.where(flipm, -1.0, 1.0)
    m["hc_median_t"] = sgn * m.hc_median          # market median of the table-home margin
    m["hc_line_t"] = np.where(flipm, -m.hc_line, m.hc_line)  # threshold x: table-home covers iff margin > x
    m["hc_p_home_t"] = np.where(flipm, 1 - m.hc_mkt_p_home, m.hc_mkt_p_home)
    m["hc_price_home_t"] = np.where(flipm, m.hc_price_away, m.hc_price_home)
    m["hc_price_away_t"] = np.where(flipm, m.hc_price_home, m.hc_price_away)
    m["hc_bfwin_home_t"] = np.where(flipm, m.hc_winner_away, m.hc_winner_home)
    m["mo_p_home_t"] = np.where(flipm, 1 - m.mo_p_home, m.mo_p_home)
    rng = np.random.default_rng(seed)
    recs, nd = [], 0
    for r in m.itertuples():
        i = int(r.gi)
        Y = int(d.year.iat[i])
        comp = d.comp.iat[i]
        if not np.isfinite(mu[i]).all() or Y not in models:
            continue
        h, a = models[Y].m[comp].simulate(mu[i, 0], mu[i, 1], draws, rng, final=bool(d.final.iat[i]))
        nd += draws
        ms, ts = h - a, h + a
        margin, total = float(d.margin.iat[i]), float(d.total.iat[i])
        base = dict(gi=i, comp=comp, year=Y, date=d.date.iat[i], home=d.home.iat[i], away=d.away.iat[i], margin=margin, total=total,
                    final=int(d.final.iat[i]), model_m=mu[i, 0], model_t=mu[i, 1],
                    score_check=int((not np.isfinite(r.bf_hs)) or ({int(r.bf_hs), int(r.bf_as)} == {int(d.hs.iat[i]), int(d.as_.iat[i])})))
        pw = float((ms > 0).mean())
        pl = float((ms < 0).mean())
        base.update(model_p_home_win=pw / max(pw + pl, 1e-9), mkt_p_home_win=r.mo_p_home_t)
        if pd.notna(r.hc_line_t):
            x = float(r.hc_line_t)
            p_home = float((ms > x).mean())
            side_home = p_home > 0.5
            p_side = p_home if side_home else 1 - p_home
            won = (margin > x) if side_home else (margin < x)
            price = r.hc_price_home_t if side_home else r.hc_price_away_t
            recs.append(dict(base, family="HANDICAP", line=x, mkt_median=r.hc_median_t, mkt_p_first=r.hc_p_home_t, p_first=p_home,
                             y_first=float(margin > x), side="HOME" if side_home else "AWAY", p_side=p_side, won=float(won), price=price,
                             bf_agree=(np.nan if pd.isna(r.hc_bfwin_home_t) or final_et(d, i) else float(int(r.hc_bfwin_home_t) == int(margin > x)))))
        if pd.notna(r.tot_line):
            x = float(r.tot_line)
            p_over = float((ts > x).mean())
            side_over = p_over > 0.5
            recs.append(dict(base, family="TOTAL", line=x, mkt_median=r.tot_median, mkt_p_first=r.tot_mkt_p_over, p_first=p_over,
                             y_first=float(total > x), side="OVER" if side_over else "UNDER", p_side=p_over if side_over else 1 - p_over,
                             won=float((total > x) if side_over else (total < x)),
                             price=r.tot_price_over if side_over else r.tot_price_under,
                             bf_agree=(np.nan if pd.isna(r.tot_winner_over) or final_et(d, i) else float(int(r.tot_winner_over) == int(total > x)))))
    R = pd.DataFrame(recs)
    R.to_csv(os.path.join(PRIV, "closing_joined_private.csv"), index=False)   # per-game prices: private only
    # ---- Squiggle Punters (AFL, 2016-2026): margin + win probability, no prices
    sq = []
    for y in SQ_YEARS:
        p = os.path.join(RAW, f"squiggle_punters_{y}.json")
        if os.path.exists(p):
            for t in json.load(open(p))["tips"]:
                sq.append(dict(date=str(t["date"])[:10], home=ALIAS.get(t["hteam"]), away=ALIAS.get(t["ateam"]), raw_home=t["hteam"],
                               raw_away=t["ateam"], hmargin=float(t["hmargin"]) if t.get("hmargin") not in (None, "") else np.nan,
                               hconf=float(t["hconfidence"]) / 100 if t.get("hconfidence") not in (None, "") else np.nan, year=y))
    SQ = pd.DataFrame(sq)
    sq_unmapped = SQ[SQ.home.isna() | SQ.away.isna()][["raw_home", "raw_away"]].drop_duplicates()
    SQ = SQ.dropna(subset=["home", "away"])
    sgi, sflip, _ = _match(SQ, d, "date", "home", "away", None, comp_fixed="AFL")
    SQ["gi"], SQ["flip"] = sgi, sflip
    sq_match = SQ.groupby("year").agg(tips=("gi", "size"), matched=("gi", lambda s: int((s >= 0).sum()))).reset_index()
    SQm = SQ[SQ.gi >= 0].copy()
    SQm["mkt_m"] = np.where(SQm.flip, -SQm.hmargin, SQm.hmargin)
    SQm["mkt_p"] = np.where(SQm.flip, 1 - SQm.hconf, SQm.hconf)
    SQm["margin"] = d.margin.to_numpy()[SQm.gi]
    SQm["model_m"] = mu[SQm.gi.to_numpy(), 0]
    SQm = SQm[np.isfinite(SQm.model_m)]
    # model win probability for Squiggle games: the analytic residual CDF of the same per-year residual model
    pwin = np.full(len(SQm), np.nan)
    for k, (gi_, y) in enumerate(zip(SQm.gi.to_numpy(), SQm.year.to_numpy())):
        if y in models:
            pm_, _ = models[y].m["AFL"].cdf_probs([mu[gi_, 0]], [mu[gi_, 1]], [0.0], [150.5])
            pwin[k] = pm_[0, 0]
    SQm["model_p"] = pwin
    SQm.to_csv(os.path.join(PRIV, "squiggle_punters_joined_private.csv"), index=False)
    # ================================================================== tables
    brng = np.random.default_rng(7)
    tests, summ = [], []

    def add_s(section, comp, family, metric, value, note=""):
        summ.append(dict(section=section, comp=comp, family=family, metric=metric, value=value, note=note))

    def hit_block(S, comp, family, period):
        for thr in THRS:
            s = S[(S.p_side - 0.5).abs() >= thr] if thr else S
            n, k = len(s), int(s.won.sum())
            lo, hi = V.wilson(k, n)
            blo, bhi = _boot_ci(s.gi.to_numpy(), s.won.to_numpy(), brng) if n else (np.nan, np.nan)
            pr = s[s.price.notna() & (s.price > 1)]
            prof = np.where(pr.won == 1, pr.price - 1, -1.0)
            profn = np.where(pr.won == 1, (pr.price - 1) * (1 - COMMISSION), -1.0)
            rlo, rhi = _boot_ci(pr.gi.to_numpy(), prof, brng) if len(pr) else (np.nan, np.nan)
            nlo, nhi = _boot_ci(pr.gi.to_numpy(), profn, brng) if len(pr) else (np.nan, np.nan)
            tests.append(dict(source="Betfair Exchange closing ladder", comp=comp, family=family, seasons=period, min_edge=thr,
                              n=n, games=int(s.gi.nunique()), hits=k, hit_rate=k / n if n else np.nan, wilson_lo=lo, wilson_hi=hi,
                              boot_lo=blo, boot_hi=bhi, beats_52_38=bool(n and lo > BREAK_EVEN),
                              model_expected_rate=float(s.p_side.mean()) if n else np.nan,
                              brier_model=float(((s.p_first - s.y_first) ** 2).mean()) if n else np.nan,
                              brier_market=float(((s.mkt_p_first - s.y_first) ** 2).mean()) if n else np.nan, brier_coin=0.25,
                              n_priced=int(len(pr)), mean_price=float(pr.price.mean()) if len(pr) else np.nan,
                              roi_gross=float(prof.mean()) if len(pr) else np.nan, roi_gross_lo=rlo, roi_gross_hi=rhi,
                              roi_net5=float(profn.mean()) if len(pr) else np.nan, roi_net5_lo=nlo, roi_net5_hi=nhi))

    for comp in ("AFL", "AFLW", "ALL"):
        Sc = R if comp == "ALL" else R[R.comp == comp]
        for fam in ("HANDICAP", "TOTAL", "BOTH"):
            S = Sc if fam == "BOTH" else Sc[Sc.family == fam]
            if len(S):
                hit_block(S, comp, fam, f"{int(S.year.min())}-{int(S.year.max())}")
    # by season, all games, threshold 0 (for stability)
    for (comp, y, fam), S in R.groupby(["comp", "year", "family"]):
        n, k = len(S), int(S.won.sum())
        lo, hi = V.wilson(k, n)
        tests.append(dict(source="Betfair Exchange closing ladder", comp=comp, family=fam, seasons=str(y), min_edge=0.0, n=n,
                          games=int(S.gi.nunique()), hits=k, hit_rate=k / n, wilson_lo=lo, wilson_hi=hi,
                          beats_52_38=bool(lo > BREAK_EVEN), model_expected_rate=float(S.p_side.mean()),
                          brier_model=float(((S.p_first - S.y_first) ** 2).mean()), brier_market=float(((S.mkt_p_first - S.y_first) ** 2).mean()),
                          brier_coin=0.25))
    T = pd.DataFrame(tests)
    T.to_csv(os.path.join(RES, "closing_line_test.csv"), index=False, float_format="%.4f")
    # ---- summary: matching, MAE, win-probability skill, market calibration, agreement checks, draws
    for _, r in match_rep.iterrows():
        add_s("match", r.comp, "", f"betfair_events_{r.season}_{r.path_prefix}", f"{r.matched}/{r.events}")
    for _, r in miss.iterrows():
        add_s("match", r.comp, "", f"table_games_without_betfair_event_{r.year}", int(r.games_without_market))
    if len(unm):
        for _, r in unm.groupby(["comp", "file", "prefix"]).size().reset_index().iterrows():
            add_s("match", r.comp, "", f"unmapped_non_club_events_{r.file}_{r.prefix}", int(r[0]), "AFL Origin / pre-season / state games")
    add_s("match", "ALL", "", "betfair_events_matched", f"{int((mk.gi >= 0).sum())}/{len(mk)}")
    for (c_, b_), n_ in mk.groupby(["comp", "match_basis"]).size().items():
        add_s("match", c_, "", f"match_basis_{b_}", int(n_))
    for r_ in mk[mk.gi < 0].itertuples():
        add_s("match", r_.comp, "", f"unmatched_event_{r_.bf_date}", f"{r_.bf_home} v {r_.bf_away} ({r_.path_prefix})")
    for _, r in sq_match.iterrows():
        add_s("match", "AFL", "", f"squiggle_punters_{r.year}", f"{r.matched}/{r.tips}")
    add_s("match", "AFL", "", "squiggle_unmapped_pairs", len(sq_unmapped))
    add_s("check", "ALL", "", "betfair_score_equals_table_share", float(R.drop_duplicates("gi").score_check.mean()))
    add_s("check", "ALL", "", "betfair_settlement_equals_table_grade_share", float(R.bf_agree.dropna().mean()), "finals with extra time excluded")
    for comp in ("AFL", "AFLW"):
        for fam, col_obs in (("HANDICAP", "margin"), ("TOTAL", "total")):
            S = R[(R.comp == comp) & (R.family == fam)]
            if not len(S):
                continue
            mod = S.model_m if fam == "HANDICAP" else S.model_t
            e_mod = (S[col_obs] - mod).abs()
            e_mkt = (S[col_obs] - S.mkt_median).abs()
            diff = (e_mod - e_mkt).to_numpy()
            lo, hi = _boot_ci(S.gi.to_numpy(), diff, brng)
            add_s("mae", comp, fam, "games", len(S))
            add_s("mae", comp, fam, "model_mae", float(e_mod.mean()))
            add_s("mae", comp, fam, "closing_median_mae", float(e_mkt.mean()))
            add_s("mae", comp, fam, "model_minus_closing_mae", float(diff.mean()), f"95% game bootstrap {lo:.2f} to {hi:.2f}")
            add_s("mae", comp, fam, "model_rmse", float(np.sqrt(((S[col_obs] - mod) ** 2).mean())))
            add_s("mae", comp, fam, "closing_median_rmse", float(np.sqrt(((S[col_obs] - S.mkt_median) ** 2).mean())))
            add_s("mae", comp, fam, "corr_model_vs_closing", float(np.corrcoef(mod, S.mkt_median)[0, 1]))
            # does the model add anything to the closing line? regress outcome - close on model - close
            dx = (mod - S.mkt_median).to_numpy()
            dy = (S[col_obs] - S.mkt_median).to_numpy()
            beta = float((dx @ dy) / (dx @ dx))
            add_s("mae", comp, fam, "slope_of_(result-close)_on_(model-close)", beta, "0 = model adds nothing beyond the close; 1 = model fully right")
    # win probability: model vs exchange match odds, games without a draw
    G = R.drop_duplicates("gi")
    for comp in ("AFL", "AFLW"):
        S = G[(G.comp == comp) & G.mkt_p_home_win.notna() & (G.margin != 0)]
        y = (S.margin > 0).astype(float)
        for nm, p in (("model", S.model_p_home_win.clip(1e-4, 1 - 1e-4)), ("closing_match_odds", S.mkt_p_home_win.clip(1e-4, 1 - 1e-4))):
            add_s("win_prob", comp, "WINNER", f"{nm}_logloss", float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()), f"n={len(S)}")
            add_s("win_prob", comp, "WINNER", f"{nm}_brier", float(((p - y) ** 2).mean()))
        # market calibration (match odds), quintiles
        q = pd.qcut(S.mkt_p_home_win, 5, duplicates="drop")
        for b, g in S.groupby(q, observed=True):
            add_s("market_calibration", comp, "WINNER", f"p_home_win_bin_{b.left:.2f}_{b.right:.2f}",
                  f"pred {g.mkt_p_home_win.mean():.3f} obs {(g.margin > 0).mean():.3f} n {len(g)}")
    for comp in ("AFL", "AFLW"):
        for fam in ("HANDICAP", "TOTAL"):
            S = R[(R.comp == comp) & (R.family == fam)]
            if len(S):
                add_s("market_calibration", comp, fam, "mean_market_p_first_side_at_line", float(S.mkt_p_first.mean()),
                      f"observed {S.y_first.mean():.3f}, n {len(S)}")
    # Squiggle Punters yardstick, by period
    for per, sel in (("2019-2020", SQm.year <= 2020), ("2021-2026", SQm.year >= 2021), ("2016-2026", SQm.year >= 2016)):
        S = SQm[sel & SQm.mkt_m.notna()]
        if not len(S):
            continue
        add_s("squiggle_punters", "AFL", "HANDICAP", f"{per}_games", len(S))
        add_s("squiggle_punters", "AFL", "HANDICAP", f"{per}_model_mae", float((S.margin - S.model_m).abs().mean()))
        add_s("squiggle_punters", "AFL", "HANDICAP", f"{per}_punters_mae", float((S.margin - S.mkt_m).abs().mean()))
        Sw = S[(S.margin != 0) & S.model_p.notna() & S.mkt_p.notna()]
        y = (Sw.margin > 0).astype(float)
        for nm, p in (("model", Sw.model_p.clip(1e-4, 1 - 1e-4)), ("punters", Sw.mkt_p.clip(1e-4, 1 - 1e-4))):
            add_s("squiggle_punters", "AFL", "WINNER", f"{per}_{nm}_logloss", float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()), f"n={len(Sw)}")
        # quasi-line: model side vs the Punters margin (not a bettable line, no prices)
        add_s("squiggle_punters", "AFL", "HANDICAP", f"{per}_model_side_vs_punters_margin_hit",
              float(((np.sign(S.model_m - S.mkt_m) * np.sign(S.margin - S.mkt_m)) > 0).mean()), "sign agreement, not a priced bet")
    add_s("simulation", "ALL", "", "closing_test_game_draws", int(nd), f"{draws} per matched game")
    add_s("simulation", "ALL", "", "bootstrap_resamples_per_interval", BOOT)
    add_s("simulation", "ALL", "", "seed", seed)
    pd.DataFrame(summ).to_csv(os.path.join(RES, "closing_line_summary.csv"), index=False)
    print(T[T.seasons.str.contains("-")].to_string())
    print(pd.DataFrame(summ).to_string())


def final_et(d, i):
    """True if a final went to extra time (level after regulation is not in the table; flag finals decided by < 7 points)."""
    return bool(d.final.iat[i]) and abs(float(d.margin.iat[i])) < 7


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("download", "all"):
        cmd_download()
    if cmd in ("extract", "all"):
        cmd_extract()
    if cmd in ("test", "all"):
        cmd_test()
