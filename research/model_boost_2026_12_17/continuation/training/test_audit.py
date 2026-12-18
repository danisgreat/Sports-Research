"""Reference grades, substitutions and bootstrap examples. No production writes."""

import numpy as np
import pandas as pd
import pytest

from research.model_boost_2026_12_17.continuation.training import audit as mod


def example():
    book = []
    for game, day in enumerate(["2026-10-30", "2026-11-02", "2026-11-03"]):
        for i, grade in enumerate(["WIN", "LOSS", "PUSH", "VOID", "WIN"]):
            book.append(
                {
                    "game_key": str(game),
                    "card_id": "card" + str(game),
                    "date": day,
                    "sport": "Tennis",
                    "result": grade,
                    "contract": "Choice " + str(i),
                    "synthetic_side": "0",
                }
            )

    def pair(g, i, j):
        first, second = g * 5 + i, g * 5 + j
        a, b = book[first], book[second]
        grades = [a["result"], b["result"]]
        return {
            "game_key": str(g),
            "date": a["date"],
            "sport": a["sport"],
            "card": a["card_id"],
            "first": first,
            "second": second,
            "first_contract": a["contract"],
            "second_contract": b["contract"],
            "first_grade": grades[0],
            "second_grade": grades[1],
            "either": int("WIN" in grades),
            "both": int(grades == ["WIN", "WIN"]),
            "settled": "VOID" not in grades,
            "decided": not {"VOID", "PUSH"}.intersection(grades),
            "p_either": 0.8,
            "p_both": 0.4,
            "calibrated_either": 0.7,
            "calibrated_both": 0.3,
        }

    old = pd.DataFrame([pair(0, 0, 4), pair(1, 2, 0), pair(2, 3, 1)])
    new = pd.DataFrame([pair(1, 1, 2), pair(0, 4, 0), pair(2, 0, 1)])
    return old, new, pd.DataFrame(book)


def test_settlement_and_same_game_deltas():
    metrics, misses = mod.audit(*example(), draws=500)
    all_, late = metrics.iloc[0], metrics.iloc[1]
    assert (all_.matched, all_.decided, all_.void_omitted, all_.changed) == (2, 1, 1, 1)
    assert (
        all_.old_either_wins,
        all_.new_either_wins,
        all_.new_both_wins,
        all_.new_neither,
    ) == (2, 1, 1, 1)
    assert all_.either_delta == -0.5 and all_.either_loss == 1
    assert all_.new_calibrated_either_brier == pytest.approx((0.3**2 + 0.7**2) / 2)
    assert late.new_p_either_brier == pytest.approx(0.8**2)
    assert late.new_calibrated_both_brier == pytest.approx(0.3**2)
    assert np.isnan(late.either_low)
    assert misses.card.tolist() == ["card1"]


@pytest.mark.parametrize(
    ("column", "bad"),
    [
        ("first", -1),
        ("second", 6),
        ("game_key", "unrelated"),
        ("date", "2026-12-16"),
        ("sport", "Soccer"),
        ("first_grade", "WIN"),
        ("first_contract", "invented"),
        ("card", "wrong"),
        ("settled", False),
        ("decided", True),
        ("either", 1),
        ("both", 1),
        ("calibrated_both", 0.9),
        ("p_either", float("nan")),
    ],
)
def test_tampering(column, bad):
    old, new, book = example()
    new.loc[0, column] = bad
    with pytest.raises(ValueError):
        mod.audit(old, new, book, draws=10)


def test_synthetic_and_incomplete():
    old, new, book = example()
    for bad in (new.iloc[1:], pd.concat([new, new])):
        with pytest.raises(ValueError):
            mod.audit(old, bad, book, draws=10)
    book.loc[6, "synthetic_side"] = "1"
    with pytest.raises(ValueError, match="Synthetic"):
        mod.audit(old, new, book, draws=10)


def test_bootstrap_keeps_same_day_pairs_together():
    days = pd.Series(["d1", "d1", "d2", "d2"])
    changes = pd.DataFrame({"either": [1, -1, -1, 1]})
    assert mod.paired_intervals(days, changes, 200) == {
        "either_low": 0,
        "either_high": 0,
    }


def test_frozen_benchmark():
    baseline = mod.read(mod.OLD)
    audit, miss = mod.audit(baseline, baseline, mod.read(mod.BOOK), draws=12)
    x = audit.iloc[0]
    assert (
        x.candidates,
        x.matched,
        x.decided,
        x.new_either_wins,
        x.new_both_wins,
        len(miss),
    ) == (421, 420, 416, 351, 139, 69)
    assert audit.iloc[1].new_calibrated_either_brier == pytest.approx(
        0.1517250965637528
    )
    assert x.changed == 0


@pytest.mark.skipif(
    not mod.NEW.exists(), reason="New selection ledger not yet produced"
)
def test_new_readback():
    out, miss = mod.audit(
        mod.read(mod.OLD), mod.read(mod.NEW), mod.read(mod.BOOK), draws=40
    )
    assert out.iloc[0].new_neither == len(miss)
    assert out.iloc[0].matched == out.iloc[0].new_either_wins + len(miss)


def test_future_information():
    old, new, book = example()
    new["fit_date"] = "2026-10-01"
    new["trained_through"] = "2026-09-11"
    with pytest.raises(ValueError, match="embargo"):
        mod.audit(old, new, book, draws=10)
    new["trained_through"] = "2026-09-10"
    new["last_known"] = "2026-11-01"
    with pytest.raises(ValueError, match="Unavailable"):
        mod.audit(old, new, book, draws=10)
    new["last_known"] = "2026-10-29"
    new.loc[0, "fit_date"] = "2026-11-02"
    with pytest.raises(ValueError, match="freeze"):
        mod.audit(old, new, book, draws=10)


def test_cli_with_temporary_outputs(tmp_path, monkeypatch, capsys):
    old, new, book = example()
    for attr, frame in (("OLD", old), ("NEW", new), ("BOOK", book)):
        path = tmp_path / f"{attr}.csv"
        frame.to_csv(path, index=False)
        monkeypatch.setattr(mod, attr, path)
    monkeypatch.setattr(mod, "HERE", tmp_path)
    mod.main()
    assert "NOVEMBER_ONWARD" in capsys.readouterr().out
    assert mod.read(tmp_path / "misses.csv").card.tolist() == ["card1"]
    assert len(mod.read(tmp_path / "audit.csv")) == 4
