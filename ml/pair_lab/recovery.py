"""Independent supplemental replay using exact public event IDs, dates and supplied labels."""

import argparse
import io
import json
import zipfile
from datetime import date
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models import cricket, engine, forecast, replay
from ml.sport_models.data import CUTOFF, PRIVATE, games, load

from . import model
from .adaptive import load_fit
from .conditional import ConditionalPool
from .history import history, prior_and_test
from .policy import evaluate
from .projections import candidates
from .scenarios import weights_for

CACHE = PRIVATE / "models/supplement_20261213"
CASES = [
    (
        "202612019C4D7FA214524DB2-G0005",
        "basketball",
        "Basketball/NBA",
        "2026-12-01",
        "401910070",
        "MIA",
        "ATL",
        "MIA",
        "ATL",
    ),
    (
        "202612019C4D7FA214524DB2-G0011-retry1",
        "ice_hockey",
        "Ice Hockey/NHL",
        "2026-12-02",
        "401892840",
        "MTL",
        "TBL",
        "MTL",
        "TB",
    ),
    (
        "MINI20261206T0737A-G0001",
        "ice_hockey",
        "Ice Hockey/NHL",
        "2026-12-05",
        "401892863",
        "CGY",
        "WSH",
        "CGY",
        "WSH",
    ),
    (
        "MINI20261206T0335A-G0001",
        "soccer",
        "Soccer/Premier League",
        "2026-12-05",
        "401879210",
        "Manchester United FC",
        "Coventry City FC",
        "MAN",
        "COV",
    ),
    (
        "MINI20261205T1920A-G0001",
        "cricket",
        "Cricket/WBBL",
        "2026-12-05",
        "1543986",
        "Perth Scorchers",
        "Sydney Sixers",
        "Perth Scorchers",
        "Sydney Sixers",
    ),
]


def fetch(s, event, dt, home, away):
    CACHE.mkdir(parents=True, exist_ok=True)
    dest = CACHE / (event + ".json")
    league = {
        "soccer": "soccer/eng.1",
        "basketball": "basketball/nba",
        "ice_hockey": "hockey/nhl",
    }.get(s)
    url = (
        f"https://site.api.espn.com/apis/site/v2/sports/{league}/summary?event={event}"
        if league
        else "https://cricsheet.org/downloads/wbb_female_json.zip"
    )
    if not dest.exists():
        with urlopen(url, timeout=30) as stream:
            raw = stream.read()
        if not league:
            raw = zipfile.ZipFile(io.BytesIO(raw)).read(event + ".json")
        json.loads(raw)
        with dest.open("xb") as stream:
            stream.write(raw)
    obj = json.loads(dest.read_bytes())
    if s == "cricket":
        info = obj["info"]
        inn = obj["innings"][0]
        if (
            info["dates"] != [dt]
            or info["overs"] != 20
            or inn["team"] != home
            or set(info["teams"]) != {home, away}
            or inn.get("penalty_runs")
        ):
            raise ValueError("Cricket fixture mismatch")
        overs = inn["overs"]
        if len(overs) != 20 or [o["over"] for o in overs] != list(range(20)):
            raise ValueError("Check over allocation")
        scores = [
            sum(b["runs"]["total"] for o in overs[:i] for b in o["deliveries"])
            for i in (6, 20)
        ]
    else:
        game = obj["header"]["competitions"][0]
        teams = {p["homeAway"]: p for p in game["competitors"]}
        if (
            str(game["id"]) != event
            or not game["status"]["type"]["completed"]
            or [teams[k]["team"]["abbreviation"] for k in ("home", "away")]
            != [home, away]
        ):
            raise ValueError("Score mismatch")
        when = pd.Timestamp(game["date"]).tz_convert(
            "Europe/London" if s == "soccer" else "America/New_York"
        )
        if str(when.date()) != dt:
            raise ValueError("Event date mismatch")
        a, b = [int(teams[k]["score"]) for k in ("home", "away")]
        if s == "soccer":
            goals = [
                p["period"]["number"] for p in obj["keyEvents"] if p.get("scoringPlay")
            ]
            if len(goals) != a + b or set(goals) - {1, 2}:
                raise ValueError("Incomplete regulation goals")
            scores = [goals.count(1), a + b]
        else:
            scores = [a - b, a + b]
    return scores, url, games.digest(dest)


def rebuild(s, group, day, a, b):
    # Refit exactly the Jan 2026 estimators. Build state with results available by fixture day.
    if s == "cricket":
        d, x, ok, _, y = cricket.observations(CUTOFF)
        fields = ["early_wickets", "boundary_runs", "dots"]
    else:
        d, fields = load(s)
        x, ok, _ = engine.design(s, d, fields)
        y = d[["u", "v"]].to_numpy(float)
    train = ok & (d.known.to_numpy() <= date(2026, 1, 1).toordinal())
    prior = d[d.known <= day]
    _, _, state = engine.design(s, prior, fields)
    pool, left, right = engine.keys(s, group, a, b)
    lg = state["groups"][group]
    l, r = state["teams"][pool][left], state["teams"][pool][right]
    if not engine.ready(lg, l, r):
        raise ValueError("Insufficient prior history")
    test = np.array([engine.row(s, lg, l, r, day, group, s == "cricket")])
    return candidates(s, x[train], y[train], test)[0], day - min(l["last"], r["last"])


def run(out):
    forecast.verify(engine.DEFAULT)
    p = pd.read_csv(replay.INTAKE / "PICKS.csv", keep_default_na=False)
    outcomes = pd.concat(
        [
            pd.read_csv(f)
            for f in (replay.INTAKE.parent.parent / "outcomes").glob("*/OUTCOMES.csv")
        ]
    )
    records = []
    for key, s, g, dt, event, a, b, home, away in CASES:
        scores, url, sha = fetch(s, event, dt, home, away)
        day = date.fromisoformat(dt).toordinal()
        d, preds, y, _, _, w = load_fit(s)
        matching = d.index[(d.group == g) & (d.day == day) & (d.a == a) & (d.b == b)]
        if len(matching) == 1:
            i = matching.item()
            if not np.array_equal(y[i], scores):
                raise ValueError("Conflicting score")
            pred = preds[i]
            lag = None
        elif len(matching) == 0:
            pred, lag = rebuild(s, g, day, a, b)
        else:
            raise ValueError("Duplicate event")
        lines = p[p.card_key == key].copy()
        lines["period"] = ""
        if s == "soccer":
            lines.loc[lines.family.eq("PERIOD"), "period"] = "FIRST_HALF"
        if s == "cricket":
            lines["period"] = lines.label.map({"L1": "TWENTY", "L2": "SIX"})
        rows = lines.to_dict("records")
        hist = history(s)
        pre, _ = prior_and_test(hist, 2026)
        paths = hist.loc[pre & hist.group.eq(g)].filter(regex=r"^v\d+$").to_numpy(float)
        pool = ConditionalPool(s, paths)
        alpha = weights_for(s, model(s, engine.DEFAULT))
        base = evaluate(pool, pred[:, 0], alpha, rows)
        adapt = evaluate(pool, pred @ w.get(g, w["_pooled"]), alpha, rows)
        results = {}
        for row in rows:
            if s == "cricket":
                z = (
                    scores[0 if row["period"] == "SIX" else 1] - float(row["line"])
                ) * (1 if row["side"] == "OVER" else -1)
            else:
                z = forecast.effect(
                    s, row, np.array([[*scores, float(scores[0] > 0)]])
                )[1][0]
            grade = ("LOSS", "PUSH", "WIN")[int(np.sign(z)) + 1]
            saved = outcomes[
                (outcomes.card_key == key)
                & (outcomes.label == row["label"])
                & (outcomes.side == row["side"])
            ]
            if len(saved) and set(saved.grade) != {grade}:
                raise ValueError("Conflicting prior grade")
            results[row["label"], row["side"]] = grade
        for method, obj in [
            ("release", base),
            ("conditional", base),
            ("adaptive", adapt),
        ]:
            candidate = obj["candidates"][
                obj["choices"]["expected" if method == "adaptive" else method]
            ]
            hit = int(all(results[tuple(k)] == "WIN" for k in candidate["pair"]))
            prob = candidate["release" if method == "release" else "both_win"]
            records.append(
                {
                    "card_key": key,
                    "sport": s,
                    "competition": g,
                    "event": event,
                    "day": dt,
                    "policy": method,
                    "pair": json.dumps(candidate["pair"]),
                    "p": prob,
                    "hit": hit,
                    "error": (prob - hit) ** 2,
                    "first_target": scores[0],
                    "second_target": scores[1],
                    "max_lag_days_rebuilt": lag,
                    "source": url,
                    "sha256": sha,
                }
            )
        print(s, event, scores, flush=True)
    frame = pd.DataFrame(records)
    frame.to_csv(out / "supplement.csv", index=False, mode="x")
    previous = pd.read_csv(out / "selected.csv")
    combined = pd.concat([frame, previous[previous.policy.isin(frame.policy)]])
    if combined.duplicated(["card_key", "policy"]).any():
        raise ValueError("Overlap")
    print(
        combined.groupby("policy").agg(
            n=("hit", "size"), both=("hit", "sum"), brier=("error", "mean")
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    with threadpool_limits(1):
        run(p.parse_args().out)
