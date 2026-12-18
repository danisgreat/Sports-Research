"""Independent retrospective replay audit. Run as python -m
research.model_boost_2026_12_17.continuation.training.review.validate.

Each published or review selection is checked against the original exam and its
own pregame line ledger. Settled pairs include pushes as nonwins. A void on
either strategy removes that game from matched performance but never from the
change ledger. Deltas are review minus published. Percentile intervals resample
whole paired days. Log loss uses natural logs and clips only for scoring at
1e-15. Fixed confidence bins are left closed, with 1 included in the last bin.
This scores issued probabilities without fitting to outcomes. Timing checks use
declared availability dates, not proof of actual forecast issuance or receipt.
"""

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .. import audit as base
from ..audit import require

HERE = Path(__file__).resolve().parent
FREEZE = date.fromisoformat(base.LATE)
EPS = 1e-15
LANES = {
    "Basketball": {"basketball", "wnba_half"},
    "Soccer": {"soccer", "soccer_ft", "corners"},
    "Rugby Union": {"rugby_union", "sevens"},
    "Australian Rules": {"afl"},
    "Baseball": {"baseball"},
    "American Football": {"american_football"},
    "Ice Hockey": {"ice_hockey"},
    "Cricket": {"cricket"},
    "Tennis": {"tennis"},
    "Rugby League": {"rugby_league"},
}
AXES = {
    "WINNER": {"MARGIN", "MATCH"},
    "TOTAL": {"TOTAL"},
    "HANDICAP": {"MARGIN"},
    "PERIOD": {"HALF", "BALL_25", "FIVE", "SIX"},
    "TEAM_TOTAL": {"HOME_TOTAL", "AWAY_TOTAL", "INNINGS"},
    "CORNERS": {"CORNERS"},
}


def verify(pairs, lines, book):
    require(
        {"fit_date", "trained_through", "last_known", "axis1", "axis2", "side1", "side2", "p1", "p2", "basis"}
        <= set(pairs),
        "Missing pregame fields",
    )
    rows = base.verify(pairs, book)
    ledger = lines.set_index("row_id")
    require(
        ledger.index.is_unique and set(ledger.index) == set(map(str, range(len(book)))),
        "Incomplete or duplicate exam rows",
    )
    ledger = ledger.loc[list(map(str, range(len(book))))].reset_index(drop=True)
    for col in ("card", "sport", "game_key", "date", "side", "family", "line", "synthetic", "date_basis"):
        target = {"card": "card_id", "synthetic": "synthetic_side"}.get(col, col)
        require(ledger[col].tolist() == book[target].tolist(), f"Exam mismatch {col}")
    lanes = []
    for r in rows.itertuples():
        key = r.Index
        dt = date.fromisoformat(r.date)
        require(r.fit_date == min(dt.replace(day=1), FREEZE).isoformat(), f"Wrong monthly freeze {key}")
        choices = [ledger.iloc[int(k)] for k in (r.first, r.second)]
        a, b = choices
        require(
            a.lane == b.lane and a.lane in LANES.get(r.sport, set()) and a.group and a.group == b.group,
            f"Pool or lane mismatch {key}",
        )
        require(a.axis != b.axis, f"Repeated axis {key}")
        require(
            a.date_basis
            and "EARLIEST" not in a.date_basis
            and not a.date_basis.startswith("MATCHED_")
            and a.date_basis not in {"REPORTING_DATE_UPPER_BOUND", "REGISTER_SETTLEMENT_ORDER"}
            and a.date_basis == b.date_basis,
            f"Uncertain date {key}",
        )
        if a.lane == "cricket":
            require(
                book.iloc[int(r.first)].subject == book.iloc[int(r.second)].subject, f"Mixed innings {key}"
            )
        for i, x in enumerate(choices, 1):
            require(
                x.axis == getattr(r, f"axis{i}")
                and x.axis in AXES.get(x.family, set())
                and x.side == getattr(r, f"side{i}"),
                f"Axis or side mismatch {key}",
            )
            require(
                x.as_of == r.date
                and x.last_known == r.last_known
                and x.status == r.basis
                and x.status
                in {"COMPETITION_PRIOR", "SPORT_PRIOR", "FORMAT_PRIOR", "TEAM_REPLAY", "TEAM_REFIT"},
                f"Availability or basis mismatch {key}",
            )
            p = float(x.p)
            require(
                0 <= p <= 1 + 1e-12
                and abs(p - float(getattr(r, f"p{i}"))) < 1e-10
                and 0 <= float(x.push) <= 1 - p + 1e-10,
                f"Marginal mismatch {key}",
            )
        require(
            abs(float(r.p1) + float(r.p2) - r.p_both - r.p_either) < 1e-10
            and r.p_both <= min(float(r.p1), float(r.p2)) + 1e-10,
            f"Incoherent joint probability {key}",
        )
        lanes.append(a.lane)
    rows["lane"] = lanes
    return rows


def losses(prob, y):
    p = prob.clip(EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log1p(-p))


def reliability(scope, s, bins):
    for strategy in ("old", "new"):
        for name in base.PROBS:
            event = name.split("_")[-1]
            p = s[strategy + "_" + name]
            y = s[strategy + "_" + event]
            info = {"scope": scope, "strategy": strategy, "forecast": name}
            gap = 0.0
            for k, group in pd.DataFrame({"p": p, "y": y}).groupby((p * 10).astype(int).clip(upper=9)):
                diff = group.p.mean() - group.y.mean()
                gap += abs(diff) * len(group)
                bins.append(
                    {
                        **info,
                        "lower": k / 10,
                        "upper": (k + 1) / 10,
                        "games": len(group),
                        "wins": int(group.y.sum()),
                        "mean_p": group.p.mean(),
                        "observed": group.y.mean(),
                        "bias": diff,
                    }
                )
            yield {
                **info,
                "games": len(s),
                "days": s.date.nunique(),
                "wins": int(y.sum()),
                "mean_p": p.mean(),
                "observed": y.mean(),
                "bias": p.mean() - y.mean(),
                "ece_10": gap / len(s),
                "log_loss": losses(p, y).mean(),
                "brier": ((p - y) ** 2).mean(),
            }


def evaluate(old, new, old_lines, new_lines, book, draws=base.DRAWS):
    left = verify(old, old_lines, book)
    right = verify(new, new_lines, book)
    invariant = ["lane", "group", "axis", "as_of"]
    require(
        old_lines.set_index("row_id")[invariant]
        .sort_index()
        .equals(new_lines.set_index("row_id")[invariant].sort_index()),
        "Changed lane, group, axis or cutoff",
    )
    ids = ["card", "sport", "date"]
    require(
        left.index.equals(right.index) and left[ids].equals(right[ids]), "Changed fixture set or identities"
    )
    fields = [
        "pair",
        "first",
        "second",
        "first_grade",
        "second_grade",
        "first_contract",
        "second_contract",
        "axis1",
        "axis2",
        "lane",
        "basis",
        "fit_date",
        "trained_through",
        "last_known",
        *base.PROBS,
        *base.FLAGS,
        "neither",
    ]
    joined = left[ids].join(left[fields].add_prefix("old_")).join(right[fields].add_prefix("new_"))
    joined["changed"] = joined.old_pair.ne(joined.new_pair)
    matched = joined.old_settled.eq(1) & joined.new_settled.eq(1)
    for event in ("either", "both"):
        diff = joined["new_" + event] - joined["old_" + event]
        joined[event + "_transition"] = diff.map({1: "RECOVERED", -1: "REGRESSED", 0: "UNCHANGED"}).where(
            matched, "VOID"
        )
    reports = []
    bins = []
    scores = []
    scopes = [
        ("ALL", joined),
        ("NOVEMBER_ONWARD", joined[joined.date >= base.LATE]),
        *joined.groupby("sport"),
    ]
    for scope, q in scopes:
        rec = base.summary(scope, q, draws)
        s = q.loc[matched.loc[q.index]]
        rec["changed_candidates"] = int(q.changed.sum())
        if len(s):
            scores.extend(reliability(scope, s, bins))
            delta = {}
            for name in base.PROBS:
                event = name.split("_")[-1]
                for strategy in ("old", "new"):
                    x = losses(s[strategy + "_" + name], s[strategy + "_" + event])
                    rec[strategy + "_" + name + "_log_loss"] = x.mean()
                    if strategy == "old":
                        earlier = x
                    else:
                        delta[name + "_log_loss"] = x - earlier
            rec.update({k + "_delta": v.mean() for k, v in delta.items()})
            rec.update(base.paired_intervals(s.date, pd.DataFrame(delta), draws))
        reports.append(rec)
    for month, s in joined[matched].groupby(joined.loc[matched, "date"].str[:7]):
        scores.extend(reliability(month, s, bins))
    changes = joined[joined.changed].drop(columns=["old_pair", "new_pair"]).reset_index()
    return {
        "validation": pd.DataFrame(reports),
        "validation_changes": changes,
        "validation_reliability": pd.DataFrame(scores),
        "validation_bins": pd.DataFrame(bins),
    }


def main():
    published = base.read(base.NEW)
    outputs = evaluate(
        published,
        base.read(HERE / "predictions.csv"),
        base.read(base.HERE / "lines.csv"),
        base.read(HERE / "lines.csv"),
        base.read(base.BOOK),
    )
    settled = published.settled.str.lower().isin(["1", "true"])
    require(
        (len(published), int(settled.sum()), int(published.loc[settled, "either"].astype(int).sum()))
        == (421, 420, 352),
        "Published benchmark drift",
    )
    for name, frame in outputs.items():
        frame.to_csv(HERE / (name + ".csv"), index=False, lineterminator="\n")
    print(
        outputs["validation"][
            [
                "scope",
                "matched",
                "changed",
                "old_either_wins",
                "new_either_wins",
                "either_gain",
                "either_loss",
                "either_low",
                "either_high",
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
