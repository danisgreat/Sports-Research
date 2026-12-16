"""Private research forecasts and prospective comparisons. Never fill a live card."""

import argparse
import json
import re
import statistics
from datetime import date
from itertools import combinations
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np

from ml.pair_lab import trial
from ml.pair_lab.predict import signed

from . import chase, corrected, forecast, prior, ratings, requests, roll, t20_inputs, t20_scale
from .data import PRIVATE, ROOT
from .engine import predict
from .refresh import log, outcomes
from .refresh.fit import NAMES, Paths, digest

STORE = PRIVATE / "models/shadow-comparison-20261214"
REPORT = ROOT / "research/sport_models/reconciled_2026_12_14"
GRADES = ("LOSS", "PUSH", "WIN")


def newest(s, group):
    """The newest research fit: the T20 fit for that kind of cricket, opponent-adjusted ratings elsewhere."""
    if s != "cricket":
        blob = ratings.load(s)
        return blob, trial.digest(trial.encode(blob))
    data = chase.source(chase.latest(group)).load()
    if any(group in part["archive"] for part in data["parts"].values()):
        return t20_inputs.part(data, group)
    part = data["parts"]["international" if group.endswith("T20I") else "domestic"]
    return dict(part, through=data["through"], endpoint=data["endpoint"], inputs=data["inputs"]), trial.digest(trial.encode(data))


def previous(s, group):
    """The release before it, kept for the paired comparison."""
    return t20_inputs.model(group) if s == "cricket" and chase.latest(group) == "scale" else model(s, group)


def model(s, group):
    """The reconciled fit, or the 14 December refresh for sports it did not change."""
    hashes = corrected.reviewed()
    if s not in corrected.SPORTS:
        blob = outcomes.load(s)
        return blob, trial.digest(
            trial.encode({k: v for k, v in blob.items() if k != "inputs"})
        )
    local = corrected.STORE / (s + ".json")
    if local.exists():
        raw = local.read_bytes()
        if trial.digest(raw) != hashes[s]:
            raise ValueError("Unexpected corrected snapshot")
        data = corrected.portable_data(json.loads(raw))
    else:
        from ml import model_snapshot

        data = model_snapshot.read(corrected.PORTABLE, s)
        if "inputs" in data:
            raise ValueError("Private source paths in portable file")
    if data["sport"] != s or tuple(data["components"]) != NAMES:
        raise ValueError("Unexpected model structure")
    selected = [p for p in data["parts"].values() if group in p["archive"]]
    if len(selected) != 1:
        raise ValueError("No exact group archive")
    return {
        **selected[0],
        "through": data["through"],
        "endpoint": data["endpoint"],
    }, trial.digest(trial.encode(data))


def corner_delta(pool, contract):
    if contract["side"] not in ("OVER", "UNDER") or not np.isfinite(float(contract["line"])):
        raise ValueError("Invalid corner line")
    return (pool.corners - float(contract["line"])) * (1 if contract["side"] == "OVER" else -1)


def add_corners(table, pool, weights, contracts, teams):
    """Extend the research table only when each paired path has observed corners."""
    from itertools import product

    extra = [c for c in contracts if c["family"] == "CORNERS"]
    if not extra or not hasattr(pool, "corners"):
        return
    draws = table["draws"]
    sample = np.random.default_rng(table["seed"]).multinomial(draws, weights) / draws
    labels = {r["label"] for r in table["sides"]}
    markets = {}
    for c in contracts:
        corner = c["family"] == "CORNERS"
        if not corner and c["label"] not in labels:
            continue
        z = corner_delta(pool, c) if corner else signed(pool.sport, c, pool)[1]
        name = outcomes.title(c, teams)
        markets.setdefault(c["label"], []).append((name, np.sign(z)))
        if corner:
            table["sides"].append(dict(label=c["label"], name=name, win=float(weights[z>0].sum()),
                                       push=float(weights[z==0].sum()), loss=float(weights[z<0].sum())))
    for label, values in markets.items():
        if len(values) != 2 or not np.array_equal(values[0][1], -values[1][1]):
            raise ValueError("Expected opposite sides for each market")
    table["unavailable"] = [r for r in table["unavailable"] if r["reason"] != "No verified competition corner distribution"]
    for i, j in combinations(markets, 2):
        if (i in labels) == (j in labels):
            continue
        cells = []
        for (first, a), (second, b) in product(markets[i], markets[j]):
            hit = (a > 0) & (b > 0)
            p = float(weights[hit].sum())
            cells.append(dict(first=first,second=second,probability=p,simulation=float(sample[hit].sum()),
                              mc_se=float(np.sqrt(max(0,p*(1-p))/draws)),component_min=p,component_max=p))
        push = (markets[i][0][1]==0) | (markets[j][0][1]==0)
        table["pairs"].append(dict(labels=[i,j], cells=cells, any_push=float(weights[push].sum()),
                                   simulated_push=float(sample[push].sum())))


def distribution(pool, weights, contracts, original):
    """Freeze all nine outcomes for each label pair. Preserve original side names."""
    sides = {}
    for c, source in zip(contracts, original, strict=True):
        if c["family"] == "CORNERS":
            if not hasattr(pool, "corners"):
                continue
            driver, z = "CORNERS", corner_delta(pool, c)
        else:
            driver, z = signed(pool.sport, c, pool)
        sides.setdefault(c["label"], []).append(
            (source["side"], driver, np.sign(z).astype(int) + 1)
        )
    pairs = []
    for left, right in combinations(sides, 2):
        a, b = sides[left], sides[right]
        if a[0][1] == b[0][1]:
            continue
        matrix = np.bincount(
            3 * a[0][2] + b[0][2], weights=weights, minlength=9
        ).reshape(3, 3)
        if not np.isclose(matrix.sum(), 1):
            raise ValueError("Invalid joint distribution")
        pairs.append(
            {
                "labels": [left, right],
                "sides": [[x[0] for x in a], [x[0] for x in b]],
                "mass": matrix.tolist(),
            }
        )
    if not pairs:
        raise ValueError("No supported distinct market pair")
    return pairs


def select(pairs):
    candidates = []
    for row in pairs:
        matrix = np.array(row["mass"])
        for i, j in [(2, 2), (2, 0), (0, 2), (0, 0)]:
            keys = [
                [label, sides[1 - index // 2]]
                for label, sides, index in zip(
                    row["labels"], row["sides"], [i, j], strict=True
                )
            ]
            candidates.append({"pair": keys, "p": float(matrix[i, j])})
    return max(candidates, key=lambda c: c["p"])


PRE_TOSS = "NOT_YET_HELD"


def batting_order(item, context):
    """First, second or unknown for the side a T20 request names, and the evidence as log.identity reads it.

    The toss evidence still names the side batting first (HOME or AWAY). Before the toss its value is
    NOT_YET_HELD, with a source showing that. The fitted model is batting first only, so the other two orders
    use the stopped-chase distribution in ``chase``."""
    from ml import one_chat_ops

    g = item["game"]
    named = {
        one_chat_ops._side(
            re.split(r"\s+1st Innings Runs", r["request_excerpt"], flags=re.IGNORECASE)[0],
            g["home"],
            g["away"],
        )
        for r in item["contracts"]
    }
    if len(named) != 1 or not named <= {"HOME", "AWAY"}:
        raise ValueError("Each line must name the same batting side")
    (side,) = named
    toss = context["evidence"]["toss"]["value"]
    if toss == side:
        return "first", context
    if toss not in ("HOME", "AWAY", PRE_TOSS):
        raise ValueError("Toss evidence is HOME, AWAY or " + PRE_TOSS)
    evidence = {**context["evidence"], "toss": {**context["evidence"]["toss"], "value": side}}
    return ("unknown" if toss == PRE_TOSS else "second"), {**context, "evidence": evidence}


def ordered(blob, group, a, b, day, contracts, original, order):
    """The frozen record for a named side that chases or whose order is unknown. ``a`` is the named side."""
    if group in blob["archive"]:
        info, pool, w_own, w_other, other_mean = chase.sides(blob, group, a, b, day)
        games = len(blob["archive"][group]["known"])
    else:
        info, pool, w_own = prior.reference(blob, "cricket", group, a, b, day)
        games = sum(info["reference_groups"].values())
        w_other, other_mean = w_own, float(w_own @ pool.values[:, 1])
    folder = chase.REPORT
    if "inputs" in blob:
        folder = chase.source("scale" if "cells" in blob["inputs"] else True).REPORT
    rule = chase.rules(folder)[group.endswith("T20I")]
    line, sides = {}, {}
    for c, source in zip(contracts, original, strict=True):
        if c["side"] not in ("OVER", "UNDER") or line.setdefault(c["period"], (c["label"], float(c["line"]))) != (
            c["label"],
            float(c["line"]),
        ):
            raise ValueError("Expected one over and under line for each endpoint")
        sides.setdefault(c["label"], []).append((source["side"], c["side"]))
    if set(line) != {"SIX", "TWENTY"} or any(sorted(k for _, k in v) != ["OVER", "UNDER"] for v in sides.values()):
        raise ValueError("Need a six and twenty over pair")
    six, twenty = line["SIX"][1], line["TWENTY"][1]
    for value in (six, twenty):
        if value < 0 or not float(2 * value).is_integer():
            raise ValueError("Invalid run line")
    args = (w_other, w_own, pool.values, other_mean, six, twenty, rule)
    # Rows: six-over result for OVER (loss, push, win). Columns: the same for twenty overs.
    matrix = chase.mass(order, *args)
    # Keep the request's label order, as the batting-first record does, and each label's first listed side.
    labels = list(sides)
    oriented = matrix if labels[0] == line["SIX"][0] else matrix.T
    for axis, label in enumerate(labels):
        if sides[label][0][1] == "UNDER":
            oriented = np.flip(oriented, axis=axis)
    pairs = [{"labels": labels, "sides": [[x[0] for x in sides[k]] for k in labels], "mass": oriented.tolist()}]
    rows = []
    for axis, label in enumerate([line["SIX"][0], line["TWENTY"][0]]):
        loss, push, win = matrix.sum(axis=1 - axis)
        for name, kind in sides[label]:
            rows.append(
                {
                    "label": label,
                    "name": f"{a} {6 if axis == 0 else 20} overs {kind.lower()} {line['SIX' if axis == 0 else 'TWENTY'][1]:g}",
                    "win": float(win if kind == "OVER" else loss),
                    "push": float(push),
                    "loss": float(loss if kind == "OVER" else win),
                }
            )
    age = (day - date.fromisoformat(info["last_group_game"] or info["reference_available_through"])).days
    return dict(
        **info,
        endpoint="named side's T20 innings, six and twenty overs, all out or target reached",
        batting_order=order,
        by_order={o: chase.describe(chase.mass(o, *args)) for o in chase.ORDERS},
        history_games=games,
        sides=rows,
        unavailable=[],
        decision="PASS",
        effective_games=pool.effective(w_own),
        age_days=age,
        stale_over_three_days=age > 3,
        review_line_gap_sd={},
        means_if_batting_first=(w_own @ pool.values).tolist(),
        distributions=pairs,
        selected=select(pairs),
    )


def estimate(blob, s, group, a, b, day, contracts, neutral, original, order="first"):
    if order != "first":
        if s != "cricket":
            raise ValueError("Batting order applies to T20 only")
        return ordered(blob, group, a, b, day, contracts, original, order)
    if s == "cricket":
        blob = dict(blob, report={"cutoff": blob["through"]})
    if group not in blob["archive"]:
        info, pool, weights = prior.reference(blob, s, group, a, b, day, need_corners=any(c["family"]=="CORNERS" for c in contracts))
        parts = weights[None, :]
        games = sum(info["reference_groups"].values())
    else:
        x, info = forecast.features(
            blob, s, group, a, b, day, neutral or s in {"tennis", "cricket"}
        )
        if s == "cricket":
            x = t20_inputs.extend(blob, group, a, b, x)
        else:
            x = ratings.extend(blob, s, group, a, b, neutral or s == "tennis", x)
        held = blob["archive"][group]
        games = len(held["known"])
        pool = Paths(s, held["paths"], held["known"], day.toordinal())
        weights, parts = pool.weights(predict(blob["model"], x), blob["weights"])
    table = outcomes.table(pool, weights, parts, contracts, [a, b])
    add_corners(table, pool, weights, contracts, [a, b])
    supported = {row["label"] for row in table["sides"]}
    included = [
        (c, r)
        for c, r in zip(contracts, original, strict=True)
        if c["label"] in supported
    ]
    pairs = distribution(
        pool, weights, [c for c, _ in included], [r for _, r in included]
    )
    warnings = {}
    for c, _ in included:
        if c["family"] in ("WINNER", "CORNERS"):
            continue
        _, delta = signed(s, c, pool)
        std = float(np.sqrt(weights @ (delta - weights @ delta) ** 2))
        if std and abs(weights @ delta) > 0.4 * std:
            warnings[c["label"]] = float(abs(weights @ delta) / std)
    age = (day - date.fromisoformat(info["last_group_game"] or info["reference_available_through"])).days
    return dict(
        **info,
        endpoint=blob["endpoint"],
        history_games=games,
        **table,
        age_days=age,
        stale_over_three_days=age > 3,
        review_line_gap_sd=warnings,
        means=(weights @ pool.values).tolist(),
        distributions=pairs,
        selected=select(pairs),
    )


def evidence_source(row):
    url = urlsplit(row["source"])
    host = (url.hostname or "").lower().rstrip(".")
    if (
        not host
        or url.username
        or any(
            host == d or host.endswith("." + d)
            for d in (
                "invalid",
                "test",
                "example",
                "example.net",
                "example.org",
                "example.com",
                "localhost",
            )
        )
    ):
        raise ValueError("Require a non-placeholder source")


def prepare(text, context, now):
    items = requests.research_plan(text, now)["events"]
    if len(items) != 1 or "game" not in items[0]:
        raise ValueError("Provide one supported event per receipt")
    item = items[0]
    start = log.check(item, context, now)
    for key in requests.requirements(item):
        evidence_source(context["evidence"][key])
    order, reviewed = "first", context
    if item["game"]["sport"] == "Cricket":
        order, reviewed = batting_order(item, context)
    s, group, a, b, contracts, neutral = log.identity(item, reviewed)
    if context["event_id"] != context["event_id"].strip() or context[
        "event_id"
    ].upper().startswith("MOCK-"):
        raise ValueError("Require a canonical event ID")
    if s == "cricket":
        from ml.cricket_history import resolve

        choices = {
            "Cricket T20/" + key.split("/", 1)[1] for key in outcomes.load(s)["archive"]
        }
        resolved = resolve(context["competition"], choices)
        if (resolved or "Cricket T20/" + context["competition"]).split("/", 1)[1] != group.split("/", 1)[1]:
            raise ValueError("Wrong T20 competition")
    blob, sha = newest(s, group)
    if now.date().isoformat() <= blob["through"]:
        raise ValueError("Review must follow the fit cutoff")
    carried = {}
    earlier = None
    fallback = group not in blob["archive"]
    if fallback:
        if group.partition("/")[2].split("|")[0] != context["competition"]:
            raise ValueError("Use the exact requested competition for the sport prior")
        missing = "No competition fit"
    else:
        try:
            earlier = previous(s, group)
        except ValueError as exc:
            missing = str(exc)
    if s == "cricket" and not fallback:
        # Stored innings completed after the fits' data ended update form and reference paths for both. No refit.
        earlier = earlier and (roll.forward(earlier[0], start.date())[0], earlier[1])
        blob, receipt = roll.forward(blob, start.date())
        carried["carried_forward"] = receipt
    args = (s, group, a, b, start.date(), contracts, neutral, item["contracts"])
    current = estimate(blob, *args, order)
    if now.date().isoformat() <= current["trained_through"]:
        raise ValueError("Review must follow the reference cutoff")
    comparison = {}
    if earlier:
        try:
            comparison["previous"] = estimate(earlier[0], *args, order)
            comparison["previous_digest"] = earlier[1]
        except ValueError as exc:
            comparison["comparison_unavailable"] = str(exc)
    else:
        comparison["comparison_unavailable"] = missing
    return dict(
        request=text,
        game=item["game"],
        contracts=item["contracts"],
        context=context,
        cutoff=now.isoformat(),
        start=start.isoformat(),
        fit_through=current["trained_through"],
        model_sha256=sha,
        code_sha256={
            p.name: digest(p)
            for p in [
                Path(__file__),
                Path(log.__file__),
                Path(outcomes.__file__),
                Path(corrected.__file__),
                Path(forecast.__file__),
                Path(chase.__file__),
                Path(roll.__file__),
                Path(t20_inputs.__file__),
                Path(t20_scale.__file__),
                Path(ratings.__file__),
                Path(prior.__file__),
                Path(requests.__file__),
            ]
        },
        forecast=dict(current, status="SHADOW_ONLY"),
        decision="PASS",
        **carried,
        **comparison,
    )


def result_template(store, key):
    record = trial.get(store, "forecast", key)
    evidence = {"source": "", "published": "", "observed": ""}
    return dict(
        **evidence,
        receipt=key,
        event_id=record["context"]["event_id"],
        start_evidence=evidence,
        actual_start="",
        grades=[
            {"label": c["label"], "side": c["side"], "grade": ""}
            for c in record["contracts"]
        ],
    )


def score(record, result, now):
    # Reuse the original trial's evidence, timestamp, identity and opposite-grade checks.
    trial.score(record, result, now)
    evidence_source(result)
    evidence_source(result["start_evidence"])
    if trial.stamp(result["start_evidence"]["published"]) < trial.stamp(
        result["actual_start"]
    ):
        raise ValueError("Start evidence predates play")
    grades = {(r["label"], r["side"]): r["grade"] for r in result["grades"]}
    for c in record["contracts"]:
        fractional = (
            c.get("line") not in ("", None) and not float(c["line"]).is_integer()
        )
        if grades[c["label"], c["side"]] == "PUSH" and (
            c["family"] == "WINNER" or fractional
        ):
            raise ValueError(
                "A decisive winner or fractional line cannot push on integer scores"
            )
    out = {}
    for name in ("forecast", "previous"):
        if name not in record:
            continue
        f = record[name]
        pick = f["selected"]
        selected = [grades[tuple(k)] for k in pick["pair"]]
        hit = None if "VOID" in selected else int(selected == ["WIN", "WIN"])
        scores = []
        for row in f["distributions"]:
            observed = [
                grades[label, sides[0]]
                for label, sides in zip(row["labels"], row["sides"], strict=True)
            ]
            if "VOID" in observed:
                continue
            target = np.zeros((3, 3))
            target[tuple(GRADES.index(g) for g in observed)] = 1
            scores.append(float(((np.array(row["mass"]) - target) ** 2).sum()))
        out[name] = dict(
            **pick,
            grades=selected,
            hit=hit,
            brier=None if hit is None else (pick["p"] - hit) ** 2,
            joint_brier=statistics.mean(scores) if scores else None,
        )
    return out


def receipts(store):
    seen = set()
    for p in sorted(store.glob("forecast-*.json")):
        key = p.stem[9:]
        record = trial.get(store, "forecast", key)
        identity = (record["context"]["group"], record["context"]["event_id"])
        if identity in seen:
            raise ValueError("Repeated event")
        seen.add(identity)
        yield key, identity, record


def monitor(store):
    issued = {k: r for k, _, r in receipts(store)}
    scores = {}
    for p in store.glob("result-*.json"):
        row = trial.get(store, "result", p.stem[7:])
        key = row["source"]["receipt"]
        if key in scores or key not in issued:
            raise ValueError("Duplicate or unmatched result")
        scores[key] = score(issued[key], row["source"], trial.stamp(row["observed"]))
        if scores[key] != row["scores"]:
            raise ValueError("Changed grades")
    report = {
        "frozen": len(issued),
        "settled": len(scores),
        "pending": len(issued) - len(scores),
        "decision": "PASS",
    }
    for name in ("forecast", "previous"):
        valid = [
            v[name] for v in scores.values() if name in v and v[name]["hit"] is not None
        ]
        report[name] = dict(
            graded=len(valid),
            **{
                k: statistics.mean(r[k] for r in valid) if valid else None
                for k in ("p", "hit", "brier")
            },
        )
    comparable = {
        k: v
        for k, v in scores.items()
        if "previous" in v
        and {tuple(r["labels"]) for r in issued[k]["forecast"]["distributions"]}
        == {tuple(r["labels"]) for r in issued[k]["previous"]["distributions"]}
    }
    selected = [
        v
        for v in comparable.values()
        if all(v[n]["hit"] is not None for n in ("forecast", "previous"))
    ]
    report["paired_selected"] = len(selected)
    for metric in ("brier", "hit"):
        report["paired_selected_" + metric + "_delta"] = (
            statistics.mean(
                v["forecast"][metric] - v["previous"][metric] for v in selected
            )
            if selected
            else None
        )
    paired = {
        k: v
        for k, v in comparable.items()
        if all(v[n]["joint_brier"] is not None for n in ("forecast", "previous"))
    }
    report["paired_games"] = len(paired)
    report["paired_weeks"] = len(
        {trial.stamp(issued[k]["frozen"]).isocalendar()[:2] for k in paired}
    )
    report["paired_joint_brier_delta"] = (
        statistics.mean(
            r["forecast"]["joint_brier"] - r["previous"]["joint_brier"]
            for r in paired.values()
        )
        if paired
        else None
    )
    return report


def action(store, command, data):
    if store.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("Private snapshot folder required")
    store.mkdir(exist_ok=True, parents=True)
    lock = store / "writing.lock"
    with lock.open("xb"):
        pass
    try:
        monitor(store)
        if command == "freeze":
            text, ctx = data
            record = prepare(text, ctx, trial.utc())
            if any(
                identity == (ctx["group"], ctx["event_id"])
                for _, identity, _ in receipts(store)
            ):
                raise ValueError("Event already frozen")
            final = trial.utc()
            item = requests.research_plan(text, final)["events"][0]
            if log.check(item, ctx, final) != trial.stamp(record["start"]):
                raise ValueError("Start changed")
            record["frozen"] = final.isoformat()
            return trial.save(store, "forecast", record)
        if command != "settle":
            raise ValueError("Invalid action")
        key = data["receipt"]
        if any(
            trial.get(store, "result", p.stem[7:])["source"]["receipt"] == key
            for p in store.glob("result-*.json")
        ):
            raise ValueError("Already settled")
        now = trial.utc()
        scores = score(trial.get(store, "forecast", key), data, now)
        return trial.save(
            store,
            "result",
            {"observed": now.isoformat(), "source": data, "scores": scores},
        )
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for mode in ("preview", "freeze"):
        stage = sub.add_parser(mode)
        stage.add_argument("request", type=Path)
        stage.add_argument("evidence", type=Path)
    sub.add_parser("settle").add_argument("result", type=Path)
    sub.add_parser("result-template").add_argument("receipt")
    sub.add_parser("monitor")
    args = parser.parse_args()
    if args.command == "monitor":
        output = monitor(STORE)
    elif args.command == "result-template":
        output = result_template(STORE, args.receipt)
    elif args.command == "settle":
        output = action(STORE, "settle", trial.read(args.result))
    else:
        text = args.request.read_text(encoding="utf-8-sig")
        (ctx,) = trial.read(args.evidence)
        output = (
            prepare(text, ctx, trial.utc())
            if args.command == "preview"
            else action(STORE, "freeze", (text, ctx))
        )
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
