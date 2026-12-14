"""Offline synthetic requests for all ten local models. This never captures live events."""

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.pair_lab.history import LANES
from ml.sport_models import requests

from . import REPORT
from .fit import digest, inputs
from .log import fixture, render, run, settlement, template
from .outcomes import load

NOW = datetime(2026, 12, 14, 2, tzinfo=timezone.utc)
GROUPS = [
    ("Basketball/NBL", "Adelaide 36ers", "Tasmania JackJumpers"),
    ("Soccer/Premier League", "Manchester United FC", "Coventry City FC"),
    ("Cricket/ILT20", "MI Emirates", "Dubai Capitals"),
    ("Tennis/ATP Challenger Tour|3|Hard", "Jonáš Forejtek", "Marvin Möller"),
    ("Ice Hockey/Liiga", "Pelicans", "Jokerit"),
    ("Rugby League/Internationals", "Australia", "New Zealand"),
    ("Rugby Union/Premiership", "Bristol Bears", "Saracens"),
    ("American Football/NCAA FBS", "Vanderbilt Commodores", "Alabama Crimson Tide"),
    ("Baseball/MLB", "Chicago Cubs", "St. Louis Cardinals"),
    ("Australian Football/AFL", "Carlton", "Richmond"),
]


def examples():
    from ..data import ROOT

    raw = (ROOT / "research/form_model/example_requests.txt").read_text(encoding="utf8")
    blocks = raw.split("-----")
    blocks[2] = (
        blocks[2]
        .replace(
            "Australia vs England, 3rd T20 match",
            "MI Emirates vs Dubai Capitals, ILT20",
        )
        .replace("Australia 1st", "Emirates 1st")
        .replace("192.5", "176.5")
        .replace("58.5", "54.5")
    )
    for i, comp, total, hand in [
        (6, "Premiership", "45.5", "3.5"),
        (8, "MLB", "8.5", "1.5"),
        (9, "AFL", "168.5", "8.5"),
    ]:
        _, a, b = GROUPS[i]
        blocks[i] = (
            blocks[i]
            .replace("Competition,", comp + ",")
            .replace("Team A ML/Spread", a + " -" + hand)
            .replace("Team B ML/Spread", b + " +" + hand)
            .replace("Team A", a)
            .replace("Team B", b)
            .replace("X.X", total)
        )
    text = "\n-----\n".join(blocks)
    return "\n".join(
        "Estimated Game Time Start: 18 December 2026, 7:30 PM AEDT (can be delayed so continue the process as normal)"
        if line.startswith("Estimated Game Time Start:")
        else line
        for line in text.splitlines()
    )


def synthetic(text):
    contexts = template(text)
    for i, (ctx, item, (g, a, b)) in enumerate(
        zip(contexts, requests.research_plan(text, NOW)["events"], GROUPS, strict=True)
    ):
        ctx.update(
            event_id="MOCK-" + str(i),
            source_start=item["game"]["scheduled_start"],
            first=a,
            second=b,
            group=g,
            actual_home="NEUTRAL" if i in [2, 3, 5] else "HOME",
            phase="tournament" if i in (3, 5) else "regular_season",
            format="T20" if i == 2 else "3" if i == 3 else "",
        )
        for ev in ctx["evidence"].values():
            ev.update(
                status="CONFIRMED",
                published=NOW.isoformat(),
                observed=NOW.isoformat(),
                value="mock",
                source="https://example.invalid/fixture",
            )
        obs = ctx["evidence"]
        obs["fixture"]["value"] = fixture(item, ctx)
        obs["settlement"]["value"] = settlement(item)
        obs["not_started"]["value"] = "NOT_STARTED"
        if i == 2:
            obs["conditions"]["value"] = "FULL_20"
            obs["toss"]["value"] = "HOME"
        if i == 3:
            obs["surface"]["value"] = "Hard"
    return contexts


def benchmark():
    t = pd.read_csv(REPORT / "sports.csv")
    previous = pd.read_csv(REPORT.parent / "conditional_2026_12_13/sports.csv")
    x = t.merge(
        previous[["sport", "conditional", "games", "released"]],
        on="sport",
        validate="1:1",
    )
    if (
        len(x) != 10
        or not x.tests.eq(x.games).all()
        or not np.allclose(x.released, x.baseline)
    ):
        raise ValueError("Comparison cohort changed")
    x["vs_conditional"] = x.new - x.conditional
    print(x[["sport", "new", "conditional", "vs_conditional"]].to_string(index=False))
    save(
        "comparison.csv",
        x[
            [
                "sport",
                "tests",
                "baseline",
                "conditional",
                "new",
                "vs_conditional",
                "low",
                "high",
            ]
        ].to_csv(index=False, lineterminator="\n"),
    )


def save(name, txt):
    path = REPORT / name
    if path.exists() and path.read_bytes() != txt.encode():
        raise ValueError("Changed " + name)
    if not path.exists():
        path.write_bytes(txt.encode())


def verify_manifest():
    from ..data import ROOT

    here = Path(__file__).resolve().parent
    files = [
        *here.glob("*.py"),
        here.parent / "__main__.py",
        here.parents[1] / "tests/test_refresh.py",
        here.parents[1] / "tests/test_refresh_portable.py",
        *(p for p in REPORT.iterdir() if p.is_file() and p.name != "manifest.csv"),
    ]
    rows = [
        {"file": p.relative_to(ROOT).as_posix(), "sha256": digest(p)}
        for p in sorted(files)
    ]
    raw = pd.DataFrame(rows).to_csv(index=False, lineterminator="\n")
    dest = REPORT / "manifest.csv"
    if not dest.exists() and "--write" not in sys.argv:
        raise ValueError("Missing research manifest")
    save("manifest.csv", raw)
    print("Checked", len(rows), "source and report files")


def main():
    for s in LANES:
        blob = load(s)
        if inputs(s) != blob["inputs"]:
            raise ValueError("Changed source " + s)
        if any(
            max(row["known"]) > datetime.fromisoformat(blob["through"]).toordinal()
            for row in blob["archive"].values()
        ):
            raise ValueError("Result cutoff")
    benchmark()
    text = examples()
    events = run(text, synthetic(text), NOW, synthetic=True)
    results = []
    for event in events:
        if "forecast" not in event:
            raise ValueError((event["game"]["sport"], event["reason"]))
        f = event["forecast"]
        if len(f["pairs"]) != 1 or len(f["sides"]) != 4:
            raise ValueError(event["game"]["sport"])
        p = f["pairs"][0]
        diff = max(abs(c["probability"] - c["simulation"]) for c in p["cells"])
        if (
            len(p["cells"]) != 4
            or diff > 0.01
            or p["any_push"]
            or abs(sum(c["probability"] for c in p["cells"]) - 1) > 1e-10
        ):
            raise ValueError("Mass or simulation check")
        results.append(
            {
                "group": f["group"],
                "sample": f["history_games"],
                "tested": bool(f["test"]),
                "sides": len(f["sides"]),
                "unavailable": len(f["unavailable"]),
                "joint": len(p["cells"]),
                "draws": f["draws"],
                "max_difference": diff,
            }
        )
    if render(events).count("### Four joint outcomes") != 10:
        raise ValueError("Missing table")
    demos = [render([event]).split("### Pregame evidence")[0] for event in events]
    comparison = run(text, synthetic(text), NOW, synthetic=True, comparison=True)
    for original, r in zip(events, comparison, strict=True):
        f = r["forecast"]
        if original["forecast"]["pairs"] != f["pairs"]:
            raise ValueError("Comparison changed probabilities")
        if (
            not f["test"]
            and f.get("comparison_unavailable")
            == "No earlier model for the exact group"
        ):
            continue
        if len(f["comparison"]["rows"]) != 4:
            raise ValueError("Missing earlier comparison")
    save(
        "comparison_examples.md",
        "# Hypothetical comparisons on the same markets\n\nAll games and evidence below are simulated.\n\n"
        + "\n".join(render([e]).split("### Pregame evidence")[0] for e in comparison),
    )
    save(
        "examples.md",
        "# Ten hypothetical game logs\n\nThese are software checks. The dates, tournament details, status and supporting evidence are simulated. No real fixtures are asserted.\n\n"
        + "\n".join(demos),
    )
    save(
        "synthetic_checks.csv",
        pd.DataFrame(results).to_csv(index=False, lineterminator="\n"),
    )
    print(pd.DataFrame(results).to_string(index=False))
    print(render(events[:1]).split("### Pregame")[0])
    verify_manifest()


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
