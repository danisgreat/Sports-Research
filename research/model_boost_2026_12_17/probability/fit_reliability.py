"""Learn the track-record slope from settled requested lines and test it month by month.

Reads: model probability, result, date, game. The replay files contain no price, and the line is used only to drop the mirror side of the
same line. One weight per game, so a game with ten lines counts once. A month is corrected only with games settled 21 days earlier.
Run from the repository root: python -m research.model_boost_2026_12_17.probability.fit_reliability
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ml.boost import MODELS, ROOT

HERE = Path(__file__).resolve().parent
LAG = pd.Timedelta(days=21)
PRIOR = 2.0  # pull towards slope 1, worth about two games of evidence
CUT = pd.Timestamp("2026-12-15")


def lines(path=MODELS / "continuation" / "replay.csv", col="p"):
    d = pd.read_csv(path)
    d = d[d.result.isin(["WIN", "LOSS"]) & d[col].notna() & (d.synthetic == 0)].copy()
    d["y"] = (d.result == "WIN").astype(float)
    push = d.push.fillna(0) if "push" in d else 0.0
    d["q"] = (d[col] / (1 - push)).clip(0.001, 0.999)
    d["x"] = np.log(d.q / (1 - d.q))
    d["date"] = pd.to_datetime(d.date)
    over = d.side.isin(["OVER", "UNDER"])
    d["key"] = np.where(over, d.line.astype(str), d.line.abs().astype(str))
    d["first"] = d.side.isin(["OVER", "HOME"])
    d = d.sort_values(["card", "axis", "family", "key", "first"], ascending=[True] * 4 + [False])
    d = d.drop_duplicates(["card", "axis", "family", "key"])
    d["w"] = 1 / d.groupby("game_key").y.transform("size")
    return d.reset_index(drop=True)


FAMILY_PRIOR = 16.0  # pull of one kind of line towards the slope of all lines: a spread of 0.25 between kinds, set before testing


def slope(x, y, w, centre=1.0, prior=PRIOR):
    b = centre
    for _ in range(50):
        p = 1 / (1 + np.exp(-b * x))
        step = ((w * x * (y - p)).sum() - prior * (b - centre)) / ((w * x * x * p * (1 - p)).sum() + prior)
        b += step
        if abs(step) < 1e-10:
            break
    return float(np.clip(b, 0.0, 1.0))  # may only make a forecast less extreme


def fit(d):
    return slope(d.x.to_numpy(), d.y.to_numpy(), d.w.to_numpy())


def by_family(d):
    """One slope per kind of line, pulled towards the slope of all lines when there are few games. Tested only: it did no better, so it is not used."""
    b = fit(d)
    out = {}
    for name, g in d.groupby("family"):
        w = 1 / g.groupby("game_key").y.transform("size").to_numpy()
        out[name] = slope(g.x.to_numpy(), g.y.to_numpy(), w, b, FAMILY_PRIOR)
    return b, out


def resample(d, reps=2000, seed=20261222):
    rng = np.random.default_rng(seed)
    groups = [g[["x", "y", "w"]].to_numpy() for _, g in d.groupby("game_key")]
    out = []
    for _ in range(reps):
        m = np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        out.append(slope(m[:, 0], m[:, 1], m[:, 2]))
    return [float(v) for v in np.quantile(out, [0.05, 0.95])]


def loss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def walk(d):
    out, per = pd.Series(np.nan, index=d.index), pd.Series(np.nan, index=d.index)
    used = {}
    for m in pd.period_range(d.date.min(), d.date.max(), freq="M"):
        past = d[d.date <= m.start_time - LAG]
        b = fit(past) if past.game_key.nunique() >= 30 else 1.0
        now = d.date.dt.to_period("M") == m
        out[now] = 1 / (1 + np.exp(-b * d.x[now]))
        kinds = by_family(past)[1] if past.game_key.nunique() >= 30 else {}
        per[now] = 1 / (1 + np.exp(-d.family[now].map(kinds).fillna(b).astype(float) * d.x[now]))
        used[str(m)] = {"slope": round(b, 4), "games": int(past.game_key.nunique())}
    return out, per, used


def main():
    d = lines()
    d["record"], d["by_kind"], used = walk(d)
    rows = []
    rng = np.random.default_rng(7)
    parts = [("ALL", d), ("BEFORE_NOVEMBER", d[d.date < "2026-11-01"]), ("FROM_NOVEMBER", d[d.date >= "2026-11-01"])]
    parts += [("SPORT " + k, g) for k, g in d.groupby("sport")] + [("KIND " + k, g) for k, g in d.groupby("family")]
    for name, g in parts:
        gap = pd.Series(loss(g.record, g.y) - loss(g.q, g.y), index=g.index)
        t = gap.groupby(g.game_key).agg(["sum", "size"]).to_numpy()
        ix = rng.integers(0, len(t), (4000, len(t)))
        boot = t[ix, 0].sum(1) / t[ix, 1].sum(1)
        rows.append(
            {
                "part": name,
                "games": g.game_key.nunique(),
                "lines": len(g),
                "favoured_side_won": np.where(g.q >= 0.5, g.y, 1 - g.y).mean(),
                "model_said": np.maximum(g.q, 1 - g.q).mean(),
                "record_said": np.maximum(g.record, 1 - g.record).mean(),
                "log_loss_model": loss(g.q, g.y).mean(),
                "log_loss_record": loss(g.record, g.y).mean(),
                "log_loss_slope_per_kind": loss(g.by_kind, g.y).mean(),
                "log_loss_coin": np.log(2),
                "change": gap.mean(),
                "change_low": np.quantile(boot, 0.025),
                "change_high": np.quantile(boot, 0.975),
            }
        )
    table = pd.DataFrame(rows).round(5)
    table.to_csv(HERE / "reliability_test.csv", index=False, lineterminator="\n")
    final = d[d.date <= CUT - LAG]
    rec = {
        "slope": round(fit(final), 4),
        "slope_range": [round(v, 4) for v in resample(final)],
        "games": int(final.game_key.nunique()),
        "lines": int(len(final)),
        "through": str(final.date.max().date()),
        "use_from": str(CUT.date()),
        "months": used,
        "source": "continuation/replay.csv (model probability, result, date and game only)",
    }
    (ROOT / "ml" / "boost" / "reliability.json").write_text(json.dumps(rec, indent=1) + "\n", "utf8")
    print(table.to_string(index=False))
    print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main()
