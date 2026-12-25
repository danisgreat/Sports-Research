"""Shared pieces of the bookmaker-free tennis model: online facts, designs, and the one score distribution.

Training (train_free.py) and serving (predict_free.py) call the same functions, so a request is priced with the same
definitions the walk-forward test used. Nothing here reads a price, a line or odds.

Known-date rule (main, ../SCHEDULE_AUDIT.md): a result enters a player's state only on or after its known date
(a match-dated row the day after it was played, a tournament-dated row 21 days after the tournament start).
"""
from __future__ import annotations

import math
import sys
from collections import deque
from pathlib import Path

import numpy as np

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import model as M  # noqa: E402

SURF = {"Hard": 0, "Clay": 1, "Grass": 2, "Carpet": 3}
LEVEL_GROUP = {"ITF": 0, "UTR": 0, "CH": 1, "CHQ": 1, "W125": 1, "W125Q": 1, "T": 2, "TQ": 2, "GQ": 2, "D": 2,
               "O": 2, "F": 2, "G": 3}
GROUPS = ["ITF/UTR", "Challenger/125", "Tour", "Slam main"]
SCHED = ("g_prev", "tb_prev", "dec_prev", "g7", "n7", "n14", "lnrest", "layoff", "ret60",
         "ret_prev", "opp_ret_prev", "ret_recent", "ret365", "surf_switch", "streak")
EXT = ("sv_dev", "rt_dev", "form_g45", "form_w45", "form_g180", "ln_eff", "ln_eff_s")


class Ext:
    """Extra online state of one player. Sums decay with the playing day, so an old result fades."""
    __slots__ = ("sv", "rt", "ws", "g45", "w45", "h45", "g180", "h180", "eff", "effs", "last")

    def __init__(self):
        self.sv, self.rt, self.ws = [0.0] * 4, [0.0] * 4, [0.0] * 4
        self.g45 = self.w45 = self.h45 = self.g180 = self.h180 = self.eff = 0.0
        self.effs = [0.0] * 4
        self.last = 0

    def _shift(self, day):
        """Move the sums to `day`; returns the weight of a result played on `day` (< 1 for one that arrives late)."""
        if self.last == 0:
            self.last = day
            return 0
        dt = day - self.last
        if dt <= 0:
            return -dt
        a, b, c = math.exp(-dt / 45.0), math.exp(-dt / 180.0), math.exp(-dt / 365.0)
        self.g45 *= a
        self.w45 *= a
        self.h45 *= a
        self.g180 *= b
        self.h180 *= b
        self.eff *= c
        self.effs = [x * c for x in self.effs]
        self.last = day
        return 0

    def add(self, day, s, res_g, res_w):
        late = self._shift(day)
        a, b, c = math.exp(-late / 45.0), math.exp(-late / 180.0), math.exp(-late / 365.0)
        self.g45 += a * res_g
        self.w45 += a * res_w
        self.h45 += a
        self.g180 += b * res_g
        self.h180 += b
        self.eff += c
        if s is not None:
            self.effs[s] += c

    def add_serve(self, s, res, which):
        """Serve ('sv') or return ('rt') residual on surface s, half credited to this player."""
        arr = self.sv if which == "sv" else self.rt
        arr[s] = 0.98 * arr[s] + 0.5 * res
        if which == "sv":
            self.ws[s] = 0.98 * self.ws[s] + 1.0

    def read(self, day, s):
        dt = max(day - self.last, 0) if self.last else 0
        a, b, c = math.exp(-dt / 45.0), math.exp(-dt / 180.0), math.exp(-dt / 365.0)
        k = self.ws[s] + 10.0 if s is not None else 1.0
        return ((self.sv[s] / k if s is not None else 0.0), (self.rt[s] / k if s is not None else 0.0),
                self.g45 * a / (self.h45 * a + 3.0), self.w45 * a / (self.h45 * a + 3.0),
                self.g180 * b / (self.h180 * b + 5.0), math.log1p(self.eff * c),
                math.log1p(self.effs[s] * c) if s is not None else 0.0)


ZERO_EXT = Ext()


def sched_features(history, opponent, day, surf, last_ret, n_ret):
    """Strict schedule facts. history rows: (played, games, tiebreaks, decider, walkover, gave_up, opp_gave, opponent,
    surface), all of them already known on `day`; same-pair rows of the last 3 days are ignored (duplicates)."""
    rows = [h for h in history if 0 < day - h[0] <= 60 and not (h[7] == opponent and day - h[0] <= 3)]
    rest = min((day - h[0] for h in rows), default=60)
    played = [h for h in rows if not h[4]]
    latest = [h for h in played if day - h[0] == rest]
    prev = latest[0][1:4] if rest <= 3 and len(latest) == 1 else (0, 0, 0)
    week = [h for h in played if day - h[0] <= 7]
    last = max(rows, key=lambda h: h[0]) if rows else None
    blocks = {(day - h[0]) // 7 for h in played}
    streak = 0
    while streak in blocks and streak < 8:
        streak += 1
    return (prev[0], prev[1], prev[2], sum(h[1] for h in week), len(week), sum(day - h[0] <= 14 for h in played),
            math.log1p(rest), float(rest > 45), float(any(h[5] for h in rows)),
            float(bool(last and last[5])), float(bool(last and last[6])),
            math.exp(-(day - last_ret) / 30.0) if last_ret else 0.0, float(n_ret),
            float(bool(last and surf and last[8] and last[8] != surf and day - last[0] <= 30)), float(streak))


class Online:
    """main's rating state plus the extra strict facts; `apply` is called on the known date only."""

    def __init__(self, prm=None):
        self.R = M.Ratings(prm)
        self.x, self.hist, self.rets, self.rank = {}, {}, {}, {}

    def ext(self, k):
        e = self.x.get(k)
        if e is None:
            e = self.x[k] = Ext()
        return e

    def apply(self, r):
        """r: dict-like tuple (ka, kb, tour, surf, level, day, a_won, ga, gb, nsets, ntb, sa, sb, rating_ok, wo, gave_a,
        gave_b, decider)."""
        ka, kb, tour, surf, level, day, aw, ga, gb, ns, ntb, sa, sb, ok, wo, giva, givb, dec = r
        s = SURF.get(surf)
        if ok:
            a, b = self.R.get(ka, level), self.R.get(kb, level)
            eg = 1.0 / (1.0 + 10 ** (-(a.gelo - b.gelo) / 400.0))
            ew = 1.0 / (1.0 + 10 ** (-(a.elo - b.elo) / 400.0))
            share = ga / max(ga + gb, 1)
            xa, xb = self.ext(ka), self.ext(kb)
            if sa is not None and s is not None:
                m = self.R.ctx_sv.get((tour, s), 0.55)
                ml = math.log(m / (1 - m))
                for srv, ret, xs_, xr, (w, n) in ((a, b, xa, xb, sa), (b, a, xb, xa, sb)):
                    fr = min(max((w + 0.5) / (n + 1.0), 0.05), 0.95)
                    res = math.log(fr / (1 - fr)) - (ml + srv.sv - ret.rt)
                    xs_.add_serve(s, res, "sv")
                    xr.add_serve(s, -res, "rt")
            xa.add(day, s, share - eg, aw - ew)
            xb.add(day, s, eg - share, ew - aw)
            self.R.update(ka, kb, tour, surf, level, day, aw, ga, gb, ns, ntb, sa, sb)
        g = ga + gb
        for k, o, gave, og in ((ka, kb, giva, givb), (kb, ka, givb, giva)):
            self.hist.setdefault(k, deque()).append((day, g, ntb, dec, wo, gave, og and not wo, o, surf))
            if gave:
                self.rets.setdefault(k, deque()).append(day)

    def side(self, k, opp, day, surf, prune=True):
        h = self.hist.get(k)
        if h is None:
            h = ()
        elif prune:
            while h and day - h[0][0] > 90:
                h.popleft()
        rr = [x for x in self.rets.get(k, ()) if day - x <= 365]
        sc = sched_features(h, opp, day, surf, max(rr) if rr else 0, len(rr))
        e = self.x.get(k, ZERO_EXT)
        return e.read(day, SURF.get(surf)) + sc

    # ---- saved state (one CSV row per player)
    def save_row(self, k, day, window=365):
        p, e = self.R.players[k], self.x.get(k, ZERO_EXT)
        g = lambda x: "" if x is None else f"{x:.6g}"  # noqa: E731
        r = {"key": k, "elo": g(p.elo), "gelo": g(p.gelo), "n": p.n, "sv": g(p.sv), "rt": g(p.rt), "n_st": p.n_st,
             "gps": g(p.gps), "tbr": g(p.tbr), "n_set": p.n_set, "last": p.last}
        for i in range(4):
            r.update({f"e{i}": g(p.elo_s[i]), f"g{i}": g(p.gelo_s[i]), f"n{i}": p.n_s[i]})
        r["x"] = " ".join(g(v) for v in (*e.sv, *e.rt, *e.ws, *e.effs, e.g45, e.w45, e.h45, e.g180, e.h180, e.eff))             + f" {e.last}"
        r["rets"] = " ".join(str(x) for x in self.rets.get(k, ()) if 0 <= day - x <= window)
        return r

    def load_row(self, r):
        k, f = r["key"], lambda x: float(x) if x else None
        p = M.Player(elo=float(r["elo"]), gelo=float(r["gelo"]), n=int(r["n"]))
        p.elo_s, p.gelo_s = [f(r[f"e{i}"]) for i in range(4)], [f(r[f"g{i}"]) for i in range(4)]
        p.n_s = [int(r[f"n{i}"]) for i in range(4)]
        p.sv, p.rt, p.n_st, p.gps, p.tbr = float(r["sv"]), float(r["rt"]), int(r["n_st"]), float(r["gps"]), float(r["tbr"])
        p.n_set, p.last = int(r["n_set"]), int(r["last"])
        self.R.players[k] = p
        v = [float(q) for q in r["x"].split()]
        e = self.x[k] = Ext()
        e.sv, e.rt, e.ws, e.effs = v[0:4], v[4:8], v[8:12], v[12:16]
        e.g45, e.w45, e.h45, e.g180, e.h180, e.eff = v[16:22]
        e.last = int(v[22])
        if r["rets"]:
            self.rets[k] = deque(int(q) for q in r["rets"].split())

    def context(self):
        return {n: {f"{t}|{s}": round(v, 7) for (t, s), v in getattr(self.R, "ctx_" + n).items()} for n in ("sv", "gps", "tbr")}

    def load_context(self, ctx):
        for n, d in ctx.items():
            setattr(self.R, "ctx_" + n, {(k.split("|")[0], None if k.split("|")[1] == "None" else int(k.split("|")[1])): v
                                         for k, v in d.items()})

    def remember(self, r):
        """Schedule history only: the result is already inside the loaded ratings and retirement list."""
        ka, kb, day, wo, giva, givb = r[0], r[1], r[5], r[14], r[15], r[16]
        for k, o, gave, og in ((ka, kb, giva, givb), (kb, ka, givb, giva)):
            self.hist.setdefault(k, deque()).append((day, r[7] + r[8], r[10], r[17], wo, gave, og and not wo, o, r[3]))

    def rank_of(self, k, day):
        v = self.rank.get(k)
        return v[1] if v and day - v[0] <= 60 else None


# ------------------------------------------------------------------------------------------------ designs
SC = {"g_prev": 20.0, "g7": 40.0, "n7": 2.0, "n14": 4.0, "ret365": 2.0, "streak": 4.0}


LOAD = ("r1", "r2_3", "r4_7", "r8_14", "layoff", "n7", "g7x", "long_prev", "streak")


def load_columns(f, side):
    """Physical schedule load of one player. All zero when no match of the last 14 days is KNOWN, which is the usual
    case for tournament-dated circuits: an unknown rest is not a long rest."""
    rest = np.round(np.expm1(f[side + "_lnrest"]))
    n7, g7, gp = f[side + "_n7"], f[side + "_g7"], f[side + "_g_prev"]
    return {"r1": (rest <= 1).astype(float), "r2_3": ((rest >= 2) & (rest <= 3)).astype(float),
            "r4_7": ((rest >= 4) & (rest <= 7)).astype(float), "r8_14": ((rest >= 8) & (rest <= 14)).astype(float),
            "layoff": f[side + "_layoff"].astype(float), "n7": np.minimum(n7, 7) / 2.0,
            "g7x": np.clip((g7 - 21.0 * n7) / 20.0, -3, 3),            # games beyond a normal 21 per match
            "long_prev": np.clip((gp - 24.0) / 10.0, 0, 3) * (gp > 0),  # a long match in the last 3 days
            "streak": f[side + "_streak"] / 4.0}


def age_curve(a):
    """Piecewise-linear age basis (years past 18, 21, 24, 28, 32), zero for unknown age."""
    a = np.asarray(a, float)
    k = np.isfinite(a)
    x = np.where(k, np.clip(a, 14, 42), 24.0)
    return np.stack([np.minimum(x, 18) - 18, np.clip(x - 18, 0, 3), np.clip(x - 21, 0, 3), np.clip(x - 24, 0, 4),
                     np.clip(x - 28, 0, 4), np.maximum(x - 32, 0)], 1), k


def designs(f, spec):
    """f: dict of equal-length arrays (FEATURES of ../model.py under their own names, EXT and SCHED as a_/b_ columns,
    a_rank, b_rank, a_age, b_age, W (0/1), lg (0..3), surf (0..4), bo5 (0/1)). spec: set of blocks.
    -> dict name -> column for the strength gap (d), the serve sum (s) and the log rating uncertainty (t)."""
    W, lg, surf, bo5 = f["W"], f["lg"], f["surf"], f["bo5"]
    n = len(W)
    E = math.log(10) / 400
    elo, gelo, allelo, sr = f["elo_diff"] * E, f["gelo_diff"] * E, f["elo_all_diff"] * E, f["sr_diff"]
    na, nb = f["ln_n_a"], f["ln_n_b"]
    nmin = np.minimum(np.expm1(na), np.expm1(nb))
    inexp = 1.0 / (1.0 + nmin)
    d = {"elo": elo, "gelo": gelo, "sr": sr, "elo_all": allelo, "elo_W": elo * W, "gelo_W": gelo * W,
         "elo_lg0": elo * (lg == 0), "gelo_lg0": gelo * (lg == 0), "elo_lg3": elo * (lg == 3)}
    s = {}
    for w in (0, 1):
        for k in range(5):
            s[f"c_{'MW'[w]}_{k}"] = ((W == w) & (surf == k)).astype(float)
        for g in (0, 1, 3):
            s[f"lvl_{'MW'[w]}_{g}"] = ((lg == g) & (W == w)).astype(float)
    s.update(sr_sum=f["sr_sum"], gps_sum=f["gps_sum"], tbr_sum=f["tbr_sum"], gps_W=f["gps_sum"] * W,
             tbr_W=f["tbr_sum"] * W)
    t = {"one": np.ones(n), "inexp": inexp}
    known = surf < 4
    if "tau" in spec:
        for g in (0, 1, 3):
            t[f"lg{g}"] = (lg == g).astype(float)
        effmin = np.minimum(f["a_ln_eff"], f["b_ln_eff"])
        effs = np.where(known, np.minimum(f["a_ln_eff_s"], f["b_ln_eff_s"]), 0.0)
        nst = np.minimum(f["ln_nst_a"], f["ln_nst_b"])
        stale = np.log1p(np.maximum(f["rest_a"], f["rest_b"])) - 3.0
        t.update(W=W.astype(float), eff=effmin - 2.5, eff_s=effs - 1.5, nst=nst / 3.0, stale=stale,
                 no_surf=(~known).astype(float), bo5=bo5.astype(float))
        lnm = np.minimum(na, nb)
        few = np.clip((3.5 - lnm) / 3.5, 0, 1)          # 1 for a debutant, 0 from about 32 known matches
        lack = np.clip((2.5 - effmin) / 2.5, 0, 1)       # few matches in the last year
        d.update(elo_few=elo * few, gelo_few=gelo * few, elo_lack=elo * lack, gelo_lack=gelo * lack,
                 gelo_stale=gelo * np.clip(stale, -2, 3), gelo_nst=gelo * nst / 3.0, sr_nst=sr * nst / 3.0,
                 gelo_lg3=gelo * (lg == 3), gelo_lg1=gelo * (lg == 1), elo_lg1=elo * (lg == 1), sr_W=sr * W,
                 gelo_bo5=gelo * bo5, gelo_abs=gelo * np.minimum(np.abs(gelo), 3))
        s.update(bo5=bo5.astype(float), few=few, lack=lack, absg=np.abs(gelo), absg_W=np.abs(gelo) * W)
    if "facts" in spec:
        ra, rb = f["a_rank"], f["b_rank"]
        ma, mb = ~(ra > 0), ~(rb > 0)
        la, lb = np.log(np.where(ma, 1000.0, ra)) - 5.0, np.log(np.where(mb, 1000.0, rb)) - 5.0
        both = ~ma & ~mb
        ruse = f["rank_known"] > 0
        gap = np.where(both & ruse, lb - la, 0.0)
        miss = np.where(ruse, ma.astype(float) - mb.astype(float), 0.0)
        for g in range(4):
            d[f"rk_lg{g}"] = gap * (lg == g)
        d.update(rk_W=gap * W, rk_few=gap * np.clip((3.5 - np.minimum(na, nb)) / 3.5, 0, 1), rmiss=miss,
                 rmiss_lg0=miss * (lg == 0),
                 n_gap=(na - nb), n_gap_lg0=(na - nb) * (lg == 0), ns_gap=np.where(known, f["ln_ns_a"] - f["ln_ns_b"], 0.0),
                 eff_gap=f["a_ln_eff"] - f["b_ln_eff"])
        A, ka = age_curve(f["a_age"])
        B, kb = age_curve(f["b_age"])
        ok = (ka & kb).astype(float)
        for j in range(A.shape[1]):
            d[f"age{j}"] = (A[:, j] - B[:, j]) * ok
        s["age_sum"] = (A[:, 1:].sum(1) + B[:, 1:].sum(1) - 12) / 5 * ok
        s["rk_sum"] = np.where(ruse, (np.where(ma, 2.0, la) + np.where(mb, 2.0, lb)) / 2, 0.0)
        s["rk_sum_W"] = s["rk_sum"] * W
        if "norest" not in spec:
            RA, RB = load_columns(f, "a"), load_columns(f, "b")
            for c in LOAD:
                d["d_" + c] = RA[c] - RB[c]
                s["s_" + c] = RA[c] + RB[c]
        for c in ("ret60", "ret_prev", "opp_ret_prev", "ret_recent", "ret365", "surf_switch"):
            q = SC.get(c, 1.0)
            a, b = np.clip(f["a_" + c] / q, -4, 4), np.clip(f["b_" + c] / q, -4, 4)
            d["d_" + c] = a - b
            if c in ("ret60", "ret365", "opp_ret_prev"):
                s["s_" + c] = a + b
    if "form" in spec:
        d.update(svd=f["a_sv_dev"] - f["b_sv_dev"], rtd=f["a_rt_dev"] - f["b_rt_dev"],
                 fg45=(f["a_form_g45"] - f["b_form_g45"]) * 5, fw45=f["a_form_w45"] - f["b_form_w45"],
                 fg180=(f["a_form_g180"] - f["b_form_g180"]) * 5)
        s.update(sv_dev=f["a_sv_dev"] + f["b_sv_dev"], rt_dev=f["a_rt_dev"] + f["b_rt_dev"])
    if "gbm" in spec:
        d["gbm_m"] = f["gbm_m"]
        s["gbm_t"] = f["gbm_t"]
    if "place" in spec:                                      # round two: derived.py
        d.update(home=f["home"], home_lg0=f["home"] * (lg == 0), rec=f["rec"] * 5)
        s.update(v_gps=f["v_gps"], v_tbr=f["v_tbr"] * 3, v_sv=f["v_sv"] * 5, v_gps_W=f["v_gps"] * W, v_gps_bo5=f["v_gps"] * bo5)
    if "opp" in spec:
        d.update(h2h=f["h2h"] * 5, sos=f["sos"], sos_lg0=f["sos"] * (lg == 0))
        t.update(swing=f["swing"], sos_abs=np.minimum(np.abs(f["sos"]), 2))
    if "bo5x" in spec:
        s.update({f"{c}_bo5": s[c] * bo5 for c in ("sr_sum", "gps_sum", "tbr_sum", "gbm_t", "absg", "rk_sum", "age_sum")})
        t.update(inexp_bo5=inexp * bo5, eff_bo5=t["eff"] * bo5, lg3_bo5=t["lg3"] * bo5)
    return d, s, t


def matrix(cols, names=None):
    names = list(cols) if names is None else names
    return np.column_stack([np.asarray(cols[k], float) for k in names]), names


NODES, WEIGHTS = np.polynomial.hermite_e.hermegauss(7)
WEIGHTS = WEIGHTS / WEIGHTS.sum()


def moments(theta, Xd, Xs, Xt):
    nd, ns = Xd.shape[1], Xs.shape[1]
    return Xd @ theta[:nd], Xs @ theta[nd:nd + ns], np.exp(np.clip(Xt @ theta[nd + ns:], math.log(0.02), math.log(1.5)))


def serve_probs(mud, mus, sd):
    """Serve-point win probabilities of both players at the 7 rating-uncertainty nodes."""
    xd = mud[:, None] + sd[:, None] * NODES[None, :]
    xs = mus[:, None]
    return 1 / (1 + np.exp(-(xs + xd) / 2)), 1 / (1 + np.exp(-(xs - xd) / 2))


def sets_design(mud, mus, W, lg, logit_pc, sided):
    """Columns of the sets step for one reweighted number of sets."""
    X = [((W * 4 + lg) == g).astype(float) for g in range(8)] + [logit_pc]
    if sided:
        a = np.minimum(np.abs(mud), 1.5)
        X += [a, a * a, a * W, mus - 1.0]
    return np.column_stack(X)
