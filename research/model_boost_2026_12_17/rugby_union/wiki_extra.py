"""Wikipedia season articles for competitions ESPN does not carry (Japan Top League / League One, Currie Cup 2023+, Pro D2).

Reuses the repository's checked parser and polite cached fetcher (ml.bulk.rugby_union / ml.bulk.rugby_league.Fetcher:
/wiki/ pages only, >= 1.2 s per request, refusals logged). Output: private wiki_games.csv (CC BY-SA 4.0 text, attribution:
the source_url column). Run: python3 research/model_boost_2026_12_17/rugby_union/wiki_extra.py
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from ml.bulk.rugby_league import Fetcher  # noqa: E402
from ml.bulk.rugby_union import _nh, build_wiki  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union"
SEEDS = {
    "Rugby Union/Japan League One": [(str(y), [f"{y}–{str(y + 1)[2:]} Top League", f"{y} Top League"]) for y in range(2011, 2020)]
    + [("2020", ["2020 Top League"]), ("2021", ["2021 Top League"]), ("2022", ["2022 Japan Rugby League One – Division 1"])]
    + [(_nh(y), [f"{_nh(y)} Japan Rugby League One – Division 1"]) for y in (2022, 2023, 2024, 2025)],
    "Rugby Union/Currie Cup": [(str(y), [f"{y} Currie Cup Premier Division", f"{y} Currie Cup"]) for y in (2023, 2024, 2025, 2026)],
    "Rugby Union/Pro D2": [(_nh(y), [f"{_nh(y)} Rugby Pro D2 season"]) for y in range(2011, 2026)],
}

if __name__ == "__main__":
    f = Fetcher(PRIV / "raw/wiki_cache", "rugby_union_boost", delay=1.2)
    out = build_wiki(f, seeds=SEEDS, french_seeds={})
    f.close()
    g = pd.DataFrame(out["games"])
    g.to_csv(PRIV / "wiki_games.csv", index=False)
    pd.DataFrame(out["attempts"]).to_csv(PRIV / "wiki_attempts.csv", index=False)
    print(len(g), "games;", g.groupby(["competition", "season"]).size().to_string() if len(g) else "")
