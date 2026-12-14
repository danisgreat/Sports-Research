"""Verify local score reports and their private fitted model dependencies."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ml.sport_models import engine, forecast
from ml.sport_models.data import ROOT, games

from . import context, nfl, projections, recovery
from .history import LANES
from .scenarios import verify_release

REPORT = ROOT / "research/sport_models/decision_2026_12_13"


def table_digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify(directory=REPORT, *, create=False, private=True):
    def read(name):
        return pd.read_csv(directory / (name + ".csv"))

    if create and not private:
        raise ValueError("Private fits required to record a manifest")
    groups = read("adaptive_groups")
    sports = read("adaptive_sports")
    if (
        set(sports.sport) != set(LANES)
        or len(sports) != len(LANES)
        or groups.duplicated(["sport", "group"]).any()
    ):
        raise ValueError("Unexpected sports or groups")
    for row in sports.itertuples():
        d = groups.loc[groups.sport == row.sport]
        if d.games.sum() != row.games:
            raise ValueError("Game counts differ")
        for key in ("adaptive", "conditional", "delta"):
            np.testing.assert_allclose(
                np.average(d[key], weights=d.games), getattr(row, key), atol=1e-10
            )
    selected = read("selected")
    supplemental = read("supplement")
    expanded = pd.concat(
        [selected[selected.policy.isin(supplemental.policy)], supplemental],
        ignore_index=True,
    )
    if (
        expanded.duplicated(["policy", "card_key"]).any()
        or expanded.groupby("card_key").size().ne(3).any()
    ):
        raise ValueError("Overlapping or incomplete replay")
    np.testing.assert_allclose(
        expanded.error, (expanded.p - expanded.hit) ** 2, atol=1e-10
    )
    request = read("requests")
    if request.card_key.duplicated().any() or set(expanded.card_key) != set(
        request[request.status != "UNSUPPORTED_COMPETITION"].card_key
    ):
        raise ValueError("Dropped request or unexpected competition")
    for r in read("all_pairs").itertuples():
        mat = np.array(json.loads(r.matrix))
        if (
            mat.shape != (3, 3)
            or not np.isfinite(mat).all()
            or (mat < 0).any()
            or not np.isclose(mat.sum(), 1)
            or not np.isclose(mat[2, 2], r.conditional)
        ):
            raise ValueError("Invalid joint distribution")
    summary = (
        expanded.groupby("policy")
        .agg(
            games=("hit", "size"),
            both=("hit", "sum"),
            brier=("error", "mean"),
            mean_probability=("p", "mean"),
        )
        .reset_index()
    )
    if create:
        summary.to_csv(directory / "expanded.csv", mode="x", index=False)
    pd.testing.assert_frame_equal(summary, read("expanded"))
    rows = {p.name: table_digest(p) for p in directory.glob("*.csv") if p.name != "manifest.csv"}
    fits = {}
    if private:
        forecast.verify(engine.DEFAULT)
        verify_release(engine.DEFAULT)
        contexts = json.loads((context.ROOT / "hashes.json").read_text())
        for s in LANES:
            path = projections.FOLDER / s
            projections.checked(path)
            fits[s] = games.digest(path / "hashes.json")
            if games.digest(context.ROOT / (s + ".json")) != contexts[s]:
                raise ValueError("Changed context")
        fits["contexts"] = games.digest(context.ROOT / "hashes.json")
        for r in read("nfl_sources").itertuples():
            if games.digest(nfl.ROOT / r.url.split("/")[-1]) != r.sha256:
                raise ValueError("NFL source changed")
        for r in supplemental.itertuples():
            if games.digest(recovery.CACHE / f"{r.event}.json") != r.sha256:
                raise ValueError("Score source changed")
    path = directory / "manifest.json"
    if create:
        with path.open("x") as fp:
            json.dump({"tables": rows, "fits": fits}, fp, indent=2, sort_keys=True)
    if path.exists():
        manifest = json.loads(path.read_text())
    else:
        from ml.model_snapshot import decode
        manifest = decode(path.with_suffix(".csv").read_bytes())
    if rows != manifest["tables"] or (private and manifest["fits"] != fits):
        raise ValueError("Decision study mismatch")
    return {
        "reports": len(rows),
        "private_checked": private,
        "requests": len(request),
        "replayed": expanded.card_key.nunique(),
        "grid_games": int(groups.games.sum()),
        "improved_groups": int((groups.delta < 0).sum()),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--report", type=Path, default=REPORT)
    p.add_argument("--create", action="store_true")
    p.add_argument("--reports-only", action="store_true")
    args = p.parse_args()
    print(verify(args.report, create=args.create, private=not args.reports_only))
