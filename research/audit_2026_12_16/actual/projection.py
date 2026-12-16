"""Price-blind score projection. Input is identity, date and lines only."""

import csv
import json
from datetime import date
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from ml.sport_models import engine
from ml.sport_models.refresh.fit import fit

from ..gaps.prepare import CUT, OUT

HERE = Path(__file__).resolve().parent
A = HERE.parent
ROOT = A.parents[1]
CHAT = ROOT / "research/one_chat"
INTAKE = CHAT / "intake/2026-12-06-1"


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


@lru_cache(None)
def load(lane):
    d = pd.read_parquet(OUT / f"{lane}_observations.parquet")
    with np.load(OUT / f"{lane}_design.npz") as arrays:
        x = arrays["x"]
    spec = json.loads((OUT / f"{lane}_model.json").read_bytes())
    assert (
        len(x) == len(d)
        and d.known.max() <= CUT.toordinal()
        and (d.known > d.day).all()
    )
    m = d.ready & d.known.le(date(2026, 1, 1).toordinal())
    s = "soccer" if lane == "soccer_ft" else "rugby_union" if lane == "sevens" else lane
    january = fit(
        s,
        x[m],
        d.loc[m, ["u", "v"]].to_numpy(float),
        d.known.to_numpy()[m],
        date(2026, 1, 1).toordinal(),
    )
    return d, x, spec, january, s


@lru_cache(None)
def pool(lane, comp):
    d, _x, _spec, _jan, _s = load(lane)
    part = d[d.group.eq(comp)].copy()
    return part


def estimate(lane, comp, a, b, day, neutral=False):
    _d, x, spec, jan, s = load(lane)
    part = pool(lane, comp)
    if part.empty:
        return None
    use_final = day > CUT.toordinal()
    eligible = part[part.known.le(day)]
    if eligible.empty:
        return None
    assert eligible.day.max() < day
    hit = part[(part.day == day) & part.a.eq(a) & part.b.eq(b)]
    if len(hit) == 1 and hit.ready.iloc[0]:
        return engine.predict(jan, x[hit.index[0]]), "JAN_REPLAY"
    if s == "tennis":
        return None
    if use_final:
        state = spec["state"]
    else:
        _, _, state = engine.design(s, eligible, spec["fields"])
    group, ka, kb = engine.keys(s, comp, a, b)
    teams = state["teams"].get(group, {})
    if ka not in teams or kb not in teams:
        return None
    lg = state["groups"][comp]
    if not engine.ready(lg, teams[ka], teams[kb]):
        return None
    vec = np.asarray(engine.row(s, lg, teams[ka], teams[kb], day, comp, neutral), float)
    return engine.predict(
        spec["model"] if use_final else jan, vec
    ), "DEC15" if use_final else "JAN_REBUILT"


def paths(lane, comp, a, b, day, neutral=False, *, pool=pool, estimate=estimate,
          load=load, reweight=None, symmetric_tennis=False):
    part = pool(lane, comp)
    part = part[part.known.le(day)]
    if len(part) < 10:
        if lane not in ("basketball", "ice_hockey"):
            return None
        allrows = load(lane)[0]
        groups = (
            [
                "Basketball/NBA",
                "Basketball/NBL",
                "Basketball/KBL",
                "Basketball/Germany Bundesliga",
                "Basketball/Liga ACB",
                "Basketball/B.LEAGUE PREMIER",
            ]
            if lane == "basketball"
            else [
                "Ice Hockey/NHL",
                "Ice Hockey/SHL",
                "Ice Hockey/Liiga",
                "Ice Hockey/DEL",
                "Ice Hockey/KHL",
            ]
        )
        donor = allrows[(allrows.known <= day) & allrows.group.isin(groups)].copy()
        donor["w"] = np.exp2((donor.known - day) / 365.25)
        weights = (donor.w / donor.groupby("group").w.transform("sum")).to_numpy()
        return (
            "SPORT_PRIOR",
            {"MARGIN": donor.u.to_numpy(), "TOTAL": donor.v.to_numpy()},
            weights / weights.sum(),
        )
    to_tilt = tilt if reweight is None else reweight
    pred = estimate(lane, comp, a, b, day, neutral)
    u = part.u.to_numpy(float)
    v = part.v.to_numpy(float)
    age = day - part.known.to_numpy(float)
    w = np.exp2(-age / 365.25)
    method = "LEAGUE_PRIOR"
    if lane == "tennis" and symmetric_tennis:
        u = np.r_[u, -u]
        v = np.tile(v, 2)
        w = np.tile(w, 2)
    if pred is not None:
        mean, method = pred
        w = to_tilt(w, np.column_stack((u, v)), mean)
    values = {"TOTAL": v, "MARGIN": u}
    if lane == "tennis" and symmetric_tennis:
        y = part.y.to_numpy(float)
        values["MATCH"] = np.r_[y, 1-y]
    if lane == "soccer":
        values = {"TOTAL": v, "HALF": u, "MARGIN": (part.pf - part.pa).to_numpy(float)}
        if comp == "Soccer/J1 League":
            c = pool("corners", comp).set_index("game_id")
            values["CORNERS"] = c.u.reindex(part.game_id).to_numpy(float)
            valid = np.isfinite(values["CORNERS"])
            values = {k: t[valid] for k, t in values.items()}
            w = w[valid]
            extra = estimate("corners", comp, a, b, day, neutral)
            if extra is not None:
                if reweight is None or pred is None:
                    w = to_tilt(w, values["CORNERS"][:, None], extra[0][:1])
                else:
                    w = to_tilt(
                        np.exp2(-age[valid] / 365.25),
                        np.column_stack([values["HALF"], values["TOTAL"], values["CORNERS"]]),
                        np.r_[mean, extra[0][0]],
                    )
    if lane == "cricket":
        values = {"TOTAL": v, "SIX": u}
    return method, values, w / w.sum()


def tilt(weights, y, mean):
    # Keep the empirical dependence, push mass and integer support.
    weights = weights / weights.sum()
    z = (y - mean) / np.maximum(1e-6, y.std(axis=0))
    beta = np.zeros(z.shape[1])
    for _ in range(12):
        p = weights * np.exp(np.clip(z @ beta, -12, 12))
        p /= p.sum()
        err = p @ z
        if abs(err).max() < 1e-7:
            break
        h = (z.T * p) @ z - np.outer(err, err) + np.eye(len(err)) * 1e-5
        beta = np.clip(beta - np.linalg.solve(h, err), -2, 2)
    return p


def select(key, source, lane, group, a, b, iso, lines, neutral=False, *, paths=paths, all_pairs=False):
    day = date.fromisoformat(iso).toordinal()
    assert date(2026, 1, 1).toordinal() < day and (all_pairs or day <= CUT.toordinal() + 1)
    res = paths(lane, group, a, b, day, neutral)
    if res is None:
        return [], []
    method, values, w = res
    sides = []
    wins = []
    header = {
        "card": key,
        "cohort": source,
        "lane": lane,
        "group": group,
        "a": a,
        "b": b,
        "date": iso,
        "method": method,
    }
    for label, metric, side, line, txt in lines:
        if metric not in values:
            continue
        value = values[metric]
        signed = (
            (value if side == "HOME" else -value) + line
            if metric == "MARGIN"
            else (value - line) * (1 if side == "OVER" else -1)
        )
        assert side in ({"HOME", "AWAY"} if metric == "MARGIN" else {"OVER", "UNDER"})
        wins.append(signed > 0)
        sides.append(
            dict(
                **header,
                label=label,
                metric=metric,
                side=side,
                line=line,
                contract=txt,
                p=w[signed > 0].sum(),
                push=w[signed == 0].sum(),
            )
        )
    choices = []
    for i, j in combinations(range(len(sides)), 2):
        l, r = sides[i], sides[j]
        if l["label"] == r["label"] or l["metric"] == r["metric"]:
            continue
        prob = w[wins[i] & wins[j]].sum()
        choices.append(
            dict(
                **header,
                label1=l["label"],
                side1=l["side"],
                pick1=l["contract"],
                p1=l["p"],
                label2=r["label"],
                side2=r["side"],
                pick2=r["contract"],
                p2=r["p"],
                both_p=prob,
            )
        )
    if all_pairs:
        return sides, choices
    if not choices:
        return sides, []
    return sides, [
        dict(**max(choices, key=fn), rule=rule)
        for rule, fn in [
            ("TOP_TWO", lambda z: z["p1"] + z["p2"]),
            ("MAX_JOINT", lambda z: z["both_p"]),
        ]
    ]
