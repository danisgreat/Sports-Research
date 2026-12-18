"""Reconstruct the monthly joint ranking, then compare settled outcomes."""

import csv
import json
import re
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from math import isclose
from pathlib import Path

import pandas as pd

from .. import diagnose as base
from .. import joint
from ..diagnose import check, ids, read

ROOT = Path(__file__).resolve().parent
REVIEW = ROOT.parent
REPO = REVIEW.parents[4]
POOL = joint.PRIVATE / "candidates.csv"
DIGEST = "c998f78831af4aeb260370ec4262898c116a99b9653ec15604532d57a9622d2a"


def rank(pool, fits):
    frame = pd.read_csv(pool, float_precision="round_trip", keep_default_na=False)
    check(
        frame.date.between(joint.START, str(joint.CUT), inclusive="left").all(), "dates"
    )
    ranked = {}
    for cut in joint.MONTHS:
        spec = fits[cut]
        check(
            spec["as_of"] == cut
            and spec["through"] < cut
            and spec["profile"] == "joint",
            "fit",
        )
        block = frame[
            (frame.date >= cut)
            & ((frame.date.str[:7] == cut[:7]) | (cut == joint.FREEZE))
        ]
        q = joint.score(block, spec).sort_values(
            ["calibrated_either", "calibrated_both"], ascending=False, kind="stable"
        )
        for key, g in q.groupby("game_key", sort=False):
            check(key not in ranked and g.date.nunique() == 1, key)
            ranked[key] = g.to_dict("records")
    check(sum(map(len, ranked.values())) == len(frame), "rows lost")
    return ranked


def confirm(a, top):
    for k, v in top.items():
        if isinstance(v, float):
            check(isclose(float(a[k]), v, rel_tol=0, abs_tol=1e-12), (a["card"], k))
        else:
            check(a[k] == str(v), (a["card"], k))


@lru_cache(None)
def source(path):
    return path.read_text(encoding="utf-8-sig").splitlines()


def original(b):
    ref = b["source_ref"]
    if ref.startswith("git:"):
        return "ARCHIVE_ONLY"
    if b["result_basis"] == "ONECHAT_OUTCOME":
        label = b["notes"].split(";")[0].split()[-1]
        rows = [
            r["grade"]
            for r in csv.DictReader(source(REPO / ref))
            if (r["card_key"], r["label"], r["side"])
            == (b["card_id"], label, b["side"])
        ]
        return "OUTCOME_MATCH" if rows == [b["result"]] else "REVIEW_OUTCOME"
    path, _, n = ref.rpartition(":")
    if not n.isdigit():
        return "UNLOCATED"
    f = REPO / path
    if not f.is_file():
        f = REPO / b["source_file"]
    if not f.is_file() or int(n) > len(source(f)):
        return "UNLOCATED"
    text = source(f)[int(n) - 1].replace("**", "").replace("−", "-")
    contract = b["contract"]
    if contract not in text:
        return "CHECK_ABBREVIATION"
    after = text.split(contract, 1)[1]
    m = re.search(r"\b(WIN|LOSS|VOID|PUSH|W|L)\b", after)
    if not m:
        return "CHECK_FORMAT"
    return "TEXT_MATCH" if m[1] in (b["result"], b["result"][0]) else "REVIEW_TEXT"


def saved_scores(book, lines, pools):
    ledger = {
        a["card"]: a
        for a in read(REPO / "research/audit_2026_12_16/improve/ledger.csv")
    }
    evidence = {}
    for lane in (
        "afl",
        "rugby_league",
        "american_football",
        "ice_hockey",
        "basketball",
        "baseball",
        "soccer",
        "soccer_ft",
        "rugby_union",
    ):
        df = pd.read_parquet(
            joint.PRIVATE / (lane + ".parquet"),
            filters=[("date", ">=", joint.START), ("date", "<", str(joint.CUT))],
        )
        ind = defaultdict(list)
        for s in df.itertuples():
            ind[s.date, s.group, s.a, s.b].append(s)
        for pool in pools.values():
            r = pool[0]
            entry = ledger.get(r["card"])
            if not entry or entry["lane"] != lane:
                continue
            match = ind[r["date"], entry["group"], entry["a"], entry["b"]]
            if len(match) != 1:
                continue
            s = match[0]
            if pd.isna(s.pf) or pd.isna(s.pa):
                continue
            for i in {i for a in pool for i in ids(a)}:
                b = book[i]
                if b["result"] == "VOID" or lines[i]["lane"] != lane:
                    continue
                if b["period"] != "FULL_GAME" or b["family"] not in (
                    "TOTAL",
                    "HANDICAP",
                    "WINNER",
                ):
                    continue
                if b["family"] == "WINNER" and s.pf == s.pa:
                    continue
                line = float(b["line"] or 0)
                delta = (
                    (s.pf + s.pa - line) * (1 if b["side"] == "OVER" else -1)
                    if b["family"] == "TOTAL"
                    else (s.pf - s.pa) * (1 if b["side"] == "HOME" else -1) + line
                )
                result = "WIN" if delta > 0 else "LOSS" if delta < 0 else "PUSH"
                evidence[i] = "MATCH" if result == b["result"] else "SCORE_CONFLICT"
    return evidence


def compare(a, ranks, book, lines, pool, supplied, evidence):
    confirm(a, ranks[0])
    check(len(pool) == len({frozenset(ids(r)) for r in pool}), a["card"])
    row = base.diagnose(dict(a, override=""), pool, book, lines, supplied)
    del row["override"]
    for field in list(row):
        if field.startswith("best_") or field in ("gap", "selected_rank"):
            row["raw_" + field] = row.pop(field)
    alt = [(i, r) for i, r in enumerate(ranks[1:], 2) if r["settled"] and r["either"]]
    check(len(alt) == row["alt_either"], a["card"])
    i, best = alt[0] if alt else ("", None)
    row.update(base.describe("best_", best, book))
    row.update(
        best_rank=i,
        best_calibrated_either=best["calibrated_either"] if best else "",
        best_calibrated_both=best["calibrated_both"] if best else "",
        gap=round(float(a["calibrated_either"]) - best["calibrated_either"], 10)
        if best
        else "",
        runner_gap=round(
            float(a["calibrated_either"]) - ranks[1]["calibrated_either"], 10
        )
        if len(ranks) > 1
        else "",
        fit_date=a["fit_date"],
        trained_through=a["trained_through"],
    )
    for name, j in zip(("first", "second"), ids(a), strict=True):
        row[name + "_source_check"] = original(book[j])
        row[name + "_score_check"] = evidence.get(j, "UNVERIFIED")
    row["score_count"] = sum(evidence.get(j) == "MATCH" for j in ids(a))
    row["eligible_score_checks"] = sum(
        j in evidence for j in {i for r in pool for i in ids(r)}
    )
    row["score_conflicts"] = " ".join(
        str(j)
        for j in sorted({i for r in pool for i in ids(r)})
        if evidence.get(j) == "SCORE_CONFLICT"
    )
    return row


def run():
    check(sha256(POOL.read_bytes()).hexdigest() == DIGEST, "candidate snapshot")
    book = read(REVIEW.parents[2] / "book_lines/BOOK_LINES.csv")
    lines = read(REVIEW / "lines.csv")
    picks = read(REVIEW / "predictions.csv")
    pools = defaultdict(list)
    supplied = defaultdict(set)
    for i, b in enumerate(book):
        if b["synthetic_side"] == "0":
            supplied[b["game_key"], b["card_id"]].add(i)
    for a in read(POOL):
        base.validate(a, book, lines)
        pools[a["game_key"]].append(a)
    scores = saved_scores(book, lines, pools)
    ranks = rank(POOL, json.loads((REVIEW / "joint.json").read_text()))
    check(
        len(picks) == len(pools) == 421
        and set(ranks) == set(pools) == {a["game_key"] for a in picks},
        "fixture set",
    )
    rows = []
    for a in picks:
        key = a["game_key"]
        confirm(a, ranks[key][0])
        if a["settled"] == "True":
            rows.append(
                compare(
                    a,
                    ranks[key],
                    book,
                    lines,
                    pools[key],
                    supplied[key, a["card"]],
                    scores,
                )
            )
    misses = [r for r in rows if not r["either"]]
    check(len(rows) == 420 and len(misses) == 66, "published counts")
    stats = list(base.summary(rows))
    for field, edges in [
        ("calibrated_either", [0.75, 0.8, 0.85, 0.9, 0.95]),
        ("calibrated_both", [0.3, 0.4, 0.5]),
    ]:
        for t in edges:
            group = [r for r in rows if float(r[field]) >= t]
            if group:
                stats.append(dict(next(base.summary(group)), scope=f"{field}>={t}"))
    return rows, misses, stats


def main():
    for name, data in zip(
        ("diagnosis_all", "diagnosis", "diagnosis_summary"), run(), strict=True
    ):
        with (ROOT / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)


if __name__ == "__main__":
    main()
