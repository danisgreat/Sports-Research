"""Pages that only a person may open are named to the owner and never become a step a program would open."""
from ml import source_ladder as L

ROW = dict(sport="Ice Hockey", scope="NHL", field="starting goalies and line combinations", source="League line-ups",
           url="https://league.example/lineups", why="its terms ban automated reading", checked_at="2026-12-23")


def test_an_owner_page_is_offered_for_its_own_fact_and_competition_only():
    pages = lambda sport, comp, need: L.owner_pages(sport, comp, need, [ROW])  # noqa: E731
    assert pages("Ice Hockey", "NHL Regular Season", "starters") == [ROW]
    assert pages("Ice Hockey", "NHL Regular Season", "form") == [] and pages("Ice Hockey", "AHL", "starters") == []
    assert pages("Basketball", "NHL", "starters") == []


def test_the_packet_names_it_for_the_owner_and_tells_the_reader_not_to_open_it():
    text = "\n".join(L.packet_section({"starters": []}, ["starting_goalie"], owner={"starters": [ROW]}))
    assert "Only the owner may open these" in text and ROW["url"] in text and "never open them yourself" in text
    assert "Only the owner may open these" not in "\n".join(L.packet_section({"starters": []}, ["starting_goalie"]))


def test_no_committed_owner_page_is_also_a_step_or_a_feed():
    rows = L._read(L.OWNER_PAGES)
    assert rows and all(r["why"] and r["url"].startswith("https://") for r in rows)
    listed = {r["url"].rstrip("/") for r in L._read(L.SOURCES) + L._read(L.FEEDS)}
    assert not [r["url"] for r in rows if r["url"].rstrip("/") in listed]


def test_one_countrys_weather_service_comes_after_the_services_that_cover_every_ground_and_says_so():
    row = lambda scope, name: dict(sport="Weather", scope=scope, field="hourly forecast (official)", source=name, url=f"https://{name}.example/",  # noqa: E731
                                   prices_on_page="NO", retrieval="PLAIN_FETCH_OK", retrieved_at="2026-12-23")
    steps = L.ladder("Cricket", "BBL", "weather", sources=[row("United States", "national"), row("All", "worldwide")], feeds=[], paid=[])
    assert [s["source"] for s in steps] == ["worldwide", "national"]
    assert steps[1]["note"].startswith("only for a ground in United States") and not steps[0]["note"]
