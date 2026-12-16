"""Reconstruct historical logged pairs by literal rank and original view."""

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

D = Path(__file__).resolve().parent
A = D.parents[1]
R = A.parent
ROOT = R.parent
P = Path.home() / "sports_private_data/audit_20261216/gaps"


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, data):
    with (D / name).open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


records = {
    x["record"]: x
    for x in read(A / "settlement/records.csv")
    if x["record"].startswith("P-") or x["category"] == "DRAFT_OVERLAP"
}
assert len(records) == 759
main = {}
dates = {}
for f in sorted(R.glob("verification/mini_import_P-*/LOCAL_ID_MAPPING.csv")):
    for row in read(f):
        if "local_key" in row:
            main[row["canonical_id"]] = row["local_key"]
for f in sorted(R.glob("verification/mini_import_P-*/EVENT_FINALS.csv")):
    for row in read(f):
        if "fixture" in row:
            names = re.split(r" (?:vs?\.?|@) ", row["fixture"])
            if len(names) == 2:
                if " @ " in row["fixture"]:
                    names.reverse()
                dates[row["canonical_id"]] = (
                    row["date"][:10],
                    *names,
                    "SETTLEMENT_ORDER",
                    f.relative_to(ROOT).as_posix(),
                )
        elif row.get("card_key"):
            p = next(
                (ROOT / "archive").glob(
                    f"settled_minis_*/*/requests/{row['card_key']}/EVENT.csv"
                ),
                None,
            )
            if p:
                schedule = read(p)[0]["scheduled_start"]
                dates[row["canonical_id"]] = (
                    schedule[:10],
                    row["home"],
                    row["away"],
                    "ARCHIVE_SCHEDULE_OFFSET_DATE",
                    p.relative_to(ROOT).as_posix(),
                )
games = defaultdict(list)
for f in sorted(P.glob("*/matches.csv")):
    for x in read(f):
        if x["date"].startswith("2026-"):
            games[x["competition"], x["date"]].append((x, f.parent.name))
for spec in (D / "fixture_keys.txt").read_text(encoding="utf-8-sig").splitlines():
    n, md, h, a = spec.split()
    card = f"P-{int(n):03}"
    d = "2026-" + md[:2] + "-" + md[2:]
    c = records[card]["competition"]
    matched = [
        (x, folder) for x, folder in games[c, d] if h in x["home"] and a in x["away"]
    ]
    if len(matched) != 1:
        raise ValueError((spec, matched))
    x, folder = matched[0]
    dates[card] = (d, x["home"], x["away"], "GAP_PROVIDER", folder + "/matches.csv")
legacy = {
    (x["canonical_id"], x["line_number"]): x
    for x in read(R / "historical_resolution/VIEW_ROWS.csv")
}
source_csv = {}
lines = []
group = defaultdict(list)
for raw in read(A / "history/reviewed_training_rows.csv"):
    key = raw["card"]
    record = records[key]
    n = int(key[2:])
    src = raw["source"]
    filename, i = src.rsplit(":", 1)
    view = key
    label = raw["rank"]
    if (key, i) in legacy and "PREDICTION_LOG_COMBINED.md" in filename:
        entry = legacy[key, i]
        view = entry["view_id"]
        label = entry["rank_label"]
        main[key] = (
            min(main.get(key, view), view)
            if key != "P-018"
            else "P-018/ORIGINAL_PRE_FIRST_BALL"
        )
    elif filename.endswith("/EFFECTIVE_SETTLEMENT_ROWS.csv"):
        if filename not in source_csv:
            source_csv[filename] = read(ROOT / filename)
        entry = source_csv[filename][int(i) - 2]
        assert entry.get("canonical_id", entry.get("event_id")) == key
        view = entry.get("local_key", key)
        label = entry.get("original_rank", entry.get("original_rank_type", ""))
    day, home, away, basis, ref = dates.get(key, ("", "", "", "UNVERIFIED", ""))
    rank = int(raw["rank"])
    text = raw["contract"].split(" [LOCAL-")[0]
    if text == "nan":
        text = ""
    match = re.search(r"(?i)\b(over|under)\b[ :]*([0-9]+(?:\.\d+)?)", text)
    spread = re.search(r"(?<![\d\w])([+−-]\d+(?:\.\d+)?)\b", text.split(" [")[0])
    value = match[2] if match else spread[1].replace("−", "-") if spread else ""
    row = {
        "card": key,
        "competition": record["competition"],
        "date": day,
        "home": home,
        "away": away,
        "rank": rank,
        "contract": raw["contract"] if text else "",
        "p": "" if raw["p"] == "nan" else raw["p"],
        "grade": raw["grade"],
        "family": raw["family"],
        "direction": match[1].upper() if match else raw["direction"],
        "source": src,
        "identity_basis": basis,
        "rank_basis": label,
        "line": value,
        "view": view,
        "cohort": raw["cohort"],
        "row_id": raw["row_id"],
        "identity_source": ref,
        "reporting_date": raw["date"],
        "title": record["title"],
    }
    lines.append(row)
    group[key, view].append(row)
write("lines.csv", lines)


def summarise(card, view, kind):
    rows = group.get((card, view), [])
    d = {
        "card": card,
        "view": view,
        "kind": kind,
        "competition": records[card]["competition"],
        "rows": len(rows),
        "unranked": sum(r["rank"] == 0 for r in rows),
    }
    status = []
    for rank in (1, 2):
        chosen = [x for x in rows if x["rank"] == rank and x["contract"]]
        r = chosen[0] if len(chosen) == 1 else {}
        grade = r.get("grade", "AMBIGUOUS" if chosen else "NO_RANK")
        d.update({f"rank{rank}_{k}": r.get(k, "") for k in ("contract", "p", "row_id")})
        d[f"rank{rank}_grade"] = grade
        status.append(grade)
    d["pair"] = (
        ["NEITHER", "SPLIT", "BOTH"][status.count("WIN")]
        if set(status) <= {"WIN", "LOSS"}
        else "UNAVAILABLE"
    )
    d["cohorts"] = "|".join(sorted({r["cohort"] for r in rows}))
    return d


views = []
for card, view in group:
    views.append(summarise(card, view, "LOGGED_VIEW"))
write("views.csv", views)
cards = []
for key, r in records.items():
    canonical = r["linked_record"] if r["category"] == "DRAFT_OVERLAP" else key
    choices = [v for k, v in group if k == canonical]
    view = key if key != canonical else main.get(canonical, "")
    if key == canonical and view not in choices:
        view = choices[0] if len(choices) == 1 else ""
    row = summarise(canonical, view, r["category"])
    row["record"] = key
    row["view_count"] = len(choices)
    row["status"] = r["status"]
    row["title"] = r["title"]
    cards.append(row)
write("cards.csv", cards)
stats = []
for name, block in [
    ("REGISTER", [r for r in cards if r["kind"] == "REGISTER_OR_COMBINED"]),
    ("RESERVED", [r for r in cards if r["kind"] == "RESERVED_PROVISIONAL"]),
    ("UNUSED", [r for r in cards if r["kind"] == "UNUSED"]),
    ("DRAFT_REFERENCES", [r for r in cards if r["kind"] == "DRAFT_OVERLAP"]),
    ("ALL_VIEWS", views),
]:
    tally = Counter(r["pair"] for r in block)
    stats.append(
        {
            "scope": name,
            "records": len(block),
            "both": tally["BOTH"],
            "split": tally["SPLIT"],
            "neither": tally["NEITHER"],
            "unavailable": tally["UNAVAILABLE"],
            "rank1_wins": sum(r["rank1_grade"] == "WIN" for r in block),
            "rank1_losses": sum(r["rank1_grade"] == "LOSS" for r in block),
            "rank2_wins": sum(r["rank2_grade"] == "WIN" for r in block),
            "rank2_losses": sum(r["rank2_grade"] == "LOSS" for r in block),
        }
    )
write("summary.csv", stats)
print(
    len(dates),
    len(lines),
    len(views),
    len(cards),
    [r["card"] for r in cards if not r["rows"]][:36],
)

assert len({r["row_id"] for r in lines}) == len(lines) == 3280
assert {r["record"] for r in cards if r["kind"] != "DRAFT_OVERLAP"} == {
    f"P-{i:03}" for i in range(1, 717)
}
assert len({r["record"] for r in cards if r["kind"] == "DRAFT_OVERLAP"}) == 43
by_cohort = []
for kind, cohort in sorted({(r["kind"], r["cohorts"]) for r in cards}):
    subset = [r for r in cards if (r["kind"], r["cohorts"]) == (kind, cohort)]
    counts = Counter(r["pair"] for r in subset)
    by_cohort.append(
        dict(
            kind=kind,
            cohort=cohort,
            records=len(subset),
            **{key: counts[key] for key in ["BOTH", "SPLIT", "NEITHER", "UNAVAILABLE"]},
        )
    )
write("cohorts.csv", by_cohort)
