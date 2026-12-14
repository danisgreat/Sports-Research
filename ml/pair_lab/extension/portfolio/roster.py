"""Rebuild the as-of panel and simulate finite bench replacements with paired draws."""

import numpy as np
import pandas as pd

from .. import minutes
from ..availability import clubs
from ..availability import nba as parse
from . import BASE, DATA, cached, save
from .intake import nba


def budget(w):
    w = np.asarray(w, dtype=float).copy()
    if (
        (w < 0).any()
        or not np.isfinite(w).all()
        or (np.count_nonzero(w, axis=1) < 5).any()
    ):
        raise ValueError("infeasible rotation")
    out = np.zeros_like(w)
    for _ in range(6):
        left = 240 - out.sum(axis=1, keepdims=True)
        share = w * left / np.maximum(w.sum(axis=1, keepdims=True), 1e-15)
        full = share >= 48
        done = ~full.any(axis=1)
        out[done] += share[done]
        w[done] = 0
        out[full] = 48
        w[full] = 0
        if not full.any():
            break
    assert np.allclose(out.sum(axis=1), 240) and out.max() <= 48
    return out


def simulate(p, weights, star, rng, n=500):
    on = rng.random((n, len(p))) < p
    keep = on.sum(axis=1) - on[:, star] >= 5
    on = on[keep]
    if len(on) < 2:
        return
    w = on * np.maximum(weights, 0.01)
    base = budget(w)
    w[:, star] = 0
    return base, budget(w)


def main():
    original = pd.read_csv(DATA / "recovery/reports_late.csv.gz")
    used = set(original.source)
    teams = clubs()
    log = []
    new = []
    for u in nba():
        if u in used:
            continue
        b = cached(u)
        if not b:
            log.append([u, "unavailable", 0])
            continue
        try:
            rows = parse(b, u, teams)
            if any(r["report_time"][:10] != u.split("_")[-2] for r in rows):
                raise ValueError("date disagreement")
        except ValueError as e:
            log.append([u, str(e), 0])
            continue
        log.append([u, "parsed", len(rows)])
        new.extend(rows)
    print(len(new), len(log), flush=True)
    reports = pd.concat(
        [original, pd.DataFrame(new)], ignore_index=True
    ).drop_duplicates()
    save("bulletins", pd.DataFrame(log, columns=["url", "state", "rows"]))
    save("reports", reports, True)
    path = BASE / "reports.csv.gz"
    before = minutes.reports(DATA / "recovery/reports_late.csv.gz")
    after = minutes.reports(path)
    print(len(before), len(after), flush=True)
    save("asof", after, True)
    minutes.main(path, writer=save)
    x = pd.read_csv(BASE / "nba_minutes.csv.gz")
    rng = np.random.default_rng(814)
    draws = []
    for _, r in x.groupby(["team", "game_id"]):
        k = r.minutes.to_numpy().argmax()
        sim = simulate(
            r.p_play.where(~r.out, 0).to_numpy(), r.conditional.to_numpy(), k, rng
        )
        if sim is None:
            continue
        z, v = sim
        draws.append(
            r.assign(
                draws=len(z),
                sim_mean=z.mean(axis=0),
                p10=np.quantile(z, 0.1, axis=0),
                p90=np.quantile(z, 0.9, axis=0),
                absent_mean=v.mean(axis=0),
                delta=(v - z).mean(axis=0),
                absent_pid=r.pid.iloc[k],
            )
        )
    t = pd.concat(draws)
    save("rotations", t, True)
    summary = (
        t.assign(
            mae=(t.sim_mean - t.target).abs(),
            base=(t.minutes - t.target).abs(),
            covered=(t.p10 <= t.target) & (t.target <= t.p90),
        )
        .groupby(t.status.fillna("unknown"))
        .agg(
            n=("pid", "size"),
            mae=("mae", "mean"),
            fixed_mae=("base", "mean"),
            interval_coverage=("covered", "mean"),
        )
        .reset_index()
    )
    save("rotation_metrics", summary)
    print(summary)


if __name__ == "__main__":
    main()
