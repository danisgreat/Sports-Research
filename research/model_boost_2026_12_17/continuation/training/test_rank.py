"""Check chronology, game weighting, guard and parity of live and replay scoring."""

import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from ml.boost import predict_message
from ml.one_chat_ops import split_messages
from ml.tests.test_req_v6_owner_formats import OWNER
from research.model_boost_2026_12_17.continuation.training import rank as r


def example():
    rows = []
    for j, day in enumerate(
        [
            "2026-07-12",
            "2026-08-01",
            "2026-10-11",
            "2026-10-12",
            "2026-11-01",
            "2026-12-12",
        ]
    ):
        for k in range(2):
            rows.append(
                dict(
                    game_key=str(j),
                    date=day,
                    first=1,
                    second=k + 2,
                    p_either=0.77 + 0.02 * k,
                    p_both=0.31,
                    settled=True,
                    either=k,
                    both=0,
                    **r.attributes(
                        "Basketball",
                        "TEAM_REPLAY",
                        "MARGIN",
                        "TOTAL",
                        "HOME",
                        ["OVER", "UNDER"][k],
                        0.51,
                        0.57 + 0.02 * k,
                    ),
                )
            )
    return pd.DataFrame(rows)


def test_equal_weight_per_game_and_embargo():
    d = example()
    a = r.fit(d, r.FREEZE, pd.DataFrame())
    assert a["training_games"] == 3 and a["training_pairs"] == 6
    assert a["through"] == "2026-10-11"
    duplicate = pd.concat([d, d[d.game_key == "2"]])
    b = r.fit(duplicate, r.FREEZE, pd.DataFrame())
    for k in ("either", "conditional", "covariance"):
        np.testing.assert_allclose(a[k], b[k], atol=1e-12)
    d.loc[d.date > "2026-10-11", "either"] = 1
    assert a == r.fit(d, r.FREEZE, pd.DataFrame())
    with pytest.raises(ValueError, match="cutoff"):
        r.fit(d, "2026-12-16", pd.DataFrame())


def test_future_labels_prices_and_ranks_cannot_move_earlier_picks():
    d = example()
    a, f = r.train(d)
    d["price"] = np.arange(len(d)) + 10
    d["rank"] = list(reversed(d.price))
    d.loc[d.date >= "2026-11-01", ["either", "both"]] = 1
    b, g = r.train(d)
    for key in r.MONTHS:
        assert f[key] == g[key]
    assert f[str(r.CUT)] != g[str(r.CUT)]
    assert a["second"].equals(b["second"])
    assert np.allclose(a.calibrated_either, b.calibrated_either)
    assert (b.fit_date <= b.date).all() and (b.trained_through < b.fit_date).all()
    d.loc[0, "date"] = "2026-12-15"
    with pytest.raises(ValueError, match="window"):
        r.train(d)


def test_uncertain_override_and_order_symmetry():
    q = example().iloc[:2].copy()
    spec = r.fit(example(), r.FREEZE, pd.DataFrame())
    spec["policy"] = "guarded"
    a = r.score(q, spec)
    a["calibrated_either"] = a["model_either"] = [0.82001, 0.82]
    assert r.choose(a, spec).iloc[0]["second"] == 3
    a["calibrated_either"] = a["model_either"] = [0.999, 0.51]
    assert r.choose(a, spec).iloc[0]["second"] == 2
    for k in ["p", "side", "axis"]:
        q[k + "1"], q[k + "2"] = q[k + "2"], q[k + "1"]
    np.testing.assert_allclose(r.score(q, spec).learned, a.learned)


def test_committed_pairs_and_models():
    q = pd.read_csv(r.ROOT / "predictions.csv")
    d = pd.read_csv(r.ROOT / "lines.csv").set_index("row_id")
    a, b = (d.loc[q[k]].reset_index(drop=True) for k in ("first", "second"))
    assert a.axis.ne(b.axis).all() and a.lane.eq(b.lane).all()
    assert (a.synthetic.eq(0) & b.synthetic.eq(0)).all()
    assert (a.last_known <= q.date).all() and (b.last_known <= q.date).all()
    np.testing.assert_allclose(a.p + b.p, q.p_either + q.p_both)
    fits = json.loads((r.ROOT / "ranker.json").read_text(encoding="utf8"))
    final = fits[str(r.CUT)]
    assert (
        final["through"] == "2026-11-24"
        and final["training_games"] > fits[r.FREEZE]["training_games"]
    )
    assert q.fit_date.max() == r.FREEZE
    for _, x in q.groupby("fit_date"):
        spec = fits[x.fit_date.iloc[0]]
        v = r.score(x, spec)
        np.testing.assert_allclose(v.calibrated_either, x.calibrated_either)
        np.testing.assert_allclose(v.calibrated_both, x.calibrated_both)
        assert (x.calibrated_both <= x.calibrated_either).all()
    w = pd.read_csv(r.ROOT / "ensemble_weights.csv")
    assert (w.cut <= str(r.CUT)).all()
    assert (w.latest_prior_known.fillna("") <= w.cut).all()
    assert w[w.cut == str(r.CUT)].lane.nunique() == 13
    assert (w[["two_year", "six_month", "eight_year", "uniform"]] >= 0).all().all()
    np.testing.assert_allclose(
        w[["two_year", "six_month", "eight_year", "uniform"]].sum(axis=1), 1.0
    )


@pytest.mark.skipif(
    not (r.PRIVATE / "afl.parquet").exists(), reason="Private histories unavailable"
)
def test_all_ten_live_including_price_invariance():
    results = predict_message(OWNER, trained=True)
    assert len(results) == 10
    for game in results:
        assert not game["error"], game["error"]
        pair = game["joint_pair"]
        assert pair and 0 <= pair["calibrated_both"] <= pair["calibrated_either"] <= 1
        assert date.fromisoformat(pair["fit_date"]) <= r.CUT
    first = next(iter(split_messages(OWNER)))
    alt = predict_message(
        first + "\nPrice: Raptors @ 2.15\nClose: Over 230 @ 1.4\n", trained=True
    )[0]
    assert results[0]["joint_pair"] == alt["joint_pair"]
    assert results[0]["rows"] == alt["rows"]
