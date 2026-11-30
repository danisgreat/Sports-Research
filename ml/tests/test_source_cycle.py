"""SRC-CYCLE-v2: every listed source is asked live; a refusal or a miss moves on to the next; every answer is logged."""
from ml import source_cycle as C

ANSWERS = {"https://blocked.example/a": "BLOCKED_FOR_AI", "https://unknown.example/a": "RULES_UNKNOWN",
           "https://down.example/a": "ALLOWED", "https://nofield.example/a": "ALLOWED", "https://good.example/a": "ALLOWED",
           "https://second.example/a": "NO_RULES_FILE"}
PAGES = {"https://nofield.example/a": b"final 3-0", "https://good.example/a": b"End of over 6 (5 runs) 34/2",
         "https://second.example/a": b"End of over 6: 34/2"}
fetched = []


def audit(url):
    return {"status": ANSWERS[url], "agents_blocked": "ClaudeBot" if "blocked" in url else "", "robots_http": "403"}


def fetch(url):
    fetched.append(url)
    if url not in PAGES:
        raise OSError("timed out")
    return PAGES[url]


def test_it_asks_every_site_and_cycles_past_refusals_failures_and_misses(tmp_path):
    fetched.clear()
    attempts = C.cycle(list(ANSWERS), tmp_path, find=r"End of over 6", audit=audit, fetch=fetch)
    assert [a["outcome"] for a in attempts] == ["REFUSED_BY_SITE", "REFUSED_BY_SITE", "FETCH_FAILED", "FIELD_NOT_FOUND", "FOUND"]
    # a refusing site is asked, never fetched; the cycle stops at the first page holding the field
    assert "https://blocked.example/a" not in fetched and "https://second.example/a" not in fetched
    assert (tmp_path / attempts[-1]["capture"]).read_bytes() == PAGES["https://good.example/a"]
    assert len((tmp_path / "ATTEMPTS.csv").read_text(encoding="utf-8").strip().splitlines()) == 1 + 5


def test_all_keeps_going_for_a_second_lineage_and_exhaustion_is_reported(tmp_path):
    attempts = C.cycle(list(ANSWERS), tmp_path, find=r"End of over 6", keep_going=True, audit=audit, fetch=fetch)
    assert [a["outcome"] for a in attempts].count("FOUND") == 2
    none = C.cycle(["https://blocked.example/a", "https://nofield.example/a"], tmp_path / "x", find="over 6", audit=audit, fetch=fetch)
    assert none[-1]["outcome"] == "EXHAUSTED"


def test_a_rerun_into_the_same_folder_never_overwrites_an_earlier_capture(tmp_path):
    first = C.cycle(["https://good.example/a"], tmp_path, find="over 6", audit=audit, fetch=fetch)[-1]
    PAGES["https://good.example/a"] = b"End of over 6 (5 runs) 34/2 (page edited later)"
    try:
        second = C.cycle(["https://good.example/a"], tmp_path, find="over 6", audit=audit, fetch=fetch)[-1]
    finally:
        PAGES["https://good.example/a"] = b"End of over 6 (5 runs) 34/2"
    assert first["capture"] != second["capture"]
    import hashlib
    assert hashlib.sha256((tmp_path / first["capture"]).read_bytes()).hexdigest() == first["sha256"]


def test_exhaustion_is_a_failing_exit_code_through_the_cli(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setattr(C, "cycle", lambda *a, **k: [dict(outcome="EXHAUSTED", site_answer="", url="", capture="", detail="")])
    with pytest.raises(SystemExit) as raised:
        C.main(["--out", str(tmp_path), "--url", "https://blocked.example/a"])
    assert raised.value.code == 1
