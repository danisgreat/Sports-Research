"""Rebuild research-only fits from reconciled observations. Original releases remain immutable."""

import argparse
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.pair_lab.mixture import learn
from ml.pair_lab.train import grade, grid

from . import cricket, engine
from .data import CUTOFF, PRIVATE, ROOT
from .refresh import fit as refresh
from .refresh.intake import expand, normalize

BACK = PRIVATE / "backfill_2021"
AUDIT = ROOT / "research/sport_models/data_audit_2021"
STORE = PRIVATE / "models/reconciled-20261214"
SPORTS = ("soccer", "baseball", "basketball", "cricket")
PORTABLE = ROOT / "research/training_releases/reconciled_2026_12_14"
REPORT = ROOT / "research/sport_models/reconciled_2026_12_14"
EXTRA = {
    "basketball": [AUDIT / "euroleague_corrections.csv"],
    "baseball": [BACK / "npb/tables/GAMES.csv"],
    "soccer": [
        BACK / "alternatives_2021/soccer/tables/BUNDESLIGA_HALF_TIME_CROSSWALK.csv",
        BACK / "top20/soccer_half_time/tables/HALF_TIME_SUPPLEMENT.csv",
    ],
    "cricket": [],
}
# UEFA decisions are linked in the audit. Neither scheduled fixture kicked off.
FORFEITS = {"3c93c18b28a2f5eb", "c0ed3c5ae26e4b8c"}


def soccer_rows(raw):
    r = raw.loc[raw.status.eq("PLAYED") & ~raw.match_id.isin(FORFEITS)].copy()
    zero = r.ft_home.eq(0) & r.ft_away.eq(0)
    missing = r.ht_home.isna() | r.ht_away.isna()
    recover = zero & missing & r.ht_home.fillna(0).eq(0) & r.ht_away.fillna(0).eq(0)
    r.loc[recover, ["ht_home", "ht_away"]] = 0
    r = r.loc[r.ht_home.between(0, r.ft_home) & r.ht_away.between(0, r.ft_away)].copy()
    x = r.rename(
        columns={
            "home": "a",
            "away": "b",
            "match_id": "game_id",
            "ft_home": "pf",
            "ft_away": "pa",
            "ht_home": "a_first_half",
            "ht_away": "b_first_half",
        }
    )
    x["u"] = x.a_first_half + x.b_first_half
    x["neutral"] = False
    return x, int(recover.sum())


def npb_rows(raw):
    league = raw.loc[
        ~raw.home_code.isin(["PL", "CL"]) & ~raw.away_code.isin(["PL", "CL"])
    ].copy()
    if (
        len(league) != 874
        or not league.competition.eq("Baseball/NPB").all()
        or not league.date.str.startswith("2021-").all()
        or not league.game_id.is_unique
        or league[["home_score", "away_score"]].isna().any().any()
        or not league.source_url.str.startswith("https://npb.jp/").all()
    ):
        raise ValueError("Review NPB calendar before fitting")
    x = league.rename(
        columns={
            "home_team": "a",
            "away_team": "b",
            "home_score": "pf",
            "away_score": "pa",
        }
    )
    x["neutral"] = False
    for side, runs in [("a", x.pf), ("b", x.pa)]:
        x[side + "_shutout"] = runs.eq(0).astype(float)
        x[side + "_six_plus_runs"] = runs.ge(6).astype(float)
        x[side + "_close_game"] = (x.pf - x.pa).abs().eq(1).astype(float)
    return x


def reconcile(s, d, fields):
    stats = {}
    if s == "basketball":
        for row in pd.read_csv(EXTRA[s][0]).itertuples():
            mask = d.game_id.eq(row.legacy_game_id)
            if row.status == "UNDATED_DUPLICATE":
                d = d.loc[~mask].copy()
                continue
            if mask.sum() != 1 or not (
                d.loc[mask, "a"].item() == row.home_team
                and d.loc[mask, "b"].item() == row.away_team
            ):
                raise ValueError("EuroLeague identity mismatch")
            d.loc[mask, ["date", "pf", "pa"]] = [
                row.official_date,
                row.official_home_score,
                row.official_away_score,
            ]
            if row.status == "SCORE_CORRECTION":
                d.loc[mask, [k + "_" + f for k in ("a", "b") for f in fields]] = np.nan
            stats[row.status] = int(mask.sum())
    elif s == "baseball":
        mask = d.group.eq("Baseball/NPB") & d.date.str.startswith("2021-")
        x = npb_rows(pd.read_csv(EXTRA[s][0]))
        stats.update(replaced=int(mask.sum()), official_club_games=len(x))
        d = pd.concat([d.loc[~mask], x.reindex(columns=d.columns)], ignore_index=True)
    elif s == "soccer":
        raw = pd.read_csv(engine.source_files(s)[0], low_memory=False)
        raw = raw.loc[raw.date.lt(CUTOFF.isoformat())].copy()
        x, stats["derived_half_times"] = soccer_rows(raw)
        confirmed = pd.read_csv(EXTRA[s][0])
        recovered = confirmed.loc[confirmed.status.eq("MISSING_HALF_TIME_RECOVERED")]
        supp = pd.read_csv(EXTRA[s][1])
        for src, keys in [
            (recovered, ["source_ht_home", "source_ht_away"]),
            (supp, ["ht_home", "ht_away"]),
        ]:
            check = x.set_index("game_id").loc[src.match_id]
            if not np.array_equal(
                check[["a_first_half", "b_first_half"]].values, src[keys].values
            ):
                raise ValueError("Half-time correction disagreement")
        if tuple(
            x.loc[
                x.game_id.eq("8fc12ecbbad81635"), ["a_first_half", "b_first_half"]
            ].values[0]
        ) != (0, 2):
            raise ValueError("Bremen half-time changed")
        stats.update(
            recovered_check=len(recovered),
            supplement_check=len(supp),
            forfeits=int(raw.match_id.isin(FORFEITS).sum()),
            missing_unresolved=int(
                (
                    raw.status.eq("PLAYED")
                    & ~raw.match_id.isin(FORFEITS)
                    & (raw.ht_home.isna() | raw.ht_away.isna())
                ).sum()
            )
            - stats["derived_half_times"],
        )
        d = x.reindex(columns=d.columns).copy()
    d["group"] = d.competition
    d["day"] = pd.to_datetime(d.date).map(date.toordinal)
    d["known"] = d.day + 1
    if s != "soccer":
        d["u"] = d.pf - d.pa
    d["v"] = d.pf + d.pa
    d["y"] = 0.5 + 0.5 * np.sign(d.pf - d.pa)
    if (
        d.duplicated(["competition", "game_id"]).any()
        or d.a.eq(d.b).any()
        or d[["game_id", "a", "b", "day", "pf", "pa", "u", "v"]].isna().any().any()
        or d.known.max() > CUTOFF.toordinal()
        or d[["pf", "pa"]].min().min() < 0
    ):
        raise ValueError("Invalid observations")
    if s != "baseball":
        d = d.drop_duplicates(["competition", "day", "a", "b"], keep=False)
    return d.sort_values(["day", "competition", "game_id"]).reset_index(
        drop=True
    ), stats


def projections(s, d, x, ok, y):
    day, known = d.day.to_numpy(), d.known.to_numpy()
    pred = np.full(y.shape, np.nan)
    for year in range(2023, 2027):
        start = date(year, 1, 1).toordinal()
        train = ok & (known <= start)
        test = ok & (day >= start) & (day < date(year + 1, 1, 1).toordinal())
        if train.sum() >= 100 and test.any():
            model = refresh.fit(s, x[train], y[train], known[train], start)
            pred[test] = engine.predict(model, x[test])
    keep = np.isfinite(pred).all(axis=1)
    values = np.column_stack([pred, y] if s == "cricket" else [pred, y, d.y])
    return d.loc[keep].reset_index(drop=True), values[keep]


def folds(s, base, values, year):
    start = date(year, 1, 1).toordinal()
    known = base.known.to_numpy()
    for group, idx in base.groupby("group").indices.items():
        past = idx[known[idx] <= start]
        test = idx[
            (base.day.to_numpy()[idx] >= start)
            & (known[idx] <= date(year + 1, 1, 1).toordinal())
        ]
        if len(past) >= 80 and len(test):
            pool = refresh.Paths(s, values[past], known[past], start)
            p, t = grid(pool, values[test], refresh.NAMES)
            yield group, p, t


def build_part(s, d, x, ok, state, y):
    base, values = projections(s, d, x, ok, y)
    training = [r for yr in (2024, 2025) for r in folds(s, base, values, yr)]
    weights = learn(*(np.concatenate([r[k] for r in training]) for k in (1, 2)))
    tests = []
    for group, p, t in folds(s, base, values, 2026):
        loss = grade(p @ weights, t)[0]
        tests.append(
            {"group": group, "games": len(t), "joint_brier": float(loss.mean())}
        )
    archive = {}
    for g, ix in base.groupby("group").indices.items():
        if len(ix) < 80:
            continue
        if s == "soccer" and not (values[ix, 3] == 0).any():
            raise ValueError("No scoreless support for " + g)
        archive[g] = {
            "paths": values[ix].tolist(),
            "known": base.known.to_numpy()[ix].tolist(),
        }
    model = refresh.fit(s, x[ok], y[ok], d.known.to_numpy()[ok], CUTOFF.toordinal())
    return {
        "model": model,
        "weights": weights.tolist(),
        "state": state,
        "tests": tests,
        "archive": archive,
        "training_rows": int(ok.sum()),
        "rows": len(d),
        "last": d.date.max(),
    }


def sources(s):
    return {**refresh.inputs(s), **{str(f): refresh.digest(f) for f in EXTRA[s]}}


def build(s):
    before = sources(s)
    if s == "cricket":
        d, x, ok, state, y = cricket.observations(CUTOFF)
        international = d.group.str.endswith("T20I").to_numpy()
        parts = {}
        for name, mask in [
            ("international", international),
            ("domestic", ~international),
        ]:
            # Team and group state are keyed by competition in engine.design.
            comps = set(d.loc[mask, "group"])
            sub = {
                key: {k: v for k, v in table.items() if k in comps}
                for key, table in state.items()
            }
            parts[name] = build_part(
                s, d.loc[mask].reset_index(drop=True), x[mask], ok[mask], sub, y[mask]
            )
        stats = {}
    else:
        d, fields = engine.load(s)
        d, stats = reconcile(s, d, fields)
        d = normalize(expand(s, d))
        x, ok, state = engine.design(s, d, fields)
        parts = {"all": build_part(s, d, x, ok, state, d[["u", "v"]].to_numpy(float))}
    if sources(s) != before:
        raise ValueError("Training sources changed")
    return {
        "sport": s,
        "through": str(CUTOFF),
        "endpoint": engine.ENDPOINTS[s],
        "inputs": before,
        "corrections": stats,
        "parts": parts,
        "components": list(refresh.NAMES),
    }


def reviewed():
    """SHA-256 of each reviewed private snapshot, by sport."""
    import csv

    with (REPORT / "models.csv").open(encoding="utf8", newline="") as fp:
        rows = list(csv.DictReader(fp))
    hashes = {r["sport"]: r["sha256"] for r in rows}
    if len(rows) != len(SPORTS) or set(hashes) != set(SPORTS):
        raise ValueError("Incomplete reviewed snapshot list")
    return hashes


def save(path, data):
    raw = json.dumps(
        data, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("Use a fresh snapshot folder")
    else:
        with path.open("xb") as fp:
            fp.write(raw)


def portable_data(blob):
    return {
        key: blob[key]
        for key in ("sport", "through", "endpoint", "parts", "components")
    }


def export_models(store):
    from tempfile import TemporaryDirectory

    from ml import model_snapshot

    with TemporaryDirectory() as folder:
        for s in SPORTS:
            data = json.loads((store / (s + ".json")).read_bytes())
            save(Path(folder) / (s + ".json"), portable_data(data))
        if not PORTABLE.exists():
            model_snapshot.export(Path(folder), PORTABLE, SPORTS)
        for s in SPORTS:
            if model_snapshot.read(PORTABLE, s) != json.loads(
                (Path(folder) / (s + ".json")).read_bytes()
            ):
                raise ValueError("Portable fit differs from the local snapshot")
    print(model_snapshot.verify(PORTABLE))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, default=STORE)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    if args.store.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("Private model bundle required")
    if not args.verify:
        args.store.mkdir(exist_ok=True, parents=True)
    hashes = {}
    with threadpool_limits(1):
        for s in SPORTS:
            path = args.store / (s + ".json")
            if not args.verify:
                save(path, build(s))
            blob = json.loads(path.read_bytes())
            if blob["sport"] != s or blob["inputs"] != sources(s):
                raise ValueError("Mismatched training sources")
            hashes[s] = refresh.digest(path)
            print(s, blob["corrections"], flush=True)
            for name, part in blob["parts"].items():
                n = sum(r["games"] for r in part["tests"])
                print(
                    name,
                    part["rows"],
                    part["training_rows"],
                    len(part["archive"]),
                    n,
                    sum(r["joint_brier"] * r["games"] for r in part["tests"]) / n,
                    flush=True,
                )
    path = args.store / "manifest.json"
    if args.verify:
        if hashes != json.loads(path.read_bytes()) or hashes != reviewed():
            raise ValueError("Model hash mismatch")
    else:
        save(path, hashes)
    if args.export:
        if hashes != reviewed():
            raise ValueError("Only the reviewed snapshot can be exported")
        export_models(args.store)


if __name__ == "__main__":
    main()
