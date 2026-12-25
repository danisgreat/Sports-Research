import json
import unittest

import numpy as np

from ml.boost import pairs


def grid(mean_h=1.6, mean_a=1.1, n=12):
    from math import exp, factorial

    ph = np.array([exp(-mean_h) * mean_h**k / factorial(k) for k in range(n)])
    pa = np.array([exp(-mean_a) * mean_a**k / factorial(k) for k in range(n)])
    w = np.outer(ph, pa)
    h, a = np.meshgrid(range(n), range(n), indexing="ij")
    return {"home": h.ravel(), "away": a.ravel(), "w": (w / w.sum()).ravel(), "extra": {}}


GAME = {"sport": "Soccer", "home": "A", "away": "B"}


def row(label, family, side, line, **k):
    return {"label": label, "family": family, "side": side, "line": line, "period": "FULL", **k}


def priced(j, rows, game=GAME):
    for r in rows:
        win, _ = pairs.win_push(r, game, pairs.measure(r, game, j)[1])
        r["p"] = float(j["w"] @ win)
    return rows


class PairTests(unittest.TestCase):
    def test_shrink_never_flips_or_sharpens(self):
        p = np.linspace(0.001, 0.999, 999)
        q = pairs.shrink(p)
        self.assertTrue((np.sign(q - 0.5) == np.sign(p - 0.5))[np.abs(p - 0.5) > 1e-9].all())
        self.assertTrue((np.abs(q - 0.5) <= np.abs(p - 0.5) + 1e-12).all())
        self.assertTrue((np.diff(q) > 0).all())

    def test_link_round_trip(self):
        for p1, p2, both in ((0.6, 0.5, 0.35), (0.6, 0.5, 0.15), (0.9, 0.8, 0.72), (0.55, 0.52, 0.286)):
            r = pairs.odds_ratio(p1, p2, both)
            self.assertAlmostEqual(pairs.both_from(p1, p2, r), both, places=6)

    def test_combined_chances_are_possible(self):
        rng = np.random.default_rng(1)
        for _ in range(2000):
            p1, p2 = rng.uniform(0.02, 0.98, 2)
            both = rng.uniform(max(0, p1 + p2 - 1), min(p1, p2))
            c = pairs.combine(p1, p2, both)
            self.assertLessEqual(c["both"], min(c["first"], c["second"]) + 1e-9)
            self.assertGreaterEqual(c["either"], max(c["first"], c["second"]) - 1e-9)
            self.assertLessEqual(c["either"], 1 + 1e-9)

    def test_exact_sum_matches_simulation(self):
        j = grid()
        rows = priced(j, [row("1", "HANDICAP", "HOME", -0.5), row("2", "TOTAL", "UNDER", 2.5)])
        best = pairs.best_pair(GAME, rows, j)[0]
        i = np.random.default_rng(3).choice(len(j["w"]), 400_000, p=j["w"])
        h, a = j["home"][i], j["away"][i]
        x, y = h - a > 0.5, h + a < 2.5
        self.assertAlmostEqual(best["p_either"], (x | y).mean(), delta=0.004)
        self.assertAlmostEqual(best["p_both"], (x & y).mean(), delta=0.004)

    def test_only_supplied_different_measures(self):
        j = grid()
        rows = priced(
            j,
            [
                row("1", "HANDICAP", "HOME", 0.5),
                row("2", "WINNER", "HOME", None),
                row("3", "TOTAL", "OVER", 1.5, supplied=False),
            ],
        )
        self.assertEqual(pairs.best_pair(GAME, rows, j), [])

    def test_price_text_is_ignored(self):
        j = grid()
        plain = priced(j, [row("1", "HANDICAP", "HOME", -0.5), row("2", "TOTAL", "OVER", 2.5)])
        noisy = [{**r, "odds": 1.01, "price": 9.0, "opening": 3, "closing": 2, "market_p": 0.99} for r in plain]
        self.assertEqual(pairs.best_pair(GAME, plain, j), pairs.best_pair(GAME, noisy, j))

    def test_push_is_not_a_win(self):
        j = {"home": [1, 2], "away": [1, 0], "w": [0.5, 0.5], "extra": {}}
        win, push = pairs.win_push(row("1", "TOTAL", "OVER", 2.0), GAME, np.array([2.0, 2.0]))
        self.assertFalse(win.any())
        self.assertTrue(push.all())
        win, push = pairs.win_push(row("1", "WINNER", "HOME", None), GAME, np.array(j["home"]) - np.array(j["away"]))
        self.assertEqual((win.tolist(), push.tolist()), ([False, True], [False, False]))

    def test_bad_weights_refused(self):
        j = grid()
        j["w"] = j["w"] * 2
        with self.assertRaises(ValueError):
            pairs.best_pair(GAME, [], j)

    def test_a_winner_pick_keeps_the_model_number(self):
        c = pairs.combine(0.9, 0.7, 0.63, None, ("WINNER", "TOTAL"))
        self.assertAlmostEqual(c["first"], 0.9)
        self.assertAlmostEqual(c["second"], float(pairs.shrink(0.7)))
        self.assertAlmostEqual(c["either"], c["first"] + c["second"] - c["both"])

    def test_record_file(self):
        r = pairs.RECORD
        self.assertTrue(0 <= r["slope_range"][0] <= r["slope"] <= r["slope_range"][1] <= 1)
        self.assertLess(r["through"], r["use_from"])
        self.assertNotIn("price", json.dumps(r).replace("game only", ""))


if __name__ == "__main__":
    unittest.main()


def _cricket(period, family="PERIOD"):
    game = {"sport": "Cricket", "home": "Sydney Sixers", "away": "Perth Scorchers"}
    joint = {"home": [150.0, 170.0], "away": [140.0, 180.0], "w": [0.5, 0.5], "extra": {"home_over6": [40.0, 50.0], "away_over6": [45.0, 42.0], "first_innings": [140.0, 170.0]}}
    return pairs.measure({"family": family, "period": period}, game, joint)


def test_cricket_uses_the_named_side_not_the_side_batting_first():
    assert _cricket("FIRST_INNINGS_SIXERS", "TEAM_TOTAL")[0] == "home_innings"
    name, runs = _cricket("FIRST_INNINGS_PERTH_SCORCHERS", "TEAM_TOTAL")
    assert name == "away_innings" and list(runs) == [140.0, 180.0]
    assert list(_cricket("FIRST_INNINGS_SCORCHERS_OVER_6")[1]) == [45.0, 42.0]
    assert _cricket("FIRST_INNINGS_HURRICANES_OVER_6") is None and _cricket("FIRST_INNINGS_SIXERS_OVER_15") is None


def test_no_pair_when_simulation_and_forecast_disagree():
    game = {"sport": "Baseball", "home": "A", "away": "B"}
    rows = [{"label": "L1", "family": "WINNER", "side": "HOME", "p": 0.9}, {"label": "L2", "family": "TOTAL", "side": "OVER", "line": 6.5, "p": 0.5}]
    joint = {"home": [5.0, 1.0], "away": [2.0, 4.0], "w": [0.5, 0.5], "extra": {}}
    assert pairs.best_pair(game, rows, joint) == []
    rows[0]["p"] = 0.5
    assert len(pairs.best_pair(game, rows, joint)) == 1
