"""data.py finds the archive that is there, fails clearly when none is, and never replaces stored tables by accident."""
import json
import sys
import zipfile
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data as D  # noqa: E402


def make(folder, *names):
    folder.mkdir(parents=True, exist_ok=True)
    for n in names:
        with zipfile.ZipFile(folder / n, "w") as z:
            z.writestr("README.txt", "x")
    return folder


def test_archive_takes_the_newest_dated_file(tmp_path):
    raw = make(tmp_path / "raw", "cricsheet_all_json_2026_12_16.zip", "cricsheet_all_json_2026_12_21.zip", "cricsheet_all_json_2025_12_31.zip",
               "other.zip", "cricsheet_all_json_latest.zip")
    assert D.archive(raw).name == "cricsheet_all_json_2026_12_21.zip"
    (raw / "cricsheet_all_json_2026_12_21.zip").unlink()
    assert D.archive(raw).name == "cricsheet_all_json_2026_12_16.zip"


@pytest.mark.parametrize("names", [(), ("other.zip",), None])
def test_archive_missing_is_a_clear_error(tmp_path, names):
    raw = tmp_path / "raw"
    if names is not None:
        make(raw, *names)
    with pytest.raises(FileNotFoundError) as e:
        D.archive(raw)
    assert str(raw) in str(e.value) and "cricsheet_all_json_YYYY_MM_DD.zip" in str(e.value) and "all_json.zip" in str(e.value)


def test_an_empty_file_is_not_an_archive(tmp_path):
    raw = make(tmp_path / "raw", "cricsheet_all_json_2026_12_16.zip")
    (raw / "cricsheet_all_json_2026_12_21.zip").write_bytes(b"")
    assert D.archive(raw).name == "cricsheet_all_json_2026_12_16.zip"


def test_build_reads_the_archive_and_keeps_stored_tables(tmp_path):
    over = lambda n: {"over": n, "deliveries": [{"batter": "a", "bowler": "z", "non_striker": "b", "runs": {"batter": 1, "extras": 0, "total": 1}}] * 6}
    one = {"info": {"match_type": "T20", "gender": "male", "team_type": "club", "teams": ["A", "B"], "dates": ["2026-01-01"], "overs": 20, "balls_per_over": 6,
                    "season": "2026", "event": {"name": "Indian Premier League"}, "outcome": {"winner": "A"}, "toss": {"winner": "A", "decision": "bat"},
                    "players": {"A": ["a", "b"], "B": ["y", "z"]}, "registry": {"people": {}}, "venue": "V", "city": "C"},
           "innings": [{"team": "A", "overs": [over(n) for n in range(20)]}, {"team": "B", "overs": [over(n) for n in range(19)], "target": {"overs": 20, "runs": 121}}]}
    path = tmp_path / "cricsheet_all_json_2026_01_02.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("1.json", json.dumps(one))
    df, _ = D.build(1, path, tmp_path / "out")
    assert df.total.tolist() == [120, 114] and df.comp.tolist() == ["IPL", "IPL"]
    assert json.loads((tmp_path / "out" / "receipts.json").read_text())["archive"] == path.name
    with pytest.raises(FileExistsError):
        D.build(1, path, tmp_path / "out")
    D.build(1, path, tmp_path / "out", overwrite=True)
    assert len(pd.read_parquet(tmp_path / "out" / "innings.parquet")) == 2


def test_the_real_archive_is_found():
    if not (D.PRIVATE / "raw").is_dir() or not any((D.PRIVATE / "raw").glob("*.zip")):
        pytest.skip("private archive not on this computer")
    assert zipfile.is_zipfile(D.archive())
