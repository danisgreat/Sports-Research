"""Replay the original supplied labels with frozen January archives and cross-fitted queries."""

from datetime import date
from itertools import combinations

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.pair_lab.history import history
from ml.pair_lab.predict import signed

from .. import replay
from .fit import Paths
from .outcomes import load
from .verify import save


def main():
    start = date(2026, 1, 1).toordinal()
    cache = {}
    rows = []

    def audit(card, g, pool, query, alpha, contracts, grades, signs, record):
        s = pool.sport
        if s not in cache:
            cache[s] = (history(s), load(s))
        base, model = cache[s]
        d = base[base.group.eq(g.competition)].reset_index(drop=True)
        ix = d.index[
            d.game_id.eq(str(g.game_id))
            & d.day.eq(date.fromisoformat(g.date).toordinal())
        ].item()
        if d.loc[ix, "day"] < start:
            raise ValueError("Outside holdout")
        ref = d.known.le(start).to_numpy()
        a = model["archive"][g.competition]
        paths = np.array(a["paths"])
        if not np.array_equal(a["known"], d.known) or not np.array_equal(
            paths[:, pool.k :], d.filter(regex=r"^v\d+$").to_numpy()[:, pool.k :]
        ):
            raise ValueError("Changed order")
        p = Paths(s, paths[ref], d.known.to_numpy()[ref], start)
        if not np.array_equal(p.paths, pool.paths):
            raise ValueError("Unpaired reference")
        w, _ = p.weights(paths[ix, : pool.k], model["weights"])
        old = pool.components(query)[0][0]
        previous = pool.predict(query, alpha)
        # Use the same preselected labels and independent grading for all three methods.
        metrics = replay.supplied_scores(pool, query, w, contracts, grades, signs)
        candidates = []
        for a, b in combinations(contracts, 2):
            keys = [(c["label"], c["side"]) for c in (a, b)]
            if keys[0][0] == keys[1][0]:
                continue
            try:
                left, x = signed(s, a, p)
                right, y = signed(s, b, p)
            except (TypeError, ValueError):
                continue
            if left == right:
                continue
            hit = (x > 0) & (y > 0)
            probs = [float(z[hit].sum()) for z in [old, previous, w]]
            candidates.append((probs, keys))
        if not candidates:
            return
        row = {
            "card_key": card.card_key,
            "sport": s,
            "toss": record.get("toss", "NA"),
            "group": g.competition,
            "event": str(g.game_id),
            "pairs": metrics["supplied_pairs"],
            "baseline_joint": metrics.get("release_brier"),
            "previous_joint": record.get("conditional_brier"),
            "refresh_joint": metrics.get("conditional_brier"),
        }
        for i, name in enumerate(["baseline", "previous", "refresh"]):
            probs, keys = max(candidates, key=lambda r: r[0][i])
            row[name + "_p"] = probs[i]
            row[name + "_pair"] = " / ".join(" ".join(k) for k in keys)
            if all(
                k in signs
                and grades.get(k)
                == {("LOSS", "PUSH", "WIN")[int(np.sign(signs[k])) + 1]}
                for k in keys
            ):
                row[name + "_both"] = int(all(signs[k] > 0 for k in keys))
        rows.append(row)

    with threadpool_limits(1):
        replay.run(conditional=True, audit=audit, recover=True)
    d = pd.DataFrame(rows)
    if d.duplicated(["sport", "event"]).any():
        raise ValueError("Duplicate events")
    save("supplied.csv", d.to_csv(index=False, lineterminator="\n"))
    print(len(d), d[["baseline_joint", "previous_joint", "refresh_joint"]].count())
    for x in [d, d[d.toss.ne("conditional")]]:
        q = x.dropna()
        print(len(q))
        for n in ["baseline", "previous", "refresh"]:
            print(
                n,
                q[n + "_joint"].mean(),
                q[n + "_both"].sum(),
                q[n + "_p"].mean(),
                ((q[n + "_p"] - q[n + "_both"]) ** 2).mean(),
            )


if __name__ == "__main__":
    main()
