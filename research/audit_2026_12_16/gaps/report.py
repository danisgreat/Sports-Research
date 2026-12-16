"""Chronological two-event checks on prior-year score thresholds, separate from real offers."""

import json
from hashlib import file_digest

import numpy as np
import pandas as pd

from .prepare import CUT, HERE, OUT
from .train import SPORTS, R


def pairs(s, d):
    z = d.dropna(subset=["b", "c"])
    out = []
    for group, part in z.groupby("group"):
        for yr, current in part.groupby("year"):
            # No holdout outcome determines either threshold or residual probability.
            delay = 21 if s == "tennis" else 1
            ref = part[
                (part.year == yr - 1)
                & (
                    pd.to_datetime(part.date) + pd.Timedelta(days=delay)
                    <= pd.Timestamp(yr, 1, 1)
                )
            ]
            if len(ref) < 50:
                continue
            hist = ref[["u", "v"]].to_numpy()
            line = np.floor(hist.mean(axis=0)) + 0.5
            errors = hist - ref[["p", "q"]].to_numpy()
            base = ((hist > line).all(axis=1)).mean()
            forecasts = current[["p", "q"]].to_numpy()
            observed = (current[["u", "v"]].to_numpy() > line).all(axis=1)
            p = np.array(
                [
                    ((errors[:, 0] > line[0] - a) & (errors[:, 1] > line[1] - b)).mean()
                    for a, b in forecasts
                ]
            )
            out.append(
                {
                    "sport": s,
                    "competition": current.competition.iloc[0],
                    "group": group,
                    "year": yr,
                    "reference_n": len(ref),
                    "n": len(current),
                    "first_over": line[0],
                    "second_over": line[1],
                    "frequency": observed.mean(),
                    "predicted": p.mean(),
                    "baseline": base,
                    "brier": np.mean((p - observed) ** 2),
                    "baseline_brier": np.mean((base - observed) ** 2),
                }
            )
    return out


def report():
    counts = []
    metrics = []
    audit = []
    pair = []
    for s in SPORTS:
        c = pd.read_csv(R / (s + "_counts.csv"))
        c["sport"] = s
        counts.append(c)
        m = pd.read_csv(R / (s + "_metrics.csv"))
        metrics.append(m)
        d = pd.read_parquet(OUT / (s + "_replay.parquet"))
        assert (d.last_known <= d.date).all()
        pair.extend(pairs(s, d))
        original = pd.read_parquet(OUT / (s + "_observations.parquet"))
        model = json.loads((OUT / (s + "_model.json")).read_bytes())
        assert (
            model["through"] == CUT.isoformat()
            and original.known.max() <= CUT.toordinal()
        )
        assert (original.known > original.day).all() and len(
            original
        ) == c.observed.sum()
        assert original.ready.sum() == c.trained.sum()
        for f in (
            "_model.json",
            "_observations.parquet",
            "_design.npz",
            "_replay.parquet",
        ):
            path = OUT / (s + f)
            with path.open("rb") as stream:
                audit.append(
                    {
                        "file": path.name,
                        "sha256": file_digest(stream, "sha256").hexdigest(),
                    }
                )
    pd.DataFrame(audit).to_csv(HERE / "manifest.csv", index=False)
    z = pd.DataFrame(pair)
    z.to_csv(HERE / "joint_validation.csv", index=False)
    scores = pd.concat(metrics)
    counts = pd.concat(counts)
    base = pd.read_csv(HERE.parent / "settlement/coverage.csv")
    gaps = base[
        (base.dated_slices == 0)
        & base.individual_finals.isna()
        & (base.undated_team_boxes == 0)
    ]
    status = pd.concat(
        [
            pd.read_csv(HERE / f / "status.csv")
            for f in (
                "soccer",
                "basketball",
                "other",
                "extra",
                "football3",
                "hoops2",
                "tennis2",
            )
            if (HERE / f / "status.csv").exists()
        ]
    ).drop_duplicates("competition", keep="last")
    assert set(status.competition) == set(gaps.competition) and len(status) == 68
    by = counts[counts.competition.isin(status.competition)]
    row = status.merge(by, how="left", on="competition", validate="1:1")
    row["tested"] = (
        row.competition.map(
            scores.groupby(["competition", "year"]).held.max().groupby(level=0).sum()
        )
        .fillna(0)
        .astype(int)
    )
    for folder in (
        "soccer",
        "basketball",
        "other",
        "extra",
        "football3",
        "hoops2",
        "tennis2",
    ):
        src = OUT.parent / folder / "matches.csv"
        if not src.exists():
            continue
        for k, frame in pd.read_csv(src).groupby("competition"):
            idx = row.competition.eq(k)
            assert idx.sum() == 1 and row.loc[idx, "rows"].item() == len(frame), k
            row.loc[idx, "years"] = " ".join(sorted(set(frame.date.str[:4])))
            row.loc[idx, "first"] = frame.date.min()
            row.loc[idx, "last"] = frame.date.max()
    row["missing_slices"] = row.years.fillna("").map(
        lambda yrs: " ".join(
            str(y) for y in range(2011, 2027) if str(y) not in yrs.split()
        )
    )
    row["evidence"] = np.where(
        row.rows.gt(0),
        "MATCH_DATED",
        np.where(row.competition.eq("Tennis/WTA 125"), "TOURNAMENT_ONLY", "OPEN"),
    )
    mask = row.competition.eq("Tennis/WTA Limoges (date conflict)")
    row.loc[mask, "evidence"] = "CHARTED_ONLY"
    row.loc[mask, "source"] = "limoges.csv and ../settlement/charted_receipts.csv"
    row.loc[mask, "reason"] = (
        "4 charted matches. 97 tournament-dated rows included within WTA 125. Original request date unresolved."
    )
    row.loc[mask, "years"] = "2022 2025"
    row.loc[mask, "missing_slices"] = " ".join(
        str(y) for y in range(2011, 2027) if y not in (2022, 2025)
    )
    evidence = pd.read_csv(HERE / "football3/events.csv")
    row.loc[
        row.competition.isin(evidence.competition)
        | row.competition.isin(["Tennis/ITF M15", "Tennis/UTR PTT Clemson Men"])
        & row.rows.eq(0),
        "evidence",
    ] = "ARCHIVE_ONLY"
    row["trained"] = row.trained.fillna(0).astype(int)
    row["observed"] = row.observed.fillna(0).astype(int)
    row["joint_tested"] = (
        row.competition.map(z.groupby("competition").n.sum()).fillna(0).astype(int)
    )
    for _, test in z.groupby("competition"):
        mask = row.competition.eq(test.competition.iloc[0])
        for col in ("brier", "baseline_brier"):
            row.loc[mask, col] = np.average(test[col], weights=test.n)
    row.sort_values("competition").to_csv(HERE / "coverage.csv", index=False)
    print(
        row.evidence.value_counts(),
        row[["rows", "trained", "tested"]].sum(),
        (row.trained > 0).sum(),
        (row.tested > 0).sum(),
    )
    stats = []
    for s in SPORTS:
        m = scores[(scores.sport == s) & (scores.competition == "ALL")]
        t = counts[counts.sport == s]
        q = z[z.sport == s]
        result = {
            "sport": s,
            "observations": t.observed.sum(),
            "fit": t.trained.sum(),
            "held": m.held.sum() // 2,
            "compared": m.compared.sum() // 2,
            "joint_n": q.n.sum(),
        }
        for i, (label, test) in enumerate(m.groupby("target", sort=False), 1):
            test = test[test.compared > 0]
            result[f"target_{i}"] = label
            for col in ("mae", "baseline_mae"):
                result[f"{col}_{i}"] = (
                    np.average(test[col], weights=test.compared)
                    if len(test)
                    else np.nan
                )
        for col in ("brier", "baseline_brier"):
            result[col] = np.average(q[col], weights=q.n) if len(q) else np.nan
        stats.append(result)
    table = pd.DataFrame(stats)
    table.to_csv(HERE / "validation.csv", index=False)
    print(
        table[["sport", "joint_n", "brier", "baseline_brier"]]
        .round(5)
        .to_string(index=False)
    )
    print(table.iloc[:, 1:6].sum())
    assert (row.trained <= row.observed).all()
    assert (
        row.loc[row.evidence.eq("MATCH_DATED"), "observed"]
        <= row.loc[row.evidence.eq("MATCH_DATED"), "rows"]
    ).all()


if __name__ == "__main__":
    report()
