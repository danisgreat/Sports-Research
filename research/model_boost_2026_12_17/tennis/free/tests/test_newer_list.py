"""extend.newer_list: only events after the last one held, data.py's definitions, known 21 days after the start."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]
import extend as E  # noqa: E402

COLS = ["tour", "level", "source", "src_list", "n_sources", "winner_conflict", "file", "tourney_id", "mtid", "tourney_name", "surface", "tdate", "day", "known",
        "date_kind", "year", "round", "best_of", "tb_at", "status", "complete", "pa", "pb", "name_a", "name_b", "ga", "gb", "a_won", "nsets", "n_tb", "sets_str",
        "a_rank", "b_rank", "row_id", "exact_day", "new_row", "src_new", "indoor"]


def test_rows_after_the_last_event(tmp_path):
    held = {c: ["x"] for c in COLS}
    held.update(tour=["W"], level=["ITF"], source=["sackmann"], tdate=[pd.Timestamp("2026-04-27")], day=[pd.Timestamp("2026-04-29")], known=[pd.Timestamp("2026-05-18")],
                year=[2026], best_of=[3], tb_at=[6], ga=[12], gb=[5], a_won=[1], nsets=[2], n_tb=[0], a_rank=[1.0], b_rank=[2.0], pa=["old one"], pb=["old two"], sets_str=["6-1 6-1"], row_id=[5], indoor=[np.nan], complete=[True])
    f = tmp_path / "wta_matches_qual_itf_2026.csv"
    r = lambda i, d, lv, rd, w, l, s: dict(tourney_id=i, tourney_name="W15 Town", surface="Clay", tourney_level=lv, tourney_date=d, winner_name=w, loser_name=l,  # noqa: E731, E741
                                           score=s, best_of=3, round=rd, winner_rank=300, loser_rank=400)
    pd.DataFrame([r("a", 20260427, "15", "F", "Old One", "Old Two", "6-1 6-1"), r("b", 20260504, "15", "R32", "Ann Able", "Bea Best", "7-6(4) 4-6 6-3"),
                  r("b", 20260504, "15", "QF", "Ann Able", "Cat Cole", "6-1 2-0 RET"), r("c", 20260504, "C", "Q1", "Dee Dunn", "Eve East", "6-0 6-0")]).to_csv(f, index=False)
    t, rep = E.newer_list(f, pd.DataFrame(held))
    n = t[t.row_id >= E.LIST_ID]
    assert len(n) == 3 == rep["rows_added"] and rep["complete"] == 2 and not n.pa.str.contains("old").any()
    a = n.iloc[0]
    won = ("a" if a.a_won else "b")
    assert a["p" + won] == "able ann" and a["g" + won] == 17 and a.ga + a.gb == 32 and a.n_tb == 1 and a[won + "_rank"] == 300
    assert a.known == pd.Timestamp("2026-05-25") and a.day == pd.Timestamp("2026-05-06") and a.date_kind == "TOURNEY"
    assert list(n.level) == ["ITF", "ITF", "W125Q"] and list(n.complete) == [True, False, True] and n.surface.eq("Clay").all()


def test_later_rounds_of_a_held_event_are_added_and_held_matches_are_not(tmp_path):
    """TennisMyLife's Challenger file, first read in the middle of the week; one match is held from another list at another level."""
    r = lambda rd, w, l, s: dict(tourney_id="b", tourney_name="Town", surface="Clay", tourney_level="C", tourney_date=20261214, winner_name=w, loser_name=l, score=s, best_of=3, round=rd)  # noqa: E731, E741
    held = {c: ["x", "x"] for c in COLS}
    held.update(tour=["M"] * 2, level=["CH", "T"], source=["tml", "espn"], tdate=[pd.Timestamp("2026-12-14")] * 2, day=[pd.Timestamp("2026-12-16")] * 2, year=[2026] * 2, best_of=[3] * 2,
                known=[pd.Timestamp("2027-01-04")] * 2, tb_at=[6] * 2, ga=[12] * 2, gb=[4] * 2, a_won=[1] * 2, nsets=[2] * 2, n_tb=[0] * 2, a_rank=[1.0] * 2, b_rank=[2.0] * 2, row_id=[5, 6],
                indoor=[np.nan] * 2, complete=[True] * 2, pa=["able ann", "cat cole"], pb=["bea best", "dee dunn"], sets_str=["6-2 6-2", "6-1 6-3"])
    f = tmp_path / "2026_challenger.csv"
    pd.DataFrame([r("R32", "Ann Able", "Bea Best", "6-2 6-2"), r("R32", "Dee Dunn", "Cat Cole", "6-1 6-3"), r("R16", "Ann Able", "Dee Dunn", "6-0 6-0")]).to_csv(f, index=False)
    t, rep = E.newer_list(f, pd.DataFrame(held))
    assert rep["rows_added"] == 1 and t["round"].iloc[-1] == "R16" and t.source.iloc[-1] == "tml" and t.level.iloc[-1] == "CH"


def test_a_match_held_under_another_spelling_is_left_out():
    import pandas as pd
    t = pd.DataFrame([dict(tour="M", pa="ginel masjuan pablo", pb="damien wenger", a_won=1, sets_str="6-3 6-4", tdate=pd.Timestamp("2026-12-14"), day=pd.Timestamp("2026-12-19"),
                           date_kind="TOURNEY", exact_day=None)])
    s = pd.DataFrame([dict(tour="M", w_id="name:masjuan pablo", l_id="name:damien wenger", sets_str="6-3 6-4", day=pd.Timestamp("2026-12-19")),
                      dict(tour="M", w_id="name:ginel masjuan pablo", l_id="name:damien wenger", sets_str="6-3 6-4", day=pd.Timestamp("2026-12-19")),
                      dict(tour="M", w_id="name:masjuan pablo", l_id="name:damien wenger", sets_str="6-3 6-4", day=pd.Timestamp("2026-11-19"))])
    x, n = E.unspelt(t, s, {("M", i): (i[5:],) for c in ("w_id", "l_id") for i in s[c]})
    assert n == 1 and list(x.index) == [0, 1] and x.w_id[0] == "name:ginel masjuan pablo"
