"""Fit conditional associations to archived projection errors. Context availability is unproven."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from ml.sport_models.data import BULK, CUTOFF, PRIVATE, games

from .history import LANES, history, prior_and_test

ROOT = PRIVATE / "models/context-20261213"
ATTRS = (
    "venue",
    "surface",
    "roof",
    "indoor",
    "location",
    "referee",
    "referees",
    "umpires",
    "home_coach",
    "away_coach",
    "home_qb",
    "away_qb",
    "phase",
    "stage",
    "game_type",
    "umpire",
    "field_condition",
)


def raw(s):
    d = BULK / s / "v30.1"
    if s == "afl":
        paths = [PRIVATE / "afl/derived/AFL_TEAM_GAME_FEATURES.csv"]
    elif s == "tennis":
        paths = list(d.glob("MATCHES_*.csv"))
    elif s in ("cricket", "soccer"):
        paths = [d / "MATCHES.csv"]
    else:
        paths = [d / "GAMES.csv"]
    data = []
    for f in paths:
        tab = pd.read_csv(f, dtype=str, keep_default_na=False)
        if s == "afl":
            tab = tab[tab.is_home.eq("1")]
        tab = tab.rename(
            columns={
                "match_id": "game_id",
                "start_date": "date",
                "tourney_start": "date",
            }
        )
        cols = [
            x
            for x in (
                "competition",
                "game_id",
                "date",
                "season",
                "wind_mph",
                "temp_f",
                *ATTRS,
            )
            if x in tab
        ]
        data.append(tab[cols])
    return pd.concat(data, ignore_index=True), paths


def rosters(s):
    directory = BULK / s / "v30.1"
    tabs = []
    if s == "basketball":
        for path in directory.glob("PLAYER_GAME_STATS_*.csv"):
            f = pd.read_csv(path, dtype=str)
            f = f.loc[pd.to_numeric(f.minutes, errors="coerce").gt(0)]
            tabs.append((f, "player_id", path))
    if s == "ice_hockey":
        path = directory / "GOALIE_GAME_STATS.csv"
        f = pd.read_csv(path, dtype=str)
        tabs.append(
            (f[f.situation.eq("all") & f.played_most.eq("1")], "player_id", path)
        )
    if s == "cricket":
        path = directory / "PLAYING_XI.csv"
        f = pd.read_csv(path, dtype=str).rename(columns={"match_id": "game_id"})
        tabs.append((f[f.role.eq("listed")], "player_id", path))
    if s == "soccer":
        path = directory / "PLAYER_MATCH_STATS.csv"
        f = pd.read_csv(path, dtype=str).rename(columns={"match_id": "game_id"})
        tabs.append((f[f.started.isin(["Y", "1", "True"])], "player", path))
    people = {}
    for tab, field, path in tabs:
        for key, ids in tab.dropna(subset=[field]).groupby(
            ["competition", "game_id", "team"]
        )[field]:
            unique = set(ids)
            if unique and len(unique) == len(ids):
                people[key] = sorted(unique)
    return people, [p for _, _, p in tabs]


def features(values):
    f = {}
    for field in ATTRS:
        name = values.get(field)
        if name and str(name).strip():
            f[field + "=" + str(name)] = 1.0
    for key, center, scale in [("wind_mph", 0, 10), ("temp_f", 60, 20)]:
        try:
            value = float(values.get(key))
        except (ValueError, TypeError):
            continue
        if not np.isfinite(value):
            raise ValueError("Invalid conditions")
        f[key] = (value - center) / scale
        if key == "wind_mph" and values.get("roof") == "outdoors":
            f["open_wind"] = f[key]
    for side in ("a", "b"):
        lineup = values.get(side + "_players", [])
        if not isinstance(lineup, list) or len(lineup) != len(set(lineup)):
            raise ValueError("Expected distinct player IDs")
        for pid in lineup:
            if not isinstance(pid, str) or not pid.strip():
                raise ValueError("Invalid player ID")
            f[side + "_player=" + pid] = 1.0
    return f


def fit(s, root):
    d = history(s)
    d["competition"] = d.group.str.split("|", regex=False).str[0]
    raw_data, files = raw(s)
    roster, inputs = rosters(s)
    # No substitution by fuzzy names, year-only or round-only dates.
    keys = ["competition", "game_id", "date"]
    d["date"] = pd.to_datetime(d.day - 719163, unit="D").dt.strftime("%Y-%m-%d")
    d = d.merge(
        raw_data.drop_duplicates(keys, keep=False), how="left", on=keys, validate="1:1"
    ).fillna("")
    prior, test = prior_and_test(d, 2026)
    k = 4 if s == "cricket" else 2
    paths = d.filter(regex=r"^v\d+$").to_numpy(float)
    residual = paths[:, k : 2 * k] - paths[:, :k]
    report = []
    effects = {}
    coverage = []
    for group, ix in d.groupby("group").indices.items():
        rows = d.iloc[ix].to_dict("records")
        for row in rows:
            for side in ("a", "b"):
                row[side + "_players"] = roster.get(
                    (row["competition"], row["game_id"], row[side]), []
                )
        feats = [features(r) for r in rows]
        phase = [
            str(r.get("phase") or r.get("game_type") or r.get("stage") or "unknown")
            for r in rows
        ]
        for j, r in enumerate(rows):
            coverage.append(
                {
                    "group": group,
                    "year": r["date"][:4],
                    "season": r.get("season", ""),
                    "phase": phase[j],
                    "games": 1,
                    "venue": int(bool(r.get("venue") or r.get("location"))),
                    "staff": int(bool(r.get("home_coach") and r.get("away_coach"))),
                    "officials": int(
                        any(r.get(k) for k in ("umpires", "referee", "referees"))
                    ),
                    "both_lineups": int(bool(r["a_players"] and r["b_players"])),
                    "weather": int("wind_mph" in feats[j] or "temp_f" in feats[j]),
                }
            )
        old, held = prior[ix], test[ix]
        if not any(feats) or old.sum() < 80 or not held.any():
            continue
        vec = DictVectorizer()
        x = vec.fit_transform([r for r, ok in zip(feats, old, strict=True) if ok])
        if x.shape[1] == 0:
            continue
        estimator = Ridge(alpha=75, solver="lsqr", fit_intercept=False).fit(
            x, residual[ix[old]]
        )
        test_x = vec.transform([r for r, ok in zip(feats, held, strict=True) if ok])
        shift = estimator.predict(test_x)
        error = residual[ix[held]]
        for j in range(k):
            report.append(
                {
                    "sport": s,
                    "group": group,
                    "target": j,
                    "train": old.sum(),
                    "games": held.sum(),
                    "with_context": (test_x.getnnz(axis=1) > 0).sum(),
                    "features": x.shape[1],
                    "original": np.sqrt(np.mean(error[:, j] ** 2)),
                    "conditional": np.sqrt(np.mean((error[:, j] - shift[:, j]) ** 2)),
                }
            )
        # Separate refit for post-cutoff sensitivity only.
        full = vec.fit_transform(feats)
        fit_all = Ridge(alpha=75, solver="lsqr", fit_intercept=False).fit(
            full, residual[ix]
        )
        effects[group] = {
            name: coef.tolist()
            for name, coef in zip(
                vec.get_feature_names_out(), fit_all.coef_.T, strict=True
            )
        }
    record = {
        "through": str(CUTOFF),
        "effects": effects,
        "sources": {p.name: games.digest(p) for p in files + inputs},
    }
    path = root / (s + ".json")
    path.write_text(json.dumps(record, allow_nan=False))
    coverage = (
        pd.DataFrame(coverage)
        .groupby(["group", "year", "season", "phase"], as_index=False)
        .sum()
    )
    coverage["sport"] = s
    return report, coverage


def scenarios(s, group, contexts, root=ROOT):
    path = root / (s + ".json")
    if games.digest(path) != json.loads((root / "hashes.json").read_text())[s]:
        raise ValueError("Changed context fit")
    fit = json.loads(path.read_text())
    if fit["through"] != str(CUTOFF):
        raise ValueError("Unexpected fit cutoff")
    weights = fit["effects"].get(group, {})
    result = []
    for row in contexts:
        if (
            set(row["values"])
            - set(ATTRS)
            - {"wind_mph", "temp_f", "a_players", "b_players"}
        ):
            raise ValueError("Unsupported context field")
        factors = features(row["values"])
        missing = set(factors) - set(weights)
        if missing:
            raise ValueError(f"Unseen factors: {sorted(missing)}")
        impact = {
            key: (v * np.asarray(weights[key])).tolist() for key, v in factors.items()
        }
        delta = sum(
            (np.asarray(a) for a in impact.values()),
            start=np.zeros(4 if s == "cricket" else 2),
        )
        result.append(
            {
                "probability": row["probability"],
                "shift": delta.tolist(),
                "contributions": impact,
            }
        )
    return result


def run(out, root=ROOT):
    if root.resolve().is_relative_to(games.ROOT.resolve()):
        raise ValueError("Keep fitted context data outside the repository")
    root.mkdir(exist_ok=True, parents=True)
    if any(root.iterdir()):
        raise FileExistsError("Use an empty context directory")
    results = []
    counts = []
    with threadpool_limits(1):
        for s in LANES:
            rows, coverage = fit(s, root)
            results.extend(rows)
            counts.append(coverage)
            print(s, len(rows), coverage.games.sum(), flush=True)
    (root / "hashes.json").write_text(
        json.dumps({s: games.digest(root / (s + ".json")) for s in LANES})
    )
    out.mkdir(exist_ok=True, parents=True)
    pd.DataFrame(results).to_csv(out / "context_sensitivity.csv", index=False, mode="x")
    pd.concat(counts).to_csv(out / "coverage.csv", index=False, mode="x")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--root", type=Path, default=ROOT)
    args = p.parse_args()
    run(args.out, args.root)
