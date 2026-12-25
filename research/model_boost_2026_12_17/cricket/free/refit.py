"""Refit the served cricket model from the hand-over folder, with one command. About 10 minutes on a free computer.

    python refit.py C:/path/to/final_training            rebuild table and models in <folder>/work, then compare with params/retrain.json
    python refit.py C:/path/to/final_training --ship     the same, then replace params/retrain.json (only after a deliberate change)

Steps: ratings replayed over innings.parquet, players.parquet, the two Wikipedia files and gap_fill_rows.csv.gz (rows with in_ratings only); the 17 mean models fitted for every year 2012-2026
and on everything; spreads, chase settings, over-10 correction, ratings. Training cutoff 22 Dec 2026 12:00 AM AEDT = 2026-12-21T13:00Z."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(folder, ship):
    env, t0 = dict(os.environ, CRICKET_TRAINING=str(folder), PYTHONUTF8="1"), time.time()
    for step in ([HERE / "retrain.py", "table"], [HERE / "retrain.py", "fit", "R"]):
        subprocess.run([sys.executable, *map(str, step)], env=env, check=True)
        print("done:", step[0].name, *step[1:], round(time.time() - t0), "s", flush=True)
    return subprocess.run([sys.executable, str(HERE / "build_retrain.py"), "write" if ship else "compare"], env=env).returncode


if __name__ == "__main__":
    where = Path(sys.argv[1]).resolve()
    if not (where / "innings.parquet").exists():
        raise SystemExit(f"{where} has no innings.parquet: give the final_training folder")
    raise SystemExit(main(where, "--ship" in sys.argv[2:]))
