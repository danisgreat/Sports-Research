"""Rebuild the 16 December retrospective request and outcome registers, offline."""

import csv
import hashlib
import io
import json
import sys
import zipfile
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "sports_research_audit_2026-12-16"
CHAT = "Sports_Research_Audit_This_Chat_2026-12-16_2204"
ARCHIVES = {
    "09bd308cb6f3a2737d6b168d5dc4ad2b419e015342bc1997ced4278dad0f3f72": [
        BASE,
        BASE + " (1)",
        BASE + " (2)",
    ],
    "b1a62c6e1e0d79f0ac00bfe5787e7db9b9ae5f8eca03aec00e77bf74251a3e81": [
        "Sports_Research_Audit_2026-12-16_20261216_214523"
    ],
    "59c284b4c1c269965f383e5aaeca4afbb310a931142e7b69aee5d71ff930d54d": [
        "Sports_Research_Audit_Current_2026-12-16_220643"
    ],
    "30695fc52ff741290b9ecbc0723c9ca71f70a0f3b5ba51c57c1ae0209b52410b": [
        CHAT,
        CHAT + " (1)",
    ],
}
TABLES = (
    "fixtures",
    "market_forecasts",
    "model_metadata",
    "official_results",
    "settlement_grades",
    "joint_probabilities",
    "evidence_sources",
)


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def save(name, rows):
    with (HERE / name).open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_packages(folder):
    manifest, packages = [], {}
    for digest, files in ARCHIVES.items():
        for name in files:
            blob = (folder / (digest + ".zip")).read_bytes()
            check(hashlib.sha256(blob).hexdigest() == digest, name)
            manifest.append(
                {
                    "file": name + ".zip",
                    "sha256": digest,
                    "bytes": len(blob),
                    "duplicate_of": "" if name == files[0] else files[0] + ".zip",
                }
            )
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            check(z.testzip() is None and len(z.namelist()) == 11, digest)
            packages[digest[:6]] = {
                t: list(
                    csv.DictReader(io.StringIO(z.read(t + ".csv").decode("utf-8-sig")))
                )
                for t in TABLES
            }
            log = json.loads(z.read("research_log.json").decode("utf-8-sig"))
            check(
                log["source_log_sha256"]
                == "74e170ab338d3fb4e3c6efb2ccdca5f5f967ce908e4cad78d69dc57e5638df96",
                digest,
            )
            raw = log.get("raw_project_log", log.get("source_log_snapshot"))
            if raw:
                original = (
                    (json.dumps(raw, indent=2) + "\n").replace("\n", "\r\n").encode()
                )
                check(
                    hashlib.sha256(original).hexdigest() == log["source_log_sha256"],
                    digest,
                )
                check(not raw["forecasts"] and not raw["settlements"], digest)
                check(len(raw["requests_without_forecast"]) == 12, digest)
                project = original
    return manifest, packages, project


def grade(m, result):
    if result["status"] != "FINAL":
        return "", "UNRESOLVED"
    market, side, line = m["market_family"], m["selection"], Decimal(m["line"])
    h, a = int(result["home"]), int(result["away"])
    if market == "HANDICAP":
        value = h - a if side == "HOME" else a - h
        delta = value + line
    else:
        prefix = {
            "TOTAL_GOALS": "",
            "TOTAL_POINTS": "",
            "FIRST_HALF_GOALS": "ht_",
            "TOTAL_CORNERS": "corners_",
        }[market]
        if not result[prefix + "home"] or not result[prefix + "away"]:
            return "", "UNRESOLVED"
        value = int(result[prefix + "home"]) + int(result[prefix + "away"])
        delta = (value - line) * (1 if side == "OVER" else -1)
    return value, "WIN" if delta > 0 else "LOSS" if delta < 0 else "PUSH"


def reconcile(folder):
    manifest, packages, project = read_packages(folder)
    current = packages["59c284"]
    fixtures = {f["fixture_id"]: f for f in current["fixtures"]}
    markets = {m["market_id"]: m for m in current["market_forecasts"]}
    direct, provenance, evidence, statuses = {}, [], [], []
    for key, pack in packages.items():
        ids = {f["fixture_id"] for f in pack["fixtures"]}
        for name in TABLES:
            check({r["fixture_id"] for r in pack[name]} == ids, (key, name))
        for name in ("fixtures", "model_metadata", "official_results"):
            check(len(pack[name]) == len(ids), (key, name))
        for f in pack["fixtures"]:
            fid = f["fixture_id"]
            for field in (
                "original_user_request",
                "home_team",
                "away_team",
                "original_market_lines_json",
            ):
                check(f[field] == fixtures[fid][field], (key, fid, field))
            scope = f.get("record_scope", f.get("provenance"))
            if scope in ("THIS_CONVERSATION", "CURRENT_CONVERSATION"):
                check(fid not in direct, fid)
                direct[fid] = key
            provenance.append(
                {
                    "package": key,
                    "fixture_id": fid,
                    "scope": scope,
                    "status": f.get("result_status", f.get("current_result_status")),
                }
            )
        for name in ("market_forecasts", "settlement_grades"):
            expected = {mid for mid, r in markets.items() if r["fixture_id"] in ids}
            check(
                Counter(r["market_id"] for r in pack[name]) == Counter(expected),
                (key, name),
            )
        for m in pack["market_forecasts"]:
            check(
                not any(
                    m.get(k)
                    for k in (
                        "probability",
                        "probability_win",
                        "win_probability",
                        "probability_push",
                        "push_probability",
                        "loss_probability",
                        "probability_loss",
                    )
                ),
                key,
            )
            check(m["registration_status"] == "UNREGISTERED_UNSUPPORTED", key)
        for j in pack["joint_probabilities"]:
            check(not j["joint_probability"], key)
        for model in pack["model_metadata"]:
            check(model["decision"] == "PASS / NO_FORECAST / RESEARCH_ONLY", key)
        for r in pack["official_results"]:
            check(r["official_final_verified"] == "False", key)
            statuses.append(
                {
                    "package": key,
                    "fixture_id": r["fixture_id"],
                    "home_live": r["live_snapshot_home_score"],
                    "away_live": r["live_snapshot_away_score"],
                    "url": r.get("source_url", r.get("status_source_url")),
                    "window_end": r.get(
                        "audit_observation_window_end", r.get("audit_retrieval_to_aedt")
                    ),
                }
            )
        for r in pack["evidence_sources"]:
            evidence.append(
                {
                    "package": key,
                    "fixture_id": r["fixture_id"],
                    "phase": r["evidence_phase"],
                    "url": r["source_url"],
                }
            )
    check(
        direct.keys() == fixtures.keys() and len(fixtures) == 12 and len(markets) == 52,
        "coverage",
    )
    with (HERE / "observations.csv").open(encoding="utf8") as f:
        outcomes = {r["fixture_id"]: r for r in csv.DictReader(f)}
    games, lines = [], []
    for fid, f in fixtures.items():
        model = next(m for m in current["model_metadata"] if m["fixture_id"] == fid)
        games.append(
            {
                "fixture_id": fid,
                "source_fixture_id": f["source_fixture_id"],
                "direct_package": direct[fid],
                "sport": f["sport"],
                "competition": f["competition"],
                "home": f["home_team"],
                "away": f["away_team"],
                "venue": f["venue"],
                "research_at": f["research_timestamp"],
                "scheduled": f["original_scheduled_start"],
                "club_start": f["club_announced_start"],
                "reported_start": f["verified_actual_start"],
                "decision": model["decision"],
                "reason": model["exclusion_reason"],
                "training_eligible": False,
                "forecast_scoring_eligible": False,
                "original_request": f["original_user_request"],
            }
        )
    grades = {}
    for mid, m in markets.items():
        fid = m["fixture_id"]
        value, outcome = grade(m, outcomes[fid])
        grades[mid] = outcome
        lines.append(
            {
                "fixture_id": fid,
                "market_id": mid,
                "period": m["period"],
                "family": m["market_family"],
                "side": m["selection"],
                "line": m["line"],
                "contract": m["original_line"],
                "sporting_value": value,
                "sporting_outcome": outcome,
                "forecast_probability": "",
                "forecast_grade": "",
                "training_eligible": False,
                "forecast_scoring_eligible": False,
            }
        )
    for pack in packages.values():
        for row in pack["settlement_grades"]:
            recorded = row.get("settlement_grade", row.get("grade"))
            check(
                not recorded or grades[row["market_id"]] == recorded, row["market_id"]
            )
    joint = []
    for j in current["joint_probabilities"]:
        components = [j["market_id_" + k] for k in "123" if j["market_id_" + k]]
        hits = []
        for mid in components:
            if mid.endswith("|HANDICAP|PUSH"):
                check(mid == "B.LEAGUE:506665|HANDICAP|PUSH", mid)
                hits.append(grades["B.LEAGUE:506665|HANDICAP|HOME|+3.0"] == "PUSH")
            else:
                hits.append(grades[mid] == "WIN")
        result = outcomes[j["fixture_id"]]
        joint.append(
            {
                "fixture_id": j["fixture_id"],
                "matrix": j["matrix_id"],
                "components": " & ".join(components),
                "joint_probability": "",
                "forecast_grade": "",
                "observed_cell": all(hits)
                if result["status"] == "FINAL"
                and all(grades.get(k) != "UNRESOLVED" for k in components)
                else "",
            }
        )
    check(
        len(joint) == 82 and len({j["components"] for j in joint}) == 82,
        "joint coverage",
    )
    for fid in fixtures:
        cells = [j for j in joint if j["fixture_id"] == fid]
        for matrix in {j["matrix"] for j in cells}:
            group = [j["observed_cell"] for j in cells if j["matrix"] == matrix]
            check(
                all(x == "" for x in group)
                or ("" not in group and group.count(True) == 1),
                (fid, matrix),
            )
    check(set(outcomes) == set(fixtures), "outcome keys")
    summary = []
    for g in games:
        fid = g["fixture_id"]
        result = outcomes[fid]
        sides = [r for r in lines if r["fixture_id"] == fid]
        summary.append(
            {
                "fixture_id": fid,
                "game": g["home"] + " vs " + g["away"],
                "status": result["status"],
                "score": (result["home"] + "-" + result["away"])
                if result["status"] == "FINAL"
                else "",
                "resolved_sides": sum(
                    r["sporting_outcome"] != "UNRESOLVED" for r in sides
                ),
                "unresolved_sides": sum(
                    r["sporting_outcome"] == "UNRESOLVED" for r in sides
                ),
                "winning_sides": " | ".join(
                    r["family"] + " " + r["side"] + " " + r["line"]
                    for r in sides
                    if r["sporting_outcome"] == "WIN"
                ),
                "pushes": " | ".join(
                    r["market_id"] for r in sides if r["sporting_outcome"] == "PUSH"
                ),
                "decision": g["decision"],
                "observed": result["observed_at"],
                "source": result["url"],
            }
        )
    for name, rows in (
        ("outcome_summary", summary),
        ("archives", manifest),
        ("games", games),
        ("markets", lines),
        ("joint", joint),
        ("provenance", provenance),
        ("live_snapshots", statuses),
        ("source_references", evidence),
    ):
        save(name + ".csv", rows)
    (HERE / "project_log.json").write_bytes(project)
    print(
        len(games),
        "games",
        len(lines),
        "market sides",
        Counter(grades.values()),
        len(joint),
        "joint cells",
    )


if __name__ == "__main__":
    reconcile(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "originals")
