"""One key per player, each match once (identity.py, extend.py), on made-up rows.  python -m pytest -q <this file>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

FREE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FREE), str(FREE.parent), str(FREE.parent / "improve_data")]
import extend as E  # noqa: E402
import identity as I  # noqa: E402


def row(i, w, l, sets, day, source="tml", ev="e1", kind="TOURNEY", status="OK", complete=True, stats=True, exact=None, tour="M"):  # noqa: E741
    s = [tuple(map(int, x.split("-"))) for x in sets.split()]
    return dict(row_id=i, tour=tour, level="CH", source=source, src_list=source, n_sources=1, winner_conflict=False, file="f", tourney_id=ev,
                mtid=f"{tour}|{ev}", tourney_name="X", surface="Hard", tdate=pd.Timestamp(day), day=pd.Timestamp(day), known=pd.Timestamp(day),
                date_kind=kind, year=2026, round="R32", best_of=3, tb_at=6, status=status, complete=complete, pa=w, pb=l, name_a=w, name_b=l,
                ga=sum(a for a, _ in s), gb=sum(b for _, b in s), a_won=1, nsets=len(s), n_tb=0, sets_str=sets, a_svpt=70.0 if stats else np.nan,
                exact_day=exact, exact_src="espn" if exact else "", new_row=False, src_new="")


def frame(*rows):
    return pd.DataFrame(list(rows))


def two_lists(n=4):
    """The same n matches of one player in two lists, spelt differently in each."""
    out = []
    for i in range(n):
        out += [row(2 * i, "kwon soonwoo", f"opponent {chr(97 + i)}", f"6-{i} 6-1", f"2026-03-{1 + 7 * i:02d}", "tml", f"t{i}"),
                row(2 * i + 1, "kwon soon woo", f"opponent {chr(97 + i)}", f"6-{i} 6-1", f"2026-03-{1 + 7 * i:02d}", "sackmann", f"s{i}", stats=False)]
    return out


def test_two_spellings_become_one_player_and_one_match():
    t = frame(*two_lists(), row(90, "kwon soon woo", "somebody else", "6-0 6-0", "2024-05-01", "sackmann", "s9"))
    u, al, rep, _ = I.one_key(t)
    assert len(u) == 5 and rep["names_merged"] == 1 and rep["repeats_dropped"] == 4
    assert len(set(u.pa)) == 1 and set(u.source[:4]) <= {"tml", "sackmann"} and u.a_svpt.notna().sum() == 5
    assert set(I.mapping(al)) | set(I.mapping(al).values()) == {"M|kwon soonwoo", "M|kwon soon woo"}


def test_brothers_stay_two_people():
    met = two_lists() + [row(91, "kwon soonwoo", "kwon soon woo", "6-3 6-3", "2025-02-01")]
    assert I.one_key(frame(*met))[2]["names_merged"] == 0
    same_event = two_lists() + [row(92, "kwon soon woo", "third man", "6-3 6-3", "2026-03-01", "tml", "t0")]
    assert I.one_key(frame(*same_event))[2]["names_merged"] == 0


def test_chance_does_not_merge():
    """Two different men beat the same opponent by the same score a week apart: one shared score and unlike names."""
    t = frame(row(1, "aaron able", "carl cook", "6-3 6-3", "2026-03-01"), row(2, "zed zulu", "carl cook", "6-3 6-3", "2026-03-08", "sackmann", "s1"))
    u, al, *_ = I.one_key(t)
    assert len(u) == 2 and not len(al)


def test_men_and_women_are_never_joined():
    r = two_lists()
    for x in r[1::2]:
        x["tour"] = "W"
    u, al, *_ = I.one_key(frame(*r))
    assert len(u) == 8 and not len(al)


def test_a_repeat_gives_its_exact_date_to_the_kept_row():
    t = frame(row(1, "aaron able", "carl cook", "6-3 6-3", "2026-03-01"),
              row(2, "aaron able", "carl cook", "6-3 6-3", "2026-03-04", "espn", "f", "MATCH", stats=False, exact="2026-03-04"))
    u, rep = I.drop_repeats(t)
    assert len(u) == 1 and u.row_id[0] == 1 and u.exact_day[0] == "2026-03-04" and rep["exact_days_gained"] == 1


def test_a_second_meeting_is_kept():
    """Qualifying and main draw of the same week: another score, both finished, so two matches."""
    t = frame(row(1, "aaron able", "carl cook", "6-3 6-3", "2026-03-01"), row(2, "aaron able", "carl cook", "7-5 6-3", "2026-03-04", "sackmann", "s"))
    assert len(I.drop_repeats(t)[0]) == 2
    broken = frame(row(1, "aaron able", "carl cook", "7-5 6-3", "2026-03-01"),
                   row(2, "aaron able", "carl cook", "7-5 5-3", "2026-03-04", "espn", "s", complete=False, stats=False))
    assert list(I.drop_repeats(broken)[0].row_id) == [1]


def test_flashscore_rows_are_no_evidence_for_a_name():
    r = two_lists()
    for x in r[1::2]:
        x["source"] = "flashscore"
    u, al, *_ = I.one_key(frame(*r))
    assert len(u) == 8 and not len(al)


def fs(i, w, l, sets, day, status="OK", tour="M"):  # noqa: E741
    """w, l: (id, name on the site, guess of the old mapping)"""
    s = [tuple(map(int, x.split("-"))) for x in sets.split()]
    return dict(event_id=f"ev{i}", tour=tour, level="ITF", w_id=w[0], l_id=l[0], w_norm=w[1], l_norm=l[1], w_key=w[2], l_key=l[2], w_disp="", l_disp="",
                day=pd.Timestamp(day), tdate=pd.Timestamp(day), sets_str=sets, status=status, complete=status == "OK", row_id=-1, dup_of=-1, after_cut=True,
                gw=sum(a for a, _ in s), gl=sum(b for _, b in s), nsets=len(s), n_tb=0, file="p", tourney_id="fs", tourney_name="X", surface="Clay",
                round="R32", best_of=3, tb_at=6, indoor_fs=np.nan)


def test_extension_adds_only_what_is_missing():
    t = frame(row(1, "aaron able", "carl cook", "6-3 6-3", "2026-03-02"), row(2, "dan dee", "eve early", "6-4 6-4", "2026-03-02"))
    p = {n: (n, n, n) for n in ("aaron able", "carl cook", "dan dee", "eve early", "new man", "dan de")}
    s = pd.DataFrame([fs(1, p["aaron able"], p["carl cook"], "6-3 6-3", "2026-03-04"), fs(2, p["new man"], p["carl cook"], "7-6 6-2", "2026-03-05"),
                      fs(3, p["dan de"], p["eve early"], "6-4 6-4", "2026-03-04"), fs(4, p["carl cook"], p["aaron able"], "3-6 3-6", "2026-03-04")])
    u, rep, _ = E.add(t, s, {("M", n): (n,) for n in p})
    assert rep == {"held": 1, "possible second spelling": 1, "other winner": 1, "added": 1} and len(u) == 3
    n = u.iloc[-1]
    assert {n.pa, n.pb} == {"new man", "carl cook"} and n.known == n.day + pd.Timedelta(days=1) and n.row_id >= E.NEW_ID1


TIE = """{{FedCupbox3
|team1=KOR
|team2=DEN
|venue=Somewhere (indoor)<ref>x</ref>
|date=9 April 2024
|surface=Clay
|R1={{ TennisMatch3 |T1P1=[[Kim Da-bin (tennis)|Kim Da-bin]] |7 |6 |  |T2P1=[[Anna Bjørnestad]] |6.035 |4 | }}
|R2={{ TennisMatch3 |T1P1=[[Ku Yeon-woo]] |3 |6 |2 |T2P1=[[Lulu Sun]] |6 |4 |6 }}
|R3={{ TennisMatch3 |T1P1=[[A B]] |T1P2=[[C D]] |6 |6 | |T2P1=[[E F]] |T2P2=[[G H]] |1 |1 | }}
|R4={{ TennisMatch3 |T1P1=[[Ku Yeon-woo]] |6 |3 | |T2P1=[[Lulu Sun]] |4 |1r | }}
}}"""


def test_team_ties_are_read_without_doubles_and_unfinished_rubbers(tmp_path):
    (tmp_path / "2024_Billie_Jean_King_Cup_Zone.txt").write_text(TIE, encoding="utf8")
    d, left = E.ties(tmp_path, {"dabin kim"})
    assert left == {"doubles": 1, "unfinished or unreadable score": 1} and len(d) == 2
    a, b = d.iloc[0], d.iloc[1]
    assert (a.w_id, a.l_id, a.sets_str, a.gw, a.gl, a.n_tb) == ("name:dabin kim", "name:anna bjornestad", "7-6 6-4", 13, 10, 1)
    assert (b.w_disp, b.sets_str, str(b.day.date()), b.surface, b.indoor_fs, b.level) == ("Lulu Sun", "6-3 4-6 6-2", "2024-04-09", "Clay", 1.0, "D")


def test_added_ties_keep_their_source_and_are_not_added_twice(tmp_path):
    (tmp_path / "2024_Billie_Jean_King_Cup_Zone.txt").write_text(TIE, encoding="utf8")
    d, _ = E.ties(tmp_path)
    t = frame(row(1, "someone", "other", "6-1 6-1", "2024-04-08", tour="W"))
    fk = {("W", i): (i[5:],) for c in ("w_id", "l_id") for i in d[c]}
    u, rep, _ = E.add(t, d, fk)
    assert rep["added"] == 2 and set(u.source[1:]) == {"wiki"} and set(u.level[1:]) == {"D"} and set(u.exact_day[1:]) == {"2024-04-09"}
    assert E.add(u, d, fk)[1] == {"held": 2, "added": 0}


# ---- a merge of two unlike names needs proof beyond shared matches
def unlike(a="milan welte", b="alexandre aubriot", n=4, tour="M", lists=("tml", "sackmann")):
    """The same n matches in two lists, under two names that are not alike; b also has two matches of its own."""
    out = []
    for i in range(n):
        out += [row(2 * i, a, f"opponent {chr(97 + i)}", f"6-{i} 6-1", f"2026-03-{1 + 7 * i:02d}", lists[0], f"t{i}", tour=tour),
                row(2 * i + 1, b, f"opponent {chr(97 + i)}", f"6-{i} 6-1", f"2026-03-{1 + 7 * i:02d}", lists[1], f"s{i}", stats=False, tour=tour)]
    return out + [row(80 + j, b, "somebody else", "6-0 6-0", f"2024-0{5 + j}-01", "sackmann", f"s9{j}", tour=tour) for j in range(2)]


def who(**born):
    """born: name -> (birth date, ids)"""
    return pd.DataFrame({"birth": [v[0] for v in born.values()], "n": 9, "spread": 0.1, "ids": [frozenset(v[1]) for v in born.values()]},
                        index=["M|" + k.replace("_", " ") for k in born])


def test_shared_matches_alone_do_not_join_unlike_names():
    u, al, rep, g = I.one_key(frame(*unlike()))
    assert not len(al) and g.like.sum() == 1 and not g.ok.any() and set(g.proof) == {"no proof"}
    welte, aubriot = u[(u.pa == "milan welte")], u[(u.pa == "alexandre aubriot")]
    assert len(welte) == 4 and set(welte.source) == {"tml"}          # each disputed match once, under the better list's name
    assert len(aubriot) == 2 and set(aubriot.pb) == {"somebody else"}  # and the other man keeps only his own
    assert rep["settled"] == [dict(tour="M", right="milan welte", wrong="alexandre aubriot", list="sackmann", matches=6, copies_dropped=4, moved=0)]


@pytest.mark.parametrize("w, joined, why", [
    (who(milan_welte=(2001.50, ["tml M W0AN"]), alexandre_aubriot=(1999.43, ["sackmann M 208147"])), False, "different birth dates"),
    (who(milan_welte=(1999.44, ["tml M W0AN"]), alexandre_aubriot=(1999.43, ["sackmann M 208147"])), True, "same birth date"),
    (who(milan_welte=(1984.4, ["tml M V0DP"]), alexandre_aubriot=(2004.4, ["tml M V0DP"])), True, "same player id: tml M V0DP")])
def test_what_counts_as_proof(w, joined, why):
    u, al, _, g = I.one_key(frame(*unlike()), who=w)
    assert (len(al) == 1) is joined and g.proof[g.like].tolist() == [why]
    assert len(u) == 6 and (len(set(u.pa)) == 1) is joined


def test_like_names_with_different_birth_dates_stay_apart():
    """Kate Makarova (1988) and Ekaterina Makarova (1996)."""
    t = frame(*unlike("maria petrova", "marina petrova"))
    assert len(I.one_key(t)[1]) == 1
    u, al, *_ = I.one_key(t, who=who(maria_petrova=(1988.4, ["a"]), marina_petrova=(1996.2, ["b"])))
    assert not len(al) and (u.pa == "maria petrova").sum() == 4 and (u.pa == "marina petrova").sum() == 2


def test_checked_file_gives_the_rest_of_a_wrongly_named_list():
    """A list that shows another person's name: every match it gives that name up to the date goes to the right player, once."""
    c = pd.DataFrame([dict(tour="M", a="milan welte", b="alexandre aubriot", same=0, right="milan welte", wrong_list="sackmann", until="2024-05-15", proof="x")])
    u, al, rep, _ = I.one_key(frame(*unlike(n=2)), checked=c)
    assert not len(al) and sorted(u.pa) == ["alexandre aubriot"] + ["milan welte"] * 3 and rep["settled"][0]["moved"] == 1


def test_a_copy_with_another_score_is_not_counted_as_a_second_match():
    """ESPN had Kleybanova v Makarova, Dubai 2014, with a broken score and the other winner."""
    t = frame(*unlike(n=1), row(50, "milan welte", "alisa k", "6-4 6-7 6-4", "2023-02-17", "tml", "t9"),
              row(51, "alisa k", "alexandre aubriot", "4-6 7-6 3-5", "2023-02-17", "sackmann", "s8"),
              row(52, "alisa k", "alexandre aubriot", "4-6 7-6 3-5", "2023-05-17", "sackmann", "s7"))
    c = pd.DataFrame([dict(tour="M", a="milan welte", b="alexandre aubriot", same=0, right="milan welte", wrong_list="sackmann", until="2023-12-31", proof="x")])
    u, *_ = I.one_key(t, checked=c)
    assert u[(u.pa == "alisa k") | (u.pb == "alisa k")].sets_str.tolist() == ["6-4 6-7 6-4", "4-6 7-6 3-5"]


@pytest.mark.parametrize("a, b, same", [("kwon soon woo", "kwon soonwoo", True), ("de hanne van winkel", "hanne vandewinkel", True), ("cong mo ye", "mo yecong", True),
                                        ("khrystyna vozniak", "kristina voznyak", True), ("rocco savin", "roko savin", True), ("dean obrien", "brien dean o", True),
                                        ("sach t", "leonard sach tai", True), ("caroline uebelhoer", "caroline werner", False), ("allertova denisa", "denisa satralova", False),
                                        ("juan juan", "juan pablo", False), ("chatpatcharoen puriwat", "pol wattanakul", False)])
def test_words_match(a, b, same):
    assert I.words_match(a, b) is same


APART = [("W", "andrea vavassori", "lucic mirjana"), ("W", "ekaterina makarova", "kate makarova"), ("M", "milan welte", "alexandre aubriot"),
         ("W", "diatlova kateryna", "kostenko lyubov"), ("W", "anastasiya zaparyniuk", "kostenko lyubov"), ("W", "amy stevens", "fry sophia"),
         ("W", "maria mikhaylova", "maria mikhailova")]
JOINED = [("W", "denisa satralova", "allertova denisa"), ("W", "kateryna volodko", "bondarenko kateryna"), ("W", "jarmila wolfe", "gajdosova jarmila"), ("W", "jovana jovic", "jaksic jovana"),
          ("M", "pol wattanakul", "chatpatcharoen puriwat"), ("M", "singekrawee wattanakul", "chatpatcharoen puriwat"),
          ("M", "alharrasi mubarak", "mubarak shannan zayid"), ("M", "kritakara punnakrit", "bodhidatta punn")]


def test_the_served_alias_list_holds_only_proven_merges():
    al = pd.read_csv(FREE / "params/free_alias.csv.gz", keep_default_na=False)
    m = I.mapping(al)
    key = lambda tour, n: m.get(f"{tour}|{n}", f"{tour}|{n}")  # noqa: E731
    for tour, a, b in APART:
        assert key(tour, a) != key(tour, b), (a, b)
    for tour, a, b in JOINED:
        assert key(tour, a) == key(tour, b), (a, b)
    assert "W|andrea vavassori" not in m
    assert al.proof.ne("").all() and not al.proof.isin(["no proof", "different birth dates"]).any()
    unlike_names = al[[not I.words_match(a, b) for a, b in zip(al.alias, al.key)]]
    assert len(unlike_names) and unlike_names.proof.str.match("same player id: (sackmann|tml)|same birth date|checked").all()
    assert al.alias.str.contains(" ").all()                          # nobody is found by "Anna" alone


def test_a_stated_name_change_needs_one_shared_match():
    c = pd.DataFrame([dict(tour="M", a="milan welte", b="alexandre aubriot", same=1, right=np.nan, wrong_list=np.nan, until=np.nan, proof="x")])
    assert len(I.one_key(frame(*unlike(n=1)), checked=c)[1]) == 1 and not len(I.one_key(frame(*unlike(n=1)))[1])


def al_text():
    return pd.read_csv(FREE / "params/free_alias.csv.gz", keep_default_na=False).to_csv()


def test_the_checked_file_is_complete():
    c = I.checked_names()
    assert set(c.same) == {0, 1} and c.proof.str.len().gt(10).all() and c.source.str.len().gt(10).all()
    assert not c.source.str.contains("flashscore", case=False).any() and not al_text().count("lashscore")
    x = c[c.same.eq(0)]
    assert all(r.right in (r.a, r.b) and r.wrong_list in I.PRIO for r in x.itertuples())
