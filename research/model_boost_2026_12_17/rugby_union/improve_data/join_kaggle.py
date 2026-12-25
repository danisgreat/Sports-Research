"""Join every rugby-union Kaggle archangel0x01 game (games.parquet v4, MIT) to the model's games table (source_ref).

Team names are mapped by votes from the market round's 10,265 matched pairs (closing/joined_private.csv), then every
Kaggle union game is matched on date (+-1 day) and the mapped team pair (either orientation), with a token-overlap
fallback. Output (private): tables/kaggle_join.csv  game_id, source_ref, flipped, how.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import model as M  # noqa: E402

ROOT = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union"
PRIV = ROOT / "improve_data"
KG = ROOT / "closing/raw/kaggle_archangel0x01_rugby/games.parquet"
DROP = {"rc", "rugby", "club", "fc", "the", "de", "xv", "football", "stade", "union", "rfc", "cr"}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", s).split())


def toks(s):
    return set(norm(s).split()) - DROP


def build(d=None):
    d = M.load_games() if d is None else d
    k = pd.read_parquet(KG)
    k = k[k.sport.eq("union")].copy()
    k["day"] = pd.to_datetime(k.date).map(date.toordinal)
    j = pd.read_csv(ROOT / "closing/joined_private.csv", low_memory=False, usecols=["game_id", "ix", "flipped", "why"])
    j = j[j.why.eq("matched")].merge(k[["game_id", "home_team", "away_team"]], on="game_id")
    votes = defaultdict(Counter)
    for r in j.itertuples():
        x = d.loc[int(r.ix)]
        h, a = (x.away, x.home) if r.flipped else (x.home, x.away)
        votes[r.home_team][h] += 1
        votes[r.away_team][a] += 1
    kmap = {kn: c.most_common(1)[0][0] for kn, c in votes.items()}
    byday = defaultdict(list)
    for i, (dd, h, a) in enumerate(zip(d.day, d.home, d.away)):
        byday[dd].append(i)
    out = []
    for r in k.itertuples():
        cands = [i for dd in (r.day - 1, r.day, r.day + 1) for i in byday.get(dd, [])]
        best = None
        for i in cands:
            h, a = d.home.iat[i], d.away.iat[i]
            mh, ma = kmap.get(r.home_team), kmap.get(r.away_team)
            if mh == h and ma == a:
                best = (i, False, "name map", 3 - abs(d.day.iat[i] - r.day)); break
            if mh == a and ma == h:
                best = (i, True, "name map", 3 - abs(d.day.iat[i] - r.day)); break
            s1 = len(toks(r.home_team) & toks(h)) > 0 and len(toks(r.away_team) & toks(a)) > 0
            s2 = len(toks(r.home_team) & toks(a)) > 0 and len(toks(r.away_team) & toks(h)) > 0
            if (s1 or s2) and best is None:
                best = (i, s2 and not s1, "tokens", 0)
        if best is not None:
            i, fl, how, _ = best
            sc_ok = (d.home_score.iat[i], d.away_score.iat[i]) == ((r.away_score, r.home_score) if fl else (r.home_score, r.away_score))
            out.append(dict(game_id=r.game_id, source_ref=d.source_ref.iat[i], flipped=fl, how=how, score_agrees=bool(sc_ok)))
    J = pd.DataFrame(out)
    J = J.drop_duplicates("source_ref", keep="first").drop_duplicates("game_id", keep="first")
    PRIV.joinpath("tables").mkdir(parents=True, exist_ok=True)
    J.to_csv(PRIV / "tables/kaggle_join.csv", index=False)
    return J, k


if __name__ == "__main__":
    J, k = build()
    print(len(k), len(J), J.how.value_counts().to_dict(), "score agrees", J.score_agrees.mean())
