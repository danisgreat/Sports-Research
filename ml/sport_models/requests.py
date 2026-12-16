"""Use the existing message parser and permitted source reader. Do not treat a search hit as confirmation."""

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

from ml import one_chat, source_ladder
from ml.form_model.pregame import plan

from .data import ROOT
from .forecast import game, t20

NEEDS = {
    "Basketball": "rotation",
    "Cricket": "toss",
    "Ice Hockey": "goalies",
    "Tennis": "surface",
    "Baseball": "pitchers",
    "Soccer": "starting_xi",
    "American Football": "quarterback",
    "Rugby League": "final_team",
    "Rugby Union": "final_team",
    "Australian Rules": "late_changes",
}


def research_plan(text, now=None):
    packet = plan(text, now)
    for item in packet["events"]:
        # Preserve source text and hashes. A standalone OT note describes
        # the full-game endpoint. Hockey still requires shootout confirmation.
        raw = item["request"]
        if "game" not in item and re.match(r"Upcoming\s+(Basketball|Ice Hockey)\s+(Game|Match)\s*:", raw, re.I):
            stripped = re.sub(r"(?im)^[ \t]*\(including ot\)[ \t]*\r?$", "", raw)
            original = {}
            if re.match(r"Upcoming\s+Ice Hockey\b", raw, re.I):
                for line in stripped.splitlines():
                    canonical = re.sub(r"(?i)\s+-0\.5/ML$", " ML", line.strip())
                    if canonical != line.strip():
                        original[canonical] = line.strip()
                stripped = "\n".join(next((k for k, v in original.items() if v == line.strip()), line)
                                      for line in stripped.splitlines())
            if stripped != raw:
                (reviewed,) = plan(stripped, now)["events"]
                for row in reviewed.get("contracts", []):
                    row["request_excerpt"] = original.get(row["request_excerpt"], row["request_excerpt"])
                item.clear()
                item.update(reviewed, request=raw)
        sport = item.get("game", {}).get("sport")
        if sport == "Ice Hockey":
            item["warning"] = (
                "Confirm each market includes overtime and shootout. This model uses the final score only."
            )
        elif sport in ("Cricket", "Tennis", "Australian Rules"):
            item.pop("warning", None)
        elif sport == "Soccer":
            item["warning"] = "First half and full-time goals are supported. No live corner model."
    return packet


def collect(text, out):
    """Fetch candidate pages for future fixtures only. Store privately for subsequent evidence review."""
    if Path(out).resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("Keep external captures outside the repository")
    packet = research_plan(text)
    for n, item in enumerate(packet["events"], 1):
        if item["status"] != "VERIFY_FIXTURE_AND_PREGAME_STATUS":
            continue
        g = item["game"]
        scope = (
            "NCAA Football"
            if g["sport"] == "American Football" and g["competition"] == "NCAAF"
            else g["competition"]
        )
        by_need = source_ladder.ladders(g["sport"], scope, game=g)
        item["capture_results"] = {}
        for need, steps in by_need.items():
            if datetime.now(timezone.utc) >= datetime.fromisoformat(g["scheduled_start"]):
                item["status"] = "START_PASSED_VERIFY_DELAY_OR_ARCHIVE"
                break
            exact = [r for r in steps if r["tier"] != source_ladder.TIERS[6]]
            if not exact:
                item["capture_results"][need] = "NO_LISTED_SOURCE"
                continue
            capture = Path(out) / str(n) / need
            capture.mkdir(parents=True, exist_ok=False)
            item["capture_results"][need] = source_ladder.walk(exact, g, capture)
        item["status"] = "REVIEW_CAPTURES_BEFORE_USE"
    return packet


def requirements(item):
    g = item["game"]
    return ["fixture", "not_started", "settlement", "lineups", "conditions", "news", NEEDS[g["sport"]]]


def context_template(text):
    rows = []
    for item in research_plan(text)["events"]:
        if "game" not in item:
            rows.append({"error": item["reason"]})
            continue
        g = item["game"]
        rows.append(
            {
                "request_sha256": hashlib.sha256(item["request"].encode()).hexdigest(),
                "group": "",
                "first": g["home"],
                "second": g["away"],
                "venue": "",
                "neutral": g["neutral"],
                "evidence": {
                    k: {"status": "UNAVAILABLE", "value": "", "source": "", "published": "", "observed": ""}
                    for k in requirements(item)
                },
            }
        )
    return rows


def evidence_gaps(item, ctx, now):
    gaps = []
    for need in requirements(item):
        obs = ctx.get("evidence", {}).get(need, {})
        try:
            when = datetime.fromisoformat(obs["observed"])
            published = datetime.fromisoformat(obs["published"])
            if (
                not (
                    published <= when <= now
                    and obs["status"] == "CONFIRMED"
                    and obs["value"].strip()
                    and re.match(r"^https?://[^/]+", obs["source"])
                )
                or need == "not_started"
                and (obs["value"] != "NOT_STARTED" or (now - when).total_seconds() > 900)
            ):
                gaps.append(need)
        except (KeyError, TypeError, ValueError, AttributeError):
            gaps.append(need)
    return gaps


def process(text, contexts, folder, now=None, *, conditional=False):
    now = now or datetime.now(timezone.utc)
    events = research_plan(text, now)["events"]
    if len(events) != len(contexts):
        raise ValueError("Need one research context per request")
    for item, ctx in zip(events, contexts):
        if item["status"] != "VERIFY_FIXTURE_AND_PREGAME_STATUS":
            continue
        try:
            if hashlib.sha256(item["request"].encode()).hexdigest() != ctx["request_sha256"]:
                raise ValueError("Context belongs to a different request")
            g = item["game"]
            s = g["sport"].lower().replace(" ", "_")
            if s == "australian_rules":
                s = "afl"
            group = ctx["group"]
            prefix = "Australian Football" if s == "afl" else g["sport"]
            if not group.startswith(prefix + "/"):
                raise ValueError("Resolve the exact competition in the research context")
            first, second = ctx["first"], ctx["second"]
            day = datetime.fromisoformat(g["scheduled_start"]).date()
            gaps = evidence_gaps(item, ctx, now)
            item["evidence_gaps"] = gaps
            if s == "cricket":
                selected = [r for r in item["contracts"] if r["side"] == "OVER"]
                if len(selected) != 2 or {r["endpoint"] for r in selected} != {
                    "SCHEDULED_20_OVERS_OR_ALL_OUT",
                    "END_OF_COMPLETED_OVER_6",
                }:
                    raise ValueError("This model needs a T20 first-innings six and twenty over pair")
                bat = ctx["evidence"]["toss"].get("value")
                if "toss" in gaps or bat not in ("HOME", "AWAY"):
                    raise ValueError("Confirm which side bats first using the toss record")
                tag = one_chat._slug(g[bat.lower()]).upper().replace("-", "_")
                lines = {r["period"]: float(r["line"]) for r in selected}
                if set(lines) != {f"FIRST_INNINGS_{tag}", f"FIRST_INNINGS_{tag}_OVER_6"}:
                    raise ValueError("Supplied totals do not both name the confirmed first batting side")
                if bat == "AWAY":
                    first, second = second, first
                if ctx["evidence"]["conditions"].get("value") != "FULL_20" or "conditions" in gaps:
                    raise ValueError("Confirm the full 20-over allocation. Shortened matches are unsupported")
                result = t20(
                    folder,
                    group,
                    first,
                    second,
                    day,
                    lines[f"FIRST_INNINGS_{tag}_OVER_6"],
                    lines[f"FIRST_INNINGS_{tag}"],
                    ctx["venue"],
                    ctx.get("squads"),
                    **({"conditional": True} if conditional and not gaps else {}),
                )
            else:
                options = {"conditional": True, "phase": ctx.get("phase")} if conditional and not gaps else {}
                result = game(folder, s, group, first, second, day, item["contracts"], ctx["neutral"], **options)
            if gaps:
                result["decision"] = "PASS"
            item["study"] = result
            item["status"] = result["decision"]
        except (KeyError, TypeError, ValueError) as exc:
            item.update(status="PASS", reason=str(exc))
    return events
