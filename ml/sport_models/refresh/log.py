"""Read-only pregame research. A source URL alone cannot establish an event fact."""

import hashlib
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

from ml import one_chat_ops

from .. import requests
from .outcomes import calculate


def tag(item):
    return hashlib.sha256(item["request"].encode()).hexdigest()


def settlement(item):
    return {r["label"]: r["endpoint"] for r in item["contracts"]}


def fixture(item, ctx):
    g = item["game"]
    return {
        "event_id": ctx["event_id"],
        "competition": g["competition"],
        "group": ctx["group"],
        "home": [g["home"], ctx["first"]],
        "away": [g["away"], ctx["second"]],
        "actual_home": ctx["actual_home"],
        "phase": ctx["phase"],
        "scheduled_start": g["scheduled_start"],
        "source_start": ctx["source_start"],
        "delayed_until": ctx["delayed_until"],
    }


def template(text):
    contexts = requests.context_template(text)
    for ctx, item in zip(contexts, requests.research_plan(text)["events"], strict=True):
        if "game" not in item:
            continue
        g = item["game"]
        ctx.update(
            event_id="",
            competition=g["competition"],
            actual_home="",
            source_start="",
            delayed_until="",
            phase="",
            format="",
            expected_endpoints=settlement(item),
        )
        ctx["evidence"]["settlement"]["value"] = {}
        ctx["evidence"]["fixture"]["value"] = fixture(item, ctx)
    return contexts


def check(item, ctx, now, synthetic=False):
    g = item["game"]
    if ctx["request_sha256"] != tag(item):
        raise ValueError("Request changed after evidence review")
    if not ctx["event_id"].strip() or ctx["competition"] != g["competition"]:
        raise ValueError("Confirm the exact event and competition")
    if any(re.search(r"\bML/Spread\b", line, re.IGNORECASE) for line in g["lines"]):
        raise ValueError("Choose ML or give a signed spread for each side")
    if g["native"] and ctx["event_id"] != g["native"]:
        raise ValueError("Event ID mismatch")
    if ctx["actual_home"] not in ["HOME", "AWAY", "NEUTRAL"]:
        raise ValueError("Confirm home side or neutral status")
    if ctx["phase"] not in ["regular_season", "postseason", "tournament"]:
        raise ValueError("Unconfirmed or unsupported game phase")
    if (
        ctx["actual_home"] != "HOME"
        and re.search(r"\s(?:@|at)\s", item["request"].splitlines()[0], re.IGNORECASE)
        and ctx["actual_home"] != "NEUTRAL"
    ):
        raise ValueError("Home team conflicts with @ notation")
    if g["neutral"] and ctx["actual_home"] != "NEUTRAL":
        raise ValueError("Neutral venue mismatch")
    ev = ctx["evidence"]
    if ev["fixture"]["value"] != fixture(item, ctx):
        raise ValueError(
            "Reviewed fixture does not match event, participants, phase or start"
        )
    expected = settlement(item)
    if ev["settlement"]["value"] != expected:
        raise ValueError("Verify settlement separately for each supplied market")
    # The exact dictionary was matched above. Use the common timing and status checks.
    temp = {
        **ctx,
        "evidence": {
            **ev,
            **{k: {**ev[k], "value": "confirmed"} for k in ("fixture", "settlement")},
        },
    }
    missing = requests.evidence_gaps(item, temp, now)
    for k in requests.requirements(item):
        src = urlsplit(ev[k]["source"])
        if src.scheme not in ("http", "https") or not src.hostname or src.username:
            missing.append(k)
        if not synthetic and (
            src.hostname in {"example.org", "example.com", "example.net", "localhost"}
            or (src.hostname or "").endswith(".invalid")
            or str(ev[k]["value"]).strip().upper()
            in {"MOCK", "UNAVAILABLE", "UNKNOWN", "TBD", "N/A"}
        ):
            missing.append(k)
    if missing:
        raise ValueError(
            "Missing or stale evidence for " + ", ".join(sorted(set(missing)))
        )
    start = datetime.fromisoformat(g["scheduled_start"])
    if now >= start:
        observed = datetime.fromisoformat(ev["not_started"]["observed"])
        updated = (
            datetime.fromisoformat(ctx["delayed_until"])
            if ctx.get("delayed_until")
            else None
        )
        if (
            not updated
            or updated.tzinfo is None
            or updated <= now
            or observed < start
            or datetime.fromisoformat(ev["fixture"]["observed"]) < start
        ):
            raise ValueError(
                "Scheduled start passed. Need a current delay and a verified later start"
            )
        start = updated
    elif ctx.get("delayed_until"):
        raise ValueError("Resolve schedule change before forecasting")
    source_start = datetime.fromisoformat(ctx["source_start"])
    if source_start.tzinfo is None or source_start != start:
        raise ValueError(
            "Verified competition start must match the current fixture instant"
        )
    return source_start


def identity(item, ctx):
    g = item["game"]
    s = g["sport"].lower().replace(" ", "_")
    if s == "australian_rules":
        s = "afl"
    prefix = "Australian Football" if s == "afl" else g["sport"]
    group = ctx["group"]
    if not group.startswith(prefix + "/"):
        raise ValueError("Wrong competition model")
    a, b = ctx["first"], ctx["second"]
    if not a.strip() or not b.strip() or a == b:
        raise ValueError("Require two resolved model names")
    if a == g["away"] or b == g["home"]:
        raise ValueError("Reversed participant mapping")
    rows = [dict(r) for r in item["contracts"]]
    neutral = ctx["actual_home"] == "NEUTRAL"
    if s == "cricket":
        if (
            ctx["format"] != "T20"
            or ctx["evidence"]["conditions"]["value"] != "FULL_20"
        ):
            raise ValueError("Confirm a full-length T20")
        bat = ctx["evidence"]["toss"]["value"]
        if bat not in ("HOME", "AWAY"):
            raise ValueError("Confirm first batting team")
        if bat == "AWAY":
            a, b = b, a
        ends = {
            "END_OF_COMPLETED_OVER_6": "SIX",
            "SCHEDULED_20_OVERS_OR_ALL_OUT": "TWENTY",
        }
        if len(rows) != 4 or set(settlement(item).values()) != set(ends):
            raise ValueError("Need a six and twenty over first-innings pair")
        for r in rows:
            team = re.split(
                r"\s+1st Innings Runs", r["request_excerpt"], flags=re.IGNORECASE
            )[0]
            if one_chat_ops._side(team, g["home"], g["away"]) != bat:
                raise ValueError("Requested team is not confirmed batting first")
            r["period"] = ends[r["endpoint"]]
    elif s == "tennis":
        if (
            len(group.split("|")) != 3
            or ctx["format"] != group.split("|")[1]
            or ctx["evidence"]["surface"]["value"] != group.split("|")[2]
        ):
            raise ValueError("Tennis surface or best-of mismatch")
    elif ctx["actual_home"] == "AWAY":
        a, b = b, a
        for r in rows:
            r["side"] = {"HOME": "AWAY", "AWAY": "HOME"}.get(r["side"], r["side"])
    for r in rows:
        if r["family"] == "WINNER":
            # Preserve a supplied half-point label even if the parser treats it as equivalent to ML.
            m = re.search(r"([+\-−]0?\.5)\s*;?$", r["request_excerpt"])
            if m:
                if s not in ("basketball", "ice_hockey", "baseball"):
                    raise ValueError("Check half-point settlement")
                r["display_line"] = float(m[1].replace("−", "-"))
    return s, group, a, b, rows, neutral


def run(
    text,
    contexts,
    now=None,
    draws=100000,
    seed=771,
    *,
    synthetic=False,
    comparison=False,
):
    now = now or datetime.now(timezone.utc)
    events = requests.research_plan(text, now)["events"]
    if len(contexts) != len(events):
        raise ValueError("Need one context per event")
    out = []
    for item, ctx in zip(events, contexts, strict=True):
        row = {"request": item["request"], "decision": "PASS", "as_of": now.isoformat()}
        out.append(row)
        if "game" not in item:
            row.update(status="CHECK_INPUT", reason=item["reason"])
            continue
        row.update(game=item["game"], contracts=item["contracts"])
        try:
            start = check(item, ctx, now, synthetic)
            s, group, a, b, contracts, neutral = identity(item, ctx)
            day = start.date()
            result = calculate(s, group, a, b, day, contracts, neutral, draws, seed)
            if now.date().isoformat() <= result["trained_through"]:
                raise ValueError("Fit cutoff must precede the evidence review")
            if comparison:
                from .compare import compare

                try:
                    result["comparison"] = compare(
                        result, s, group, a, b, day, contracts, neutral
                    )
                except (ValueError, KeyError, OSError, TypeError) as exc:
                    result["comparison_unavailable"] = str(exc)
            row.update(
                status="SYNTHETIC" if synthetic else "RESEARCH_ONLY",
                event_id=ctx["event_id"],
                start=start.astimezone(
                    datetime.fromisoformat(item["game"]["scheduled_start"]).tzinfo
                ).isoformat(),
                phase=ctx["phase"],
                evidence=ctx["evidence"],
                forecast=result,
            )
        except (
            ValueError,
            KeyError,
            TypeError,
            OSError,
            AttributeError,
            one_chat_ops.PrepareError,
        ) as exc:
            row.update(status="HOLD", reason=str(exc))
    return out


def pct(n):
    return f"{100 * n:.2f}%"


def escape(s):
    return str(s).replace("|", r"\|").replace("\n", " ")


def render(events):
    out = []
    for row in events:
        out.append("## " + escape(row["request"].splitlines()[0]))
        result = row.get("forecast")
        if not result:
            out.extend(["", "**PASS** — " + escape(row["reason"]), ""])
            continue
        f = result
        if row["status"] == "SYNTHETIC":
            out.append(
                "**Hypothetical test only. Fixture and evidence are simulated.**"
            )
        out.extend(
            [
                "",
                f"**Research only · PASS**  |  {escape(f['group'])}  |  {row['start']}",
                "",
                f"Checked {row['as_of']} · Event {escape(row['event_id'])} · {row['phase']} · {f['endpoint']}.",
                f"Fit through {f['trained_through']}. Last contributing games {' and '.join(f['last_games'])}.",
                f"Paired history {f['history_games']:,} games, effective sample {f['effective_games']:.1f}.",
            ]
        )
        u, v = f["means"]
        sport = row["game"]["sport"]
        if sport == "Cricket":
            out.append(
                f"Mean runs for {escape(f['first'])} after six overs {u:.2f}, after twenty {v:.2f}."
            )
        elif sport == "Soccer":
            out.append(f"Mean goals in the first half {u:.2f}, in regulation {v:.2f}.")
        else:
            out.append(
                f"Mean margin for {escape(f['first'])} {u:+.2f}, mean total {v:.2f}."
            )
        if not f["test"]:
            out.append(
                "**No separate 2026 benchmark for this competition and format.**"
            )
        elif f["test"]["new"] >= f["test"]["baseline"]:
            out.append(
                "**Higher historical probability error than the original model in this group.**"
            )
        out.append(
            "The fitted model uses historical form. Current lineups, news, weather and phase are checked for eligibility. They do not change the fitted probabilities."
        )
        out.extend(
            [
                "",
                "### Individual outcomes",
                "",
                "| Market | Supplied side | Win | Push | Loss |",
                "|---|---|---:|---:|---:|",
            ]
        )
        for r in f["sides"]:
            out.append(
                f"| {r['label']} | {escape(r['name'])} | {pct(r['win'])} | {pct(r['push'])} | {pct(r['loss'])} |"
            )
        for r in f["unavailable"]:
            out.append(f"| — | {escape(r['name'])} | Unavailable | — | — |")
        for r in f["unavailable"]:
            out.append(f"\n{escape(r['name'])} — {r['reason']}.")
        for p in f["pairs"]:
            out.extend(
                [
                    "",
                    "### Four joint outcomes",
                    "",
                    "| "
                    + p["labels"][0]
                    + " | "
                    + p["labels"][1]
                    + " | Joint probability | Simulation |",
                    "|---|---|---:|---:|",
                ]
            )
            for c in p["cells"]:
                out.append(
                    f"| {escape(c['first'])} | {escape(c['second'])} | {pct(c['probability'])} | {pct(c['simulation'])} |"
                )
            if p["any_push"]:
                out.append(
                    f"| At least one push | — | {pct(p['any_push'])} | {pct(p['simulated_push'])} |"
                )
        if "comparison" in f:
            comp = f["comparison"]
            out.extend(
                [
                    "",
                    "### Model comparison",
                    "",
                    f"Earlier model histories end {' and '.join(comp['last_games'])}.",
                    "",
                    "| Combination | Original | Previous conditional | Updated |",
                    "|---|---:|---:|---:|",
                ]
            )
            for c in comp["rows"]:
                out.append(
                    f"| {escape(c['first'])} + {escape(c['second'])} | {pct(c['original'])} | {pct(c['conditional'])} | {pct(c['updated'])} |"
                )
        if "comparison_unavailable" in f:
            out.append(
                "\nEarlier comparison unavailable — "
                + escape(f["comparison_unavailable"])
            )
        out.extend(
            [
                "",
                f"Simulated {f['draws']:,} joint paths with seed {f['seed']}. Probabilities use the full weighted distribution. Rounding can affect totals.",
                "",
                "### Pregame evidence",
                "",
            ]
        )
        for k, v in row["evidence"].items():
            out.append(
                f"- [{escape(k)}](<{v['source']}>) — {escape(v['value'])} (observed {v['observed']})"
            )
        out.append("")
    return "\n".join(out)
