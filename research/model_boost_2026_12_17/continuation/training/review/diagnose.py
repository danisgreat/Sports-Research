"""Read-only reconciliation of published pairs against the frozen eligible pool."""

import csv
from collections import Counter, defaultdict
from hashlib import sha256
from math import isclose
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
TRAIN = HERE.parent
POOL = Path.home() / "sports_private_data/claude_20261218/training/candidates.csv"


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with (HERE / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def ids(a):
    return int(a["first"]), int(a["second"])


def validate(a, book, lines):
    grades = []
    check(a["axis1"] != a["axis2"], a["card"])
    for j, (i, key) in enumerate(zip(ids(a), ("first", "second")), 1):
        check(0 <= i < len(book), i)
        b, l = book[i], lines[i]
        check(
            b["synthetic_side"] == "0"
            and l["row_id"] == str(i)
            and l["game_key"] == a["game_key"]
            and l["axis"] == a[f"axis{j}"],
            (i, "ineligible"),
        )
        for x, y in (
            ("card_id", "card"),
            ("sport", "sport"),
            ("game_key", "game_key"),
            ("date", "date"),
            ("result", key + "_grade"),
            ("contract", key + "_contract"),
            ("side", f"side{j}"),
        ):
            check(b[x] == a[y], (i, x, b[x], a[y]))
        grades.append(b["result"])
    check(set(grades) <= {"WIN", "LOSS", "VOID", "PUSH"}, grades)
    for k, v in {
        "settled": "VOID" not in grades,
        "decided": set(grades) <= {"WIN", "LOSS"},
        "either": int("WIN" in grades),
        "both": int(grades.count("WIN") == 2),
    }.items():
        check(a[k] == str(v), (ids(a), k))
    p, q, e, h = [float(a[k]) for k in ("p1", "p2", "p_either", "p_both")]
    check(
        0 <= h <= min(p, q) + 1e-10
        and max(p, q) <= e + 1e-10
        and e <= 1
        and isclose(e + h, p + q, abs_tol=1e-9),
        ids(a),
    )


def rank(pool):
    return sorted(pool, key=lambda a: (-float(a["p_either"]), -float(a["p_both"])))


def warnings_for(universe, book, lines):
    # Each supplied result constrains a common integer score, margin or count.
    limits = defaultdict(lambda: [-100000, 100000])
    warnings = set()
    for i in universe:
        b = book[i]
        if b["result"] == "VOID":
            continue
        axis = lines[i]["axis"]
        side = b["side"]
        sign = 1 if side in ("HOME", "OVER") else -1
        threshold = float(b["line"] or 0)
        if side in ("HOME", "AWAY"):
            threshold *= -sign
        if b["observed_value"]:
            delta = (float(b["observed_value"]) - threshold) * sign
            grade = "WIN" if delta > 0 else "LOSS" if delta < 0 else "PUSH"
            if grade != b["result"]:
                warnings.add(f"OBSERVED_CONFLICT_{i}")
        if b["family"] == "WINNER":
            continue  # draw settlement and match vs games differ
        lohi = limits[axis, b["endpoint"], b["subject"]]
        if b["result"] == "PUSH":
            low = high = threshold
        elif (b["result"] == "WIN") == (sign == 1):
            low, high = int(threshold // 1) + 1, 100000
        else:
            low, high = -100000, -int((-threshold) // 1) - 1
        lohi[:] = max(lohi[0], low), min(lohi[1], high)
        if lohi[0] > lohi[1] or any(v % 1 for v in lohi):
            warnings.add("GRADE_CONFLICT_" + axis)
    return warnings


def describe(prefix, a, book):
    out = {}
    for key in ("first", "second"):
        out[prefix + key] = a[key] if a else ""
        for field in (
            "contract",
            "side",
            "line",
            "period",
            "endpoint",
            "result",
            "source_ref",
            "result_basis",
            "observed_value",
        ):
            out[prefix + key + "_" + field] = book[int(a[key])][field] if a else ""
    return out


def diagnose(a, pool, book, lines, supplied):
    ranked = rank(pool)
    chosen = [r for r in ranked if ids(r) == ids(a)]
    check(
        len(chosen) == 1 and all(a[k] == v for k, v in chosen[0].items() if k in a),
        a["card"],
    )
    other = [r for r in ranked if ids(r) != ids(a) and r["settled"] == "True"]
    hits = [r for r in other if r["either"] == "1"]
    best = hits[0] if hits else None
    universe = {i for r in pool for i in ids(r)}
    warnings = warnings_for(universe, book, lines)
    if any("over/under" in book[i]["contract"].lower() for i in ids(a)):
        warnings.add("READ_SIDE_COLUMN")
    if len({book[i]["endpoint"] for i in ids(a)}) > 1:
        warnings.add("DISTINCT_ENDPOINTS")
    if any(book[i]["result"] == "PUSH" for i in ids(a)):
        warnings.add("PUSH_NONWIN")
    if any(book[i]["result"] == "VOID" for i in universe):
        warnings.add("POOL_CONTAINS_VOID")
    outside = sorted(i for i in supplied - universe if book[i]["result"] == "WIN")
    if outside:
        warnings.add("WIN_OUTSIDE_POOL")
    if not hits:
        warnings.add("NO_HITTING_ALTERNATIVE")
    if float(a["calibration_games"]) < 30:
        warnings.add("CALIBRATION_N_LT_30")
    if not any(book[i]["observed_value"] for i in ids(a)):
        warnings.add("GRADES_ONLY")
    if a["sport"] == "Cricket" and any(
        book[x]["subject"] != book[y]["subject"] for x, y in map(ids, pool)
    ):
        warnings.add("SUBJECT_CONFLICT")
    b = book[ids(a)[0]]
    row = {
        k: a[k]
        for k in (
            "card",
            "game_key",
            "date",
            "sport",
            "basis",
            "axis1",
            "axis2",
            "p1",
            "p2",
            "p_either",
            "p_both",
            "calibrated_either",
            "calibrated_both",
            "calibration_games",
            "training_games",
            "override",
        )
    }
    check(
        0 <= float(a["calibrated_both"]) <= float(a["calibrated_either"]) <= 1,
        a["card"],
    )
    row.update(
        competition=b["competition"],
        home=b["home"],
        away=b["away"],
        either=int(a["either"]),
        both=int(a["both"]),
        selected_rank=ranked.index(chosen[0]) + 1,
        pool_size=len(pool),
        settled_alternatives=len(other),
        alt_either=len(hits),
        alt_both=sum(int(r["both"]) for r in other),
        push_lines=sum(book[i]["result"] == "PUSH" for i in universe),
        outside_winning_ids=" ".join(map(str, outside)),
        best_rank=ranked.index(best) + 1 if best else "",
        best_p_either=best["p_either"] if best else "",
        best_p_both=best["p_both"] if best else "",
        gap=round(float(a["p_either"]) - float(best["p_either"]), 10) if best else "",
        warnings="|".join(sorted(warnings)),
    )
    row.update(describe("", a, book))
    row.update(describe("best_", best, book))
    return row


def summary(rows):
    scopes = defaultdict(list)
    for r in rows:
        p = float(r["calibrated_either"])
        band = (
            "under70"
            if p < 0.7
            else "70-80"
            if p < 0.8
            else "80-90"
            if p < 0.9
            else "90+"
        )
        for k in [
            "ALL",
            "HIT" if r["either"] else "MISS",
            "sport/" + r["sport"],
            "basis/" + r["basis"],
            "confidence/" + band,
            "late" if r["date"] >= "2026-11-01" else "early",
        ]:
            scopes[k].append(r)
    for k, g in scopes.items():
        out = {
            "scope": k,
            "n": len(g),
            "misses": sum(1 - r["either"] for r in g),
            "both": sum(r["both"] for r in g),
            "push_games": sum(r["push_lines"] > 0 for r in g),
            "alt_hit_games": sum(r["alt_either"] > 0 for r in g),
            "alt_both_games": sum(r["alt_both"] > 0 for r in g),
        }
        for y in ("either", "both"):
            for col in (y, "p_" + y, "calibrated_" + y):
                out["mean_" + col] = round(mean(float(r[col]) for r in g), 6)
                if col != y:
                    out["brier_" + col] = round(
                        mean((float(r[col]) - r[y]) ** 2 for r in g), 6
                    )
        yield out


def run():
    book = read(TRAIN.parents[1] / "book_lines/BOOK_LINES.csv")
    lines = read(TRAIN / "lines.csv")
    pred = read(TRAIN / "predictions.csv")
    published = read(TRAIN / "misses.csv")
    candidates = read(POOL)
    pools = defaultdict(list)
    supplied = defaultdict(set)
    for i, b in enumerate(book):
        if b["synthetic_side"] == "0":
            supplied[b["game_key"], b["card_id"]].add(i)
    for a in candidates:
        validate(a, book, lines)
        pools[a["game_key"]].append(a)
    check(
        len(pred) == len(pools) and set(pools) == {a["game_key"] for a in pred},
        "fixture set",
    )
    rows = []
    for a in pred:
        key = a["game_key"]
        pool = pools[key]
        check(len(pool) == len({frozenset(ids(r)) for r in pool}), key)
        result = diagnose(a, pool, book, lines, supplied[key, a["card"]])
        if a["settled"] == "True":
            rows.append(result)
    misses = [r for r in rows if not r["either"]]
    check(len(misses) == len(published) == 68 and len(rows) == 420, "published counts")
    check(
        Counter(
            (
                r["game_key"],
                r["card"],
                r["first"],
                r["second"],
                r["first_result"],
                r["second_result"],
            )
            for r in misses
        )
        == Counter(
            (
                r["game_key"],
                r["card"],
                r["new_first"],
                r["new_second"],
                r["new_first_grade"],
                r["new_second_grade"],
            )
            for r in published
        ),
        "published mismatch",
    )
    return rows, misses, list(summary(rows))


def score_check():
    """Independent arithmetic check using saved team scores, never inputs to prediction."""
    import pandas as pd

    ledger = {
        r["card"]: r
        for r in read(TRAIN.parents[2] / "audit_2026_12_16/improve/ledger.csv")
    }
    book = read(TRAIN.parents[1] / "book_lines/BOOK_LINES.csv")
    games = defaultdict(set)
    for a in read(POOL):
        games[a["game_key"]].update(ids(a))
    pred = read(TRAIN / "predictions.csv")
    for lane in (
        "afl",
        "rugby_league",
        "american_football",
        "ice_hockey",
        "basketball",
        "baseball",
    ):
        df = pd.read_parquet(
            POOL.parents[1] / "refit" / (lane + ".parquet"),
            filters=[("date", ">=", "2026-07-01"), ("date", "<=", "2026-12-14")],
        )
        for a in pred:
            l = ledger.get(a["card"])
            if not l or l["lane"] != lane:
                continue
            m = df[
                (df.date == a["date"])
                & (df.group == l["group"])
                & (df.a == l["a"])
                & (df.b == l["b"])
            ]
            if len(m) != 1:
                continue
            s = m.iloc[0]
            if pd.isna(s.pf) or pd.isna(s.pa):
                continue
            checked = []
            conflicts = []
            for i in sorted(games[a["game_key"]]):
                d = book[i]
                if (
                    d["result"] == "VOID"
                    or d["family"] not in ("HANDICAP", "WINNER", "TOTAL")
                    or d["period"] != "FULL_GAME"
                ):
                    continue
                line = float(d["line"] or 0)
                x = (
                    (s.pf - s.pa) * (1 if d["side"] == "HOME" else -1) + line
                    if d["family"] != "TOTAL"
                    else (s.pf + s.pa - line) * (1 if d["side"] == "OVER" else -1)
                )
                checked.append(i)
                if ("WIN" if x > 0 else "LOSS" if x < 0 else "PUSH") != d["result"]:
                    conflicts.append(i)
            if checked:
                yield {
                    "card": a["card"],
                    "lane": lane,
                    "date": a["date"],
                    "either": a["either"],
                    "lines": len(checked),
                    "selected_checked": set(ids(a)) <= set(checked),
                    "checked_ids": " ".join(map(str, checked)),
                    "conflicts": " ".join(map(str, conflicts)),
                }


if __name__ == "__main__":
    import sys

    if "--scores" in sys.argv:
        write("diagnosis_scores.csv", list(score_check()))
    data, failures, stats = run()
    write("diagnosis.csv", failures)
    write("diagnosis_all.csv", data)
    write("diagnosis_summary.csv", stats)
    print(sha256(POOL.read_bytes()).hexdigest())
    print([r["card"] for r in data if "CONFLICT" in r["warnings"]])
