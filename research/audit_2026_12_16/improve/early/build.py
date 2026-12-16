import csv
from pathlib import Path

import pyarrow.parquet as pq

D = Path(__file__).resolve().parent
A = D.parents[1]
M = Path.home() / "sports_private_data/audit_20261216/gaps/models"


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(p, rows):
    with p.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


cards = {x["card"]: x for x in read(A / "actual/history/lines.csv")}
rows = []
for f in M.glob("*_observations.parquet"):
    lane = f.name.split("_observations")[0]
    if lane == "corners":
        continue
    fr = pq.read_table(
        f,
        columns=["group", "a", "b", "date", "game_id"],
        filters=[("date", ">=", "2026-07-01"), ("date", "<=", "2026-09-30")],
    ).to_pylist()
    for x in fr:
        rows.append(dict(lane=lane, **x))
attempted = [
    x["card"]
    for x in read(A / "actual/history_coverage.csv")
    if x["card"] <= "P-350" and x["reason"] == "NO_UNIQUE_MODEL_JOIN"
]
if not (D / "scope.txt").exists():
    (D / "scope.txt").write_text("\n".join(attempted) + "\n")
attempted = (D / "scope.txt").read_text().splitlines()
assert len(set(attempted)) == 200
joins = {}


def identify(spec):
    n, md, pair = spec.split(" ", 2)
    key = f"P-{int(n):03}"
    assert key in attempted and key not in joins
    src = cards[key]["source"]
    n = int(n)
    archive = "git:3fbf0c981b40a1d0e3ffff9725dcc8e383ff05fa:archive/mini_logs/PREDICTION_MINI_"
    for lo, hi, file in [
        (217, 237, "RUNNING_LOG_P238"),
        (244, 244, "LOG_7"),
        (250, 262, "LOG_8"),
        (273, 273, "LOG_10_P272_P279"),
        (318, 325, "RUNNING_LOG_P332"),
        (268, 268, "LOG_9_P268_P271_PENDING"),
        (276, 279, "LOG_10_P272_P279"),
        (294, 317, "RUNNING_LOG_P317"),
        (327, 331, "RUNNING_LOG_P332"),
        (333, 344, "RUNNING_LOG_P344_RETROSPECTIVE_UPDATED"),
        (345, 349, "RUNNING_LOG_P357_RETROSPECTIVE_SETTLED_2026-09-10"),
    ]:
        if lo <= n <= hi:
            src = archive + file + ".md#" + key
    if n <= 207:
        src = "prediction logs/PREDICTION_LOG_COMBINED.md#" + key
    if n == 216:
        src = archive + "LOG_6.md#" + key
    if n in {281, 282, 283}:
        src = "prediction logs/PREDICTION_LOG_COMBINED_2.md#" + key
    return key, cards[key]["competition"], "2026-" + md[:2] + "-" + md[2:], pair, src


for spec in (D / "keys.txt").read_text(encoding="utf-8-sig").splitlines():
    k, c, d, pair, src = identify(spec)
    a, b = pair.split()
    if c == "Cricket/Namibia T20I Tri-Series":
        c = "Cricket/Men's T20I"
    if c == "Cricket/Women's T20 Asia Cup":
        c = "Cricket/Women's T20I"
    hits = [
        r
        for r in rows
        if r["group"] == c and r["date"] == d and a in r["a"] and b in r["b"]
    ]
    assert len(hits) == 1, (k, hits)
    joins[k] = dict(
        card=k,
        **hits[0],
        source=src,
        basis="ORDER_CONFLICT_TOTAL_ONLY"
        if k == "P-228"
        else "REVIEWED_DATE_PARTICIPANTS_OBSERVATION",
    )
for spec in (D / "fixtures.txt").read_text(encoding="utf-8-sig").splitlines():
    k, c, d, pair, src = identify(spec)
    a, b = pair.split("|")
    assert not any(
        r["group"] == c and r["date"] == d and {a, b} == {r["a"], r["b"]} for r in rows
    )
    lane = {
        "Cricket": "cricket",
        "Baseball": "baseball",
        "Soccer": "soccer_ft",
        "Ice Hockey": "ice_hockey",
        "Basketball": "basketball",
        "Rugby Union": "sevens",
    }[c.split("/")[0]]
    if int(k[2:]) in {81, 135, 151, 152, 153, 173, 174, 250, 253, 318, 319, 320, 337}:
        lane = "soccer"
    joins[k] = {
        "card": k,
        "lane": lane,
        "group": c,
        "a": a,
        "b": b,
        "date": d,
        "game_id": "",
        "source": src,
        "basis": "SCHEDULE_ONLY_PRIOR_FEATURES",
    }
print(len(joins))
write(D / "joins.csv", [joins[k] for k in sorted(joins)])
write(
    D / "status.csv",
    [
        {
            "card": k,
            "competition": cards[k]["competition"],
            "basis": joins.get(k, {}).get("basis", "NO_VERIFIED_MODEL_LINK"),
        }
        for k in attempted
    ],
)
