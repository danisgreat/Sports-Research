"""Replay recorded selections only. No new models, network calls or prospective writes."""

import csv
import hashlib
import io
from collections import Counter
from pathlib import Path
from statistics import mean

OUT = Path(__file__).resolve().parent
AUDIT = OUT.parents[1]
RESEARCH = AUDIT.parent
INTAKE = RESEARCH / "one_chat/intake/2026-12-06-1"
OLD = RESEARCH / "verification/audit_2026-12-06-2"
ZIP = AUDIT / "logs"
files = {}
events = []
pairs = []
sensitivity = []
views = []
sides = []


def require(test, value):
    if not test:
        raise ValueError(value)


def read(file):
    blob = file.read_bytes()
    files[file.relative_to(RESEARCH.parent).as_posix()] = hashlib.sha256(
        blob
    ).hexdigest()
    return list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig"))))


def save(name, rows):
    with (OUT / (name + ".csv")).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def event(
    cohort,
    card,
    event_id,
    comp,
    title,
    decision,
    basis,
    timing,
    eligible="NO",
    seq=False,
    exclusion="",
):
    row = {
        "cohort": cohort,
        "card_key": card,
        "event_id": event_id,
        "competition": comp,
        "matchup": title,
        "decision": decision,
        "selection_basis": basis,
        "timing": timing,
        "eligible_dec06": eligible,
        "in_dec06_sequence": int(seq),
        "exclusion_dec06": exclusion,
        "prospective_eligible": "NOT_REASSESSED" if cohort == "ONECHAT" else "NO",
        "has_pair": 0,
    }
    events.append(row)
    return row


def side(key, label, desc, prob, grade):
    return {"id": key, "label": label, "selection": desc, "p": prob, "grade": grade}


def pair(e, a, b, joint="", target=None):
    require(a["label"] != b["label"], e)
    require({a["grade"], b["grade"]} <= {"WIN", "LOSS"}, e)
    if target is None:
        e["has_pair"] = 1
        target = pairs
    n = int(a["grade"] == "WIN") + int(b["grade"] == "WIN")
    target.append(
        {
            **e,
            "id1": a["id"],
            "side1": a["selection"],
            "p1": a["p"],
            "grade1": a["grade"],
            "id2": b["id"],
            "side2": b["selection"],
            "p2": b["p"],
            "grade2": b["grade"],
            "joint_p": joint,
            "legs_won": n,
            "both_win": int(n == 2),
            "joint_brier": (float(joint) - int(n == 2)) ** 2 if joint else "",
        }
    )


def marginal(e, rows):
    if len(rows) < 2:
        return
    selected = sorted(rows, key=lambda r: (-float(r["p"]), r["label"]))[:2]
    pair(
        {
            **e,
            "selection_basis": "RETROSPECTIVE_LARGEST_STATED_MARGINALS",
            "has_pair": 1,
        },
        *selected,
        target=sensitivity,
    )


def key(r):
    return r["card_key"], r["label"], r["side"]


def onechat():
    for r in read(INTAKE / "MANIFEST.csv"):
        path = INTAKE / r["file"]
        require(hashlib.sha256(path.read_bytes()).hexdigest() == r["sha256"], path)
    cards = read(INTAKE / "CARDS.csv")
    picks = read(INTAKE / "PICKS.csv")
    history = {r["card_key"]: r for r in read(OLD / "COVERAGE.csv")}
    seq = {r["card_key"] for r in read(OLD / "SEQUENCE.csv")}
    grades = {}
    duplicates = 0
    for batch in (
        "2026-11-22-1",
        "2026-11-22-2",
        "2026-11-29-1",
        "2026-12-01-1",
        "2026-12-05-1",
        "2026-12-06-1",
        "2026-12-06-2",
        "2026-12-06-4",
        "2026-12-17-1",
    ):
        for g in read(RESEARCH / "one_chat/outcomes" / batch / "OUTCOMES.csv"):
            k = key(g)
            if k in grades:
                require(
                    (g["event_id"], g["grade"])
                    == (grades[k]["event_id"], grades[k]["grade"]),
                    k,
                )
                duplicates += 1
            grades[k] = {**g, "batch": batch}
    require(
        duplicates == 4
        and len(grades) == len(picks) == 194
        and set(map(key, picks)) == set(grades),
        "OneChat side coverage",
    )
    require(
        len(cards) == len({r["event_id"] for r in grades.values()}) == 44, "card count"
    )
    for c in cards:
        k = c["card_key"]
        cov = history[k]
        require(c["game_id"] == cov["game_id"] and c["status"] == "ADMITTED", k)
        mine = [r for r in picks if r["card_key"] == k]
        (eid,) = {grades[key(p)]["event_id"] for p in mine}
        ranked = {}
        fav = []
        for p in mine:
            r = grades[key(p)]
            selection = side(
                p["label"] + "_" + p["side"],
                p["label"],
                " ".join([p["family"], p["side"], p["line"]]).strip(),
                p["p"],
                r["grade"],
            )
            sides.append(
                {**p, "event_id": eid, "grade": r["grade"], "outcome_batch": r["batch"]}
            )
            if p["rank"]:
                require(p["favoured"] == "Y" and p["rank"] not in ranked, k)
                ranked[p["rank"]] = selection
            if p["favoured"] == "Y":
                fav.append(selection)
        require(set(ranked) == {str(i + 1) for i in range(len(ranked))}, k)
        when = c["request_at"][:10]
        version = (
            "RANK-v4"
            if when < "2026-11-30"
            else "RANK-v5"
            if when < "2026-12-04"
            else "RANK-v6"
        )
        e = event(
            "ONECHAT",
            k,
            eid,
            c["sport"] + "/" + c["competition"],
            c["home"] + " v " + c["away"],
            "RANKED_PAIR"
            if len(ranked) >= 2
            else "SINGLE_RANK"
            if ranked
            else "NO_RANK",
            version,
            cov["timing"],
            "YES" if cov["eligible"] == "Y" else "NO",
            k in seq,
            cov["exclusion"],
        )
        if len(ranked) >= 2:
            pair(e, ranked["1"], ranked["2"])
        marginal(e, fav)


def archives():
    for r in read(ZIP / "games.csv"):
        event(
            "ZIP",
            r["fixture_id"],
            r["fixture_id"],
            r["competition"],
            r["home"] + " v " + r["away"],
            "PASS",
            "NO_FORECAST",
            "UNREGISTERED",
        )
    markets = read(ZIP / "supplemental_markets.csv")
    joints = read(ZIP / "supplemental_joint.csv")
    require(
        len(markets) == len(joints) == 84
        and all(r["model_variant"] == "primary" for r in markets + joints),
        "primary ZIP",
    )
    for f in read(ZIP / "supplemental_games.csv"):
        fid = f["fixture_id"]
        e = event(
            "ZIP",
            fid,
            fid,
            f["competition"],
            f["team_1"] + " v " + f["team_2"],
            f["decision"] or "UNKNOWN",
            f["forecast_coverage"],
            f["formal_registration_status"],
        )
        choices = {
            r["outcome_id"]: side(
                r["outcome_id"],
                r["label"],
                r["original_outcome_text"],
                r["probability"],
                r["recomputed_grade"],
            )
            for r in markets
            if r["fixture_id"] == fid
        }
        require(len(choices) == 4, fid)
        if not f["selected_joint_id"]:
            continue
        available = [r for r in joints if r["fixture_id"] == fid and r["probability"]]
        (j,) = [r for r in available if r["joint_id"] == f["selected_joint_id"]]
        require(j["is_highest_ranked_joint"] == "true" and e["decision"] == "PASS", fid)
        if len(available) == 4:
            require(
                abs(sum(float(x["probability"]) for x in available) - 1) < 1e-6
                and j == max(available, key=lambda x: float(x["probability"])),
                fid,
            )
        pair(
            e, choices[j["outcome_1_id"]], choices[j["outcome_2_id"]], j["probability"]
        )
        require(str(pairs[-1]["legs_won"]) == j["recomputed_legs"], fid)
        if all(x["p"] for x in choices.values()):
            marginal(
                e,
                [
                    max(
                        [x for x in choices.values() if x["label"] == label],
                        key=lambda v: float(v["p"]),
                    )
                    for label in ("L1", "L2")
                ],
            )


def post_start():
    original = RESEARCH / "sport_models/game_logs/2026-12-14-nba-0022600354.csv"
    cells = read(original)
    grades = read(AUDIT / "settlement/nba_research_settlement.csv")
    require(
        len(cells) == len(grades) == 4
        and abs(sum(float(r["joint_probability"]) for r in cells) - 1) < 1e-8,
        "NBA outcomes",
    )
    top = max(cells, key=lambda r: float(r["joint_probability"]))
    e = event(
        "POST_START",
        top["event_id"],
        top["event_id"],
        top["competition"],
        top["home"] + " v " + top["away"],
        top["decision"],
        "MAX_SAVED_JOINT_CELL",
        top["timing"],
    )
    for c in cells:
        (g,) = [
            r
            for r in grades
            if all(
                r[col] == c[col]
                for col in (
                    "event_id",
                    "spread_team",
                    "spread_line",
                    "total_direction",
                    "total_line",
                    "joint_probability",
                )
            )
        ]
        require(
            g["original_sha256"] == hashlib.sha256(original.read_bytes()).hexdigest(), g
        )
        views.append(
            {
                **g,
                "original_joint_probability": c["original_joint_probability"],
                "previous_conditional_joint_probability": c[
                    "previous_conditional_joint_probability"
                ],
                "maximum_saved_cell": int(c == top),
            }
        )
        if c == top:
            pair(
                e,
                side(
                    c["spread_team"],
                    "SPREAD",
                    c["spread_team"] + " " + c["spread_line"],
                    c["spread_win_probability"],
                    g["spread_grade"],
                ),
                side(
                    c["total_direction"],
                    "TOTAL",
                    c["total_direction"] + " " + c["total_line"],
                    c["total_win_probability"],
                    g["total_grade"],
                ),
                c["joint_probability"],
            )


def main():
    onechat()
    archives()
    post_start()
    require(
        Counter(e["cohort"] for e in events)
        == {"ONECHAT": 44, "ZIP": 33, "POST_START": 1},
        "population",
    )
    require(
        len(pairs)
        == len({p["event_id"] for p in pairs})
        == sum(e["has_pair"] for e in events),
        "pair duplication",
    )
    totals = []

    def report(label, condition, source=pairs):
        eligible = [e for e in events if condition(e)]
        chosen = [r for r in source if condition(r)]
        wins = sum(r["both_win"] for r in chosen)
        complete = [r for r in chosen if r["joint_p"]]
        totals.append(
            {
                "population": label,
                "events": len(eligible),
                "pairs": len(chosen),
                "coverage": len(chosen) / len(eligible),
                "both": wins,
                "one": sum(r["legs_won"] == 1 for r in chosen),
                "neither": sum(r["legs_won"] == 0 for r in chosen),
                "both_per_pair": wins / len(chosen) if chosen else "",
                "first_leg_wins": sum(r["grade1"] == "WIN" for r in chosen),
                "second_leg_wins": sum(r["grade2"] == "WIN" for r in chosen),
                "joint_probabilities": len(complete),
                "mean_joint_p": mean(float(r["joint_p"]) for r in complete)
                if complete
                else "",
                "joint_brier": mean(r["joint_brier"] for r in complete)
                if complete
                else "",
            }
        )

    for cohort in ["ONECHAT", "ZIP", "POST_START"]:
        report(cohort, lambda e, cohort=cohort: e["cohort"] == cohort)
    report("ONECHAT_ELIGIBLE_DEC06", lambda e: e["eligible_dec06"] == "YES")
    report("ONECHAT_SEQUENCE_DEC06", lambda e: e["in_dec06_sequence"])
    for version in ("RANK-v4", "RANK-v5", "RANK-v6"):
        report(version, lambda e, version=version: e["selection_basis"] == version)
    for cohort in ("ONECHAT", "ZIP"):
        report(
            cohort + "_MARGINAL_SENSITIVITY",
            lambda e, cohort=cohort: e["cohort"] == cohort,
            sensitivity,
        )
    for name, data in [
        ("events", events),
        ("pairs", pairs),
        ("onechat_sides", sides),
        ("post_start_views", views),
        ("marginal_sensitivity", sensitivity),
        ("summary", totals),
    ]:
        save(name, data)
    save("sources", [{"path": k, "sha256": v} for k, v in sorted(files.items())])


if __name__ == "__main__":
    main()
