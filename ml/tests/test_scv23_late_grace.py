"""SCV v23 LATE-GRACE-v1 (owner order 5 December 2026), widened to 30 minutes by LATE-GRACE-v2 (17 December 2026): research and the seal may run up to 30 minutes past the scheduled
start as a normal thing. A game timed from its scheduled start counts when the card's not-started page was read at or
after that start and everything, the seal included, falls inside the window. A supplied first play still governs, and
a NONE_FOUND card keeps the scheduled start."""
from ml import drop_seal as D
from ml import one_chat as O
from ml.tests import test_one_chat as M
from ml.tests.test_one_chat import repo  # noqa: F401  (fixture)
from ml.tests.test_v29_6_firstplay_proxy import _strip_first_play

# Scheduled 08:00Z. The research passes the listed time; the not-started page is read again at 08:06Z.
LATE = dict(research_end_at="2026-11-20T08:08:00+00:00", not_started_observed_at="2026-11-20T08:06:00+00:00")


def _score(repo, tmp_path, card, sealed_at, name, *, start=M.START, strip=True):  # noqa: F811
    folder = M.build(repo, tmp_path, [card], at=sealed_at)
    outcomes = M.outcomes(repo, tmp_path / "cap", ["CHAT1-G0001"], start=start)
    if strip:
        _strip_first_play(outcomes)
    M.commit_all(repo)
    result = M.run(repo, tmp_path, [folder], [outcomes], name)
    return result, O.read_csv(repo / O.SCORES / name / "COVERAGE.csv")[0]


def test_research_and_a_seal_inside_the_window_count_as_normal(repo, tmp_path):  # noqa: F811
    result, cover = _score(repo, tmp_path, M.card(**LATE), "2026-11-20T08:10:00Z", "grace")
    assert cover["eligible"] == "Y" and cover["timing"] == O.ELIGIBLE
    assert result["games_in_sequence"] == 1
    assert result["games_first_play_scheduled_proxy"] == 1 and result["games_first_play_late_grace"] == 1


def test_a_seal_at_or_past_the_window_end_does_not_count(repo, tmp_path):  # noqa: F811
    # LATE-GRACE-v2 (17 December 2026): the window is 30 minutes.
    result, cover = _score(repo, tmp_path, M.card(**LATE), "2026-11-20T08:30:00Z", "past")
    assert cover["eligible"] == "" and cover["exclusion"] == "SEALED_AFTER_START"
    assert result["games_first_play_late_grace"] == 0


def test_a_seal_between_fifteen_and_thirty_minutes_now_counts(repo, tmp_path):  # noqa: F811
    result, cover = _score(repo, tmp_path, M.card(**LATE), "2026-11-20T08:20:00Z", "v2")
    assert cover["eligible"] == "Y" and result["games_first_play_late_grace"] == 1


def test_without_a_not_started_page_read_after_the_listed_time_the_scheduled_start_stands(repo, tmp_path):  # noqa: F811
    # The research runs to 08:08Z but the only not-started observation is from 07:50Z: nothing shows the game was late.
    card = M.card(research_end_at="2026-11-20T08:08:00+00:00", not_started_observed_at="2026-11-20T07:50:00+00:00")
    result, cover = _score(repo, tmp_path, card, "2026-11-20T08:10:00Z", "unseen")
    assert cover["eligible"] == "" and cover["exclusion"] == "POST_START"
    assert result["games_first_play_late_grace"] == 0


def test_a_card_finished_before_the_scheduled_start_is_timed_as_before(repo, tmp_path):  # noqa: F811
    result, cover = _score(repo, tmp_path, M.card(), "2026-11-20T07:00:00Z", "early")
    assert cover["eligible"] == "Y"
    assert result["games_first_play_scheduled_proxy"] == 1 and result["games_first_play_late_grace"] == 0


def test_a_supplied_first_play_still_governs_inside_the_window(repo, tmp_path):  # noqa: F811
    # Settlement captured the first play at 08:04Z: a seal at 08:10Z came after play began, window or not.
    _, early = _score(repo, tmp_path, M.card(**LATE), "2026-11-20T08:10:00Z", "captured-early",
                      start="2026-11-20T08:04:00+00:00", strip=False)
    assert early["eligible"] == "" and early["exclusion"] in ("POST_START", "SEALED_AFTER_START")


def test_a_captured_late_first_play_counts_as_it_always_did(repo, tmp_path):  # noqa: F811
    result, cover = _score(repo, tmp_path, M.card(**LATE), "2026-11-20T08:10:00Z", "captured-late",
                           start="2026-11-20T08:14:00+00:00", strip=False)
    assert cover["eligible"] == "Y" and result["games_first_play_late_grace"] == 0


def test_the_window_is_thirty_minutes_and_a_none_found_card_never_gets_it():
    proxy = "2026-11-20T08:00:00+00:00"
    seen = dict(not_started_source="https://example.org/fixture/1", not_started_observed_at="2026-11-20T08:00:00+00:00")
    assert O.START_GRACE_MINUTES == 30
    assert O.late_grace(seen, proxy) == "2026-11-20T08:30:00+00:00"
    assert O.late_grace(dict(seen, not_started_observed_at="2026-11-20T07:59:59+00:00"), proxy) == ""
    assert O.late_grace(dict(seen, not_started_source="NONE_FOUND"), proxy) == ""
    assert O.late_grace(dict(not_started_source="https://example.org/fixture/1"), proxy) == ""
    # SEAL-COND-v1 is unchanged: a NONE_FOUND card whose research passes the scheduled start is still refused.
    text = M.card(not_started_source="NONE_FOUND", **LATE)
    problems = next(iter(O.card_blocks(text)))[5]
    assert any("NONE_FOUND" in p and "before" in p for p in problems)


def test_the_seal_note_names_the_window_and_the_packet_tells_the_chat():
    inside = D._margin("2026-11-20T11:15:24Z", "2026-11-20T22:10:00+11:00")
    assert inside.startswith("5 min after the scheduled start; normal for a late start") and "LATE-GRACE-v2" in inside
    outside = D._margin("2026-11-20T11:40:00Z", "2026-11-20T22:10:00+11:00")
    assert outside.startswith("30 min after the scheduled start") and "LATE-GRACE-v2" not in outside
