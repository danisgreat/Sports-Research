"""SRC-LADDER-v1: live sources are listed in order, asked live, and the next one is tried when one fails."""
import csv
import json
import re

import pytest

from ml import one_chat_ops as OPS
from ml import source_ladder as L

HEAD = ("sport", "scope", "field", "source", "url", "prices_on_page", "retrieval", "retrieved_at")


def src(sport, scope, field, source, url, prices="NO", retrieval="PLAIN_FETCH_OK"):
    return dict(zip(HEAD, (sport, scope, field, source, url, prices, retrieval, "2026-11-08T23:50:21+00:00")))


SOURCES = [
    src("Ice Hockey", "NHL", "scores and box scores", "Media scores", "https://media.example/nhl/scores"),
    src("Ice Hockey", "NHL", "scores (official site)", "League scores", "https://league.example/scores"),
    src("Ice Hockey", "NHL", "referee and linesperson assignments", "Refs", "https://refs.example/"),
    src("Ice Hockey", "NHL", "starting goalies and line combinations", "Goalies", "https://goalies.example/", "YES_BLOCK"),
    src("Ice Hockey", "NHL", "OWNER_NEWS_DISCOVERY", "League previews", "https://league.example/news/previews"),
    src("Ice Hockey", "NHL", "OWNER_CLUB_INJURY_ARTICLE", "One club's injury article", "https://club.example/news/1234-injury"),
    src("Ice Hockey", "AHL", "stats (official)", "AHL", "https://ahl.example/stats"),
    src("Ice Hockey", "All", "results and stats", "Every league", "https://everyleague.example/"),
    src("News", "All", "breaking injury and team news pointers", "News search", "https://news.example/search?q=injury"),
    src("Weather", "All", "hourly forecast", "Forecast", "https://weather.example/hourly"),
    src("Basketball", "Australia NBL1", "stats (official)", "NBL1", "https://nbl1.example/"),
    src("Basketball", "Australia NBL; NBL Ignite Cup", "OWNER_AVAILABILITY_TABLE", "NBL injuries", "https://nbl.example/injuries"),
    src("Cricket", "Big Bash", "scorecards (official)", "BBL", "https://bbl.example/"),
    src("Tennis", "ATP/WTA", "results and draws", "Tennis results", "https://tennis.example/results"),
]
FEEDS = [dict(sport="Ice Hockey", competition="NHL", need="form", source="League feed", holds="the day's games",
              url="https://feed.example/v1/score/{date_us}", parser="", cost="FREE_NO_KEY", note="sporting fields only"),
         dict(sport="Baseball", competition="MLB", need="starters", source="MLB feed", holds="probable pitchers",
              url="https://mlbfeed.example/schedule?date={date_us}", parser="mlb_schedule", cost="FREE_NO_KEY", note="")]
GAME = dict(home="Toronto Maple Leafs", away="Florida Panthers", scheduled_start="2026-12-04T11:00:00+11:00")


def names(steps):
    return [s["source"] for s in steps]


def test_the_ladder_runs_from_the_official_feed_to_the_news_search():
    form = L.ladder("Ice Hockey", "NHL Regular Season", "form", game=GAME, sources=SOURCES, feeds=FEEDS)
    assert names(form) == ["League feed", "League scores", "Media scores", "Every league"]
    assert form[0]["url"] == "https://feed.example/v1/score/2026-12-03"        # the game's US Eastern date
    assert [s["step"] for s in form] == [1, 2, 3, 4] and form[0]["tier"] == "official feed"
    out = L.ladder("Ice Hockey", "NHL Regular Season", "availability", game=GAME, sources=SOURCES, feeds=FEEDS)
    # the league's own team-news page, a dated club article after it (never first), the league site, every-league, then news
    assert names(out) == ["League previews", "One club's injury article", "League scores", "News search"]
    assert "latest one" in out[1]["note"] and "Refs" not in names(out)
    starters = L.ladder("Ice Hockey", "NHL Regular Season", "starters", game=GAME, sources=SOURCES, feeds=FEEDS)
    assert names(starters)[0] == "Goalies" and "prices on the page" in starters[0]["note"] and names(starters)[-1] == "News search"
    assert "League previews" in names(starters)            # no line-up page left: team news names the line-ups


def test_the_news_search_names_the_game_and_a_shared_word_does_not_identify_a_side():
    out = L.ladder("Ice Hockey", "NHL", "availability", game=GAME, sources=SOURCES, feeds=FEEDS)
    assert out[-1]["url"] == "https://news.example/search?q=Toronto+Maple+Leafs+Florida+Panthers+injury+team+news"
    assert "starting+lineup" in L.ladder("Ice Hockey", "NHL", "starters", game=GAME, sources=SOURCES, feeds=FEEDS)[-1]["url"]
    assert L.ladder("Ice Hockey", "NHL", "availability", sources=SOURCES, feeds=FEEDS)[-1]["url"].endswith("?q=injury")   # no game: as listed
    pattern = re.compile(L.names_pattern(dict(home="RC Toulon", away="Union Bordeaux-Bègles")), re.I)
    assert pattern.search("Toulon reçoit Bordeaux") and not pattern.search("Toulon and the Rugby Union calendar")
    mets = re.compile(L.names_pattern(dict(home="New York Mets", away="Philadelphia Phillies")), re.I)
    assert mets.search("Phillies at Mets") and not mets.search("Phillies at New York Yankees")


def test_a_page_counts_only_when_a_reader_would_see_both_sides_of_the_game_together():
    game = dict(home="Toronto Maple Leafs", away="Florida Panthers")
    form, out = L.shows_game(game, "form"), L.shows_game(game, "availability")
    line = "<li>Panthers 16-9-3 at Maple Leafs 11-14-4</li>"
    hidden = "<script>teams=['Maple Leafs','Panthers']</script><nav data-teams='Maple Leafs Panthers'></nav><p>Scores load shortly.</p>"
    apart = "<p>Maple Leafs lose again.</p>" + "<p>Other news from around the league today.</p>" * 20 + "<p>Panthers sign a goalie.</p>"

    def missing(test, page, url="https://scores.example/nhl"):
        import html
        visible = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", page))))
        return test(url, page, visible)

    assert missing(form, line) == "" and "does not name both sides" in missing(form, hidden)
    assert "never together" in missing(form, apart) and missing(out, apart) == ""     # an injury list names every side
    echo = "<title>Toronto Maple Leafs Florida Panthers starting lineup - Search</title><p>No results.</p>"
    assert missing(form, echo, "https://news.example/search?q=Toronto+Maple+Leafs+Florida+Panthers+starting+lineup") != ""
    assert missing(form, '{"home": "Toronto Maple Leafs", "pad": "' + "x" * 900 + '", "away": "Florida Panthers"}') == ""   # a data feed
    assert L.shows_game(dict(home="", away="")) is None


def test_a_competition_is_matched_by_its_words_not_by_a_look_alike():
    assert L.scope_match("NBA", "NBA Regular Season") == ("COMPETITION", 1)
    assert L.scope_match("Australia NBL; NBL Ignite Cup", "Australian NBL") == ("COMPETITION", 2)
    assert L.scope_match("Australia NBL1", "Australian NBL") is None
    assert L.scope_match("Big Bash", "Weber WBBL 12") == ("COMPETITION", 2)
    assert L.scope_match("All", "anything") == ("SPORT", 0) and L.scope_match("ATP/WTA", "ATP Challenger Monastir")[0] == "COMPETITION"
    nbl = L.ladder("Basketball", "Australian NBL", "availability", sources=SOURCES, feeds=FEEDS)
    assert names(nbl) == ["NBL injuries", "News search"]
    # statistics only: with nothing listed for the competition or the sport, another competition's results site is offered, labelled
    itf = L.ladder("Tennis", "ITF W35", "form", sources=[s for s in SOURCES if s["scope"] != "ATP/WTA"] + [src("Tennis", "WTA", "results", "WTA", "https://wta.example/")], feeds=FEEDS)
    assert names(itf) == ["WTA"] and itf[0]["tier"].startswith("listed for another competition")


def test_fields_map_to_the_kind_of_source_that_holds_them():
    assert L.need_of("key_absences") == "availability" and L.need_of("starting_goalie_confirmed") == "starters"
    assert L.need_of("last10_score_for_pg") == "form" and L.need_of("rain_probability_pct") == "weather"
    assert L.need_of("adjustment_basis") is None
    plan = L.ladders("Ice Hockey", "NHL", ["key_absences", "season_games"], sources=SOURCES, feeds=FEEDS)
    assert list(plan) == ["availability", "form"]


def test_a_feed_without_the_games_date_is_left_out_and_a_listed_copy_of_a_feed_is_not_repeated():
    assert L.fill("https://feed.example/{date_us}", dict(scheduled_start="")) == ""
    assert names(L.ladder("Ice Hockey", "NHL", "form", sources=SOURCES, feeds=FEEDS))[0] == "League scores"
    twin = SOURCES + [src("Ice Hockey", "NHL", "stats api (official)", "Feed again", "https://feed.example/v1/score/2026-12-03?x=1")]
    assert "Feed again" not in names(L.ladder("Ice Hockey", "NHL", "form", game=GAME, sources=twin, feeds=FEEDS))


def answer(url, chat="ALLOWED", agent="ALLOWED", script="ALLOWED", status="ALLOWED"):
    return dict(url=url, host="h", robots_http="200", status=status, agents_blocked="", chatgpt_browsing=chat, claude_agent=agent,
                script=script, checked_at="2026-12-03T10:00:00+00:00")


def test_every_site_is_asked_live_and_each_readers_answer_is_kept():
    steps = L.ladder("Ice Hockey", "NHL", "form", game=GAME, sources=SOURCES, feeds=FEEDS)
    asked = []

    def audit(urls):
        asked.extend(urls)
        return [answer(u, chat="BLOCKED" if "media" in u else "ALLOWED", script="BLOCKED" if "feed" in u else "ALLOWED") for u in urls]

    L.check(steps, audit)
    assert len(asked) == len(steps)                       # nothing is left out for a past refusal
    by = {s["source"]: s for s in steps}
    assert by["Media scores"]["chatgpt_browsing"] == "BLOCKED" and by["League feed"]["script"] == "BLOCKED"
    assert by["League scores"]["claude_agent"] == "ALLOWED" and by["League scores"]["checked_at"]
    offline = L.check(L.ladder("Ice Hockey", "NHL", "form", sources=SOURCES, feeds=FEEDS), lambda urls: (_ for _ in ()).throw(OSError("no network")))
    assert {s["chatgpt_browsing"] for s in offline} == {"NOT_CHECKED"}


def test_the_walk_moves_to_the_next_source_after_a_refusal_a_failure_and_a_page_without_the_game(tmp_path):
    steps = [dict(url=f"https://s{n}.example/page", parser="") for n in range(1, 6)]

    def audit(url):
        return answer(url, status="BLOCKED_FOR_AI" if "s1." in url else "ALLOWED")

    def fetch(url):
        if "s2." in url:
            raise OSError("timed out")
        return b"<html>Ottawa Senators v New Jersey Devils</html>" if "s3." in url else b"<p>Maple Leafs host the Panthers tonight</p>"

    result = L.walk(steps, GAME, tmp_path / "cap", audit=audit, fetch=fetch)
    assert [a["outcome"] for a in result["attempts"]] == ["REFUSED_BY_SITE", "FETCH_FAILED", "FIELD_NOT_FOUND", "FOUND"]
    log = list(csv.DictReader((tmp_path / "cap" / "ATTEMPTS.csv").open(encoding="utf-8")))
    assert len(log) == 4 and log[3]["url"] == "https://s4.example/page" and (tmp_path / "cap" / log[3]["capture"]).exists()
    nothing = L.walk(steps[:3], GAME, tmp_path / "cap2", audit=audit, fetch=fetch)
    assert nothing["attempts"][-1]["outcome"] == "EXHAUSTED"


def test_sources_a_script_is_refused_at_are_handed_on_to_the_readers_the_site_permits(tmp_path):
    steps = [dict(need="form", step=n, source=f"S{n}", holds="scores", url=f"https://s{n}.example/page", parser="", note="", free="free",
                  claude_agent=agent, chatgpt_browsing=chat)
             for n, (agent, chat) in enumerate((("ALLOWED", "ALLOWED"), ("BLOCKED", "NO_RULES_FILE"), ("BLOCKED", "BLOCKED"), ("ALLOWED", "ALLOWED")), start=1)]
    opened = []

    def audit(url):   # the script is refused everywhere except the last site
        return answer(url, status="ALLOWED" if "s4." in url else "BLOCKED_FOR_AI")

    def fetch(url):
        opened.append(url)
        return b"<p>Ottawa Senators v New Jersey Devils</p>"

    result = L.walk(steps, GAME, tmp_path / "cap", audit=audit, fetch=fetch)
    assert opened == ["https://s4.example/page"]                       # the walk opened nothing it was refused at
    assert [(h["source"], h["repository_agent"], h["research_chat"]) for h in result["by_hand"]] == [
        ("S1", "MAY_OPEN", "MAY_OPEN"), ("S2", "REFUSED", "MAY_OPEN")]  # S3 refuses everyone; S4 was opened and lacked the game
    saved = list(csv.DictReader((tmp_path / "cap" / L.HAND_FILE).open(encoding="utf-8")))
    assert [r["url"] for r in saved] == ["https://s1.example/page", "https://s2.example/page"]

    found = L.walk(steps, GAME, tmp_path / "cap2", audit=audit, fetch=lambda url: b"<p>Maple Leafs host the Panthers</p>")
    assert found["by_hand"] == [] and not (tmp_path / "cap2" / L.HAND_FILE).exists()   # a page answered: nothing more to open


SCHEDULE = dict(dates=[dict(games=[
    dict(gameDate="2026-09-20T17:05:00Z", status=dict(detailedState="Scheduled"),
         teams=dict(home=dict(team=dict(name="New York Yankees"), probablePitcher=dict(fullName="A Starter"), leagueRecord=dict(wins=90, losses=66)),
                    away=dict(team=dict(name="Philadelphia Phillies"), leagueRecord=dict(wins=86, losses=70)))),
    dict(gameDate="2026-09-20T23:10:00Z", status=dict(detailedState="Scheduled"),
         teams=dict(home=dict(team=dict(name="New York Mets"), probablePitcher=dict(fullName="Jonah Tong"), leagueRecord=dict(wins=71, losses=85)),
                    away=dict(team=dict(name="Philadelphia Phillies"), leagueRecord=dict(wins=86, losses=70))))])])


def test_a_feed_with_a_reader_gives_its_values_with_the_page_and_time(tmp_path):
    game = dict(home="New York Mets", away="Philadelphia Phillies", scheduled_start="2026-09-20T19:10:00-04:00")
    steps = L.ladder("Baseball", "MLB", "starters", game=game, sources=SOURCES, feeds=FEEDS)
    assert steps[0]["url"].endswith("date=2026-09-20") and steps[0]["parser"] == "mlb_schedule"
    result = L.walk(steps, game, tmp_path / "cap", audit=answer, fetch=lambda url: json.dumps(SCHEDULE).encode())
    facts = {(f["side"], f["field"]): f for f in result["facts"]}
    assert facts[("HOME", "probable_starter")]["value"] == "Jonah Tong"          # the Mets game, not the Yankees game
    assert facts[("AWAY", "probable_starter")]["value"] == "NOT_ANNOUNCED" and facts[("HOME", "season_record")]["value"] == "71-85"
    assert facts[("GAME", "game_status")]["value"] == "Scheduled"
    assert all(f["source"] == steps[0]["url"] and f["observed_at"] for f in result["facts"])
    saved = list(csv.DictReader((tmp_path / "cap" / "LIVE_FACTS.csv").open(encoding="utf-8")))
    assert len(saved) == len(result["facts"])
    broken = L.walk(steps, game, tmp_path / "cap3", audit=answer, fetch=lambda url: b"Mets and Phillies, but not the feed's shape")
    assert broken["facts"] == [] and "could not read it" in broken["attempts"][0]["detail"]   # still captured for a hand reading


def test_the_packet_lists_every_source_in_order_with_what_it_answered():
    plan = L.ladders("Ice Hockey", "NHL", ["key_absences", "season_games"], game=GAME, sources=SOURCES, feeds=FEEDS)
    L.check([s for steps in plan.values() for s in steps], lambda urls: [answer(u, chat="BLOCKED" if "media" in u else "ALLOWED") for u in urls])
    text = "\n".join(L.packet_section(plan, ["key_absences", "season_games"]))
    assert "open the next, and so on down the list" in text and "FACTS: key_absences" in text
    form = text[text.index("**Results, scoring"):]
    assert form.index("League feed") < form.index("League scores") < form.index("Media scores") < form.index("Every league")
    assert "refused this reader: ask again" in text and "2026-12-03T10:00:00+00:00" in text
    unasked = "\n".join(L.packet_section(L.ladders("Ice Hockey", "NHL", ["season_games"], sources=SOURCES, feeds=FEEDS), ["season_games"]))
    assert "were not asked live" in unasked and "not asked: check before opening" in unasked


def test_the_committed_tables_build_a_ladder_for_every_sport_a_card_can_carry():
    feeds = L._read(L.FEEDS)
    assert feeds and all(f["need"] in L.NEEDS and (not f["parser"] or f["parser"] in L.PARSERS) for f in feeds)
    for sport, competition in (("Basketball", "NBA"), ("Ice Hockey", "NHL"), ("Baseball", "MLB"), ("Soccer", "England Premier League"),
                               ("Cricket", "Big Bash"), ("Tennis", "ATP"), ("American Football", "NFL"), ("Rugby League", "NRL"),
                               ("Rugby Union", "Top 14"), ("Australian Rules", "AFL")):
        plan = L.ladders(sport, competition, game=dict(home="A", away="B", scheduled_start="2026-12-04T19:00:00-05:00"))
        assert plan["form"], (sport, competition)
        assert all(s["url"].startswith("https://") and "{" not in s["url"] for steps in plan.values() for s in steps)


# ------------------------------------------------------------------------------ free sources only (owner order, 3 December 2026)
PAID = [dict(match="www.paper.example", kind="PAID", why="subscription newspaper"),
        dict(match="stats.example/premium", kind="PAID", why="subscription data")]


def test_a_source_that_needs_payment_a_login_or_a_key_is_left_out_of_the_ladder():
    extra = SOURCES + [
        src("Ice Hockey", "NHL", "scores and box scores", "Paid paper", "https://www.paper.example/nhl/scores"),
        src("Ice Hockey", "NHL", "stats", "Paid tier", "https://stats.example/premium/nhl"),
        src("Ice Hockey", "NHL", "stats", "Free tier of the same site", "https://stats.example/nhl"),
        src("Ice Hockey", "NHL", "stats", "Behind a login", "https://members.example/nhl", retrieval="LOGIN_REQUIRED"),
        src("Ice Hockey", "NHL", "stats", "Keyed", "https://api.example/nhl?apikey=abc"),
    ]
    feeds = FEEDS + [dict(FEEDS[0], source="Unmarked feed", url="https://other.example/{date_us}", cost=""),
                     dict(FEEDS[0], source="Paid-key feed", url="https://keyed.example/{date_us}", cost="PAID_KEY"),
                     dict(FEEDS[0], source="Key in the address", url="https://tok.example/{date_us}?token=abc")]
    left = []
    form = names(L.ladder("Ice Hockey", "NHL", "form", game=GAME, sources=extra, feeds=feeds, paid=PAID, left_out=left))
    assert "Free tier of the same site" in form and form[0] == "League feed"
    assert not {"Paid paper", "Paid tier", "Behind a login", "Keyed", "Unmarked feed", "Paid-key feed", "Key in the address"} & set(form)
    why = {r["source"]: r["why"] for r in left}
    assert why["Paid paper"].startswith("PAID") and why["Behind a login"].startswith("NOT_READ_FREE") and why["Keyed"].startswith("KEY")
    assert why["Unmarked feed"].startswith("NOT_MARKED_FREE") and why["Paid-key feed"].startswith("NOT_MARKED_FREE")
    assert L.paid_rule("https://sub.paper.example/x", PAID) and not L.paid_rule("https://notpaper.example/x", PAID)
    assert all(s["free"] for s in L.ladder("Ice Hockey", "NHL", "form", game=GAME, sources=extra, feeds=feeds, paid=PAID))


def test_a_page_that_asks_for_payment_or_a_login_has_not_given_the_information_and_the_next_is_opened(tmp_path):
    steps = [dict(url=f"https://s{n}.example/page", parser="") for n in range(1, 7)]
    both = b"<h1>Maple Leafs v Panthers preview</h1>"
    pages = {
        "s1.": both + b'<script type="application/ld+json">{"isAccessibleForFree": false}</script>',
        "s2.": both + b"<div>Subscribe to continue reading</div>",
        "s3.": (both + b"<p>Sign in to continue</p>", "https://s3.example/account/login?next=/page"),
        "s4.": (both, "https://id.s4.example/sign-in"),
        "s6.": b"<nav><a href='/subscribe'>Subscribe</a> <a href='/login'>Log in</a></nav>" + both + b"<p>Full free report.</p>",
    }

    def fetch(url):
        if "s5." in url:
            raise OSError("HTTP Error 402: Payment Required")
        return next(v for k, v in pages.items() if k in url)

    result = L.walk(steps, GAME, tmp_path / "cap", audit=lambda u: answer(u), fetch=fetch)
    assert [a["outcome"] for a in result["attempts"]] == ["FETCH_FAILED"] * 5 + ["FOUND"]
    assert all("NOT_FREE" in a["detail"] for a in result["attempts"][:4]) and "402" in result["attempts"][4]["detail"]
    assert len(list((tmp_path / "cap").glob("*"))) == 2          # the log and the one free page: no wall is kept as a capture
    assert L.wall(pages["s6."]) == "" and L.wall(b"<p>Already a subscriber? Log in</p>")


def test_every_committed_source_and_feed_is_free_and_no_address_carries_a_key():
    paid, feeds, sources = L._read(L.PAID), L._read(L.FEEDS), L._read(L.SOURCES)
    assert paid and all(r["match"] and r["kind"] in ("PAID", "PAID_KEY", "LOGIN") and r["why"] and r["evidence"] for r in paid)
    assert [f["source"] for f in feeds if L.feed_not_free(f, paid)] == []
    # A listed source may turn out not to be free later. It then stays in the list as a record and is named in
    # PAID_SOURCES.csv, which keeps it off every ladder. Nothing else may be left out.
    out = [s for s in sources if L.not_free(s, paid)]
    assert all(L.paid_rule(s["url"], paid) for s in out) and [s["url"] for s in out] == ["https://www.statmuse.com/nba/ask/thunder-game-log-2026-27"]
    nba = L.ladder("Basketball", "NBA", "form")
    assert "https://www.statmuse.com/nba" in [s["url"] for s in nba] and not any("/ask/" in s["url"] for s in nba)
    section = "\n".join(L.packet_section(L.ladders("Ice Hockey", "NHL", ["season_games"]), ["season_games"]))
    assert "Free sources only (owner order)" in section and "Never pay, subscribe, start a trial, log in or use a key" in section
    assert "X (Twitter) refuses every AI reader" in section and "OWNER-CAPTURE-v1" in section


MESSAGE = """Upcoming Ice Hockey Game: Florida Panthers vs Toronto Maple Leafs, NHL Regular Season,
Estimated Game Time Start: 4 December 2026, 11:00 AM AEDT (can be delayed so continue the process as normal)
Home side / venue: Toronto Maple Leafs
Schedule: https://example.org/nhl/schedule

Toronto Maple Leafs ML
Combined Total: Over/Under 6.5 Goals

Rank: supplied lines only
"""


def test_prepare_puts_each_games_ladder_in_the_packet_and_uses_no_network_unless_asked(tmp_path):
    msg = tmp_path / "m.txt"
    msg.write_text(MESSAGE, encoding="utf-8")
    assert OPS.prepare(msg, "MINI9", tmp_path / "a")["prepared"] == 1                  # source_check=None: nothing is asked
    packet = (tmp_path / "a" / "CHAT_PACKET.md").read_text(encoding="utf-8")
    assert "Live sources for this game (SRC-LADDER-v1)" in packet and "were not asked live" in packet
    assert packet.index("Repository data pack") < packet.index("Live sources for this game") < packet.index("Request as sent:")
    asked = []

    def audit(urls):
        asked.extend(urls)
        return [answer(u) for u in urls]

    OPS.prepare(msg, "MINI9", tmp_path / "b", source_check=audit)
    rows = list(csv.DictReader((tmp_path / "b" / "MINI9-G0001" / "SOURCE_LADDER.csv").open(encoding="utf-8")))
    assert rows and len(asked) == len(rows) and {r["chatgpt_browsing"] for r in rows} == {"ALLOWED"}
    assert {"availability", "starters", "form"} <= {r["need"] for r in rows}
    with pytest.raises(ValueError):
        L.ladder("Ice Hockey", "NHL", "prices")
