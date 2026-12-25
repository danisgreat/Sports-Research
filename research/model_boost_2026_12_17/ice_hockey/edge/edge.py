#!/usr/bin/env python3
"""Ice hockey beat-the-book round (18 December 2026). NHL first; European leagues only if a public price archive exists.

What this does (EDGE_SPEC.md):
  1. Information the score history does not contain, knowable before the game:
       * starting goalie and goalie quality (MoneyPuck shot files -> edge/goalies.py). Quality is a decayed, shrunk
         goals-saved-above-expected rate from games strictly BEFORE the date. Two variants of the starter:
           - "pred": the starter predicted from the schedule and earlier starts only (no lookahead; truly pre-game);
           - "actual": the goalie who actually started (an OPTIMISTIC UPPER BOUND: confirmed starters are usually
             public only a few hours before puck drop, after most openers are posted).
       * travel: great-circle km from the previous game's arena and time-zone shift (fixed arena table below;
         known from the schedule).
     These enter as a log-rate adjustment on top of the frozen v4 model (research/.../ice_hockey/model.py +
     validate.py), fitted walk-forward each 1 January on NHL games 2013..year-1 (never on prices).
  2. Earlier prices: sportsbookreviewsonline NHL archive OPENING and closing moneylines and totals with prices
     (2016-2022, development) and the Hugging Face consensus file (no-vig opening and closing probabilities,
     2025-26 and 2026-27, test). CLV and return at the opening price.
  3. Prices are used ONLY for evaluation and for choosing the betting RULE on development years (allowed by the spec);
     never as a model input, prior, feature or fitting target.

Protocol: every choice (hyper-parameters, feature set, bet rule) uses games up to 2022-12-31. Test years
2023-01-01..2026-12-15 are evaluated once with the frozen rule (`python3 edge.py test`).

Usage (from anywhere; at most 2 processes, OMP_NUM_THREADS=1):
  python3 goalies.py all        # download + goalie table
  python3 edge.py features      # per-game features + base distributions (private cache)
  python3 edge.py dev           # walk-forward model metrics + rule search on development years
  python3 edge.py test          # frozen rule on test years (run once)
"""
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
sys.path.insert(0, SPORT)
import model as M  # noqa: E402
import validate as V  # noqa: E402
import closing as C  # noqa: E402  (read-only reuse of the closing agent's alias tables and join)

PRIV = V.PRIV
EP = os.path.join(PRIV, "edge")
TAB = os.path.join(EP, "tables")
RES = os.path.join(HERE, "results")
os.makedirs(TAB, exist_ok=True)
os.makedirs(RES, exist_ok=True)
DEV_END = "2022-12-31"
TEST_START, TEST_END = "2023-01-01", "2026-12-15"
SEED = 20261218
N_BOOT = 10000

# ------------------------------------------------------------------ arenas (lat, lon, standard UTC offset)
ARENA = {
    "Anaheim Ducks": (33.808, -117.877, -8), "Arizona Coyotes": (33.532, -112.261, -7),
    "Boston Bruins": (42.366, -71.062, -5), "Buffalo Sabres": (42.875, -78.876, -5),
    "Calgary Flames": (51.037, -114.052, -7), "Carolina Hurricanes": (35.803, -78.722, -5),
    "Chicago Blackhawks": (41.881, -87.674, -6), "Colorado Avalanche": (39.749, -105.008, -7),
    "Columbus Blue Jackets": (39.969, -83.006, -5), "Dallas Stars": (32.790, -96.810, -6),
    "Detroit Red Wings": (42.341, -83.055, -5), "Edmonton Oilers": (53.547, -113.498, -7),
    "Florida Panthers": (26.158, -80.326, -5), "Los Angeles Kings": (34.043, -118.267, -8),
    "Minnesota Wild": (44.945, -93.101, -6), "Montreal Canadiens": (45.496, -73.569, -5),
    "Nashville Predators": (36.159, -86.778, -6), "New Jersey Devils": (40.734, -74.171, -5),
    "New York Islanders": (40.717, -73.726, -5), "New York Rangers": (40.750, -73.993, -5),
    "Ottawa Senators": (45.297, -75.927, -5), "Philadelphia Flyers": (39.901, -75.172, -5),
    "Pittsburgh Penguins": (40.439, -79.989, -5), "San Jose Sharks": (37.333, -121.901, -8),
    "Seattle Kraken": (47.622, -122.354, -8), "St. Louis Blues": (38.627, -90.203, -6),
    "Tampa Bay Lightning": (27.943, -82.452, -5), "Toronto Maple Leafs": (43.643, -79.379, -5),
    "Utah Mammoth": (40.768, -111.901, -7), "Vancouver Canucks": (49.278, -123.109, -8),
    "Vegas Golden Knights": (36.103, -115.178, -8), "Washington Capitals": (38.898, -77.021, -5),
    "Winnipeg Jets": (49.893, -97.144, -6),
}
ATLANTA = (33.757, -84.396, -5)  # the Winnipeg franchise played in Atlanta until spring 2011


def arena(team, date):
    if team == "Winnipeg Jets" and date < "2011-07-01":
        return ATLANTA
    return ARENA[team]


def km(a, b):
    la1, lo1, la2, lo2 = map(np.radians, (a[0], a[1], b[0], b[1]))
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(h))


# ------------------------------------------------------------------ goalie features
GQ_GRID = [(365.0, 600.0), (365.0, 1500.0), (730.0, 600.0), (730.0, 1500.0), (1460.0, 1500.0)]  # (half-life days, prior attempts)


def goalie_features(nhl, gg, half_life, prior):
    """For each NHL game row (table order by ts) give, per side: quality (GSAx per 100 unblocked attempts) of the
    actual starter and of the predicted starter, the team's norm (start-share weighted quality of its recent
    starters), a newcomer flag and 'starter also started yesterday'. Everything from games dated before the row's
    UTC date (same-date games never update each other)."""
    gg = gg.copy()
    gg["day"] = pd.to_datetime(gg.date).map(pd.Timestamp.toordinal)
    # MoneyPuck dates are local (ET) game days; the table uses UTC dates. Match on teams and date within +1 day.
    key = {}
    for i, r in enumerate(gg.itertuples(index=False)):
        key.setdefault((r.team, r.opp), []).append(i)
    gday = gg.day.to_numpy()
    rows_h = np.full(len(nhl), -1)
    rows_a = np.full(len(nhl), -1)
    nday = pd.to_datetime(nhl.date).map(pd.Timestamp.toordinal).to_numpy()
    for j, (h, a, dd) in enumerate(zip(nhl.home.to_numpy(), nhl.away.to_numpy(), nday)):
        for side, t, o in (("h", h, a), ("a", a, h)):
            best = None
            for i in key.get((t, o), []):
                dlt = dd - gday[i]
                if 0 <= dlt <= 1 and (best is None or dlt < best[0]):
                    best = (dlt, i)
            if best is not None:
                (rows_h if side == "h" else rows_a)[j] = best[1]
    # chronological goalie ratings: events (day, goalie, fa, xga-ga) applied after each day's games are predicted
    sid = gg.starter_id.to_numpy(np.int64)
    fa = gg.fa.to_numpy(float)
    sv = (gg.xga - gg.ga).to_numpy(float)
    lam = np.log(2) / half_life
    S = {}  # goalie -> [weighted saved-above-expected, weighted attempts, last_day, starts]
    team_hist = {}  # team -> list of (day, starter)

    def q_of(g, day):
        if g not in S:
            return 0.0, 0
        s, w, d0, n = S[g]
        dec = np.exp(-lam * (day - d0))
        return 100.0 * s * dec / (w * dec + prior), n

    order = np.argsort(nday, kind="stable")
    out = {k: np.full(len(nhl), np.nan) for k in
           ("q_act_h", "q_act_a", "q_pred_h", "q_pred_a", "q_norm_h", "q_norm_a", "new_act_h", "new_act_a",
            "new_pred_h", "new_pred_a", "yday_act_h", "yday_act_a", "pred_ok_h", "pred_ok_a", "have_h", "have_a")}
    pending = []
    cur = None
    for j in order:
        dd = nday[j]
        if cur is not None and dd != cur:
            for (gi_, t_, day_) in pending:
                g = sid[gi_]
                s, w, d0, n = S.get(g, [0.0, 0.0, day_, 0])
                dec = np.exp(-lam * (day_ - d0))
                S[g] = [s * dec + sv[gi_], w * dec + fa[gi_], day_, n + 1]
                team_hist.setdefault(t_, []).append((day_, g))
            pending = []
        cur = dd
        for side, t, r in (("h", nhl.home.iat[j], rows_h[j]), ("a", nhl.away.iat[j], rows_a[j])):
            hist = team_hist.get(t, [])[-20:]
            # team norm: start-share weighted current quality of its last 20 starters
            if hist:
                gs = [g for _, g in hist]
                qs = np.array([q_of(g, dd)[0] for g in gs])
                out["q_norm_" + side][j] = qs.mean()
                last10 = [g for _, g in hist[-10:]]
                vals, cnt = np.unique(last10, return_counts=True)
                no1 = vals[np.argmax(cnt)]
                yday = hist[-1][0] >= dd - 1
                if yday and hist[-1][1] == no1:
                    others = [g for g in gs if g != no1]
                    if others:
                        v2, c2 = np.unique(others, return_counts=True)
                        pred = v2[np.argmax(c2)]
                    else:
                        pred = no1
                else:
                    pred = no1
                qp, npd = q_of(pred, dd)
                out["q_pred_" + side][j] = qp
                out["new_pred_" + side][j] = float(npd < 10)
            else:
                out["q_norm_" + side][j] = 0.0
                out["q_pred_" + side][j] = 0.0
                out["new_pred_" + side][j] = 1.0
                pred = None
            if r >= 0:
                g = sid[r]
                qa, na_ = q_of(g, dd)
                out["q_act_" + side][j] = qa
                out["new_act_" + side][j] = float(na_ < 10)
                th = team_hist.get(t, [])
                out["yday_act_" + side][j] = float(bool(th) and th[-1][0] >= dd - 1 and th[-1][1] == g)
                out["pred_ok_" + side][j] = float(pred is not None and pred == g)
                out["have_" + side][j] = 1.0
                pending.append((r, t, gday[r]))
            else:
                out["have_" + side][j] = 0.0
    return pd.DataFrame(out, index=nhl.index)


def travel_features(nhl):
    """km from the previous NHL game's arena and absolute time-zone shift, per side (schedule only)."""
    last = {}
    o = {k: np.zeros(len(nhl)) for k in ("km_h", "km_a", "tz_h", "tz_a")}
    dates = nhl.date.to_numpy()
    for j, (h, a, dt) in enumerate(zip(nhl.home.to_numpy(), nhl.away.to_numpy(), dates)):
        loc = arena(h, dt)
        bubble = "2020-07-15" <= dt <= "2020-10-05"
        for side, t in (("h", h), ("a", a)):
            if t in last and not bubble:
                p = last[t]
                o["km_" + side][j] = km(p, loc)
                o["tz_" + side][j] = abs(loc[2] - p[2])
        for t in (h, a):
            last[t] = loc
    return pd.DataFrame(o, index=nhl.index)


# ------------------------------------------------------------------ base (frozen v4) inputs per NHL game
def base_inputs():
    """lh/la after the v4 rest GLM of the game's own year calibration (fitted on earlier years), theta, beta, mu."""
    cp = os.path.join(TAB, "base_inputs.pkl")
    if os.path.exists(cp):
        return pickle.load(open(cp, "rb"))
    d = V.load()
    params = json.load(open(os.path.join(PRIV, "rater_params.json")))
    f = M.rate(d, params)
    X = M.rest_features(f, d.stage.to_numpy())
    cached = pickle.load(open(os.path.join(PRIV, "walk_cals.pkl"), "rb"))
    assert cached.get("key") == V._cal_cache_key(d, params), "walk_cals.pkl does not match the table"
    cals = cached["cals"]
    nhl = d[(d.comp == "NHL") & (d.year >= 2013)].copy()
    ix = nhl.index.to_numpy()
    l1 = np.empty(len(ix))
    l2 = np.empty(len(ix))
    th = np.empty((len(ix), 8))
    be = np.empty((len(ix), 2))
    for y in sorted(set(nhl.year)):
        s = np.where(nhl.year.to_numpy() == y)[0]
        cc = cals[y]["NHL"]
        l1[s] = f["lh"][ix[s]] * np.exp(X[ix[s]] @ cc["gh"])
        l2[s] = f["la"][ix[s]] * np.exp(X[ix[s]] @ cc["ga"])
        t = np.asarray(cc["theta"], float)
        th[s] = np.pad(t, (0, 8 - len(t)))
        be[s] = cc["beta"]
    nhl["l1"], nhl["l2"], nhl["mu"] = l1, l2, f["mu"][ix]
    out = dict(nhl=nhl.reset_index().rename(columns={"index": "gi"}), theta=th, beta=be,
               ntheta=len(np.asarray(cals[2016]["NHL"]["theta"])))
    pickle.dump(out, open(cp, "wb"))
    return out


def dists(l1, l2, theta, beta, mu, ntheta, dh=0.0, da=0.0):
    """Final margin/total distributions and regulation grid, grouped by identical calibration rows."""
    l1 = l1 * np.exp(dh)
    l2 = l2 * np.exp(da)
    n = len(l1)
    pm = np.zeros((n, 2 * M.G - 1))
    pt = np.zeros((n, 2 * M.G))
    pr = np.zeros((n, M.G, M.G))
    keys = [tuple(r) for r in np.round(np.column_stack([theta, beta]), 12)]
    groups = {}
    for i, k in enumerate(keys):
        groups.setdefault(k, []).append(i)
    for k, idx in groups.items():
        idx = np.array(idx)
        th = np.array(k[:ntheta])
        b = np.array(k[8:10])
        pm[idx], pt[idx], pr[idx] = M.final_dists(l1[idx], l2[idx], th, b, mu[idx])
    return pm, pt, pr


# ------------------------------------------------------------------ adjustment layer
FEATS = {
    "goalie_act": ["dq_act", "new_act", "yday_act"],
    "goalie_pred": ["dq_pred", "new_pred"],
    "travel": ["km", "tz"],
}


def side_design(F, which):
    """Return Xh (features moving the HOME scoring rate) and Xa (AWAY scoring rate), same coefficients."""
    cols_h, cols_a = [], []
    for fam in which:
        if fam == "goalie_act":
            # the OPPONENT's starter relative to its team's norm lowers/raises your scoring rate
            cols_h += [F.q_act_a - F.q_norm_a, F.new_act_a, F.yday_act_a]
            cols_a += [F.q_act_h - F.q_norm_h, F.new_act_h, F.yday_act_h]
        if fam == "goalie_pred":
            cols_h += [F.q_pred_a - F.q_norm_a, F.new_pred_a]
            cols_a += [F.q_pred_h - F.q_norm_h, F.new_pred_h]
        if fam == "travel":
            # own travel (fatigue) and opponent's travel, km/1000 and |tz| hours
            cols_h += [F.km_h / 1000, F.km_a / 1000, F.tz_h, F.tz_a]
            cols_a += [F.km_a / 1000, F.km_h / 1000, F.tz_a, F.tz_h]
    Xh = np.nan_to_num(np.column_stack(cols_h).astype(float)) if cols_h else np.zeros((len(F), 0))
    Xa = np.nan_to_num(np.column_stack(cols_a).astype(float)) if cols_a else np.zeros((len(F), 0))
    return Xh, Xa


def fit_adjust(B, Xh, Xa, tr, ridge=2.0, x0=None):
    """Coefficients maximising the regulation-score likelihood under the frozen v4 grid, training rows tr."""
    k = Xh.shape[1]
    if k == 0:
        return np.zeros(0)
    nhl = B["nhl"]
    rh = nhl.reg_h.to_numpy(int)[tr]
    ra = nhl.reg_a.to_numpy(int)[tr]
    ok = (rh < M.G) & (ra < M.G)
    idx = np.where(tr)[0][ok]
    rh, ra = rh[ok], ra[ok]
    l1, l2, mu = nhl.l1.to_numpy()[idx], nhl.l2.to_numpy()[idx], nhl.mu.to_numpy()[idx]
    th, be = B["theta"][idx], B["beta"][idx]

    def nll(c):
        _, _, pr = dists(l1, l2, th, be, mu, B["ntheta"], Xh[idx] @ c, Xa[idx] @ c)
        p = pr[np.arange(len(idx)), rh, ra]
        return -np.mean(np.log(np.clip(p, 1e-12, None))) + ridge * (c @ c) / len(idx)

    r = minimize(nll, np.zeros(k) if x0 is None else x0, method="L-BFGS-B", options=dict(maxiter=60))
    return r.x


def walk(B, F, which, years, ridge=2.0, log=None):
    """Walk-forward: coefficients refitted on 1 January of each year from NHL games 2013..year-1."""
    nhl = B["nhl"]
    yr = nhl.year.to_numpy()
    Xh, Xa = side_design(F, which)
    dh = np.zeros(len(nhl))
    da = np.zeros(len(nhl))
    coefs = {}
    prev = None
    for y in years:
        te = yr == y
        if not te.any():
            continue
        tr = (yr < y) & (yr >= 2013) & (F.have_h.to_numpy() == 1) & (F.have_a.to_numpy() == 1) \
            if any(w == "goalie_act" for w in which) else (yr < y) & (yr >= 2013)
        c = fit_adjust(B, Xh, Xa, tr, ridge, x0=prev)
        prev = c if len(c) else None
        coefs[y] = c.tolist()
        dh[te] = Xh[te] @ c if len(c) else 0.0
        da[te] = Xa[te] @ c if len(c) else 0.0
        if log is not None:
            log.append(dict(model="+".join(which) or "v4", year=y, coefs=json.dumps(np.round(c, 4).tolist())))
    return dh, da, coefs


def metrics(pm, pt, nhl):
    mg = (nhl.hg - nhl.ag).to_numpy()
    tt = (nhl.hg + nhl.ag).to_numpy()
    out = {}
    lls = []
    for k in (-1.5, -0.5, 0.5, 1.5):
        p = np.clip(M.p_margin_gt(pm, np.full(len(pm), k)), 1e-9, 1 - 1e-9)
        y = (mg > k).astype(float)
        lls.append(-(y * np.log(p) + (1 - y) * np.log(1 - p)))
        if k == -0.5:
            out["ll_win"] = float(lls[-1].mean())
            out["brier_win"] = float(np.mean((p - y) ** 2))
    for k in (4.5, 5.5, 6.5):
        p = np.clip(M.p_total_gt(pt, np.full(len(pt), k)), 1e-9, 1 - 1e-9)
        y = (tt > k).astype(float)
        lls.append(-(y * np.log(p) + (1 - y) * np.log(1 - p)))
        if k == 5.5:
            out["ll_o55"] = float(lls[-1].mean())
            out["brier_o55"] = float(np.mean((p - y) ** 2))
    out["mean_ll"] = float(np.mean(lls))
    out["games"] = int(len(pm))
    return out


def cmd_features():
    B = base_inputs()
    nhl = B["nhl"]
    gg = pd.read_csv(os.path.join(TAB, "goalie_games.csv"))
    tv = travel_features(nhl)
    for hl, pr in GQ_GRID:
        p = os.path.join(TAB, f"feat_g_{int(hl)}_{int(pr)}.csv")
        if os.path.exists(p):
            continue
        g = goalie_features(nhl, gg, hl, pr)
        pd.concat([g, tv], axis=1).to_csv(p, index=False)
        print("features", hl, pr, "have both starters", float(((g.have_h == 1) & (g.have_a == 1)).mean()),
              "pred==actual", float(np.nanmean(np.r_[g.pred_ok_h, g.pred_ok_a])), flush=True)


def load_feat(hl, pr):
    return pd.read_csv(os.path.join(TAB, f"feat_g_{int(hl)}_{int(pr)}.csv"))


# ------------------------------------------------------------------ prices (evaluation only)
def parse_sbr_open_close():
    """SBR NHL archive rows with OPENING and closing moneyline and total plus prices (16-column seasons)."""
    import re
    out = []
    for s in C.SBR_SEASONS:
        p = os.path.join(C.CL, "sbr", f"nhl-odds-{s}.htm")
        h = open(p, encoding="utf8", errors="replace").read()
        rows = []
        for tr in re.findall(r"<tr.*?</tr>", h, re.S):
            c = [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if len(c) == 16 and c[2] in ("V", "H", "N"):
                rows.append(c)
        y1 = int(s[:4])
        for a, b in zip(rows[0::2], rows[1::2]):
            mmdd = int(a[0])
            mo, dy = mmdd // 100, mmdd % 100
            yr = y1 if (len(s) == 4 or mo >= 10) else y1 + 1
            n = C._num
            out.append(dict(source="SBR", season=s, date=f"{yr:04d}-{mo:02d}-{dy:02d}", away_src=a[3], home_src=b[3],
                            away_score=n(a[7]), home_score=n(b[7]),
                            mlo_away=n(a[8]), mlo_home=n(b[8]), mlc_away=n(a[9]), mlc_home=n(b[9]),
                            to=n(b[12]) if np.isfinite(n(b[12])) else n(a[12]), to_pv=n(a[13]), to_ph=n(b[13]),
                            tc=n(b[14]) if np.isfinite(n(b[14])) else n(a[14]), tc_pv=n(a[15]), tc_ph=n(b[15])))
    d = pd.DataFrame(out)
    d["away"] = d.away_src.map(C.SBR_ALIAS)
    d["home"] = d.home_src.map(C.SBR_ALIAS)
    return d


def market_table(B):
    """Joined price rows oriented to the results table's home side. Over price is on the V row (closing agent's
    format check, corr +0.067 on 8,571 games; re-checked here for the opening total)."""
    d = V.load()
    sbr = parse_sbr_open_close()
    hf = []
    for ds, fn in C.HF_FILES:
        if fn.endswith(".csv"):
            x = pd.read_csv(os.path.join(C.CL, "hf", ds.replace("/", "_") + "__" + fn))
            x["source"] = "HF"
            hf.append(x)
    h = pd.concat(hf, ignore_index=True).drop_duplicates("game_id")
    hf = pd.DataFrame(dict(source="HF", season=h.season, date=h.date_et, away_src=h.away_team, home_src=h.home_team,
                           away_score=h.away_score, home_score=h.home_score, po_home=h.open_home_win_prob,
                           pc_home=h.close_home_win_prob, to=h.open_total, tc=h.close_total, pc_over=h.close_over_prob))
    hf["away"] = hf.away_src.map(lambda v: C.HF_ALIAS.get(v, v))
    hf["home"] = hf.home_src.map(lambda v: C.HF_ALIAS.get(v, v))
    src = pd.concat([sbr, hf], ignore_index=True)
    j = C.join(src, d)
    j = j[(j.gi >= 0) & j.score_ok].copy()
    f = j.flipped.to_numpy(bool)
    dec = lambda a: C.american_to_dec(np.asarray(a, float))  # noqa: E731

    def sw(a, b):
        a, b = j[a].to_numpy(float), j[b].to_numpy(float)
        return np.where(f, b, a), np.where(f, a, b)
    for c in ("mlo_home", "mlo_away", "mlc_home", "mlc_away", "po_home", "pc_home", "to_pv", "to_ph", "tc_pv",
              "tc_ph", "pc_over"):
        if c not in j:
            j[c] = np.nan
    oh, oa = sw("mlo_home", "mlo_away")
    ch, ca = sw("mlc_home", "mlc_away")
    j["dmlo_h"], j["dmlo_a"], j["dmlc_h"], j["dmlc_a"] = dec(oh), dec(oa), dec(ch), dec(ca)
    j["dto_over"], j["dto_under"] = dec(j.to_pv), dec(j.to_ph)
    j["dtc_over"], j["dtc_under"] = dec(j.tc_pv), dec(j.tc_ph)
    po = j.po_home.to_numpy(float)
    pc = j.pc_home.to_numpy(float)
    j["hf_po_home"] = np.where(f, 1 - po, po)
    j["hf_pc_home"] = np.where(f, 1 - pc, pc)
    gi2row = {g: i for i, g in enumerate(B["nhl"].gi.to_numpy())}
    j["row"] = j.gi.map(lambda g: gi2row.get(g, -1))
    j = j[j.row >= 0].copy()
    j["tdate"] = B["nhl"].date.to_numpy()[j.row.to_numpy(int)]
    return j.reset_index(drop=True)


def novig(d1, d2):
    a, b = 1 / d1, 1 / d2
    return a / (a + b), a + b - 1


# ------------------------------------------------------------------ bets
def make_bets(j, PM, PT, label, m_ml_open, m_tot_open, assume_hf_prices=False):
    """Opening-price bets on ML and total for every joined game. Model side = side with EV>0 at the opening price
    (prices only choose the side and size of the edge - never an input of the model)."""
    r = j.row.to_numpy(int)
    pm, pt = PM[r], PT[r]
    hg, ag = j.home_score.to_numpy(float), j.away_score.to_numpy(float)
    # results table orientation
    flip = j.flipped.to_numpy(bool)
    hg, ag = np.where(flip, ag, hg), np.where(flip, hg, ag)
    sbr = j.source.isin(["SBR", "PIN"]).to_numpy()  # sources with real two-way prices
    if assume_hf_prices:  # development check of the test-period price assumption
        sbr = np.zeros(len(j), bool)
    out = []
    # ---- moneyline
    p_home = M.p_margin_gt(pm, np.zeros(len(pm)))
    po_s, mo_s = novig(j.dmlo_h.to_numpy(), j.dmlo_a.to_numpy())
    pc_s, _ = novig(j.dmlc_h.to_numpy(), j.dmlc_a.to_numpy())
    po = np.where(sbr, po_s, po_s if assume_hf_prices else j.hf_po_home.to_numpy())
    pc = np.where(sbr, pc_s, pc_s if assume_hf_prices else j.hf_pc_home.to_numpy())
    # opening decimal prices: SBR actual; HF = no-vig price with the SBR development median opening margin
    do_h = np.where(sbr, j.dmlo_h, 1 / (po * (1 + m_ml_open)))
    do_a = np.where(sbr, j.dmlo_a, 1 / ((1 - po) * (1 + m_ml_open)))
    dc_h = np.where(sbr, j.dmlc_h, 1 / (pc * (1 + m_ml_open)))
    dc_a = np.where(sbr, j.dmlc_a, 1 / ((1 - pc) * (1 + m_ml_open)))
    ev_h = p_home * do_h - 1
    ev_a = (1 - p_home) * do_a - 1
    home = ev_h >= ev_a
    win = np.where(home, hg > ag, ag > hg).astype(float)
    dec_o = np.where(home, do_h, do_a)
    dec_c = np.where(home, dc_h, dc_a)
    out.append(pd.DataFrame(dict(model=label, market="ML", source=j.source, date=j.tdate, p=np.where(home, p_home, 1 - p_home),
                                 ev=np.maximum(ev_h, ev_a), win=win, dec_open=dec_o, dec_close=dec_c,
                                 p_open=np.where(home, po, 1 - po), p_close=np.where(home, pc, 1 - pc),
                                 clv=(np.where(home, pc, 1 - pc) > np.where(home, po, 1 - po)).astype(float),
                                 clv_tie=(np.abs(pc - po) < 1e-9).astype(float),
                                 ret_open=np.where(win == 1, dec_o - 1, -1.0), ret_close=np.where(win == 1, dec_c - 1, -1.0),
                                 same_line=1.0, p_model_home=p_home, p_mkt_open_home=po, p_mkt_close_home=pc, y_home=(hg > ag).astype(float))))
    # ---- total at the opening line
    T = j.to.to_numpy(float)
    Tc = j.tc.to_numpy(float)
    ok = np.isfinite(T)
    Tz = np.where(ok, T, 5.5)
    pov = M.p_total_gt(pt, Tz)
    peq = M.p_total_eq(pt, Tz)
    pun = 1 - pov - peq
    poo_s, _ = novig(j.dto_over.to_numpy(), j.dto_under.to_numpy())
    poc_s, _ = novig(j.dtc_over.to_numpy(), j.dtc_under.to_numpy())
    # HF: no opening total price -> assume the main line opened at a fair 50/50 (the source picks the line closest
    # to 50/50) with the SBR development median opening total margin
    poo = np.where(sbr, poo_s, 0.5)
    do_o = np.where(sbr, j.dto_over, 1 / (0.5 * (1 + m_tot_open)))
    do_u = np.where(sbr, j.dto_under, 1 / (0.5 * (1 + m_tot_open)))
    ev_o = pov * do_o + peq - 1
    ev_u = pun * do_u + peq - 1
    over = ev_o >= ev_u
    tt = hg + ag
    res = np.where(tt == T, np.nan, np.where(over, tt > T, tt < T).astype(float))
    dec_o = np.where(over, do_o, do_u)
    # CLV for totals: closing line moved toward the side (over: line up), or same line and the side's no-vig
    # probability rose (SBR closing prices; HF closing over probability vs the assumed 0.5 opening)
    poc = np.where(sbr, poc_s, poc_s if assume_hf_prices else j.pc_over.to_numpy(float))
    same = Tc == T
    mv_over = np.where(same, poc > poo, Tc > T)
    mv_under = np.where(same, poc < poo, Tc < T)
    clv = np.where(over, mv_over, mv_under).astype(float)
    clv_tie = (same & ((np.abs(poc - poo) < 1e-9) | ~sbr)).astype(float)  # HF: same line = no CLV information
    ret = np.where(np.isnan(res), 0.0, np.where(res == 1, dec_o - 1, -1.0))
    pside = np.where(over, pov / np.clip(pov + pun, 1e-9, None), pun / np.clip(pov + pun, 1e-9, None))
    out.append(pd.DataFrame(dict(model=label, market="TOTAL", source=j.source, date=j.tdate, p=pside,
                                 ev=np.where(ok, np.maximum(ev_o, ev_u), np.nan), win=res, dec_open=dec_o,
                                 dec_close=np.nan, p_open=np.where(over, poo, 1 - poo), p_close=np.where(over, poc, 1 - poc),
                                 clv=clv, clv_tie=clv_tie, ret_open=ret, ret_close=np.nan,
                                 same_line=same.astype(float),
                                 p_model_home=pov / np.clip(pov + pun, 1e-9, None), p_mkt_open_home=poo,
                                 p_mkt_close_home=poc, y_home=np.where(np.isnan(res), np.nan, (tt > T).astype(float)))))
    b = pd.concat(out, ignore_index=True)
    return b[np.isfinite(b.ev)].reset_index(drop=True)


def boot_ci(x, rng, B=N_BOOT):
    n = len(x)
    if n == 0:
        return np.nan, np.nan
    m = np.empty(B)
    for s in range(0, B, 1000):
        ix = rng.integers(0, n, (min(1000, B - s), n))
        m[s:s + ix.shape[0]] = x[ix].mean(axis=1)
    return tuple(np.percentile(m, [2.5, 97.5]))


def summarise_rule(b, rng):
    dec = b[np.isfinite(b.win)]
    k, n = int(dec.win.sum()), len(dec)
    lo, hi = V.wilson(k, n) if n else (np.nan, np.nan)
    r = b.ret_open.to_numpy(float)
    rl, rh = boot_ci(r, rng)
    cl = b[b.clv_tie == 0]
    return dict(bets=len(b), decided=n, hits=k, hit_rate=k / n if n else np.nan, wilson_lo=lo, wilson_hi=hi,
                roi_open=float(r.mean()) if len(r) else np.nan, roi_lo=rl, roi_hi=rh,
                clv_rate=float(cl.clv.mean()) if len(cl) else np.nan, clv_n=len(cl),
                mean_breakeven=float((1 / b.dec_open).mean()) if len(b) else np.nan)


RULE_MODELS = ("v4", "v4+goalie_pred+travel", "v4+goalie_act+travel")
RULE_MARKETS = ("ML", "TOTAL")
RULE_EV = (0.0, 0.02, 0.04, 0.06, 0.08)


def brier_block(b, src):
    """Model vs market (open and close) Brier on the home-win / over event, one row per game."""
    out = []
    for (mdl, mk), g in b.groupby(["model", "market"]):
        g = g[np.isfinite(g.y_home) & np.isfinite(g.p_mkt_close_home) & (g.same_line == 1)]
        if len(g) == 0:
            continue
        y = g.y_home.to_numpy()
        row = dict(source=src, model=mdl, market=mk, games=len(g), note="totals: games whose line did not move",
                   brier_model=float(np.mean((g.p_model_home - y) ** 2)),
                   brier_open=(np.nan if (src.startswith("HF") and mk == "TOTAL")  # HF has no opening total price
                               else float(np.mean((g.p_mkt_open_home - y) ** 2))),
                   brier_close=float(np.mean((g.p_mkt_close_home - y) ** 2)),
                   corr_model_minus_open_vs_move=np.nan if (src.startswith("HF") and mk == "TOTAL") else float(np.corrcoef(g.p_model_home - g.p_mkt_open_home,
                                                                    g.p_mkt_close_home - g.p_mkt_open_home)[0, 1]))
        out.append(row)
    return out


def all_models(B, hl, pr, years, log=None):
    F = load_feat(hl, pr)
    nhl = B["nhl"]
    res = {}
    for name, which in (("v4", []), ("v4+travel", ["travel"]), ("v4+goalie_pred", ["goalie_pred"]),
                        ("v4+goalie_pred+travel", ["goalie_pred", "travel"]),
                        ("v4+goalie_act", ["goalie_act"]), ("v4+goalie_act+travel", ["goalie_act", "travel"])):
        dh, da, co = walk(B, F, which, years, log=log)
        pm, pt, _ = dists(nhl.l1.to_numpy(), nhl.l2.to_numpy(), B["theta"], B["beta"], nhl.mu.to_numpy(),
                          B["ntheta"], dh, da)
        res[name] = (pm, pt, co)
        print("model", name, hl, pr, flush=True)
    return res, F


def cmd_dev():
    B = base_inputs()
    nhl = B["nhl"]
    yr = nhl.year.to_numpy()
    dev = (yr >= 2016) & (nhl.date.to_numpy() <= DEV_END)
    # 1) goalie-quality hyper-parameters: walk-forward mean log loss of v4+goalie_act on 2016-2022 (5 settings)
    rows = []
    best = None
    hyp = os.path.join(TAB, "frozen_hyper.json")
    cached = os.path.exists(hyp) and os.path.exists(os.path.join(TAB, "model_dists_full.pkl"))
    for hl, pr in ([] if cached else GQ_GRID):
        F = load_feat(hl, pr)
        dh, da, _ = walk(B, F, ["goalie_act"], range(2016, 2023))
        pm, pt, _ = dists(nhl.l1.to_numpy()[dev], nhl.l2.to_numpy()[dev], B["theta"][dev], B["beta"][dev],
                          nhl.mu.to_numpy()[dev], B["ntheta"], dh[dev], da[dev])
        m = metrics(pm, pt, nhl[dev])
        rows.append(dict(half_life=hl, prior=pr, **m))
        print("gq", hl, pr, m, flush=True)
        if best is None or m["mean_ll"] < best[0]:
            best = (m["mean_ll"], hl, pr)
    if cached:
        h = json.load(open(hyp))
        hl, pr = h["half_life"], h["prior"]
        res = pickle.load(open(os.path.join(TAB, "model_dists_full.pkl"), "rb"))
    else:
        pd.DataFrame(rows).to_csv(os.path.join(RES, "edge_goalie_hyper_dev.csv"), index=False)
        hl, pr = best[1], best[2]
        json.dump(dict(half_life=hl, prior=pr), open(hyp, "w"))
        # 2) all model variants walk-forward 2016-2026 (development metrics reported now; test metrics in `test`)
        log = []
        res, F = all_models(B, hl, pr, range(2016, 2027), log=log)
        pd.DataFrame(log).to_csv(os.path.join(RES, "edge_coefficients.csv"), index=False)
        pickle.dump(res, open(os.path.join(TAB, "model_dists_full.pkl"), "wb"))
    pickle.dump({k: (v[0], v[1]) for k, v in res.items()}, open(os.path.join(TAB, "model_dists.pkl"), "wb"))
    mrows = []
    for name, (pm, pt, _) in res.items():
        for per, sel in (("dev 2016-2022", dev),):
            mrows.append(dict(model=name, period=per, **metrics(pm[sel], pt[sel], nhl[sel])))
    pd.DataFrame(mrows).to_csv(os.path.join(RES, "edge_model_metrics_dev.csv"), index=False)
    print(pd.DataFrame(mrows).to_string(), flush=True)
    # 3) prices: development rule search on SBR 2016-2022 at OPENING prices
    j = market_table(B)
    j.to_pickle(os.path.join(TAB, "market_joined.pkl"))  # private (per-game prices)
    jd = j[(j.source == "SBR") & (j.tdate >= "2016-01-01") & (j.tdate <= DEV_END)]
    _, mo = novig(jd.dmlo_h.to_numpy(), jd.dmlo_a.to_numpy())
    _, mt = novig(jd.dto_over.to_numpy(), jd.dto_under.to_numpy())
    m_ml, m_tot = float(np.nanmedian(mo)), float(np.nanmedian(mt))
    # format re-check for the opening total (over price on the V row)
    tt = jd.home_score + jd.away_score
    okk = np.isfinite(jd.to) & (tt != jd.to) & np.isfinite(jd.dto_over)
    pov, _ = novig(jd.dto_over[okk].to_numpy(), jd.dto_under[okk].to_numpy())
    corr_open = float(np.corrcoef(pov, (tt[okk] > jd.to[okk]).astype(float))[0, 1])
    json.dump(dict(m_ml_open=m_ml, m_tot_open=m_tot, open_total_over_on_V_corr=corr_open, sbr_dev_games=len(jd)),
              open(os.path.join(TAB, "frozen_margins.json"), "w"))
    rng = np.random.default_rng(SEED)
    rule_rows, brier_rows = [], []
    for name in RULE_MODELS:
        pm, pt, _ = res[name]
        b = make_bets(jd, pm, pt, name, m_ml, m_tot)
        brier_rows += brier_block(b, "SBR dev 2016-2022")
        for mk in RULE_MARKETS:
            for th in RULE_EV:
                s = b[(b.market == mk) & (b.ev >= th)]
                rule_rows.append(dict(period="dev 2016-2022", source="SBR", model=name, market=mk, ev_min=th,
                                      **summarise_rule(s, rng)))
    rr = pd.DataFrame(rule_rows)
    rr.to_csv(os.path.join(RES, "edge_rules_dev.csv"), index=False)
    pd.DataFrame(brier_rows).to_csv(os.path.join(RES, "edge_brier_dev.csv"), index=False)
    print(rr.to_string(), flush=True)
    print(pd.DataFrame(brier_rows).to_string(), flush=True)
    # 4) freeze: the rule with the best development ROI among rules with >= 300 bets, and say whether its
    #    development bootstrap interval is above 0 (if not, no rule qualifies; the test still reports it).
    # only models whose inputs are knowable before the opener may be frozen (actual starters = upper bound only)
    cand = rr[(rr.bets >= 300) & (rr.model != "v4+goalie_act+travel")].sort_values("roi_open", ascending=False)
    top = cand.iloc[0].to_dict()
    frozen = dict(model=top["model"], market=top["market"], ev_min=float(top["ev_min"]),
                  dev_roi=float(top["roi_open"]), dev_roi_lo=float(top["roi_lo"]), dev_roi_hi=float(top["roi_hi"]),
                  dev_bets=int(top["bets"]), qualifies_dev=bool(top["roi_lo"] > 0), rules_tried=len(rr),
                  hyper_settings_tried=len(GQ_GRID), model_variants=len(res), half_life=hl, prior=pr,
                  m_ml_open=m_ml, m_tot_open=m_tot)
    json.dump(frozen, open(os.path.join(TAB, "frozen_rule.json"), "w"), indent=1)
    json.dump(frozen, open(os.path.join(RES, "edge_frozen_rule.json"), "w"), indent=1)
    print("FROZEN", frozen, flush=True)


def pinnacle_table(B):
    """Pinnacle one-week sample (HF minmaxxxer/pinnacle-closing-lines-nba-nhl, 24-31 Oct 2026, CC-BY-4.0; labelled
    third-party recording of Pinnacle's public feed). No scores: joined to the results table on UTC date +-1 and teams."""
    p = os.path.join(EP, "raw", "hf", "pinnacle__pinnacle_closing_lines_nba_nhl_2026_10.csv")
    x = pd.read_csv(p)
    x = x[x.league == "NHL"]
    nhl = B["nhl"]
    nday = pd.to_datetime(nhl.date).map(pd.Timestamp.toordinal).to_numpy()
    rows = []
    for _, r in x.iterrows():
        h = C.HF_ALIAS.get(r.home_team, r.home_team)
        a = C.HF_ALIAS.get(r.away_team, r.away_team)
        day = pd.Timestamp(r.start_time_utc[:10]).toordinal()
        m = np.where((nhl.home.to_numpy() == h) & (nhl.away.to_numpy() == a) & (np.abs(nday - day) <= 1))[0]
        if len(m) != 1:
            continue
        i = m[0]
        rows.append(dict(source="PIN", row=i, tdate=nhl.date.iat[i], flipped=False,
                         home_score=nhl.hg.iat[i], away_score=nhl.ag.iat[i],
                         dmlo_h=r.moneyline_open_home, dmlo_a=r.moneyline_open_away,
                         dmlc_h=r.moneyline_close_home, dmlc_a=r.moneyline_close_away,
                         to=r.total_open_line, tc=r.total_close_line, dto_over=r.total_open_over,
                         dto_under=r.total_open_under, dtc_over=r.total_close_over, dtc_under=r.total_close_under,
                         hf_po_home=np.nan, hf_pc_home=np.nan, pc_over=np.nan))
    return pd.DataFrame(rows), int(len(x))


def cmd_test():
    B = base_inputs()
    nhl = B["nhl"]
    fr = json.load(open(os.path.join(TAB, "frozen_rule.json")))
    res = pickle.load(open(os.path.join(TAB, "model_dists.pkl"), "rb"))
    yr = nhl.year.to_numpy()
    dts = nhl.date.to_numpy()
    test = (dts >= TEST_START) & (dts <= TEST_END)
    mrows = []
    for name, (pm, pt) in res.items():
        mrows.append(dict(model=name, period="test 2023-01-01..2026-12-15", **metrics(pm[test], pt[test], nhl[test])))
    pd.DataFrame(mrows).to_csv(os.path.join(RES, "edge_model_metrics_test.csv"), index=False)
    print(pd.DataFrame(mrows).to_string(), flush=True)
    j = pd.read_pickle(os.path.join(TAB, "market_joined.pkl"))
    jt = j[(j.tdate >= TEST_START) & (j.tdate <= TEST_END)]
    rng = np.random.default_rng(SEED + 1)
    rows, brier_rows = [], []
    draws = 0
    for name in RULE_MODELS:
        pm, pt = res[name]
        b = make_bets(jt, pm, pt, name, fr["m_ml_open"], fr["m_tot_open"])
        brier_rows += brier_block(b, "HF test 2025-26/2026-27")
        for mk in RULE_MARKETS:
            for th in RULE_EV:
                s = b[(b.market == mk) & (b.ev >= th)]
                frozen = (name == fr["model"]) and (mk == fr["market"]) and abs(th - fr["ev_min"]) < 1e-9
                rows.append(dict(period="test 2023-2026 (prices: HF 2025-26, 2026-27)", source="HF", model=name,
                                 market=mk, ev_min=th, frozen_rule=frozen, **summarise_rule(s, rng)))
                draws += N_BOOT * len(s)
    # real-price side check: Pinnacle one-week sample inside the test period
    pj, pn = pinnacle_table(B)
    for name in RULE_MODELS:
        pm, pt = res[name]
        b = make_bets(pj, pm, pt, name, fr["m_ml_open"], fr["m_tot_open"])
        for mk in RULE_MARKETS:
            for th in RULE_EV:
                s_ = b[(b.market == mk) & (b.ev >= th)]
                frozen = (name == fr["model"]) and (mk == fr["market"]) and abs(th - fr["ev_min"]) < 1e-9
                rows.append(dict(period=f"test, Pinnacle 24-31 Oct 2026 ({len(pj)}/{pn} NHL games joined)",
                                 source="PIN", model=name, market=mk, ev_min=th, frozen_rule=frozen,
                                 **summarise_rule(s_, rng)))
                draws += N_BOOT * len(s_)
    # season breakdown of the frozen rule (development SBR and test HF)
    jd = j[(j.source == "SBR") & (j.tdate >= "2016-01-01") & (j.tdate <= DEV_END)]
    pm, pt = res[fr["model"]]
    seas = []
    for lab, jj in (("dev SBR", jd), ("test HF", jt)):
        b = make_bets(jj, pm, pt, fr["model"], fr["m_ml_open"], fr["m_tot_open"])
        b = b[(b.market == fr["market"]) & (b.ev >= fr["ev_min"])].copy()
        dd = pd.to_datetime(b.date)
        b["season"] = np.where(dd.dt.month >= 8, dd.dt.year, dd.dt.year - 1)
        for sn, g in b.groupby("season"):
            seas.append(dict(set=lab, season=f"{sn}-{str(sn + 1)[2:]}", **summarise_rule(g, rng)))
    pd.DataFrame(seas).to_csv(os.path.join(RES, "edge_frozen_rule_by_season.csv"), index=False)
    print(pd.DataFrame(seas).to_string(), flush=True)
    rr = pd.DataFrame(rows)
    rr.to_csv(os.path.join(RES, "edge_rules_test.csv"), index=False)
    pd.DataFrame(brier_rows).to_csv(os.path.join(RES, "edge_brier_test.csv"), index=False)
    print(rr.to_string(), flush=True)
    print(pd.DataFrame(brier_rows).to_string(), flush=True)
    json.dump(dict(bootstrap_draws=int(draws)), open(os.path.join(RES, "edge_simulation.json"), "w"))


def cmd_devcheck():
    """Development-years check of the test-period price assumption: replay the SBR 2016-2022 rules with HF-style
    prices (no-vig opening ML + median margin; totals opened at a fair 50/50 + median margin; totals CLV from line
    moves only)."""
    B = base_inputs()
    fr = json.load(open(os.path.join(TAB, "frozen_rule.json")))
    res = pickle.load(open(os.path.join(TAB, "model_dists.pkl"), "rb"))
    j = pd.read_pickle(os.path.join(TAB, "market_joined.pkl"))
    jd = j[(j.source == "SBR") & (j.tdate >= "2016-01-01") & (j.tdate <= DEV_END)]
    rng = np.random.default_rng(SEED + 2)
    rows = []
    for name in RULE_MODELS:
        pm, pt = res[name]
        for assume in (False, True):
            b = make_bets(jd, pm, pt, name, fr["m_ml_open"], fr["m_tot_open"], assume_hf_prices=assume)
            for mk in RULE_MARKETS:
                for th in RULE_EV:
                    s_ = b[(b.market == mk) & (b.ev >= th)]
                    rows.append(dict(period="dev 2016-2022", prices="HF-style assumed" if assume else "SBR actual",
                                     model=name, market=mk, ev_min=th, **summarise_rule(s_, rng)))
    rr = pd.DataFrame(rows)
    rr.to_csv(os.path.join(RES, "edge_dev_price_assumption_check.csv"), index=False)
    print(rr.to_string())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dev"
    {"features": cmd_features, "dev": cmd_dev, "devcheck": cmd_devcheck, "test": cmd_test}[cmd]()
