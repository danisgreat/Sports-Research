"""Write the small committed files predict_free.py reads: params/free.json, params/offsets.csv.gz, params/comps.csv and
params/teams.csv.gz (state to the last day of the games table). Run after `lab.py final` and `lab.py joint`. No price is read or written."""
from __future__ import annotations

import csv
import gzip
import json
from dataclasses import replace

import numpy as np
import pandas as pd

import lab as LB
import model as M
import improve as IM
import predict_free as PF
from ml.boost import travel as T

OUT = LB.HERE / "params"
CUTOFF = "2026-12-21T13:00:00+00:00"              # 22 December 2026, 12:00 AM AEDT: nothing known later may be in the table
SPEEDS = {"f": (2.5, 3.0), "s": (0.4, 0.33)}      # the two extra learning speeds of lab.extra


def write(rows, name, gz=False):
    with (gzip.open if gz else open)(OUT / name, "wt", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def altitude_mean(g):
    """Average altitude shift of each competition's home games since 2016: already inside its learned home edge."""
    alt = lambda k, n: getattr(T.find("Soccer", "team:" + PF.HIGH[k.split("|")[0]], n), "alt", None) if k.split("|")[0] in PF.HIGH else 100.0
    out = {}
    for c in ("Soccer/Bolivia Division Profesional", "Soccer/Ecuador top tier", "Soccer/Peru top tier", "Soccer/Colombia Primera A", *sorted(PF.COPAS)):
        d = g[(g.comp == c) & (g.date >= "2016-01-01") & (g.neutral == 0)]
        h, a = (np.array([alt(k, n) for k, n in zip(d[k_], d[n_])], float) for k_, n_ in (("kh", "home"), ("ka", "away")))
        ok = np.isfinite(h) & np.isfinite(a)
        z = (h - a)[ok] / 1000
        out[c] = round(float((PF.UP_PER_KM * np.clip(z, 0, None) + PF.DOWN_PER_KM * np.clip(-z, 0, None)).mean()), 4)
    return out


def main(joint=None):
    """joint: (theta, phi) fitted by refit.py; None = the row 2027 of results/joint_params.csv."""
    OUT.mkdir(exist_ok=True)
    L = LB.Lab()
    F, day = L.F, L.day
    choice = json.loads((LB.RES / "choice.json").read_text())
    fits = {f: json.loads((LB.OUT / f"fits_{f}.json").read_text())["2027"] for f in LB.FAMS}
    if joint is None:
        jp = pd.read_csv(LB.RES / "joint_params.csv").set_index("year").loc[2027]
        joint = jp.theta_halves, jp.phi_goals_corners
    keep = json.loads((LB.RES / "joint_keep.json").read_text())
    state_day = int(day.max())
    # --- layer offsets (same values as ../improve_model/params/online_state.csv.gz) + the dispersion state for goals
    active = set(F.kh[F.date >= "2016-01-01"]) | set(F.ka[F.date >= "2016-01-01"])
    off = []
    for f in LB.FAMS:
        for kind, names in (("comp", L.comps), ("team", L.teams)):
            st = L.st[f][kind]
            for i in np.flatnonzero(st["sn"] > 0):
                if kind == "team" and names[i] not in active:
                    continue
                off.append(dict(family=f, kind=kind, key=names[i], sy=round(float(st["sy"][i]), 4),
                                sm=round(float(st["sm"][i]), 4), sn=round(float(st["sn"][i]), 4), last=int(st["last"][i])))
    cc = L.ents[2]
    y, m = F["y_ft"].to_numpy(float), F["mbase_ft"].to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(m)
    _, _, st = IM.online([cc], day, np.where(ok, (y - m) ** 2, np.nan), np.where(ok, m, np.nan), len(L.comps), 1460.0,
                         100.0, IM.GBAR["ft"])
    for i in np.flatnonzero(st["sn"] > 0):
        off.append(dict(family="ft", kind="disp", key=L.comps[i], sy=round(float(st["sy"][i]), 4),
                        sm=round(float(st["sm"][i]), 4), sn=round(float(st["sn"][i]), 4), last=int(st["last"][i])))
    write(off, "offsets.csv.gz", gz=True)
    # --- stage-1 corner ratings at the two extra speeds
    g = pd.read_parquet(LB.PRIV / "tables/games.parquet")
    P = M.Params(**json.loads((LB.BASEP / "stage1_params.json").read_text()))
    e, teams, comps, _ = M.encode(g)
    sp = {}
    for tag, (a, b) in SPEEDS.items():
        Q = replace(P, k_team=P.k_team * a, k_mu=P.k_mu * b, k_fh=P.k_fh * b, k_fht=P.k_fht * a, k_ct=P.k_ct * a, k_cm=P.k_cm * b)
        sp[tag] = M.run(e, Q, record=False)[1]
    # --- competitions: season breaks, first and last day, typical rest
    rest = pd.read_parquet(LB.PRIV / "improve_model/frame.parquet", columns=["x_resth", "x_resta", "ngh", "nga"])
    recent = (F.date >= F.date.max() - pd.Timedelta(days=3 * 365)).to_numpy() & (F.ngh >= 3).to_numpy() & (F.nga >= 3).to_numpy()
    rr = pd.DataFrame(dict(c=np.r_[cc[recent], cc[recent]], r=np.r_[rest.x_resth[recent], rest.x_resta[recent]]))
    med, num = rr.groupby("c").r.median(), rr.groupby("c").size()
    glob = float(rr.r.median())
    cup = (g.cup | g.intl_club).groupby(cc).max()
    # competitions whose stored ties were selected by their own result (goals_blank): with 90% or more of them, no usable goal history
    blank = (g.goals_blank if "goals_blank" in g else pd.Series(False, g.index)).groupby(cc).mean() >= .9
    held = {f: pd.Series(np.isfinite(F["y_" + f].to_numpy(float))).groupby(cc).sum() for f in ("fh", "corners")}
    und = g.bounded.to_numpy(bool) if "bounded" in g else np.zeros(len(g), bool)
    rows = []
    for i, c in enumerate(L.comps):
        by = day[(cc == i) & und]                                  # last possible days of games without a known day
        d = np.unique(day[(cc == i) & ~und]) if ((cc == i) & ~und).any() else np.unique(by)
        starts = d[np.r_[True, np.diff(d) >= 45]]
        rows.append(dict(comp=c, first=int(d[0]), last=int(d[-1]), last_by=int(by.max()) if len(by) and by.max() > d[-1] else "", cup=int(cup[i]), nogoals=int(blank[i]),
                         n_fh=int(held["fh"][i]), n_corners=int(held["corners"][i]),
                         starts=";".join(str(int(s)) for s in starts if s > state_day - 800),
                         rest=float(med[i]) if num.get(i, 0) >= 40 else glob,
                         cm_f=round(sp["f"]["cm"][i], 5), ch_f=round(sp["f"]["chome"][i], 5),
                         cm_s=round(sp["s"]["cm"][i], 5), ch_s=round(sp["s"]["chome"][i], 5)))
    rows.append(dict(comp="__global__", first=0, last=0, last_by="", cup=1, nogoals=0, n_fh=0, n_corners=0, starts="", rest=glob, **{
        k: round(float(np.average([r[k] for r in rows], weights=np.maximum(1, sp["f"]["ccn"]))), 5)
        for k in ("cm_f", "ch_f", "cm_s", "ch_s")}))
    write(rows, "comps.csv")
    # --- teams: league games in the 400 days to the state date, corner ratings at the extra speeds
    u = (day > state_day - 400)
    cnt = pd.concat([pd.DataFrame(dict(k=F.kh[u], c=F.comp[u])), pd.DataFrame(dict(k=F.ka[u], c=F.comp[u]))])
    cnt = cnt.groupby(["k", "c"]).size()
    leagues = {r["comp"] for r in rows if not r["cup"]}
    # the league each side played in last (400 days): the division gap of a domestic cup tie, as in the test of results/cup_ties.csv
    w = u & ~(g.cup | g.intl_club).to_numpy(bool) & g.country.ne("nat").to_numpy() & ~g.comp.str.contains("friendly", case=False).to_numpy()
    lastl = {}
    for h_, a_, c in zip(F.kh[w], F.ka[w], F.comp[w]):
        lastl[h_] = lastl[a_] = c
    by = {}
    for (k, c), n in cnt.items():
        if c in leagues:
            by.setdefault(k, []).append(f"{c}={min(int(n), 5)}")
    tr = []
    for i, k in enumerate(teams):
        v = [sp[t][q][i] for t in "fs" for q in ("catt", "cdef")]
        if k in active and (k in by or any(v)):
            tr.append(dict(key=k, games=";".join(by.get(k, [])), league=lastl.get(k, ""), catt_f=round(v[0], 5), cdef_f=round(v[1], 5),
                           catt_s=round(v[2], 5), cdef_s=round(v[3], 5)))
    write(tr, "teams.csv.gz", gz=True)
    if F.date.max() > pd.Timestamp("2026-12-21"):
        raise SystemExit("the games table goes past the training cutoff, 22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z)")
    meta = dict(state_date=str(F.date.max().date()), state_day=state_day, cutoff_utc=CUTOFF, cutoff_aedt="2026-12-22 12:00 AM AEDT", settings=LB.S, gbar=IM.GBAR,
                served={f: choice[f]["served"] for f in LB.FAMS}, fits=fits,
                theta=float(joint[0]) if keep["halves"] else 0.0,
                phi=float(joint[1]) if keep["corners"] else 0.0,
                altitude_mean=altitude_mean(g), cup_ties=json.loads((LB.RES / "cup_ties.json").read_text()),
                refused=json.loads((LB.RES / "refused.json").read_text()),
                note="fits use games from 2021 whose result was known by 22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z); no bookmaker price, line or opener is an input")
    (OUT / "free.json").write_text(json.dumps(meta, indent=1))
    print({p.name: p.stat().st_size for p in OUT.iterdir()})


if __name__ == "__main__":
    main()
