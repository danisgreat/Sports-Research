"""Training and walk-forward test of the bookmaker-free tennis model (plan.md holds the variants and the choice rule).

    T=~/sports_private_data/model_boost_2026_12_17/tennis/free   (table.parquet there: see REPORT_FREE.md for its source)
    python train_free.py feats [exact]      # one strict online pass -> feats[_exact].parquet
    python train_free.py folds NAME [exact] # walk-forward yearly fits 2016-2026 of one chain variant -> pred_NAME.npz
Everything is chronological: a result is applied only on or after its known date, a fold is fitted on 1 January.
"""
from __future__ import annotations

import heapq
import json
import math
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import free_core as C  # noqa: E402
import model as M  # noqa: E402
import stage2 as S2  # noqa: E402
import stage3 as S3  # noqa: E402
import validate as V  # noqa: E402

OUT = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis/free"
YEARS = list(range(2016, 2027))
MG = np.arange(-12.5, 13.0, 1.0)
TG = {3: np.arange(14.5, 32.0, 1.0), 5: np.arange(24.5, 52.0, 1.0)}
RANK_SRC = {"tml", "sackmann"}


def elo():
    """Rating constants: elo.json in the private folder (a set chosen by tune_elo.py), else ../elo_params.json, which main's other models use."""
    f = OUT / "elo.json"
    return json.loads(f.read_text()) if f.exists() else dict(V.TUNED)


# ------------------------------------------------------------------------------------------------ table
def last_day():
    """Last playing day of the table: 15 Dec 2026 unless checks/table_free.py onekey wrote a later one."""
    f = OUT / "end.txt"
    return pd.Timestamp(f.read_text().strip() if f.exists() else "2026-12-15")


def load(exact=False):
    t = pd.read_parquet(OUT / "table.parquet")
    if "rated" in t:  # checks/gap_fill.py: rows that stay in the file and teach the model nothing
        t = t[t.rated].reset_index(drop=True)
    if exact:
        ex = t.exact_day.notna()
        d = pd.to_datetime(t.loc[ex, "exact_day"])
        lag = np.where(t.loc[ex, "exact_src"].astype(str).isin(["tennisdb", "tml_day"]), 2, 1)
        t.loc[ex, "day"] = d.to_numpy()
        t.loc[ex, "known"] = (d + pd.to_timedelta(lag, unit="D")).to_numpy()
        t = t[t.day <= last_day()]
    t["mtb"], t["mtb_event"] = V.mtb_flags(t)
    return M.prepare(t)


# ------------------------------------------------------------------------------------------------ online pass
SIDE = list(C.EXT) + list(C.SCHED)


def match_tuples(t):
    asv, asp = (t["a_1stWon"] + t["a_2ndWon"]).to_numpy(), t["a_svpt"].to_numpy()
    bsv, bsp = (t["b_1stWon"] + t["b_2ndWon"]).to_numpy(), t["b_svpt"].to_numpy()
    st = np.isfinite(asv) & np.isfinite(bsv) & (asp >= 20) & (bsp >= 20) & (asv <= asp) & (bsv <= bsp)
    ok = t.complete.to_numpy() & ~t.winner_conflict.fillna(False).to_numpy().astype(bool)
    stat = t.status.astype(str).to_numpy()
    gave = np.isin(stat, ["RET", "WO", "DEF"])
    aw = t.a_won.to_numpy()
    ka, kb = (t.tour + "|" + t.pa).to_numpy(), (t.tour + "|" + t.pb).to_numpy()
    cols = [ka, kb, t.tour.to_numpy(), t.surface.fillna("").to_numpy(), t.level.to_numpy(), t.day_ord.to_numpy(), aw,
            t.ga.to_numpy(), t.gb.to_numpy(), t.nsets.to_numpy(), t.n_tb.to_numpy(),
            [(x, y) if s else None for x, y, s in zip(asv, asp, st)], [(x, y) if s else None for x, y, s in zip(bsv, bsp, st)],
            ok, stat == "WO", gave & (aw == 0), gave & (aw == 1),
            (t.nsets.to_numpy() == t.best_of.to_numpy()).astype(int)]
    return [c.tolist() if hasattr(c, "tolist") else c for c in cols]


def online(t, checkpoints=(), take=None):
    """One chronological pass. Returns (base features, side features, ranks) aligned to t; `take(D, state)` is called with
    the state after every result known on or before each checkpoint D."""
    O = C.Online(elo())
    T = match_tuples(t)
    rows = list(zip(*T))
    day, known = t.day_ord.tolist(), t.known_ord.tolist()
    src = t.source.isin(RANK_SRC).tolist()
    ra, rb = t.a_rank.tolist(), t.b_rank.tolist()
    td = pd.to_datetime(t.tdate).map(pd.Timestamp.toordinal).tolist()
    n = len(t)
    X = np.zeros((n, len(M.FEATURES)), np.float64)
    S = np.zeros((n, 2 * len(SIDE)), np.float32)
    K = np.full((n, 3), np.nan, np.float32)
    pend, cps = [], sorted(checkpoints)

    def until(d):
        while pend and pend[0][0] <= d:
            O.apply(rows[heapq.heappop(pend)[1]])

    for i in range(n):
        d = day[i]
        while cps and cps[0] < d:
            until(cps[0])
            take(cps.pop(0), O)
        until(d)
        r = rows[i]
        ka, kb, tour, surf, level = r[:5]
        X[i] = O.R.features(ka, kb, tour, surf, level, d)
        S[i] = O.side(ka, kb, d, surf) + O.side(kb, ka, d, surf)
        if src[i]:
            va, vb = (ra[i] if ra[i] == ra[i] and ra[i] > 0 else -1), (rb[i] if rb[i] == rb[i] and rb[i] > 0 else -1)
            O.rank[ka], O.rank[kb] = (td[i], va), (td[i], vb)
        else:
            va, vb = O.rank_of(ka, d), O.rank_of(kb, d)
        if va is not None and vb is not None:
            K[i] = (va, vb, 1)
        else:
            K[i] = (-1, -1, 0)
        heapq.heappush(pend, (known[i], i))
    while cps:
        until(cps[0])
        take(cps.pop(0), O)
    return X, S, K


def births():
    """Birth year (decimal) per player key, from the ages in the public result files (median over rows)."""
    import glob
    import data as D
    if not list(D.SACK.glob("sackmann_*/*.csv")) and (OUT / "births.parquet").exists():
        return pd.read_parquet(OUT / "births.parquet").birth  # a refit from final_training/, without the raw files
    fr = []
    for p in sorted(glob.glob(str(D.SACK / "sackmann_*/*.csv"))) + sorted(glob.glob(str(D.TML / "*.csv"))) + \
            sorted(glob.glob(str(D.TML / "atp_quali/*.csv"))):
        tour = "W" if "wta" in Path(p).name else "M"
        d = pd.read_csv(p, low_memory=False, usecols=lambda c: c in ("tourney_date", "winner_name", "loser_name", "winner_age", "loser_age"))
        y = pd.to_datetime(d.tourney_date.astype(str).str[:8], format="%Y%m%d", errors="coerce")
        y = y.dt.year + (y.dt.dayofyear - 1) / 365.25
        for w in ("winner", "loser"):
            a = pd.to_numeric(d[f"{w}_age"], errors="coerce")
            k = a.between(12, 55) & y.notna()
            fr.append(pd.DataFrame({"tour": tour, "name": d.loc[k, f"{w}_name"], "b": (y - a)[k]}))
    b = pd.concat(fr)
    nm = {x: D.norm_name(x) for x in b.name.unique()}
    b["key"] = b.tour + "|" + b.name.map(nm)
    if (OUT / "alias.csv").exists():
        import identity
        b["key"] = b.key.map(identity.mapping(pd.read_csv(OUT / "alias.csv"))).fillna(b.key)
    g = b.groupby("key").b.agg(["median", "count", lambda s: s.quantile(.9) - s.quantile(.1)])
    g.columns = ["birth", "n", "spread"]
    return g[g.spread < 1.5].birth  # one name, two people: unknown


def feats(exact=False):
    t0 = time.time()
    t = load(exact)
    X, S, K = online(t)
    f = pd.DataFrame(X, columns=M.FEATURES)
    for j, c in enumerate(SIDE):
        f["a_" + c], f["b_" + c] = S[:, j], S[:, j + len(SIDE)]
    f["a_rank"], f["b_rank"], f["rank_known"] = K.T
    b = births()
    yr = pd.to_datetime(t.day).dt.year + (pd.to_datetime(t.day).dt.dayofyear - 1) / 365.25
    f["a_age"] = (yr - (t.tour + "|" + t.pa).map(b)).to_numpy()
    f["b_age"] = (yr - (t.tour + "|" + t.pb).map(b)).to_numpy()
    for c in ("row_id", "day_ord", "known_ord", "ga", "gb", "a_won", "nsets", "best_of", "tb_at"):
        f[c] = t[c].to_numpy()
    f["new_row"], f["date_kind"] = t.new_row.to_numpy(), t.date_kind.to_numpy()
    f["W"] = (t.tour == "W").astype(int).to_numpy()
    f["surf"] = t.surface.map(C.SURF).fillna(4).astype(int).to_numpy()
    f["lg"] = t.level.map(C.LEVEL_GROUP).fillna(1).astype(int).to_numpy()
    f["level"] = t.level.to_numpy()
    f["bo5"] = (t.best_of == 5).astype(int).to_numpy()
    f["usable"] = V.usable_rows(t) & ~(t.bounded.to_numpy(bool) if "bounded" in t else False)  # only a span of days known: never fitted on, never scored
    f["tdate"] = pd.to_datetime(t.tdate).to_numpy()
    f.to_parquet(OUT / f"feats{'_exact' if exact else ''}.parquet", index=False)
    b.to_frame().to_parquet(OUT / "births.parquet")
    print("feats", f.shape, "ages known", float(f.a_age.notna().mean()), round(time.time() - t0), "s")


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "feats":
        feats("exact" in a)
    else:
        import folds_free as FF
        FF.main(a)
