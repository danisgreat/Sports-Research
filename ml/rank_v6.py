"""RANK-v6 (SEL-2026.12.03-v6, v30.0, owner order of 3 December 2026): rank fewer lines, on calibrated chances.

From the audit of 3 December 2026 (research/verification/audit_2026-12-03-1/AUDIT_REPORT.md): stated probabilities below
about 0.65 have not separated winners from losers, the largest stated number is the most overstated one, and two picks
were sometimes the same bet. For a request made from RANK_V6_FROM, ``ml.one_chat.rows_for`` ranks with this module:

1. **Calibrate.** Each favoured side's probability given a decision, p, becomes a calibrated chance q. On a line with an
   anchor (a sport, family, side and line with at least 30 settled rows in the card record), q = a + S_ANCHORED (p - a),
   where a is that line's share of wins. Otherwise q = 0.5 + S_FREE (p - 0.5). Both factors were estimated from settled
   results only (least squares through the anchor), and are printed on the row as ``CALIBRATED:<q>``.
2. **Exclude** (the line keeps its numbers and is scored, but is not ranked; ``RANK_EXCLUDED`` plus the reason):
   - BELOW_MIN_Q: q below MIN_Q;
   - every RANK-v5 exclusion (CONTRADICTS_OWN_CENTRE, INCOHERENT_ACROSS_LINES, NO_RESULT_SOURCE, SENSITIVITY_FLIPS);
   - UNMEASURED_AVAILABILITY_PRICED: an absence that matters was priced without a measured effect;
   - THIN_RESEARCH: a decisive fact for the sport is MISSING for either side (depth, not time: research is never cut
     short, but a card without its decisive facts is not a pick);
   - SUSPENDED_CELL: the sport, or the sport and family, whose top-two record of at least 25 picks won under half;
   - UNSUPPORTED_DEPARTURE: the card's p moved more than DEPARTURE from the frozen repository reference
     (``baseline_p``) on a line whose availability is not MEASURED.
3. **One pick per driver.** Winner and handicap lines share the margin; totals, period totals and team totals share the
   score; corners are one driver; anything else is its own. A second line on a used driver is SAME_DRIVER.
4. **Order** by q, highest first, label order on ties. A card may have one ranked line or none.

The constants and tables live in one frozen file, ``research/one_chat/RANK_V6_TABLES.csv``, whose SHA-256 is pinned
below: editing it changes nothing silently (it is refused). A new table is a new ranker version.

    python -m ml rank-v6 build --rows research/card_training/<run>/ROWS.csv --out <new file>   (once, at registration)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import math
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "RANK-v6"
SELECTION = "SEL-2026.12.03-v6"
RANK_V6_FROM = "2026-12-04T00:00:00+11:00"
TABLES = "research/one_chat/RANK_V6_TABLES.csv"
TABLES_SHA256 = "2db5297a2363a5346341a986ecf33f309d308efc1cf2025163dc2b1a8c53bab4"
FIELDS = ("table", "key", "value", "n", "basis")
V5_EXCLUDE = ("CONTRADICTS_OWN_CENTRE", "INCOHERENT_ACROSS_LINES", "NO_RESULT_SOURCE", "SENSITIVITY_FLIPS")
V6_EXCLUDE = V5_EXCLUDE + ("UNMEASURED_AVAILABILITY_PRICED", "THIN_RESEARCH", "SUSPENDED_CELL", "UNSUPPORTED_DEPARTURE",
                           "BELOW_MIN_Q", "SAME_DRIVER")
ANCHOR_MIN_ROWS, CELL_MIN_PICKS = 30, 25
MIN_Q, DEPARTURE = 0.58, 0.06
# Decisive facts: a card missing any of these (for either side) is THIN_RESEARCH. Only fields the sport's template
# requires are checked. Chosen as the inputs a forecast cannot be made without; the data pack supplies most of them.
DECISIVE = {
    "Basketball": ("key_absences", "season_score_for_pg", "season_score_against_pg", "last10_score_for_pg",
                   "last10_score_against_pg", "rest_days"),
    "Ice Hockey": ("key_absences", "starting_goalie_confirmed", "season_score_for_pg", "season_score_against_pg",
                   "last10_score_for_pg", "last10_score_against_pg", "rest_days"),
    "Soccer": ("key_absences", "season_score_for_pg", "season_score_against_pg", "last10_score_for_pg", "last10_score_against_pg"),
    "Baseball": ("starter_confirmed", "starter_era", "season_score_for_pg", "season_score_against_pg", "last10_score_for_pg",
                 "last10_score_against_pg"),
    "Cricket": ("key_absences", "last5_first_innings_avg", "venue_first_innings_avg"),
    "Tennis": ("elo_surface", "last10_win_pct", "matches_last_14d"),
    "American Football": ("key_absences", "season_score_for_pg", "season_score_against_pg", "last10_score_for_pg",
                          "last10_score_against_pg"),
    "Rugby League": ("key_absences", "season_score_for_pg", "season_score_against_pg", "last10_score_for_pg",
                     "last10_score_against_pg"),
    "Rugby Union": ("key_absences", "season_score_for_pg", "season_score_against_pg", "last10_score_for_pg",
                    "last10_score_against_pg"),
    "Australian Rules": ("key_absences", "season_score_for_pg", "season_score_against_pg", "last10_score_for_pg",
                         "last10_score_against_pg"),
}
DRIVER = {"WINNER": "MARGIN", "HANDICAP": "MARGIN", "TOTAL": "SCORE", "PERIOD": "SCORE", "TEAM_TOTAL": "SCORE", "CORNERS": "CORNERS"}
LINE = re.compile(r"[+\-−]?\d+\.\d+|[+\-−]\d+")
CHAT_KEY = re.compile(r"\s*\[[^\]]+\]")


class RankError(ValueError):
    pass


def line_key(sport: str, family: str, side: str, line) -> str:
    try:
        number = f"{float(str(line).replace('−', '-')):g}"
    except ValueError:
        return ""
    return "|".join((sport, family.upper(), side.upper(), number))


def _csv(rows) -> bytes:
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode("utf-8")


def build(rows_csv: Path) -> list[dict]:
    """The RANK-v6 table from a card-training ROWS.csv: every value from settled results (or a stated policy constant)."""
    rows = []
    with Path(rows_csv).open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["grade"] in ("WIN", "LOSS"):
                r["y"] = 1 if r["grade"] == "WIN" else 0
                r["p"] = float(r["p"]) if r["p"] not in ("", "nan") else None
                found = LINE.findall(CHAT_KEY.sub("", r["contract"]))
                r["key"] = line_key(r["sport"], r["family"], r["direction"], found[-1]) if r["direction"] in ("OVER", "UNDER") and found else ""
                rows.append(r)
    by = defaultdict(list)
    for r in rows:
        if r["key"]:
            by[r["key"]].append(r["y"])
    anchors = {k: (sum(v) / len(v), len(v)) for k, v in by.items() if len(v) >= ANCHOR_MIN_ROWS}
    out = []
    # S_FREE: favoured sides (p >= 0.5) without an anchor, supplied-line era (E4, from 12 October 2026): the factor s that
    # minimises the Brier score of 0.5 + s (p - 0.5), i.e. least squares through 0.5.
    free = [r for r in rows if r["p"] is not None and r["p"] >= 0.5 and r["era"] == "E4" and r["key"] not in anchors]
    anch = [r for r in rows if r["p"] is not None and r["p"] >= 0.5 and r["key"] in anchors]
    for name, sample, centre in (("S_FREE", free, lambda r: 0.5), ("S_ANCHORED", anch, lambda r: anchors[r["key"]][0])):
        sxx = sum((r["p"] - centre(r)) ** 2 for r in sample)
        sxy = sum((r["p"] - centre(r)) * (r["y"] - centre(r)) for r in sample)
        s = sxy / sxx
        resid = sum(((r["y"] - centre(r)) - s * (r["p"] - centre(r))) ** 2 for r in sample) / (len(sample) - 1)
        se = math.sqrt(resid / sxx)
        out.append(dict(table="CONSTANT", key=name, value=f"{s:.2f}", n=len(sample),
                        basis=f"least squares of (y - anchor) on (p - anchor) through the anchor, favoured sides; SE {se:.2f}"
                              + ("; supplied-line era E4, lines without an anchor" if name == "S_FREE" else "; lines with an anchor, all eras")))
    out += [dict(table="CONSTANT", key="MIN_Q", value=f"{MIN_Q:.2f}", n="", basis="policy: the smallest calibrated chance ranked as a pick"),
            dict(table="CONSTANT", key="DEPARTURE", value=f"{DEPARTURE:.2f}", n="",
                 basis="policy: largest move from the frozen repository reference without a MEASURED availability basis"),
            dict(table="CONSTANT", key="ANCHOR_MIN_ROWS", value=str(ANCHOR_MIN_ROWS), n="", basis="policy"),
            dict(table="CONSTANT", key="CELL_MIN_PICKS", value=str(CELL_MIN_PICKS), n="", basis="policy")]
    for k, (rate, n) in sorted(anchors.items()):
        out.append(dict(table="ANCHOR", key=k, value=f"{rate:.4f}", n=n, basis="share of settled card rows on this line that won"))
    top = [r for r in rows if r["rank"] in ("1", "2") and r["era"] != "E3"]
    cells = defaultdict(list)
    for r in top:
        cells[(r["sport"], "*")].append(r["y"])
        cells[(r["sport"], r["family"])].append(r["y"])
    for (sport, fam), ys in sorted(cells.items()):
        if len(ys) >= CELL_MIN_PICKS and sum(ys) / len(ys) < 0.5:
            out.append(dict(table="SUSPENDED", key=f"{sport}|{fam}", value=f"{sum(ys) / len(ys):.4f}", n=len(ys),
                            basis="top-two picks (Ranks 1 and 2) outside the E3 wide-line cohort won under half"))
    for sport, fields in sorted(DECISIVE.items()):
        out.append(dict(table="DECISIVE", key=sport, value=";".join(fields), n="", basis="policy: inputs a forecast needs"))
    return out


def load(root=ROOT) -> dict:
    """The frozen table, refused if its bytes differ from the pinned hash."""
    raw = (Path(root) / TABLES).read_bytes()
    if hashlib.sha256(raw).hexdigest() != TABLES_SHA256:
        raise RankError(f"{TABLES} differs from the pinned {VERSION} table; a new table is a new ranker version")
    t = dict(constants={}, anchors={}, suspended=set(), decisive={})
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
        if r["table"] == "CONSTANT":
            t["constants"][r["key"]] = float(r["value"])
        elif r["table"] == "ANCHOR":
            t["anchors"][r["key"]] = float(r["value"])
        elif r["table"] == "SUSPENDED":
            t["suspended"].add(r["key"])
        elif r["table"] == "DECISIVE":
            t["decisive"][r["key"]] = tuple(x for x in r["value"].split(";") if x)
    return t


def calibrated(p: float, sport: str, family: str, side: str, line, tables: dict) -> float:
    a = tables["anchors"].get(line_key(sport, family, side, line))
    if a is None:
        return 0.5 + tables["constants"]["S_FREE"] * (p - 0.5)
    return a + tables["constants"]["S_ANCHORED"] * (p - a)


def thin_research(sport: str, facts: dict, tables: dict) -> list[str]:
    """Decisive fields the sport's template requires that are MISSING (or absent) for either side."""
    required = set(facts.get("required_fields", ()))
    observed = facts.get("observed_fields", set())
    return [f"{side}:{f}" for f in tables["decisive"].get(sport, ()) if f in required for side in ("HOME", "AWAY")
            if (side, f) not in observed]


def rank(favoured: list[tuple], meta: dict, facts: dict, baselines: dict | None, tables: dict) -> None:
    """Set ``rank`` and flags on the favoured rows in place. ``favoured``: (label, row, conditional p, family)."""
    sport = meta.get("sport", "")
    thin = thin_research(sport, facts, tables)
    scored = []
    for label, row, p, family in favoured:
        q = calibrated(p, sport, family, row["side"], row["line"], tables)
        flags = [f for f in row["flags"].split(";") if f]
        flags.append(f"CALIBRATED:{q:.4f}")
        if q < tables["constants"]["MIN_Q"]:
            flags.append("BELOW_MIN_Q")
        if thin:
            flags.append("THIN_RESEARCH")
        if f"{sport}|*" in tables["suspended"] or f"{sport}|{family.upper()}" in tables["suspended"]:
            flags.append("SUSPENDED_CELL")
        base = (baselines or {}).get((label, row["side"].upper()))
        if base is not None and abs(p - base) > tables["constants"]["DEPARTURE"] and row["availability_basis"] != "MEASURED":
            flags.append("UNSUPPORTED_DEPARTURE")
        row["flags"] = ";".join(flags)
        scored.append((-q, label, row, family))
    used, n = set(), 0
    for _, label, row, family in sorted(scored, key=lambda x: (x[0], x[1])):
        flags = row["flags"].split(";")
        if set(flags) & set(V6_EXCLUDE):
            row["flags"] = ";".join(flags + ["RANK_EXCLUDED"])
            continue
        driver = DRIVER.get(family.upper(), "LINE:" + label)
        if driver in used:
            row["flags"] = ";".join(flags + ["SAME_DRIVER", "RANK_EXCLUDED"])
            continue
        used.add(driver)
        n += 1
        row["rank"] = str(n)


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m ml rank-v6", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--rows", type=Path, required=True)
    b.add_argument("--out", type=Path, required=True)
    sub.add_parser("check")
    args = p.parse_args(argv)
    if args.command == "build":
        if args.out.exists():
            raise SystemExit(f"{args.out} exists; a frozen table is never overwritten")
        data = _csv(build(args.rows))
        args.out.write_bytes(data)
        print(args.out, hashlib.sha256(data).hexdigest())
    else:
        t = load()
        print(VERSION, TABLES_SHA256, {k: v for k, v in t["constants"].items()}, len(t["anchors"]), "anchors", sorted(t["suspended"]))
