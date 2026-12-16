"""Retrospective-only evidence inventory. No model imports, registration or eligibility changes."""

import hashlib
import re
import zipfile
from collections import Counter

from research.audit_2026_12_16.actual.market.build import (
    AUDIT,
    BASE,
    ROOT,
    STORE,
    load,
    save,
)

NOTES = {
    664: (
        "P-003",
        "DraftKings",
        "Incomplete three-way winner, no matching supplied winner",
    ),
    7520: (
        "P-035",
        "DraftKings",
        "Different full-game total, source describes a close obtained after play",
    ),
    7983: ("P-037", "bet365", "Match winner instead of supplied innings totals"),
    8470: ("P-039", "Sportsbet", "Winner instead of supplied handicap or total"),
    9643: ("P-047", "DraftKings", "One winner price, no opposing side"),
    12700: ("P-070", "Caliente", "Three-way winner and single-sided derivatives only"),
    12780: (
        "P-071",
        "Cloudbet",
        "Both match winner prices. No ranked numeric p or confirmed retirement terms",
    ),
    13246: ("P-076", "Betfred", "Three-way winner and single-sided derivatives only"),
}
ROUGH = {
    12037: "P-064",
    35897: "P-141",
    37756: "P-144",
    61105: "P-206",
    67150: "P-246",
    67484: "P-247",
    67883: "P-248",
}
SIGNAL = re.compile(
    r"(?i)\b(?:NOVIG_CLOSE|odds_decimal|decimal_odds|american_odds|bookmaker_price|opening_odds|closing_odds)\b|\b(?:bet365|DraftKings|Cloudbet|Betfred|Caliente|market|bookmaker|sportsbook|prices?|odds|moneyline|ML)\b.{0,70}?(?:[1-9]\.\d{2}\b|(?<![\w\d])[+−-][1-9]\d{2}\b|\d+/\d+\b)|(?<![\w.])[+−-]\d{3}\b.{0,60}(?<![\w.])[+−-]\d{3}\b"
)


def inventory():
    refs = load(AUDIT / "settlement/records.csv")
    assert len(refs) == len({r["record"] for r in refs}) == 849
    files = set((ROOT / "prediction logs").glob("*.md"))
    files.update(ROOT / r["source"] for r in refs if r["source"])
    for root in (
        "research/one_chat/intake",
        "research/active_minis/received",
        "archive/settled_minis_2026-11-22",
    ):
        files.update(
            p
            for p in (ROOT / root).rglob("*")
            if p.suffix.lower() in {".csv", ".md", ".txt", ".json"} and p.is_file()
        )
    files.update((ROOT / "archive").glob("*/MARKET_BENCHMARK_LEDGER.md"))
    rows = []
    candidates = []

    def scan(name, raw):
        lines = raw.decode("utf-8-sig", "replace").splitlines()
        hits = []
        for i, line in enumerate(lines, 1):
            if SIGNAL.search(line):
                hits.append(i)
                candidates.append({"source": name, "line": i, "candidate": line[:1600]})
        rows.append(
            {
                "source": name,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "lines": len(lines),
                "candidate_lines": len(hits),
            }
        )

    for f in sorted(files):
        if f.is_file():
            scan(f.relative_to(ROOT).as_posix(), f.read_bytes())
    for z in (AUDIT / "logs/originals").glob("*.zip"):
        assert hashlib.sha256(z.read_bytes()).hexdigest() == z.stem
        with zipfile.ZipFile(z) as arc:
            for name in arc.namelist():
                scan(z.name + "/" + name, arc.read(name))
    save(BASE / "inventory.csv", rows)
    save(STORE / "screen.csv", candidates)
    print("screen", len(rows), len(candidates), flush=True)
    combined = ROOT / "prediction logs/PREDICTION_LOG_COMBINED.md"
    lines = combined.read_text(encoding="utf-8-sig").splitlines()
    notes = []
    raw = []
    for i, (fid, book, reason) in NOTES.items():
        assert book.lower() in lines[i - 1].lower()
        row = {
            "record": fid,
            "source": combined.relative_to(ROOT).as_posix(),
            "line": i,
            "book": book,
            "reason": reason,
        }
        notes.append(row)
        raw.append(dict(**row, text=lines[i - 1]))
    for i, fid in ROUGH.items():
        notes.append(
            {
                "record": fid,
                "source": combined.relative_to(ROOT).as_posix(),
                "line": i,
                "book": "UNVERIFIED",
                "reason": "Approximation or price range",
            }
        )
    save(STORE / "historical_quotes.csv", raw)
    save(BASE / "historical.csv", notes)
    paired = load(BASE / "paired.csv")
    prices = load(STORE / "prices.csv")
    timed = Counter(
        x["fixture_id"] for x in paired if x["timing"] == "LAST_PRE_SCHEDULE"
    )
    contracts = {x["fixture_id"] for x in prices}
    assert all(n == 2 for n in timed.values())
    table = []
    for r in refs:
        key = r["record"]
        status = "NO_VERIFIED_PAIR"
        if key in contracts:
            status = "ARCHIVE_COMPARISON_ONLY"
        if key in timed:
            status = "TIMED_TWO_SIDED_MONEYLINE"
        evidence = [x for x in notes if x["record"] == key]
        if evidence:
            status = "HISTORICAL_CONTEXT"
        table.append(
            {
                "record": key,
                "category": r["category"],
                "competition": r["competition"],
                "status": status,
                "source": r["source"],
                "historical_note": evidence[0]["reason"] if evidence else "",
                "timed_contracts": timed[key] // 2,
                "novig_close_eligible": False,
            }
        )
    save(BASE / "records.csv", table)


def retrospective():
    import pandas as pd

    quotes = pd.read_csv(BASE / "paired.csv")
    rows = pd.read_csv(AUDIT / "logs/supplemental_markets.csv")
    rows = rows[rows.model_variant.eq("primary")]
    result = quotes[
        quotes.timing.isin(["FIRST_RECORDED", "LAST_PRE_SCHEDULE"])
        & quotes.side.eq("HOME")
    ].merge(
        rows[["outcome_id", "probability", "recomputed_grade"]],
        on="outcome_id",
        validate="many_to_one",
    )
    assert len(result) == 8 and result.probability.notna().all()
    assert result.grade.eq(result.recomputed_grade).all()
    y = result.grade.eq("WIN").astype(int)
    result["market_brier"] = (result.p_normalized - y) ** 2
    result["reported_brier"] = (result.probability - y) ** 2
    result["eligible"] = False
    result.to_csv(BASE / "diagnostic.csv", index=False)
    print(result.groupby("timing")[["market_brier", "reported_brier"]].mean())


if __name__ == "__main__":
    retrospective()
    inventory()
