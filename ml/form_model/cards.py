"""Separate study of the supplied contracts. A winner forecast cannot price a spread or total."""

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

from ml import card_training
from ml.evaluation import card_history as history
from ml.evaluation import effective_settlement
from ml.rank_v6 import DRIVER

from .games import ROOT, digest
from .train import interval, scores

BUFFER = timedelta(days=7)
TEST_START = date(2026, 11, 1)
CANDIDATES = ("stated", "pooled", "grouped")


def terms(row, method):
    """Odd in log-odds, so symmetric stated pairs remain complementary."""
    if pd.isna(row.p):
        position = str(min(3, int(row.rank)))
        return {
            f"rank:{position}": 1.0,
            f"rank:{position}/{row.sport}": 0.35,
            f"rank:{position}/{row.family}": 0.35,
        }
    z = logit(row.p)
    values = {"slope": z}
    if method == "grouped":
        values.update({f"sport:{row.sport}": 0.5 * z, f"family:{row.family}": 0.5 * z})
    return values


def fit_cards(d, method):
    # Separate rank-only coefficients. No invented probabilities for the missing rows.
    records = [terms(r, method) for r in d.itertuples()]
    keys = sorted(set().union(*records))
    x = np.array([[r.get(k, 0.0) for k in keys] for r in records])
    y = d.y.to_numpy(float)
    w = 1.0 / d.groupby("card").card.transform("size").to_numpy()
    centre = np.array([1.0 if k == "slope" else 0.0 for k in keys])

    def objective(beta):
        z = x @ beta
        diff = beta - centre
        return (w @ (np.logaddexp(0.0, z) - y * z) + 3 * (diff @ diff), x.T @ ((expit(z) - y) * w) + 6 * diff)

    result = minimize(objective, centre, jac=True, method="L-BFGS-B")
    if not result.success:
        raise ValueError(result.message)
    coefs = dict(zip(keys, result.x.tolist()))
    if method == "stated":
        coefs["slope"] = 1.0
    return {"method": method, "coefficients": coefs}


def card_predict(model, d):
    coef = model["coefficients"]
    return np.array(
        [expit(sum(coef.get(k, 0.0) * v for k, v in terms(r, model["method"]).items())) for r in d.itertuples()]
    )


def select(d, floor):
    # Only rows already ranked by the analyst can be picked. Never promote a missing or unranked line.
    candidates = d.loc[(d["rank"] > 0) & d.p.notna() & (d.q >= floor) & d.family.isin(DRIVER)].copy()
    candidates["driver"] = candidates.family.map(DRIVER)
    ordered = candidates.sort_values(["card", "q", "rank"], ascending=[True, False, True])
    return ordered.drop_duplicates(["card", "driver"]).groupby("card").head(2)


def pairs(d, name, floor=None):
    chosen = d.loc[d["rank"].isin([1, 2])] if floor is None else select(d, floor)
    rows = []
    for key, g in chosen.groupby("card"):
        if len(g) != 2 or g["rank"].nunique() != 2:
            continue
        rows.append(
            {
                "card": key,
                "policy": name,
                "first": g.row_id.iloc[0],
                "second": g.row_id.iloc[1],
                "wins": g.y.sum(min_count=2),
            }
        )
    return pd.DataFrame(rows, columns=["card", "policy", "first", "second", "wins"])


def pair_report(test, out, label_suffix=""):
    original = pairs(test, "logged")
    results, details = [], []
    for chosen, label in [
        (original, "logged"),
        (pairs(test, "two_drivers", 0.5), "two_drivers"),
        (pairs(test, "floor_58", 0.58), "floor_58"),
    ]:
        details.append(chosen)
        settled = chosen.dropna(subset=["wins"])
        paired = settled.merge(original.dropna(subset=["wins"]), on="card", suffixes=("", "_old"))
        results.append(
            {
                "policy": label,
                "cards": test.card.nunique(),
                "selected": len(chosen),
                "settled": len(settled),
                "both": int(settled.wins.eq(2).sum()),
                "split": int(settled.wins.eq(1).sum()),
                "neither": int(settled.wins.eq(0).sum()),
                "matched": len(paired),
                "both_matched": int(paired.wins.eq(2).sum()),
                "logged_both_matched": int(paired.wins_old.eq(2).sum()),
            }
        )
    pd.concat(details).to_csv(out / f"pairs{label_suffix}.csv", index=False)
    return results


def read_cards():
    logs, inventories = history.combined_logs(), history.import_inventories()
    if effective_settlement.unmatched_revisions(ROOT):
        raise ValueError("Unmatched settlement revisions")
    paths = history.reporting_inputs(history.RANK_LOG, inventories=inventories, logs=logs)
    inputs = {p.relative_to(ROOT).as_posix(): digest(p) if p.exists() else "MISSING" for p in paths}
    raw, _ = history.build_rows(inventories=inventories, logs=logs)
    d = card_training.admit(raw)
    d["p"] = pd.to_numeric(d.p, errors="coerce")
    d["p"] = d.p.where((d.p > 0) & (d.p < 1))
    d["y"] = pd.to_numeric(d.y, errors="coerce").where(d.admission != "EXCLUDED")
    d["day"] = pd.to_datetime(d.date, errors="coerce")
    # Use the latest date of the entire card. Never split its sides.
    d["day"] = d.groupby("card").day.transform("max")
    d["n"] = d.card.map(history.card_num)
    return d, inputs


def eligible(d, start):
    return d.loc[(d.day + BUFFER <= pd.Timestamp(start)) & d.y.notna() & (d.p.notna() | d["rank"].gt(0))]


def run_cards(out, through):
    d, inputs = read_cards()
    if (d.day >= pd.Timestamp(through)).any():
        raise ValueError("A card is at or beyond the training cutoff")
    # Require chronology and ID order to agree across the test boundary.
    older = d.loc[(d.n < 639) & (d.day < pd.Timestamp(TEST_START))]
    test = d.loc[(d.n >= 639) & (d.day >= pd.Timestamp(TEST_START))].copy()
    val = {name: [] for name in CANDIDATES}
    for start in pd.date_range("2026-09-21", "2026-10-26", freq="7D"):
        training = eligible(older, start)
        block = older.loc[(older.day >= start) & (older.day < start + BUFFER) & older.p.notna() & older.y.notna()]
        if block.empty:
            continue
        for name, errors in val.items():
            predictions = card_predict(fit_cards(training, name), block)
            errors.extend(((block.y - predictions) ** 2).groupby(block.card).mean().tolist())
    means = {k: float(np.mean(v)) for k, v in val.items()}
    chosen = min(means, key=means.get)
    training = eligible(older, TEST_START)
    model = fit_cards(training, chosen)
    test["q"] = card_predict(model, test)
    test.loc[test.p.isna() & test["rank"].le(0), "q"] = np.nan
    valid = test.loc[test.y.notna() & test.p.notna()]
    delta = ((valid.q - valid.y) ** 2 - (valid.p - valid.y) ** 2).groupby(valid.card).mean()
    days = valid.groupby("card").day.max().reindex(delta.index).map(pd.Timestamp.toordinal)
    no_p = test.loc[test.y.notna() & test.p.isna() & test.q.notna()]
    fitted = eligible(d, through)
    final = fit_cards(fitted, chosen)
    final["through"] = str(through)
    (out / "cards.json").write_text(json.dumps(final, indent=2), encoding="utf-8")
    # P-IDs may contain several parallel forecasts of the same game. Never combine their picks.
    test["view"] = test.contract.str.extract(r"\[([^\]]+)\]$", expand=False).fillna("single")
    counts = test.loc[test["rank"] > 0].groupby("card").view.nunique()
    multi = counts[counts > 1].index
    single = test.copy()
    single.loc[single.card.isin(multi), "rank"] = 0
    views = test.copy()
    views["card"] = views.card + "/" + views["view"]
    test[["row_id", "card", "view", "date", "sport", "family", "rank", "p", "q", "y", "grade"]].to_csv(
        out / "card_test.csv", index=False
    )
    result = {
        "cards": d.card.nunique(),
        "rows": len(d),
        "decisive": d.y.count(),
        "test_cards": test.card.nunique(),
        "train": len(training),
        "final_fit": len(fitted),
        "with_p": int(fitted.p.notna().sum()),
        "validation_cards": len(val[chosen]),
        "validation_brier": means,
        "method": chosen,
        "stated": scores(valid.y, valid.p),
        "model": scores(valid.y, valid.q),
        "paired_card_brier": interval(delta.to_numpy(), days.to_numpy()),
        "rank_only": scores(no_p.y, no_p.q) if len(no_p) else None,
        "multiple_ranked_views": len(multi),
        "pairs": pair_report(single, out),
        "by_view": pair_report(views, out, "_by_view"),
    }
    (out / "card_scores.json").write_text(
        json.dumps(result, indent=2, default=int, allow_nan=False), encoding="utf-8"
    )
    return inputs
