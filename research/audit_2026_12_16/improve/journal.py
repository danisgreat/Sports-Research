"""Local prospective receipts. Keep each head externally to detect tail removal."""

import argparse
import hashlib
import json
import math
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT = Path.home() / "sports_private_data/audit_20261216/prospective.jsonl"
GENESIS = "0" * 64
FIELDS = "card lane group a b date start lines"
PICKS = "label1 side1 pick1 label2 side2 pick2 both_p"
MODELS = ("published", "competition", "blend", "source-refresh")


def check(cond, msg):
    if not cond:
        raise ValueError(msg)


def exact(obj, names):
    check(type(obj) is dict and obj.keys() == set(names.split()), f"Expected {names}")


def strings(*items):
    check(
        all(
            isinstance(s, str)
            and s.strip()
            and s.isprintable()
            and not re.search(r"(?i)\b(?:odds|price|bookmaker)\b|@|\d+\.\d{2,}", s)
            for s in items
        ),
        "Invalid or priced field",
    )


def instant(text):
    check(isinstance(text, str) and "T" in text, "Expected ISO timestamp")
    dt = datetime.fromisoformat(text)
    check(dt.utcoffset() is not None, "Offset required")
    return dt


def now():
    return datetime.now(timezone.utc)


def validate(data, issued):
    exact(data, FIELDS)
    strings(*(data[k] for k in ["card", "lane", "group", "a", "b"]))
    start = instant(data["start"])
    check(
        issued < start
        and start.date().isoformat() == data["date"]
        and date.fromisoformat(data["date"]) > date(2026, 12, 15),
        "Require pre-start issue and future event after training cutoff",
    )
    check(data["a"].strip().casefold() != data["b"].strip().casefold(), "Repeated team")
    lines = data["lines"]
    check(type(lines) is list and len(lines) >= 2, "Missing lines")
    seen = {}
    for row in lines:
        check(type(row) is list and len(row) == 5, "Invalid line")
        label, metric, side, line, txt = row
        strings(label, metric, side, txt)
        check(
            metric
            in (
                "MARGIN",
                "TOTAL",
                "HALF",
                "CORNERS",
                "SIX",
                "Q1",
                "MATCH",
                "NO_DRAW",
                "BTTS",
                "EARLY",
                "FIVE",
                "HOME_TOTAL",
                "AWAY_TOTAL",
            )
            and side in (("HOME", "AWAY") if metric == "MARGIN" else ("OVER", "UNDER")),
            "Invalid market",
        )
        check(
            type(line) in (int, float) and math.isfinite(line) and line * 2 % 1 == 0,
            "Invalid threshold",
        )
        check((label, side) not in seen, "Repeated side")
        seen[label, side] = (txt, metric)
    return seen


def predict(data, model="published"):
    args = (
        data["card"],
        "PROSPECTIVE",
        *(data[k] for k in ["lane", "group", "a", "b", "date", "lines"]),
    )
    if model in {"competition", "blend"}:
        from functools import partial

        from . import revised

        choose = partial(revised.choose, model=model)
        forecast = partial(revised.forecast, model=model)
    elif model == "source-refresh":
        from ..source_refresh.forecast import choose, forecast
    else:
        from .joint import choose
        from .replay import forecast
    _, pairs = forecast(*args)
    result = choose(pairs)
    check(bool(result), "No available pair")
    return {k: float(result[k]) if k == "both_p" else result[k] for k in PICKS.split()}


def encode(x):
    return json.dumps(
        x, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(x):
    return hashlib.sha256(encode(x)).hexdigest()


def accept(entry, forecasts, graded):
    fields = "kind recorded_at previous data"
    if entry["kind"] == "freeze":
        fields += " selected"
        if "model" in entry:
            check(
                entry["model"] in {f"{m}-2026-12-15" for m in MODELS[1:]},
                "Unknown model",
            )
            fields += " model"
    exact(entry, fields)
    issued = instant(entry["recorded_at"])
    d = entry["data"]
    card = d["card"]
    if entry["kind"] == "freeze":
        seen = validate(d, issued)
        check(card not in forecasts, "Already issued")
        s = entry["selected"]
        exact(s, PICKS)
        metrics = set()
        for i in ("1", "2"):
            row = seen.get((s["label" + i], s["side" + i]))
            check(row and row[0] == s["pick" + i], "Unknown pick")
            metrics.add(row[1])
        check(
            len(metrics) == 2
            and s["label1"] != s["label2"]
            and type(s["both_p"]) in (float, int)
            and 0 <= s["both_p"] <= 1,
            "Invalid selection",
        )
        forecasts[card] = entry
        return
    check(
        entry["kind"] == "grade" and card in forecasts and card not in graded,
        "No ungraded card",
    )
    exact(d, "card forecast_sha256 final_at source grades")
    f = forecasts[card]
    check(digest(f) == d["forecast_sha256"], "Receipt mismatch")
    check(
        instant(f["data"]["start"]) < instant(d["final_at"]) <= issued,
        "Invalid final time",
    )
    url = urlsplit(d["source"])
    check(
        url.scheme == "https" and url.hostname and not url.username,
        "Result source required",
    )
    check(type(d["grades"]) is list and len(d["grades"]) == 2, "Expected two grades")
    for i, g in zip(("1", "2"), d["grades"], strict=True):
        exact(g, "label side grade")
        check(
            g["grade"] in ("WIN", "LOSS", "PUSH", "VOID")
            and all(g[k] == f["selected"][k + i] for k in ("label", "side")),
            "Incorrect grade or selection",
        )
    graded.add(card)


def read(path):
    head = GENESIS
    forecasts = {}
    graded = set()
    if path.exists():
        with path.open("rb") as stream:
            for raw in stream:
                entry = json.loads(raw)
                check(
                    encode(entry) + b"\n" == raw and entry["previous"] == head,
                    "Broken chain",
                )
                accept(entry, forecasts, graded)
                head = digest(entry)
    return head, forecasts, graded


def verify(path=DEFAULT, expected_head=None):
    head, forecasts, graded = read(Path(path))
    check(expected_head is None or expected_head == head, "Head mismatch")
    return {"head": head, "issued": len(forecasts), "graded": len(graded)}


def append(kind, data, path, expected_head, *, model="published"):
    check(
        model == "published" or (model in MODELS[1:] and kind == "freeze"),
        "Unknown model or use outside freeze",
    )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_name(path.name + ".lock")
    with lock.open("xb"):
        pass
    try:
        head, forecasts, graded = read(path)
        check(expected_head is None or head == expected_head, "Head mismatch")
        entry = {"kind": kind, "data": data, "previous": head}
        if kind == "freeze":
            validate(data, now())
            check(data["card"] not in forecasts, "Already issued")
            clean = json.loads(encode(data))
            if model != "published":
                entry["model"] = f"{model}-2026-12-15"
                entry["selected"] = predict(clean, model)
            else:
                entry["selected"] = predict(clean)
        entry["recorded_at"] = now().isoformat()
        accept(entry, forecasts, graded)
        receipt = digest(entry)
        raw = encode(entry) + b"\n"
        with path.open("ab", buffering=0) as stream:
            if kind == "freeze":
                check(now() < instant(data["start"]), "Start passed")
            check(stream.write(raw) == len(raw), "Incomplete write")
            os.fsync(stream.fileno())
        verify(path, receipt)
        return dict(head=receipt, **entry)
    finally:
        lock.unlink()


def freeze(data, path=DEFAULT, expected_head=None, *, model="published"):
    return append("freeze", data, path, expected_head, model=model)


def grade(data, path=DEFAULT, expected_head=None):
    return append("grade", data, path, expected_head)


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Repeated JSON key")
    return obj


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["freeze", "grade", "verify"])
    p.add_argument("input", nargs="?", type=Path)
    p.add_argument("--path", type=Path, default=DEFAULT)
    p.add_argument("--expected-head")
    p.add_argument("--model", choices=MODELS, default="published")
    a = p.parse_args()
    if a.action == "verify":
        check(a.input is None and a.model == "published", "Unexpected input")
        result = verify(a.path, a.expected_head)
    else:
        check(a.input is not None, "Missing input file")
        result = append(
            a.action,
            json.loads(a.input.read_bytes(), object_pairs_hook=unique),
            a.path,
            a.expected_head,
            model=a.model,
        )
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
