"""checks/gap_fill.py on made-up rows: corrections, dates, copies, the switch for private rows.   python -m pytest -q <this file>"""
import json
import sys
from pathlib import Path

import pytest

pd = pytest.importorskip("pandas")
pytest.importorskip("pyarrow")
np = pytest.importorskip("numpy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import gap_fill as G  # noqa: E402

DAY = pd.Timestamp


def row(i, w, l, sets="6-4 6-3", day="2024-03-10", tdate="2024-03-04", src="sackmann", mtid="M|e1", rnd="R32", level="CH", kind="TOURNEY", file="x.csv", surface="Hard", **kw):  # noqa: E741
    p = [tuple(map(int, s.split("-"))) for s in sets.split()]
    r = dict(row_id=i, tour="M", level=level, source=src, src_list=src, file=file, tourney_id=mtid[2:], mtid=mtid, tourney_name="Town", surface=surface, tdate=DAY(tdate), day=DAY(day),
             known=DAY(tdate) + pd.Timedelta(days=21) if kind == "TOURNEY" else DAY(day) + pd.Timedelta(days=1), date_kind=kind, year=int(tdate[:4]), status="OK", complete=True,
             pa=w, pb=l, name_a=w.title(), name_b=l.title(), ga=sum(x for x, _ in p), gb=sum(y for _, y in p), a_won=1, nsets=len(p),
             n_tb=sum(set(x) == {6, 7} for x in p), sets_str=sets, exact_day=day if kind == "MATCH" else None, exact_src=src if kind == "MATCH" else None, new_row=False, src_new="")
    r["round"] = rnd
    return dict(r, **kw)


def new(i, w, l, **kw):  # noqa: E741
    d = dict(dict(day="2026-10-10", tdate="2026-10-05", src="livetennis", level="ITF", kind="MATCH", mtid="M|n1", date_to=None, terms_note="t", private_only=0), **kw)
    return row(i, w, l, **d)


CORR = "kind row_id other_row_id name_now name_right certainty proof".split()


@pytest.fixture()
def build(tmp_path):
    def go(rows, added=(), bounded=(), private=(), corr=(), joins=(), dates=(), switch=True):
        b, g, o = (tmp_path / x for x in "bgo")
        for x in (b, g, o):
            x.mkdir(exist_ok=True)
        pd.DataFrame(rows).to_parquet(b / "table.parquet")
        pd.DataFrame(columns=["tour", "alias", "key", "votes", "sim", "how", "proof"]).to_csv(b / "alias.csv", index=False)
        some = [new(39_999_999, "nobody a", "nobody b", mtid="M|zz")]
        for n, q in (("new_rows", added or some), ("bounded_rows", bounded or [new(39_999_998, "nobody c", "nobody d", mtid="M|zy", kind="TOURNEY", date_to="2026-10-11")]),
                     ("umpiry_rows", private or [new(39_999_997, "nobody e", "nobody f", mtid="M|zx", src="umpiry", private_only=1)])):
            pd.DataFrame(q).to_csv(g / f"{n}.csv.gz", index=False)
        pd.DataFrame(corr, columns=CORR).to_csv(g / "corrections.csv", index=False)
        pd.DataFrame(joins, columns="tour name_1 name_2 decision private_only proof where".split()).to_csv(g / "name_joins.csv", index=False)
        pd.DataFrame(dates, columns=["mtid", "held", "right", "shift"]).to_csv(g / "event_dates.csv", index=False)
        pd.DataFrame(columns=["row_id", "other_row_id"]).to_csv(g / "more_copies.csv", index=False)
        G.main(b, g, o, private=switch)
        return pd.read_parquet(o / "table.parquet").set_index("row_id"), json.loads((o / "gap_fill.json").read_text(encoding="utf8"))
    return go


def test_the_switch_leaves_out_every_private_row_and_the_names_only_they_prove(build):
    held = [row(1, "anna long", "berta x", tdate="2025-01-06", day="2025-01-08"), row(2, "a long", "carla y", tdate="2025-02-03", day="2025-02-05")]
    j = [("M", "a long", "anna long", "JOIN", 1, "one draw", "")]
    p = [new(32_000_001, "anna long", "dora z", src="umpiry", private_only=1)]
    t, _ = build(held, private=p, joins=j)
    assert t.loc[32_000_001, "private_only"] == 1 and len(set(t.loc[[1, 2, 32_000_001], "pa"])) == 1
    t, rep = build(held, private=p, joins=j, switch=False)
    assert t.private_only.sum() == 0 and not t.source.eq("umpiry").any() and t.loc[2, "pa"] == "a long" and not rep["private_rows"]


def test_a_challenger_with_a_wrong_date_moves_and_its_second_copy_goes(build):
    f = "2024_challenger.csv"
    held = [row(1, "p a", "p b", src="tml", file=f, mtid="M|2024-77", tdate="2024-01-07", day="2024-01-09"),
            row(2, "p a", "p b", mtid="M|2024-0077", tdate="2024-03-04", day="2024-03-06"),
            row(3, "p a", "p b", mtid="M|2024-0077", tdate="2024-03-04", day="2024-03-02", rnd="Q1", sets="6-0 6-1")]
    t, rep = build(held, dates=[("M|2024-77", "2024-01-07", "2024-03-04", 57)])
    assert 2 not in t.index and 3 in t.index and t.loc[1, "day"] == DAY("2024-03-06") and t.loc[1, "known"] == DAY("2024-03-25")
    assert t.loc[1, "moved"] and not t.loc[3, "moved"] and rep["copies_under_a_wrong_date_out"] == 1


def test_retirements_and_missing_scores_are_put_right(build):
    held = [row(1, "p a", "p b", sets="6-4 0-0"), dict(row(2, "p c", "p d"), sets_str=None, status="MTB", complete=False, ga=0, gb=0, nsets=0, n_tb=0),
            dict(row(3, "p e", "p f", sets="1-6 2-6"), a_won=0)]
    c = [("retirement held as finished", 1, "", "", "RET", "PROVEN (from the score itself)", ""),
         ("score missing in the table", 2, "", "", "p c d. p d 6-3 5-7 10-6", "PROVEN (one source)", ""),
         ("winner differs between sources", 3, "", "", "p e d. p f 6-1 6-2", "PROVEN (cannot be a win)", ""),
         ("winner differs between sources", 1, "", "", "p b d. p a 6-1 6-2", "LISTED", "")]
    t, _ = build(held, corr=c)
    assert t.loc[1, "status"] == "RET" and not t.loc[1, "complete"] and t.loc[1, "a_won"] == 1
    assert (t.loc[2, "ga"], t.loc[2, "gb"], t.loc[2, "status"], t.loc[2, "complete"]) == (21, 16, "MTB", False)
    assert (t.loc[3, "a_won"], t.loc[3, "ga"], t.loc[3, "gb"]) == (1, 12, 3)


def test_bounded_rows_wait_for_the_end_of_their_span_and_cups_need_two_tour_players(build):
    held = [row(1, "t a", "t b"), row(2, "t c", "t a", day="2024-03-12")]
    b = [new(31_000_001, "t a", "t c", kind="TOURNEY", src="wikipedia", level="D", tdate="2026-09-01", day="2026-09-02", date_to="2026-09-26")]
    a = [new(31_000_002, "t a", "cup only", src="wikipedia", level="D"), new(31_000_003, "t b", "t c", src="wikipedia", level="D", mtid="M|n2")]
    t, rep = build(held, added=a, bounded=b)
    assert t.loc[31_000_001, "bounded"] and t.loc[31_000_001, "known"] == DAY("2026-09-27") and t.loc[31_000_001, "rated"]
    assert not t.loc[31_000_002, "rated"] and t.loc[31_000_003, "rated"] and rep["cup_rows_not_rated"] == 1


def test_itf_qualifying_gets_its_own_event_and_no_match_is_added_twice(build):
    held = [row(1, "t a", "t b", tdate="2026-10-05", day="2026-10-10", surface="Clay")]
    a = [new(30_000_001, "t a", "t b", day="2026-10-11"), new(30_000_002, "t a", "t c", rnd="Q1", surface=None), new(30_000_003, "t b", "t c", rnd="R32")]
    t, _ = build(held, added=a)
    assert t.surface.notna().all() and t.loc[30_000_002, "surface"] == ""
    assert 30_000_001 not in t.index and t.loc[30_000_002, "mtid"] == "M|n1-Q" and t.loc[30_000_003, "mtid"] == "M|n1"


def test_one_match_from_two_sources_is_kept_once(build):
    held = [row(1, "t a", "t b", src="tml", tdate="2024-05-06", day="2024-05-10", mtid="M|1", rnd="QF"),
            row(2, "t a", "t b", src="espn", kind="MATCH", tdate="2024-05-05", day="2024-05-09", mtid="M|2", rnd="QF"),
            row(3, "t a", "t b", src="tml", tdate="2024-05-13", day="2024-05-15", mtid="M|3"),
            row(4, "t c", "t b", src="sackmann", tdate="2024-05-06", day="2024-05-04", mtid="M|1", rnd="Q2"),
            row(5, "t c", "t b", src="tml", sets="6-1 6-1", tdate="2024-05-06", day="2024-05-05", mtid="M|1")]
    t, _ = build(held)
    assert set(t.index) & {1, 2, 3, 4, 5} == {1, 3, 4, 5}


def test_one_switch_or_one_deleted_folder_drops_the_private_rows(tmp_path, monkeypatch):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import refit
    d, more, out = tmp_path / "final", tmp_path / "final/private_umpiry", tmp_path / "out"
    more.mkdir(parents=True)
    out.mkdir()
    for n in ("alias.csv", "end.txt", "elo.json", "births.parquet", "nations.csv", "fits_D1_exact.json"):
        (d / n).write_text("shared")
    (more / "alias.csv").write_text("private")
    pd.DataFrame({"row_id": [1], "private_only": [0]}).to_parquet(d / "table.parquet")
    pd.DataFrame({"row_id": [1, 2], "private_only": [0, 1]}).to_parquet(more / "table.parquet")
    monkeypatch.setattr(refit, "OUT", out)
    n = lambda: len(pd.read_parquet(out / "table.parquet"))  # noqa: E731
    refit.table([str(d)], True)
    assert n() == 2 and (out / "alias.csv").read_text() == "private" and (out / "end.txt").read_text() == "shared"
    refit.table([str(d)], False)
    assert n() == 1 and (out / "alias.csv").read_text() == "shared"
    for p in more.iterdir():
        p.unlink()
    refit.table([str(d)], True)
    assert n() == 1
