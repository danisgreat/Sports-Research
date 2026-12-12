"""Portable, data-only CSV fitted parameters. No code execution or private training data required."""

import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "research/training_releases/models_2026_12_12"
FORM = BASE / "form"
SPORT = BASE / "sport"
HEADER = ["parent", "key", "type", *[f"value{i + 1}" for i in range(8)]]


def encode(blob):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(HEADER)
    serial = 0

    def visit(parent, key, obj):
        nonlocal serial
        index = serial
        serial += 1
        kind = type(obj).__name__
        values = []
        if isinstance(obj, list) and 0 < len(obj) <= 8 and all(type(v) in (int, float) for v in obj):
            kind = "numbers"
            values = obj
        elif not isinstance(obj, (list, dict)):
            values = [obj]
        writer.writerow([parent, key, kind, *values, *([""] * (8 - len(values)))])
        if kind in ("list", "dict"):
            for k, v in enumerate(obj) if kind == "list" else obj.items():
                visit(index, k, v)

    visit(-1, "", blob)
    return buffer.getvalue().encode("utf8")


def decode(raw):
    rows = csv.reader(io.StringIO(raw.decode("utf8"), newline=""))
    if next(rows) != HEADER:
        raise ValueError("Invalid model header")
    nodes = []
    for parent, key, kind, *values in rows:
        v = values[0]
        if kind == "numbers":
            obj = [float(x) if any(c in x for c in ".eE") else int(x) for x in values if x]
        elif kind == "dict":
            obj = {}
        elif kind == "list":
            obj = []
        elif kind == "NoneType":
            obj = None
        elif kind == "bool":
            obj = v == "True"
        else:
            obj = {"int": int, "float": float, "str": str}[kind](v)
        if nodes:
            target = nodes[int(parent)]
            if isinstance(target, list):
                target.append(obj)
            else:
                target[key] = obj
        nodes.append(obj)
    return nodes[0]


def inventory(folder):
    with (folder / "FILES.csv").open(encoding="utf8", newline="") as stream:
        return {row["model"]: row["sha256"] for row in csv.DictReader(stream)}


def checked(folder, name, hashes):
    if name not in hashes or Path(name).name != name:
        raise ValueError(f"No portable fit for {name}. Private fits require an explicit local --folder.")
    raw = (folder / (name + ".csv")).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != hashes[name]:
        raise ValueError(f"Changed portable model {name}")
    return raw


def read(folder, name):
    return decode(checked(folder, Path(name).stem, inventory(folder)))


def verify(folder):
    hashes = inventory(folder)
    if not hashes:
        raise ValueError("Empty snapshot")
    for name in hashes:
        checked(folder, name, hashes)
    return {"verified": True, "scope": "portable fitted files", "files": len(hashes), "status": "RESEARCH_ONLY"}


def export(source, folder, names):
    """Allow-list models, check exact reconstruction, and record LF-normalised hashes."""
    folder.mkdir(parents=True, exist_ok=False)
    with (folder / "FILES.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["model", "sha256"])
        for name in names:
            if name == "afl" or Path(name).name != name:
                raise ValueError(name)
            obj = json.loads((source / (name + ".json")).read_text(encoding="utf8"))
            raw = encode(obj)
            if decode(raw) != obj:
                raise ValueError(f"Changed values on export: {name}")
            (folder / (name + ".csv")).write_bytes(raw)
            writer.writerow([name, hashlib.sha256(raw).hexdigest()])
    return verify(folder)
