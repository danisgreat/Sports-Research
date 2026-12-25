"""Checks of the bookmaker-free cricket model. Run from the project root (the folder holding ml/):
    python -m pytest -q research/model_boost_2026_12_17/cricket/free/tests/test_free.py     (or run the file directly)"""
import copy
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from ml import boost  # noqa: E402

FREE = boost.MODELS / "cricket" / "free"
MOD = boost.model("Cricket", "free")


def call(fn, *a, **k):
    with boost._folder(FREE):
        return getattr(MOD, fn)(*a, **k)


GAME = {"sport": "Cricket", "competition": "Big Bash League", "home": "Sydney Sixers", "away": "Perth Scorchers",
        "scheduled_start": "2026-12-26T19:15:00+11:00", "venue": "Sydney Cricket Ground", "city": "Sydney"}


def row(team="Sydney Sixers", n=20, line=160.5, side="OVER", over=None):
    tag = "FIRST_INNINGS_" + team.upper().replace(" ", "_")
    if over:
        return dict(family="PERIOD", period=f"{tag}_OVER_{over}", endpoint=f"END_OF_COMPLETED_OVER_{over}", side=side, line=str(line),
                    request_excerpt=f"{team} 1st Innings Runs at the end of over {over}: {side.title()} {line}")
    return dict(family="TEAM_TOTAL", period=tag, endpoint=f"SCHEDULED_{n}_OVERS_OR_ALL_OUT", side=side, line=str(line),
                request_excerpt=f"{team} 1st Innings Runs at the end of over {n}: {side.title()} {line}")


ALL = [row(), row(side="UNDER"), row("Perth Scorchers", line=158.5), row(over=6, line=47.5), row(over=10, line=78.5),
       row("Perth Scorchers", over=6, line=46.5, side="UNDER"), row(line=160), row(over=6, line=47, side="UNDER")]
GAMES = [GAME,
         {**GAME, "competition": "Women's Big Bash League", "home": "Sydney Sixers Women", "away": "Perth Scorchers Women"},
         {**GAME, "competition": "ODI", "home": "Australia", "away": "England"},
         {**GAME, "competition": "The Hundred Men", "home": "Trent Rockets", "away": "Southern Brave"}]


def ps(g, rows=ALL, **k):
    return [r["p"] for r in call("predict", g, rows, **k)]


def test_market_and_text_never_move_p():
    base = ps(GAME)
    assert all(p is not None for p in base)
    noisy = dict(GAME, price="1.91", odds={"over": 1.5}, opener=170.5, closer=171.5, opening_line=150.5, closing_line=149.5, spread=-3.5,
                 market_p=0.9, market_total=300, notes="Over 160.5 @ 1.20", book="X",
                 info={"price": ["Over 160.5 @ 1.05; Under 160.5 @ 12.0"], "opening": ["Over 140.5 @ 1.91"], "close": ["Over 190.5"],
                       "batting first": ["Sydney Sixers"], "toss": ["Perth Scorchers won, chose to field"], "weather": ["storms"], "notes": ["x"]})
    rows = [dict(r, price="1.5", odds="2.7", decimal_odds=1.4, opener="140.5", closer="199.5", market_p=0.99, note="steam") for r in ALL]
    assert ps(noisy, rows) == base


def test_line_moves_p_monotonically():
    for over, lines in ((None, np.arange(110, 215, 2.5)), (6, np.arange(25, 75, 2.5)), (10, np.arange(45, 115, 2.5))):
        lines = [float(x) for x in lines]
        o = [r["p"] for r in call("predict", GAME, [row(over=over, line=x) for x in lines if x % 1])]
        u = [r["p"] for r in call("predict", GAME, [row(over=over, line=x, side="UNDER") for x in lines if x % 1])]
        assert all(np.diff(o) < 1e-9) and all(np.diff(u) > -1e-9) and o[0] > 0.8 and o[-1] < 0.2


def test_sides_and_push_sum_to_one():
    for g in GAMES:
        n = 50 if g["competition"] == "ODI" else 20
        for over in (None, 5, 10 if n == 50 else 6):
            for line in (45, 45.5, 160, 160.5):
                a, b = call("predict", g, [row(g["home"], n, line, s, over) for s in ("OVER", "UNDER")])
                assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 2e-6 and abs(a["p_push"] - b["p_push"]) < 1e-12
                assert (a["p_push"] > 0) == (line == int(line)) or a["p"] < 1e-4 or a["p"] > 1 - 1e-4


def test_order_and_mixture():
    r = call("predict", GAME, [row()])[0]
    f = call("predict", dict(GAME, batting_first="home"), [row()])[0]
    c = call("predict", dict(GAME, toss_winner="Sydney Sixers", toss_decision="field"), [row()])[0]
    assert abs(r["p"] - 0.5 * (r["p_if_first"] + r["p_if_chasing"])) < 1e-9
    assert abs(f["p"] - r["p_if_first"]) < 1e-9 and abs(c["p"] - r["p_if_chasing"]) < 1e-9
    assert any("batting order" in x for x in r["info_missing"]) and not any("batting order" in x for x in f["info_missing"])


def test_schedule_keys():
    r = call("predict", GAME, [row()])[0]
    cut = date.fromisoformat(json.loads((FREE / "params" / "refresh.json").read_text(encoding="utf8"))["cutoff"])      # newer ratings are the default
    cut = cut if cut < date(2026, 12, 26) else date(2026, 12, 15)                       # never ratings from the game day or later
    want = f"schedule since {cut.day} {cut:%b} (last game dates)"
    assert want in r["info_missing"] and r["basis"].count("assumed: typical") == 2
    g = call("predict", dict(GAME, home_last_played="2026-12-23", away_last_played="2026-12-20"), [row()])[0]
    assert want not in g["info_missing"] and "assumed" not in g["basis"] and g["p"] is not None and "3 days since last match" in g["basis"]
    for bad in ("2026-12-26", "2027-01-01", "yesterday"):
        x = call("predict", dict(GAME, home_last_played=bad), [row()])[0]
        assert x["p"] is None and "home_last_played" in x["basis"]
    # the day after the saved state, and the day after the newer ratings, nothing is stale
    for day in ("2026-12-16", cut + timedelta(days=1)):
        y = call("predict", dict(GAME, scheduled_start=f"{day}T19:15:00+11:00"), [row()])[0]
        assert y["p"] is not None and not any("schedule since" in m for m in y["info_missing"])


def test_odd_input_is_refused():
    r = call("predict", dict(GAME, home="Nowhere XI Rovers"), [row("Nowhere XI Rovers")])[0]
    assert r["p"] is None and any("Nowhere" in x for x in r["info_missing"])
    r = call("predict", {k: v for k, v in GAME.items() if k not in ("venue", "city")}, [row()])[0]
    assert r["p"] is not None and "venue" in r["info_missing"]
    r = call("predict", dict(GAME, competition="Village Bash 2031"), [row()])[0]
    assert r["p"] is None and any("history of this competition" in x for x in r["info_missing"])
    assert call("predict", dict(GAME, competition="T20 International"), [row()])[0]["p"] is not None
    for kw in ({"as_of": "2026-12-01"}, {"as_of": "2019-01-01"}, {"as_of": "soon"}):
        assert call("predict", GAME, [row()], **kw)[0]["p"] is None
    assert call("predict", dict(GAME, scheduled_start="2025-12-26"), [row()])[0]["p"] is None
    assert call("predict", dict(GAME, scheduled_start="whenever"), [row()])[0]["p"] is None
    for bad in (dict(row(), line="abc"), dict(row(), line=None), dict(row(), line="nan"), dict(row(), line="160.25"), dict(row(), side="HOME"),
                dict(row(), family="WINNER"), row("Melbourne Stars"), dict(row(over=6), period="FIRST_INNINGS_SYDNEY_SIXERS_OVER_99")):
        x = call("predict", GAME, [bad])[0]
        assert x["p"] is None and x["basis"].startswith("refused")
    assert call("predict", dict(GAME, home="", away=None), [row()])[0]["p"] is None
    assert call("joint", dict(GAME, scheduled_start="2025-12-26")) is None


def test_joint_agrees_with_predict():
    worst = 0.0
    for g in GAMES + [dict(GAME, batting_first="away"), dict(GAMES[2], batting_first="home")]:
        J = call("joint", g)
        n = 50 if g["competition"] == "ODI" else 20
        w = J["w"]
        assert abs(w.sum() - 1) < 1e-9 and len(w) <= 20000 and all(len(v) == len(w) for v in [J["home"], J["away"], *J["extra"].values()])
        for s in ("home", "away"):
            c = float(np.median(J[s]))
            jobs = [(None, J[s], c + d + 0.5) for d in (-40, -20, 0, 20, 40)]
            for k in (5, 6, 10):
                a = J["extra"].get(f"{s}_over{k}", J["extra"].get(f"{s}_25_balls") if k == 5 else None)
                if a is not None:
                    jobs += [(k, a, float(np.median(a)) + d + 0.5) for d in (-10, 0, 10)]
            for over, a, line in jobs:
                p = call("predict", g, [row(g[s], n, line, "OVER", over)])[0]["p"]
                worst = max(worst, abs(p - float((w * (a > line)).sum())))
    print("largest gap joint against predict", round(worst, 4))
    assert worst < 0.02


def test_input_not_changed():
    g, c = copy.deepcopy(GAME), copy.deepcopy(ALL)
    call("predict", g, c)
    assert g == GAME and c == ALL


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
