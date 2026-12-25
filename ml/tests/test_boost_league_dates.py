"""A rugby league game inside the saved history once crashed the model when no as-of date was given."""
from pathlib import Path

import pytest

import ml.boost as boost
from ml.one_chat_ops import contracts_for, parse_message

ASK = "Upcoming Rugby League Game: Penrith Panthers vs Brisbane Broncos, NRL,\nEstimated Game Time Start: 20 September 2026, 7:00 PM AEDT\nPanthers -5.5\nBroncos +5.5\nCombined Total: Over/Under 44.5 Points"


@pytest.mark.parametrize("route", ["base", "free"])
def test_past_game_is_answered_from_earlier_results(route):
    game = parse_message(ASK)
    rows = contracts_for(game, mark_supplied=True)
    mod = boost.model("Rugby League", route)
    with boost._folder(Path(mod.__file__).parent):
        undated = [r["p"] for r in mod.predict(dict(game), rows)]
        dated = [r["p"] for r in mod.predict(dict(game), rows, as_of="2026-09-20")]
    assert undated == pytest.approx(dated)
