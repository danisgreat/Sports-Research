"""Run the frozen release and previous conditional mixture on identical labels."""

import numpy as np

from ml import model_snapshot
from ml.pair_lab import model
from ml.pair_lab.conditional import ConditionalPool
from ml.pair_lab.scenarios import weights_for

from .. import engine, forecast
from .outcomes import table


def align(current, reference):
    out = []

    def probabilities(result):
        return {
            (tuple(pair["labels"]), cell["first"], cell["second"]): cell["probability"]
            for pair in result["pairs"]
            for cell in pair["cells"]
        }

    updated = probabilities(current)
    others = {name: probabilities(v) for name, v in reference.items()}
    if not updated or any(set(values) != set(updated) for values in others.values()):
        raise ValueError("No complete joint comparison for these markets")
    for key, p in updated.items():
        labels, first, second = key
        out.append(
            dict(
                labels=list(labels),
                first=first,
                second=second,
                updated=p,
                **{k: v[key] for k, v in others.items()},
            )
        )
    return out


def compare(current, s, group, first, second, day, contracts, neutral):
    folder = (
        engine.DEFAULT
        if (engine.DEFAULT / "manifest.json").exists()
        else model_snapshot.SPORT
    )
    blob = model(s, folder)
    if s == "cricket":
        archive = blob["archives"]["form"]
        reg = blob["models"]["form"]
    else:
        archive = blob["archive"]
        reg = blob["model"]
    if group not in archive:
        raise ValueError("No earlier model for the exact group")
    x, meta = forecast.features(
        blob, s, group, first, second, day, neutral or s in {"tennis", "cricket"}
    )
    pool = ConditionalPool(s, archive[group])
    q = engine.predict(reg, x)
    parts = np.array([p[0] for p in pool.components(q)])
    weights = weights_for(s, blob)
    earlier = {}
    for k, w in [("original", parts[0]), ("conditional", weights @ parts)]:
        earlier[k] = table(
            pool,
            w / w.sum(),
            parts,
            contracts,
            [first, second],
            current["draws"],
            current["seed"],
        )
    return {"last_games": meta["last_games"], "rows": align(current, earlier)}
