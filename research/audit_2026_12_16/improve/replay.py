"""Rolling pregame projections. Only identity and contracts reach forecast()."""

import json
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np

from ml.sport_models import engine

from ..actual import projection as base
from .players.features import query
from .train import CUT, GROUPS, STORE


@lru_cache(None)
def design(lane):
    _, x, *_ = base.load(lane)
    return np.column_stack((x, np.load(STORE / f"{lane}.npy"))) if lane in GROUPS else x


@lru_cache(32)
def rebuild(lane, comp, day):
    part = base.pool(lane, comp)
    _, _, spec, _, s = base.load(lane)
    eligible = part[part.known.le(day)]
    return engine.design(s, eligible, spec["fields"])[2]


@lru_cache(200)
def coefficients(path):
    return json.loads(path.read_bytes())


def estimate(lane, comp, a, b, day, neutral=False, *, competition_adjustment=None):
    part = base.pool(lane, comp)
    _, _, spec, _, s = base.load(lane)
    dt = (
        min(CUT, date.fromordinal(day).replace(day=1)) if day < CUT.toordinal() else CUT
    )
    path = STORE / f"{lane}_{dt}.json"
    if not path.exists():
        path = Path(__file__).parent / "coefficients" / path.name
    if not path.exists():
        return
    model = coefficients(path)

    def predict(vector):
        mu = engine.predict(model, vector)
        return (
            mu
            if competition_adjustment is None
            else competition_adjustment(lane, comp, dt, mu)
        )

    hit = part[part.day.eq(day) & part.a.eq(a) & part.b.eq(b)]
    if len(hit) == 1 and hit.ready.iloc[0]:
        return predict(design(lane)[hit.index[0]]), "ROLLING"
    if s == "tennis" and competition_adjustment is not None:
        swapped = part[part.day.eq(day) & part.a.eq(b) & part.b.eq(a)]
        if len(swapped) == 1 and swapped.ready.iloc[0]:
            return predict(engine.reverse(design(lane)[swapped.index[0]])), "ROLLING"
    if part.empty or (
        s == "tennis" and (competition_adjustment is None or day < CUT.toordinal())
    ):
        return
    state = spec["state"] if day >= CUT.toordinal() else rebuild(lane, comp, day)
    group, ka, kb = engine.keys(s, comp, a, b)
    teams = state["teams"].get(group, {})
    if ka not in teams or kb not in teams:
        return
    lg = state["groups"][comp]
    if not engine.ready(lg, teams[ka], teams[kb]):
        return
    vec = np.asarray(engine.row(s, lg, teams[ka], teams[kb], day, comp, neutral), float)
    if lane in GROUPS:
        vec = np.r_[vec, query(lane, comp, a, b, day)]
    return predict(vec), "REBUILT"


def paths(lane, comp, a, b, day, neutral, *, estimate=estimate, reweight=None):
    if lane == "cricket":
        if "Hundred" in comp or "ODI" in comp or "One Day" in comp:
            from .formats import paths as special

            if "One Day" in comp or "Tri-Series" in comp:
                target = (
                    "Cricket/Women's ODI" if "Women" in comp else "Cricket/Men's ODI"
                )
                res = special(target, day)
                return ("SPORT_PRIOR", *res[1:]) if res else None
            return special(comp, day)
        if comp in ("Cricket/European T20 Premier League", "Cricket/WCPL"):
            donor = "Cricket/WBBL" if comp == "Cricket/WCPL" else "Cricket/CPL"
            res = base.paths(
                lane, donor, a, b, day, neutral, estimate=lambda *args: None
            )
            return ("SPORT_PRIOR", *res[1:]) if res else None
    if lane == "tennis" and comp.startswith(
        ("Tennis/ITF", "Tennis/UTR", "Tennis/ATP Shanghai Masters")
    ):
        donor = (
            "Tennis/ATP Tour|3|Hard"
            if "Shanghai" in comp
            else "Tennis/ATP Challenger Tour|3|"
            + ("Clay" if comp.endswith("Clay") else "Hard")
        )
        res = base.paths(
            lane,
            donor,
            a,
            b,
            day,
            neutral,
            estimate=lambda *args: None,
            symmetric_tennis=reweight is not None,
        )
        if res is None:
            return
        prior = base.pool(lane, donor)
        if "MATCH" not in res[1]:
            res[1]["MATCH"] = prior.loc[prior.known <= day, "y"].to_numpy(float)
        return "SPORT_PRIOR", *res[1:]
    if (
        lane == "basketball"
        and len(base.pool(lane, comp)) < 10
        and ("Women" in comp or "WNBL" in comp or "NBA Preseason" in comp)
    ):
        donor = "Basketball/NBA" if "NBA Preseason" in comp else "Basketball/WNBA"
        res = base.paths(lane, donor, a, b, day, neutral, estimate=lambda *args: None)
        return ("SPORT_PRIOR", *res[1:]) if res else None
    res = base.paths(
        lane,
        comp,
        a,
        b,
        day,
        neutral,
        estimate=estimate,
        reweight=reweight,
        symmetric_tennis=reweight is not None,
    )
    if res is None:
        if lane not in {
            "baseball",
            "soccer",
            "soccer_ft",
            "afl",
            "american_football",
            "rugby_league",
            "rugby_union",
            "sevens",
        }:
            return
        d = base.load(lane)[0]
        d = d[d.known <= day]
        if d.empty:
            return
        w = np.exp2((d.known.to_numpy() - day) / 365.25)
        values = {"TOTAL": d.v.to_numpy(), "MARGIN": d.u.to_numpy()}
        if lane == "soccer":
            values.update(HALF=d.u.to_numpy(), MARGIN=(d.pf - d.pa).to_numpy())
        res = "SPORT_PRIOR", values, w / w.sum()
    method, v, w = res
    if lane not in ("cricket", "tennis", "corners"):
        v["HOME_TOTAL"] = (v["TOTAL"] + v["MARGIN"]) / 2
        v["AWAY_TOTAL"] = (v["TOTAL"] - v["MARGIN"]) / 2
    if lane == "tennis" and "MATCH" not in v:
        prior = base.pool(lane, comp)
        v["MATCH"] = prior.loc[prior.known <= day, "y"].to_numpy(float)
    if lane.startswith("soccer"):
        v["NO_DRAW"] = (v["MARGIN"] != 0).astype(float)
        v["BTTS"] = ((v["HOME_TOTAL"] > 0) & (v["AWAY_TOTAL"] > 0)).astype(float)
    if lane == "soccer_ft":
        # Conditional half score given full-time goals, learned from earlier soccer.
        src = base.load("soccer")[0]
        src = src[src.known <= day]
        probs = np.bincount(
            src.v.astype(int) * 40 + src.u.astype(int), minlength=1600
        ).reshape(40, 40)
        totals = v["TOTAL"].astype(int)
        ix, h = np.nonzero(probs[totals])
        w = w[ix] * probs[totals[ix], h] / probs.sum(axis=1)[totals[ix]]
        w /= w.sum()
        v = {k: x[ix] for k, x in v.items()}
        v["HALF"] = h
    return method, v, w


def forecast(card, cohort, lane, group, a, b, iso, lines, *, paths=paths):
    if lane == "corners":
        raise ValueError("Use J1 soccer for corners")
    return base.select(
        card,
        cohort,
        lane,
        group,
        a,
        b,
        iso,
        lines,
        lane == "tennis",
        paths=paths,
        all_pairs=True,
    )
