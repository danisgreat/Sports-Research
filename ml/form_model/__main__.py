"""Train, verify and use the local models via python -m ml.form_model."""

import argparse
import json
import platform
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
from threadpoolctl import threadpool_limits

from ml import model_snapshot as snapshot

from .cards import card_predict, run_cards, select
from .games import FEATURES, NEUTRAL, ROOT, SCALES, digest, features, pool
from .pregame import plan
from .scorelines import lines, run_scores
from .train import interval, predict, run_games, scores

SNAPSHOT = date(2026, 12, 12)
DEFAULT = snapshot.FORM


def read(path):
    if path.parent == snapshot.FORM:
        return snapshot.read(path.parent, path.name)
    return json.loads(path.read_text(encoding="utf-8"))


def verify(folder, inputs=True):
    if folder == snapshot.FORM:
        return snapshot.verify(folder)
    manifest = read(folder / "manifest.json")
    for name, expected in manifest["outputs"].items():
        if digest(folder / name) != expected:
            raise ValueError(f"Changed model or result file: {name}")
    if inputs:
        for source in ["game_inputs", "card_inputs"]:
            for name, expected in read(folder / (source + ".json")).items():
                path = ROOT / name
                if (digest(path) if path.exists() else "MISSING") != expected:
                    raise ValueError(f"Changed input: {name}")
        for name, expected in manifest["code"].items():
            if digest(ROOT / name) != expected:
                raise ValueError(f"Changed source: {name}")
    return manifest["test"]


def finish(out):
    details = pd.read_csv(out / "games_2026.csv.gz")
    days = pd.to_datetime(details.date).map(pd.Timestamp.toordinal)
    delta = (details.p - details.y) ** 2 - (details.elo - details.y) ** 2
    test = {
        "winner": scores(details.y, details.p),
        "elo": scores(details.y, details.elo),
        "constant": scores(details.y, details.base),
        "comparison": interval(delta.to_numpy(), days),
    }
    package = Path(__file__).resolve().parent
    code = list(package.glob("*.py")) + [
        ROOT / "ml" / p
        for p in (
            "evaluation/card_history.py",
            "evaluation/effective_settlement.py",
            "card_training.py",
            "rank_v6.py",
        )
    ]
    manifest = {
        "evidence": "HISTORICAL_OUTCOME_EXPOSED_STUDY",
        "status": "RESEARCH_ONLY",
        "test": test,
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "sklearn": sklearn.__version__,
        },
        "code": {p.relative_to(ROOT).as_posix(): digest(p) for p in code},
        "outputs": {p.name: digest(p) for p in sorted(out.iterdir()) if p.is_file() and p.name != "manifest.json"},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")
    return verify(out)


def load_comp(folder, comp):
    sport = comp.split("/")[0].lower().replace(" ", "_")
    if sport not in SCALES:
        raise ValueError("Unknown sport. Use the competition names in competitions.csv.")
    data = read(folder / (sport + ".json"))
    if comp not in data["competitions"] or data["features"] != FEATURES:
        raise ValueError(f"Unknown competition or feature mismatch: {comp}")
    return data, data["state"][pool(comp)]


def forecast(folder, comp, first, second, day, neutral=False, surface="", pair=None):
    data, teams = load_comp(folder, comp)
    if day <= date.fromisoformat(data["through"]):
        raise ValueError("This model can only forecast dates after its training cutoff.")
    if first == second or first not in teams or second not in teams:
        raise ValueError("Need two distinct known participants. Check names with the teams command.")
    if (data["surfaces"] and surface not in data["surfaces"]) or (not data["surfaces"] and surface):
        raise ValueError(f"Check surface. Available surfaces: {data['surfaces']}")
    a, b = teams[first], teams[second]
    row = features(a, b, day.toordinal(), neutral or data["sport"] in NEUTRAL, surface)
    p = predict(data["model"], row)
    result = {
        "status": "RESEARCH_ONLY",
        "target": "winner_given_decisive_result",
        "date": str(day),
        "competition": comp,
        "first": first,
        "second": second,
        "p_first": p,
        "p_second": 1 - p,
        "elo_first": float(scipy.special.expit(row[1] + 0.25 * row[0])),
        "model": data["model"]["name"],
        "trained_through": data["through"],
        "last_competition_date": data["competitions"][comp],
        "histories": {
            team: {"games": teams[team]["n"], "last": str(date.fromordinal(teams[team]["last"]))}
            for team in (first, second)
        },
    }
    if pair is not None:
        handicap, direction, total = pair
        result["score_study"] = lines(
            folder, data, comp, first, second, row, float(handicap), float(total), direction
        )
    return result


def score_card(folder, path):
    frame = pd.read_csv(path, usecols=["sport", "family", "rank", "p", "contract"])
    if (
        frame.empty
        or frame.sport.nunique() != 1
        or frame[["sport", "family", "rank", "contract"]].isna().any().any()
        or frame.contract.duplicated().any()
        or frame["rank"].duplicated().any()
        or not frame["rank"].isin(range(1, len(frame) + 1)).all()
        or not ((frame.p > 0) & (frame.p < 1)).all()
    ):
        raise ValueError(
            "Expected one card, unique ranked contracts and stated probabilities strictly inside (0, 1)."
        )
    frame["card"] = "input"
    frame["q"] = card_predict(read(folder / "cards.json"), frame)
    frame["two_drivers"] = frame.index.isin(select(frame, 0.5).index)
    frame["floor_58"] = frame.index.isin(select(frame, 0.58).index)
    return {"status": "RESEARCH_ONLY", "rows": frame.drop(columns="card").to_dict("records")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=DEFAULT)
    commands = parser.add_subparsers(dest="command", required=True)
    training = commands.add_parser("train")
    training.add_argument("--out", type=Path, required=True)
    training.add_argument("--through", type=date.fromisoformat, default=SNAPSHOT)
    commands.add_parser("verify")
    commands.add_parser("plan").add_argument("file", type=Path)
    commands.add_parser("teams").add_argument("competition")
    card = commands.add_parser("card")
    card.add_argument("file", type=Path)
    game = commands.add_parser("game")
    game.add_argument("competition")
    game.add_argument("first")
    game.add_argument("second")
    game.add_argument("date", type=date.fromisoformat)
    game.add_argument("--neutral", action="store_true")
    game.add_argument("--surface", default="")
    game.add_argument("--pair", nargs=3, metavar=("FIRST_HANDICAP", "over_or_under", "TOTAL"))
    args = parser.parse_args()
    if args.command == "train":
        args.out.mkdir(parents=True, exist_ok=False)
        with threadpool_limits(2):
            for task, label in [(run_games, "game_inputs"), (run_cards, "card_inputs")]:
                inputs = task(args.out, args.through)
                (args.out / f"{label}.json").write_text(json.dumps(inputs, indent=2), encoding="utf-8")
            run_scores(args.out, args.through)
        result = finish(args.out)
    elif args.command == "plan":
        result = plan(args.file.read_text(encoding="utf-8-sig"))
    elif args.command == "verify":
        result = verify(args.folder)
    else:
        verify(args.folder, inputs=False)
        if args.command == "game":
            result = forecast(
                args.folder,
                args.competition,
                args.first,
                args.second,
                args.date,
                args.neutral,
                args.surface,
                args.pair,
            )
        elif args.command == "teams":
            result = sorted(load_comp(args.folder, args.competition)[1])
        else:
            result = score_card(args.folder, args.file)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
