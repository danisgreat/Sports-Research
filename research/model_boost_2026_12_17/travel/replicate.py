"""Held-out check: effects measured in some competitions, then applied unchanged to competitions not looked at before.

Rugby union: points per 1,000 m of ground altitude from Super Rugby + URC -> Currie Cup totals.
Soccer: goals per 1,000 m climbed by the away side from the Bolivian, Ecuadorian, Peruvian and Colombian leagues -> Copa Libertadores and Copa Sudamericana margins.
"""
import csv
import sys

import numpy as np
import pandas as pd

from ml.boost import travel as T
from research.model_boost_2026_12_17.travel import test_value as V

CURRIE = {"Blue Bulls": ("Pretoria", 1332), "Bulls XV": ("Pretoria", 1332), "Golden Lions": ("Johannesburg", 1767), "Lions": ("Johannesburg", 1767), "Free State Cheetahs": ("Bloemfontein", 1396),
          "Cheetahs": ("Bloemfontein", 1396), "Griquas": ("Kimberley", 1200), "Leopards": ("Potchefstroom", 1350), "Griffons": ("Welkom", 1380), "Pumas": ("Mbombela", 670),
          "Western Province": ("Cape Town", 15), "Stormers XXIII": ("Cape Town", 15), "Natal Sharks": ("Durban", 10), "Sharks (Currie Cup)": ("Durban", 10), "Sharks": ("Durban", 10),
          "Sharks XV": ("Durban", 10), "Eastern Province Kings": ("Gqeberha", 60), "Boland Cavaliers": ("Wellington", 120)}


def past_mean(v, years):
    """Average of all earlier years (0 when there is none)."""
    return np.array([v[years < y].mean() if (years < y).sum() >= 30 else 0.0 for y in years])


def rugby():
    d = V.union()
    y = (d.total.astype(float) - d.t.astype(float)).to_numpy()
    h = np.array([p.alt / 1000 if p else np.nan for p in d.site])
    sr = (d.competition == "Super Rugby").to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(h)
    A = np.c_[np.ones(ok.sum()), sr[ok], h[ok]]
    b, *_ = np.linalg.lstsq(A, y[ok], rcond=None)
    print(f"rugby union: {b[2]:+.2f} points of total per 1,000 m of ground altitude (Super Rugby + URC, {ok.sum()} games)")
    c = pd.read_csv(V.P / "rugby_union/games.csv", low_memory=False)
    f = pd.read_parquet(V.P / "rugby_union/improve_data/tables/rerun_preds.parquet", columns=["source_ref", "pt_base"]).drop_duplicates("source_ref")
    c = c[(c.competition == "Currie Cup") & c.home.isin(CURRIE) & (c.neutral.fillna(0).astype(float) == 0)].merge(f, on="source_ref").dropna(subset=["pt_base"]).sort_values("date")
    r, alt, yr = (c.home_score + c.away_score - c.pt_base).to_numpy(float), c.home.map(lambda t: CURRIE[t][1] / 1000).to_numpy(float), c.date.str[:4].astype(int).to_numpy()
    for lab, k in (("above 1,000 m", alt > 1), ("below 1,000 m", alt <= 1)):
        print(f"   Currie Cup {lab}: n={k.sum()} points above forecast {r[k].mean():+.2f}")
    a0, a1 = past_mean(r, yr), b[2] * alt + past_mean(r - b[2] * alt, yr)
    print("   Currie Cup totals, squared error change with the fixed effect: %+.2f (%+.2f, %+.2f) p=%.4f" % V.boot((r - a1) ** 2 - (r - a0) ** 2, c.date.to_numpy()), f"on {len(c)} games, {c.date.min()} to {c.date.max()}")


def soccer():
    X, Y = [], []
    for comp, cc in (("Soccer/Bolivia Division Profesional", "BO"), ("Soccer/Ecuador top tier", "EC"), ("Soccer/Peru top tier", "PE"), ("Soccer/Colombia Primera A", "CO")):
        d = V.soccer(comp, cc)
        y = (d.margin.astype(float) - d.m.astype(float)).to_numpy()
        ok = np.isfinite(y) & np.array([a is not None and b is not None and c is not None for a, b, c in zip(d.site, d.ba, d.bh)])
        up = np.array([max(a.alt - b.alt, 0) / 1000 if a and b else np.nan for a, b in zip(d.site, d.ba)])
        dn = np.array([max(b.alt - a.alt, 0) / 1000 if a and b else np.nan for a, b in zip(d.site, d.ba)])
        X.append(np.c_[up[ok], dn[ok], np.tile(np.eye(4)[len(X)], (ok.sum(), 1))]); Y.append(y[ok])
    b, *_ = np.linalg.lstsq(np.vstack(X), np.concatenate(Y), rcond=None)
    print(f"soccer: home margin {b[0]:+.3f} goals per 1,000 m the away side climbs, {b[1]:+.3f} per 1,000 m it comes down ({len(np.vstack(X))} league games)")
    g, m, x = V.SOCCER["d"]
    d = g.assign(mm=np.exp(x.llh.to_numpy()) - np.exp(x.lla.to_numpy()))
    d = d[d.comp.isin(["Soccer/Copa Libertadores", "Soccer/Copa Sudamericana"]) & (d.neutral.fillna(0) == 0)].dropna(subset=["mm", "ft_h"]).copy()
    d["date"] = pd.to_datetime(d.date).dt.strftime("%Y-%m-%d")
    d = d[d.date <= V.LAST].sort_values("date")
    own = {}
    for r in csv.DictReader(open(T.PLACES, encoding="utf8")):
        if r["kind"] in ("team:BO", "team:EC", "team:PE", "team:CO", "team:MX"):
            own.setdefault(T.norm(r["key"]), set()).add(float(r["alt_m"]))
    amb = {"universidad catolica", "libertad", "america", "santa fe", "guadalajara", "leon", "barcelona sc"} - {"barcelona sc"}  # names shared with clubs elsewhere
    alt = lambda t: next(iter(own[T.norm(t)])) if T.norm(t) in own and len(own[T.norm(t)]) == 1 and T.norm(t) not in amb else None
    d["ah"], d["aa"] = d.home.map(alt), d.away.map(alt)
    d = d[d.ah.notna()]
    d["aa"] = d.aa.fillna(100.0)  # visitors not in the table come from the lowland leagues (Brazil, Argentina, Uruguay, Paraguay, Chile)
    r, yr = (d.ft_h - d.ft_a - d.mm).to_numpy(float), d.date.str[:4].astype(int).to_numpy()
    up, dn = np.clip(d.ah - d.aa, 0, None).to_numpy() / 1000, np.clip(d.aa - d.ah, 0, None).to_numpy() / 1000
    for lab, k in (("climbing 1,500 m or more", up >= 1.5), ("climbing less", up < 1.5)):
        print(f"   Copa games, away side {lab}: n={k.sum()} home margin above forecast {r[k].mean():+.2f} goals (s.e. {r[k].std() / k.sum() ** .5:.2f})")
    e = b[0] * up + b[1] * dn
    a0, a1 = past_mean(r, yr), e + past_mean(r - e, yr)
    print("   Copa margins, squared error change with the fixed effect: %+.4f (%+.4f, %+.4f) p=%.4f" % V.boot((r - a1) ** 2 - (r - a0) ** 2, d.date.to_numpy()), f"on {len(d)} games, {d.date.min()} to {d.date.max()}")


if __name__ == "__main__":
    {"rugby": rugby, "soccer": soccer}[sys.argv[1]]()
