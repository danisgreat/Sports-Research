"""Final fit of the served bookmaker-free cricket model on everything up to 15 Dec 2026 (research machine only).

Reads the private Drive tables (features.parquet, wf_models, wf_dists) and run_free.py's kept specification, and writes the
small committed file params/free_params.json that predict_free.py needs. The 17 Dec mean models and ratings stay where they are
(../params/model_params.json, ../params/state.json)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import free_fit as FF  # noqa: E402
import free_lab as L  # noqa: E402
import run_free as R  # noqa: E402

Y = 2027


def num(x, k=5):
    if isinstance(x, dict):
        return {str(a): num(b, k) for a, b in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [num(v, k) for v in x]
    if isinstance(x, (float, np.floating)):
        return round(float(x), k)
    if isinstance(x, np.integer):
        return int(x)
    return x


def one(key):
    """One target's record and its first-innings residual ratios (private part file; each step is short)."""
    t = L.load()
    means = L.wf_means(t)
    spec = json.loads((R.OUT / f"spec_{key}.json").read_text())
    if spec.get("gbm") or spec.get("cal") or spec.get("fam"):
        raise SystemExit(f"{key}: kept piece without a served form: {spec}")
    K = R.Key(t, means, key, FF.ids_of(t), np.load(R.OUT / "phase_J.npy"))
    f, c, fits = K.means(spec.get("feats", ""), spec.get("alpha", 300.0))
    D = K.dist(f, c, Y, False)
    d = D["*"]
    par = (float(K.ch["shift"]), K.ch["rho"], 1.0)
    if K.total and spec.get("chase"):
        par = K.fit_chase(D, f, c, Y, spec["chase"], (-3.0, 0.4, 1.0))
    rec = {"spec": spec, "dist": num({k: d[k] for k in ("sd_a", "sd_b", "sd_min", "bw", "zq")}, 4), "chase": num(par, 4) if K.total else None,
           "overshoot": num(K.ov) if K.total else None}
    if spec.get("feats"):
        rec["ridge"] = num(fits[Y], 6)
        rec["state"] = num(K.state, 4)
        if "J" in spec["feats"]:
            rec["joint"] = slim(K.jlast)
    (R.OUT / f"part_{key}.json").write_text(json.dumps(rec))
    r = K.have & (K.i2 == 0) & (K.year >= 2018) & np.isfinite(f)
    np.save(R.OUT / f"ratio_{key}.npy", np.where(r, K.y / np.where(f > 0, f, 1), np.nan))
    print(key, spec, par, len(json.dumps(rec)) // 1000, "kB", flush=True)


def slim(x):
    return num({g: {e: {a: v for a, v in m.items() if abs(v) > 5e-4} for e, m in y.items()} for g, y in x.items()}, 4)


def corr(a, b):
    """Normal-score correlation of two targets' residuals on the same first innings, 2018 on."""
    from scipy.stats import norm, rankdata
    x, y = np.load(R.OUT / f"ratio_{a}.npy"), np.load(R.OUT / f"ratio_{b}.npy")
    r = np.isfinite(x) & np.isfinite(y)
    n = r.sum()
    return [round(float(np.corrcoef(norm.ppf(rankdata(x[r]) / (n + 1)), norm.ppf(rankdata(y[r]) / (n + 1)))[0, 1]), 4), int(n)]


def join():
    t = L.load()
    ids = FF.ids_of(t)
    out = {"cutoff": L.LAST, "targets": {k: json.loads((R.OUT / f"part_{k}.json").read_text()) for k in L.KEYS}, "corr": {}}
    if any("J" in v["spec"].get("feats", "") for v in out["targets"].values()):
        out["phases"] = [slim(FF.joint_ratings(t, ids, np.nan_to_num(r), np.isfinite(r), start=2026)[1]) for r in FF.phases(t)]
    for a, b in (("T20_p", "T20_o10"), ("T20_p", "T20_total"), ("T20_o10", "T20_total"), ("ODI_o5", "ODI_o10"), ("ODI_o5", "ODI_total"),
                 ("ODI_o10", "ODI_total")):
        out["corr"][f"{a}|{b}"] = corr(a, b)
    # typical rest: median days since a side's previous match in the format, by competition (2020 on, gaps under 60 days)
    q = t[(t.year >= 2020) & (t.inns == 1)]
    rest = np.r_[q.rest_bat, q.rest_bowl]
    comp = np.r_[q.comp.astype(str), q.comp.astype(str)]
    ok = np.isfinite(rest) & (rest < 60)
    out["rest"] = {c: float(np.median(rest[ok & (comp == c)])) for c in np.unique(comp) if (ok & (comp == c)).sum() >= 30}
    out["rest"]["*"] = float(np.median(rest[ok]))
    # typical days between two match days of a competition in season (the season clock's gap)
    gap = {}
    for c, h in t[(t.year >= 2020)].groupby("comp"):
        g = np.diff(np.unique(h.day.to_numpy()))
        g = g[g <= FF.SEASON_GAP]
        if len(g) >= 10:
            gap[c] = float(np.median(g))
    out["gap"] = dict(gap, **{"*": float(np.median(list(gap.values())))})
    p = HERE / "params" / "free_params.json"
    p.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
    print("corr", out["corr"], "rest", {k: out["rest"].get(k) for k in ("BBL", "WBBL", "Men's T20I", "*")}, "gap", gap.get("BBL"), "kB",
          p.stat().st_size // 1000)


if __name__ == "__main__":
    for a in sys.argv[1:] or [*L.KEYS, "join"]:
        join() if a == "join" else one(a)
