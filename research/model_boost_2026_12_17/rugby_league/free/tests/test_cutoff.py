"""Checks of the full retrain (params/) and of the training cutoff. Run: python tests/test_cutoff.py (from anywhere), or with pytest."""
import datetime as dt
import gzip
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_free as T  # noqa: E402

M = T.M
PAR = os.path.join(M.HERE, "params")
LAST = dt.date(2026, 12, 20).toordinal()       # a game known by its date only counts to the 20th: it was over everywhere at 13:00 UTC on the 21st


def _days(o, at=""):
    """Every stored day number under a name such as last or last_day."""
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _days(v, f"{at}/{k}")
    elif isinstance(o, (int, float)) and at.rsplit("/", 1)[-1].lower() in ("last", "last_day", "state_last_result_day"):
        yield at, o


def test_nothing_later_than_the_training_cutoff():
    """No rating, table or state holds a result that finished after 22 December 2026, 12:00 AM AEDT (21 December, 13:00 UTC)."""
    assert M.CUTOFF == dt.datetime(2026, 12, 22, tzinfo=dt.timezone(dt.timedelta(hours=11)))
    st = M.B._load_committed()
    days = [d for _, d in _days(st["engine_state"])] + [d for t in st["teams"].values() for _, _, d in t] + [st["last_day"]]
    days += [d for e in st["elo"].values() for d in e["LAST"].values()]
    assert len(days) > 1000 and max(days) <= LAST, dt.date.fromordinal(int(max(days)))
    assert st["par"]["state_date"] == "2026-12-21"
    assert "22 Dec 2026 12:00 AM AEDT (21 Dec 13:00 UTC)" in M.KNOWN and M._par()["through"].startswith("2026-12-21T13:00Z")
    g = dict(T.GAMES[0], scheduled_start="2026-12-21T19:45:00+00:00")
    assert M.KNOWN in M.predict(g, T.CS)[0]["basis"]
    return f"{len(days)} stored days, the last {dt.date.fromordinal(int(max(days)))}"


def test_completed_table():
    """The table of the refit: nothing after the cutoff, no closed source, one row per game, corrections applied; bounded rows are marked and stand on or after their last possible day."""
    f = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/rugby_league/tables/GAMES.csv")
    if not os.path.exists(f):
        return "private table not on this computer"
    import table
    r, g = table.rows(), table.load()
    assert (r.date <= "2026-12-20").all() and g.day.max() <= LAST and not r.match_id.duplicated().any()
    assert not r.source_url.str.contains("flashscore|livesport|espn|ffr13", case=False).any() and (r.source_url != "").all()
    assert not g[~g.bounded].duplicated(["pool", "date", "home", "away"]).any()
    assert not ((g.pool == "UK") & ((g.home == "117") | (g.away == "117"))).any()
    b = g[g.bounded]
    assert len(b) == 368 and (b.day >= b.date_to.map(lambda d: dt.date.fromisoformat(d).toordinal())).all() and set(b.pool) == {"FR_ELITE1"}
    assert not (b.assign(k=b.pool + b.home).duplicated(["k", "day"]) | b.assign(k=b.pool + b.away).duplicated(["k", "day"])).any()
    x = r.set_index("match_id")
    with open(os.path.join(PAR, "table_fixes.json"), encoding="utf8") as h:
        for m, s in json.load(h)["scores"].items():
            assert (int(x.home_score[m]), int(x.away_score[m])) == (s["home_score"], s["away_score"])
    return f"{len(g)} rows, {len(b)} of them bounded, the last {g.date.max()}"


def test_bounded_rows_are_never_scored():
    """Changing a bounded result may move later ratings, but no forecast of its own day or earlier, and it is not among the games that settings are chosen on."""
    f = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/rugby_league/tables/GAMES.csv")
    if not os.path.exists(f):
        return "private table not on this computer"
    import refit
    import table
    g = table.load()
    g = g[g.pool == table.FRENCH].reset_index(drop=True)
    c = [refit.model.Params()]
    i = int(np.flatnonzero(g.bounded)[-1])
    h = g.copy()
    h.loc[i, "home_score"] = float(h.home_score[i]) + 60
    u, v = refit.ratings(g, c)[0][0], refit.ratings(h, c)[0][0]
    early = g.day.to_numpy() <= g.day[i]
    assert np.array_equal(u[early], v[early]) and not np.array_equal(u[~early], v[~early])
    with gzip.open(os.path.join(PAR, "rating_settings.json.gz"), "rt", encoding="utf8") as q:
        cs = json.load(q)[:3]
    kept = refit.means(g, cs, lambda *a, **k: None)[0]
    assert not kept.bounded.any() and len(kept) == (~g.bounded).sum()


def test_private_table_ends_before_the_cutoff():
    f = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/rugby_league/tables/GAMES.csv")
    if not os.path.exists(f):
        return "private table not on this computer"
    with open(f, encoding="utf8") as h:
        assert h.readline().startswith("date,")
        rows = [line.split(",", 1) for line in h]
    assert max(d for d, _ in rows) <= "2026-12-20" and all("rugbyleagueproject.org" in r for _, r in rows)
    return f"{len(rows)} rows, the last {max(d for d, _ in rows)}"


def test_served_parameters_are_the_retrain():
    with open(os.path.join(PAR, "params.json"), encoding="utf8") as f:
        new = json.load(f)
    with open(os.path.join(M.SPORT, "params", "params.json"), encoding="utf8") as f:
        old = json.load(f)
    with gzip.open(os.path.join(PAR, "rating_settings.json.gz"), "rt", encoding="utf8") as f:
        cs = json.load(f)
    assert M.B.PDIR == PAR and M.B._load_committed()["par"]["years"] == new["years"] != old["years"]
    assert len(cs) == 280 and all(cs[int(c)] == p for c, p in new["elo_configs"].items())
    assert set(new["years"]) == set(old["years"]) and set(new["years"]["2027"]) == set(old["years"]["2027"]) | {"FR_ELITE1"}
    assert all(set(old["years"][y]) <= set(new["years"][y]) <= set(old["years"][y]) | {"FR_ELITE1", "W_ORIGIN"} for y in new["years"])      # five added games: Women's Origin has settings of its own from 2020 instead of 2023
    return f"{sum(int(c) >= 160 for c in new['elo_configs'])} of {len(new['elo_configs'])} rating settings in use are new"


def test_no_row_from_a_source_that_forbids_copying():
    for name in os.listdir(PAR):
        with (gzip.open if name.endswith(".gz") else open)(os.path.join(PAR, name), "rt", encoding="utf8") as f:
            text = f.read().lower()
        assert "flashscore" not in text and "espn" not in text, name


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            print("ok", k, f() or "", flush=True)
            n += 1
    print(n, "checks passed")
