"""Offline tests for the season totals collector (made-up rows)."""
from ml.bulk import season_stats as S

PAGE = """
<h2>Player statistics</h2>
<table><tr><th rowspan="2">Player</th><th colspan="2">League</th><th rowspan="2">Nationality</th><th rowspan="2">Odds</th></tr>
<tr><th>Apps</th><th>Goals</th></tr>
<tr><td>A. Example*</td><td>20 (3)</td><td>5</td><td>England</td><td>2.5</td></tr>
<tr><td>Totals</td><td>20</td><td>5</td><td></td><td></td></tr></table>
<h2>Transfers</h2>
<table><tr><th>Player</th><th>Age</th><th>Fee</th></tr><tr><td>B. Mover</td><td>21</td><td>100</td></tr></table>
"""


def test_player_totals_join_stacked_headers_and_skip_prices_transfers_and_totals():
    rows = [r for t in S.tables_of(PAGE) for r in S.stat_rows(t, S.PLAYER_COL)]
    assert rows == [("A. Example", "League|Apps", "20 (3)"), ("A. Example", "League|Goals", "5")]


def test_season_labels():
    assert S.label(True, 2025) == "2025–26" and S.label(False, 2026) == "2026"
