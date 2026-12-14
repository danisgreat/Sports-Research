"""Historical challenger checks on charted singles and T20 first innings."""

import io
import json
import zipfile
from collections import defaultdict

import numpy as np
import pandas as pd

from ml.pair_lab.events import overs
from ml.sim.tennis import match

from . import cached, save
from .register import read
from .simulation import crps


def tennis(t):
    fits = defaultdict(lambda: np.zeros(4))
    pools = defaultdict(lambda: np.zeros(4))
    rows = []
    # Use singles draws with standard 7-point deciding-set breakers in 2021.
    q = t[
        t.feed.eq("tennis")
        & t["rank"].isin([4, 5, 6, 7, 8, 10])
        & t.surface.isin(["Clay", "Grass", "Hard"])
    ]
    for g in q[q.year < 2021].itertuples():
        for p in json.loads(g.detail):
            data = np.array(
                [int(p[k]) for k in ("serve_pts", "return_pts", "return_pts_won")]
            )
            serve, ret, ret_won = data
            if min(serve, ret) <= 0:
                continue
            point_stats = np.array(
                [serve, int(p["first_won"]) + int(p["second_won"]), ret, ret_won]
            )
            pools[g.league[0], g.surface] += point_stats
            fits[g.league[0], p["player"]] += point_stats
    for g in q[q.year == 2021].itertuples():
        sex = g.league[0]
        s, w, r, v = pools[sex, g.surface]
        if min(s, r) < 100:
            continue

        def skill(name, sex=sex, w=w, s=s, v=v, r=r):
            a, b, c, d = fits[sex, name]
            return (b - a * w / s) / (a + 500), (d - c * v / r) / (c + 500)

        first, other = skill(g.a), skill(g.b)
        pa, pb = np.clip(
            [w / s + first[0] - other[1], w / s + other[0] - first[1]], 0.4, 0.85
        )
        best = 5 if sex == "m" and g.rank == 4 else 3
        if max(g.score_a, g.score_b) != best // 2 + 1:
            continue
        p = np.mean([match(pa, pb, best, a_first=f)["p_a"] for f in [True, False]])
        rows.append(
            {
                "event": g.event,
                "date": g.date,
                "rank": g.rank,
                "division": sex,
                "surface": g.surface,
                "serve_a": pa,
                "serve_b": pb,
                "p": p,
                "outcome": int(g.score_a > g.score_b),
            }
        )
    z = pd.DataFrame(rows)
    z["brier"] = (z.p - z.outcome) ** 2
    z["baseline"] = 0.25
    save("tennis_check", z, True)
    save(
        "tennis_results",
        z.groupby(["rank", "division", "surface"])
        .agg(
            n=("event", "size"),
            brier=("brier", "mean"),
            even_baseline=("baseline", "mean"),
        )
        .reset_index(),
    )
    print("tennis", len(z), z.brier.mean(), flush=True)


def innings(game):
    t = game["info"]
    if (
        t.get("overs") != 20
        or t.get("balls_per_over") != 6
        or t["outcome"].get("method")
    ):
        return []
    inn = game["innings"][0]
    if inn.get("penalty_runs") or inn.get("miscounted_overs"):
        return []
    lost = 0
    out = []
    for i, o in enumerate(inn["overs"], 1):
        if o["over"] != i - 1:
            return []
        legal = runs = wickets = 0
        for d in o["deliveries"]:
            legal += int(not ({"noballs", "wides"} & d.get("extras", {}).keys()))
            runs += d["runs"]["total"]
            wickets += sum(
                w["kind"] not in ("retired hurt", "retired not out")
                for w in d.get("wickets", [])
            )
        lost += wickets
        if lost > 10 or legal > 6 or (legal < 6 and lost != 10):
            return []
        out.append(
            {
                "over": i,
                "legal_balls": legal,
                "runs": runs,
                "wickets": wickets,
                "wickets_end": lost,
            }
        )
    return out if len(out) == 20 or lost == 10 else []


def cricket(t):
    rows = []
    z = t[t.feed.eq("sheets") & t["rank"].isin([15, 16, 17, 18])]
    for url, group in z.groupby("source"):
        with zipfile.ZipFile(io.BytesIO(cached(url))) as archive:
            for g in group.itertuples():
                game = json.loads(archive.read(g.event))
                q = innings(game)
                if (
                    not q
                    or game["innings"][0]["team"] != g.a
                    or sum(v["runs"] for v in q) != g.score_a
                ):
                    continue
                rows.extend(
                    dict(event=g.event, date=g.date, rank=g.rank, year=g.year, **p)
                    for p in q
                )
    d = pd.DataFrame(rows)
    save("cricket_overs", d, True)
    rng = np.random.default_rng(201521)
    results = []
    for rank, q in d.groupby("rank"):
        train = q[q.year < 2021]
        old = train.groupby("event").runs.sum().to_numpy()
        if len(old) < 15:
            continue
        _, totals = overs(train, 10000, rng)
        for event, x in q[q.year == 2021].groupby("event"):
            runs = x.runs.sum()
            results.append(
                {
                    "rank": rank,
                    "event": event,
                    "date": x.date.iloc[0],
                    "through": train.date.max(),
                    "train": len(old),
                    "runs": runs,
                    "mean": totals.mean(),
                    "crps": crps(totals, np.ones(len(totals)) / len(totals), runs),
                    "baseline": crps(old, np.ones(len(old)) / len(old), runs),
                }
            )
    results = pd.DataFrame(results)
    save("innings_check", results, True)
    check = (
        results.groupby("rank")
        .agg(
            n=("event", "size"),
            train=("train", "first"),
            observed=("runs", "mean"),
            simulated=("mean", "first"),
            crps=("crps", "mean"),
            baseline=("baseline", "mean"),
        )
        .reset_index()
    )
    save("innings_results", check)
    print(len(rows), len(results), check.to_string(index=False))


if __name__ == "__main__":
    d = read("reviewed_samples")
    tennis(d)
    cricket(d)
