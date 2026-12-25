"""F3: how often does the served rule ("the last one-day match of both sides was in the group without ODI status") name the right group,
and what does it gain when it is used instead of the truth? Uses only matches before each match."""
import numpy as np
import pandas as pd

import lab_run as X

t = X.table("A")
q = t[t.fmt.eq("ODI") & t.team_type.eq("international") & t.inns.eq(1)].sort_values(["day", "match_id"], kind="stable")
OTHER = "Men's ODM intl-other"
for g, h in q.groupby("gender"):
    last, day, rule = {}, None, {}
    wait = []
    for r in h.itertuples():
        if r.day != day:
            for a, b, c in wait:
                last[a] = last[b] = c
            wait, day = [], r.day
        x, y = last.get(r.bat), last.get(r.bowl)
        rule[r.match_id] = x if x == y and x is not None else None
        wait.append((r.bat, r.bowl, r.comp))
    h = h.assign(rule=h.match_id.map(rule), other=h.comp.str.contains("intl-other"))
    h = h[h.year >= 2016]
    h["says_other"] = h.rule.fillna("").str.contains("intl-other")
    print(g, pd.crosstab(h.other, h.says_other).to_string())
    if g == "male":
        keep = h
t0 = t
for F in ("",):
    for key in ("ODI_total", "ODI_o10", "ODI_o5"):
        A, W = np.load(X.OUT / f"arm{F}_A_inc.npz")[key], np.load(X.OUT / f"arm{F}_other_inc.npz")[key]
        fr = np.load(X.OUT / f"frame{F}_{key}.npz")
        says = dict(zip(keep.match_id.astype(str), keep.says_other))
        r0 = (t.comp.astype(str).to_numpy()[fr["ow"]] == OTHER) & np.isfinite(A).all((0, 2)) & np.isfinite(W).all((0, 2))
        s = np.array([says.get(m, False) for m in fr["mid"]])
        hit = (fr["y"][:, None] > fr["L"]).astype(float)
        p, w = A.mean(0), W.mean(0)
        use = np.where(s[:, None], p, w)
        for nm, a, b in (("2016-22", 2016, 2022), ("2023-26", 2023, 2026)):
            r = r0 & (fr["year"] >= a) & (fr["year"] <= b)
            if len(np.unique(fr["mid"][r])) < 10:
                print(key, nm, "too few"); continue
            c = lambda z: np.clip(z[r], 1e-4, 1 - 1e-4)
            for lab, z in (("rule", use), ("truth", p)):
                d = X.paired(c(z), c(w), hit[r], fr["mid"][r])
                print(f"{key:9s} {nm} {lab:5s} matches {d['matches']:3d} rule fires {len(np.unique(fr['mid'][r & s])):3d}  {d['new']:.4f} against {d['old']:.4f}  change {d['diff']:+.4f} ({d['lo98']:+.4f}, {d['hi98']:+.4f})")
