#!/usr/bin/env python3
"""Ice hockey CLOSING-LINE TEST (18 December 2026; owner decision of 18 Dec 2026, evaluation only).

The model is NOT changed here. Closing lines and prices are used only to evaluate the walk-forward (out-of-time)
predictions of the frozen model (v4 in REPORT.md). Nothing from this file feeds back into params.json, state.csv,
pools.csv, the fold predictions or any model choice.

Usage (from the repository root):
  python3 research/model_boost_2026_12_17/ice_hockey/closing.py download   # fetch raw closing-line files (cached)
  python3 research/model_boost_2026_12_17/ice_hockey/closing.py test       # parse, join, predict, test
  python3 research/model_boost_2026_12_17/ice_hockey/closing.py all        # both

Raw price files and the per-game joined table stay private in
  ~/sports_private_data/model_boost_2026_12_17/ice_hockey/closing/
Only summary tables are written to ./results/ (closing_line_test.csv, closing_line_summary.csv).

Sources (tried 18 Dec 2026):
  * sportsbookreviewsonline.com NHL archive pages (original source; HTML tables, seasons 2010-11 .. 2022-23, the last
    one only to 27 Nov 2022). Columns: closing moneyline, a single puck-line column with its price, closing total with
    its price.
  * Hugging Face dataset minmaxxxer/nhl-closing-odds-2025-26 and minmaxxxer/nhl-odds-2026-27 (CC-BY-4.0; LABELLED
    WORKAROUND, a third-party compilation: consensus no-vig closing probabilities from ~20 bookmakers, no raw prices).
  * Tried and not used: data.mendeley.com 5mygfmbjsj (NHL 2026-27 moneyline only; Cloudflare challenge on the file,
    not bypassed); aussportsbetting.com (Cloudflare challenge, not attempted per instructions); Betfair data hub (no
    hockey files listed); Kaggle/GitHub (only paid samples of 20 rows); no free public KHL/SHL/Liiga/DEL closing sets.
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model as M  # noqa: E402
import validate as V  # noqa: E402  (the model's own walk-forward code; imported, never modified)

PRIV = V.PRIV
CL = os.path.join(PRIV, "closing")
RES = V.RES
UA = "Mozilla/5.0 (research script)"
BREAKEVEN = 0.5238
THRESH = (0.0, 0.03, 0.05, 0.08)
N_BOOT = 20000
SEED = 20261218

SBR_SEASONS = ["2015-16", "2016-17", "2017-18", "2018-19", "2019-20", "2021", "2021-22", "2022-23"]
SBR_URL = "https://www.sportsbookreviewsonline.com/scoresoddsarchives/nhl-odds-{s}/"
HF_FILES = [("minmaxxxer/nhl-closing-odds-2025-26", "nhl_2025_26_closing_odds.csv"),
            ("minmaxxxer/nhl-closing-odds-2025-26", "README.md"),
            ("minmaxxxer/nhl-odds-2026-27", "nhl_2026_27_odds.csv"),
            ("minmaxxxer/nhl-odds-2026-27", "README.md")]

# ------------------------------------------------------------------ explicit alias table (source name -> table name)
SBR_ALIAS = {
    "Anaheim": "Anaheim Ducks", "Arizona": "Arizona Coyotes", "Arizonas": "Arizona Coyotes", "Phoenix": "Arizona Coyotes",
    "Boston": "Boston Bruins", "Buffalo": "Buffalo Sabres", "Calgary": "Calgary Flames", "Carolina": "Carolina Hurricanes",
    "Chicago": "Chicago Blackhawks", "Colorado": "Colorado Avalanche", "Columbus": "Columbus Blue Jackets",
    "Dallas": "Dallas Stars", "Detroit": "Detroit Red Wings", "Edmonton": "Edmonton Oilers", "Florida": "Florida Panthers",
    "Los Angeles": "Los Angeles Kings", "LosAngeles": "Los Angeles Kings", "Minnesota": "Minnesota Wild",
    "Montreal": "Montreal Canadiens", "NY Islanders": "New York Islanders", "NYIslanders": "New York Islanders",
    "NY Rangers": "New York Rangers", "NYRangers": "New York Rangers", "Nashville": "Nashville Predators",
    "New Jersey": "New Jersey Devils", "NewJersey": "New Jersey Devils", "Ottawa": "Ottawa Senators",
    "Philadelphia": "Philadelphia Flyers", "Pittsburgh": "Pittsburgh Penguins", "San Jose": "San Jose Sharks",
    "SanJose": "San Jose Sharks", "Seattle": "Seattle Kraken", "Seattle Kraken": "Seattle Kraken",
    "SeattleKraken": "Seattle Kraken", "St. Louis": "St. Louis Blues", "St.Louis": "St. Louis Blues",
    "Tampa": "Tampa Bay Lightning", "Tampa Bay": "Tampa Bay Lightning", "TampaBay": "Tampa Bay Lightning",
    "Toronto": "Toronto Maple Leafs", "Vancouver": "Vancouver Canucks", "Vegas": "Vegas Golden Knights",
    "Washington": "Washington Capitals", "Winnipeg": "Winnipeg Jets", "WinnipegJets": "Winnipeg Jets",
    "Atlanta": "Atlanta Thrashers",
}
HF_ALIAS = {"Utah Hockey Club": "Utah Mammoth", "Utah HC": "Utah Mammoth", "Montréal Canadiens": "Montreal Canadiens",
            "St Louis Blues": "St. Louis Blues"}


# ------------------------------------------------------------------ download (cached, 1.5 s between requests)
def _get(url, path, receipts):
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        status = "cached"
    else:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
        if b"Just a moment..." in body[:2000] or b"challenge-platform" in body[:5000]:
            receipts.append(dict(url=url, file="", status="blocked (challenge page); not bypassed", sha256="",
                                 retrieved_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
            return False
        open(path, "wb").write(body)
        status = "downloaded"
        time.sleep(1.5)
    receipts.append(dict(url=url, file=os.path.relpath(path, CL), status=status,
                         sha256=hashlib.sha256(open(path, "rb").read()).hexdigest(),
                         retrieved_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(os.path.getmtime(path)))))
    return True


def cmd_download():
    os.makedirs(os.path.join(CL, "sbr"), exist_ok=True)
    os.makedirs(os.path.join(CL, "hf"), exist_ok=True)
    rec = []
    for s in SBR_SEASONS:
        _get(SBR_URL.format(s=s), os.path.join(CL, "sbr", f"nhl-odds-{s}.htm"), rec)
    for ds, fn in HF_FILES:
        _get(f"https://huggingface.co/datasets/{ds}/resolve/main/{fn}",
             os.path.join(CL, "hf", ds.replace("/", "_") + "__" + fn), rec)
    pd.DataFrame(rec).to_csv(os.path.join(CL, "receipts.csv"), index=False)
    print(pd.DataFrame(rec)[["file", "status"]].to_string())


# ------------------------------------------------------------------ parse
def _num(x):
    x = str(x).strip()
    return float(x) if re.fullmatch(r"-?\d+(\.\d+)?", x) else np.nan


def _dec(a):
    """American odds -> decimal odds."""
    a = np.asarray(a, float)
    return np.where(a > 0, 1 + a / 100.0, 1 + 100.0 / np.abs(a))


def parse_sbr():
    out = []
    for s in SBR_SEASONS:
        p = os.path.join(CL, "sbr", f"nhl-odds-{s}.htm")
        if not os.path.exists(p):
            continue
        h = open(p, encoding="utf8", errors="replace").read()
        rows = []
        for tr in re.findall(r"<tr.*?</tr>", h, re.S):
            c = [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if len(c) == 16 and c[2] in ("V", "H", "N"):
                rows.append(c)
        y1 = int(s[:4])
        for a, b in zip(rows[0::2], rows[1::2]):
            if a[0] != b[0]:
                raise ValueError(f"unpaired rows in {s}: {a[:4]} {b[:4]}")
            mmdd = int(a[0])
            mo, dy = mmdd // 100, mmdd % 100
            yr = y1 if (len(s) == 4 or mo >= 10) else y1 + 1  # 2019-20 bubble (Jul-Sep 2020) falls in y1+1
            out.append(dict(source="SBR", season=s, date=f"{yr:04d}-{mo:02d}-{dy:02d}", neutral=int(a[2] == "N"),
                            away_src=a[3], home_src=b[3], away_score=_num(a[7]), home_score=_num(b[7]),
                            ml_away=_num(a[9]), ml_home=_num(b[9]),
                            pl_home=_num(b[10]), pl_price_home=_num(b[11]), pl_away=_num(a[10]), pl_price_away=_num(a[11]),
                            tot=_num(b[14]) if np.isfinite(_num(b[14])) else _num(a[14]),
                            tot_price_v=_num(a[15]), tot_price_h=_num(b[15])))
    d = pd.DataFrame(out)
    d["away"] = d.away_src.map(SBR_ALIAS)
    d["home"] = d.home_src.map(SBR_ALIAS)
    return d


def sbr_total_orientation(d):
    """SBR lists one total price per row; which row carries the OVER price is a file convention. Decide it from the
    data (the implied over probability must correlate positively with the over outcome) - a format check, not a fit."""
    t = d.home_score + d.away_score
    ok = np.isfinite(d.tot) & np.isfinite(d.tot_price_v) & np.isfinite(d.tot_price_h) & (t != d.tot)
    over = (t[ok] > d.tot[ok]).astype(float)
    pv = 1 / _dec(d.tot_price_v[ok])
    ph = 1 / _dec(d.tot_price_h[ok])
    p_over_if_v = pv / (pv + ph)
    corr = float(np.corrcoef(p_over_if_v, over)[0, 1])
    # second check that does not use outcomes: the over is likelier at low lines than at high lines
    pvv = 1 / _dec(d.tot_price_v)
    pvh = 1 / _dec(d.tot_price_h)
    pV = pvv / (pvv + pvh)
    lowhigh = (float(np.nanmean(pV[d.tot <= 5.0])), float(np.nanmean(pV[d.tot >= 7.0])))
    return ("V" if corr > 0 else "H"), corr, int(ok.sum()), lowhigh


def parse_hf():
    fr = []
    for ds, fn in HF_FILES:
        if not fn.endswith(".csv"):
            continue
        p = os.path.join(CL, "hf", ds.replace("/", "_") + "__" + fn)
        if not os.path.exists(p):
            continue
        x = pd.read_csv(p)
        x["source"] = "HF:" + ds
        fr.append(x)
    h = pd.concat(fr, ignore_index=True).drop_duplicates("game_id")
    d = pd.DataFrame(dict(source=h.source, season=h.season, date=h.date_et, neutral=0,
                          away_src=h.away_team, home_src=h.home_team, away_score=h.away_score, home_score=h.home_score,
                          mkt_p_home_win=h.close_home_win_prob, pl_home=h.close_spread_home,
                          mkt_p_home_cover=h.close_home_cover_prob, tot=h.close_total, mkt_p_over=h.close_over_prob,
                          start_utc=h.start_time_utc))
    d["away"] = d.away_src.map(lambda n: HF_ALIAS.get(n, n))
    d["home"] = d.home_src.map(lambda n: HF_ALIAS.get(n, n))
    return d


# ------------------------------------------------------------------ join to the results table (date +-1 day, teams, score)
def join(src, g):
    g = g[g.comp.isin(["NHL", "NHL Preseason"])].copy()
    g["gday"] = pd.to_datetime(g.date).map(pd.Timestamp.toordinal)
    key = {}
    for i, r in g.iterrows():
        key.setdefault((r.home, r.away), []).append(i)
    rows = []
    for _, s in src.iterrows():
        sday = pd.Timestamp(s.date).toordinal()
        best = None
        for flip in (False, True):
            hm, aw = (s.away, s.home) if flip else (s.home, s.away)
            for i in key.get((hm, aw), []):
                dd = g.at[i, "gday"] - sday
                if abs(dd) <= 1:
                    hs, as_ = (s.away_score, s.home_score) if flip else (s.home_score, s.away_score)
                    score_ok = (g.at[i, "hg"] == hs) and (g.at[i, "ag"] == as_)
                    cand = (not score_ok, abs(dd), flip, i)
                    if best is None or cand < best:
                        best = cand
            if best is not None and not flip and not best[0]:
                break
        if best is None:
            rows.append(dict(**s.to_dict(), gi=-1, flipped=False, score_ok=False))
        else:
            rows.append(dict(**s.to_dict(), gi=best[3], flipped=best[2], score_ok=not best[0]))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ out-of-time distributions (the model's own walk code)
def oot_distributions(d, gi):
    """Full final-margin / final-total distributions for rows gi of the results table d, each from ratings updated on
    earlier dates only (M.rate) and the calibration refitted on 1 January of the game's year from earlier years
    (walk_cals.pkl written by validate.py walk; refitted with validate.cal_fit if the cache does not match)."""
    import pickle
    params = json.load(open(os.path.join(PRIV, "rater_params.json")))
    f = M.rate(d, params)
    X = M.rest_features(f, d.stage.to_numpy())
    cp = os.path.join(PRIV, "walk_cals.pkl")
    cached = pickle.load(open(cp, "rb")) if os.path.exists(cp) else {}
    cals = cached["cals"] if cached.get("key") == V._cal_cache_key(d, params) else {}
    yr = d.year.to_numpy()
    comps = d.comp.to_numpy()
    PM = np.zeros((len(gi), 2 * M.G - 1))
    PT = np.zeros((len(gi), 2 * M.G))
    refits = []
    for y in sorted(set(yr[gi])):
        if y not in cals:
            cals[y] = V.cal_fit(d, f, X, y)
            refits.append(int(y))
        sel = np.where(yr[gi] == y)[0]
        ix = gi[sel]
        pm, pt, _ = V.apply_cal(cals[y], comps[ix], f["lh"][ix], f["la"][ix], X[ix], f["mu"][ix])
        PM[sel], PT[sel] = pm, pt
    return PM, PT, refits


# ------------------------------------------------------------------ statistics
def wilson(k, n):
    return V.wilson(k, n)


def boot(win, ret, rng, B=N_BOOT, chunk=1000):
    """Game-level bootstrap (one bet per game per market, so resampling bets = resampling games)."""
    n = len(win)
    if n == 0:
        return (np.nan,) * 4, 0
    hr, rr = [], []
    dec = ~np.isnan(win)
    for s0 in range(0, B, chunk):
        b = min(chunk, B - s0)
        ix = rng.integers(0, n, (b, n))
        w = win[ix]
        dm = dec[ix]
        hr.append(np.nansum(w, axis=1) / np.maximum(dm.sum(axis=1), 1))
        if ret is not None:
            rr.append(ret[ix].mean(axis=1))
    hr = np.concatenate(hr)
    lo_h, hi_h = np.percentile(hr, [2.5, 97.5])
    if ret is not None:
        rr = np.concatenate(rr)
        lo_r, hi_r = np.percentile(rr, [2.5, 97.5])
    else:
        lo_r = hi_r = np.nan
    return (lo_h, hi_h, lo_r, hi_r), B * n


def american_to_dec(a):
    return np.where(np.isfinite(a), _dec(np.where(np.isfinite(a), a, 100.0)), np.nan)


def build_bets(j, PM, PT):
    """One row per game and market with the model's side, its conditional probability, outcome and price."""
    mg = (j.hg - j.ag).to_numpy(float)
    tt = (j.hg + j.ag).to_numpy(float)
    bets = []
    # puck line / handicap: home covers if margin + L > 0
    L = j.pl_home_t.to_numpy(float)
    ok = np.isfinite(L)
    pc = np.where(ok, M.p_margin_gt(PM, np.where(ok, -L, 0)), np.nan)
    pp = np.where(ok, M.p_margin_eq(PM, np.where(ok, -L, 0)), np.nan)
    bets.append(_side_rows(j, "HANDICAP (puck line)", pc, pp, mg + L, j.pl_dec_home_t, j.pl_dec_away_t,
                           j.mkt_p_home_cover_t, L))
    T = j.tot.to_numpy(float)
    ok = np.isfinite(T)
    po = np.where(ok, M.p_total_gt(PT, np.where(ok, T, 0)), np.nan)
    pq = np.where(ok, M.p_total_eq(PT, np.where(ok, T, 0)), np.nan)
    bets.append(_side_rows(j, "TOTAL", po, pq, tt - T, j.tot_dec_over, j.tot_dec_under, j.mkt_p_over, T))
    ph = M.p_margin_gt(PM, 0.0)
    bets.append(_side_rows(j, "WINNER (moneyline)", ph, np.zeros(len(j)), mg, j.ml_dec_home_t, j.ml_dec_away_t,
                           j.mkt_p_home_win_t, np.zeros(len(j))))
    return pd.concat(bets, ignore_index=True)


def _side_rows(j, fam, p_first, p_push, diff, dec_first, dec_second, mkt_first, line):
    p_first = np.asarray(p_first, float)
    p_push = np.asarray(p_push, float)
    cond = p_first / np.clip(1 - p_push, 1e-9, None)
    first = cond >= 0.5
    p_side = np.where(first, cond, 1 - cond)
    diff = np.asarray(diff, float)
    res = np.where(diff == 0, np.nan, np.where(first, diff > 0, diff < 0).astype(float))
    d1 = np.asarray(dec_first, float)
    d2 = np.asarray(dec_second, float)
    dec = np.where(first, d1, d2)
    m1 = np.asarray(mkt_first, float)
    mkt_side = np.where(first, m1, 1 - m1)
    ret = np.where(np.isnan(res), 0.0, np.where(res == 1, dec - 1, -1.0))
    fair_dec = 1 / mkt_side
    ret_fair = np.where(np.isnan(res), 0.0, np.where(res == 1, fair_dec - 1, -1.0))
    return pd.DataFrame(dict(source=j.source.values, comp=j.comp.values, year=j.year.values, family=fam,
                             line=np.asarray(line, float), p_first=cond, p_side=p_side, edge=p_side - 0.5,
                             side_first=first, win=res, dec=dec, ret=ret, mkt_p_first=m1, mkt_p_side=mkt_side,
                             ret_fair=ret_fair, have=np.isfinite(cond) & np.isfinite(np.asarray(line, float))))


def summarise(bets, rng):
    rows = []
    draws = 0
    periods = [("2016-2026 all", None), ("2016-2019 (model-choice years)", range(2016, 2020)),
               ("2020-2026 (untouched)", range(2020, 2027))]
    for (src_label, src_mask) in (("SBR 2016-2022 (closing prices)", bets.source.eq("SBR")),
                                  ("HF consensus 2025-26/2026-27 (no-vig probs, workaround)", bets.source.str.startswith("HF"))):
        # sources are never pooled here: one has closing prices, the other only no-vig probabilities
        for per, ys in periods:
            for fam in bets.family.unique():
                b0 = bets[src_mask & bets.family.eq(fam) & bets.have & (True if ys is None else bets.year.isin(list(ys)))]
                if len(b0) < 30:
                    continue
                for strat in ("model side", "edge vs market"):
                    for t in THRESH:
                        if strat == "model side":
                            b = b0[b0.edge >= t - 1e-12]
                        else:
                            e = b0.p_side - b0.mkt_p_side  # model side's prob minus market no-vig prob of that side
                            b = b0[np.isfinite(e) & (e >= t - 1e-12)]
                        if len(b) < 20:
                            continue
                        w = b.win.to_numpy(float)
                        n_dec = int(np.isfinite(w).sum())
                        k = int(np.nansum(w))
                        lo, hi = wilson(k, n_dec)
                        (blo, bhi, _, _), nd = boot(w, None, rng)
                        draws += nd
                        if src_label.startswith("SBR"):  # real closing prices; bets without a price are left out of ROI
                            pr = b[np.isfinite(b.dec)]
                            ret = pr.ret.to_numpy(float)
                            basis = "closing price"
                            be = round(float((1 / pr.dec).mean()), 4)
                        else:  # consensus no-vig probabilities only: return at fair odds, before any bookmaker margin
                            pr = b[np.isfinite(b.ret_fair)]
                            ret = pr.ret_fair.to_numpy(float)
                            basis = "no-vig fair price (before margin)"
                            be = round(float(pr.mkt_p_side.mean()), 4)
                        (_, _, rlo, rhi), nd = boot(pr.win.to_numpy(float), ret, rng)
                        draws += nd
                        dd = b[np.isfinite(b.win)]
                        mk = dd[np.isfinite(dd.mkt_p_side)]
                        rows.append(dict(
                            source=src_label, period=per, family=fam, strategy=strat, threshold=t, bets=len(b),
                            decided=n_dec, pushes=len(b) - n_dec, hits=k, hit_rate=round(k / max(n_dec, 1), 4),
                            wilson_lo=round(lo, 4), wilson_hi=round(hi, 4), boot_lo=round(blo, 4), boot_hi=round(bhi, 4),
                            beats_52_38=bool(lo > BREAKEVEN and blo > BREAKEVEN),
                            bets_with_price=len(pr), mean_breakeven_at_price=be,
                            # 52.38% is the -110 break-even; puck lines and moneylines are not priced at -110, so the
                            # honest bar is the mean break-even of the prices actually taken
                            beats_price_breakeven=bool(lo > be), return_basis=basis,
                            roi=round(float(ret.mean()), 4), roi_lo=round(rlo, 4), roi_hi=round(rhi, 4),
                            roi_beats_0=bool(rlo > 0),
                            # HF has no prices: what the fair-price return would be after a typical 4.5% two-way
                            # overround taken proportionally (price = fair / 1.045)
                            roi_if_4_5pct_overround=np.nan if basis == "closing price" else round((1 + float(ret.mean())) / 1.045 - 1, 4),
                            roi_if_4_5pct_overround_lo=np.nan if basis == "closing price" else round((1 + rlo) / 1.045 - 1, 4),
                            roi_if_4_5pct_overround_hi=np.nan if basis == "closing price" else round((1 + rhi) / 1.045 - 1, 4),
                            brier_model=round(float(((dd.p_side - dd.win) ** 2).mean()), 4), brier_coin=0.25,
                            brier_market_same_games=round(float(((mk.mkt_p_side - mk.win) ** 2).mean()), 4),
                            brier_model_same_games=round(float(((mk.p_side - mk.win) ** 2).mean()), 4)))
    return pd.DataFrame(rows), draws


def head_to_head(bets, rng):
    """Model vs market as forecasters of the same binary event (first side = home cover / over / home win), on
    decided games: Brier and log loss, and a game-bootstrap interval of the Brier difference."""
    rows = []
    draws = 0
    for src_label, sm in (("SBR", bets.source.eq("SBR")), ("HF", bets.source.str.startswith("HF")),
                          ("all", bets.source.notna())):
        for fam in bets.family.unique():
            b = bets[sm & bets.family.eq(fam) & bets.have & bets.year.between(2016, 2026)]
            b = b[np.isfinite(b.win) & np.isfinite(b.mkt_p_first)]
            if len(b) < 30:
                continue
            y = np.where(b.side_first, b.win, 1 - b.win)  # outcome of the first side
            pm_ = np.clip(b.p_first.to_numpy(float), 1e-6, 1 - 1e-6)
            pk = np.clip(b.mkt_p_first.to_numpy(float), 1e-6, 1 - 1e-6)
            bm, bk = (pm_ - y) ** 2, (pk - y) ** 2
            lm = -(y * np.log(pm_) + (1 - y) * np.log(1 - pm_))
            lk = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
            diff = bm - bk
            n = len(diff)
            bs = np.concatenate([diff[rng.integers(0, n, (1000, n))].mean(axis=1) for _ in range(N_BOOT // 1000)])
            draws += N_BOOT * n
            rows.append(dict(source=src_label, family=fam, games=n, brier_model=round(bm.mean(), 5),
                             brier_market=round(bk.mean(), 5), brier_diff=round(diff.mean(), 5),
                             brier_diff_lo=round(np.percentile(bs, 2.5), 5), brier_diff_hi=round(np.percentile(bs, 97.5), 5),
                             logloss_model=round(lm.mean(), 5), logloss_market=round(lk.mean(), 5),
                             corr_model_market=round(float(np.corrcoef(pm_, pk)[0, 1]), 4)))
    return pd.DataFrame(rows), draws


def market_calibration(bets):
    rows = []
    for fam in bets.family.unique():
        b = bets[bets.family.eq(fam) & bets.have & np.isfinite(bets.win) & np.isfinite(bets.mkt_p_first)
                 & bets.year.between(2016, 2026)]
        y = np.where(b.side_first, b.win, 1 - b.win)
        for who, p in (("market", b.mkt_p_first.to_numpy(float)), ("model", b.p_first.to_numpy(float))):
            bins = np.minimum((p * 10).astype(int), 9)
            for k in range(10):
                s = bins == k
                if s.sum() >= 20:
                    rows.append(dict(family=fam, forecaster=who, bin=f"{k/10:.1f}-{(k+1)/10:.1f}", n=int(s.sum()),
                                     mean_p=round(float(p[s].mean()), 4), observed=round(float(y[s].mean()), 4)))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ main test
def cmd_test():
    d = V.load()
    sbr = parse_sbr()
    orient, corr, n_or, lowhigh = sbr_total_orientation(sbr)
    assert orient == "V" and lowhigh[0] > lowhigh[1], "SBR total price orientation is ambiguous"
    hf = parse_hf()
    print("SBR rows", len(sbr), "HF rows", len(hf), "| SBR over price on row", orient, "corr", round(corr, 3), n_or)
    # unmapped names
    unm = sorted(set(sbr.away_src[sbr.away.isna()]) | set(sbr.home_src[sbr.home.isna()]))
    if unm:
        print("SBR names without alias:", unm)
    src = pd.concat([sbr, hf], ignore_index=True)
    j = join(src, d)
    j["matched"] = (j.gi >= 0) & j.score_ok
    # match report by source-season
    mr = j.groupby(["source", "season"]).agg(rows=("matched", "size"), matched=("matched", "sum"),
                                             team_date_only=("gi", lambda s: int(((s >= 0)).sum()))).reset_index()
    mr["team_date_only"] = mr.team_date_only - mr.matched
    mr["match_rate"] = (mr.matched / mr.rows).round(4)
    jm = j[j.matched].copy()
    gi = jm.gi.to_numpy(int)
    jm["comp"] = d.comp.to_numpy()[gi]
    jm["year"] = d.year.to_numpy()[gi]
    jm["hg"] = d.hg.to_numpy()[gi]
    jm["ag"] = d.ag.to_numpy()[gi]
    jm["tdate"] = d.date.to_numpy()[gi]
    # orient prices to the TABLE's home side
    f = jm.flipped.to_numpy(bool)

    def orient2(a, b):
        a, b = jm[a].to_numpy(float), jm[b].to_numpy(float)
        return np.where(f, b, a), np.where(f, a, b)
    for c in ("ml_home", "ml_away", "pl_price_home", "pl_price_away", "pl_home", "pl_away", "mkt_p_home_win",
              "mkt_p_home_cover"):
        if c not in jm:
            jm[c] = np.nan
    mlh, mla = orient2("ml_home", "ml_away")
    plh_price, pla_price = orient2("pl_price_home", "pl_price_away")
    plh, pla = orient2("pl_home", "pl_away")
    jm["ml_dec_home_t"], jm["ml_dec_away_t"] = american_to_dec(mlh), american_to_dec(mla)
    jm["pl_home_t"] = np.where(jm.source.eq("SBR"), plh, np.where(f, -jm.pl_home, jm.pl_home))
    jm["pl_dec_home_t"], jm["pl_dec_away_t"] = american_to_dec(plh_price), american_to_dec(pla_price)
    over_a = jm.tot_price_v if orient == "V" else jm.tot_price_h
    under_a = jm.tot_price_h if orient == "V" else jm.tot_price_v
    jm["tot_dec_over"] = american_to_dec(over_a.to_numpy(float))
    jm["tot_dec_under"] = american_to_dec(under_a.to_numpy(float))
    # market no-vig probabilities (SBR: from the two prices; HF: given)
    iv = lambda x: 1 / x  # noqa: E731
    sb = jm.source.eq("SBR").to_numpy()
    p_hw = iv(jm.ml_dec_home_t) / (iv(jm.ml_dec_home_t) + iv(jm.ml_dec_away_t))
    p_hc = iv(jm.pl_dec_home_t) / (iv(jm.pl_dec_home_t) + iv(jm.pl_dec_away_t))
    p_ov = iv(jm.tot_dec_over) / (iv(jm.tot_dec_over) + iv(jm.tot_dec_under))
    hw_hf = np.where(f, 1 - jm.mkt_p_home_win, jm.mkt_p_home_win)
    hc_hf = np.where(f, 1 - jm.mkt_p_home_cover, jm.mkt_p_home_cover)
    jm["mkt_p_home_win_t"] = np.where(sb, p_hw, hw_hf)
    jm["mkt_p_home_cover_t"] = np.where(sb, p_hc, hc_hf)
    jm["mkt_p_over"] = np.where(sb, p_ov, jm.mkt_p_over)
    # SBR puck line sanity: the two rows must be opposite (+-1.5)
    bad_pl = sb & np.isfinite(plh) & (np.abs(plh + pla) > 1e-9)
    jm.loc[bad_pl, "pl_home_t"] = np.nan
    # out-of-time predictions: test years only (2016-2026); 2010-2015 rows are excluded (rater tuned on 2012-2015)
    in_test = jm.year.between(2016, 2026).to_numpy()
    excluded_pre2016 = int((~in_test).sum())
    jm = jm[in_test].reset_index(drop=True)
    gi = jm.gi.to_numpy(int)
    PM, PT, refits = oot_distributions(d, gi)
    # check against the stored fold predictions (same model, same games)
    fp = pd.read_csv(os.path.join(PRIV, "fold_predictions.csv.gz"), usecols=["b_m-0.5", "b_t5.5", "b_em", "b_et"])
    chk = dict(max_abs_diff_p_home_win=float(np.nanmax(np.abs(M.p_margin_gt(PM, -0.5) - fp["b_m-0.5"].to_numpy()[gi]))),
               max_abs_diff_p_over55=float(np.nanmax(np.abs(M.p_total_gt(PT, 5.5) - fp["b_t5.5"].to_numpy()[gi]))),
               max_abs_diff_mean_total=float(np.nanmax(np.abs(PT @ M.TOTALS - fp["b_et"].to_numpy()[gi]))),
               fold_missing=int(np.isnan(fp["b_m-0.5"].to_numpy()[gi]).sum()), refits=refits)
    print("fold check", chk)
    # leakage audit: every matched game is predicted from ratings updated before its UTC date and a calibration
    # fitted on years < its year (M.rate / V.cal_fit); assert calendar consistency
    assert (pd.to_datetime(jm.tdate).dt.year == jm.year).all()
    bets = build_bets(jm, PM, PT)
    rng = np.random.default_rng(SEED)
    tab, draws1 = summarise(bets, rng)
    h2h, draws2 = head_to_head(bets, rng)
    cal = market_calibration(bets)
    # MAE: closing total line and closing puck line as forecasts vs the model's mean and median
    mg = (jm.hg - jm.ag).to_numpy(float)
    tt = (jm.hg + jm.ag).to_numpy(float)
    em = PM @ M.MARGINS
    et = PT @ M.TOTALS
    med_t = M.TOTALS[np.argmax(np.cumsum(PT, axis=1) >= 0.5, axis=1)]
    med_m = M.MARGINS[np.argmax(np.cumsum(PM, axis=1) >= 0.5, axis=1)]
    mae = []
    for src_label, sm in (("SBR", jm.source.eq("SBR")), ("HF", jm.source.str.startswith("HF")), ("all", jm.source.notna())):
        s = sm.to_numpy() & np.isfinite(jm.tot.to_numpy(float))
        mae.append(dict(source=src_label, target="total goals", games=int(s.sum()),
                        mae_closing_line=float(np.abs(jm.tot.to_numpy(float)[s] - tt[s]).mean()),
                        mae_model_mean=float(np.abs(et[s] - tt[s]).mean()),
                        mae_model_median=float(np.abs(med_t[s] - tt[s]).mean()),
                        mean_closing_line=float(jm.tot.to_numpy(float)[s].mean()), mean_model=float(et[s].mean()),
                        mean_actual=float(tt[s].mean())))
        s = sm.to_numpy() & np.isfinite(jm.pl_home_t.to_numpy(float))
        mae.append(dict(source=src_label, target="home margin (puck line taken as -spread)", games=int(s.sum()),
                        mae_closing_line=float(np.abs(-jm.pl_home_t.to_numpy(float)[s] - mg[s]).mean()),
                        mae_model_mean=float(np.abs(em[s] - mg[s]).mean()),
                        mae_model_median=float(np.abs(med_m[s] - mg[s]).mean()),
                        mean_closing_line=float(-jm.pl_home_t.to_numpy(float)[s].mean()), mean_model=float(em[s].mean()),
                        mean_actual=float(mg[s].mean())))
    mae = pd.DataFrame(mae).round(4)
    # private per-game table (prices stay private)
    keep = ["source", "season", "date", "tdate", "comp", "year", "home", "away", "hg", "ag", "flipped",
            "ml_dec_home_t", "ml_dec_away_t", "pl_home_t", "pl_dec_home_t", "pl_dec_away_t", "tot", "tot_dec_over",
            "tot_dec_under", "mkt_p_home_win_t", "mkt_p_home_cover_t", "mkt_p_over"]
    jj = jm[keep].copy()
    jj["model_p_home_win"] = M.p_margin_gt(PM, 0.0)
    jj["model_mean_margin"], jj["model_mean_total"] = em, et
    jj.to_csv(os.path.join(CL, "joined_games_private.csv.gz"), index=False)
    bets.to_csv(os.path.join(CL, "bets_private.csv.gz"), index=False)
    unmatched = j[~j.matched][["source", "season", "date", "home_src", "away_src", "gi"]]
    unmatched.to_csv(os.path.join(CL, "unmatched_private.csv"), index=False)
    # committed summary tables
    os.makedirs(RES, exist_ok=True)
    tab.to_csv(os.path.join(RES, "closing_line_test.csv"), index=False)
    summ = []
    for _, r in mr.iterrows():
        summ.append(dict(section="match", key=f"{r.source} {r.season}", value=f"{int(r.matched)}/{int(r.rows)}",
                         note=f"match_rate {r.match_rate}; team+date found but score differs {int(r.team_date_only)}"))
    summ.append(dict(section="match", key="excluded: matched but before 2016 (rater tuned on 2012-2015)",
                     value=excluded_pre2016, note=""))
    nb = bets[bets.have].groupby(["source", "comp", "family"]).size().reset_index(name="n")
    for _, r in nb.iterrows():
        summ.append(dict(section="games_by_competition", key=f"{r.source} | {r.comp} | {r.family}", value=int(r.n), note=""))
    sbj = jm[jm.source.eq("SBR")]
    for nm, a, b in (("moneyline", "ml_dec_home_t", "ml_dec_away_t"), ("puck line", "pl_dec_home_t", "pl_dec_away_t"),
                     ("total", "tot_dec_over", "tot_dec_under")):
        ov = (1 / sbj[a] + 1 / sbj[b] - 1).dropna()
        summ.append(dict(section="sbr_format", key=f"mean two-way overround, {nm}", value=round(float(ov.mean()), 4),
                         note=f"{len(ov)} games 2016-2022"))
    summ.append(dict(section="sbr_format", key="over price row", value=orient,
                     note=f"corr of implied P(over) with over outcome {corr:.3f} on {n_or} games; implied P(over on V row) "
                          f"{lowhigh[0]:.3f} at lines <= 5 vs {lowhigh[1]:.3f} at lines >= 7"))
    for k, v in chk.items():
        summ.append(dict(section="fold_check", key=k, value=v, note="recomputed OOT distribution vs stored fold predictions"))
    for _, r in mae.iterrows():
        for c in ("games", "mae_closing_line", "mae_model_mean", "mae_model_median", "mean_closing_line", "mean_model",
                  "mean_actual"):
            summ.append(dict(section="mae", key=f"{r.source} | {r.target} | {c}", value=r[c], note=""))
    for _, r in h2h.iterrows():
        for c in ("games", "brier_model", "brier_market", "brier_diff", "brier_diff_lo", "brier_diff_hi",
                  "logloss_model", "logloss_market", "corr_model_market"):
            summ.append(dict(section="model_vs_market", key=f"{r.source} | {r.family} | {c}", value=r[c],
                             note="first side = home cover / over / home win; decided games 2016-2026"))
    for _, r in cal.iterrows():
        summ.append(dict(section="calibration", key=f"{r.family} | {r.forecaster} | {r.bin}",
                         value=f"{r.mean_p} -> {r.observed}", note=f"n={r.n}"))
    summ.append(dict(section="monte_carlo", key="bootstrap_draws", value=int(draws1 + draws2),
                     note="game-bootstrap resamples (games x replicates) for closing-line intervals"))
    pd.DataFrame(summ).to_csv(os.path.join(RES, "closing_line_summary.csv"), index=False)
    print(mr.to_string())
    print(mae.to_string())
    print(h2h.to_string())
    show = tab[(tab.strategy == "model side")][["source", "period", "family", "threshold", "decided", "hit_rate",
                                                "wilson_lo", "wilson_hi", "boot_lo", "boot_hi",
                                                "mean_breakeven_at_price", "return_basis", "roi", "roi_lo", "roi_hi",
                                                "brier_model_same_games", "brier_market_same_games"]]
    pd.set_option("display.width", 250)
    print(show.to_string())
    print(tab[tab.strategy == "edge vs market"][["source", "period", "family", "threshold", "bets", "hit_rate",
                                                  "return_basis", "roi", "roi_lo", "roi_hi"]].to_string())
    print("bootstrap draws", draws1 + draws2)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("download", "all"):
        cmd_download()
    if cmd in ("test", "all"):
        cmd_test()
