"""Read-only reconciliation of archived research records and source coverage."""

import re
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from .capture import CAP, HERE, ROOT
from .settle import read, write

A = HERE.parent
D = Path.home() / "sports_private_data/audit_20261216/league_supplements"
V = ROOT / "research/verification"
C = ROOT / "research/one_chat"


def dispositions(rows):
    register = "GAME_LOG_STATUS_CURRENT.md"
    lines = (ROOT / register).read_text(encoding="utf8").splitlines()
    log = "prediction logs/PREDICTION_LOG_COMBINED_7.md"
    logs = (ROOT / log).read_text(encoding="utf8").splitlines()
    closures = read(ROOT / "research/historical_resolution/RECORD_CLOSURES.csv")
    meta = read(ROOT / "research/historical_resolution/ROW_METADATA.csv")
    out = {}
    for r in rows:
        if r["grade"] != "UNRESOLVED":
            continue
        k = r["card"]
        if k in ("P-532", "P-583"):
            n, excerpt = (
                (3126, "P-532 was a no-forecast intake")
                if k == "P-532"
                else (9937, "No original numeric ranked rows")
            )
            assert excerpt in logs[n - 1]
            src = f"{log}:{n}" + (" | rechecks/kbo.md" if k == "P-583" else "")
            label = "NO_FORECAST" if k == "P-532" else "NO_RANKED_ROWS_KT_4_2"
        elif k == "P-418":
            (c,) = [z for z in closures if z["canonical_id"] == k]
            src = c["source_document"]
            assert (
                sha256((ROOT / src).read_bytes()).hexdigest()
                == c["source_document_sha256"]
            )
            label = c["closure_status"]
        else:
            n, line = next(
                (i, x) for i, x in enumerate(lines, 1) if x.startswith(f"| {k} |")
            )
            src = f"{register}:{n}"
            if k == "P-445":
                assert "CONDITION NOT MET" in line and any(
                    z["canonical_id"] == k
                    and z["rank"] == r["rank"]
                    and z["contract"] == r["contract"]
                    for z in meta
                )
                label = "NO_ACTION"
            elif "RESERVED / UNUSED" in line:
                label = "UNUSED"
            elif "CANONICAL ALIAS OF P-317" in line:
                label = "ALIAS_P317"
            elif "BLOCKED AT ISSUE" in line:
                label = "BLOCKED_AT_ISSUE"
            else:
                assert "ADMINISTRATIVE" in line
                label = "ADMINISTRATIVE"
        assert (r["rank"] == "0" and r["contract"] == "nan") or label == "NO_ACTION"
        out[r["row_id"]] = {
            "row_id": r["row_id"],
            "card": k,
            "rank": r["rank"],
            "contract": r["contract"],
            "original": r["grade"],
            "disposition": label,
            "evidence": src,
        }
    assert len(out) == 29
    write(HERE / "historical_dispositions.csv", list(out.values()))
    return out


def key(r):
    return r["card_key"], r["label"], r["side"]


def onechat():
    outcomes = {}
    rechecks = read(A / "rechecks/grades.csv")
    repeats = missing = 0
    for path in sorted(C.glob("outcomes/*/OUTCOMES.csv")):
        for r in read(path):
            k = key(r)
            if k in outcomes:
                assert outcomes[k] == r["grade"]
                repeats += 1
            outcomes[k] = r["grade"]
            file = CAP.parent / r["final_capture_path"]
            if file.is_file():
                assert (
                    sha256(file.read_bytes()).hexdigest() == r["final_capture_sha256"]
                )
            else:
                missing += 1
                assert any(
                    key(x) == k
                    and x["batch"] == path.parent.name
                    and x["original_sha"] == r["final_capture_sha256"]
                    and x["rechecked_grade"] == r["grade"]
                    for x in rechecks
                )
    picks = read(C / "intake/2026-12-06-1/PICKS.csv")
    assert (
        set(outcomes) == {key(r) for r in picks} and len(outcomes) == len(picks) == 194
    )
    print("Repeated sides, missing originals", repeats, missing)
    return outcomes


def crosswalk():
    hist = read(A / "history/reviewed_training_rows.csv")
    disp = dispositions(hist)
    for x in read(HERE / "cup_checks.csv"):
        for r in hist:
            if r["card"] != x["card"]:
                continue
            term = r["contract"].split("[")[0].lower()
            field = (
                "corners"
                if "corners" in term
                else "ht"
                if "first half" in term
                else "ft"
            )
            value = sum(float(x[field + "_" + s]) for s in ["home", "away"])
            direction, line = re.search(r"(over|under) ([0-9.]+)", term).groups()
            assert (
                "WIN" if (value > float(line)) == (direction == "over") else "LOSS"
            ) == r["grade"]
    outcomes = onechat()
    refs = {
        r.get("card_key") or r.get("record_key"): (
            r,
            str(f.relative_to(ROOT).as_posix()),
        )
        for f in V.glob("mini_import_P-*/ALL_RECORD_MAPPING.csv")
        for r in read(f)
    }
    archived = defaultdict(list)
    for name, col in [
        ("markets", "sporting_outcome"),
        ("supplemental_markets", "recomputed_grade"),
    ]:
        for r in read(A / f"logs/{name}.csv"):
            archived[r["fixture_id"]].append(r[col] or "HELD")
    result = []
    for row in read(A / "history/records.csv"):
        k = row["record"]
        link = ""
        if k.startswith("P-"):
            marks = [
                disp[r["row_id"]]["disposition"] if r["row_id"] in disp else r["grade"]
                for r in hist
                if r["card"] == k
            ]
            status = "HISTORICAL"
            src = "history/reviewed_training_rows.csv"
            if k == "P-316":
                link = "P-317"
        elif k in archived:
            marks = archived[k]
            status = "ZIP_SPORTING_ONLY"
            src = (
                "logs/"
                + ("supplemental_" if "supplemental" in row["source"] else "")
                + "markets.csv"
            )
        elif k == "0022600354":
            src = "settlement/nba_research_settlement.csv"
            marks = [
                "BOTH_WIN" if x["both_win"] == "1" else "PAIR_MISS"
                for x in read(A / src)
            ]
            status = "POST_START_PAIRS"
        elif any(t[0] == k for t in outcomes):
            marks = [v for t, v in outcomes.items() if t[0] == k]
            status = "ONECHAT_DISTINCT_SIDES"
            src = "research/one_chat/outcomes/*/OUTCOMES.csv"
        elif k == "MINI20261129T0949A-G0002":
            src = "research/verification/mini_import_P-704_P-716_2026-11-29-1/SUMMARY_ONLY_GRADES.csv"
            marks = [r["grade"] for r in read(ROOT / src) if r["card_key"] == k]
            status = "SUMMARY_ONLY_PENDING_CARD"
        elif k in refs:
            m, src = refs[k]
            link = m["canonical_id"] if m["canonical_id"].startswith("P-") else ""
            status = "REFERENCE_ONLY" if link else m["disposition"]
            marks = []
        else:
            assert k.startswith("LOCAL-20261112D3C239297F-")
            link = {"G0009": "P-657", "G0010": "P-658", "G0011": "P-659"}[
                k.split("-")[-1]
            ]
            status = "EVENT_LINK_ONLY"
            src = "research/verification/mini_import_P-639_P-659_2026-11-14-1/EVENT_FINALS.csv"
            assert link in (ROOT / src).read_text(encoding="utf8")
            marks = []
        result.append(
            dict(
                **row,
                status=status,
                linked_record=link,
                accounting=" ".join(
                    f"{a}={n}" for a, n in sorted(Counter(marks).items())
                ),
                held_sides=marks.count("HELD"),
                basis=src,
            )
        )
    assert len(result) == len({x["record"] for x in result}) == 849
    assert sum(x["held_sides"] for x in result) == 8
    print(Counter(x["status"] for x in result))
    write(HERE / "records.csv", result)
    return result


def coverage(records):
    extra = defaultdict(set)
    for f in ("SOCCER_MATCHES", "JAPAN_CUP", "CHARTED_PLAYERS"):
        for row in read(D / (f + ".csv")):
            assert "2011-12-16" <= row["date"] < "2026-12-15"
            extra[row["competition"]].add(row["date"][:4])
    for r in read(HERE / "league_receipts.csv") + read(HERE / "charted_receipts.csv"):
        assert sha256((CAP / r["sha256"]).read_bytes()).hexdigest() == r["sha256"]
    boxes = read(D / "WNBL_TEAM_GAME.csv")
    assert len(boxes) == 1200 and all(r["paired"] == "True" for r in boxes)
    events = read(A / "expanded/events.csv")
    chart = Counter(x["competition"] for x in read(D / "CHARTED_PLAYERS.csv"))
    baseline = {x["competition"]: x for x in read(A / "coverage.csv")}
    expanded = {x["competition"]: x for x in read(A / "expanded/summary.csv")}
    years = set(map(str, range(2011, 2027)))
    result = []
    for k, r in baseline.items():
        rows = [x for x in records if x["competition"] == k]
        missing = set(r["remaining_years_without_evidence"].split())
        new = (set(expanded.get(k, {}).get("years", "").split()) | extra[k]) & missing
        gaps = missing - new
        single = [e["card"] for e in events if e["competition"] == k]
        single.extend(
            x["record"] for x in rows if x["status"] == "ONECHAT_DISTINCT_SIDES"
        )
        if k == "Basketball/China NBL":
            single.append("SPORTYBELL:3879999")
        counts = Counter(x["status"] for x in rows)
        result.append(
            {
                "competition": k,
                "records": len(rows),
                "historical": counts["HISTORICAL"],
                "onechat": counts["ONECHAT_DISTINCT_SIDES"],
                "zip_requests": counts["ZIP_SPORTING_ONLY"],
                "held_sides": sum(x["held_sides"] for x in rows),
                "charted_player_rows": chart[k],
                "dated_slices": len(years - gaps),
                "added_slices": " ".join(sorted(new)),
                "missing_slices": " ".join(sorted(gaps)),
                "individual_finals": " ".join(single),
                "undated_team_boxes": len(boxes) if k == "Basketball/WNBL" else 0,
                "record_ids": " ".join(x["record"] for x in rows),
            }
        )
    assert len(result) == 173 and sum(x["records"] for x in result) == 847
    print(
        "Coverage",
        Counter(
            "all"
            if r["dated_slices"] == 16
            else "some"
            if r["dated_slices"]
            else "individual"
            if r["individual_finals"]
            else "undated"
            if r["undated_team_boxes"]
            else "gap"
            for r in result
        ),
    )
    print("New slices", sum(len(r["added_slices"].split()) for r in result))
    write(HERE / "coverage.csv", result)
    write(
        HERE / "private_manifest.csv",
        [
            {
                "file": p.name,
                "bytes": p.stat().st_size,
                "sha256": sha256(p.read_bytes()).hexdigest(),
            }
            for p in sorted(D.glob("*.csv"))
        ],
    )


if __name__ == "__main__":
    coverage(crosswalk())
