"""Run from anywhere: python test_free.py   (checks the free ice hockey model through ml.boost, as the product loads it)"""
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from ml import boost as B  # noqa: E402

SPORT = "Ice Hockey"
mod = B.model(SPORT, "free")
FOLDER = Path(mod.__file__).parent
G = dict(sport=SPORT, competition="NHL", home="PHI Flyers", away="NY Rangers", scheduled_start="2026-12-16T00:10:00+00:00")
LATE = dict(G, scheduled_start="2026-12-22T00:10:00+00:00")
GAMES = [G, LATE, dict(G, competition="AHL", home="Hershey Bears", away="Providence Bruins"),
         dict(G, competition="KHL", home="CSKA Moscow", away="Ak Bars Kazan"), dict(G, competition="SHL", home="Frolunda", away="Brynas IF"),
         dict(G, competition="Czech Extraliga", home="Sparta Praha", away="Kometa Brno"), dict(G, neutral=True)]


def c(fam, side, line="", endpoint=""):
    return dict(family=fam, side=side, line=str(line), endpoint=endpoint)


def run(game, rows, as_of=None):
    with B._folder(FOLDER):
        return mod.predict(game, rows, as_of)


def joint(game, as_of=None):
    with B._folder(FOLDER):
        return mod.joint(game, as_of)


def flagged(row, text):
    return any(m.startswith(text) for m in row["info_missing"])


def p(game, *a, **k):
    return run(game, [c(*a, **k)])[0]["p"]


BOARD = [c("WINNER", "HOME"), c("WINNER", "AWAY"), *[c("HANDICAP", s, k) for s in ("HOME", "AWAY") for k in (-2.5, -2, -1.5, -1, -.5, .5, 1, 1.5, 2.5)],
         *[c("TOTAL", s, k) for s in ("OVER", "UNDER") for k in (4.5, 5, 5.5, 6, 6.5, 7.5)]]


def test_prices_and_text_never_matter():
    noisy = dict(G, price="1.91", odds=2.4, opener="-1.5", closer=5.5, info={"out": ["Flyers: everyone"], "note": ["Rangers 1.50 favourites"]},
                 lines=["Rangers +1.5 @ 1.71", "Flyers -0.5/ML 1.88"])
    rows = [dict(r, price="1.5", odds="-150", opener="4.5", closer="7.5", request_excerpt="Flyers 1.01") for r in BOARD]
    assert [r["p"] for r in run(G, BOARD)] == [r["p"] for r in run(noisy, rows)]


def test_monotone_and_sums():
    for g in GAMES:
        for fam, side, sign in (("TOTAL", "OVER", -1), ("TOTAL", "UNDER", 1), ("HANDICAP", "HOME", 1), ("HANDICAP", "AWAY", 1)):
            ps = [p(g, fam, side, k / 2) for k in (range(2, 25) if fam == "TOTAL" else range(-12, 13))]
            assert all(sign * (b - a) >= -1e-12 for a, b in zip(ps, ps[1:])), (g, fam, side)
        for k in (4.5, 5, 6, 6.5):
            a, b = run(g, [c("TOTAL", "OVER", k), c("TOTAL", "UNDER", k)])
            assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-6 and a["p_push"] == b["p_push"]
        for k in (-2, -1.5, 0, 1, 2.5):
            a, b = run(g, [c("HANDICAP", "HOME", k), c("HANDICAP", "AWAY", -k)])
            assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-6
        a, b = run(g, [c("WINNER", "HOME"), c("WINNER", "AWAY")])
        assert abs(a["p"] + b["p"] - 1) < 1e-6 and a["p_push"] == 0


def test_joint_agrees():
    for g in GAMES:
        j = joint(g)
        assert abs(j["w"].sum() - 1) < 1e-9 and len(j["w"]) <= 20000 and (j["home"] != j["away"]).all()
        m, t = j["home"] - j["away"], j["home"] + j["away"]
        for r in run(g, BOARD):
            k = float(r["line"] or 0)
            v = {"TOTAL": t - k if r["side"] == "OVER" else k - t}.get(r["family"], (m if r["side"] == "HOME" else -m) + k)
            assert abs(j["w"][v > 0].sum() - r["p"]) < 0.02
        assert set(j["extra"]) == {"reg_home", "reg_away"}
        ot = j["extra"]["reg_home"] == j["extra"]["reg_away"]
        assert (np.abs(m[ot]) == 1).all() and 0.15 < j["w"][ot].sum() < 0.33


def test_regulation_endpoint():
    a, b = run(G, [c("WINNER", "HOME", endpoint="REG"), c("WINNER", "AWAY", endpoint="REG")])
    assert 0.15 < a["p_push"] < 0.33 and abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-6


def test_odd_input_is_refused_or_flagged():
    r = run(dict(G, home="Nowhere Unicorns"), BOARD)[0]
    assert r["p"] is None and flagged(r, "home team not in the ratings")
    r = run(dict(G, competition="Moon League"), BOARD)[0]
    assert r["p"] is None and flagged(r, "competition not in the ratings")
    for bad in (dict(G, scheduled_start="soon"), dict(G, home="NY Rangers"), dict(G, scheduled_start="2024-01-05T00:00:00+00:00"), None):
        rows = run(bad, BOARD)
        assert all(x["p"] is None and x["basis"].startswith("refused") for x in rows) and joint(bad) is None
    assert run(G, BOARD, "2020-01-01")[0]["p"] is None and run(G, BOARD, "rubbish")[0]["p"] is None
    assert run(G, [c("TOTAL", "OVER", "abc"), c("TOTAL", "OVER"), c("PERIOD", "OVER", 1.5), {}, c("TOTAL", "OVER", "nan")])[0]["p"] is None
    for odd in ({}, dict(G, home=None), dict(G, home=7, away=["x"]), dict(G, competition=None), dict(G, scheduled_start=None), dict(G, venue=None)):
        for x in run(odd, BOARD):
            assert x["p"] is None or 0 < x["p"] < 1


def test_replay_ignores_later_games():
    a = run(dict(G, scheduled_start="2026-11-20T00:10:00+00:00"), BOARD)
    b = run(dict(G, scheduled_start="2026-11-20T00:10:00+00:00"), BOARD, "2026-12-31")
    assert [r["p"] for r in a] == [r["p"] for r in b] and "through 2026-11-19" in a[0]["basis"]


def test_rest():
    day = lambda k: (date(2026, 12, 21) - timedelta(days=k)).isoformat()      # LATE is played on 21 December in New York
    base = run(LATE, BOARD)[0]
    assert mod.GAP in base["info_missing"]
    both = run(dict(LATE, home_last_played=day(2), away_last_played=day(2)), BOARD)[0]
    assert mod.GAP not in both["info_missing"] and abs(both["p"] - base["p"]) < 1e-9
    tired = run(dict(LATE, home_last_played=day(1), away_last_played=day(2)), BOARD)[0]
    fresh = run(dict(LATE, home_last_played=day(2), away_last_played=day(1)), BOARD)[0]
    assert tired["p"] < base["p"] < fresh["p"] and fresh["p"] - tired["p"] < 0.12
    one = run(dict(LATE, home_last_played=day(1)), BOARD)[0]
    assert mod.GAP in one["info_missing"]
    for bad in ("2026-12-21", "2026-12-30", "yesterday"):
        assert run(dict(LATE, home_last_played=bad), BOARD)[0]["p"] is None
    assert mod.GAP not in run(G, BOARD)[0]["info_missing"]                    # 15 December in New York, 16 December UTC: state is complete


def test_matinee_after_the_saved_state():
    """1 pm in New York on 16 December: games of the evening before are not in the state, so rest must not be read from it."""
    assert mod.GAP in run(dict(G, scheduled_start="2026-12-16T13:00:00-05:00"), BOARD)[0]["info_missing"]


def test_returning_club_keeps_its_ratings():
    r = run(dict(G, competition="Liiga", home="Vaasan Sport", away="Jokerit"), BOARD)[0]
    assert not flagged(r, "away team not in the ratings")


def test_kinds_are_never_mixed():
    """Women's, junior and reserve sides never get the ratings of the men's first team, in either direction."""
    first = getattr(mod, "old", mod)      # the model of the first 17 leagues; predict_leagues.py, which is served since 23 December 2026, holds it as `old`

    def look(comp, h, a):                 # the added leagues have ratings of their own: test_new_leagues.py checks that theirs are never mixed
        with B._folder(FOLDER):
            return first.predict(dict(G, competition=comp, home=h, away=a, scheduled_start="2026-12-16T18:00:00+00:00"), [c("WINNER", "HOME")], None)[0]

    for comp, h, a in (("FINLAND: Auroraliiga Women", "Hameenlinna W", "IFK Helsinki W"), ("FINLAND: Auroraliiga Women", "Hameenlinna", "IFK Helsinki"),
                       ("Liiga", "Hameenlinna W", "IFK Helsinki W"), ("SWEDEN: SDHL Women", "Frolunda W", "Lulea W"), ("USA: PWHL Women", "Boston W", "New York W"),
                       ("FINLAND: U18 SM-sarja", "Tappara U18", "Ilves U18"), ("FINLAND: Liiga", "Tappara U20", "Ilves U20"), ("SLOVAKIA: Extraliga", "Trencin", "Kosice"),
                       ("GERMANY: DEL2", "Krefeld", "Dresden"), ("RUSSIA: MHL", "CSKA Moscow U20", "SKA U20")):
        r = look(comp, h, a)
        assert flagged(r, "competition not in the ratings: ") and flagged(r, f"home team not in the ratings: {h}") and r["p"] is None, (comp, r)
    r = look("Liiga", "Tappara U20", "Ilves")
    assert flagged(r, "home team not in the ratings: Tappara U20") and not flagged(r, "competition") and r["p"] is None
    for comp, h, a, want in (("FINLAND: Liiga", "Hameenlinna", "IFK Helsinki", "Liiga: Hameenlinna v IFK Helsinki"),
                             ("FINLAND: U20 SM-sarja", "Tappara", "Ilves", "Finland U20 SM-sarja: Tappara U20 v Ilves U20"),
                             ("KAZAKHSTAN: Pro Hokei Ligasy", "Humo 2", "Kulager", ": Humo 2 v Kulager"), ("KAZAKHSTAN: Pro Hokei Ligasy", "Humo", "Kulager", ": Humo v Kulager")):
        r = look(comp, h, a)
        assert want in r["basis"] and not flagged(r, "home team") and not flagged(r, "away team"), (comp, r)


def test_same_instant_any_time_zone():
    a = run(dict(LATE, scheduled_start="2026-12-21T19:10:00-05:00", home_last_played="2026-12-20"), BOARD)
    b = run(dict(LATE, scheduled_start="2026-12-22T11:10:00+11:00", home_last_played="2026-12-20"), BOARD)
    assert [r["p"] for r in a] == [r["p"] for r in b]
    a, b = (run(dict(LATE, scheduled_start=s), BOARD) for s in ("2026-12-21T19:10:00-05:00", "2026-12-22T11:10:00+11:00"))
    assert [r["p"] for r in a] == [r["p"] for r in b]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
