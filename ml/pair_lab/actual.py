"""All eligible supplied pairs, timing-safe diagnostics, calibration and screening."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit, logit
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from ml.sport_models import engine, forecast, replay

from .adaptive import load_fit
from .policy import evaluate

CALIBRATORS = ("raw", "platt", "temperature", "isotonic", "beta", "shrink")


def calibrate(train, test):
    x = train.p.to_numpy().clip(1e-6, 1 - 1e-6)
    y = train.hit.to_numpy()
    q = test.p.to_numpy().clip(1e-6, 1 - 1e-6)
    if np.unique(y).size < 2:
        raise ValueError("Need both outcome classes")
    t = minimize_scalar(
        lambda z: np.mean(np.logaddexp(0, logit(x) / z) - y * logit(x) / z),
        bounds=(0.25, 5),
        method="bounded",
    ).x
    ans = {
        "raw": q,
        "temperature": expit(logit(q) / t),
        "isotonic": IsotonicRegression(out_of_bounds="clip").fit(x, y).predict(q),
    }
    for name, f in [
        ("platt", lambda p: logit(p)[:, None]),
        ("beta", lambda p: np.column_stack([np.log(p), -np.log1p(-p)])),
    ]:
        ans[name] = LogisticRegression(C=1).fit(f(x), y).predict_proba(f(q))[:, 1]
    # Empirical Bayes partial pooling of observed success towards the raw forecast.
    rates = train.groupby("sport").hit.agg(["sum", "size"])
    ans["shrink"] = np.array(
        [
            (20 * p + rates.loc[s, "sum"]) / (20 + rates.loc[s, "size"])
            if s in rates.index
            else p
            for p, s in zip(q, test.sport, strict=True)
        ]
    )
    return ans


def calibrations(df):
    rows = []
    for policy, g in df.groupby("policy"):
        for day, held in g.groupby("day"):
            train = g[(g.known <= day) & (g.day < day) & ~g.event.isin(held.event)]
            if len(train) < 10 or train.hit.nunique() < 2:
                continue
            for method, probs in calibrate(train, held).items():
                for card, p, hit in zip(held.card_key, probs, held.hit, strict=True):
                    rows.append(
                        {
                            "card_key": card,
                            "policy": policy,
                            "method": method,
                            "train": len(train),
                            "p": p,
                            "hit": hit,
                            "error": (hit - p) ** 2,
                        }
                    )
    return pd.DataFrame(rows)


def screens(data):
    rows = []
    for policy, g in data.groupby("policy"):
        for threshold in [0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:
            for stable in [False, True]:
                sub = g[g.p.ge(threshold)]
                if stable:
                    sub = sub[
                        sub.stability.ge(0.75)
                        & sub.disagreement.le(0.05)
                        & sub.support.ge(80)
                        & sub.gap.ge(0.03)
                    ]
                rows.append(
                    {
                        "policy": policy,
                        "minimum": threshold,
                        "stability_filter": stable,
                        "graded": len(g),
                        "selected": len(sub),
                        "coverage": len(sub) / len(g),
                        "both_wins": int(sub.hit.sum()),
                        "rate": sub.hit.mean(),
                        "p": sub.p.mean(),
                        "brier": sub.error.mean(),
                    }
                )
    return pd.DataFrame(rows)


def benchmark(out):
    forecast.verify(engine.DEFAULT)
    cache = {}
    records = []
    choices = []

    def audit(card, g, pool, query, alpha, contracts, grades, signs, record):
        s = pool.sport
        if s not in cache:
            d, p, _y, _, _, w = load_fit(s)
            cache[s] = (d, p, w)
        d, p, w = cache[s]
        ix = d.index[
            (d.competition == g.competition)
            & (d.game_id == str(g.game_id))
            & (d.date == g.date)
        ].item()
        np.testing.assert_allclose(p[ix, :, 0], query, atol=1e-6)
        q = p[ix] @ w.get(d.group[ix], w["_pooled"])
        result = evaluate(pool, query, alpha, contracts)
        adaptive = evaluate(pool, q, alpha, contracts)
        values = {}
        for name, r in [
            ("release", result),
            ("conditional", result),
            ("robust", result),
            ("worst_case", result),
            ("adaptive", adaptive),
        ]:
            i = r["choices"][name if name != "adaptive" else "expected"]
            values[name] = r["candidates"][i]["pair"]
        meta = {
            "card_key": card.card_key,
            "event": str(g.game_id),
            "sport": s,
            "competition": g.competition,
            "day": d.day[ix],
            "known": d.known[ix],
            "toss": record.get("toss", "NA"),
            "facts": card.facts_observed,
            "required": card.facts_required,
        }
        for c in result["candidates"]:
            keys = [tuple(z) for z in c["pair"]]
            status = []
            for key in keys:
                if key not in signs:
                    break
                grade = ("LOSS", "PUSH", "WIN")[int(np.sign(signs[key])) + 1]
                if grades.get(key) != {grade}:
                    break
                status.append(grade)
            other = next(z for z in adaptive["candidates"] if z["pair"] == c["pair"])
            rec = dict(
                **meta,
                pair=json.dumps(c["pair"]),
                graded=len(status) == 2,
                outcome="/".join(status) if len(status) == 2 else "",
                release=c["release"],
                conditional=c["both_win"],
                adaptive=other["both_win"],
                low_stress=c["low_stress"],
                stability=c["stability"],
                disagreement=c["disagreement"],
                push=c["any_push"],
                dependence=c["dependence"],
                matrix=json.dumps(c["matrix_loss_push_win"]),
            )
            records.append(rec)
            if len(status) != 2:
                continue
            for name, pair in values.items():
                if pair != c["pair"]:
                    continue
                r = adaptive if name == "adaptive" else result
                z = other if name == "adaptive" else c
                field = name if name in ("release", "conditional") else "both_win"
                prob = z[field]
                diff = prob - max(
                    (j[field] for j in r["candidates"] if j["pair"] != pair), default=0
                )
                hit = int(status.count("WIN") == 2)
                choices.append(
                    dict(
                        **meta,
                        policy=name,
                        pair=json.dumps(pair),
                        p=prob,
                        hit=hit,
                        wins=status.count("WIN"),
                        push="PUSH" in status,
                        error=(prob - hit) ** 2,
                        log_loss=-np.log(max(1e-12, prob if hit else 1 - prob)),
                        gap=diff,
                        support=r["effective_games"],
                        disagreement=z["disagreement"],
                        stability=z["stability"],
                    )
                )

    with threadpool_limits(1):
        cards = replay.run(conditional=True, audit=audit, recover=True)
    df = pd.DataFrame(choices)
    common = df.groupby("card_key").policy.nunique().eq(5)
    df = df[df.card_key.isin(common.index[common])].copy()
    if df.duplicated(["sport", "event", "policy"]).any():
        raise ValueError("Repeated game")
    df["bin"] = np.floor(df.p * 10) / 10
    summaries = []
    for scope, sub in [
        ("all", df),
        ("no_conditional_toss", df[df.toss.ne("conditional")]),
    ]:
        for name, g in sub.groupby("policy"):
            summaries.append(
                {
                    "sample": scope,
                    "policy": name,
                    "graded": len(g),
                    "both_wins": g.hit.sum(),
                    "exactly_one": g.wins.eq(1).sum(),
                    "neither": g.wins.eq(0).sum(),
                    "pushes": g.push.sum(),
                    "mean_p": g.p.mean(),
                    "rate": g.hit.mean(),
                    "brier": g.error.mean(),
                    "log_loss": g.log_loss.mean(),
                }
            )
    tables = {
        "all_pairs": pd.DataFrame(records),
        "requests": cards,
        "selected": df,
        "policies": pd.DataFrame(summaries),
        "screens": screens(df),
        "calibration": calibrations(df),
        "reliability": df.groupby(["policy", "bin"])
        .agg(n=("hit", "size"), predicted=("p", "mean"), observed=("hit", "mean"))
        .reset_index(),
    }
    out.mkdir(exist_ok=True, parents=True)
    for name, rows in tables.items():
        rows.to_csv(out / (name + ".csv"), mode="x", index=False)
    print(tables["policies"].to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    benchmark(parser.parse_args().out)
