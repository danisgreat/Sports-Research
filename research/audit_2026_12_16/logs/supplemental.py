"""Keep the later, different export under the reused filename separate."""

import csv
import hashlib
import io
import json
import zipfile
from collections import Counter
from decimal import Decimal

from reconcile import HERE, TABLES, check, save

DIGEST = "d5d8efc4e07edc7876486518505d24514fc759327eb5b51d13b6fad086288110"


def tables():
    data = (HERE / "originals" / (DIGEST + ".zip")).read_bytes()
    check(hashlib.sha256(data).hexdigest() == DIGEST, "archive changed")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        check(z.testzip() is None, "CRC")
        return {
            n: list(csv.DictReader(io.StringIO(z.read(n + ".csv").decode("utf-8-sig"))))
            for n in TABLES
        }


def main():
    pack = tables()
    fixtures = pack["fixtures"]
    ids = {f["fixture_id"] for f in fixtures}
    check(len(ids) == len(fixtures) == 21, "fixture count")
    for rows in pack.values():
        check({r["fixture_id"] for r in rows} == ids, "references")
    with (HERE / "games.csv").open(encoding="utf8") as f:
        check(
            not ids.intersection(r["fixture_id"] for r in csv.DictReader(f)), "overlap"
        )
    checks = {}
    if (HERE / "approved_score_checks.csv").exists():
        with (HERE / "approved_score_checks.csv").open(encoding="utf8") as f:
            checks = {r["fixture_id"]: r for r in csv.DictReader(f)}
    results = {r["fixture_id"]: r for r in pack["official_results"]}
    grades = {r["outcome_id"]: r["grade"] for r in pack["settlement_grades"]}
    games = []
    markets = []
    pairs = []
    for f in fixtures:
        fid = f["fixture_id"]
        r = results[fid]
        m = [
            row
            for row in pack["market_forecasts"]
            if row["fixture_id"] == fid and row["model_variant"] == "primary"
        ]
        j = [
            row
            for row in pack["joint_probabilities"]
            if row["fixture_id"] == fid and row["model_variant"] == "primary"
        ]
        check(len(m) == len(j) == 4, fid)
        a, b = r["team_1_score"], r["team_2_score"]
        match = "SOURCE_ARCHIVE_ONLY"
        if fid in checks:
            v = checks[fid]
            check(f["team_1"] in (f["away_team"], f["home_team"]), fid)
            ordered = (
                (v["away_score"], v["home_score"])
                if f["team_1"] == f["away_team"]
                else (v["home_score"], v["away_score"])
            )
            match = "SCORE_MATCH" if (a, b) == ordered else "REVIEW_SCORE"
        for row in m:
            mid = row["outcome_id"]
            side = row["side"]
            verdict = ""
            if r["result_status"] == "FINAL":
                x, y = int(a), int(b)
                if side in ("A", "B"):
                    d = x - y if side == "A" else y - x
                    if row["market_type"] == "spread":
                        d += Decimal(row["line"])
                else:
                    d = (x + y - Decimal(row["line"])) * (1 if side == "O" else -1)
                verdict = "WIN" if d > 0 else "LOSS" if d < 0 else "PUSH"
            if fid == "CA:40721":
                p = json.loads(r["period_results"])
                check(
                    p["first_innings_complete"]
                    and p["first_batting_team"] == "Adelaide Strikers",
                    fid,
                )
                d = (
                    p["first_innings_runs_" + row["period"].split("_")[-1]]
                    - Decimal(row["line"])
                ) * (1 if side == "O" else -1)
                verdict = "WIN" if d > 0 else "LOSS"
            check(verdict == grades[mid], mid)
            markets.append(
                {**row, "recomputed_grade": verdict, "forecast_scoring_eligible": False}
            )
        selected = ""
        for row in j:
            labels = [grades[row["outcome_1_id"]], grades[row["outcome_2_id"]]]
            n = labels.count("WIN") if all(labels) else ""
            if row["legs_correct"]:
                check(str(n) == row["legs_correct"], row["joint_id"])
            if row["joint_id"] == f["selected_joint_id"]:
                selected = n
            pairs.append(
                {**row, "recomputed_legs": n, "forecast_scoring_eligible": False}
            )
        games.append(
            {
                **f,
                "score_1": a,
                "score_2": b,
                "source_quality": r["source_quality"],
                "score_check": match,
                "selected_legs_correct": selected,
                "training_eligible": False,
                "forecast_scoring_eligible": False,
            }
        )
    save("supplemental_games.csv", games)
    save("supplemental_markets.csv", markets)
    save("supplemental_joint.csv", pairs)
    print(
        Counter(g["competition"] for g in games),
        Counter(g["score_check"] for g in games),
        Counter(g["selected_legs_correct"] for g in games),
        Counter(grades.values()),
    )
    print(
        sum(bool(r["probability"]) for r in markets),
        sum(bool(r["probability"]) for r in pairs),
    )


if __name__ == "__main__":
    main()
