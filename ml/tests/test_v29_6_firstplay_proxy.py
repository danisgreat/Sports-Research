"""v29.6 FIRSTPLAY-PROXY-v1: with no first-play evidence at all, a fixed-start game is timed from its scheduled start;
a supplied capture that fails still excludes the game; sports with estimated start times keep the capture rule."""
from ml import one_chat as O
from ml.tests import test_one_chat as M
from ml.tests.test_one_chat import repo  # noqa: F401  (fixture)

EMPTY = ("actual_start", "first_play_source", "first_play_capture_path", "first_play_capture_sha256", "first_play_excerpt")


def _strip_first_play(path):
    rows = O.read_csv(path)
    for r in rows:
        for f in EMPTY:
            r[f] = ""
    path.write_bytes(O.csv_bytes(O.OUTCOME_FIELDS, rows))


def test_a_game_with_no_first_play_evidence_counts_from_its_scheduled_start(repo, tmp_path):  # noqa: F811
    folder = M.build(repo, tmp_path, [M.card()])          # sealed 07:00Z, scheduled 08:00Z
    outcomes = M.outcomes(repo, tmp_path / "cap", ["CHAT1-G0001"])
    _strip_first_play(outcomes)
    M.commit_all(repo)
    result = M.run(repo, tmp_path, [folder], [outcomes], "proxy")
    cover = O.read_csv(repo / O.SCORES / "proxy/COVERAGE.csv")
    assert cover[0]["eligible"] == "Y" and cover[0]["timing"] == O.ELIGIBLE
    assert result["games_in_sequence"] == 1 and result["games_first_play_scheduled_proxy"] == 1


def test_a_seal_after_the_scheduled_start_is_not_rescued_by_the_proxy(repo, tmp_path):  # noqa: F811
    folder = M.build(repo, tmp_path, [M.card()], at="2026-11-20T08:05:00Z")
    outcomes = M.outcomes(repo, tmp_path / "cap", ["CHAT1-G0001"])
    _strip_first_play(outcomes)
    M.commit_all(repo)
    M.run(repo, tmp_path, [folder], [outcomes], "late")
    cover = O.read_csv(repo / O.SCORES / "late/COVERAGE.csv")
    assert cover[0]["eligible"] == "" and cover[0]["exclusion"] in ("SEALED_AFTER_START", "POST_START")


def test_the_proxy_is_the_earlier_of_the_card_and_registered_start():
    card = dict(scheduled_start="2026-11-29T11:37:00+11:00")
    assert O.scheduled_proxy(card, "2026-11-29T00:30:00Z") == "2026-11-29T00:30:00+00:00"
    assert O.scheduled_proxy(card, "") == "2026-11-29T00:37:00+00:00"
    assert "Tennis" not in O.FIRSTPLAY_PROXY_SPORTS


def test_evidence_on_a_late_settled_row_still_blocks_the_proxy(repo, tmp_path):  # noqa: F811
    folder = M.build(repo, tmp_path, [M.card()])
    outcomes = M.outcomes(repo, tmp_path / "cap", ["CHAT1-G0001"])
    _strip_first_play(outcomes)
    rows = O.read_csv(outcomes)
    # One row settled after the 14-day deadline carries a first-play capture that fails verification.
    rows[-1].update(settled_at="2026-12-20T00:00:00+00:00", first_play_source=M.R, first_play_capture_path="missing.html",
                    first_play_capture_sha256="0" * 64, first_play_excerpt="actual first play")
    outcomes.write_bytes(O.csv_bytes(O.OUTCOME_FIELDS, rows))
    M.commit_all(repo)
    result = M.run(repo, tmp_path, [folder], [outcomes], "late-evidence", as_of="2026-12-10T00:00:00+00:00")
    cover = O.read_csv(repo / O.SCORES / "late-evidence/COVERAGE.csv")
    assert cover[0]["eligible"] == "" and result["games_first_play_scheduled_proxy"] == 0
