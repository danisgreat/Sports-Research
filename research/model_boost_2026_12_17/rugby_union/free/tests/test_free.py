"""Checks of the bookmaker-free model of this folder. Run: python tests/test_free.py (from anywhere), or with pytest."""
import importlib.util
import json
import os
import sys

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FREE = os.path.dirname(HERE)
CFG = json.load(open(os.path.join(HERE, "cases.json"), encoding="utf8"))
if FREE not in sys.path:
    sys.path.insert(0, FREE)
_s = importlib.util.spec_from_file_location("predict_free_under_test", os.path.join(FREE, "predict_free.py"))
M = importlib.util.module_from_spec(_s)
_s.loader.exec_module(M)
MARKET = {"price": ["{home} -1.5 @ 1.50 / 2.70; Over 40.5 @ 1.20"], "prices": ["{home} 1.05"], "opening": ["{home} -20.5 (1.91)"], "close": ["{home} -30.5 (1.80); Total 99.5"],
          "odds": ["{home} 1.01"], "book": ["Some Book"], "bet time": ["2027-01-01 10:00"], "notes": ["sharp money on {home}; line moved to -14"], "referee": ["A. Nother"]}


def con(fam, side, line):
    return dict(label="L1", family=fam, side=side, line=line, period="FT")


def both(lines_m, lines_t):
    out = [con("WINNER", s, None) for s in ("HOME", "AWAY")]
    for x in lines_m:
        out += [con("HANDICAP", "HOME", str(x)), con("HANDICAP", "AWAY", str(-x))]
    for x in lines_t:
        out += [con("TOTAL", "OVER", str(x)), con("TOTAL", "UNDER", str(x))]
    return out


GAMES = CFG["games"]
CS = both(CFG["margins"], CFG["totals"])


def ps(game, cs=None, **k):
    return np.array([[np.nan if r["p"] is None else r["p"], np.nan if r["p_push"] is None else r["p_push"]] for r in M.predict(dict(game), cs or CS, **k)])


def test_market_text_never_changes_p():
    for g in GAMES:
        base = ps(g)
        assert np.isfinite(base).all(), M.predict(dict(g), CS)[0]["basis"]
        inf = {k: [v[0].format(**g)] for k, v in MARKET.items()}
        for k in inf:
            assert np.array_equal(base, ps(dict(g, info=dict(g.get("info", {}), **{k: inf[k]})))), k
        assert np.array_equal(base, ps(dict(g, info=dict(g.get("info", {}), **inf), price=1.5, odds="1.2", close=-9.5, opener=3, home_price=1.9, line="-3.5")))
        cs = [dict(c, price=1.95, odds=2.4, close="-9.5", opening=1, book="x", label="L9") for c in CS]
        assert np.array_equal(base, ps(g, cs))


def test_line_is_only_a_threshold():
    for g in GAMES:
        for fam, sides, grid in (("HANDICAP", ("HOME", "AWAY"), CFG["grid_m"]), ("TOTAL", ("UNDER",), CFG["grid_t"])):
            xs = np.arange(grid[0], grid[1], 0.5)
            for s in sides:
                alone = [M.predict(dict(g), [con(fam, s, str(x))])[0]["p"] for x in xs[::9]]
                p = ps(g, [con(fam, s, str(x)) for x in xs])
                assert (np.diff(p[:, 0]) >= -1e-12).all() and p[-1, 0] > p[0, 0] + 0.3
                assert np.allclose(alone, p[::9, 0], atol=0)      # other lines of the request do not matter either


def test_sides_and_push_sum_to_one():
    for g in GAMES:
        p = ps(g)
        assert np.allclose(p[0::2, 0] + p[1::2, 0] + p[0::2, 1], 1, atol=1e-5) and np.allclose(p[0::2, 1], p[1::2, 1])


def test_joint_agrees_with_predict():
    worst = 0
    for g in GAMES + [dict(CFG["past"], **{})]:
        j = M.joint(dict(g))
        if j is None:
            assert g == CFG["past"]
            continue
        h, a, w = j["home"], j["away"], j["w"]
        assert set(j) == {"home", "away", "w", "extra", "basis", "note"} and len(h) == len(a) == len(w) <= 20000
        assert abs(w.sum() - 1) < 1e-9 and (w >= 0).all() and (h >= 0).all() and (a >= 0).all()
        for r in M.predict(dict(g), CS):
            L = 0 if r["line"] is None else float(r["line"])
            z = (h + a - L) * (1 if r["side"] == "OVER" else -1) if r["family"] == "TOTAL" else (h - a) * (1 if r["side"] == "HOME" else -1) + L
            worst = max(worst, abs(w[z > 0].sum() - r["p"]), abs(w[z == 0].sum() - r["p_push"]))
    assert worst < 0.02, worst
    return f"largest gap {worst:.4f}"


def test_odd_input_is_refused_or_flagged():
    g = GAMES[0]
    for bad in (dict(scheduled_start="soon"), dict(scheduled_start=None), dict(home_last_played="2099-01-01"), dict(away_last_played="yesterday"),
                dict(home_last_played=g["scheduled_start"][:10])):
        r = M.predict(dict(g, **bad), CS)
        assert all(x["p"] is None and x["basis"].startswith("refused") for x in r), bad
        assert M.joint(dict(g, **bad)) is None
    for c in (con("HANDICAP", "HOME", None), con("HANDICAP", "HOME", "abc"), con("CORNERS", "OVER", "9.5"), con("TOTAL", "HOME", "40.5"), con("TOTAL", "OVER", "nan"),
              dict(con("TOTAL", "OVER", "20.5"), period="FIRST_HALF"), {}):
        r = M.predict(dict(g), [c])[0]
        assert r["p"] is None and r["basis"].startswith("refused"), c
    r = M.predict(dict(g, home="Zzyzx Nowhere Club"), CS)
    assert all((x["p"] is None and x["basis"].startswith("refused")) or any("Zzyzx" in m for m in x["info_missing"]) for x in r)
    for odd in (dict(info=None), dict(info="text"), dict(info={"weather": ["???"], "venue": [""], "qb": ["; ="], "out": [None]}), dict(venue=None), dict(competition="Moon League")):
        for x in M.predict(dict(g, **odd), CS):
            assert x["p"] is None or 0 < x["p"] < 1
    for past in (CFG["past"], dict(g)):
        r = M.predict(dict(past), CS, as_of=CFG["past_as_of"])
        assert all(x["p"] is None or 0 < x["p"] < 1 for x in r)
        assert all(x["p"] is not None or x["basis"].startswith("refused") for x in r)
    r = M.predict(dict(CFG["past"]), CS)                        # no as_of: must not use the later saved state, must not crash
    assert M.KNOWN not in r[0]["basis"] or r[0]["p"] is None, r[0]["basis"]


def test_only_sides_of_the_same_kind_with_enough_results():
    """Women's, under-age and second sides never get the first team's results; a side the results do not cover is refused by name; two names of one side agree."""
    start = GAMES[0]["scheduled_start"]
    mk = lambda c, h, a: dict(sport=GAMES[0].get("sport"), competition=c, home=h, away=a, scheduled_start=start)  # noqa: E731
    for c, h, a, word in CFG["names"]["refused"]:
        r = M.predict(mk(c, h, a), CS)
        assert all(x["p"] is None and x["basis"].startswith("refused") for x in r), (c, h, a, r[0]["basis"])
        assert any(word in m or repr(c) in m for m in r[0]["info_missing"]), (c, h, a, r[0]["info_missing"])
        assert M.joint(mk(c, h, a)) is None
    for one, two in CFG["names"]["same"]:
        p, q = ps(mk(*one)), ps(mk(*two))
        assert np.isfinite(p).all() and np.array_equal(p, q), (one, two)
    for one, two in CFG["names"]["different"]:
        assert not np.allclose(ps(mk(*one)), ps(mk(*two)), atol=1e-3), (one, two)
    return f"{len(CFG['names']['refused'])} refused, {len(CFG['names']['same'])} pairs of names agree"


def test_leagues_with_their_own_table():
    """Leagues served from their own results are priced, and every answer says what they were tested against."""
    start, seen = GAMES[0]["scheduled_start"], set()
    for c, h, a in CFG["names"]["priced"]:
        g = dict(sport=GAMES[0].get("sport"), competition=c, home=h, away=a, scheduled_start=start)
        p = ps(g)
        assert np.isfinite(p).all() and np.allclose(p[0::2, 0] + p[1::2, 0] + p[0::2, 1], 1, atol=1e-5), (c, h, a)
        text = M.predict(g, CS)[0]["basis"]
        assert "tested only against a league average" in text and "never against bookmakers" in text, text
        assert "totals are not proven" in text or "Rugby League" != g["sport"], text
        seen.add(M.SM.league(c, M.L.plain))
    assert seen == {k for k, v in M.SM.params()["leagues"].items() if v["served"]}
    return f"{len(CFG['names']['priced'])} games of {len(seen)} leagues"


def test_neutral_ground_says_the_order_matters():
    """The answer for a neutral ground depends on which side is typed first: the first 90 characters (all that ml.boost prints) must say so. Other games keep their text."""
    note = "neutral ground: depends on which side is typed first, use the official order; less certain"
    moved, start = 0.0, GAMES[0]["scheduled_start"]
    league = GAMES[0]["sport"] == "Rugby League"
    small = [dict(sport=GAMES[0]["sport"], competition=c, home=h, away=a, scheduled_start=start) for c, h, a in CFG["names"]["priced"]]
    for g in GAMES + small:
        home = M.predict(dict(g), CS)
        assert all("neutral" not in r["basis"] and "typed first" not in r["basis"] for r in home), home[0]["basis"]
        assert home[0]["basis"].startswith("rugby league " if league else "rugby union ")
        for how in (dict(neutral=True), dict(venue="Some Ground (neutral)")):
            rows = M.predict(dict(g, **how), CS)
            for r in rows:
                assert r["basis"][:90] == note, r["basis"]
                assert "typed first" not in r["basis"][90:]
            assert M.joint(dict(g, **how))["basis"] == rows[0]["basis"]
        turned = M.predict(dict(g, home=g["away"], away=g["home"], neutral=True), CS)
        moved = max(moved, abs(rows[0]["p"] - turned[1]["p"]))
    assert moved > 0.005                                        # when the order stops mattering, the note has to go
    return f"typing the sides the other way round moves a win chance by up to {100 * moved:.1f} points"


def test_schedule_load():
    g = CFG["rest_game"]
    r0 = M.predict(dict(g), CS)
    assert any("schedule since 15 Dec" in m for m in r0[0]["info_missing"])
    day = np.datetime64(g["scheduled_start"][:10])
    d = lambda n: str(day - np.timedelta64(n, "D"))  # noqa: E731
    t = CFG["typical_rest"]
    r1 = M.predict(dict(g, home_last_played=d(t), away_last_played=d(t)), CS)
    assert not any("schedule since" in m for m in r1[0]["info_missing"])
    assert np.allclose([x["p"] for x in r0], [x["p"] for x in r1], atol=1e-9)          # nothing given = both on typical rest
    a, b = CFG["rest_pair"]
    r2 = M.predict(dict(g, home_last_played=d(a), away_last_played=d(b)), CS)
    r3 = M.predict(dict(g, home_last_played=d(b), away_last_played=d(a)), CS)
    gap = r2[0]["mean"] - r3[0]["mean"]
    assert abs(gap) > 0.05 if CFG["rest_used"] else abs(gap) < 1e-9
    return f"home on {a} days against {b}: expected margin {r2[0]['mean']:+.2f}; the other way round {r3[0]['mean']:+.2f}; nothing given {r0[0]['mean']:+.2f}"


def test_altitude():
    """Pretoria is lifted, Cape Town is not; a typed venue wins over the home base; the Japanese Toyota Stadium is not Bloemfontein."""
    pretoria, cape = GAMES[0], GAMES[1]
    tot = lambda g: M.predict(dict(g), [con("TOTAL", "OVER", "48.5")])[0]  # noqa: E731
    p, c = tot(pretoria), tot(cape)
    assert "1,332 m" in p["basis"] and "above sea level" not in c["basis"]
    low = tot(dict(pretoria, venue="DHL Stadium, Cape Town"))
    assert 3 < p["mean"] - low["mean"] < 10 and p["p"] > low["p"]
    assert abs(tot(dict(cape, venue="Loftus Versfeld, Pretoria"))["mean"] - c["mean"]) > 3
    japan = dict(GAMES[4], competition="Japan League One", home="Toyota Verblitz", away="Kobe Steelers", venue="Toyota Stadium")
    assert "above sea level" not in tot(japan)["basis"]
    assert any("altitude" in m for m in tot(dict(GAMES[3], venue=""))["info_missing"])
    j = M.joint(dict(pretoria))
    mean = float((j["w"] * (j["home"] + j["away"])).sum())
    assert abs(mean - p["mean"]) < 0.5
    return f"Pretoria {p['mean']}, the same teams at Cape Town {low['mean']}, Stormers at Cape Town {c['mean']}"


def test_lineups():
    """Two usual fifteens change little; a second-string home fifteen lowers the home margin; one side alone is not used."""
    g = GAMES[1]
    base = M.predict(dict(g), CS)[0]
    import pandas as pd
    t = pd.read_csv(os.path.join(FREE, "..", "improve_data", "params", "recent_starters_refreshed.csv.gz"), dtype=str)
    full = {s: ", ".join(t[t.team.eq(g[s])].player_name.value_counts().index[:15]) for s in ("home", "away")}
    assert all(len(v.split(",")) == 15 for v in full.values())
    second = ", ".join(f"Newplayer Unknown{chr(65 + i)}" for i in range(15))
    run = lambda h, a: M.predict(dict(g, info={"lineups": [f"{g['home']}: {h}; {g['away']}: {a}"]}), CS)[0]  # noqa: E731
    usual, weak = run(full["home"], full["away"]), run(second, full["away"])
    assert not any("line-ups" in m for m in usual["info_missing"]) and any("line-ups" in m for m in base["info_missing"])
    assert abs(usual["mean"] - base["mean"]) < 4 and weak["mean"] < usual["mean"] - 5
    one = M.predict(dict(g, info={"lineups": [f"{g['home']}: {second}"]}), CS)[0]
    assert one["mean"] == base["mean"]
    return f"no line-ups {base['mean']:+.1f}, both usual {usual['mean']:+.1f}, home second string {weak['mean']:+.1f}"


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            print("ok", k, f() or "", flush=True)
            n += 1
    print(n, "checks passed")
