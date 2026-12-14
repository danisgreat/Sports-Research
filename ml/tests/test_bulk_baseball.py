"""Offline tests for the baseball bulk parsers (no network)."""
import gzip
import json
import struct
from collections import defaultdict

from bs4 import BeautifulSoup

from ml.bulk import baseball as B


def _out():
    out = defaultdict(list)
    out["notes"] = []
    out["lahman_seasons"] = [2024]
    return out


def test_clean_wikitext():
    assert B.clean_wt("[[Blake Treinen]] (1–0)") == "Blake Treinen (1–0)"
    assert B.clean_wt("'''Los Angeles'''") == "Los Angeles"
    assert B.clean_wt("{{convert|76|F|C}}, Clear") == "76 °F, Clear"
    assert B.clean_wt("5:11{{nbsp}}pm ([[Pacific Time Zone|PDT]])") == "5:11 pm (PDT)"


def test_linescore_template_params():
    params = {"Date": "October 25, 2024", "Time": "5:11 pm", "Location": "[[Dodger Stadium]]", "Road": "New York",
              "RoadAbr": "NYY", "Home": "Los Angeles", "HomeAbr": "LAD", "RR": "3", "RH": "10", "RE": "1", "HR": "6", "HH": "7",
              "HE": "1", "WP": "[[Blake Treinen]] (1–0)", "LP": "[[Jake Cousins]] (0–1)", "Attendance": "52,394"}
    for i, (r, h) in enumerate(zip("0000020001", "0000100104"), 1):
        params[f"R{i}"], params[f"H{i}"] = r, h
    mw = {"parts": [{"template": {"target": {"wt": "linescore"}, "params": {k: {"wt": v} for k, v in params.items()}}}]}
    html = f"<table class='wikitable' data-mw='{json.dumps(mw)}'></table>"
    out = _out()
    n = B.parse_linescores(BeautifulSoup(html, "lxml"), "Baseball/MLB", 2024, "u", "postseason", out)
    assert n == 1
    g = out["GAMES"][0]
    assert (g["home_score"], g["away_score"], g["innings"], g["extra_innings"], g["attendance"]) == (6, 3, 10, 1, "52394")
    assert g["game_id"] == "MLB-2024-10-25-NewYork-at-LosAngeles"
    assert out["TEAM_GAME_STATS"][1]["innings_line"] == "0|0|0|0|1|0|0|1|0|4"


def test_mlb_game_log_pairing_and_doubleheader():
    def page(team_rows):
        rows = "".join(f"<tr><td>{i}</td><td>{d}</td><td>{o}</td><td>{s}</td><td>W</td><td>L</td><td>—</td><td>Park</td>"
                       f"<td>1,000</td><td>1–0</td></tr>" for i, (d, o, s) in enumerate(team_rows, 1))
        return BeautifulSoup("<table class='game-log'><tr><th>2021 Game Log</th></tr><tr><td><table class='wikitable'>"
                             "<tr><th>#</th><th>Date</th><th>Opponent</th><th>Score</th><th>Win</th><th>Loss</th><th>Save</th>"
                             f"<th>Stadium</th><th>Attendance</th><th>Record</th></tr>{rows}</table></td></tr></table>", "lxml")
    nick = {"Yankees": "New York Yankees", "Red Sox": "Boston Red Sox"}
    out = _out()
    out["lahman_seasons"] = [2021]
    B.parse_mlb_team_page(page([("July 1", "Red Sox", "3–2"), ("July 1", "Red Sox", "5–6 (8)")]), 2021, "New York Yankees", "a", out, nick)
    B.parse_mlb_team_page(page([("July 1", "@ Yankees", "2–3"), ("July 1", "@ Yankees", "6–5 (8)")]), 2021, "Boston Red Sox", "b", out, nick)
    B.merge_mlb_logs(out)
    g1, g2 = sorted(out["GAMES"], key=lambda g: g["dh_game_number"])
    assert (g1["dh_game_number"], g1["home_score"], g1["away_score"], g1["perspectives"]) == (1, 3, 2, 2)
    assert (g2["scheduled_innings"], g2["innings"], g2["extra_innings"]) == (7, 8, 1)   # 2021 seven-inning doubleheader
    assert g1["score_conflict"] == 0


def _xdr_df():
    """A tiny XDR-serialised RData holding data.frame(yearID=2024L, name="A") under the name 'Teams'."""
    i = lambda v: struct.pack(">i", v)  # noqa: E731
    ch = lambda s: i(9) + i(len(s)) + s.encode()  # noqa: E731
    sym = lambda s: i(1) + ch(s)  # noqa: E731
    col1 = i(13) + i(1) + i(2024)
    col2 = i(16) + i(1) + ch("A")
    names = i(1026) + sym("names") + i(16) + i(2) + ch("yearID") + ch("name") + i(254)
    df = i(19 | (1 << 9) | (1 << 8)) + i(2) + col1 + col2 + names
    body = b"RDX2\nX\n" + i(2) + i(0) + i(0) + i(1026) + sym("Teams") + df + i(254)
    return gzip.compress(body)


def test_read_rdata_minimal_frame():
    assert B.read_rdata(_xdr_df()) == {"Teams": {"yearID": [2024], "name": ["A"]}}


def test_no_price_columns():
    for fields in (B.GAME_FIELDS, B.TEAM_GAME_FIELDS, B.BAT_FIELDS, B.PIT_FIELDS, B.TEAM_SEASON_FIELDS, B.PLAYER_FIELDS):
        assert not [f for f in fields if B.PRICE_WORDS.search(f) and f != "innings_line"]
