"""Does predict_free.py serve what lab.py tested? Adds made-up fixtures dated the day after the saved state (no result) to the games table, runs the
whole batch pipeline on them and compares every mean and probability with predict_free. Writes results/parity.csv."""
import json
from dataclasses import replace

import numpy as np
import pandas as pd

import lab as LB
import improve as IM
import model as M
import predict as BASE
import predict_free as PF
from export_free import SPEEDS

g = pd.read_parquet(LB.PRIV / "tables/games.parquet")
NEXT = g.date.max() + pd.Timedelta(days=1)          # the day after the saved state
rng = np.random.default_rng(3)
last = g[g.date >= g.date.max() - pd.Timedelta(days=75)]
q = []
for c, d in last.groupby("comp"):
    ks = pd.unique(pd.concat([d.kh, d.ka]))
    if len(ks) >= 8:
        for _ in range(2):
            h, a = rng.choice(ks, 2, replace=False)
            nh, na = (pd.concat([d[d.kh == k].home, d[d.ka == k].away]).iloc[-1] for k in (h, a))
            q.append(dict(d.iloc[-1].to_dict(), date=NEXT, kh=h, ka=a, home=nh, away=na, neutral=0,
                          **{k: np.nan for k in ("ft_h", "ft_a", "ht_h", "ht_a", "c_h", "c_a", "s_h", "s_a", "st_h", "st_a")},
                          **({"bounded": False, "date_from": pd.NaT} if "bounded" in g else {})))
q = pd.DataFrame(q)
n0 = len(g)
g = pd.concat([g, q[g.columns]], ignore_index=True)
P = M.Params(**json.loads((LB.BASEP / "stage1_params.json").read_text()))
e, *_ = M.encode(g)
o, _ = M.run(e, P)
X = M.features(o, g).iloc[n0:]
base = PF.base_params()
F0 = pd.read_parquet(LB.PRIV / "improve_model/frame.parquet", columns=LB.COLS)
m1 = {"ft": o["lh"] + o["la"], "fh": o["lfh"], "corners": o["lch"] + o["lca"]}
Fq = pd.DataFrame(dict(date=q.date.to_numpy(), comp=q.comp.to_numpy(), kh=q.kh.to_numpy(), ka=q.ka.to_numpy()))
for f in LB.FAMS:
    Fq["y_" + f] = np.nan
    Fq["m1_" + f] = m1[f][n0:]
    Fq["m2_" + f] = [BASE.tree_predict(base["trees"][f], [r[k] for k in base["meta"]["feature_names"]]) for r in X.to_dict("records")]
    Fq["mbase_" + f] = np.nan
F = pd.concat([F0, Fq], ignore_index=True)
day = LB.day_of(F)
teams, comps = pd.Index(sorted(set(F.kh) | set(F.ka))), pd.Index(sorted(F.comp.unique()))
cc = comps.get_indexer(F.comp)
ents = (teams.get_indexer(F.kh), teams.get_indexer(F.ka), cc, len(teams), len(comps))
early, new = LB.stage_features(F, cc, day, (g.cup | g.intl_club).to_numpy(), None if "bounded" not in g else ~g.bounded.to_numpy(bool))
sp = {}
for t, (a, b) in SPEEDS.items():
    Q = replace(P, k_team=P.k_team * a, k_mu=P.k_mu * b, k_fh=P.k_fh * b, k_fht=P.k_fht * a, k_ct=P.k_ct * a, k_cm=P.k_cm * b)
    r, _ = M.run(e, Q)
    sp["sp" + t] = np.log(r["lch"] + r["lca"])
y, m = F.y_ft.to_numpy(float), F.mbase_ft.to_numpy(float)
ok = np.isfinite(y) & np.isfinite(m)
(disp,), _, _ = IM.online([cc], day, np.where(ok, (y - m) ** 2, np.nan), np.where(ok, m, np.nan), len(comps), 1460.0, 100.0, IM.GBAR["ft"])
ctx = [PF._context(dict(home=r.home, away=r.away, competition=r.comp, scheduled_start=f"{NEXT:%Y-%m-%d}T20:00:00Z"), None) for r in q.itertuples()]
meta = json.loads((LB.HERE / "params/free.json").read_text())
rows = []
for f in LB.FAMS:
    D_, _ = IM.layer_columns(F, f, LB.S[f], day, ents)
    D_["early"], D_["new"], D_["early_new"], D_["early_to"] = early, new, early * new, early * D_["to"]
    for k, v in sp.items():
        D_[k] = v
    fit = meta["fits"][f]
    mu = IM.glm_predict(np.array(fit["b"]), D_[fit["cols"]].iloc[n0:])
    al = np.maximum(np.c_[np.ones(len(q)), disp[n0:], np.abs(np.log(o["lh"] / o["la"]))[n0:]] @ np.array(fit["alpha"]), 0) if "alpha" in fit \
        else np.full(len(q), 0.0 if fit["r"] > 1e6 else 1 / fit["r"])
    cur = PF.D.curve(mu, al, fit["platt"], f)
    for i, c in enumerate(ctx):
        k = {"ft": 2, "fh": 0, "corners": 9}[f]
        rows.append(dict(family=f, comp=q.comp.iat[i], home=q.home.iat[i], away=q.away.iat[i], early=early[n0 + i], new=new[n0 + i],
                         batch_mean=mu[i], served_mean=c["fam"][f]["mu"], batch_p=cur[i, k], served_p=c["fam"][f]["curve"][k],
                         notes=c["basis"].split("days", 1)[1]))
R = pd.DataFrame(rows)
R["gap_p"] = (R.batch_p - R.served_p).abs()
R.to_csv(LB.RES / "parity.csv", index=False)
print(len(q), "fixtures", q.comp.nunique(), "competitions")
print(R.groupby("family").gap_p.describe(percentiles=[.5, .9, .99]).round(6).to_string())
print(R.sort_values("gap_p", ascending=False).head(12).round(4).to_string())
