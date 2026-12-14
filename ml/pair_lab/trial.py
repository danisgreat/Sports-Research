"""Private research-only comparison. No live ledger, markets, or publication writes."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from ml.sport_models import engine, forecast, requests
from ml.sport_models.data import PRIVATE, ROOT, games

from . import adaptive, context, policy
from .fit_conditional import REPORT

STORE = PRIVATE / "models/prospective-20261213"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return json.dumps(
        data, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def utc():
    return datetime.now(timezone.utc)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def stamp(value):
    t = datetime.fromisoformat(value)
    if t.tzinfo is None:
        raise ValueError("Timezone required")
    return t


def source(row, now):
    url = urlsplit(row["source"])
    if (
        url.scheme not in ("http", "https")
        or not url.hostname
        or not stamp(row["published"]) <= stamp(row["observed"]) <= now
    ):
        raise ValueError("Invalid evidence URL or timing")
    return url.hostname.lower().removeprefix("www.")


def corroboration(evidence, now):
    counts = {}
    for name, row in evidence.items():
        domains = {source(row, now)}
        for extra in row.get("corroboration", []):
            if extra["value"] != row["value"] or extra["status"] != "CONFIRMED":
                raise ValueError("Conflicting evidence")
            domains.add(source(extra, now))
        counts[name] = len(domains)
    return counts


def estimate(item, ctx, now):
    if "study" not in item or item.get("evidence_gaps"):
        return {
            "status": "PASS",
            "reason": item.get("reason") or item.get("evidence_gaps") or item["status"],
        }
    d = item["study"]
    g = item["game"]
    s = g["sport"].lower().replace(" ", "_")
    if s == "australian_rules":
        s = "afl"
    domains = corroboration(ctx["evidence"], now)
    if not ctx.get("event_id") or ctx.get("neutral") != g["neutral"]:
        raise ValueError("Verify fixture ID and neutral status")
    binding = [ctx["group"], ctx["first"], ctx["second"], ctx["event_id"]]
    if ctx["evidence"]["fixture"].get("binding") != binding:
        raise ValueError(
            "Fixture confirmation must bind group, both resolved IDs and event ID"
        )
    signed = [
        [r["label"], r["side"], r["line"], r["period"], r["endpoint"], r["action"]]
        for r in item["contracts"]
    ]
    if ctx["evidence"]["settlement"].get("binding") != signed:
        raise ValueError("Settlement confirmation must match every supplied side")
    contracts = item["contracts"]
    if s == "cricket":
        contracts = [
            dict(
                r,
                period="SIX"
                if r["endpoint"] == "END_OF_COMPLETED_OVER_6"
                else "TWENTY",
            )
            for r in contracts
        ]
    meta, pool, q, alpha, parts = adaptive.predict(
        s,
        d["group"],
        d["first"],
        d["second"],
        datetime.fromisoformat(d["date"]).date(),
        ctx["neutral"],
    )
    baseline = policy.evaluate(pool, parts["ridge"], alpha, contracts)
    # Frozen adaptive selection uses the same ranking as the historical evaluation.
    forecasted = policy.evaluate(pool, q, alpha, contracts, alternatives=parts)
    if not forecasted["candidates"]:
        raise ValueError("No valid pair")
    result = {
        "status": "SHADOW_ONLY",
        "decision": "PASS",
        "domain_counts": domains,
        "base": baseline,
        "adaptive": forecasted,
        "projections": parts,
        "ensemble": q.tolist(),
        "meta": meta,
        "artifacts": {
            "projection": games.digest(adaptive.FOLDER / s / "hashes.json"),
            "conditional": games.digest(REPORT / "manifest.csv"),
            "context": games.digest(context.ROOT / "hashes.json"),
            "code": {
                f.name: games.digest(f) for f in Path(__file__).parent.glob("*.py")
            },
        },
    }
    if ctx.get("scenarios"):
        for scenario in ctx["scenarios"]:
            source(scenario, now)
            if not scenario.get("basis"):
                raise ValueError("Describe the scenario assumptions")
        scenarios = context.scenarios(s, d["group"], ctx["scenarios"])
        result["sensitivity"] = policy.evaluate(
            pool, q, alpha, contracts, scenarios=scenarios
        )
        result["assumptions"] = scenarios
    return result


def template(text):
    rows = requests.context_template(text)
    for ctx, item in zip(rows, requests.research_plan(text)["events"], strict=True):
        if "game" not in item:
            continue
        ctx["event_id"] = ""
        ctx["evidence"]["fixture"]["binding"] = ["", ctx["first"], ctx["second"], ""]
        ctx["evidence"]["settlement"]["binding"] = [
            [r["label"], r["side"], r["line"], r["period"], r["endpoint"], r["action"]]
            for r in item["contracts"]
        ]
    return rows


def save(store, kind, record):
    if store.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("Keep private snapshots outside the repository")
    store.mkdir(exist_ok=True, parents=True)
    raw = encode(record)
    path = store / (kind + "-" + digest(raw) + ".json")
    with path.open("xb") as fp:
        fp.write(raw)
    return path.stem.split("-")[1]


def get(store, kind, key):
    if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
        raise ValueError("Invalid receipt")
    raw = (store / (kind + "-" + key + ".json")).read_bytes()
    if digest(raw) != key:
        raise ValueError("Snapshot digest mismatch")
    return json.loads(raw)


def freeze(text, contexts, store=STORE):
    forecast.verify(engine.DEFAULT)
    cutoff = utc()
    _, _, _, past = history(store, cutoff)
    events = requests.process(text, contexts, engine.DEFAULT, cutoff, conditional=True)
    output = []
    for item, ctx in zip(events, contexts, strict=True):
        try:
            estimate_record = estimate(item, ctx, cutoff)
            if estimate_record["status"] == "SHADOW_ONLY":
                estimate_record["calibration"] = online(past, ctx, estimate_record)
        except (KeyError, ValueError, TypeError, OSError) as exc:
            estimate_record = {"status": "PASS", "reason": str(exc)}
        final = utc()
        if "game" in item and (
            final >= stamp(item["game"]["scheduled_start"])
            or (
                estimate_record["status"] == "SHADOW_ONLY"
                and requests.evidence_gaps(item, ctx, final)
            )
        ):
            estimate_record = {
                "status": "PASS",
                "reason": "Start passed or pregame evidence expired",
            }
        data = {
            "request": item["request"],
            "game": item.get("game"),
            "contracts": item.get("contracts", []),
            "context": ctx,
            "cutoff": cutoff.isoformat(),
            "frozen": final.isoformat(),
            "forecast": estimate_record,
        }
        key = save(store, "forecast", data)
        output.append(dict(receipt=key, **estimate_record))
    return output


def score(record, result, now):
    if record["forecast"]["status"] != "SHADOW_ONLY":
        raise ValueError("No forecast")
    if result["event_id"] != record["context"]["event_id"]:
        raise ValueError("Fixture mismatch")
    if not result.get("start_evidence"):
        raise ValueError("Provide the observed start evidence")
    source(result, now)
    source(result["start_evidence"], now)
    start = stamp(result["actual_start"])
    if not (
        stamp(record["frozen"]) < start <= stamp(result["published"])
        and start <= stamp(result["start_evidence"]["observed"])
    ):
        raise ValueError("Cannot verify pre-start prediction or final result timing")
    keys = {(r["label"], r["side"]) for r in record["contracts"]}
    grades = {(r["label"], r["side"]): r["grade"] for r in result["grades"]}
    if (
        set(grades) != keys
        or len(grades) != len(result["grades"])
        or not set(grades.values()) <= {"WIN", "LOSS", "PUSH", "VOID"}
    ):
        raise ValueError("Supply a single verified grade for each original side")
    # A line with genuinely opposite signs has complementary settlements.
    for row in record["contracts"]:
        if row["side"] not in ("HOME", "OVER"):
            continue
        opposite = "AWAY" if row["side"] == "HOME" else "UNDER"
        others = [
            r
            for r in record["contracts"]
            if r["side"] == opposite and r["label"] == row["label"]
        ]
        if len(others) != 1:
            continue
        if row.get("family") == "HANDICAP" and float(row["line"]) != -float(
            others[0]["line"]
        ):
            continue
        pair = (grades[row["label"], row["side"]], grades[row["label"], opposite])
        if pair not in (
            ("WIN", "LOSS"),
            ("LOSS", "WIN"),
            ("PUSH", "PUSH"),
            ("VOID", "VOID"),
        ):
            raise ValueError("Conflicting opposite grades")
    rows = []
    for family in ("base", "adaptive", "sensitivity"):
        candidate = record["forecast"].get(family)
        if not candidate:
            continue
        for i, c in enumerate(candidate["candidates"]):
            pair = [grades[tuple(k)] for k in c["pair"]]
            observed = None if "VOID" in pair else int(pair == ["WIN", "WIN"])
            for name in (
                ("release", "conditional", "robust", "worst_case")
                if family == "base"
                else ("expected",)
            ):
                if candidate["choices"][name] != i:
                    continue
                p = c["release"] if name == "release" else c["both_win"]
                rows.append(
                    {
                        "policy": name if family == "base" else family,
                        "p": p,
                        "pair": c["pair"],
                        "grades": pair,
                        "hit": observed,
                        "brier": None if observed is None else (p - observed) ** 2,
                        "screen": candidate["screen_only"]
                        if name == "expected"
                        else None,
                    }
                )
    calibration = record["forecast"].get("calibration", {})
    if "p" in calibration:
        adaptive_row = next(r for r in rows if r["policy"] == "adaptive")
        prob = calibration["p"]
        hit = adaptive_row["hit"]
        rows.append(
            {
                **adaptive_row,
                "policy": "adaptive_shrink",
                "p": prob,
                "screen": None,
                "brier": None if hit is None else (hit - prob) ** 2,
            }
        )
    return rows


def settle(store, result):
    key = result["receipt"]
    record = get(store, "forecast", key)
    now = utc()
    rows = score(record, result, now)
    if any(
        get(store, "result", p.stem.split("-")[1])["receipt"] == key
        for p in store.glob("result-*.json")
    ):
        raise ValueError("Already graded")
    return save(
        store,
        "result",
        {"receipt": key, "observed": now.isoformat(), "source": result, "rows": rows},
    )


def history(store, cutoff):
    snapshots = {
        p.stem[9:]: get(store, "forecast", p.stem[9:])
        for p in store.glob("forecast-*.json")
    }
    settled = {}
    for p in store.glob("result-*.json"):
        row = get(store, "result", p.stem[7:])
        if stamp(row["observed"]) > cutoff:
            continue
        key = row["receipt"]
        if key not in snapshots or key in settled:
            raise ValueError("Orphan or duplicate result")
        recalculated = score(snapshots[key], row["source"], stamp(row["observed"]))
        if recalculated != row["rows"]:
            raise ValueError("Grades differ")
        settled[key] = row["rows"]
    seen = set()
    rows = []
    # The first eligible snapshot fixes each event's evaluation, including pending outcomes.
    for key, r in sorted(snapshots.items(), key=lambda item: item[1]["frozen"]):
        if stamp(r["frozen"]) > cutoff or r["forecast"]["status"] != "SHADOW_ONLY":
            continue
        event = (r["context"]["group"], r["context"]["event_id"])
        if event in seen:
            continue
        seen.add(event)
        for row in settled.get(key, []):
            rows.append(
                dict(
                    sport=r["game"]["sport"],
                    group=event[0],
                    event=event[1],
                    receipt=key,
                    version=r["forecast"].get("artifacts", {}).get("projection"),
                    **row,
                )
            )
    return snapshots, settled, seen, rows


def online(rows, ctx, forecast_record):
    # Only earlier, final, non-void, same-version projections inform this separate shadow estimate.
    old = [
        r
        for r in rows
        if r["group"] == ctx["group"]
        and r["event"] != ctx["event_id"]
        and r["version"] == forecast_record["artifacts"]["projection"]
        and r["policy"] == "adaptive"
        and r["hit"] is not None
    ]
    info = {"n": len(old), "receipts": [r["receipt"] for r in old]}
    if len(old) >= 10:
        obj = forecast_record["adaptive"]
        raw = obj["candidates"][obj["choices"]["expected"]]["both_win"]
        info["p"] = (20 * raw + sum(r["hit"] for r in old)) / (20 + len(old))
    return info


def monitor(store):
    import pandas as pd

    snapshots, settled, seen, rows = history(store, utc())
    report = []
    breakdown = []
    if rows:
        for name, g in pd.DataFrame(rows).groupby("policy"):
            clean = g.dropna(subset=["hit"])
            for (sport, group), part in clean.groupby(["sport", "group"]):
                breakdown.append(
                    {
                        "policy": name,
                        "sport": sport,
                        "group": group,
                        "games": len(part),
                        "both": int(part.hit.sum()),
                        "brier": part.brier.mean(),
                        "predicted": part.p.mean(),
                        "observed": part.hit.mean(),
                    }
                )
            if len(clean):
                report.append(
                    {
                        "policy": name,
                        "graded": len(clean),
                        "voids": len(g) - len(clean),
                        "both_rate": clean.hit.mean(),
                        "predicted": clean.p.mean(),
                        "brier": clean.brier.mean(),
                        "recent_brier": clean.tail(50).brier.mean(),
                        "calibration_gap": clean.p.mean() - clean.hit.mean(),
                        "both_wins": int(clean.hit.sum()),
                        "pushes": int(clean.grades.map(lambda x: "PUSH" in x).sum()),
                        "prior_50_brier": clean.iloc[-100:-50].brier.mean()
                        if len(clean) >= 100
                        else None,
                        "screened": int(clean.screen.eq(True).sum()),
                    }
                )
    return {
        "requests": len(snapshots),
        "passed": sum(r["forecast"]["status"] == "PASS" for r in snapshots.values()),
        "eligible_events": len(seen),
        "settled_records": len(settled),
        "policies": report,
        "competitions": breakdown,
        "promotion": "MANUAL_REVIEW_ONLY",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--store", type=Path, default=STORE)
    sub = p.add_subparsers(dest="action", required=True)
    for a in ["template", "freeze", "settle", "monitor"]:
        parser = sub.add_parser(a)
        if a != "monitor":
            parser.add_argument("file", type=Path)
        if a == "freeze":
            parser.add_argument("context", type=Path)
    args = p.parse_args()
    if args.action == "monitor":
        return monitor(args.store)
    if args.action == "settle":
        return settle(args.store, read(args.file))
    text = args.file.read_text(encoding="utf-8-sig")
    if args.action == "template":
        return template(text)
    return freeze(text, read(args.context), args.store)


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, allow_nan=False))
