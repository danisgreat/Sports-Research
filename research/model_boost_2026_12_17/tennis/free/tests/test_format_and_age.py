"""ITF qualifying (a tie-break to ten instead of a third set), old records, and which model files are served."""
import gzip
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest

FREE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FREE.parents[3]))
import ml.boost as boost  # noqa: E402


@pytest.fixture(scope="module")
def pf():
    with boost._folder(FREE):
        import predict_free
        yield predict_free


@pytest.fixture(scope="module")
def itf(pf):
    """Two men with ITF results in December 2026, taken from the saved state."""
    O, index, _, _ = pf.state(date(2026, 12, 21).toordinal())
    k = sorted((k for k, p in O.R.players.items() if k[0] == "M" and p.last >= date(2026, 12, 10).toordinal() and 40 < p.n < 200 and len(k.split()) == 2
                and all(len(w) > 2 for w in k[2:].split())), key=lambda k: O.R.players[k].gelo)
    return k[len(k) // 4][2:], k[3 * len(k) // 4][2:]


ASK = [dict(family="WINNER", side="HOME"), dict(family="WINNER", side="AWAY"), dict(family="TOTAL", side="OVER", line="19.5"), dict(family="HANDICAP", side="HOME", line="1.5")]


def go(pf, itf, comp, rnd="", when="2026-12-22"):
    return pf.predict(dict(competition=comp, round=rnd, home=itf[0], away=itf[1], scheduled_start=when, surface="Hard"), ASK)


@pytest.mark.parametrize("comp, rnd, want", [("ITF M15 Monastir", "Qualifying R2", "tie-break"), ("ITF W35 Sharm qualifying", "", "tie-break"), ("ITF W75 Pune", "Q1", "set"),
                                             ("ITF Men Monastir", "Q2", ""), ("ITF M25 Monastir", "R16", "set"), ("ATP Brisbane qualifying", "", "set")])
def test_the_format_of_a_third_set(pf, comp, rnd, want):
    t = f"{comp} {rnd}"
    assert pf.third_set(t, pf.resolve.competition(t)) == want


def test_qualifying_with_a_tie_break_gets_the_winner_only(pf, itf):
    full, short, unknown = go(pf, itf, "ITF M25 Monastir"), go(pf, itf, "ITF M25 Monastir", "Q1"), go(pf, itf, "ITF Men Monastir", "Q1")
    assert all(r["p"] is not None for r in full)
    for q in (short, unknown):
        assert q[0]["p"] + q[1]["p"] == pytest.approx(1) and q[2]["p"] is None and q[3]["p"] is None
        assert "tie-break to ten points" in q[2]["basis"] and abs(q[0]["p"] - full[0]["p"]) < .05
    assert abs(short[0]["p"] - .5) <= abs(full[0]["p"] - .5) + 1e-9       # a short decider brings the two closer
    assert any("tier of the ITF event" in m for m in unknown[0]["info_missing"])
    g = dict(competition="ITF M25 Monastir", home=itf[0], away=itf[1], scheduled_start="2026-12-22")
    assert pf.joint(g) and pf.joint(dict(g, round="Q1")) is None


def test_the_tie_break_to_ten(pf):
    a, b = np.array([.6, .62, .5, .7]), np.array([.6, .55, .7, .5])
    p = pf.tiebreak10(a, b)
    assert p[0] == pytest.approx(.5) and p[1] == pytest.approx(.6298, abs=1e-3) and np.allclose(p + pf.tiebreak10(b, a), 1)


def test_an_old_record_is_named_with_its_date(pf, itf):
    fresh, old = go(pf, itf, "ITF M25 Monastir")[0], go(pf, itf, "ITF M25 Monastir", when="2027-02-26")[0]
    assert not any("last match on file" in m for m in fresh["info_missing"])
    said = [m for m in old["info_missing"] if "last match on file" in m]
    assert len(said) == 2 and all("December 2026" in m for m in said)


def test_the_longer_record_is_used_for_a_name_with_an_initial(pf):
    index = {"M|fitriadi m rifqi": ("", 950), "M|fitriadi muhammad rifqi": ("", 940), "M|lagutin p": ("", 990), "M|lagutin pavel": ("", 990)}
    tok, n = {}, {"M|fitriadi m rifqi": 205, "M|fitriadi muhammad rifqi": 4, "M|lagutin p": 3, "M|lagutin pavel": 300}
    for k in index:
        for w in k[2:].split():
            tok.setdefault(w, []).append(k)
    pf.spellings()
    assert pf.find_player("M Rifqi Fitriadi", index, tok, "M", n.get)[0] == "M|fitriadi m rifqi"
    assert pf.find_player("Lagutin P", index, tok, "M", n.get)[0] == "M|lagutin pavel"


def test_the_shared_files_hold_no_private_row(pf):
    d = FREE / "params"
    log = json.loads((d / "free_refresh.json").read_text(encoding="utf8"))
    assert log.get("private_rows", 0) == 0 and not list(d.glob("PRIVATE*"))
    for p in d.glob("*.csv.gz"):
        with gzip.open(p, "rt", encoding="utf8") as fp:
            assert "umpiry" not in fp.read().lower(), p.name


def test_the_private_folder_is_used_only_when_it_is_there(pf, tmp_path, monkeypatch):
    import served
    monkeypatch.setattr(served, "PRIVATE", tmp_path / "params_private")
    assert served.folder() == served.SHARED
    (tmp_path / "params_private").mkdir()
    (tmp_path / "params_private/free_params.json").write_text("{}")
    assert served.folder() == tmp_path / "params_private"
