"""Checks of the bookmaker-free tennis model.  Run from the repository root (W): python -m pytest -q <this file>"""
import copy
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
import ml.boost as boost  # noqa: E402

FREE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def pf():
    with boost._folder(FREE):  # the served import path: module names isolated from the other sports
        import predict_free
        yield predict_free


@pytest.fixture(scope="module")
def pair(pf):
    """Two well-known men and two well-known women from the saved state, so no name is typed in here."""
    O, index, _, _ = pf.state(date(2026, 12, 16).toordinal())
    out = {}
    for t in "MW":
        ks = sorted((k for k in index if k.startswith(t + "|") and O.R.players[k].n > 300 and O.R.players[k].last > 739900),
                    key=lambda k: -O.R.players[k].gelo)
        out[t] = [k.split("|")[1] for k in ks[:40]]
    return out


def game(pair, tour="M", i=0, j=9, comp=None, **kw):
    a, b = pair[tour][i], pair[tour][j]
    g = dict(sport="Tennis", competition=comp or ("ATP Brisbane International" if tour == "M" else "WTA Brisbane International"),
             round="R16", surface="Hard", home=a, away=b, scheduled_start="2027-01-05T10:00:00+10:00")
    g.update(kw)
    return g


def cs(lines=(-3.5, 0.0, 2.0), totals=(22.5, 23.0)):
    out = [dict(family="WINNER", side=s, line="", unit="GAMES") for s in ("HOME", "AWAY")]
    for x in lines:
        out += [dict(family="HANDICAP", side="HOME", line=str(x), unit="GAMES"), dict(family="HANDICAP", side="AWAY", line=str(-x), unit="GAMES")]
    for x in totals:
        out += [dict(family="TOTAL", side=s, line=str(x), unit="GAMES") for s in ("OVER", "UNDER")]
    return out


def ps(rows):
    return [(r["p"], r["p_push"]) for r in rows]


def test_prices_never_matter(pf, pair):
    g = game(pair)
    base = pf.predict(g, cs())
    h = copy.deepcopy(g)
    h.update(price="1.50", prices=[1.5, 2.6], odds={"home": 1.01}, opening="-6.5 @ 1.9", closing="-9.5 @ 1.8", market=0.99,
             book="Pinnacle", bet_time="now", lines=["Home -9.5 @ 1.01"], notes="heavy favourite at 1.02",
             info={"Price": "1.01", "Opening": "Over 30.5 @ 1.2", "Close": "x", "Notes": "sharp money"})
    c2 = [dict(c, price=1.01, odds="1.01", opener=9.5, closer=1.5, market_p=0.99, closing_line=-9.5) for c in cs()]
    assert ps(pf.predict(h, c2)) == ps(base)
    assert ps(pf.predict(h, cs())) == ps(base)
    assert np.array_equal(pf.joint(h)["w"], pf.joint(g)["w"])


def test_other_lines_never_matter(pf, pair):
    g = game(pair)
    alone = pf.predict(g, [cs()[2]])[0]["p"]
    assert pf.predict(g, cs(lines=(-3.5, -12.5, 9.5), totals=(18.5, 35.5)))[2]["p"] == alone


@pytest.mark.parametrize("tour", ["M", "W"])
def test_monotone_in_line(pf, pair, tour):
    g = game(pair, tour)
    x = np.arange(-15, 15.5, 0.5)
    p = [r["p"] for r in pf.predict(g, [dict(family="HANDICAP", side="HOME", line=v) for v in x])]
    assert np.all(np.diff(p) >= 0) and p[0] < 0.01 and p[-1] > 0.99
    y = np.arange(12.5, 40, 0.5)
    q = [r["p"] for r in pf.predict(g, [dict(family="TOTAL", side="OVER", line=v) for v in y])]
    assert np.all(np.diff(q) <= 0) and q[0] > 0.99 and q[-1] < 0.01


def test_sides_and_push_sum_to_one(pf, pair):
    for bo in (3, 5):
        r = pf.predict(game(pair, best_of=bo), cs(lines=(-3.5, 0, 1, 2, -7), totals=(20, 21, 22.5, 38, 39.5)))
        for a, b in zip(r[::2], r[1::2]):
            assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-8 and a["p_push"] == b["p_push"]
        assert r[2 + 2]["p_push"] > 0 and r[0]["p_push"] == 0


def test_swapping_players_mirrors(pf, pair):
    g = game(pair)
    s = dict(g, home=g["away"], away=g["home"])
    a, b = pf.predict(g, cs()), pf.predict(s, cs())
    assert abs(a[0]["p"] - b[1]["p"]) < 1e-9 and abs(a[2]["p"] - pf.predict(s, [dict(family="HANDICAP", side="AWAY", line=-3.5)])[0]["p"]) < 1e-9
    assert abs(a[-1]["p"] - b[-1]["p"]) < 1e-9


def test_joint_agrees_with_predict(pf, pair):
    worst = 0
    for tour, comp, bo in (("M", None, 3), ("W", None, 3), ("M", "Australian Open", 5), ("M", "ITF M25 Monastir", 3), ("W", "ITF W35 Antalya", 3)):
        g = game(pair, tour, 3, 17, comp, best_of=bo)
        J = pf.joint(g)
        assert set(J) == {"home", "away", "w", "extra", "basis", "note"}
        h, a, w, win = J["home"], J["away"], J["w"], J["extra"]["home_win"]
        assert len(w) <= 20000 and abs(w.sum() - 1) < 1e-9 and (w >= 0).all()
        assert all(v.shape == w.shape and v.ndim == 1 for v in (h, a, *J["extra"].values()))
        assert ((J["extra"]["home_sets"] > J["extra"]["away_sets"]) == (win == 1)).all()
        cc = cs(lines=(-6.5, -3, 0, 2.5, 5.5), totals=(18.5, 21, 24.5, 36.5))
        for c, r in zip(cc, pf.predict(g, cc)):
            if c["family"] == "WINNER":
                q = w[win == (c["side"] == "HOME")].sum()
            elif c["family"] == "HANDICAP":
                q = w[(h - a if c["side"] == "HOME" else a - h) + float(c["line"]) > 0].sum()
            else:
                q = w[(h + a > float(c["line"])) if c["side"] == "OVER" else (h + a < float(c["line"]))].sum()
            worst = max(worst, abs(q - r["p"]))
    assert worst < 0.02
    assert worst < 1e-8  # same distribution, so the agreement is exact, not only inside the 0.02 limit


def test_unknown_players_and_missing_facts(pf, pair):
    g = dict(sport="Tennis", competition="Somewhere Cup", home="Zzyxq Wvutsr", away="Qqplk Mnbvcx", scheduled_start="2026-12-21")
    for bad in (g, game(pair, away="Zzyxq Wvutsr")):       # a newcomer and a misspelt name look the same: no number, and the name is given
        r = pf.predict(bad, cs())
        assert all(x["p"] is None and any("results history of Zzyxq" in m for m in x["info_missing"]) for x in r) and pf.joint(bad) is None
    r = pf.predict(game(pair, competition="Somewhere Cup", surface=None), cs())
    assert r[0]["p"] and any("surface" in m for m in r[0]["info_missing"])


def test_short_names(pf):
    """A short name that fits several active players gets no number (it was a coin toss between them); leftover short records are not the player."""
    index, tok = {}, {}
    for k, last in {"W|maiko uchijima": 900, "W|moyuka uchijima": 900, "M|lagutin p": 950, "M|lagutin pavel": 990, "M|alexander zverev": 990, "M|mischa zverev": 100, "M|tubby solo": 5}.items():
        index[k] = (k, last)
        for t in k.split("|")[1].split():
            tok.setdefault(t, []).append(k)
    who = lambda n, t: pf.resolve.resolve_player(n, index, tok, t)  # noqa: E731
    assert who("Uchijima M.", "W")[0] is None and "maiko" in who("Uchijima M.", "W")[1] and "moyuka" in who("Uchijima M.", "W")[1]
    assert who("Maiko Uchijima", "W")[0] == "W|maiko uchijima" and who("Lagutin P.", "M")[0] == "M|lagutin pavel"
    assert who("Zverev", "M")[0] == "M|alexander zverev" and who("M. Zverev", "M")[0] == "M|mischa zverev" and who("Solo T.", "M")[0] == "M|tubby solo"
    assert "moyuka" in pf.resolve.suggestion("Moyu Uchijima", index, tok, "W") and pf.resolve.suggestion("Nobody Known", index, tok, "W") == ""


@pytest.mark.parametrize("change, word", [
    (dict(as_of="2020-01-01"), "earliest"), (dict(as_of="last week"), "ISO date"), (dict(home=""), "names"), (dict(home=None), "names"),
    (dict(home="A Smith / B Jones"), "doubles"), (dict(surface="ice"), "surface"), (dict(best_of="7"), "best_of"),
    (dict(best_of="many"), "best_of"), (dict(scheduled_start="soon"), "ISO date"), (dict(scheduled_start="2026-02-31"), "ISO date"),
    (dict(home_rank="top"), "home_rank"), (dict(away_rank=-4), "away_rank")])
def test_odd_input_is_refused_clearly(pf, pair, change, word):
    as_of = change.pop("as_of", None) if "as_of" in change else None
    g = game(pair, **change)
    r = pf.predict(g, cs(), as_of=as_of)
    assert all(x["p"] is None and word in x["basis"] for x in r) and len(r) == len(cs())
    assert pf.joint(g, as_of) is None


def test_same_player_and_bad_contracts(pf, pair):
    g = game(pair)
    assert pf.predict(dict(g, away=g["home"]), cs())[0]["p"] is None
    odd = [dict(family="HANDICAP", side="HOME", line="abc"), dict(family="TOTAL", side="OVER", line=None), dict(family="TOTAL", side="HOME", line=20.5),
           dict(family="TEAM_TOTAL", side="OVER", line=10.5), dict(family="HANDICAP", side="HOME", line=-1.5, unit="SETS"), {}, None,
           dict(family="TOTAL", side="OVER", line=float("nan")), dict(family="TOTAL", side="OVER", line="inf")]
    r = pf.predict(g, odd)
    assert len(r) == len(odd) and all(x["p"] is None and "unsupported" in x["basis"] for x in r)
    assert pf.predict(g, []) == [] and pf.predict(None, cs())[0]["p"] is None and pf.joint(None) is None


def test_as_of_after_the_start_is_capped(pf, pair):
    g = game(pair, scheduled_start="2026-11-10")
    assert ps(pf.predict(g, cs(), as_of="2026-12-20")) == ps(pf.predict(g, cs(), as_of="2026-11-10")) == ps(pf.predict(g, cs()))
    used = pf.state(date(2026, 11, 10).toordinal())[0]
    assert all(p.last < date(2026, 11, 10).toordinal() for p in used.R.players.values())


# ---------------------------------------------------------------- schedule load (brief, third note)
def test_neutral_rest_after_the_saved_state(pf, pair):
    g = game(pair)
    r = pf.predict(g, cs())
    assert sum(f"schedule since {pf.END_TEXT} (" in m for m in r[0]["info_missing"]) == 2  # 15 Dec until the first refresh
    f, *_ = pf._setup(g, None)
    typ = pf.params()["typical_load"]["02"]
    for s in "ab":
        assert round(math.expm1(f[s + "_lnrest"][0])) == typ["rest"] and f[s + "_layoff"][0] == 0
    # a later date does not turn into a longer rest: only the age of the results may move the numbers
    f2, *_ = pf._setup(dict(g, scheduled_start="2027-01-25"), None)
    assert f2["a_lnrest"][0] == f["a_lnrest"][0] and f2["a_g7"][0] == f["a_g7"][0]


def test_given_schedule_is_used(pf, pair):
    g = dict(game(pair), home_last_played="2027-01-04", away_last_played="2027-01-01", home_matches_7d=4, away_matches_7d=1)
    f, _, _, miss = pf._setup(g, None)
    assert f["a_lnrest"][0] == math.log1p(1) and f["b_lnrest"][0] == math.log1p(4) and f["a_n7"][0] == 4 and f["b_n7"][0] == 1
    assert not any("schedule since" in m for m in miss)
    r = pf.predict(g, cs())
    assert all(x["p"] is not None for x in r)
    swapped = pf.predict(dict(g, home_last_played="2027-01-01", away_last_played="2027-01-04", home_matches_7d=1, away_matches_7d=4), cs())
    assert abs(swapped[0]["p"] - r[0]["p"]) < 0.15


@pytest.mark.parametrize("kw", [dict(home_last_played="2027-01-05"), dict(home_last_played="2027-01-09"), dict(away_last_played="yesterday"),
                                dict(home_matches_7d="lots"), dict(home_matches_7d=-1), dict(home_last_played="2027-01-04", home_matches_7d=0),
                                dict(home_last_played="2026-12-20", home_matches_7d=2)])
def test_bad_schedule_is_refused(pf, pair, kw):
    r = pf.predict(dict(game(pair), **kw), cs())
    assert all(x["p"] is None and ("last_played" in x["basis"] or "matches_7d" in x["basis"]) for x in r)


def test_no_market_word_in_the_served_code():
    src = (FREE / "free_core.py").read_text() + (FREE / "predict_free.py").read_text()
    for bad in ("market_", "closing.", "import closing", "edge", "odds="):
        assert bad not in src
