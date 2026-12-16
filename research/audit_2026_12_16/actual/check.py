"""Independent checks on saved projection and result files. No model selection."""

import csv
from collections import defaultdict
from hashlib import sha256
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with (ROOT / path).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run():
    hashes = []
    for name in ("forecasts", "pairs", "history_forecasts", "history_pairs"):
        file = ROOT / (name + ".csv")
        hashes.append(
            {"file": file.name, "sha256": sha256(file.read_bytes()).hexdigest()}
        )
        assert not set(read(file)[0]).intersection(
            {"price", "p_normalized", "grade", "market_win", "book"}
        )
    write("forecast_hashes.csv", hashes)
    choices = defaultdict(list)
    for r in read("forecasts.csv") + read("history_forecasts.csv"):
        assert 0 <= float(r["p"]) <= 1 and float(r["p"]) + float(r["push"]) <= 1.0000001
        choices[r["card"]].append(r)
    primary = read("top_two_unique.csv")
    alternative = read("max_joint_unique.csv")
    assert len(primary) == len(alternative) == 284
    for p, q in zip(primary, alternative, strict=True):
        assert p["card"] == q["card"]
        for z in (p, q):
            assert float(z["both_p"]) <= min(float(z["p1"]), float(z["p2"])) + 1e-9
            assert int(z["both"]) == int(z["grade1"] == z["grade2"] == "WIN")
        best = max(
            float(a["p"]) + float(b["p"])
            for a in choices[p["card"]]
            for b in choices[p["card"]]
            if a["label"] != b["label"] and a["metric"] != b["metric"]
        )
        assert isclose(float(p["p1"]) + float(p["p2"]), best)
        assert float(q["both_p"]) + 1e-10 >= float(p["both_p"])
    assert len(read("index.csv")) == 849
    assert len(read("history_coverage.csv")) == 716
    groups = defaultdict(list)
    for r in read("market/paired.csv"):
        if r["timing"] == "UNTIMED_COMPARISON" and float(r["p_normalized"]) > 0.5000001:
            groups[r["fixture_id"], r["book"]].append(r)
    results = {r["card"]: r for r in primary}
    comparisons = []
    for (card, book), sides in groups.items():
        if len(sides) != 2:
            continue
        assert len({r["family"] for r in sides}) == 2
        comparisons.append(
            {
                "fixture_id": card,
                "book": book,
                "market_both": int(all(x["grade"] == "WIN" for x in sides)),
                "projection_both": results[card]["both"],
                "timing": "UNTIMED_COMPARISON",
            }
        )
    write("same_book.csv", comparisons)
    print(
        len(comparisons),
        len({r["fixture_id"] for r in comparisons}),
        sum(r["market_both"] for r in comparisons),
        sum(int(r["projection_both"]) for r in comparisons),
    )


if __name__ == "__main__":
    run()
