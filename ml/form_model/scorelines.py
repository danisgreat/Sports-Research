"""Learn margins and totals, then find joint outcomes of comparable past projections."""

import json
from datetime import date

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from ml import model_snapshot as snapshot

from .games import NEUTRAL, SCALES, load, replay

# Hockey's score columns are regulation goals even when the winner flag includes OT.
ENDPOINTS = {"ice_hockey": "regulation", "soccer": "source full time"}
MIN_SAMPLE = 100


def blank():
    return [0, 0.0, 0.0]


def totals_features(state, comp, a, b, x):
    league = state[comp]
    mean = league["total"][1]
    ta, tb = league["teams"][a], league["teams"][b]
    return [
        1.0,
        mean,
        league["total"][2] - mean,
        ta[1] + tb[1] - 2 * mean,
        ta[2] + tb[2] - 2 * mean,
        abs(x[1]),
        abs(x[4]),
        float(x[0]),
    ]


def advance(t, total, scale):
    t[0] += 1
    t[1] += (total - t[1]) / min(t[0], scale)
    t[2] += (total - t[2]) / min(t[0], max(5, scale // 5))


def design(d, x):
    """Snapshot both team and competition totals before processing a date."""
    state, rows, ready = {}, [], []
    values = (d.result_for + d.result_against).to_numpy()
    for indices in d.groupby("day", sort=False).indices.values():
        updates = []
        for i in indices:
            comp, a, b = d.competition.iat[i], d.a.iat[i], d.b.iat[i]
            league = state.setdefault(comp, {"total": blank(), "teams": {}})
            left, right = [league["teams"].setdefault(k, blank()) for k in (a, b)]
            ready.append(league["total"][0] >= 60 and min(left[0], right[0]) >= 5)
            rows.append(totals_features(state, comp, a, b, x[i]))
            updates.append((league["total"], left, right, values[i]))
        for league, left, right, value in updates:
            advance(league, value, 250)
            advance(left, value, 30)
            advance(right, value, 30)
    return np.array(rows), np.array(ready), state


def weights(projections, query, scale):
    distance = np.sum(((projections - query) / scale) ** 2, axis=1)
    width = max(0.04, np.partition(distance, 49)[49])
    return np.exp(-0.5 * (distance - distance.min()) / width)


def evaluate(comp, archive, predicted, outcomes):
    """Joint CDF Brier at nine training-defined points. Use the same archive for the flat reference."""
    scale = np.maximum(archive[:, :2].std(axis=0), 0.5)
    cuts = np.quantile(archive[:, 2:], [0.25, 0.5, 0.75], axis=0)
    grid = np.array([(m, s) for m in cuts[:, 0] for s in cuts[:, 1]])
    targets = (archive[:, None, 2:] <= grid).all(axis=2).astype(float)
    actual = (outcomes[:, None, :] <= grid).all(axis=2)
    estimated = np.array(
        [np.average(targets, axis=0, weights=weights(archive[:, :2], q, scale)) for q in predicted]
    )
    baseline = targets.mean(axis=0)
    return {
        "competition": comp,
        "n": len(actual),
        "archive": len(archive),
        "joint_brier": np.mean((estimated - actual) ** 2),
        "reference": np.mean((baseline - actual) ** 2),
        "margin_mae": np.abs(outcomes[:, 0] - predicted[:, 0]).mean(),
        "total_mae": np.abs(outcomes[:, 1] - predicted[:, 1]).mean(),
    }


def run_scores(out, through):
    reports = []
    for sport in SCALES:
        if sport in NEUTRAL:
            continue
        d, _ = load(sport, through)
        d = d.reset_index(drop=True)
        x, _, _ = replay(d, sport)
        totals, ready, state = design(d, x)
        outcomes = np.column_stack([d.margin, d.result_for + d.result_against])
        if not np.equal(outcomes, np.round(outcomes)).all():
            raise ValueError("Need integer score units")
        estimates = np.full_like(outcomes, np.nan, dtype=float)
        for year in [2024, 2025, 2026, None]:
            end = date(year, 1, 1) if year else through
            train = ready & (d.known.to_numpy() <= end.toordinal())
            coefs = []
            for j, matrix in enumerate([x, totals]):
                fit = Ridge(alpha=50, fit_intercept=False).fit(matrix[train], outcomes[train, j])
                coefs.append(fit.coef_.tolist())
                if year:
                    test = ready & d.date.str.startswith(str(year)).to_numpy()
                    estimates[test, j] = fit.predict(matrix[test])
        archive = {}
        for comp, ix in d.groupby("competition").indices.items():
            ix = ix[np.isfinite(estimates[ix, 0])]
            data = np.column_stack([estimates[ix], outcomes[ix]])
            mask = d.date.iloc[ix].str.startswith("2026").to_numpy()
            if (~mask).sum() >= MIN_SAMPLE and mask.any():
                reports.append(evaluate(comp, data[~mask], estimates[ix][mask], outcomes[ix][mask]))
                archive[comp] = data.round(6).tolist()
        blob = {"state": state, "coef": coefs, "archive": archive, "through": str(through)}
        (out / f"score_{sport}.json").write_text(
            json.dumps(blob, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8"
        )
        print(sport, len(archive), "score histories", flush=True)
    pd.DataFrame(reports).to_csv(out / "score_tests.csv", index=False, float_format="%.10g")


def probabilities(archive, query, handicap, total, direction):
    """Use one shared weighted distribution. A push never counts as a win."""
    if (
        not np.isfinite([handicap, total]).all()
        or total < 0
        or any(2 * v != round(2 * v) for v in [handicap, total])
        or direction not in ("over", "under")
    ):
        raise ValueError("Supply a signed first-team handicap and an over/under total in half or whole units")
    scale = np.maximum(archive[:, :2].std(axis=0), 0.5)
    w = weights(archive[:, :2], query, scale)
    w /= w.sum()
    margin, combined = archive[:, 2] + handicap, archive[:, 3] - total
    if direction == "under":
        combined *= -1

    def side(diff):
        return {
            "win": float(w[diff > 0].sum()),
            "push": float(w[diff == 0].sum()),
            "loss": float(w[diff < 0].sum()),
        }

    return {
        "projection_margin": float(query[0]),
        "projection_total": float(query[1]),
        "first_handicap": handicap,
        "total": total,
        "direction": direction,
        "handicap_probabilities": side(margin),
        "total_probabilities": side(combined),
        "both_win": float(w[(margin > 0) & (combined > 0)].sum()),
        "effective_neighbors": round(float(1 / (w @ w)), 1),
    }


def lines(folder, data, comp, a, b, x, handicap, total, direction):
    sport = data["sport"]
    if sport in NEUTRAL:
        raise ValueError("No team score model for tennis or cricket")
    blob = (
        snapshot.read(folder, f"score_{sport}.json")
        if folder == snapshot.FORM
        else json.loads((folder / f"score_{sport}.json").read_text(encoding="utf-8"))
    )
    if comp not in blob["archive"] or blob["through"] != data["through"]:
        raise ValueError("No tested score archive for this competition and cutoff")
    teams = blob["state"][comp]["teams"]
    if min(teams[a][0], teams[b][0]) < 5:
        raise ValueError("Need at least five historical games per team")
    row = totals_features(blob["state"], comp, a, b, x)
    query = np.array([x @ np.array(blob["coef"][0]), np.dot(row, blob["coef"][1])])
    archive = np.asarray(blob["archive"][comp])
    return dict(
        endpoint=ENDPOINTS.get(sport, "recorded final score"),
        **probabilities(archive, query, handicap, total, direction),
    )
