"""Checks of the completed results table (params/results.csv.gz, table.py) of the final refit. Run: python tests/test_table.py (from anywhere), or with pytest."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_free as X  # noqa: E402

M, T = X.M, X.M.T
R, D = T.rows(), T.load()


def test_every_row_has_a_source_and_a_date_before_the_cutoff():
    assert (R.date <= "2026-12-20").all() and R.date.str.match(r"\d{4}-\d\d-\d\d$").all() and D.day.max() <= M.STATE_DAY
    assert (R.source != "").all() and not R.source_ref.duplicated().any() and (R.home_key != R.away_key).all()
    new = R[R.part == "gap fill"]
    assert not new[["source", "source_ref", "source_url"]].apply(lambda c: c.str.contains("flashscore|livesport|espn|unproven", case=False)).any().any()
    assert not (R.fix.str.contains("replaced") & R.source.str.contains("ESPN")).any()                       # never both, and nothing of the closed row left
    assert (R[R.fix.str.contains("replaced")][["tries_home", "pens_home"]] == "").all().all()
    assert not [c for c in R.columns if any(w in c for w in ("odds", "price", "close", "line"))]
    return f"{len(R)} rows, {int(R.source.str.contains('ESPN').sum())} still from ESPN, {int(R.source.str.contains('Flashscore').sum())} from Flashscore"


def test_what_may_not_move_a_rating_is_left_out():
    """Fifteens before 1 July 1992 (other points), tour games, and bounded rows only after their last possible day."""
    assert D[D.lane.str.startswith("15s")].date.min() >= "1992-07-01" and not (D.competition == "Tour games").any()
    b = D[D.bounded]
    assert len(b) == 2308 and set(b.competition) == {"Pro D2", "Nationale", "Italy Serie A Elite", "Portugal Divisao de Honra"} and (b.day >= b.date_to.map(lambda d: M.dt.date.fromisoformat(d).toordinal())).all()
    assert (D.home_score + D.away_score > 0).all()                                                          # seven games listed 0-0 were not played
    assert not any(M._part(p).bounded.any() for p in ("base", "sevens")) and set(M.SM.history().query("bounded").competition) == {"Italy Serie A Elite", "Portugal Divisao de Honra"}


def test_corrected_facts():
    x = R.set_index("old_ref")
    for ref, score in (("espn:270559:597559", ("40", "25")), ("espn:270563:595559", ("17", "21")), ("gh_intl:1400", ("27", "18"))):
        assert (x.home_score[ref], x.away_score[ref]) == score, ref
    assert x.competition["gh_intl:1748"] == "Tests" and x.date["gh_intl:1297"] == "1991-10-12" and R.fix.str.contains("score corrected").sum() == 50
    gone = {"15s:nBiarritz", "15s:nBourgoin", "15s:e289766", "15s:nMonbautan", "15s:nAuch", "15s:nSanyo Wild Knights"}
    assert not gone & (set(R.home_key) | set(R.away_key))


def test_no_result_crosses_between_kinds_of_sides():
    """Men, women, fifteens and sevens never share a key."""
    keys = {n: set(g.home_key) | set(g.away_key) for n, g in R.groupby("lane")}
    names = list(keys)
    assert len(names) == 4 and not any(keys[a] & keys[b] for i, a in enumerate(names) for b in names[i + 1:])


def test_sevens_ground():
    s = T.sevens(D)
    s = s[s.competition != "SuperSevens"]
    at = s.neutral == 0
    assert 0.05 < at.mean() < 0.2
    g = s[at & s.competition.str.startswith("World")]
    assert all(T.host(M.L.plain(e), int(d[:4])) == h for e, d, h in zip(g.event, g.date, g.home) if "World Cup" not in e and "Commonwealth" not in e)
    return f"{int(at.sum())} of {len(s)} games with the host, listed first"


def test_the_main_model_does_not_use_this_table():
    """The refit of men's fifteens on it failed its test on 25 December 2026."""
    assert len(M._results()) == 25734 and M._results().date.max() == "2026-12-13"
    a = M.predict(dict(X.GAMES[4]), X.CS)[0]["p"]
    keep = {k: v for k, v in M._C.items() if isinstance(k, tuple) and k[0] == "part"}
    for k in keep:
        M._C.pop(k)
    assert M.predict(dict(X.GAMES[4]), X.CS)[0]["p"] == a and not [k for k in M._C if isinstance(k, tuple) and k[0] == "part"]
    M._C.update(keep)
    assert np.isfinite(a)


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            print("ok", k, f() or "", flush=True)
            n += 1
    print(n, "checks passed")
