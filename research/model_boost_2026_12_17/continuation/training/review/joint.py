"""Estimate the full two-leg distribution with chronological, game-balanced fits."""

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit, logsumexp, softmax
from threadpoolctl import threadpool_limits

from ..rank import EMBARGO, FREEZE, MONTHS, START
from .extract import CUT, PRIVATE, ROOT

# 00, 01, 10, 11. Nonwins include pushes. Voids do not train.
A = np.array([-1.0, -1.0, 1.0, 1.0])
B = np.array([-1.0, 1.0, -1.0, 1.0])
PENALTY = 12.0
PROFILES = ("score_only", "joint", "direction")
PRIMARY = "joint"


def cells(q):
    both = q.p_both.to_numpy(float)
    raw = np.column_stack((1 - q.p_either, q.p2 - both, q.p1 - both, both))
    if (
        not np.isfinite(raw).all()
        or raw.min(initial=0) < -1e-10
        or not np.allclose(raw.sum(1), 1, rtol=0, atol=1e-10)
    ):
        raise ValueError("Incoherent score distribution")
    # Continuity correction for empty empirical cells.
    return 0.99 * raw + 0.0025


def design(q, profile):
    # Split each log mass into the two leg effects and their interaction.
    # Reversing the leg order only permutes cells, never changes the objective.
    lp = np.log(cells(q))
    leg = (lp @ A)[:, None] * A / 4 + (lp @ B)[:, None] * B / 4
    dependence = (lp @ (A * B))[:, None] * (A * B) / 4
    prior = (~q.basis.isin(["TEAM_REPLAY", "TEAM_REFIT"])).to_numpy(float)[:, None]
    weak = np.minimum(q.p1, q.p2).to_numpy()[:, None]
    if profile == "score_only":
        return lp, np.zeros((len(q), 4, 0))
    if profile not in PROFILES:
        raise ValueError("Unknown profile")
    # The prior tempers the empirical evidence. Fits may reverse this shrinkage.
    x = [leg, dependence, prior * leg, prior * dependence, (0.5 - weak) * dependence]
    if profile == "direction":
        for axis in ("MARGIN", "TOTAL", "INNINGS", "HALF", "SIX", "BALL_25", "FIVE"):

            def sign(k, axis=axis):
                return (
                    q["axis" + k].eq(axis).to_numpy()[:, None]
                    * np.where(q["side" + k].isin(["OVER", "HOME"]), 0.5, -0.5)[:, None]
                )

            x.append(sign("1") * A + sign("2") * B)
    return 0.8 * leg + 0.65 * dependence, np.stack(x, axis=2)


def past(q, cut):
    if cut > str(CUT):
        raise ValueError("Beyond training cutoff")
    limit = str(date.fromisoformat(cut) - timedelta(days=EMBARGO))
    return q[q.settled & q.date.le(limit)].copy()


def coefficients(q, profile):
    base, x = design(q, profile)
    if q.empty or not x.shape[-1]:
        return [0.0] * x.shape[-1]
    y = 2 * q.first_grade.eq("WIN").to_numpy(int) + q.second_grade.eq("WIN").to_numpy(
        int
    )
    w = 1 / q.groupby("game_key").game_key.transform("size").to_numpy(float)

    def objective(b):
        logits = base + x @ b
        loss = w @ (logsumexp(logits, axis=1) - logits[np.arange(len(q)), y])
        residual = softmax(logits, axis=1)
        residual[np.arange(len(q)), y] -= 1
        grad = np.einsum("n,nc,nck->k", w, residual, x)
        return loss + 0.5 * PENALTY * (b @ b), grad + PENALTY * b

    result = minimize(
        objective,
        np.zeros(x.shape[-1]),
        jac=True,
        method="L-BFGS-B",
        options={"ftol": 1e-13},
    )
    if not result.success or not np.isfinite(result.x).all():
        raise ArithmeticError(str(result.message))
    return result.x.tolist()


def calibrate(q, conditional=False):
    # Partial pooling on log odds, trained on older out-of-period choices only.
    if conditional:
        q = q[q.either.eq(1)]
    if q.empty:
        return {"global": 0.0, "sports": {}}
    sports = sorted(q.sport.unique())
    x = np.column_stack(
        [np.ones(len(q))] + [q.sport.eq(s).to_numpy(float) for s in sports]
    )
    p = q.model_conditional if conditional else q.model_either
    y = (q.both if conditional else q.either).to_numpy(float)
    base = logit(p.to_numpy(float))
    ridge = np.array([6.0] + [10.0] * len(sports))
    beta = np.zeros(len(ridge))
    for _ in range(24):
        f = expit(base + x @ beta)
        step = np.linalg.solve(
            (x.T * (f * (1 - f))) @ x + np.diag(ridge), x.T @ (y - f) - ridge * beta
        )
        beta += step
        if np.linalg.norm(step) < 1e-10:
            break
    return {
        "global": float(beta[0]),
        "sports": dict(zip(sports, beta[1:].tolist(), strict=True)),
    }


def fit(frame, history, cut, profile):
    q = past(frame, cut)
    prev = past(history, cut) if len(history) else history
    return {
        "profile": profile,
        "as_of": cut,
        "through": str(date.fromisoformat(cut) - timedelta(days=EMBARGO)),
        "games": q.game_key.nunique(),
        "pairs": len(q),
        "calibration_games": len(prev),
        "beta": coefficients(q, profile),
        "any": calibrate(prev),
        "conditional": calibrate(prev, True),
    }


def score(q, spec):
    base, x = design(q, spec["profile"])
    prob = softmax(base + x @ np.array(spec["beta"]), axis=1)
    hit = 1 - prob[:, 0]
    conditional = prob[:, 3] / hit

    def shift(p, k):
        params = spec[k]
        offset = q.sport.map(params["sports"]).fillna(0.0).to_numpy(float)
        return expit(logit(p) + params["global"] + offset)

    either = shift(hit, "any")
    both = either * shift(conditional, "conditional")
    if not ((both >= 0) & (both <= either) & (either <= 1)).all():
        raise ArithmeticError("Invalid adjusted probabilities")
    return q.assign(
        model_either=hit,
        model_conditional=conditional,
        calibrated_either=either,
        calibrated_both=both,
        training_games=spec["games"],
        calibration_games=spec["calibration_games"],
        fit_date=spec["as_of"],
        trained_through=spec["through"],
    )


def choose(q, spec):
    return (
        score(q, spec)
        .sort_values(
            ["calibrated_either", "calibrated_both"], ascending=False, kind="stable"
        )
        .drop_duplicates("game_key")
    )


def walk(frame, profile=PRIMARY):
    if (
        not frame.date.between(START, str(CUT), inclusive="left").all()
        or frame.groupby("game_key").date.nunique().max() != 1
    ):
        raise ValueError("Invalid game dates")
    selected = frame.iloc[:0].copy()
    fits = {}
    for cut in MONTHS:
        fits[cut] = fit(frame, selected, cut, profile)
        block = frame[
            frame.date.ge(cut) & ((frame.date.str[:7] == cut[:7]) | (cut == FREEZE))
        ]
        if len(block):
            picks = choose(block, fits[cut])
            selected = (
                pd.concat([selected, picks], ignore_index=True)
                if len(selected)
                else picks
            )
    if (
        selected.game_key.duplicated().any()
        or len(selected) != frame.game_key.nunique()
    ):
        raise ValueError("Missing or repeated fixture")
    fits[str(CUT)] = fit(frame, selected, str(CUT), profile)
    return selected, fits


def live(candidates, day):
    if not candidates:
        return None
    fits = json.loads((ROOT / "joint.json").read_text(encoding="utf8"))
    day = min(str(day), str(CUT))
    # The initial fit has no labels. It is also suitable for earlier replays.
    spec = fits[max((dt for dt in fits if dt <= day), default=START)]
    if day < START:
        spec = {**spec, "as_of": day, "through": None}
    row = choose(pd.DataFrame(candidates).assign(game_key="request"), spec).iloc[0]
    return {
        k: row[k].item() if isinstance(row[k], np.generic) else row[k]
        for k in (
            "first",
            "second",
            "p_either",
            "p_both",
            "calibrated_either",
            "calibrated_both",
            "training_games",
            "calibration_games",
            "fit_date",
            "trained_through",
        )
    }


def main():
    frame = pd.read_csv(
        PRIVATE / "candidates.csv", float_precision="round_trip", keep_default_na=False
    )
    results = []
    with threadpool_limits(1):
        for profile in PROFILES:
            picks, fits = walk(frame, profile)
            if profile == PRIMARY:
                picks.to_csv(ROOT / "predictions.csv", index=False, lineterminator="\n")
                (ROOT / "joint.json").write_bytes(
                    (json.dumps(fits, indent=2, allow_nan=False) + "\n").encode()
                )
            for scope, q in [
                ("ALL", picks),
                ("NOVEMBER_ONWARD", picks[picks.date >= FREEZE]),
            ]:
                z = q[q.settled]
                results.append(
                    {
                        "profile": profile,
                        "scope": scope,
                        "games": len(z),
                        "wins": z.either.sum(),
                        "both": z.both.sum(),
                        "misses": len(z) - z.either.sum(),
                        "forecast": z.calibrated_either.mean(),
                        "actual": z.either.mean(),
                        "brier": ((z.either - z.calibrated_either) ** 2).mean(),
                    }
                )
    out = pd.DataFrame(results)
    out.to_csv(ROOT / "profiles.csv", index=False, lineterminator="\n")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
