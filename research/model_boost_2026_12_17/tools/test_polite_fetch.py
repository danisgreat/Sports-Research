"""The downloader must wait, obey robots.txt and never go back to a site that refused. No network is used."""
import importlib.util
import time
from pathlib import Path

import pytest


@pytest.fixture
def pf(tmp_path, monkeypatch):
    monkeypatch.setenv("POLITE_FETCH_HOME", str(tmp_path))
    spec = importlib.util.spec_from_file_location("polite_fetch_test", Path(__file__).with_name("polite_fetch.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.seen = []

    def raw(url, timeout=60, headers=None):
        m.seen.append((time.time(), url))
        if url.endswith("/robots.txt"):
            return 200, b"User-agent: *\nDisallow: /private\n"
        return (403, b"no") if "refuse" in url else (200, b"page")
    monkeypatch.setattr(m, "_raw", raw)
    return m


def test_waits_between_pages_and_keeps_a_copy(pf, tmp_path):
    for i in range(2):
        assert pf.get(f"https://a.test/{i}", tmp_path / f"{i}.html")[0] == 200
    times = [t for t, u in pf.seen if not u.endswith("robots.txt")]
    assert times[1] - times[0] >= 0.95
    pf.get("https://a.test/1", tmp_path / "1.html")
    assert len([u for _, u in pf.seen if u.endswith("/1")]) == 1


def test_robots_and_refusals_are_final(pf, tmp_path):
    with pytest.raises(pf.Blocked):
        pf.get("https://b.test/private/x", tmp_path / "x")
    for url in ("https://b.test/refuse", "https://b.test/other"):
        with pytest.raises(pf.Blocked):
            pf.get(url, tmp_path / "y")
    assert [u for _, u in pf.seen if not u.endswith("robots.txt")] == ["https://b.test/refuse"]
