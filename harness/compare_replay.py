"""Score a completed exam directory separately from frozen qualification.

Run from the project root with python -m harness.compare_replay REPLAY_DIR.
Every game has equal weight, regardless of the number of priced lines.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from harness.score import logloss, paired, brier
from ml.boost.pairs import shrink


def summary(frame):
    keys = ["sport", "game", "family", "line"]
    cricket = frame.sport == "Cricket"
    if cricket.any():
        if "team_side" not in frame or not frame.loc[cricket, "team_side"].isin(["home", "away"]).all():
            raise ValueError("Cricket needs the batting side from the replay")
        keys.append("team_side")
    if frame.duplicated(keys).any():
        raise ValueError("Duplicate game/contract identity")
    if not frame.y.isin([0, 1]).all() or not all(frame[c].between(0, 1).all() for c in ("base", "free")):
        raise ValueError("Invalid outcome or probability")
    out = []
    for label, group in [("All", frame), *frame.groupby("sport")]:
        y = group.y.to_numpy()
        game = group.sport + "|" + group.game
        base = group.base.to_numpy()
        raw = group.free.to_numpy()
        adjusted = np.where(group.family == "WINNER", raw, shrink(raw))
        for name, prediction in [("raw", raw), ("record", adjusted)]:
            row = {"sport": label, "method": name, "games": game.nunique(), "rows": len(y)}
            for metric, loss in [("log_loss", logloss), ("brier", brier)]:
                result = paired(prediction, base, y, game, loss=loss)
                row[metric] = {key: result[key] for key in ("diff", "lo", "hi")}
            out.append(row)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    metadata = {}
    frames = []
    for f in sorted(args.directory.glob("*_*of*.json")):
        meta = json.loads(f.read_text(encoding="utf8"))
        metadata[f.stem] = meta
        if meta["priced"]:
            frame = pd.read_csv(f.with_suffix(".csv"))
            if frame.game.nunique() != meta["priced"]:
                raise ValueError(f"Game count mismatch in {f.name}")
            frames.append(frame)
    if not frames:
        parser.error("No paired forecasts to score")
    print(json.dumps({"comparator": "bundled base", "qualification": False,
                      "runs": metadata, "comparisons": summary(pd.concat(frames, ignore_index=True))},
                     allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
