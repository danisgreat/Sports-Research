"""Local joint score research. Example commands in research/sport_models/README.md."""

import argparse
import json
from datetime import date
from pathlib import Path

from threadpoolctl import threadpool_limits

from ml import model_snapshot as snapshot

from . import cricket, requests
from .data import SPORTS
from .engine import train
from .forecast import game, read, t20, verify
from .replay import run


def pair_rows(s, x, y):
    sides = ("OVER", "UNDER") if s == "soccer" else ("HOME", "AWAY")
    a = [
        {
            "label": "L1",
            "family": "PERIOD" if s == "soccer" else "HANDICAP",
            "side": side,
            "line": -x if side == "AWAY" else x,
            "period": "FIRST_HALF" if s == "soccer" else "FULL",
        }
        for side in sides
    ]
    return a + [{"label": "L2", "family": "TOTAL", "side": side, "line": y} for side in ("OVER", "UNDER")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=snapshot.SPORT)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("train", "verify", "example", "replay"):
        sub.add_parser(action)
    sub.add_parser("groups").add_argument("sport", choices=SPORTS)
    for name in ["context", "research", "capture"]:
        p = sub.add_parser(name)
        p.add_argument("file", type=Path)
        if name == "research":
            p.add_argument("context", type=Path)
        if name == "capture":
            p.add_argument("--out", type=Path, required=True)
    for action in ("t20", "pair"):
        p = sub.add_parser(action)
        if action == "pair":
            p.add_argument("sport", choices=[s for s in SPORTS if s not in {"cricket", "corners"}])
            p.add_argument("--neutral", action="store_true")
        p.add_argument("group")
        p.add_argument("first", help="Batting first in T20, home or first-listed otherwise")
        p.add_argument("second")
        p.add_argument("day", type=date.fromisoformat)
        if action == "t20":
            p.add_argument("--six", required=True, type=float)
            p.add_argument("--twenty", required=True, type=float)
            p.add_argument("--venue", default="")
            p.add_argument("--squads", type=Path)
        else:
            p.add_argument(
                "line", type=float, help="First half goals for soccer, signed first side handicap otherwise"
            )
            p.add_argument("total", type=float)
    args = parser.parse_args()
    folder = args.folder
    if folder == snapshot.SPORT and args.action in {"train", "replay"}:
        raise ValueError(
            "Use --folder with local sources for training or replay. See research/sport_models/replay.csv for saved results."
        )
    if args.action == "train":
        with threadpool_limits(1):
            train(folder)
            cricket.train_cricket(folder)
        return verify(folder)
    if args.action == "verify":
        return verify(folder)
    if args.action == "replay":
        verify(folder)
        return json.loads(run(folder).to_json(orient="records"))
    if args.action == "example":
        return read(folder, "t20_report.json")["example"]
    if args.action == "groups":
        if args.sport == "cricket":
            return sorted(read(folder, "t20_phases.json")["archives"]["form"])
        return sorted(read(folder, args.sport + ".json")["archive"])
    if args.action == "t20":
        squads = json.loads(args.squads.read_text(encoding="utf-8-sig")) if args.squads else None
        return t20(
            folder, args.group, args.first, args.second, args.day, args.six, args.twenty, args.venue, squads
        )
    if args.action == "pair":
        return game(
            folder,
            args.sport,
            args.group,
            args.first,
            args.second,
            args.day,
            pair_rows(args.sport, args.line, args.total),
            args.neutral,
        )
    text = args.file.read_text(encoding="utf-8-sig")
    if args.action == "context":
        return requests.context_template(text)
    if args.action == "capture":
        return requests.collect(text, args.out)
    return requests.process(text, json.loads(args.context.read_text(encoding="utf-8-sig")), folder)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2, allow_nan=False))
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from exc
