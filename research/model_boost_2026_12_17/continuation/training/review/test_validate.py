"""No model fitting. Verify published rows and challenge metric logic with made-up games."""

import numpy as np
import pandas as pd
import pytest

from research.model_boost_2026_12_17.continuation.training.review import validate as v

base = v.base


def example():
    book = []
    ledger = []
    old = []
    new = []
    for game in range(3):
        d = f"2026-11-0{game + 2}"
        row = {"game_key": str(game), "sport": "Baseball", "date": d}
        card = f"C{game}"
        for i, grade in enumerate(["WIN", "LOSS", "LOSS", "PUSH", "VOID"]):
            side = {
                "family": "TOTAL" if i < 2 else "HANDICAP",
                "side": ["OVER", "UNDER", "AWAY", "HOME", "AWAY"][i],
                "date_basis": "LOG_SCHEDULED_START",
                "line": "7.5",
            }
            book.append(
                {**row, **side, "contract": str(i), "card_id": card, "synthetic_side": "0", "result": grade}
            )
            ledger.append(
                {
                    **row,
                    **side,
                    "card": card,
                    "row_id": str(len(ledger)),
                    "synthetic": "0",
                    "p": "0.5",
                    "push": "0.0",
                    "group": "Baseball/MLB",
                    "lane": "baseball",
                    "axis": "TOTAL" if i < 2 else "MARGIN",
                    "as_of": d,
                    "last_known": d,
                    "status": "TEAM_REPLAY",
                }
            )
        for target, (a, b) in [(old, [(1, 2), (0, 3), (0, 2)][game]), (new, [(0, 2), (1, 3), (1, 4)][game])]:
            i, j = game * 5 + a, game * 5 + b
            g = [book[i]["result"], book[j]["result"]]
            target.append(
                {
                    **row,
                    "card": card,
                    "first": str(i),
                    "second": str(j),
                    "first_grade": g[0],
                    "second_grade": g[1],
                    "first_contract": str(a),
                    "second_contract": str(b),
                    "either": "WIN" in g,
                    "both": False,
                    "settled": "VOID" not in g,
                    "decided": not set(g) & {"PUSH", "VOID"},
                    "axis1": "TOTAL",
                    "axis2": "MARGIN",
                    "p1": "0.5",
                    "p2": "0.5",
                    "side1": ledger[i]["side"],
                    "side2": ledger[j]["side"],
                    "basis": "TEAM_REPLAY",
                    "fit_date": "2026-11-01",
                    "trained_through": "2026-10-11",
                    "last_known": d,
                    "p_both": 0.25,
                    "p_either": 0.75,
                    "calibrated_both": 0.2,
                    "calibrated_either": 0.8,
                }
            )
    return [pd.DataFrame(x) for x in [old, new, ledger, ledger, book]]


def test_matched_metrics_and_all_transitions():
    tables = v.evaluate(*example(), draws=200)
    s = tables["validation"].iloc[0]
    assert (s.matched, s.either_gain, s.either_loss, s.void_omitted, s.changed) == (2, 1, 1, 1, 2)
    assert s.either_low <= 0 <= s.either_high
    assert s.new_calibrated_either_log_loss == pytest.approx(-np.log(0.4))
    assert s.new_calibrated_either_brier == pytest.approx(0.34)
    assert tables["validation_changes"].either_transition.tolist() == ["RECOVERED", "REGRESSED", "VOID"]
    bins = tables["validation_bins"]
    hit = bins[
        (bins.scope == "ALL") & (bins.strategy == "new") & (bins.forecast == "calibrated_either")
    ].iloc[0]
    assert hit.lower == 0.8 and hit.games == 2 and hit.bias == pytest.approx(0.3)
    assert np.isfinite(v.losses(pd.Series([1.0, 0.0]), pd.Series([0, 1]))).all()


@pytest.mark.parametrize(
    ("table", "col", "bad"),
    [
        (1, "fit_date", "2026-10-01"),
        (1, "trained_through", "2026-10-12"),
        (1, "last_known", "2026-11-03"),
        (1, "axis1", "MARGIN"),
        (1, "p1", "0.4"),
        (1, "first_grade", "LOSS"),
        (1, "calibrated_both", 0.9),
        (3, "lane", "tennis"),
        (3, "as_of", "2026-11-03"),
        (3, "axis", "MARGIN"),
        (3, "synthetic", "1"),
    ],
)
def test_integrity(table, col, bad):
    data = example()
    data[table].loc[0, col] = bad
    with pytest.raises(ValueError):
        v.evaluate(*data, draws=50)


def test_distinct_game_universe_rejected():
    old, new, a, b, book = example()
    with pytest.raises(ValueError, match="fixture set"):
        v.evaluate(old, new.iloc[:-1], a, b, book, draws=50)


def test_published_and_optional_final():
    old = base.read(base.NEW)
    prev = base.read(base.HERE / "lines.csv")
    ready = all((v.HERE / p).exists() for p in ("predictions.csv", "lines.csv"))
    new = base.read(v.HERE / "predictions.csv") if ready else old
    current = base.read(v.HERE / "lines.csv") if ready else prev
    result = v.evaluate(old, new, prev, current, base.read(base.BOOK), draws=100)
    s = result["validation"].iloc[0]
    assert s.candidates == 421
    assert s.new_either_wins - s.old_either_wins == s.either_gain - s.either_loss
    assert len(result["validation_changes"]) == s.changed_candidates
    if not ready:
        assert (s.matched, s.old_either_wins, s.changed) == (420, 352, 0)
