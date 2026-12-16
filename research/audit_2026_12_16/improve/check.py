"""Independent full-time result cross-check. Does not feed forecasting."""

import pandas as pd

from ..actual.projection import HERE as OLD
from .train import HERE, OUT


def run():
    sides = pd.read_csv(HERE / "sides.csv")
    ledger = pd.read_csv(HERE / "ledger.csv", keep_default_na=False).set_index("card")
    grades = pd.read_csv(OLD / "history/lines.csv").set_index("row_id").grade
    checks = []
    for lane, group in sides[sides.cohort.eq("HISTORICAL")].groupby("lane"):
        d = pd.read_parquet(OUT / f"{lane}_observations.parquet")
        by = {(str(r.game_id), r.group, r.date, r.a, r.b): r for r in d.itertuples()}
        for k, r in ledger[ledger.lane.eq(lane) & ledger.game_id.ne("")].iterrows():
            assert (r.game_id, r.group, r.date, r.a, r.b) in by, (k, r)
        for r in group.itertuples():
            g = ledger.loc[r.card]
            if not g.game_id:
                continue
            game = by[g.game_id, g.group, g.date, g.a, g.b]
            if lane == "soccer_ft" and r.metric == "HALF":
                continue
            if lane == "cricket" and game.a != r.a:
                continue
            value = {
                "MATCH": game.y,
                "NO_DRAW": int(game.pf != game.pa),
                "BTTS": int(game.pf > 0 and game.pa > 0),
                "HALF": game.u,
                "TOTAL": game.v,
                "HOME_TOTAL": game.pf,
                "AWAY_TOTAL": game.pa,
                "MARGIN": game.pf - game.pa,
                "SIX": game.u,
            }[r.metric]
            diff = (
                (value if r.side == "HOME" else -value) + r.line
                if r.metric == "MARGIN"
                else (value - r.line) * (1 if r.side == "OVER" else -1)
            )
            grade = "WIN" if diff > 0 else "LOSS" if diff < 0 else "PUSH"
            checks.append(
                {
                    "card": r.card,
                    "label": r.label,
                    "contract": r.contract,
                    "observed": value,
                    "archived": grades[r.label],
                    "computed": grade,
                }
            )
    c = pd.DataFrame(checks)
    c.to_csv(HERE / "check.csv", index=False)
    print(len(c), c[c.archived != c.computed].to_string(index=False)[:1800])


if __name__ == "__main__":
    run()
