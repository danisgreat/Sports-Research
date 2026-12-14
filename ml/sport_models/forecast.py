"""Research forecasts for paired lines. Never write to the live ledger."""

import json
from datetime import date
from itertools import combinations
from pathlib import Path

import numpy as np

from ml import model_snapshot as snapshot

from . import cricket
from .data import SPORTS, games
from .engine import distribution, keys, predict, ready, row


def read(folder, name):
    if folder == snapshot.SPORT:
        return snapshot.read(folder, name)
    receipt = "t20_hashes.json" if name.startswith("t20_") else "manifest.json"
    hashes = json.loads((folder / receipt).read_text(encoding="utf8"))
    hashes = hashes.get("outputs", hashes)
    if name not in hashes or games.digest(folder / name) != hashes[name]:
        raise ValueError(f"Unverified file {name}")
    return json.loads((folder / name).read_text(encoding="utf8"))


def verify(folder):
    if folder == snapshot.SPORT:
        return snapshot.verify(folder)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    for name, digest in manifest["outputs"].items():
        if games.digest(folder / name) != digest:
            raise ValueError(name)
    for name, digest in manifest["inputs"].items():
        if games.digest(Path(name)) != digest:
            raise ValueError(name)
    from . import data, engine

    for src in [engine, data, games]:
        path = Path(src.__file__)
        if manifest["code"][path.name] != games.digest(path):
            raise ValueError(path.name)
    receipt = json.loads((folder / "t20_hashes.json").read_text(encoding="utf8"))
    for name, digest in receipt.items():
        path = Path(cricket.__file__) if name == "cricket.py" else folder / name
        if games.digest(path) != digest:
            raise ValueError(name)
    report = read(folder, "t20_report.json")
    for name, digest in report["source_hashes"].items():
        if games.digest(cricket.DIR / (name + ".csv")) != digest:
            raise ValueError(name)
    return {
        "verified": True,
        "models": len(manifest["sports"]),
        "t20": report["chosen"],
    }


def features(blob, s, group, a, b, day, neutral):
    if a == b:
        raise ValueError("Need distinct participants")
    comp = group.split("|")[0]
    pool, ka, kb = keys(s, comp, a, b)
    state = blob["state"]
    lg = state["groups"].get(group)
    teams = state["teams"].get(pool, {})
    if not lg or ka not in teams or kb not in teams or not ready(lg, teams[ka], teams[kb]):
        raise ValueError("Insufficient history or an unknown team, player or competition")
    cutoff = blob["report"]["cutoff"] if s == "cricket" else blob["through"]
    if day <= date.fromisoformat(cutoff):
        raise ValueError("Refusing backdated prediction from a later fit")
    x = row(s, lg, teams[ka], teams[kb], day.toordinal(), group, neutral)
    meta = {
        "status": "RESEARCH_ONLY",
        "date": str(day),
        "group": group,
        "first": a,
        "second": b,
        "trained_through": cutoff,
        "last_games": [str(date.fromordinal(teams[k]["last"])) for k in (ka, kb)],
        "last_group_game": str(date.fromordinal(lg["last"])),
    }
    return np.array(x), meta


def t20(folder, comp, bat, bowl, day, six, twenty, venue="", squads=None, *, compare=False,
        conditional=False, draws=0, seed=771):
    blob = read(folder, "t20_phases.json")
    x, meta = features(blob, "cricket", comp, bat, bowl, day, True)
    if comp not in blob["archives"]["form"]:
        raise ValueError("No tested T20 archive for this competition")
    site = blob["venues"][comp].get(venue) if venue else None
    if venue and not site:
        raise ValueError("Use exact ground from the competition venue list")
    baseline = blob["report"]["chosen"] if site else "form"
    inputs = {"form": x}
    if site:
        inputs["venue"] = np.r_[x, cricket.venue_features(site)]
    if squads:
        if not site:
            raise ValueError("An XI sensitivity requires a known venue")
        if set(squads) != {"bat", "bowl"} or not all(
            isinstance(v, list) and len(v) == 11 for v in squads.values()
        ):
            raise ValueError("Supply 11 batting and 11 bowling side IDs")
        all_ids = squads["bat"] + squads["bowl"]
        if not all(isinstance(p, str) and p.strip() for p in all_ids) or len(set(all_ids)) != 22:
            raise ValueError("Need 22 distinct Cricsheet IDs")
        players = blob["players"][comp]
        known = {role: len(set(squads[role]) & set(players[role])) for role in squads}
        meta["players_with_history"] = known
        if min(known.values()) < 5:
            raise ValueError("Too few player histories to model XI sensitivity")
        inputs["lineups"] = np.r_[
            inputs["venue"],
            *[cricket.squad_features(squads[r], players[r]) for r in ("bat", "bowl")],
        ]
    scenarios = {}
    for name, vector in inputs.items():
        if comp not in blob["archives"][name]:
            raise ValueError(f"No tested archive for {name}")
        q = predict(blob["models"][name], vector)
        scenarios[name] = cricket.pair(np.asarray(blob["archives"][name][comp]), q, six, twenty)
    result = scenarios[baseline]
    if conditional or draws:
        from ml.pair_lab.predict import t20_rows
        from ml.pair_lab.scenarios import scenario

        meta["conditional_form"] = scenario(
            "cricket", blob, comp, blob["archives"]["form"][comp], predict(blob["models"]["form"], x),
            t20_rows(six, twenty), draws=draws, seed=seed,
        )
    if compare:
        from . import weighting

        params = weighting.settings("cricket", meta["trained_through"])
        meta["experimental_form"] = {
            "decision": "RESEARCH_ONLY",
            **weighting.t20_pair(
                np.asarray(blob["archives"]["form"][comp]),
                predict(blob["models"]["form"], x),
                six,
                twenty,
                params,
            ),
        }
    warnings = [
        "Conditional on first team batting first, full 20-over allocation or all out. No chase or rain adjustment."
    ]
    if len({v["best_pair"] for v in scenarios.values()}) > 1:
        warnings.append("PAIR_CHANGES_WITH_CONTEXT")
    if not venue:
        warnings.append("Venue unavailable, using form only")
    meta.update(
        model=baseline,
        venue=venue,
        scenarios=scenarios,
        notes=warnings,
        decision="PASS"
        if len(warnings) > 1 or max(result["both_win_6_then_20"].values()) < 0.9
        else "REVIEW_ONLY_NO_LIVE_QUALIFICATION",
    )
    return meta


def effect(s, r, observations):
    """Signed result for a supplied side. Zero denotes a push, never a win."""
    u, v, y = observations.T
    family, side = r["family"], r["side"]
    if family == "WINNER" and s not in {"cricket", "soccer", "corners"}:
        if np.any(y == 0.5):
            raise ValueError("Winner tie settlement undefined")
        return "margin", (y - 0.5) * (1 if side == "HOME" else -1)
    line = float(r["line"])
    if not np.isfinite(line) or 2 * line != round(2 * line):
        raise ValueError("Expected whole or half units")
    if family == "HANDICAP" and s not in {"cricket", "soccer", "corners"}:
        return "margin", (u if side == "HOME" else -u) + line
    if side not in {"OVER", "UNDER"} or line < 0:
        raise ValueError("Unsupported direction or threshold")
    sign = 1 if side == "OVER" else -1
    if family == "TOTAL" and s != "cricket":
        return "total", (v - line) * sign
    if (family == "PERIOD" and s == "soccer" and r.get("period") == "FIRST_HALF") or (
        family == "CORNERS" and s == "corners"
    ):
        return "other", (u - line) * sign
    raise ValueError("Unsupported endpoint")


def summarize(s, values, weights, contracts):
    rows, unavailable, used = [], [], []
    for r in contracts:
        try:
            driver, z = effect(s, r, values)
        except ValueError as error:
            unavailable.append({"label": r["label"], "side": r["side"], "reason": str(error)})
            continue
        rows.append(
            {
                "label": r["label"],
                "side": r["side"],
                "line": r["line"],
                "family": r["family"],
                "win": float(weights[z > 0].sum()),
                "push": float(weights[z == 0].sum()),
                "loss": float(weights[z < 0].sum()),
            }
        )
        used.append((driver, z > 0))
    pairs = []
    for i, j in combinations(range(len(rows)), 2):
        if rows[i]["label"] == rows[j]["label"] or used[i][0] == used[j][0]:
            continue
        pairs.append(
            {
                "indices": [i, j],
                "both_win": float(weights[used[i][1] & used[j][1]].sum()),
            }
        )
    best = max(pairs, key=lambda p: p["both_win"], default=None)
    return {
        "rows": rows,
        "unavailable": unavailable,
        "best": best,
        "decision": "PASS" if not best or best["both_win"] < 0.9 else "REVIEW_ONLY_NO_LIVE_QUALIFICATION",
    }


def game(folder, s, group, a, b, day, contracts, neutral=False, *, compare=False,
         conditional=False, phase=None, draws=0, seed=771):
    if s not in SPORTS or s in {"cricket", "corners"}:
        raise ValueError("Use the dedicated T20 command. Brazilian corners are historical only.")
    blob = read(folder, s + ".json")
    if group not in blob["archive"]:
        raise ValueError("No tested group for this endpoint")
    x, meta = features(blob, s, group, a, b, day, neutral or s == "tennis")
    query = predict(blob["model"], x)
    archive = np.asarray(blob["archive"][group])
    outcomes, w = distribution(s, archive, query)
    if conditional or draws or phase:
        from ml.pair_lab.scenarios import scenario

        meta["conditional"] = scenario(s, blob, group, archive, query, contracts, phase, draws, seed)
    if compare:
        from . import weighting

        params = weighting.settings(s, meta["trained_through"])
        labels, weights = weighting.distribution(s, archive, query, params)
        meta["experimental"] = {
            **summarize(s, labels, weights, contracts),
            "decision": "RESEARCH_ONLY",
            "means": dict(zip(blob["targets"], (weights @ labels[:, :2]).tolist())),
            "effective_sample": float(1 / (weights @ weights)),
        }
    meta.update(
        endpoint=blob["endpoint"],
        means=dict(zip(blob["targets"], (w @ outcomes[:, :2]).tolist())),
        **summarize(s, outcomes, w, contracts),
    )
    return meta
