"""Outcome-exposed study on the original supplied contracts, with January reference pools."""

from datetime import date
from itertools import combinations

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.pair_lab.history import history
from ml.pair_lab.predict import signed

from . import corrected as c
from . import replay, shadow
from .refresh import REPORT
from .refresh.fit import Paths

START = date(2026, 1, 1).toordinal()


def identities(s):
    if s == "ice_hockey":
        return history(s)
    if s == "cricket":
        d, x, ok, _, y = c.cricket.observations(c.CUTOFF)
        chunks = []
        for flag in (True, False):
            m = d.group.str.endswith("T20I").to_numpy() == flag
            chunks.append(
                c.projections(s, d.loc[m].reset_index(drop=True), x[m], ok[m], y[m])[0]
            )
        return pd.concat(chunks, ignore_index=True)
    d, fields = c.engine.load(s)
    d, _ = c.reconcile(s, d, fields)
    d = c.normalize(c.expand(s, d))
    x, ok, _ = c.engine.design(s, d, fields)
    return c.projections(s, d, x, ok, d[["u", "v"]].to_numpy(float))[0]


def run():
    tables, rows = {}, []

    def audit(card, g, pool, query, alpha, contracts, grades, signs, record):
        s = pool.sport
        group = g.competition
        if s not in tables:
            tables[s] = identities(s)
        d = tables[s]
        d = d[d.group.eq(group)].reset_index(drop=True)
        ix = d.index[
            d.game_id.eq(str(g.game_id))
            & d.day.eq(date.fromisoformat(g.date).toordinal())
        ].item()
        blob, _ = shadow.model(s, group)
        archive = blob["archive"][group]
        vals = np.asarray(archive["paths"])
        known = d.known.to_numpy()
        if not np.array_equal(archive["known"], known) or d.day.iloc[ix] < START:
            raise ValueError("Event alignment changed")
        columns = (
            ["u", "p1_wickets", "middle", "death"]
            if s == "cricket"
            else ["u", "v", "y"]
        )
        if s != "ice_hockey" and not np.array_equal(
            vals[:, pool.k :], d[columns].to_numpy()
        ):
            raise ValueError("Historical labels changed")
        p = Paths(s, vals[known <= START], known[known <= START], START)
        q = vals[ix, : pool.k]
        w, _ = p.weights(q, blob["weights"])
        metrics = replay.supplied_scores(p, q, w, contracts, grades, signs)
        choices = []
        for a, b in combinations(contracts, 2):
            if a["label"] == b["label"]:
                continue
            try:
                left, x = signed(s, a, p)
                right, y = signed(s, b, p)
            except (ValueError, TypeError):
                continue
            if left != right:
                choices.append(
                    (
                        float(w[(x > 0) & (y > 0)].sum()),
                        [(z["label"], z["side"]) for z in (a, b)],
                    )
                )
        if not choices:
            return
        prob, pair = max(choices, key=lambda z: z[0])
        hit = None
        if all(
            k in signs and grades.get(k) == {shadow.GRADES[int(np.sign(signs[k])) + 1]}
            for k in pair
        ):
            hit = int(all(signs[k] > 0 for k in pair))
        rows.append(
            {
                "card_key": card.card_key,
                "event": str(g.game_id),
                "group": group,
                "corrected_p": prob,
                "corrected_pair": " / ".join(" ".join(k) for k in pair),
                "corrected_both": hit,
                "corrected_joint": metrics.get("conditional_brier"),
                "pairs": metrics["supplied_pairs"],
            }
        )

    with threadpool_limits(1):
        replay.run(conditional=True, audit=audit, recover=True)
    old = pd.read_csv(
        REPORT / "supplied.csv",
        dtype={"event": str},
        keep_default_na=False,
        na_values=[""],
    )
    out = old.merge(
        pd.DataFrame(rows),
        on=["card_key", "event", "group", "pairs"],
        how="outer",
        indicator=True,
        validate="1:1",
    )
    if not out._merge.eq("both").all():
        raise ValueError("Changed replay population")
    return out.drop(columns="_merge")


if __name__ == "__main__":
    table = run()
    dst = shadow.REPORT / "supplied.csv"
    raw = table.to_csv(index=False, lineterminator="\n").encode()
    if not dst.exists():
        with dst.open("xb") as fp:
            fp.write(raw)
    if dst.read_bytes() != raw:
        raise ValueError("Changed replay")
    for sample in (table, table[table.toss.ne("conditional")]):
        q = sample.dropna()
        for model in ("baseline", "refresh", "corrected"):
            print(
                model,
                len(q),
                q[model + "_both"].sum(),
                q[model + "_p"].mean(),
                q[model + "_joint"].mean(),
                ((q[model + "_p"] - q[model + "_both"]) ** 2).mean(),
            )
