"""Fixed-calendar validation and research-only dated score regressions."""

import json
import sys
from datetime import date
from hashlib import sha256

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models import data, engine
from ml.sport_models.refresh.fit import fit

from .merge import inputs
from .prepare import CUT, HERE, OUT

SPORTS = (*data.SPORTS, "soccer_ft", "sevens")
R = HERE / "results"


def train(s):
    name = "rugby_union" if s == "sevens" else "soccer" if s == "soccer_ft" else s
    d, fields = inputs(s)
    x, ok, state = engine.design(name, d, fields)
    y = d[["u", "v"]].to_numpy(float)
    known = d.known.to_numpy()
    assert np.isfinite(y).all()
    d["ready"] = ok
    d["year"] = d.date.str[:4].astype(int)
    endpoint = (
        ("margin", "total")
        if s == "soccer_ft"
        else data.KEYS.get(s, ("margin", "total"))
    )
    forecasts = []
    for yr in range(max(2022, d.year.max() - 3), d.year.max() + 1):
        cut = date(yr, 1, 1).toordinal()
        tr = ok & (known <= cut)
        test = ok & d.year.eq(yr).to_numpy()
        if tr.sum() < 80 or not test.any():
            continue
        assert known[tr].max() <= d.day[test].min() and not (tr & test).any()
        model = fit(name, x[tr], y[tr], known[tr], cut)
        z = d.loc[
            test,
            ["competition", "group", "game_id", "date", "origin", "year", "u", "v"],
        ].copy()
        z[["p", "q"]] = engine.predict(model, x[test])
        base = d.loc[tr].groupby("group")[["u", "v"]].mean()
        if s == "tennis":
            base["u"] = 0.0
        z[["b", "c"]] = base.reindex(z.group).to_numpy()
        z["train_n"] = tr.sum()
        z["last_known"] = date.fromordinal(int(max(known[tr]))).isoformat()
        forecasts.append(z)
    predictions = pd.concat(forecasts, ignore_index=True)
    assert np.isfinite(predictions[["p", "q"]]).all().all()
    predictions.to_parquet(OUT / (s + "_replay.parquet"), index=False)
    rows = []
    for yr, fold in predictions.groupby("year"):
        for group, part in [("ALL", fold), *fold.groupby("competition")]:
            paired = part.dropna(subset=["b", "c"])
            for label, t, p, b in zip(endpoint, "uv", "pq", "bc", strict=True):
                err = paired[t] - paired[p]
                nul = paired[t] - paired[b]
                rows.append(
                    {
                        "sport": s,
                        "year": yr,
                        "competition": group,
                        "target": label,
                        "held": len(part),
                        "compared": len(paired),
                        "train": part.train_n.iloc[0],
                        "last_known": part.last_known.iloc[0],
                        "mae": err.abs().mean(),
                        "baseline_mae": nul.abs().mean(),
                        "rmse": np.sqrt((err**2).mean()),
                        "baseline_rmse": np.sqrt((nul**2).mean()),
                    }
                )
    pd.DataFrame(rows).to_csv(R / (s + "_metrics.csv"), index=False)
    d.groupby(["competition", "origin"]).agg(
        first=("date", "min"),
        last=("date", "max"),
        observed=("date", "size"),
        trained=("ready", "sum"),
        years=("year", lambda a: " ".join(map(str, sorted(a.unique())))),
    ).reset_index().to_csv(R / (s + "_counts.csv"), index=False)
    model = fit(name, x[ok], y[ok], known[ok], CUT.toordinal())
    final = OUT / (s + "_model.json")
    final.write_text(
        json.dumps(
            {
                "sport": s,
                "through": CUT.isoformat(),
                "endpoint": endpoint,
                "fields": fields,
                "model": model,
                "state": state,
            },
            allow_nan=False,
            default=lambda v: v.item(),
        ),
        encoding="utf8",
    )
    loaded = json.loads(final.read_bytes())
    np.testing.assert_allclose(
        engine.predict(loaded["model"], x[-30:]), engine.predict(model, x[-30:])
    )
    d.to_parquet(OUT / (s + "_observations.parquet"), index=False)
    np.savez_compressed(OUT / (s + "_design.npz"), x=x, ready=ok)
    print(
        s,
        len(d),
        int(ok.sum()),
        len(predictions),
        sha256(final.read_bytes()).hexdigest()[:12],
        flush=True,
    )


if __name__ == "__main__":
    R.mkdir(exist_ok=True)
    with threadpool_limits(limits=1):
        for lane in sys.argv[1:] or SPORTS:
            train(lane)
