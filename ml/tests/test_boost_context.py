"""Only model-relevant REQ-v7 fields reach a boost predictor."""

from copy import deepcopy

import pytest

from ml.boost import FOLDER
from ml.boost.context import CHECKLIST, prepare
from ml.one_chat_ops import parse_message


def game(sport, **info):
    return {
        "sport": sport,
        "competition": "League",
        "home": "New York Yankees",
        "away": "Boston Red Sox",
        "scheduled_start": "2026-12-12T18:30:00+11:00",
        "info": info,
    }


@pytest.mark.parametrize("sport", FOLDER)
def test_private_and_market_metadata_do_not_reach_model(sport):
    original = game(sport)
    original.update(
        lines=["Close: home @ 1.95", "Notes: secret"], price=1.95, native="secret"
    )
    original["info"].update(
        {
            key: ["secret"]
            for key in (
                "price",
                "prices",
                "open",
                "opening",
                "close",
                "book",
                "bet time",
                "notes",
            )
        }
    )
    saved = deepcopy(original)
    prepared, _, used = prepare(original)
    assert original == saved
    assert set(prepared) == {"sport", "home", "away", "competition", "scheduled_start"}
    assert sport in CHECKLIST and used == []


def test_owner_request_reaches_tennis_fields():
    original = parse_message("""Upcoming Tennis Match: Alice Tubello vs Jil Teichmann, WTA Limoges,
Estimated Game Time Start: 16 November 2026, 12:00 AM AEDT
Surface: hard indoor
Round: QF
Best of: 3
Price: Under 20.5 @ 1.93
Combined Total: Over/Under 20.5 Games""")
    prepared, missing, used = prepare(original)
    assert (prepared["round"], prepared["best_of"], prepared["surface"]) == (
        "QF",
        3,
        "Hard",
    )
    assert not missing and set(used) == {"surface", "best_of", "round"}


def test_unusable_optional_info_is_missing():
    original = game(
        "Tennis", surface=["hard", "clay"], round=["Q1 @ 1.4"], **{"best of": ["7"]}
    )
    _, missing, used = prepare(original)
    assert set(missing) == {"surface", "best_of", "round"} and not used


def test_baseball_sides_and_conflicts():
    original = game(
        "Baseball",
        **{"starting pitchers": ["Red Sox = Garrett Crochet; Yankees = Gerrit Cole"]},
    )
    prepared, _, _ = prepare(original)
    assert (prepared["home_starter"], prepared["away_starter"]) == (
        "Gerrit Cole",
        "Garrett Crochet",
    )
    original["info"]["starters"] = ["Yankees = Wrong Name; Dodgers = Unexpected"]
    prepared, missing, _ = prepare(original)
    assert "home_starter" in missing and prepared["away_starter"] == "Garrett Crochet"


def test_venue_and_neutral_only_reach_supported_sports():
    for sport in ("Cricket", "Australian Rules", "Basketball"):
        prepared, _, _ = prepare(
            game(sport, venue=["Marvel Stadium (neutral)"], weather=["rain"])
        )
        assert ("venue" in prepared) == (sport != "Basketball")
        assert ("neutral" in prepared) == (sport != "Cricket")
        assert "weather" not in prepared
        if "venue" in prepared:
            assert prepared["venue"] == "Marvel Stadium"
        if "neutral" in prepared:
            assert prepared["neutral"] is True


def test_only_preseason_marker_reaches_hockey():
    original = game("Ice Hockey", goalies=["Yankees = Nobody"])
    original["lines"] = ["NHL preseason", "Secret", "Price: 2.10"]
    prepared, _, used = prepare(original)
    assert prepared["lines"] == ["preseason"] and used == ["lines"]
