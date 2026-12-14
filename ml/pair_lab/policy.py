"""Compare joint selection rules. Scores for ranking are never reported as probabilities."""

import numpy as np

from .predict import compare, signed


def mixture(pool, q, alpha, scenarios):
    if not scenarios:
        return pool.predict(q, alpha)
    probs = np.array([r["probability"] for r in scenarios], float)
    if not np.isfinite(probs).all() or np.any(probs < 0) or abs(probs.sum() - 1) > 1e-9:
        raise ValueError("Scenario probabilities must sum to one")
    shifts = np.asarray([r["shift"] for r in scenarios], float)
    if shifts.shape != (len(probs), pool.k) or not np.isfinite(shifts).all():
        raise ValueError("Provide one finite change per forecast target")
    return probs @ np.array([pool.predict(q + delta, alpha) for delta in shifts])


def evaluate(pool, q, alpha, contracts, *, scenarios=None, alternatives=None):
    q = np.asarray(q, float)
    result = compare(pool, q, alpha, contracts)
    rows = result["rows"]
    pairs = result["pairs"]
    if not pairs:
        return {
            "status": "RESEARCH_ONLY",
            "decision": "PASS",
            "reason": "NO_VALID_PAIR",
            "candidates": [],
            "unsupported": result["unsupported"],
        }
    signed_values = np.array([signed(pool.sport, r, pool)[1] for r in rows])
    w = mixture(pool, q, alpha, scenarios)
    idx = np.array([p["indices"] for p in pairs])
    events = (signed_values[idx] > 0).all(axis=1)
    components = np.array(pool.components(q))[:, 0, :]
    # One-variable sensitivity, not a confidence interval.
    step = np.diag(np.maximum(pool.pred.std(axis=0), 0.05) * 0.5)
    stress = np.array([pool.predict(q + z, alpha) for z in np.vstack([step, -step])])
    if alternatives:
        stress = np.vstack(
            [stress, *[pool.predict(v, alpha) for v in alternatives.values()]]
        )
    if scenarios:
        stress = np.vstack(
            [
                stress,
                *[
                    pool.predict(q + np.asarray(z["shift"]), alpha)
                    for z in scenarios
                    if z["probability"] > 0
                ],
            ]
        )
    conditional = pool.predict(q, alpha) @ events.T
    probs = w @ events.T
    perturbed = stress @ events.T
    part = components @ events.T
    spread = np.sqrt(alpha @ ((part - conditional) ** 2))
    stable = np.isclose(
        perturbed, perturbed.max(axis=1, keepdims=True), rtol=0, atol=1e-10
    ).mean(axis=0)
    floor = perturbed.min(axis=0)
    # Fixed heuristic with separate validation, no outcome-dependent tuning.
    robust = 0.75 * probs + 0.25 * floor - 0.25 * spread
    modes = {
        "release": part[0],
        "conditional": conditional,
        "expected": probs,
        "robust": robust,
        "worst_case": floor,
    }
    choices = {name: int(np.argmax(values)) for name, values in modes.items()}
    candidates = []
    for j, (a, b) in enumerate(idx):
        states = (
            3 * (np.sign(signed_values[a]).astype(int) + 1)
            + np.sign(signed_values[b]).astype(int)
            + 1
        )
        joint = np.bincount(states, weights=w, minlength=9).reshape(3, 3)
        left, right = joint.sum(axis=1), joint.sum(axis=0)
        candidates.append(
            {
                "pair": [[rows[i]["label"], rows[i]["side"]] for i in (a, b)],
                "both_win": float(probs[j]),
                "marginal_win": [float(left[2]), float(right[2])],
                "dependence": float(probs[j] - left[2] * right[2]),
                "any_push": float(left[1] + right[1] - joint[1, 1]),
                "matrix_loss_push_win": joint.tolist(),
                "low_stress": float(floor[j]),
                "high_stress": float(perturbed[:, j].max()),
                "stability": float(stable[j]),
                "disagreement": float(spread[j]),
                "robust_rank_score": float(robust[j]),
                "release": float(part[0, j]),
                "conditional": float(conditional[j]),
            }
        )
    best = choices["expected"]
    gap = float(np.sort(probs)[-1] - np.sort(probs)[-2]) if len(pairs) > 1 else None
    flags = []
    if result["unsupported"]:
        flags.append("INCOMPLETE_MARKETS")
    if stable[best] < 0.75:
        flags.append("SENSITIVE_TO_INPUTS")
    if gap is not None and gap < 0.03:
        flags.append("CLOSE_RANKING")
    if pool.effective(w) < 80:
        flags.append("SPARSE_SUPPORT")
    if spread[best] > 0.05:
        flags.append("MODEL_DISAGREEMENT")
    if probs[best] < 0.90:
        flags.append("BELOW_90")
    return {
        "status": "RESEARCH_ONLY",
        "decision": "PASS",
        "choices": choices,
        "candidates": candidates,
        "flags": flags,
        "unsupported": result["unsupported"],
        "gap": gap,
        "effective_games": pool.effective(w),
        "scenario_means": (w @ pool.values).tolist(),
        "sensitivity_cases": len(stress),
        "screen_only": not flags,
    }
