"""Refit only score lanes affected by the source backfill."""

import json
from datetime import date

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models import engine
from ml.sport_models.refresh.fit import digest, fit

from ..improve.players.features import GROUPS, features
from ..improve.train import CUT, DATES, OUT, sport
from .capture import HERE, PRIVATE
from .normalize import BEL, WNBA

LANES = ("basketball", "baseball", "soccer", "soccer_ft", "corners")
STORE = PRIVATE / "models"
PUBLIC = HERE / "coefficients"
ID = ["group", "date", "a", "b"]


def addition(lane, previous):
    if lane == "basketball":
        filename = "wnba"
    elif lane == "baseball":
        filename = "kbo"
    else:
        filename = "soccer"
    d = pd.read_parquet(PRIVATE / f"{filename}.parquet")
    if lane in ("soccer", "corners"):
        d = d[d.competition.eq(BEL)].copy()
    else:
        d = d.copy()
    d["group"] = d.competition
    d["neutral"] = d.get("neutral", False)
    d["day"] = pd.to_datetime(d.date).map(date.toordinal)
    d["known"] = d.day + 1
    d["year"] = d.date.str[:4].astype(int)
    d["origin"] = "source_refresh"
    d["u"] = d.pf - d.pa
    d["v"] = d.pf + d.pa
    d["y"] = (np.sign(d.u) + 1) / 2
    if lane == "baseball":
        # Lagged team context derived from the identified final score.
        for side, own, opp in [("a", "pf", "pa"), ("b", "pa", "pf")]:
            d[f"{side}_shutout"] = d[opp].eq(0).astype(float)
            d[f"{side}_six_plus_runs"] = d[own].ge(6).astype(float)
            d[f"{side}_close_game"] = (d.pf - d.pa).abs().eq(1).astype(float)
    if lane == "soccer":
        d = d[d.ht_home.between(0, d.pf) & d.ht_away.between(0, d.pa)].copy()
        d["a_first_half"], d["b_first_half"] = d.ht_home, d.ht_away
        d["u"] = d.ht_home + d.ht_away
    if lane == "corners":
        d = d[d.corners_home.ge(0) & d.corners_away.ge(0)].copy()
        d["a_corners"], d["b_corners"] = d.corners_home, d.corners_away
        d["u"] = d.corners_home + d.corners_away
    d["game_id"] = d.game_id.astype(str).map(lambda x: f"source_refresh:{x}")
    # Existing rows win on overlapping club/date identity to retain model lineage.
    existing = pd.MultiIndex.from_frame(previous[ID])
    overlaps = pd.MultiIndex.from_frame(d[ID]).isin(existing)
    exact = pd.MultiIndex.from_frame(d[ID + ["pf", "pa"]]).isin(
        pd.MultiIndex.from_frame(previous[ID + ["pf", "pa"]])
    )
    # Distinct KBO doubleheaders are admitted when no existing anonymous game covers that date.
    return d[~overlaps], d[overlaps & ~exact]


def data(lane):
    d = pd.read_parquet(OUT / f"{lane}_observations.parquet")
    if lane == "basketball":
        d.loc[d.group.eq(WNBA), ["a", "b"]] = d.loc[
            d.group.eq(WNBA), ["a", "b"]
        ].replace({"PHO": "PHX"})
    if lane == "basketball":
        review = pd.read_csv(HERE / "score_corrections.csv")
        for r in review[review.group.eq(WNBA)].itertuples():
            match = d.group.eq(r.group) & d.date.eq(r.date) & d.a.eq(r.a) & d.b.eq(r.b)
            verified = pd.read_parquet(PRIVATE / "wnba.parquet")
            verified = verified[
                verified.date.eq(r.date) & verified.a.eq(r.a) & verified.b.eq(r.b)
            ]
            assert match.sum() == len(verified) == 1
            assert d.loc[match, ["pf", "pa"]].values.tolist() == [
                [r.archived_home, r.archived_away]
            ]
            assert verified[["pf", "pa"]].values.tolist() == [
                [r.accepted_home, r.accepted_away]
            ]
            d.loc[match, ["pf", "pa", "u", "v", "y"]] = [
                r.accepted_home,
                r.accepted_away,
                r.accepted_home - r.accepted_away,
                r.accepted_home + r.accepted_away,
                float(r.accepted_home > r.accepted_away),
            ]
            d.loc[match, "origin"] = "source_refresh_correction"
    extra, conflicts = addition(lane, d)
    match = d[ID + ["pf", "pa"]].merge(
        extra[ID + ["pf", "pa"]], on=ID + ["pf", "pa"], how="inner"
    )
    assert match.empty
    print(
        lane,
        "old",
        len(d),
        "added",
        len(extra),
        "same-key conflict",
        len(conflicts),
        flush=True,
    )
    return d, extra, conflicts


def model_lane(lane):
    old, extra, conflicts = data(lane)
    roots = json.loads((OUT / f"{lane}_model.json").read_bytes())
    fields = roots["fields"]
    d = (
        pd.concat([old, extra.reindex(columns=old.columns)], ignore_index=True)
        .sort_values(["day", "group", "game_id"], kind="stable")
        .reset_index(drop=True)
    )
    assert (d.day < d.known).all() and (d.known <= CUT.toordinal()).all()
    assert d[["u", "v"]].notna().all().all()
    assert d.game_id.notna().all()
    # Football and score features contain missing values where the source reports no statistic.
    x, ready, state = engine.design(sport(lane), d, fields)
    d["ready"] = ready
    if lane in GROUPS:
        x = np.column_stack((x, features(lane, d)))
    d.to_parquet(STORE / f"{lane}.parquet", index=False)
    np.save(STORE / f"{lane}.npy", x)
    (STORE / f"{lane}_state.json").write_text(
        json.dumps(state, allow_nan=False, default=lambda v: v.item())
    )
    y = d[["u", "v"]].to_numpy(float)
    known = d.known.to_numpy()
    rows = []
    for cut in DATES:
        valid = ready & (known <= cut.toordinal())
        model = fit(sport(lane), x[valid], y[valid], known[valid], cut.toordinal())
        p = PUBLIC / f"{lane}_{cut}.json"
        p.write_text(json.dumps(model, allow_nan=False))
        rows.append(
            {
                "lane": lane,
                "cut": str(cut),
                "fit_rows": int(valid.sum()),
                "added_fit_rows": int((valid & d.origin.eq("source_refresh")).sum()),
                "last_known": str(date.fromordinal(int(known[valid].max()))),
                "sha256": digest(p),
            }
        )
    table = (
        extra.groupby("group")
        .date.agg(["count", "min", "max"])
        .reset_index()
        .assign(lane=lane)
    )
    n = conflicts.groupby("group").size()
    table["old_score_conflicts_held"] = table.group.map(n).fillna(0).astype(int)
    print(rows[-1], flush=True)
    return rows, table


def main():
    STORE.mkdir(exist_ok=True)
    PUBLIC.mkdir(exist_ok=True)
    fits, tables = [], []
    with threadpool_limits(1):
        for lane in LANES:
            rows, table = model_lane(lane)
            fits.extend(rows)
            tables.append(table)
    pd.DataFrame(fits).to_csv(HERE / "fits.csv", index=False)
    pd.concat(tables).to_csv(HERE / "admission.csv", index=False)


if __name__ == "__main__":
    main()
