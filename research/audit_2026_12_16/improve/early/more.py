"""Resolve previously unmatched early non-cricket schedules. Read only identity fields."""

import csv
import subprocess
from functools import lru_cache
from pathlib import Path

import pyarrow.parquet as pq

D = Path(__file__).resolve().parent
ROOT = D.parents[3]
M = Path.home() / "sports_private_data/audit_20261216/gaps/models"
SHA = "3fbf0c981b40a1d0e3ffff9725dcc8e383ff05fa"


def read(p, delimiter=","):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delimiter))


def write(p, rows):
    with p.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


@lru_cache(None)
def original(ref):
    if ref.startswith("combined"):
        path = (
            "prediction logs/PREDICTION_LOG_COMBINED"
            + ("_2" if ref == "combined2" else "")
            + ".md"
        )
        return path, (ROOT / path).read_text(encoding="utf-8-sig").splitlines()
    path = (
        SHA
        + ":archive/mini_logs/PREDICTION_MINI_"
        + ("RUNNING_LOG_" if ref.startswith("P") else "")
        + ref
        + ".md"
    )
    return "git:" + path, subprocess.check_output(
        ["git", "show", path], cwd=ROOT
    ).decode("utf-8-sig").splitlines()


@lru_cache(None)
def identities(lane):
    return pq.read_table(
        M / f"{lane}_observations.parquet",
        columns=["group", "a", "b", "date", "game_id"],
        filters=[("date", ">=", "2026-07-01"), ("date", "<=", "2026-09-30")],
    ).to_pylist()


scope = {
    x["card"]: x["competition"]
    for x in read(D / "status.csv")
    if x["basis"] == "NO_VERIFIED_MODEL_LINK"
    and not x["competition"].startswith("Cricket/")
}
entries = []
for x in read(D / "more_inputs.txt", "|"):
    n = int(x["n"])
    card = f"P-{n:03}"
    g = scope[card]
    basis = x["basis"]
    lane = x["lane"]
    a, b = x["a"], x["b"]
    date = "2026-" + x["md"][:2] + "-" + x["md"][2:]
    path, lines = original(x["ref"])
    line = int(x["line"])
    heading = lines[line - 1]
    local = n - 1 if n in (139, 143, 144, 147, 154, 161) else n
    assert f"P-{local:03}" in heading, (card, heading)
    if n == 188:
        assert "Game 2 of a separate-admission" in "\n".join(lines[line : line + 15])
    if n == 265:
        assert "Leagues Cup" in heading
        g = "Soccer/Leagues Cup"
    if n == 195:
        g = "Soccer/Belgian Pro League"
    if lane == "tennis":
        if n in (110, 133, 136):
            g = "Tennis/ATP Tour"
        g += "|3|" + ("Clay" if n in (71, 72, 119) else "Hard")
    hits = [
        r
        for r in identities(lane)
        if r["date"] == date and {r["a"], r["b"]} == {a, b} and r["group"] == g
    ]
    if n == 188:
        assert {r["game_id"].split("-")[-1] for r in hits} == {"1", "2"}
        hits = [r for r in hits if r["game_id"].endswith("-2")]
    assert len(hits) == int(n in (188, 265)), (card, hits)
    gid = hits[0]["game_id"] if hits else ""
    entries.append(
        {
            "card": card,
            "lane": lane,
            "group": g,
            "a": a,
            "b": b,
            "date": date,
            "game_id": gid,
            "source": f"{path}:{line}",
            "basis": basis,
        }
    )
assert len(entries) == len(scope) == 44 and set(scope) == {r["card"] for r in entries}
write(D / "more_status.csv", entries)
write(D / "more.csv", [r for r in entries if not r["basis"].startswith("HOLD_")])
