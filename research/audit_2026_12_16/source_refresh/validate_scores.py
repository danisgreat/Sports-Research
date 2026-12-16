"""Measure score accuracy on earlier monthly fits and comparable game IDs."""

import itertools
import json

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models.engine import predict

from ..actual.projection import load
from ..improve.replay import design
from ..improve.train import DATES
from ..improve.train import HERE as OLD
from .capture import HERE
from .forecast import table, vectors
from .retrain import LANES, PUBLIC
from .validate import SCORE_GROUPS


def row(lane, group, metric, name, predict_new, reference, truth):
    return {
        "lane": lane,
        "group": group,
        "target": metric,
        "baseline": name,
        "count": len(truth),
        "new_sse": float(np.square(predict_new - truth).sum()),
        "baseline_sse": float(np.square(reference - truth).sum()),
    }


def run():
    summary = []
    for lane in LANES:
        d = table(lane)
        x = vectors(lane)
        historical = load(lane)[0]
        old_index = pd.Series(historical.index, index=historical.game_id)
        for dt, nxt in itertools.pairwise(DATES):
            start, end = dt.toordinal(), nxt.toordinal()
            board = d[
                d.group.isin(SCORE_GROUPS) & d.ready & d.day.ge(start) & d.day.lt(end)
            ]
            if board.empty:
                continue
            coeff = PUBLIC / f"{lane}_{dt}.json"
            assert board.known.gt(start).all(), dt
            pred = predict(json.loads(coeff.read_bytes()), x[board.index])
            prev = d[d.known.le(start)].groupby("group")[["u", "v"]].mean()
            for group, indices in board.groupby("group").indices.items():
                rows = board.iloc[indices]
                truth = rows[["u", "v"]].to_numpy(float)
                mu = pred[indices]
                if group not in prev.index:
                    continue
                for j, target in enumerate(("u", "v")):
                    avg = prev.loc[group, target]
                    summary.append(
                        row(
                            lane,
                            group,
                            target,
                            "previous_group_mean",
                            mu[:, j],
                            avg,
                            truth[:, j],
                        )
                    )
                same = rows.game_id.isin(old_index.index).to_numpy()
                if not np.any(same):
                    continue
                coeff = OLD / "coefficients" / f"{lane}_{dt}.json"
                if not old_index.index.is_unique:
                    positions = old_index.drop_duplicates(keep=False)
                    counts = historical.game_id.value_counts()
                    positions = positions[
                        ~positions.index.isin(counts.index[counts.gt(1)])
                    ]
                else:
                    positions = old_index
                same = rows.game_id.isin(positions.index).to_numpy()
                old_rows = positions.loc[rows.game_id[same]].to_numpy(int)
                mask = historical.iloc[old_rows].ready.to_numpy()
                if not mask.any():
                    continue
                ix = np.flatnonzero(same)[mask]
                benchmark = predict(
                    json.loads(coeff.read_bytes()), design(lane)[old_rows[mask]]
                )
                for j, target in enumerate(("u", "v")):
                    summary.append(
                        row(
                            lane,
                            group,
                            target,
                            "published_pooled_model",
                            mu[ix, j],
                            benchmark[:, j],
                            truth[ix, j],
                        )
                    )
    d = (
        pd.DataFrame(summary)
        .groupby(["lane", "group", "target", "baseline"], as_index=False)
        .sum(numeric_only=True)
    )
    for col in ("new", "baseline"):
        d[col + "_rmse"] = np.sqrt(d[col + "_sse"] / d["count"])
    d.to_csv(HERE / "score_validation.csv", index=False)
    print(
        d[
            [
                "lane",
                "group",
                "target",
                "baseline",
                "count",
                "new_rmse",
                "baseline_rmse",
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run()
