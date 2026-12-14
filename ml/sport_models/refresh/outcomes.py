"""Settle each supplied side on the same intact path and report unconditional mass."""

import csv
import hashlib
import json
from itertools import combinations

import numpy as np

from ml.pair_lab.history import LANES
from ml.pair_lab.predict import signed

from .. import forecast
from ..engine import predict
from . import REPORT, STORE
from .fit import NAMES, Paths


def load(s):
    if s not in LANES:
        raise ValueError("Unknown sport")
    with (REPORT / "models.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != len(LANES) or {r["sport"] for r in rows} != set(LANES):
        raise ValueError("Incomplete refresh")
    local = STORE / (s + ".json")
    if not local.exists():
        from .portable import read

        return read(s)
    raw = local.read_bytes()
    if hashlib.sha256(raw).hexdigest() != next(
        r["sha256"] for r in rows if r["sport"] == s
    ):
        raise ValueError("Model hash mismatch")
    blob = json.loads(raw)
    if blob["sport"] != s or tuple(blob["components"]) != NAMES:
        raise ValueError("Unexpected model")
    return blob


def title(r, teams):
    side = r["side"]
    if side in ("HOME", "AWAY"):
        name = teams[side == "AWAY"]
        if "display_line" in r:
            return f"{name} {r['display_line']:+g}"
        if r["family"] == "WINNER":
            return name + " ML"
        return f"{name} {float(r['line']):+g}"
    scope = {
        "PERIOD": "First half",
        "TEAM_TOTAL": "First innings",
        "CORNERS": "Corners",
        "TOTAL": "Total",
    }[r["family"]]
    if r.get("period") in ("SIX", "TWENTY"):
        scope = f"{teams[0]} {6 if r['period'] == 'SIX' else 20} overs"
    return f"{scope} {side.lower()} {float(r['line']):g}"


def table(pool, w, parts, contracts, teams, draws=100000, seed=771):
    if not isinstance(draws, int) or not 1000 <= draws <= 1000000:
        raise ValueError("Use 1000 to 1000000 draws")
    if (
        not np.isfinite(w).all()
        or (w < 0).any()
        or not np.isclose(w.sum(), 1, atol=1e-12, rtol=0)
    ):
        raise ValueError("Invalid mass")
    draws_w = np.random.default_rng(seed).multinomial(draws, w) / draws
    markets = {}
    sides = []
    missing = []
    for c in contracts:
        label = c["label"]
        desc = title(c, teams)
        if c["family"] == "CORNERS":
            missing.append(
                {"name": desc, "reason": "No verified competition corner distribution"}
            )
            continue
        if (
            c["family"] == "WINNER"
            and pool.sport
            in ("afl", "rugby_league", "rugby_union", "american_football", "baseball")
            and (pool.paths[:, 2] == 0.5).any()
        ):
            missing.append(
                {"name": desc, "reason": "Draw settlement requires a separate model"}
            )
            continue
        driver, z = signed(pool.sport, c, pool)
        effect = np.sign(z)
        if not np.isfinite(effect).all():
            raise ValueError("Invalid contract outcomes")
        row = {
            "label": label,
            "name": desc,
            "win": float(w[effect > 0].sum()),
            "push": float(w[effect == 0].sum()),
            "loss": float(w[effect < 0].sum()),
        }
        if not np.isclose(row["win"] + row["push"] + row["loss"], 1):
            raise ValueError("Incomplete settlement")
        sides.append(row)
        markets.setdefault(label, []).append((driver, effect, desc))
    for group in markets.values():
        if (
            len(group) != 2
            or group[0][0] != group[1][0]
            or not np.array_equal(group[0][1], -group[1][1])
        ):
            raise ValueError("Expected opposite sides of one line")
    pairs = []
    for i, j in combinations(markets, 2):
        left, right = markets[i], markets[j]
        if left[0][0] == right[0][0]:
            continue
        cells = []
        for _, a, first in left:
            for _, b, second in right:
                hit = (a > 0) & (b > 0)
                probability = float(w[hit].sum())
                cells.append(
                    {
                        "first": first,
                        "second": second,
                        "probability": probability,
                        "simulation": float(draws_w[hit].sum()),
                        "mc_se": float(
                            np.sqrt(probability * (1 - probability) / draws)
                        ),
                        "component_min": float(parts[:, hit].sum(1).min()),
                        "component_max": float(parts[:, hit].sum(1).max()),
                    }
                )
        push = (left[0][1] == 0) | (right[0][1] == 0)
        for weights, key in [(w, "probability"), (draws_w, "simulation")]:
            if abs(sum(r[key] for r in cells) + weights[push].sum() - 1) > 1e-10:
                raise ValueError("Nonexclusive joint outcomes")
        pairs.append(
            {
                "labels": [i, j],
                "cells": cells,
                "any_push": float(w[push].sum()),
                "simulated_push": float(draws_w[push].sum()),
            }
        )
    return {
        "sides": sides,
        "pairs": pairs,
        "unavailable": missing,
        "draws": draws,
        "seed": seed,
        "decision": "PASS",
        "effective_games": pool.effective(w),
    }


def calculate(s, group, first, second, day, contracts, neutral, draws=100000, seed=771):
    blob = load(s)
    if group not in blob["archive"]:
        raise ValueError("Insufficient paired history for exact competition and format")
    if s == "cricket":
        blob["report"] = {"cutoff": blob["through"]}
    x, info = forecast.features(
        blob, s, group, first, second, day, neutral or s in {"tennis", "cricket"}
    )
    a = blob["archive"][group]
    pool = Paths(s, a["paths"], a["known"], day.toordinal())
    weights, parts = pool.weights(predict(blob["model"], x), blob["weights"])
    results = table(pool, weights, parts, contracts, [first, second], draws, seed)
    scope = next((r for r in blob["tests"] if r["group"] == group), None)
    return dict(
        **info,
        **results,
        endpoint=blob["endpoint"],
        history_games=len(a["known"]),
        test=scope,
        means=(weights @ pool.values).tolist(),
    )
