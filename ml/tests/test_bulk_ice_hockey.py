"""Offline parser checks for ml.bulk.ice_hockey (no network)."""
from ml.bulk import ice_hockey as ih

HA_PAGE = [
    "Championnat de Russie 2023/24",
    "KHL : résultats, classement, play-offs.",
    "KHL",
    "1er septembre 2023",
    "CSKA Moscou - Ak Bars Kazan 2-5 (0-1,1-2,1-2)",
    "Vityaz Balashikha - Admiral Vladivostok 2-1 t.a.b. (1-0,0-0,0-1,0-0/2-1)",
    "05/09/2025 Avangard Omsk - Dinamo Minsk 5-4 t.a.b. (1-1,2-0,1-3,0-0,1-0)",
    "Quarts de finale (jeudi 23 mai 2024)",
    "Lokomotiv Yaroslavl - Traktor Chelyabinsk 3-2 a.p. (1-0,0-1,1-1,1-0)",
    "VHL",
    "Ignored - Team 9-0 (3-0,3-0,3-0)",
]

SWE_EVENTS = (
    "<title>FRÖ\xa0-\xa0VÄX\xa0\r\n (5-4)</title><h2>Frölunda HC\xa0-\xa0Växjö Lakers HC</h2>"
    "<h3>2026-09-19 15:15</h3><h3>SHL</h3><h3><b>Scandinavium</b></h3>"
    '<tr><td class="tdOdd">Shots</td><td class="tdOdd"><strong>25</strong></td><td class="tdOdd leftPad">\n (10:6:9)\n </td>'
    '<td class="tdInfoArea" rowspan="4"><div>5 - 4</div><div>\n (1-1, 2-1, 2-2)\n </div><div>Final Score</div><div>Spectators: 12044</div></td>'
    '<td class="tdOdd">Shots</td><td class="tdOdd"><strong>27</strong></td><td class="tdOdd leftPad">\n (7:10:10)\n </td></tr>'
)


def test_hockeyarchives_section_and_results():
    rows = ih.parse_hockeyarchives(HA_PAGE, 2023, "Ice Hockey/KHL", ("KHL",), ("VHL",))
    assert len(rows) == 4
    assert rows[0]["home"] == "CSKA Moscou" and rows[0]["h"] == 2 and rows[0]["a"] == 5 and rows[0]["date"] == "2023-09-01"
    assert rows[1]["ext"] == "t.a.b." and rows[1]["per"] == "1-0,0-0,0-1,0-0/2-1"
    assert rows[2]["date"] == "2025-09-05"
    assert rows[3]["stage"] == "quarts_de_finale" and rows[3]["ext"] == "a.p."


def test_swe_event_header():
    e = ih.parse_swe_events(SWE_EVENTS)
    assert (e["home_team"], e["away_team"]) == ("Frölunda HC", "Växjö Lakers HC")
    assert (e["home_score"], e["away_score"], e["attendance"]) == (5, 4, 12044)
    assert e["periods"] == [(1, 1), (2, 1), (2, 2)]
    assert e["home_Shots"] == (25, "10:6:9") and e["away_Shots"] == (27, "7:10:10")
    assert e["abbr"] == ("FRÖ", "VÄX")


def test_helpers():
    assert ih._ft_in_to_cm("6' 1\"") == 185
    assert ih._swe_person("21. Puistola, Patrik") == (21, "Patrik Puistola")
    assert ih._f("12.0") == 12 and ih._f("") == ""


def test_swedish_current_season_option_marked_live_is_read():
    from ml.bulk import ice_hockey as H
    page = ('<select><option selected="selected" value="/ScheduleAndResults/Live/20962">2026-27</option>'
            '<option value="/ScheduleAndResults/Overview/19979">2025-26</option></select>')
    assert H._swe_options(page)[0] == [("2026-27", 20962), ("2025-26", 19979)]


def test_archive_round_headings_with_several_days_give_no_date_and_copies_are_dropped():
    from ml.bulk import ice_hockey as H
    lines = ["08/09/2020 Alpha - Beta 4-3 (2-2,2-1,0-0)", "Quarts de finale (22 et 24 septembre 2020)",
             "Alpha - Beta 5-1 (1-0,2-1,2-0)", "Beta - Alpha 2-1 (1-0,0-1,1-0)",
             "08/09/2020 Alpha - Beta 4-3 (2-2,2-1,0-0)"]
    got = H.parse_hockeyarchives(lines, 2020, "x", None, None)
    assert [(g["home"], g["date"]) for g in got] == [("Alpha", "2020-09-08"), ("Alpha", ""), ("Beta", "")]
