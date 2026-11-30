"""v29.9: SEAL-COND-v1 (conditional sealing without a live-status page) and AUTO-DISPOSE-v1."""
from datetime import datetime, timezone
from types import SimpleNamespace

from ml import one_chat as O
from ml.tests.test_one_chat import card


def problems_of(text, key="CHAT1-G0001"):
    meta, picks, facts = O.parse(O.BLOCK.search(text)["body"])
    return O.check(meta, picks, facts, key)[0]


def test_none_found_is_sealable_only_when_research_ended_before_the_scheduled_start():
    # START is 08:00Z; the default research ends 06:30Z.
    assert not any("not_started" in p for p in problems_of(card(not_started_source="NONE_FOUND")))
    late = card(not_started_source="NONE_FOUND", start="2026-11-20T06:00:00+00:00")
    assert any("NONE_FOUND" in p and "before scheduled_start" in p for p in problems_of(late))
    assert any("not_started_source must be" in p for p in problems_of(card(not_started_source="nothing found")))


def test_a_conditional_card_is_timed_from_the_scheduled_start_even_if_play_began_later():
    c = dict(research_start_at="2026-11-20T05:05:00+00:00", not_started_observed_at="2026-11-20T06:25:00+00:00",
             research_end_at="2026-11-20T06:30:00+00:00", facts_last_observed_at="", outcome_exposure="NONE",
             scheduled_start="2026-11-20T08:00:00+00:00", not_started_source="NONE_FOUND")
    seal = dict(seal="SEALED", seal_time="2026-11-20T08:05:00+00:00", seal_basis="SERVER_PUSH_TIME")
    # a captured actual start of 08:30 does not rescue a seal after the scheduled 08:00
    assert O.timing_label(c, "2026-11-20T08:30:00+00:00", seal) == "SEALED_AFTER_START"
    assert O.timing_label(c, "2026-11-20T08:30:00+00:00", dict(seal, seal_time="2026-11-20T07:55:00+00:00")) == O.ELIGIBLE
    assert O.timing_label(dict(c, not_started_source="https://example.org/live"), "2026-11-20T08:30:00+00:00", seal) == O.ELIGIBLE


def test_overdue_requests_are_found_with_the_drop_branch_reason(monkeypatch, tmp_path):
    repo = SimpleNamespace(
        requests=[dict(card_key=k, scheduled_start=s) for k, s in (
            ("M-G0001", "2026-11-30T00:00:00+00:00"), ("M-G0002", "2026-11-30T00:00:00+00:00"),
            ("M-G0003", "2026-11-30T00:00:00+00:00"), ("M-G0004", "2026-11-30T00:00:00+00:00"),
            ("M-G0005", "2026-12-01T10:00:00+00:00"))],
        seals=[dict(card_key="M-G0004")], dispositions=[dict(card_key="M-G0003")])
    monkeypatch.setattr(O, "Repo", lambda root: repo)
    listing = "drops/cards/M-G0001.md\ndrops/check/M-G0002.md\n"
    monkeypatch.setattr(O, "_git", lambda root, *a, **k: SimpleNamespace(stdout=listing if "ls-tree" in a else ""))
    rows = O.overdue_requests(tmp_path, now=datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc), grace_hours=6)
    # sealed (G0004), already disposed (G0003) and not yet due (G0005) are left alone
    assert [r["card_key"] for r in rows] == ["M-G0001", "M-G0002"]
    assert "never sealed" in rows[0]["reason"] and "check draft" in rows[1]["reason"]
    published = []
    monkeypatch.setattr(O, "request_disposition", lambda *a: published.append(a) or "sha")
    O.auto_dispose(tmp_path, publish=True, now=datetime(2026, 12, 1, tzinfo=timezone.utc), log=lambda *_: None)
    assert [a[0] for a in published] == ["M-G0001", "M-G0002"] and all(a[1] == "NO_FORECAST" for a in published)


def test_kit_verify_cards_reproduces_a_real_sealed_receipt_and_reports_missing_ones(tmp_path):
    from pathlib import Path
    from ml.kit import cli as KC
    root = Path(__file__).resolve().parents[2] / "archive/settled_minis_2026-11-29/MINI202611257E4F4FBD/sealed"
    cards = {"MINI202611257E4F4FBD-G0007": (root / "MINI202611257E4F4FBD-G0007.md").read_text(encoding="utf-8"),
             "NO-RECEIPT": "# card without a kit run\n"}
    rows = KC.verify_cards(tmp_path, cards)
    assert {r["card_key"]: r["verdict"] for r in rows} == {"MINI202611257E4F4FBD-G0007": "REPRODUCED", "NO-RECEIPT": "NO_RECEIPT"}
    assert (tmp_path / "KIT_VERIFICATION.csv").exists()


def test_baseline_compare_resolves_card_team_names_without_guessing():
    from ml import baseline_compare as B
    assert B.team("POR Trail Blazers", "NBA") == "Portland Trail Blazers"
    assert B.team("NY Knicks", "NBA") == "New York Knicks" and B.team("PHI 76ers", "NBA") == "Philadelphia 76ers"
    assert B.team("TB Lightning", "NHL") == "TBL" and B.team("MTL Candiens", "NHL") == "MTL"
    assert B.team("Washington State", "NBA") is None
    assert B.league_of(dict(sport="Basketball", competition="NBA Cup")) == "NBA"
    assert B.league_of(dict(sport="Basketball", competition="NCAAB")) is None


def test_baseline_dates_are_us_eastern_so_a_game_never_sees_its_own_result():
    from ml import baseline_compare as B
    # 11:00 AEDT on 19 Nov is 19:00 EST on 18 Nov: the store files the game under 18 Nov, so the cutoff must be 18 Nov.
    assert B.eastern_date("2026-11-19T11:00:00+11:00") == "2026-11-18"
    assert B.eastern_date("2026-11-29T00:30:00+00:00") == "2026-11-28"
