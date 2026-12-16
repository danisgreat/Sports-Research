"""Offline checks for resumable historical game retrieval."""

import hashlib
import json

import pytest

from ml.bulk import audit_capture as capture
from ml.bulk import audit_tables as tables


def test_capture_reuses_receipt_and_checks_identity(tmp_path, monkeypatch):
    monkeypatch.setattr(capture, "ROOT", tmp_path)
    monkeypatch.setattr(capture, "RAW", tmp_path / "raw")
    monkeypatch.setattr(tables, "RAW", tmp_path / "raw")
    calls = []
    url = "https://example.invalid/match"

    def fetch(u, **kwargs):
        calls.append(u)
        return b"scores"

    monkeypatch.setattr(capture.access, "fetch_bytes", fetch)
    assert capture.get(url) == capture.get(url) == b"scores"
    assert calls == [url]
    assert not list(tmp_path.rglob("*.part"))
    path = next(tmp_path.glob("*.json"))
    meta = tables.receipt(path)
    assert tables.body(meta) == b"scores"
    with pytest.raises(ValueError):
        tables.body(dict(meta, bytes=0))
    path.write_text(json.dumps(dict(meta, url="changed")))
    with pytest.raises(ValueError, match="URL mismatch"):
        tables.receipt(path)


def test_recovery_skips_saved_and_deduplicates(tmp_path, monkeypatch):
    calls = []
    (tmp_path / (hashlib.sha256(b"cached").hexdigest() + ".json")).touch()
    monkeypatch.setattr(capture, "ROOT", tmp_path)
    monkeypatch.setattr(capture, "details", lambda: ["cached", "missing", "missing"])
    monkeypatch.setattr(capture, "cards", list)
    monkeypatch.setattr(capture, "get", calls.append)
    capture.recover()
    assert calls == ["missing"]


def test_korea_end_of_window_in_aedt(monkeypatch):
    rows = [
        {
            "seasonGrade": 1,
            "gameCode": "01",
            "isEnded": 1,
            "gameDate": "20261215",
            "gameEnd": end,
            "gameStart": "1800",
            "gmkey": end,
            "scoreH": 78,
            "scoreA": 80,
            "seasonName1": "2026-27",
            "seasonCategoryName": "regular",
            "tnameH": "Home",
            "tnameA": "Away",
            "tcodeH": "H",
            "tcodeA": "A",
        }
        for end in ("2159", "2200", "0000", "2169", "1", "20xx", None)
    ]
    monkeypatch.setattr(tables, "calendar", lambda: ["season"])
    monkeypatch.setattr(tables, "body", lambda meta: json.dumps(rows))
    assert [r["game_id"] for r in tables.kbl({"season": {"sha256": "test"}})] == [
        "2159"
    ]
