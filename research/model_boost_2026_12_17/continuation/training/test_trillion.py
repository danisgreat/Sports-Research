"""Synthetic checks use only temporary paths. Production reports are read-only."""

import csv
import json
from collections import Counter

import pytest

from research.model_boost_2026_12_17.continuation.training import trillion as tr

HEADER = (
    "game_key,sport,date,first,second,p_either,p_both,calibrated_either,calibrated_both"
)
DATA = [
    "K3,Soccer,2026-11-10,10,11,0.70,0.3,0.9,0.6",
    "K1,Soccer,2026-11-10,12,13,0.70,0.3,1,0",
    "K2,Tennis,2026-11-11,20,21,0.70,0.3,0.50,0.50",
]


def predictions(rows):
    return ("\n".join([HEADER, *rows]) + "\n").encode("utf8")


def readback(root):
    report = json.loads((root / "trillion.json").read_bytes())
    assert report["predictions_sha256"] == tr.sha(
        (root / "predictions.csv").read_bytes()
    )
    assert report["simulation_sha256"] == tr.sha((root / "trillion.csv").read_bytes())
    with (root / "trillion.csv").open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    source = tr.load((root / "predictions.csv").read_bytes())
    assert len(rows) == len(source) == report["all"]["games"]
    assert len({r["stream_sha256"] for r in rows}) == len(rows)
    counts = Counter()
    q, r = divmod(10**12, len(rows))
    for i, (row, expected) in enumerate(zip(rows, source, strict=True)):
        assert row["stream_sha256"] == tr.stream_id(expected)
        assert all(row[k] == expected[k] for k in tr.IDS)
        assert all(float(row[k]) == expected[k] for k in tr.PROBS)
        n = int(row["trials"])
        assert n == q + int(i < r)
        counts[row["sport"]] += n
        check = {**expected, "trials": n, **{k: int(row[k]) for k in tr.OUTCOMES}}
        tr.validate(check)
        for k in tr.OUTCOMES:
            for prefix in ("simulated_", "target_", "abs_error_", "mc_se_"):
                assert float(row[prefix + k]) == check[prefix + k]
    assert sum(counts.values()) == report["all"]["trials"] == 10**12
    assert counts == {k: g["trials"] for k, g in report["sports"].items()}
    for k in tr.OUTCOMES:
        assert sum(int(row[k]) for row in rows) == report["all"][k]["count"]
    return rows


def test_seeded_multinomial_and_allocation(tmp_path):
    p = tmp_path / "predictions.csv"
    p.write_bytes(predictions(DATA))
    tr.run(tmp_path)
    a, b, c = readback(tmp_path)
    assert a["one"] == a["trials"] and int(b["one"]) == 0
    assert abs(float(c["simulated_both"]) - 0.6) < 1e-5
    assert abs(float(c["simulated_either"]) - 0.9) < 1e-5
    p.write_bytes(predictions(reversed(DATA)))
    tr.run(tmp_path)
    assert [a, b, c] == readback(tmp_path)


@pytest.mark.parametrize(("either", "both"), [(1, 1), (1, 0), (0, 0)])
def test_degenerate(either, both):
    row = tr.load(predictions(DATA))[0]
    row.update(calibrated_either=either, calibrated_both=both)
    result = tr.sample(row, tr.TRIALS)
    assert result["both"] == tr.TRIALS * both
    assert result["either"] == tr.TRIALS * either
    result["one"] += 1
    with pytest.raises(ValueError):
        tr.validate(result)


@pytest.mark.parametrize(
    "rows",
    [
        [],
        DATA + DATA[:1],
        [DATA[0].replace("10,11", "11,11")],
        [DATA[0].replace("0.9,0.6", "0.3,0.7")],
        [DATA[0].replace("0.9,0.6", "NaN,0")],
        [DATA[0].replace("0.70,0.3", "0.2,0.4")],
        [DATA[0].replace("0.9,0.6", "1.1,0")],
        [DATA[0].replace("0.9,0.6", "1,-0.1")],
    ],
)
def test_rejections(rows):
    with pytest.raises(ValueError):
        tr.load(predictions(rows))


def test_saved_output_if_available():
    if not (tr.ROOT / "trillion.json").exists():
        pytest.skip("Awaiting final training predictions and simulation")
    readback(tr.ROOT)
