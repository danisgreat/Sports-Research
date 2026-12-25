"""The served files of the full retrain (plan_20261223.md, round two): params/retrain.json. Research machine only.

    python build_retrain.py write          models of the last fit, ratings with every result known at the cutoff -> params/retrain.json
    python build_retrain.py verify 40      the serving code with the year-2026 models must return the tested forecasts of the last match days
    python build_retrain.py compare        rebuild in memory and compare with the shipped file

Training cutoff, set by the owner: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00:00Z. Every match used had finished by then."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import build_free as B  # noqa: E402
import build_refresh as BR  # noqa: E402
import free_fit as FF  # noqa: E402
import lab_tables as T  # noqa: E402
import retrain as RT  # noqa: E402

L, X, VA = RT.L, RT.X, RT.VA
OUT = HERE / "params" / "retrain.json"
CUT = {"aedt": "2026-12-22T00:00:00+11:00", "utc": RT.CUTOFF_UTC}
PAIRS = (("T20_p", "T20_o10"), ("T20_p", "T20_total"), ("T20_o10", "T20_total"), ("ODI_o5", "ODI_o10"), ("ODI_o5", "ODI_total"), ("ODI_o10", "ODI_total"))


def ratios(K, f):
    r = K.have & (K.i2 == 0) & (K.year >= 2018) & np.isfinite(f)
    return np.where(r, K.y / np.where(f > 0, f, 1), np.nan)


def corr(x, y):
    from scipy.stats import norm, rankdata
    r = np.isfinite(x) & np.isfinite(y)
    n = r.sum()
    return [round(float(np.corrcoef(norm.ppf(rankdata(x[r]) / (n + 1)), norm.ppf(rankdata(y[r]) / (n + 1)))[0, 1]), 4), int(n)]


def habits(t):
    """Typical rest of a side and typical gap between match days, by competition, from recorded dates (2020 on), as build_free.join."""
    q = t[(t.year >= 2020) & (t.inns == 1)]
    rest, comp = np.r_[q.rest_bat, q.rest_bowl], np.r_[q.comp.astype(str), q.comp.astype(str)]
    ok = np.isfinite(rest) & (rest < 60)
    r = {c: float(np.median(rest[ok & (comp == c)])) for c in np.unique(comp) if (ok & (comp == c)).sum() >= 30}
    gap = {}
    for c, h in t[t.year >= 2020].groupby("comp"):
        g = np.diff(np.unique(h.day.to_numpy()))
        g = g[g <= FF.SEASON_GAP]
        if len(g) >= 10:
            gap[c] = float(np.median(g))
    return dict(r, **{"*": float(np.median(rest[ok]))}), dict(gap, **{"*": float(np.median(list(gap.values())))})


def blob(last, Y, arm="R", joint_day=None):
    """Everything the serving code reads: ratings with results up to `last`, models fitted before 1 January Y (Y = 2027: on everything).

    The joint ratings of the over-10 line are fitted on everything up to `last`. The test refitted them on the first of each month only, so its
    December forecasts used slightly older ones; joint_day (the first of the month) asks for exactly those, for `verify`."""
    inn, pl = RT.full_innings()
    _, state = T.build(inn[inn.date <= pd.Timestamp(last)].reset_index(drop=True), pl[pl.date <= pd.Timestamp(last)])
    t = RT.load(last)
    means = {k: RT.wf_means(t, arm, k) for k in VA.TARGETS}
    ch = RT.base_chase(t, means)
    dist = {k: RT.base_dist(t, k, means[k]) for k in VA.TARGETS}
    ids, ph, where = FF.ids_of(t), RT.phase_inputs(RT.load())[:len(t)], RT.place(t, partial=Y < 2027)
    free, ratio = {}, {}
    for key in L.KEYS:
        spec = X.SPEC[key]
        K = RT.Key(t, key, means[key], ch["ODI" if key.startswith("ODI") else "T20"], ids, ph, where)
        f, c, fits = K.means(spec.get("feats", ""), spec.get("alpha", 300.0))
        par, start = (float(K.ch["shift"]), K.ch["rho"], 1.0), (0.0, 0.2, 1.0)
        for y in range(2016, Y + 1) if K.total and spec.get("chase") else ():        # each year starts from the last one's answer, as in the test
            par = start = K.fit_chase(K.dist(f, c, y, False), f, c, y, spec["chase"], start)
        d = K.dist(f, c, Y, False)["*"]
        rec = {"spec": spec, "dist": B.num({k: d[k] for k in ("sd_a", "sd_b", "sd_min", "bw", "zq")}, 5), "chase": B.num(par, 5) if K.total else None, "overshoot": B.num(K.ov) if K.total else None}
        if spec.get("feats"):
            q = np.ones(len(t), bool) if joint_day is None else (t.date < pd.Timestamp(joint_day)).to_numpy()
            old = t[q].reset_index(drop=True)
            jl = K.jlast if joint_day is None else FF.joint_ratings(old, FF.ids_of(old), np.nan_to_num(K.r)[q], K.have[q], start=2026)[1]
            rec |= {"ridge": B.num(fits[Y], 7), "state": B.num(K.state, 5), "joint": B.slim(jl)}
        free[key], ratio[key] = rec, ratios(K, f)
        X.log("final", key, "chase", rec["chase"], "| spread", round(d["sd_a"], 3), round(d["sd_b"], 3))
    rest, gap = habits(t)
    q = np.ones(len(t), bool) if joint_day is None else (t.date < pd.Timestamp(joint_day)).to_numpy()
    old = t[q].reset_index(drop=True)
    model = {}
    for key in VA.TARGETS:
        model[key] = dict(json.loads((RT.WF / arm / f"{key}_{Y}.json").read_text()), dist=dist[key])
    return {"cutoff": str(last), "training_cutoff": CUT, "source": "Cricsheet archive of 21 Dec 2026 (ODC-BY 1.0); Vijay Hazare, Syed Mushtaq Ali and the T20 results of the gap fill from Wikipedia (CC BY-SA 4.0) and CricketNmore (result facts)",
            "model": {"targets": model, "chase": {k: v for k, v in ch.items() if k != "draws"}, "chosen": RT.CHOSEN}, "state": BR.compact(state),
            "free": {"targets": free, "corr": {f"{a}|{b}": corr(ratio[a], ratio[b]) for a, b in PAIRS}, "rest": rest, "gap": gap,
                     "phases": [B.slim(FF.joint_ratings(old, FF.ids_of(old), np.nan_to_num(r[q]), np.isfinite(r[q]), start=int(str(last)[:4]))[1]) for r in FF.phases(t)]}}


def verify(days):
    """Tested forecasts (arm R: over probabilities on the test lines) against the serving code, on the last `days` match days before 15 Dec 2026."""
    import predict_free as PF
    from datetime import date
    here, X.OUT = X.OUT, HERE.parents[4] / "data" / "cricket" / "out"            # the 17 Dec table with sides and grounds is kept there
    t, P = X.table("A"), np.load(RT.R2 / "arm_R.npz")
    X.OUT = here
    worst, n, seen = 0.0, 0, {}
    when = sorted(t.date[t.date >= pd.Timestamp("2026-06-01")].unique())
    pick = [when[i] for i in np.linspace(0, len(when) - 1, days).round().astype(int)]
    fr = {k: dict(np.load(X.OUT / f"frame_{k}.npz")) for k in L.KEYS}
    for d in pick:
        d = pd.Timestamp(d)
        b = blob((d - pd.Timedelta(days=1)).date(), 2026, joint_day=d.replace(day=1))
        for key in L.KEYS:
            z = fr[key]
            for i in np.where(t.date.to_numpy()[z["ow"]] == d.to_datetime64())[0]:
                if not np.isfinite(P[key][:, i]).all():
                    continue
                r = t.iloc[z["ow"][i]]
                m = PF.Match.__new__(PF.Match)
                m.saved_as(b, r, date.fromisoformat(str(d.date())))
                o = m.over_total("home", z["L"][i]) if key.endswith("total") else m.over_key(key, "home", z["L"][i])
                e = float(np.abs(np.array(o) - P[key][:, i]).max())
                worst, n = max(worst, e), n + 1
                seen[key] = max(seen.get(key, 0.0), e)
        X.log("verify", d.date(), "innings so far", n, "largest difference", round(worst, 6), {k: round(v, 6) for k, v in seen.items()})
    return worst, n


if __name__ == "__main__":
    a = sys.argv[1]
    if a == "verify":
        w, n = verify(int(sys.argv[2]))
        print("VERIFIED" if w < 0.001 and n else "DIFFERENT", n, "innings, largest probability difference", round(w, 6))
    else:
        r = blob(RT.LAST, 2027)
        s = json.dumps(r, separators=(",", ":"), ensure_ascii=False)
        if a == "write":
            OUT.write_text(s, encoding="utf8")
            print("written", OUT, len(s) // 1000, "kB", r["cutoff"], r["training_cutoff"])
        else:
            (RT.R2 / "retrain_rebuilt.json").write_text(s, encoding="utf8")
            d = list(BR.differs(json.loads(s), json.loads(OUT.read_text(encoding="utf8")), 1e-6))
            print("shipped file and rebuild:", "EQUAL" if not d else f"{len(d)} DIFFERENCES", d[:10])
            raise SystemExit(1 if d else 0)
