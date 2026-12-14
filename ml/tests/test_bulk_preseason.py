"""Offline tests for the preseason collector."""
from ml.bulk import preseason as P

PAGE = r"""
<h2>Preseason</h2><h3>Game log</h3>
<table><tr><th>Game</th><th>Date</th><th>Team</th><th>Score</th><th>Location Attendance</th><th>Spread</th></tr>
<tr><td>1</td><td>October 4</td><td>@ Miami</td><td>W 120-110</td><td>Arena 9,000</td><td>-3.5</td></tr></table>
<h2>Regular season</h2>
<table><tr><th>Game</th><th>Date</th><th>Team</th><th>Score</th></tr><tr><td>1</td><td>October 22</td><td>Boston</td><td>L 1-2</td></tr></table>
<h2>Pre-season friendlies</h2>
<div class="vevent" data-mw='{"parts":[{"template":{"target":{"wt":"Football box collapsible\n"},"params":{"date":{"wt":"19 July 2026"},"team1":{"wt":"[[Alpha F.C.|Alpha]]"},"score":{"wt":"2-1"},"team2":{"wt":"Beta"},"goals1":{"wt":"*[[A. Smith|Smith]] {{goal|16}}"}},"i":0}}]}'></div>
"""


def test_only_preseason_sections_are_read_and_price_columns_are_dropped():
    rows = P.parse_team_page(PAGE, "Basketball/NBA", "2026–27", "2026–27 Atlanta Hawks season", "u")
    table = [r for r in rows if r["opponent"]]
    assert len(table) == 1 and len(rows) == 2
    r = table[0]
    assert (r["date"], r["opponent"], r["home_away"], r["result"], r["team"]) == ("2026-10-04", "Miami", "away", "W", "Atlanta Hawks")
    assert "Spread" not in r["raw"] and "-3.5" not in r["raw"]
    box = [x for x in rows if not x["opponent"]][0]
    assert (box["date"], box["home_team"], box["away_team"], box["score_text"]) == ("2026-07-19", "Alpha", "Beta", "2-1")
    assert "Smith (goal 16)" in box["raw"]


def test_team_links_keep_team_pages_only():
    page = ('<a href="/wiki/2025%E2%80%9326_Boston_Celtics_season">x</a><a href="/wiki/2025%E2%80%9326_NBA_season">y</a>'
            '<a href="/wiki/2025%E2%80%9326_NBA_G_League_season">z</a>')
    assert P.team_links(page, "2025–26", "2025–26 NBA season") == ["2025–26 Boston Celtics season"]
    assert P.links_to('<a href="/wiki/2025%E2%80%9326_NBA_season">', "2025–26 NBA season")
