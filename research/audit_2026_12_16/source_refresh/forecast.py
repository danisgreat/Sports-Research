"""Forecast with the backfilled score release and intact historical score paths."""

import json
from datetime import date
from functools import lru_cache

import numpy as np
import pandas as pd

from ml.sport_models import engine

from ..actual import projection
from ..improve import replay, revised
from ..improve.players.features import query
from ..improve.train import GROUPS, OUT, sport
from .capture import PRIVATE
from .normalize import BEL, CHN, DEN, FRA, KBO, WNBA
from .retrain import CUT, PUBLIC, STORE


@lru_cache(None)
def table(lane):
    return pd.read_parquet(STORE / f"{lane}.parquet")


@lru_cache(64)
def pool(lane, group):
    return table(lane)[table(lane).group.eq(group)]


@lru_cache(None)
def context(lane):
    spec = json.loads((OUT / f"{lane}_model.json").read_bytes())
    state = json.loads((STORE / f"{lane}_state.json").read_bytes())
    return spec["fields"], state


@lru_cache(12)
def initial_state(lane, group, day):
    d = pool(lane, group)
    return engine.design(sport(lane), d[d.known.le(day)], context(lane)[0])[2]


@lru_cache(None)
def vectors(lane):
    return np.load(STORE / f"{lane}.npy", mmap_mode="r")


def estimate(lane, group, a, b, day, neutral):
    dt = CUT if day >= CUT.toordinal() else date.fromordinal(day).replace(day=1)
    model = replay.coefficients(PUBLIC / f"{lane}_{dt}.json")
    d = pool(lane, group)
    if d.empty:
        return None
    hit = d[d.day.eq(day) & d.a.eq(a) & d.b.eq(b) & d.ready]
    if len(hit) == 1:
        vec = vectors(lane)[hit.index[0]]
        return engine.predict(model, vec), "SOURCE_ROLLING"
    state = (
        context(lane)[1] if day >= CUT.toordinal() else initial_state(lane, group, day)
    )
    p, ka, kb = engine.keys(sport(lane), group, a, b)
    teams = state["teams"].get(p, {})
    lg = state["groups"].get(group)
    if (
        lg is None
        or ka not in teams
        or kb not in teams
        or not engine.ready(lg, teams[ka], teams[kb])
    ):
        return None
    vec = np.asarray(
        engine.row(sport(lane), lg, teams[ka], teams[kb], day, group, neutral)
    )
    if lane in GROUPS:
        vec = np.r_[vec, query(lane, group, a, b, day)]
    return engine.predict(model, vec), "SOURCE_REBUILT"


@lru_cache(None)
def observed(name):
    d = pd.read_parquet(PRIVATE / f"{name}.parquet")
    col = "available" if name == "test" else "date"
    d["known"] = pd.to_datetime(d[col]).map(date.toordinal) + 1
    return d


def period_paths(lane, group, a, b, day, neutral):
    is_wnba = group == WNBA
    history = observed("wnba" if is_wnba else "kbo")
    d = history[history.known.le(day)].copy()
    if len(d) < 50:
        return None
    u, v = (d.pf - d.pa).to_numpy(float), (d.pf + d.pa).to_numpy(float)
    w = np.exp2((d.known.to_numpy() - day) / 365.25)
    prediction = estimate(lane, group, a, b, day, neutral)
    method = "LEAGUE_PRIOR"
    if prediction is None:
        w = w / w.sum()
    else:
        mean, method = prediction
        w = revised.reweight(w, np.column_stack((u, v)), mean)
    values = {
        "TOTAL": v,
        "MARGIN": u,
        "HOME_TOTAL": d.pf.to_numpy(),
        "AWAY_TOTAL": d.pa.to_numpy(),
    }
    if is_wnba:
        values["Q1"] = (d.q1_home + d.q1_away).to_numpy()
        values["HALF"] = (d.ht_home + d.ht_away).to_numpy()
    # KBO first-five rows may be missing. Keep them outside full-game pair probabilities.
    return method, values, w


def test_paths(a, b, day):
    d = observed("test")
    d = d[d.known.le(day)]
    if d.empty:
        return None
    w = np.exp2((d.known.to_numpy() - day) / 730.5)
    # Recency and matchup are pregame inputs. Retain other teams for stable tail estimates.
    scale = 1 + 2 * d.a.eq(a).to_numpy() + d.b.eq(b).to_numpy()
    w *= scale
    return (
        "FORMAT_PRIOR",
        {"FIVE": d.five.to_numpy(), "TOTAL": d.total.to_numpy()},
        w / w.sum(),
    )


def football(lane, group, a, b, day, neutral):
    # Prefer the endpoint for which this competition has scores.
    if group in (CHN, DEN, FRA):
        lane = "soccer_ft"
    d = pool(lane, group)
    d = d[d.known.le(day)]
    if len(d) < 10:
        return replay.paths(lane, group, a, b, day, neutral)
    u, v = d.u.to_numpy(float), d.v.to_numpy(float)
    w = np.exp2((d.known.to_numpy() - day) / 365.25)
    mu = estimate(lane, group, a, b, day, neutral)
    method = "LEAGUE_PRIOR"
    margin = (d.pf - d.pa).to_numpy(float)
    values = {
        "TOTAL": v,
        "MARGIN": margin,
        "HOME_TOTAL": d.pf.to_numpy(),
        "AWAY_TOTAL": d.pa.to_numpy(),
        "BTTS": (d.pf.gt(0) & d.pa.gt(0)).to_numpy(float),
        "NO_DRAW": (margin != 0).astype(float),
    }
    axes = np.column_stack((u, v))
    if group == BEL and lane == "soccer":
        c = pool("corners", group).set_index("game_id")
        if c.index.is_unique:
            corners = c.u.reindex(d.game_id).to_numpy(float)
            valid = np.isfinite(corners)
            if valid.sum() >= 50:
                values = {k: z[valid] for k, z in values.items()}
                values["CORNERS"] = corners[valid]
                axes, w = axes[valid], w[valid]
                u = u[valid]
                extra = estimate("corners", group, a, b, day, neutral)
                if extra is not None and mu is not None:
                    mu = (np.r_[mu[0], extra[0][0]], mu[1])
                    axes = np.column_stack((axes, corners[valid]))
    if mu is None:
        w = w / w.sum()
    else:
        mean, method = mu
        w = revised.reweight(w, axes, mean)
    if lane == "soccer":
        values["HALF"] = u
    else:
        # Learn the half-time distribution conditional on full-time totals from earlier matches.
        early = pool("soccer", group)
        if early.empty:
            early = table("soccer")
        early = early[early.known.le(day)]
        counts = pd.crosstab(early.v.astype(int), early.u.astype(int))
        totals = v.astype(int)
        p = counts.reindex(totals).fillna(0).to_numpy(copy=True)
        for row in np.flatnonzero(p.sum(axis=1) == 0):
            support = counts.columns.to_numpy() <= totals[row]
            p[row, support] = counts.sum(axis=0).to_numpy()[support]
        p = p / p.sum(axis=1, keepdims=True)
        ix, j = np.nonzero(p)
        w = w[ix] * p[ix, j]
        values = {k: z[ix] for k, z in values.items()}
        values["HALF"] = counts.columns.to_numpy()[j]
    return method, values, w


def paths(lane, group, a, b, day, neutral):
    if group in (KBO, WNBA):
        return period_paths(lane, group, a, b, day, neutral)
    if group in (BEL, CHN, DEN, FRA) and lane.startswith("soccer"):
        return football(lane, group, a, b, day, neutral)
    if lane == "cricket" and group == "Cricket/Men's Test":
        return test_paths(a, b, day)
    if lane == "tennis" and group.startswith("Tennis/ITF"):
        return replay.paths(lane, group, a, b, day, neutral, reweight=revised.reweight)
    return replay.paths(lane, group, a, b, day, neutral)


def forecast(card, cohort, lane, group, a, b, iso, lines):
    if group == WNBA:
        a, b = ("PHX" if t == "PHO" else t for t in (a, b))
    return projection.select(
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


def choose(pairs):
    """Select one pair using the joint calibration frozen before November."""
    from ..improve import joint
    from .capture import HERE

    if not pairs:
        raise ValueError("No separate eligible axes")
    spec = json.loads((HERE / "joint.json").read_bytes())["2026-12"]
    probability = np.asarray(joint.apply(pd.DataFrame(pairs), spec["coef"]))
    ix = int(probability.argmax())
    pick = pairs[ix]
    return dict(
        pick,
        both_p=float(
            joint.shrink(probability[ix], pick["p1"], pick["p2"], spec["shift"])
        ),
    )
