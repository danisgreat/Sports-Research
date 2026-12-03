"""AUDIT-METRICS-v1 (3 December 2026): the descriptive tables behind the on-request audit of 3 December 2026.

Reads one CARD-TRAIN-v1 run's ROWS.csv (every settled contract row) and, optionally, one one-chat intake's FACTS.csv,
and writes plain CSV tables. Nothing here is a forecast, a fit or a verdict, and nothing is applied to a card
(ML-SEP-v1). Every figure is outcome-exposed and descriptive.

    python -m ml audit-metrics --rows research/card_training/<run>/ROWS.csv [--facts <intake>/FACTS.csv] --out <new folder>

Tables:
    TOP2_BY_GROUP.csv        Rank 1, Rank 2 and combined top-two results by era, month, sport, family and direction
    CALIBRATION.csv          stated probability against result, by probability band, for all rows and the one-chat cards
    LINE_BASE_RATE.csv       the card's Brier score against a walk-forward base rate of the same sport, family, side and line
    ONE_CHAT.csv             the one-chat cards (first canonical ID given by --one-chat-from) by rank
    FACTS_MISSING.csv        share of each required FACTS field written MISSING (only with --facts)
    RANK_V6_REPLAY.csv       the record's top-two picks that RANK-v6's calibration, floor and suspensions keep or drop, by
                             line class (ANCHORED fixed lines, FREE lines). In-sample: the constants were estimated on this
                             record, so the kept rate is an upper bound, not a forecast (v30.0)
"""
from __future__ import annotations

import argparse
import csv
import math
import re
from collections import defaultdict
from pathlib import Path

BANDS = (0.0, 0.30, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.90, 1.0000001)
LINE = re.compile(r"[+\-−]?\d+\.\d+|[+\-−]\d+")
CHAT_KEY = re.compile(r"\s*\[[^\]]+\]")


def wilson(wins: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """The Wilson 95% interval for a proportion, as fractions."""
    if not n:
        return (float("nan"), float("nan"))
    p, den = wins / n, 1 + z * z / n
    centre, half = (p + z * z / (2 * n)) / den, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (centre - half, centre + half)


def card_number(card: str) -> int:
    m = re.search(r"P-(\d+)", card)
    return int(m.group(1)) if m else -1


def load(path: Path) -> list[dict]:
    """Decisive rows only (WIN or LOSS), with the stated probability as a float or None."""
    rows = []
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["grade"] not in ("WIN", "LOSS"):
                continue
            r["y"] = 1 if r["grade"] == "WIN" else 0
            r["p"] = float(r["p"]) if r["p"] not in ("", "nan") else None
            r["rank"] = int(r["rank"])
            r["n"] = card_number(r["card"])
            rows.append(r)
    return rows


def tally(rows: list[dict]) -> dict:
    n, wins = len(rows), sum(r["y"] for r in rows)
    stated = [r for r in rows if r["p"] is not None]
    lo, hi = wilson(wins, n)
    return {"rows": n, "wins": wins, "losses": n - wins, "win_rate": round(wins / n, 4) if n else "",
            "lo_95": round(lo, 4) if n else "", "hi_95": round(hi, 4) if n else "",
            "rows_with_p": len(stated), "mean_stated_p": round(sum(r["p"] for r in stated) / len(stated), 4) if stated else "",
            "brier": round(sum((r["p"] - r["y"]) ** 2 for r in stated) / len(stated), 4) if stated else ""}


def top2_by_group(rows: list[dict]) -> list[dict]:
    out = []
    slots = {"RANK_1": lambda r: r["rank"] == 1, "RANK_2": lambda r: r["rank"] == 2, "TOP_TWO": lambda r: r["rank"] in (1, 2)}
    groups = {"ALL": lambda r: "ALL", "era": lambda r: r["era"], "month": lambda r: (r["date"] or "UNDATED")[:7],
              "sport": lambda r: r["sport"], "family": lambda r: r["family"], "direction": lambda r: r["direction"]}
    for gname, key in groups.items():
        buckets = defaultdict(list)
        for r in rows:
            buckets[key(r)].append(r)
        for value in sorted(buckets):
            for slot, keep in slots.items():
                picked = [r for r in buckets[value] if keep(r)]
                if picked:
                    out.append({"group": gname, "value": value, "slot": slot, **tally(picked)})
    return out


def band_of(p: float) -> str:
    for lo, hi in zip(BANDS, BANDS[1:]):
        if lo <= p < hi:
            return f"{lo:.2f}-{min(hi, 1.0):.2f}"
    return "1.00"


def calibration(rows: list[dict], one_chat_from: int) -> list[dict]:
    out = []
    scopes = {"ALL_STATED_P": lambda r: True, "ONE_CHAT": lambda r: r["n"] >= one_chat_from}
    for scope, keep in scopes.items():
        buckets = defaultdict(list)
        for r in rows:
            if r["p"] is not None and keep(r):
                buckets[band_of(r["p"])].append(r)
        for band in sorted(buckets):
            t = tally(buckets[band])
            out.append({"scope": scope, "band": band, "rows": t["rows"], "mean_stated_p": t["mean_stated_p"],
                        "win_rate": t["win_rate"], "win_minus_stated": round(t["win_rate"] - t["mean_stated_p"], 4), "brier": t["brier"]})
    return out


def line_base_rate(rows: list[dict], min_prior: int = 10) -> list[dict]:
    """Card p against the share of earlier same-line rows that won: (wins + 1) / (n + 2), earlier cards only."""
    lined = []
    for r in rows:
        found = LINE.findall(CHAT_KEY.sub("", r["contract"]))
        if r["direction"] in ("OVER", "UNDER") and found and r["date"]:
            lined.append((r, "|".join((r["sport"], r["family"], r["direction"], found[-1].replace("−", "-")))))
    lined.sort(key=lambda x: (x[0]["date"], x[0]["n"], x[0]["row_id"]))
    seen: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    scored, card, pending = [], None, []
    for r, key in lined:
        if r["card"] != card:
            for k, y in pending:
                seen[k][0] += y
                seen[k][1] += 1
            card, pending = r["card"], []
        wins, n = seen[key]
        if r["p"] is not None and n >= min_prior:
            scored.append((r, (wins + 1) / (n + 2)))
        pending.append((key, r["y"]))
    out = []
    for scope in ["ALL"] + sorted({r["sport"] for r, _ in scored}):
        part = [(r, b) for r, b in scored if scope == "ALL" or r["sport"] == scope]
        if len(part) >= 30:
            n = len(part)
            out.append({"scope": scope, "rows": n, "cards": len({r["card"] for r, _ in part}),
                        "card_brier": round(sum((r["p"] - r["y"]) ** 2 for r, _ in part) / n, 4),
                        "line_base_rate_brier": round(sum((b - r["y"]) ** 2 for r, b in part) / n, 4),
                        "constant_half_brier": 0.25})
    return out


def one_chat(rows: list[dict], first: int) -> list[dict]:
    cohort = [r for r in rows if r["n"] >= first and r["p"] is not None]
    out = [{"slot": "ALL_ROWS", "cards": len({r["card"] for r in cohort}), **tally(cohort)}]
    for slot, keep in (("RANK_1", lambda r: r["rank"] == 1), ("RANK_2", lambda r: r["rank"] == 2), ("TOP_TWO", lambda r: r["rank"] in (1, 2))):
        picked = [r for r in cohort if keep(r)]
        out.append({"slot": slot, "cards": len({r["card"] for r in picked}), **tally(picked)})
    return out


def rank_v6_replay(rows: list[dict]) -> list[dict]:
    """Top-two rows with a stated p, outside the E3 wide-line cohort, kept or dropped by RANK-v6's row rules (the card-level
    rules, THIN_RESEARCH, UNSUPPORTED_DEPARTURE and SAME_DRIVER, need facts and references the old cards lack)."""
    from ml import rank_v6 as R6
    t = R6.load()
    out, groups = [], defaultdict(list)
    for r in rows:
        if r["rank"] not in (1, 2) or r["p"] is None or r["era"] == "E3" or r["p"] < 0.5:
            continue
        found = LINE.findall(CHAT_KEY.sub("", r["contract"]))
        line = found[-1] if found else ""
        side = r["direction"] if r["direction"] in ("OVER", "UNDER") else "OTHER"
        anchored = R6.line_key(r["sport"], r["family"], side, line) in t["anchors"]
        q = R6.calibrated(r["p"], r["sport"], r["family"], side, line, t)
        suspended = f"{r['sport']}|*" in t["suspended"] or f"{r['sport']}|{r['family']}" in t["suspended"]
        verdict = "DROPPED_SUSPENDED" if suspended else "KEPT" if q >= t["constants"]["MIN_Q"] else "DROPPED_BELOW_MIN_Q"
        r = dict(r, q=q)
        for cls in ("ALL", "ANCHORED" if anchored else "FREE"):
            groups[(cls, verdict)].append(r)
    for (cls, verdict), part in sorted(groups.items()):
        t_ = tally(part)
        out.append({"line_class": cls, "verdict": verdict, "rows": t_["rows"], "wins": t_["wins"], "win_rate": t_["win_rate"],
                    "lo_95": t_["lo_95"], "hi_95": t_["hi_95"], "mean_stated_p": t_["mean_stated_p"],
                    "mean_calibrated_q": round(sum(r["q"] for r in part) / len(part), 4), "evidence": "IN_SAMPLE_UPPER_BOUND"})
    return out


def facts_missing(path: Path) -> list[dict]:
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            counts[r["field"]][1] += 1
            counts[r["field"]][0] += r["value"].strip().upper().startswith("MISSING")
    total = [sum(v[0] for v in counts.values()), sum(v[1] for v in counts.values())]
    table = [{"field": "ALL_FIELDS", "rows": total[1], "missing": total[0], "missing_share": round(total[0] / total[1], 4) if total[1] else ""}]
    for field, (miss, n) in sorted(counts.items(), key=lambda kv: (-kv[1][0] / kv[1][1], kv[0])):
        table.append({"field": field, "rows": n, "missing": miss, "missing_share": round(miss / n, 4)})
    return table


def write(path: Path, table: list[dict]) -> None:
    if not table:
        return
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(table[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser(prog="python -m ml audit-metrics", description=__doc__.splitlines()[0])
    ap.add_argument("--rows", required=True, type=Path, help="ROWS.csv of a card-training run")
    ap.add_argument("--facts", type=Path, help="FACTS.csv of a one-chat intake")
    ap.add_argument("--one-chat-from", type=int, default=686, help="first canonical ID of the one-chat cards (default 686)")
    ap.add_argument("--out", required=True, type=Path, help="new output folder")
    args = ap.parse_args(argv)
    if args.out.exists():
        raise SystemExit(f"{args.out} exists; runs are immutable, choose a new folder")
    rows = load(args.rows)
    args.out.mkdir(parents=True)
    write(args.out / "TOP2_BY_GROUP.csv", top2_by_group(rows))
    write(args.out / "CALIBRATION.csv", calibration(rows, args.one_chat_from))
    write(args.out / "LINE_BASE_RATE.csv", line_base_rate(rows))
    write(args.out / "ONE_CHAT.csv", one_chat(rows, args.one_chat_from))
    if args.facts:
        write(args.out / "FACTS_MISSING.csv", facts_missing(args.facts))
    write(args.out / "RANK_V6_REPLAY.csv", rank_v6_replay(rows))
    for row in one_chat(rows, args.one_chat_from):
        print(row)
