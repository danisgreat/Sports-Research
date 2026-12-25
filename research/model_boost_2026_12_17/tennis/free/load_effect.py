"""Size of the schedule-load effect in the served model: 200 real late-2026 pairings per tier, one player's load changed,
the other left at the typical value.   python load_effect.py  -> results/schedule_load_effect.csv"""
import math
from datetime import date

import numpy as np
import pandas as pd

import predict_free as P
from train_free import HERE, OUT

CASES = {  # rest days, matches in 7 days, games in the last match if it was within 3 days, weeks in a row, gave up last match
    "typical": None, "played yesterday, 1 match in 7 days": (1, 1, 21, 1, 0), "played yesterday, 3 matches in 7 days": (1, 3, 21, 1, 0),
    "played yesterday, 5 matches in 7 days, 3rd week in a row": (1, 5, 21, 3, 0),
    "played yesterday, a 34-game match": (1, 1, 34, 1, 0), "10 days off": (10, 0, 0, 0, 0), "30 days off": (30, 0, 0, 0, 0),
    "60+ days off": (60, 0, 0, 0, 0), "retired in the last match, 10 days ago": (10, 0, 0, 0, 1)}


def put(f, side, c):
    rest, n7, gp, streak, ret = c
    v = dict(lnrest=math.log1p(rest), layoff=float(rest > 45), n7=n7, n14=max(n7, int(rest <= 14)), streak=streak, g_prev=gp if rest <= 3 else 0,
             g7=21.0 * n7 + (gp - 21 if rest <= 3 and n7 else 0), tb_prev=0, dec_prev=float(gp > 30 and rest <= 3), ret_prev=ret,
             ret60=ret, ret_recent=math.exp(-rest / 30) if ret else 0, opp_ret_prev=0, surf_switch=0, ret365=ret)
    return {**f, **{f"{side}_{k}": np.array([float(x)]) for k, x in v.items()}}


def moments(f, bo):
    D, _ = P.distribution(f, bo)
    win = sum(q.sum() for (w, _), q in D.items() if w == "A")
    J = sum(D.values())
    g = np.arange(J.shape[0])
    return win, (J * (g[:, None] - g[None])).sum(), (J * (g[:, None] + g[None])).sum()


t = pd.read_parquet(OUT / "table.parquet", columns=["tour", "pa", "pb", "level", "surface", "day", "best_of", "complete"])
t = t[t.complete & (t.day >= "2026-09-01")]
out = []
rng = np.random.default_rng(0)
for tier, lv in (("Tour", ["T"]), ("Challenger/125", ["CH", "W125"]), ("ITF", ["ITF"])):
    q = t[t.level.isin(lv)]
    acc = {k: [] for k in CASES}
    for r in q.iloc[rng.permutation(len(q))[:200]].itertuples():
        P.event = lambda text, tour, r=r: (r.level, r.surface or "", "table")
        g = dict(competition="ATP" if r.tour == "M" else "WTA", home=r.pa, away=r.pb, surface=r.surface or None, best_of=3, scheduled_start="2026-12-16")
        try:
            f, info, *_ = P._setup(g, None)
        except P.Refusal:
            continue
        typ = P.params()["typical_load"][f"{int(f['W'][0])}{int(f['lg'][0])}"]
        base = (typ["rest"], int(typ["n7"]), 21, 1, 0)
        f = put(put(f, "a", base), "b", base)
        m0 = moments(f, 3)
        for k, c in CASES.items():  # both seats, so the average does not depend on who is home
            if c:
                m1, m2 = moments(put(f, "a", c), 3), moments(put(f, "b", c), 3)
                acc[k].append((((m1[0] - m0[0]) - (m2[0] - m0[0])) / 2, ((m1[1] - m0[1]) - (m2[1] - m0[1])) / 2, (m1[2] + m2[2]) / 2 - m0[2]))
    for k, v in acc.items():
        if v:
            a = np.array(v)
            out.append(dict(tier=tier, case=k, pairings=len(a), win_chance_points=100 * a[:, 0].mean(), margin_games=a[:, 1].mean(), total_games=a[:, 2].mean()))
d = pd.DataFrame(out).round(3)
d.to_csv(HERE / "results/schedule_load_effect.csv", index=False)
print(d.to_string())
