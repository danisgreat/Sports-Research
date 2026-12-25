"""Wrong match days (days.py, data.same_match), on made-up rows modelled on Fritz-Fils, Basel 2026.  python -m pytest -q <this file>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

FREE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FREE), str(FREE.parent)]
import data as D  # noqa: E402
import days as Y  # noqa: E402

RD = ["R32", "R16", "QF", "SF", "F"]


def event(name, start, players=32, played=True, source="tml", level="T", first=0, borrowed=0):
    """A small knock-out event.  played: tdate is the playing day.  borrowed: match days are held, this many days after the true day."""
    rows, left, day = [], [f"{name}{i:02d}" for i in range(players)], pd.Timestamp(start)
    for k, r in enumerate(RD[-int(np.log2(players)):]):
        nxt = []
        for a, b in zip(left[::2], left[1::2]):
            d = day + pd.Timedelta(days=k + 1)
            rows.append(dict(row_id=first + len(rows), tour="M", level=level, source=source, mtid="M|" + name, year=d.year, tourney_name=name, round=r,
                             tdate=d if played else day, date_kind="MATCH" if borrowed is not None else "TOURNEY", pa=a, pb=b, a_won=1, status="OK",
                             sets_str="6-3 6-4", day=d + pd.Timedelta(days=borrowed or 0), known=d + pd.Timedelta(days=1 + (borrowed or 0))))
            nxt.append(a)
        left = nxt
    t = pd.DataFrame(rows)
    t["exact_day"], t["exact_src"] = [x.strftime("%Y-%m-%d") if borrowed is not None else None for x in t.day], "committed_match_date"
    return t


def push(t, i, days):
    t.loc[i, "day"] += pd.Timedelta(days=days)
    t.loc[i, "known"] = t.day[i] + pd.Timedelta(days=1)
    t.loc[i, "exact_day"] = t.day[i].strftime("%Y-%m-%d")
    return t


def test_the_same_score_wins_over_the_first_retirement():
    src, win = ["tml", "tml", "espn", "espn"], ["fritz"] * 4
    rd, sk, st = [100, 106, 106, 100], ["6-2;2-0", "6-3;6-4", "6-3;6-4", "6-2;2-0"], ["RET", "OK", "OK", "RET"]
    assert D.same_match(2, [0, 1], src, win, rd, sk, st) == 1 and D.same_match(3, [0, 1], src, win, rd, sk, st) == 0
    assert D.same_match(2, [0], src, win, rd, sk, st) == 0                 # alone, a retirement still matches as before
    assert D.same_match(2, [1], src, ["fritz", "fils", "fritz", "x"], rd, sk, st) == -1


def test_a_clean_event_is_left_alone():
    for played in (True, False):
        t = event("a", "2026-10-26", played=played)
        assert not Y.wrong(t).any()
        assert Y.repair(t)[2]["wrong_day"] == 0


def test_day_of_another_meeting_is_replaced_by_the_lists_own_day():
    t = push(event("a", "2026-10-26"), 24, 6)                              # first quarter-final
    true = t.tdate[24]
    u, ch, rep = Y.repair(t)
    assert list(ch.row_id) == [24] and rep["too_late"] == 1 and rep["replaced_by_list_day"] == 1
    assert u.exact_day[24] == str(true.date()) and u.exact_src[24] == "tml_day" and u.day[24] == true and u.known[24] == true + pd.Timedelta(days=2)


def test_without_proof_the_day_is_dropped_and_known_late():
    t = push(event("a", "2026-10-26", played=False, source="sackmann", level="ITF"), 30, -9)   # the final, before the event began
    u, ch, rep = Y.repair(t)
    assert list(ch.row_id) == [30] and rep["too_early"] == 1 and rep["dropped"] == 1
    assert pd.isna(u.exact_day[30]) and u.date_kind[30] == "TOURNEY" and u.known[30] == pd.Timestamp("2026-10-26") + pd.Timedelta(days=21)


def test_lists_that_give_their_own_day_and_shifted_events_are_not_touched():
    assert not Y.wrong(push(event("a", "2026-10-26", source="flashscore"), 24, 9)).any()
    assert not Y.wrong(event("b", "2026-10-26", played=False, borrowed=7)).any()       # the whole event is listed a week early


def test_missing_day_of_an_event_with_playing_days_is_filled():
    t = event("a", "2026-10-26")
    t.loc[5:15, "exact_day"], t.loc[5:15, "date_kind"] = None, "TOURNEY"
    u, ch, rep = Y.repair(t)
    assert rep["day_added"] == 11 and rep["wrong_day"] == 0 and (pd.to_datetime(u.exact_day) == u.tdate).all()
    # nobody else has a day for this event: the list's dates are not proved, so nothing is filled
    assert Y.repair(event("a", "2026-10-26", borrowed=None))[2]["day_added"] == 0


def test_a_list_whose_dates_disagree_with_the_others_proves_nothing():
    """The women's Finals of 2021-2024: the list's own dates run through the week but are not the playing days."""
    t = event("a", "2026-10-26")
    for i in range(16):
        push(t, i, (-1) ** i * 3)
    assert Y.repair(t)[2]["replaced_by_list_day"] == 0
