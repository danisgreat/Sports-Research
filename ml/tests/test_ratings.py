"""Opponent-adjusted ratings (ratings.py), players on one scale (t20_scale.py) and pasted request lines (lines.py)."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from ml.sport_models import engine, lines, ratings, shadow, t20_inputs, t20_scale

CUT = date(2026, 1, 1)


def season(n=900, seed=3, comps=("Test/One",), sides=8):
    """Sides 0..k with known attack and defence. Lower numbers are stronger."""
    rng = np.random.default_rng(seed)
    start = CUT.toordinal() - n // 3 - 5
    rows = []
    for i in range(n):
        comp = comps[i % len(comps)]
        a, b = rng.choice(sides, 2, replace=False)
        edge = lambda k: 6.0 - 12.0 * k / (sides - 1)
        pf = 100 + edge(a) - edge(b) + 1.5 + rng.normal(0, 4)
        pa = 100 + edge(b) - edge(a) - 1.5 + rng.normal(0, 4)
        rows.append(dict(competition=comp, group=comp, a=f"T{a}", b=f"T{b}", day=start + i // 3, neutral=False,
                         pf=pf, pa=pa, game_id=str(i)))
    d = pd.DataFrame(rows)
    d["known"] = d.day + 1
    return d


def test_ratings_recover_strength_and_home_edge():
    d = season()
    a, b = ratings.keys("ice_hockey", d)
    x, state = ratings.solve(d, a, b, 365, 2.0, CUT)
    diff, total = ratings.solved(state, "T0", "T7", "Test/One", False)
    assert diff == pytest.approx(2 * 12 + 3, abs=3) and total == pytest.approx(200, abs=3)
    neutral = ratings.solved(state, "T0", "T7", "Test/One", True)[0]
    assert diff - neutral == pytest.approx(3, abs=1)
    assert ratings.solved(state, "new", "other", "Test/One", True)[0] == 0
    late = slice(-200, None)
    assert np.corrcoef(x[late, 0], (d.pf - d.pa)[late])[0, 1] > 0.85


def test_no_game_sees_its_own_or_a_later_result():
    d = season()
    changed = d.copy()
    cut = 600
    changed.loc[changed.index >= cut, ["pf", "pa"]] = [500.0, 0.0]
    for frame in (d, changed):
        frame["u"] = frame.pf - frame.pa
    one, _ = ratings.extras("ice_hockey", d, CUT)
    two, _ = ratings.extras("ice_hockey", changed, CUT)
    same = (d.day <= d.day[cut]).to_numpy()
    assert same.sum() >= cut
    assert np.array_equal(one[same], two[same], equal_nan=True)
    assert not np.array_equal(one[~same], two[~same], equal_nan=True)


def test_one_side_keeps_its_rating_across_competitions():
    d = season(comps=("Test/League", "Test/Cup"))
    # T0 has played no cup game, but its league results rate it there.
    d = d[~(d.competition.eq("Test/Cup") & (d.a.eq("T0") | d.b.eq("T0")))].reset_index(drop=True)
    _, state = ratings.solve(d, *ratings.keys("soccer", d), 365, 2.0, CUT)
    assert ratings.solved(state, "T0", "T7", "Test/Cup", True)[0] > 18


def test_two_spellings_of_one_player_are_joined():
    rows = [("Marvin Moeller", "Jan Novak", 1), ("Marvin Möller", "Jan Novák", 2), ("Ole Moller", "Marvin Möller", 3)]
    d = pd.DataFrame(rows, columns=["a", "b", "day"]).assign(competition="Tennis/ATP Tour")
    out = ratings.respell("tennis", d)
    assert list(out.a) == ["Marvin Möller", "Marvin Möller", "Ole Moller"] and set(out.b[:2]) == {"Jan Novák"}
    women = d.assign(competition=["Tennis/ATP Tour", "Tennis/WTA Tour", "Tennis/WTA Tour"])
    assert list(ratings.respell("tennis", women).a) == list(women.a)  # never joined across tours


def test_men_and_women_sharing_a_code_stay_apart():
    assert ratings.pool("basketball", "Basketball/NBA") != ratings.pool("basketball", "Basketball/WNBA")
    assert ratings.pool("rugby_league", "Rugby League/NRL") != ratings.pool("rugby_league", "Rugby League/NRLW")
    assert ratings.pool("tennis", "Tennis/WTA 125") == ratings.pool("tennis", "Tennis/WTA Tour") == "W|"
    assert ratings.pool("afl", "Australian Football/AFL") != ratings.pool("afl", "Australian Football/VFL")
    assert ratings.pool("soccer", "Soccer/Premier League") == ratings.pool("soccer", "Soccer/UEFA Champions League")


@pytest.mark.parametrize("sport", ["ice_hockey", "afl"])
def test_the_live_row_matches_the_fitted_columns(sport):
    """A game on a checkpoint day gets the same numbers from the training pass and from the saved state."""
    d = season()
    day = int(d.day.min()) + 60 + 7 * ((int(d.day.max()) + 1 - int(d.day.min()) - 60) // 7 + 1)
    last = dict(d.iloc[0], a="T1", b="T5", day=day, known=day + 1, pf=0.0, pa=0.0, game_id="x")
    x, _ = ratings.extras(sport, pd.concat([d, pd.DataFrame([last])], ignore_index=True), date.fromordinal(day + 1))
    _, state = ratings.extras(sport, d, date.fromordinal(day))
    live = ratings.row(state, sport, "Test/One", "T1", "T5", False)
    assert len(live) == ratings.width(sport)
    assert live == pytest.approx(x[-1].tolist(), abs=2e-3)


def test_tennis_order_is_arbitrary():
    rng = np.random.default_rng(1)
    base, added = rng.normal(size=(400, 8)), rng.normal(size=(400, 4))
    x = np.column_stack([base, added])
    y = np.column_stack([base[:, 4] + added[:, 0], base[:, 1] + added[:, 1]])
    model = ratings.fit("tennis", x, y, np.full(400, 10), 10, 4)
    back = np.column_stack([engine.reverse(base), added * [-1, 1, -1, 1]])
    assert engine.predict(model, back) == pytest.approx(engine.predict(model, x) * [-1, 1])


INTL = "Cricket/Men's T20I"


def test_runs_against_a_weak_side_count_for_less():
    """Two batters score alike, one against a side everyone scores freely against."""
    state = t20_scale.blank()
    for _ in range(30):
        for names, opponent, rate in (("strong", "Strong", 1.0), ("weak", "Weak", 2.0)):
            t20_scale.update(state, INTL, {"batting": [(f"{names}{k}", 20.0 * rate, 20.0, 1.0) for k in range(5)]
                             + [("both", 20.0 * rate, 20.0, 1.0)] + ([("soft", 30.0, 20.0, 1.0)] if rate == 2 else [])
                             + ([("hard", 30.0, 20.0, 1.0)] if rate == 1 else []),
                             "versus": {p: opponent for p in [f"{names}{k}" for k in range(5)] + ["both", "soft", "hard"]}})
    before = [t20_scale.rating(state["cells"]["bat"][p], state["scale"][:2])[0] for p in ("hard", "soft")]
    t20_scale.solve(state, 1)
    hard, soft = (t20_scale.rating(state["cells"]["bat"][p], state["scale"][:2])[0] for p in ("hard", "soft"))
    assert state["scale"][0][INTL + "/Weak"] > 1.2 * state["scale"][0][INTL + "/Strong"]
    assert hard / soft > 1.2 * before[0] / before[1]


def test_the_common_scale_state_follows_its_own_rule():
    match = {"sheets": {"A": [f"a{k}" for k in range(11)], "B": [f"b{k}" for k in range(11)]},
             "batting": [("a0", 40.0, 30.0, 1.0)], "bowling": [("b0", 30.0, 24.0, 1.0)]}
    state, plain = t20_scale.blank(), t20_inputs.blank()
    t20_inputs.update(state, INTL, match)
    t20_inputs.update(plain, INTL, match)
    assert state["cells"]["bat"]["a0"] == {INTL + "/B": pytest.approx([40, 39, 1, 1.5])}
    assert {k: state[k] for k in plain} == plain
    assert len(t20_inputs.row(state, INTL, "A", "B")) == len(t20_inputs.NAMES)
    assert t20_scale.setting("Cricket/BBL", "Perth Scorchers") == "Cricket/BBL"


def request(header, *rows):
    return "\n".join([header, "Estimated Game Time Start: 20 December 2026, 1:10 PM AEDT (can be delayed)", "", *rows])


NBA = request("Upcoming Basketball Game: NO Pelicans @ SAC Kings, NBA Regular Season,",
              "Pelicans -5.5", "Kings +5.5", "Combined Total: Over/Under 230.5 Points")
EPL = request("Upcoming Soccer/Football Game: Man United vs Coventry, English Premier League,",
              "Combined First Half Goals: Over/Under 0.5 Goals;", "Combined Total Goals: Over/Under 2.5 Goals;",
              "Combined Total Corners: Over/Under 10.5 Corners;")
NOW = shadow.trial.stamp("2026-12-19T00:00:00+00:00")


@pytest.fixture
def published(monkeypatch, tmp_path):
    monkeypatch.setattr(ratings, "STORE", tmp_path)
    monkeypatch.setattr(t20_scale, "STORE", tmp_path)


def test_pasted_blocks_are_priced_as_written(published):
    nba, epl = lines.run(NBA + "\n\n-----\n\n" + EPL, NOW)
    assert nba["group"] == "Basketball/NBA" and len(nba["estimate"]["sides"]) == 4
    assert sum(map(sum, nba["estimate"]["distributions"][0]["mass"])) == pytest.approx(1)
    assert epl["sides"][0].startswith("Manchester United")
    assert [r["name"] for r in epl["estimate"]["unavailable"]]  # corners
    text = lines.render(nba)
    assert "decision PASS" in text and text.count("| ") > 8


def test_an_unknown_name_is_reported_not_guessed(published):
    bad = NBA.replace("NO Pelicans", "Seattle Sonics").replace("Pelicans -5.5", "Sonics -5.5")
    (out,) = lines.run(bad, NOW)
    assert "no fitted side for 'Seattle Sonics'" in out["error"]
    tennis = request("Upcoming Tennis Match: A One vs B Two, Challenger Monastir - Semi Finals,",
                     "One Handicap Games Spread: -3.5", "Two Handicap Games Spread: +3.5",
                     "Combined Total: Over/Under 22.5 Games")
    assert "--surface" in lines.run(tennis, NOW)[0]["error"]


def test_published_fits_are_complete(published):
    from ml import model_snapshot

    assert set(model_snapshot.inventory(ratings.PORTABLE)) == set(ratings.SPORTS) - {"afl"}
    assert model_snapshot.verify(ratings.PORTABLE)["verified"]
    with pytest.raises(ValueError, match="private"):
        ratings.load("afl")
    blob = ratings.load("rugby_league")
    assert len(blob["ratings"]["sets"]) == len(ratings.SETS) and "inputs" not in blob


def test_the_newest_fit_is_compared_with_the_one_before(published):
    for sport, group in (("basketball", "Basketball/NBA"), ("cricket", "Cricket/BBL"), ("tennis", "Tennis/ATP Tour|3|Hard")):
        new, sha = shadow.newest(sport, group)
        old, earlier = shadow.previous(sport, group)
        assert sha != earlier and group in new["archive"] and group in old["archive"]
