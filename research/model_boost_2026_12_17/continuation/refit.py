"""Price-free score challenger built on dated, pregame team states."""

import json
from datetime import date
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models import engine
from ml.sport_models.refresh.fit import fit
from research.audit_2026_12_16.improve.train import CUT, OUT, SPORTS, sport
from research.audit_2026_12_16.source_refresh import retrain
from research.audit_2026_12_17.gap_fill.train import LANES, one_source_per_year

from . import intake

ROOT = Path(__file__).resolve().parent
PRIVATE = Path.home() / "sports_private_data" / "claude_20261218"
STORE = PRIVATE / "refit"
SOURCE = PRIVATE / "gap_fill_data" / "combined.csv"
EXPORT = "2e890b2d40835c2018b3a372968c535a7785da9901bb2e10dbf5ff2bd06d5a40"
ENDPOINTS = {
    "afl": ["FT_REG"],
    "american_football": ["FINAL_INCL_OT"],
    "baseball": ["FINAL_INCL_EXTRA"],
    "basketball": ["FINAL_INCL_OT"],
    "rugby_league": ["FINAL_INCL_OT"],
    "rugby_union": ["FT_REG"],
    # Feed labels specify how the game actually ended. A shootout-only
    # sample selects for tied regulation scores and one-goal margins.
    "ice_hockey": [
        "FINAL_REG",
        "FINAL_INCL_OT",
        "FINAL_INCL_SO",
        "FINAL_INCL_OT_OR_SO",
    ],
    "soccer_ft": ["FT_90"],
}
COLS = [
    "group",
    "competition",
    "date",
    "day",
    "known",
    "a",
    "b",
    "neutral",
    "u",
    "v",
    "pf",
    "pa",
    "y",
]


def extra(lane, raw, d):
    """Admit whole missing scope-years only, without mixing second feeds in covered years."""
    source = "soccer" if lane == "soccer_ft" else lane
    name = next(k for k, v in LANES.items() if v == source)
    q = raw[
        (raw.sport == name)
        & raw.endpoint.isin(ENDPOINTS[lane])
        & raw.fit_allowed.eq("1")
        & raw.date.between("2011-12-16", "2026-12-14")
    ].copy()
    q["year"] = q.date.str[:4]
    existing = set(d.group + "|" + d.date.str[:4])
    q = q[~(q.scope + "|" + q.year).isin(existing)]
    if q.empty:
        return d.iloc[:0]
    q = one_source_per_year(q)
    q["group"] = q["competition"] = q.scope
    q["a"], q["b"] = q.home, q.away
    q["pf"], q["pa"] = q.home_score.astype(float), q.away_score.astype(float)
    q["day"] = pd.to_datetime(q.date).map(date.toordinal)
    q["known"] = q.day + 1
    q["neutral"] = q.neutral.isin(["1", "1.0", "true", "True"])
    q["u"], q["v"] = q.pf - q.pa, q.pf + q.pa
    q["y"] = (1 + np.sign(q.u)) / 2
    q = q[q.a.ne(q.b) & q.a.ne("") & q.b.ne("") & (q.pf >= 0) & (q.pa >= 0)]
    if lane in ("baseball", "basketball", "ice_hockey"):
        q = q[q.u.ne(0)]
    q = q.drop_duplicates(["group", "date", "a", "b"], keep=False)
    admitted = (
        q[q.replacement.notna()]
        .groupby(["replacement", "scope", "year", "endpoint"])
        .size()
        .rename("admitted")
    )
    if not admitted.empty:
        admitted.to_csv(ROOT / f"admitted_{lane}.csv", lineterminator="\n")
    return q[COLS]


def source_data(lane, raw):
    path = (
        retrain.STORE / f"{lane}.parquet"
        if lane in retrain.LANES
        else OUT / f"{lane}_observations.parquet"
    )
    d = pd.read_parquet(path, columns=COLS)
    d = d[d.known.le(CUT.toordinal()) & d.date.ge("2011-12-16")].copy()
    add = extra(lane, raw, d) if lane in ENDPOINTS else d.iloc[:0]
    merged = pd.concat([d, add], ignore_index=True).sort_values(
        ["day", "group", "a", "b"], kind="stable"
    )
    if not (merged.day.lt(merged.known) & merged.known.le(CUT.toordinal())).all():
        raise ValueError("invalid availability")
    return (
        merged.reset_index(drop=True),
        len(add),
        sha256(path.read_bytes()).hexdigest(),
    )


def build(lane, raw):
    d, n, source_hash = source_data(lane, raw)
    x, ok, state = engine.design(sport(lane), d, [])
    known = d.known.to_numpy()
    y = d[["u", "v"]].to_numpy(float)
    pred = np.full_like(y, np.nan)
    folds = []
    for dt in [date(year, 1, 1) for year in range(2014, 2027)] + [CUT]:
        cut = dt.toordinal()
        tr = ok & (known <= cut)
        test = (
            ok
            & (d.day.to_numpy() >= cut)
            & (d.day.to_numpy() < date(dt.year + 1, 1, 1).toordinal())
        )
        if tr.sum() < 80 or (dt != CUT and not test.any()):
            continue
        model = fit(sport(lane), x[tr], y[tr], known[tr], cut)
        if dt == CUT:
            payload = {"cut": str(dt), "lane": lane, "model": model, "fields": []}
            (ROOT / "coefficients" / f"{lane}.json").write_text(
                json.dumps(payload, allow_nan=False), encoding="utf8"
            )
            (STORE / f"{lane}_state.json").write_text(
                json.dumps(state, allow_nan=False, default=lambda v: v.item()),
                encoding="utf8",
            )
        else:
            pred[test] = engine.predict(model, x[test])
        folds.append(
            {
                "lane": lane,
                "cut": str(dt),
                "train": int(tr.sum()),
                "tested": int(test.sum()),
                "last_known": str(date.fromordinal(int(known[tr].max()))),
                "local_sha256": source_hash,
                "added_observations": n,
            }
        )
    d[["p", "q"]] = pred
    d.to_parquet(STORE / f"{lane}.parquet", index=False)
    return folds


def recovered(raw):
    source = PRIVATE / "recovery" / "other_r7" / "matches.csv"
    manifest = pd.read_csv(
        ROOT.parents[1] / "audit_2026_12_17/gap_fill/manifest.csv"
    ).set_index("file")
    if (
        sha256(source.read_bytes()).hexdigest()
        != manifest.loc["other_r7/matches.csv", "sha256"]
    ):
        raise ValueError("round seven source failed manifest verification")
    add = pd.read_csv(source, dtype=str, keep_default_na=False)
    add["fit_allowed"] = "1"
    return intake.combine(pd.concat([raw, add], ignore_index=True))


def main():
    import zipfile

    archive = Path.home() / "Downloads" / "gap-fill-private-data-2026-12-17.zip"
    if sha256(archive.read_bytes()).hexdigest() != EXPORT:
        raise ValueError("expected the archived early export")
    with zipfile.ZipFile(archive) as z:
        digest = sha256(z.read("gap_fill_data/combined.csv")).hexdigest()
    if sha256(SOURCE.read_bytes()).hexdigest() != digest:
        raise ValueError("combined data differs from the recovered archive")
    raw = pd.read_csv(SOURCE, dtype=str, keep_default_na=False)
    raw = recovered(raw)
    intake.audit()
    STORE.mkdir(parents=True, exist_ok=True)
    (ROOT / "coefficients").mkdir(exist_ok=True)
    rows = []
    with threadpool_limits(1):
        for lane in SPORTS:
            folds = build(lane, raw)
            rows.extend(folds)
            print(lane, folds[-1], flush=True)
    pd.DataFrame(rows).to_csv(ROOT / "fits.csv", index=False, lineterminator="\n")
    print(digest, len(raw), raw.scope.nunique())


if __name__ == "__main__":
    main()
