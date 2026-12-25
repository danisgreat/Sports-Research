"""Checks of the results table (params/corrections.json, extra_history.csv.gz) and of the retrained state. Run: python tests/test_corrections.py (from anywhere), or with pytest."""
import datetime as dt
import gzip
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_free as T  # noqa: E402

M = T.M
SERVED = "0fed5aabff457786c941bf97cad3166353a8d0ac1fe1b3c92c2395755ad07606"      # ratings of the full retrain, 23 December 2026: change only with a planned refit


def _fix():
    with open(os.path.join(M.HERE, "params", "corrections.json"), encoding="utf8") as f:
        return json.load(f)


def _text(name):
    with gzip.open(os.path.join(M.HERE, "params", name), "rt", encoding="utf8") as f:
        return f.read()


def test_points_are_on_the_right_side():
    h = M._results()
    for ref, home, away, score in (("espn:289234:600568", "Fiji", "Canada", (47, 18)), ("espn:289234:600563", "Japan", "Georgia", (13, 10))):
        r = h[h.source_ref == ref]
        assert len(r) == 1 and (r.home.iloc[0], r.away.iloc[0]) == (home, away)
        assert (r.home_score.iloc[0], r.away_score.iloc[0]) == score and r.neutral.iloc[0] == 1


def test_served_state_is_the_planned_retrain():
    with gzip.open(os.path.join(M.HERE, "params", "state.json.gz")) as f:
        assert hashlib.sha256(f.read()).hexdigest() == SERVED
    return SERVED[:12]


def test_world_cups_are_on_neutral_ground_except_for_the_host():
    w = M._results()
    w = w[w.competition == "Rugby World Cup"]
    for year, host in (("2019", "Japan"), ("2023", "France")):
        g = w[w.date.str[:4] == year]
        at_home = g.home == host
        assert at_home.sum() == 5 and not (g.away == host).any()
        assert (g.neutral[at_home] == 0).all() and (g.neutral[~at_home] == 1).all()
    n = w.groupby(w.date.str[:4]).neutral.agg(["size", "sum"])
    none = n[(n["size"] >= 10) & (n["sum"] == 0)]
    assert not len(none), none                              # a World Cup without one neutral game is a fault in the table


def test_facts_change_only_the_named_games():
    fix, now, was = _fix(), M._results().set_index("source_ref"), M._results(old=True).set_index("source_ref")
    both = [r for r in was.index if r in now.index]
    a, b = now.loc[both], was.loc[both]
    c = ["date", "neutral", "home_score", "away_score"]
    moved = set(a.index[(a[c].astype(str).values != b[c].astype(str).values).any(axis=1)])
    assert moved <= set(fix["games"]) | set(fix["turned"]), sorted(moved - set(fix["games"]) - set(fix["turned"]))[:3]
    t = fix["turned"]
    assert (now.loc[t, "home"].values == was.loc[t, "away"].values).all() and (now.loc[t, "home_score"].values == was.loc[t, "away_score"].values).all()
    assert (now.home_score >= 0).all() and len(now) == len(was) + 1103
    return f"{len(moved)} games changed, {len(t)} with the host listed second turned round"


def test_one_name_and_key_per_club():
    h = M._results()
    assert not [n for n in set(h.home) | set(h.away) if "(BP)" in n]
    c = h[h.competition == "Currie Cup"]
    pairs = set(zip(c.home, c.home_key)) | set(zip(c.away, c.away_key))
    assert not {"Free State Cheetahs", "Golden Lions", "Natal Sharks", "Sharks (Currie Cup)"} & {n for n, _ in pairs}
    assert len(pairs) == len({n for n, _ in pairs}) == len({k for _, k in pairs})
    for name in ("Cheetahs", "Lions", "Sharks"):              # the union's side never gets the franchise's results
        cup = {k for n, k in pairs if n == name}
        other = set(h.home_key[(h.home == name) & (h.competition != "Currie Cup")])
        assert len(cup) == 1 and not cup & other, name
    assert {"Sharks XV", "Bulls XV", "Stormers XXIII"} <= {n for n, _ in pairs}      # not certain to be the same sides: kept apart
    days = [(d, k) for d, a, b in zip(c.date, c.home_key, c.away_key) for k in (a, b)]
    assert len(days) == len(set(days))


def test_state_was_fitted_on_these_results():
    h, (P, S) = M._results(), M._state(None)
    assert P["through"] == S["as_of"] == "2026-12-21" and h.day.max() <= M.STATE_DAY
    n = h.home_key.value_counts().add(h.away_key.value_counts(), fill_value=0)
    got = S["engines"]["margin"]["ngames"]
    assert set(got) == set(n.index) and all(got[k] == v for k, v in n.items())
    assert not {k for k in got if "(BP)" in k}
    return f"{len(h)} games, {len(got)} sides"


def test_nothing_finished_after_the_training_cutoff():
    """No row and no state is later than 22 December 2026, 12:00 AM AEDT (21 December, 13:00 UTC). A game without a kick-off time needs a day that was over everywhere."""
    assert M.CUTOFF == dt.datetime(2026, 12, 22, tzinfo=dt.timezone(dt.timedelta(hours=11)))
    seen = 0
    for h in (M._results(), M._results(old=True), M.SM.history(), M._part("sevens"), M._part("base")):
        for d, k in zip(h.date, h.kickoff_utc):
            if d < "2026-12-19":
                continue
            seen += 1
            if str(k) in ("", "nan"):
                assert d <= "2026-12-20", d                                            # that day was over everywhere at 12:00 UTC on the 21st
                continue
            assert re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d", str(k)), (d, k)
            assert dt.datetime.fromisoformat(str(k).replace("Z", "+00:00")) + dt.timedelta(hours=2) <= M.CUTOFF, (d, k)
    day = M.CUTOFF.date().toordinal()
    for name in ("state.json.gz", "state_sevens.json.gz", "small_state.json.gz"):
        s = json.loads(_text(name))
        s = s.get("S", s)
        assert max(max(e["last"].values()) for e in s["engines"].values()) <= day
        assert max(s.get("last_played", {"": 0}).values()) <= day and s.get("as_of", "") <= "2026-12-21"
    assert "22 Dec 2026 12:00 AM AEDT (21 Dec 13:00 UTC)" in M.KNOWN
    g = dict(T.GAMES[0], scheduled_start="2026-12-21T19:45:00+00:00")
    assert M.KNOWN in M.predict(g, T.CS)[0]["basis"]                               # starts after the cutoff: the saved state
    assert "results before 2026-12-21" in M.predict(dict(g, scheduled_start="2026-12-21T09:00:00+00:00"), T.CS)[0]["basis"]
    return f"{seen} rows of 19 to 21 December, all over before the cutoff"


def test_no_row_from_a_source_that_forbids_copying():
    """Rows added on 23 December 2026 come from Wikipedia only. The Flashscore rows of sevens were in the owner's table before that day."""
    x = M._results()
    new = x[~x.source_ref.isin(M._results(old=True).source_ref)]
    assert len(new) == 1103 and new.source_ref.str.contains("wiki").all()
    assert not M.SM.history()[["source", "source_ref", "source_url"]].apply(lambda c: c.str.contains("flashscore|fs_event|livesport|espn", case=False)).any().any()
    assert not x[x.lane == "15s"].source_ref.str.contains("flashscore|fs_event", case=False).any()
    for name in ("free_params.json", "names.json", "settings.json", "small_params.json", "corrections.json"):
        with open(os.path.join(M.HERE, "params", name), encoding="utf8") as f:
            assert "flashscore" not in f.read().lower(), name


def test_no_game_twice():
    h = M._results()
    k = h[h.lane == "15s"]
    twice = k[k.duplicated(["date", "home_key", "away_key"], keep=False)]
    assert not len(twice), twice[["date", "home", "away"]]
    return f"{len(k)} fifteen-a-side games"


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            print("ok", k, f() or "", flush=True)
            n += 1
    print(n, "checks passed")
