"""Conditional first-innings T20 models. All features, other than the supplied context, lag by date."""

import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .data import BULK, CUTOFF, ROOT, csv, games, load
from .engine import DEFAULT, design, fit, predict

DIR = BULK / "cricket/v30.1"
FILES = ["INNINGS", "MATCHES", "PLAYING_XI", "PLAYER_BATTING", "PLAYER_BOWLING"]
MODELS = ("form", "venue", "lineups")
REPORT = ROOT / "research/sport_models"
EXAMPLE = "Cricket/Men's T20I"


def observations(cutoff):
    d, fields = load("cricket", cutoff)
    m = csv(DIR / "MATCHES.csv")
    inn = csv(DIR / "INNINGS.csv")
    m = m.loc[m.scheduled_overs.eq(20) & m.start_date.eq(m.end_date)]
    inn = inn.loc[inn.innings.eq(1) & inn.super_over.eq("N") & inn.format.eq("T20")]
    m = m.merge(
        inn[["match_id", "p2_runs", "p3_runs", "p1_runs", "runs", "p1_wickets", "p1_legal_balls"]],
        on="match_id",
        validate="one_to_one",
    )
    m["game_id"] = m.match_id.astype(str)
    d = d.merge(
        m[["game_id", "venue", "p2_runs", "p3_runs", "p1_runs", "runs", "p1_wickets", "p1_legal_balls"]],
        on="game_id",
        validate="one_to_one",
    )
    d["middle"] = d.p2_runs.fillna(0)
    d["death"] = d.p3_runs.fillna(0)
    d = d.loc[
        (d.u + d.middle + d.death).eq(d.v) & d.u.eq(d.p1_runs) & d.v.eq(d.runs) & d.p1_wickets.between(0, 10)
    ].reset_index(drop=True)
    d["venue"] = d.venue.fillna("")
    x, ready, state = design("cricket", d, fields)
    y = d[["u", "p1_wickets", "middle", "death"]].to_numpy(float)
    return d, x, ready, state, y


def squad_features(roster, prior):
    # Aggregate earlier batting/bowling innings for the named XI without using this game's batting order.
    if len(roster) != 11 or len(set(roster)) != 11:
        return [np.nan] * 4
    totals = np.sum([prior.get(player, [0] * 4) for player in roster], axis=0)
    balls, runs, events, apps = totals
    return [(runs + 240) / (balls + 200), (events + 10) / (balls + 200), np.log1p(balls), np.log1p(apps)]


def venue_features(stats):
    n, early, wickets, middle, death = stats
    return [
        np.log1p(n),
        (early + 230) / (n + 5),
        (wickets + 8) / (n + 5),
        (middle + 320) / (n + 5),
        (death + 200) / (n + 5),
    ]


def context(d, y):
    xi = csv(DIR / "PLAYING_XI.csv")
    xi = xi.loc[xi.role.eq("listed")].dropna(subset=["player_id"])
    xi["match_id"] = xi.match_id.astype(str)
    rosters = xi.groupby(["match_id", "team"]).player_id.agg(list).to_dict()
    results = {}
    for role, cols in [
        ("bat", ["balls", "runs", "dismissed"]),
        ("bowl", ["legal_balls", "runs_conceded", "wickets"]),
    ]:
        tab = csv(DIR / ("PLAYER_BATTING.csv" if role == "bat" else "PLAYER_BOWLING.csv"))
        tab = tab.loc[tab.format.eq("T20") & tab.innings.eq(1)].dropna(subset=["player_id"]).copy()
        if role == "bat":
            tab["dismissed"] = tab.dismissed.eq("Y").astype(float)
        by_match = defaultdict(list)
        for mid, team, pid, b, r, e in (
            tab[["match_id", "team", "player_id", *cols]].dropna().itertuples(index=False, name=None)
        ):
            by_match[(str(mid), team)].append((pid, [b, r, e, 1]))
        results[role] = by_match
    venues, players = {}, {}
    extras = []
    for ix in d.groupby("day", sort=True).indices.values():
        updates = []
        for i in ix:
            g = d.iloc[i]
            site = venues.setdefault(g.competition, {}).setdefault(g.venue, [0.0] * 5)
            features = venue_features(site)
            for role, team in [("bat", g.a), ("bowl", g.b)]:
                table = players.setdefault(g.competition, {}).setdefault(role, {})
                features += squad_features(rosters.get((g.game_id, team), []), table)
                for pid, values in results[role][g.game_id, team]:
                    updates.append((table.setdefault(pid, [0.0] * 4), values))
            if g.venue:
                updates.append((site, [1, *y[i]]))
            extras.append(features)
        for target, values in updates:
            for j, value in enumerate(values):
                target[j] += float(value)
    return np.array(extras), venues, players


def samples(archive, q):
    # Sample intact empirical paths (six overs, wickets, middle, death), never independent legs.
    scale = np.maximum(archive[:, :4].std(axis=0), [2.0, 0.15, 3.0, 3.0])
    dist = ((archive[:, :4] - q) / scale) ** 2 @ np.array([1.0, 0.4, 0.65, 0.4])
    bandwidth = max(0.38, np.partition(dist, 39)[39])
    weights = np.exp(-0.5 * (dist - dist.min()) / bandwidth)
    return archive[:, 4:], 0.95 * weights / weights.sum() + 0.05 / len(weights)


def assess(archive, test):
    y = archive[:, 4:]
    old = np.column_stack([y[:, 0], y[:, [0, 2, 3]].sum(axis=1)])
    actual = np.column_stack([test[:, 4], test[:, [4, 6, 7]].sum(axis=1)])
    cuts = np.quantile(old, [0.25, 0.5, 0.75], axis=0)
    grid = np.array([(a, b) for a in cuts[:, 0] for b in cuts[:, 1]])
    indicators = (old[:, None, :] <= grid).all(axis=2).astype(float)
    truth = (actual[:, None, :] <= grid).all(axis=2)
    weights = np.array([samples(archive, q)[1] for q in test[:, :4]])
    brier = ((weights @ indicators - truth) ** 2).mean()
    error = np.abs(actual - np.column_stack([test[:, 0], test[:, [0, 2, 3]].sum(axis=1)])).mean(axis=0)
    return {
        "n": len(test),
        "brier": brier,
        "flat": ((indicators.mean(axis=0) - truth) ** 2).mean(),
        "mae_6": error[0],
        "mae_20": error[1],
    }


def pair(archive, q, six, twenty):
    if not all(np.isfinite(v) and v >= 0 and 2 * v == round(2 * v) for v in (six, twenty)):
        raise ValueError("Expected nonnegative whole or half-run thresholds")
    y, w = samples(archive, q)
    runs = np.column_stack([y[:, 0], y[:, [0, 2, 3]].sum(axis=1)])
    flags = runs - [six, twenty]
    side = {"over": 1, "under": -1}
    probabilities = {
        f"{n}_{name}": float(w[(flags[:, k] * sign) > 0].sum())
        for k, n in enumerate([6, 20])
        for name, sign in side.items()
    }
    probabilities.update({f"{n}_push": float(w[flags[:, k] == 0].sum()) for k, n in enumerate([6, 20])})
    joint = {
        f"{a}/{b}": float(w[(flags[:, 0] * sa > 0) & (flags[:, 1] * sb > 0)].sum())
        for a, sa in side.items()
        for b, sb in side.items()
    }
    return {
        "lines": [six, twenty],
        "mean_runs": (w @ runs).tolist(),
        "mean_wickets_after_6": float(w @ y[:, 1]),
        "legs": probabilities,
        "both_win_6_then_20": joint,
        "best_pair": max(joint, key=joint.get),
        "effective_sample": float(1 / (w @ w)),
    }


def train_cricket(out=DEFAULT, cutoff=CUTOFF):
    out = Path(out)
    out.mkdir(exist_ok=True, parents=True)
    path = out / "t20_phases.json"
    if path.exists():
        raise FileExistsError(path)
    hashes = {f: games.digest(DIR / (f + ".csv")) for f in FILES}
    d, x, ok, state, y = observations(cutoff)
    ext, venues, players = context(d, y)
    curves, models, archives = {}, {}, {}
    results = []
    for name, width in zip(MODELS, [0, 5, 13]):
        matrix = np.column_stack([x, ext[:, :width]])
        eligible = ok.copy()
        if name == "lineups":
            eligible &= np.isfinite(ext).all(axis=1)
        projected = np.full_like(y, np.nan)
        for year in (2023, 2024, 2025, 2026):
            earlier = eligible & d.known.le(date(year, 1, 1).toordinal()).to_numpy()
            held = eligible & d.date.str.startswith(str(year)).to_numpy()
            model = fit("cricket", matrix[earlier], y[earlier])
            projected[held] = predict(model, matrix[held])
        models[name] = fit("cricket", matrix[eligible], y[eligible])
        paths = np.column_stack([projected, y])
        curves[name] = paths
        archives[name] = {}
        for comp, ix in d.groupby("competition").indices.items():
            ix = ix[np.isfinite(projected[ix, 0])]
            for year in (2025, 2026):
                mask = d.day.to_numpy()[ix] < date(year, 1, 1).toordinal()
                test = ix[d.date.iloc[ix].str.startswith(str(year)).to_numpy()]
                if mask.sum() < 80 or not len(test):
                    continue
                results.append(
                    {"model": name, "competition": comp, "year": year, **assess(paths[ix[mask]], paths[test])}
                )
                if year == 2026:
                    archives[name][comp] = paths[ix].round(8).tolist()
    frame = pd.DataFrame(results)
    val = frame[(frame.year == 2025) & frame.model.ne("lineups")].copy()
    loss = val.assign(loss=val.n * val.brier).groupby("model").loss.sum() / val.groupby("model").n.sum()
    chosen = loss.idxmin()
    report = {
        "cutoff": str(cutoff),
        "history": len(d),
        "eligible": int(ok.sum()),
        "chosen": chosen,
        "validation": loss.to_dict(),
        "tests": results,
        "source_hashes": hashes,
    }
    # 2026 replay fixed at pre-2026 reference paths, including the owner's actual Australia example.
    table = curves[chosen]
    prior = (d.competition.eq(EXAMPLE) & (d.date < "2026-01-01") & np.isfinite(table[:, 0])).to_numpy()
    replay = []
    for i in d.index[d.competition.eq(EXAMPLE) & d.date.str.startswith("2026") & np.isfinite(table[:, 0])]:
        g = d.iloc[i]
        res = pair(table[prior], table[i, :4], 58.5, 192.5)
        a, b = res["best_pair"].split("/")
        replay.append(
            {
                "id": g.game_id,
                "date": g.date,
                "bat": g.a,
                "bowl": g.b,
                "six": int(g.u),
                "twenty": int(g.v),
                "pair": res["best_pair"],
                "p_both": max(res["both_win_6_then_20"].values()),
                "both": int(((g.u > 58.5) == (a == "over")) and ((g.v > 192.5) == (b == "over"))),
            }
        )
        if g.game_id == "1528708":
            report["example"] = {**res, **replay[-1]}
    report["threshold_study"] = {
        "n": len(replay),
        "both": sum(r["both"] for r in replay),
        "pairs_above_90": sum(r["p_both"] >= 0.90 for r in replay),
    }
    if any(games.digest(DIR / (f + ".csv")) != h for f, h in hashes.items()):
        raise ValueError("Source changed during fitting")
    blob = {
        "state": state,
        "players": players,
        "venues": venues,
        "models": models,
        "archives": archives,
        "report": report,
    }
    path.write_text(json.dumps(blob, allow_nan=False, separators=(",", ":")), encoding="utf8")
    pd.DataFrame(replay).to_csv(out / "men_t20i_replay.csv", index=False)
    (out / "t20_report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf8")
    restored = json.loads(path.read_text(encoding="utf8"))
    if restored["report"] != report:
        raise ValueError("Report round trip failed")
    receipt = {
        p.name: games.digest(p)
        for p in [path, out / "men_t20i_replay.csv", out / "t20_report.json", Path(__file__)]
    }
    (out / "t20_hashes.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    return report


if __name__ == "__main__":
    with threadpool_limits(1):
        summary = train_cricket()
        print({k: v for k, v in summary.items() if k not in {"tests", "source_hashes"}})
