"""Derived facts for the round-two variants (plan_20261223.md): the place, the opponents.  One chronological pass over the table, with
the same known-date rule as train_free.online: a match is read before any result of its own day, and enters the state on its known date.

    python derived.py      needs table.parquet and feats_exact.parquet -> derived.parquet next to them (one row per match)

Columns (0 = nothing known): v_gps, v_tbr, v_sv   games per set, tie-breaks per set and serve strength at earlier matches of the same
tournament name, against what surface and players would give; home = +1 / -1 when only A / only B plays in the own country; rec = A's minus
B's own record there; h2h = earlier meetings against expectation; sos = strength of the recent opponents, A minus B; swing = how much both
players' results vary.  Averages are pulled towards 0, so a name seen once says little.  Nothing here is written into the results table."""
from __future__ import annotations

import glob
import math
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import data as D  # noqa: E402

COLS = ["v_gps", "v_tbr", "v_sv", "home", "rec", "h2h", "sos", "swing"]
GENERIC = re.compile(r"\b(\d+|indoor|outdoor|cup|open|championships?|challenger|international|w\d+|m\d+)\b")
E10 = math.log(10) / 400


def venue(name):
    return " ".join(D.norm_name(GENERIC.sub(" ", str(name).lower())).split())


def countries(t):
    """venue name -> country code, from the ITF tournament numbers (2026-W-ITF-SVK-2026-002) of the same town name."""
    c = t.tourney_id.astype(str).str.extract(r"-ITF-([A-Z]{3})-")[0]
    u = pd.DataFrame({"v": t.venue, "c": c}).dropna()
    g = u.groupby("v").c.agg(["nunique", "first"])
    return g[(g["nunique"] == 1) & (g.index != "")]["first"].to_dict()


def nations(alias=None):
    """player key -> country code (the most frequent one in the public lists)."""
    import train_free as T
    if not list(D.SACK.glob("sackmann_*/*.csv")) and (T.OUT / "nations.csv").exists():
        return pd.read_csv(T.OUT / "nations.csv", keep_default_na=False).set_index("key").country.to_dict()  # a refit from final_training/
    fr = []
    for p in sorted(glob.glob(str(D.SACK / "sackmann_*/*.csv"))) + sorted(glob.glob(str(D.TML / "*.csv"))):
        d = pd.read_csv(p, low_memory=False, usecols=lambda c: c in ("winner_name", "loser_name", "winner_ioc", "loser_ioc"))
        for w in ("winner", "loser"):
            if f"{w}_ioc" in d:
                fr.append(pd.DataFrame({"tour": "W" if "wta" in Path(p).name else "M", "name": d[f"{w}_name"], "c": d[f"{w}_ioc"]}).dropna().value_counts().reset_index())
    b = pd.concat(fr)
    b["key"] = b.tour + "|" + b.name.map({x: D.norm_name(x) for x in b.name.unique()})
    if alias is not None:
        import identity
        b["key"] = b.key.map(identity.mapping(alias)).fillna(b.key)
    b = b.groupby(["key", "c"])["count"].sum().reset_index().sort_values(["key", "count"])
    return b.drop_duplicates("key", keep="last").set_index("key").c.to_dict()


class Sums:
    """Fading sums per key: key -> [day, weight, sums...]."""

    def __init__(self, n, days, prior):
        self.n, self.days, self.prior, self.s = n, days, prior, {}

    def add(self, k, day, *v):
        q = self.s.get(k)
        if q is None:
            self.s[k] = [day, 1., *v]
            return
        dt = day - q[0]
        a = math.exp(-abs(dt) / self.days)
        if dt >= 0:
            q[0] = day
            q[1:] = [x * a + y for x, y in zip(q[1:], (1., *v))]
        else:  # a result that became known late counts as the older result it is
            q[1:] = [x + y * a for x, y in zip(q[1:], (1., *v))]

    def read(self, k, day):
        q = self.s.get(k)
        if q is None:
            return [0.] * self.n
        a = math.exp(-max(day - q[0], 0) / self.days)
        return [x * a / (q[1] * a + self.prior) for x in q[2:]]


class State:
    def __init__(self):
        self.place, self.rec = Sums(3, 730., 30.), Sums(1, 1500., 4.)
        self.pair, self.sos, self.swing = Sums(1, 1000., 2.), Sums(1, 180., 2.), Sums(1, 365., 10.)

    def read(self, r, day):
        a, b, v, home = r[:4]
        p = self.place.read(v, day) if v else [0.] * 3
        rec = self.rec.read((a, v), day)[0] - self.rec.read((b, v), day)[0] if v else 0.
        lo, sg = (a, 1.) if a < b else (b, -1.)
        return (*p, home, rec, sg * self.pair.read((lo, b if lo == a else a), day)[0], self.sos.read(a, day)[0] - self.sos.read(b, day)[0],
                self.swing.read(a, day)[0] + self.swing.read(b, day)[0])

    def apply(self, r, day):
        a, b, v, _, gap, res, dg, dt, ds = r
        if v:
            self.place.add(v, day, dg, dt, ds)
            self.rec.add((a, v), day, res)
            self.rec.add((b, v), day, -res)
        lo, sg = (a, 1.) if a < b else (b, -1.)
        self.pair.add((lo, b if lo == a else a), day, sg * res)
        self.sos.add(a, day, -gap)
        self.sos.add(b, day, gap)
        z = res * res / .0125 - 1  # .0125: the usual squared surprise in the share of games
        self.swing.add(a, day, z)
        self.swing.add(b, day, z)


def rows(t, f, nation):
    """One tuple per match.  f: the feature file of the same matches (what was expected before each)."""
    t = t.assign(venue=t.tourney_name.map({x: venue(x) for x in t.tourney_name.unique()}))
    land = t.venue.map(countries(t)).fillna("").to_numpy()
    ka, kb = (t.tour + "|" + t.pa).to_numpy(), (t.tour + "|" + t.pb).to_numpy()
    ha, hb = (np.array([c != "" and nation.get(k) == c for k, c in zip(x, land)], float) for x in (ka, kb))
    v = np.where((t.venue == "") | t.level.eq("D"), "", t.tour + "|" + t.venue + "|" + t.surface.astype(str))
    ga, gb, ns = t.ga.to_numpy(float), t.gb.to_numpy(float), np.maximum(t.nsets.to_numpy(float), 1)
    res = ga / np.maximum(ga + gb, 1) - 1 / (1 + 10 ** (-f.gelo_diff.to_numpy(float) / 400))
    dg = (ga + gb) / ns - f.ctx_gps.to_numpy(float) - f.gps_sum.to_numpy(float)
    dt = t.n_tb.to_numpy(float) / ns - f.ctx_tbr.to_numpy(float) - f.tbr_sum.to_numpy(float)
    asv, asp, bsv, bsp = ((t[f"{s}_1stWon"] + t[f"{s}_2ndWon"]).to_numpy(float) if q else t[f"{s}_svpt"].to_numpy(float) for s in "ab" for q in (1, 0))
    with np.errstate(all="ignore"):
        lg = lambda w, n: (lambda q: np.log(q / (1 - q)))(np.clip((w + .5) / (n + 1), .05, .95))  # noqa: E731
        ds = (lg(asv, asp) + lg(bsv, bsp)) / 2 - lg(f.ctx_sv.to_numpy(float) * 1e6, 1e6) - f.sr_sum.to_numpy(float) / 2
    ds = np.where(np.isfinite(ds) & (asp >= 20) & (bsp >= 20), ds, 0.)
    return list(zip(ka.tolist(), kb.tolist(), v.tolist(), (ha - hb).tolist(), (f.gelo_diff.to_numpy(float) * E10).tolist(), res.tolist(), dg.tolist(), dt.tolist(), ds.tolist()))


def online(t, f, nation):
    S, R = State(), rows(t, f, nation)
    day, known = t.day_ord.tolist(), t.known_ord.to_numpy()
    ok = t.complete.to_numpy(bool) & ~t.winner_conflict.fillna(False).to_numpy().astype(bool)
    o = np.lexsort((np.arange(len(t)), known))
    o = o[ok[o]]
    order, when, j = o.tolist(), known[o].tolist(), 0
    out = np.zeros((len(t), len(COLS)), np.float32)
    for i, d in enumerate(day):
        while j < len(order) and when[j] <= d:
            S.apply(R[order[j]], day[order[j]])
            j += 1
        out[i] = S.read(R[i], d)
    return out, S


if __name__ == "__main__":
    import train_free as T
    t0 = time.time()
    t = T.load(True)
    f = pd.read_parquet(T.OUT / "feats_exact.parquet", columns=["row_id", "gelo_diff", "ctx_gps", "ctx_tbr", "ctx_sv", "gps_sum", "tbr_sum", "sr_sum"])
    assert (f.row_id.to_numpy() == t.row_id.to_numpy()).all()
    X, _ = online(t, f, nations(pd.read_csv(T.OUT / "alias.csv")))
    d = pd.DataFrame(X, columns=COLS)
    d.insert(0, "row_id", t.row_id.to_numpy())
    d.to_parquet(T.OUT / "derived.parquet", index=False)
    print("derived", d.shape, round(time.time() - t0), "s;", {c: round(float((d[c] != 0).mean()), 3) for c in COLS})
