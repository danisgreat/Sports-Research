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
