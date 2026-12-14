"""Read-only forecasts for two different endpoints. The release always stays in research mode."""

import csv
import hashlib
from datetime import date

import numpy as np

from ml.sport_models import engine, forecast, requests
from . import DEFAULT, RELEASE, fingerprint, model
from .mixture import NAMES, Pool


def release_weights(sport, blob, release=RELEASE, names=NAMES):
    with (release / "manifest.csv").open(encoding="utf8") as fp:
        recorded = {r["file"]: r["sha256"] for r in csv.DictReader(fp)}
    raw = (release / "weights.csv").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != recorded.get("weights.csv"):
        raise ValueError("Changed weights file")
    records = [r for r in csv.DictReader(raw.decode().splitlines()) if r["sport"] == sport]
    if len(records) != 1 or records[0]["model_sha256"] != fingerprint(blob):
        raise ValueError("Training and prediction models differ")
    return np.array([float(records[0][name]) for name in names])


def signed(s, row, pool):
    if s == "cricket":
        if row.get("period") not in {"SIX", "TWENTY"} or row["side"] not in {"OVER", "UNDER"}:
            raise ValueError("Invalid first innings endpoint")
        line = float(row["line"])
        if not np.isfinite(line) or line < 0 or not (line * 2).is_integer():
            raise ValueError("Invalid run line")
        j = 0 if row["period"] == "SIX" else 1
        return row["period"], (pool.values[:, j] - line) * (1 if row["side"] == "OVER" else -1)
    if row["family"] in ("HANDICAP", "WINNER") and row["side"] not in {"HOME", "AWAY"}:
        raise ValueError("Expected HOME or AWAY")
    return forecast.effect(s, row, pool.paths)


def t20_rows(six, twenty, labels=("SIX", "TWENTY")):
    return [dict(label=label, period=period, line=line, family="TEAM_TOTAL", side=side)
            for label, period, line in zip(labels, ("SIX", "TWENTY"), (six, twenty))
            for side in ("OVER", "UNDER")]


def compare(pool, q, alpha, contracts):
    w = pool.predict(q, alpha)
    old = pool.components(q)[0][0]
    rows, effects, missing, pairs = [], [], [], []
    for r in contracts:
        try:
            driver, z = signed(pool.sport, r, pool)
        except (ValueError, TypeError) as exc:
            missing.append(dict(label=r["label"], side=r["side"], reason=str(exc)))
            continue
        row = {k: r[k] for k in ("label", "family", "side", "line", "period") if k in r}
        row.update(win=float(w[z > 0].sum()), push=float(w[z == 0].sum()), loss=float(w[z < 0].sum()))
        for i, (other, prev) in enumerate(effects):
            if other == driver or rows[i]["label"] == r["label"]:
                continue
            hit = (prev > 0) & (z > 0)
            pairs.append(dict(indices=[i, len(rows)], both_win=float(w[hit].sum()),
                              original_probability=float(old[hit].sum()),
                              any_push=float(w[(prev == 0) | (z == 0)].sum())))
        rows.append(row)
        effects.append((driver, z))
    pairs.sort(key=lambda p: -p["both_win"])
    best = pairs[0] if pairs else None
    previous = max(pairs, key=lambda p: p["original_probability"], default=None)
    picks = [rows[i] for i in best["indices"]] if best else []
    return dict(status="RESEARCH_ONLY", decision="PASS", effective_games=pool.effective(w),
                means=(w @ pool.values).tolist(), rows=rows, unsupported=missing, pairs=pairs,
                leading_pair=picks, both_win=best["both_win"] if best else None,
                agrees_with_original=best == previous if best else None,
                clears_90_screen=bool(best and best["both_win"] >= 0.90))


def study(s, group, first, second, day, contracts, neutral=False, folder=DEFAULT):
    if s not in engine.SPORTS or s == "corners":
        raise ValueError("Unsupported sport or endpoint")
    blob = model(s, folder)
    alpha = release_weights(s, blob)
    x, meta = forecast.features(blob, s, group, first, second, day, neutral or s in {"cricket", "tennis"})
    if s == "cricket":
        archive, estimator = blob["archives"]["form"], blob["models"]["form"]
        meta["assumptions"] = "First listed bats first, full 20 overs or all out. Form only."
    else:
        archive, estimator = blob["archive"], blob["model"]
    if group not in archive:
        raise ValueError("No tested archive for that competition")
    pool = Pool(s, archive[group])
    meta.update(endpoint=engine.ENDPOINTS[s], weights=dict(zip(NAMES, alpha.tolist())),
                **compare(pool, engine.predict(estimator, x), alpha, contracts))
    return meta


def research(text, contexts, folder=DEFAULT, now=None):
    events = requests.process(text, contexts, folder, now)
    for event, context in zip(events, contexts):
        original = event.get("study")
        if not original:
            continue
        event["status"] = "PASS"
        if event.get("evidence_gaps"):
            continue
        sport = event["game"]["sport"].lower().replace(" ", "_")
        if sport == "australian_rules":
            sport = "afl"
        contracts = event["contracts"]
        if sport == "cricket":
            contracts = t20_rows(*original["scenarios"]["form"]["lines"])
        try:
            event["challenger"] = study(sport, original["group"], original["first"], original["second"],
                                        date.fromisoformat(original["date"]), contracts, context["neutral"], folder)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            event["challenger_error"] = str(exc)
    return events
