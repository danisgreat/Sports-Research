"""Offline: made-up pages stand in for the sites. No network."""
import json
import urllib.error
from datetime import datetime, timezone

import pytest

from ml.boost import cricket_live as live
from ml.boost import cricket_reports as rep
from ml.boost import predict_message
from ml.boost.facts import facts
from ml.one_chat_ops import parse_message

ASK = """Upcoming Cricket Game: Adelaide Strikers vs Sydney Thunder, Big Bash League,
Estimated Game Time Start: Wed, 23 December 2026, 7:15 PM AEDT
Adelaide Strikers 1st Innings Runs at end of 20 overs Total: Over/Under 165.5 Runs
"""
GAME = parse_message(ASK)
START = "2026-12-23T08:15:00Z"


def espn(toss=None, state="pre", women=False):
    w = " Women" if women else ""
    head = {"sports": [{"leagues": [{"id": "8044", "events": [{"id": "1", "date": START, "name": f"Adelaide Strikers{w} v Sydney Thunder{w}"}]}]}]}
    match = {"notes": [{"type": "toss", "text": toss}] if toss else [], "odds": [{"secret": 1.9}], "header": {"competitions": [{"status": {"type": {"state": state}}}]},
             "gameInfo": {"venue": {"fullName": "Adelaide Oval", "address": {"city": "Adelaide"}}},
             "rosters": [{"team": {"displayName": t}, "roster": [{"starter": True, "athlete": {"displayName": f"{t} {i}"}} for i in range(11)]} for t in ("Adelaide Strikers", "Sydney Thunder")] if toss else []}
    return json.dumps(head), json.dumps(match)


def ca(said=""):
    rows = [{"startDateTime": START, "isWomensMatch": False, "tossResult": said, "homeTeam": {"name": "Adelaide Strikers Men"}, "awayTeam": {"name": "Sydney Thunder Men"}, "venue": {"name": "Adelaide Oval"}}]
    return "window.FIXTURES_DATA = JSON.parse('" + json.dumps(rows).replace('"', '\\"') + "');\n"


def listing(*pages):
    return "".join(f"<url><loc>{u}</loc><news:news><news:publication_date>2026-12-23T12:00:00+05:30</news:publication_date><news:title>{t}</news:title></news:news></url>" for u, t in pages)


PITCH = ("<h1>Strikers vs Thunder pitch report</h1><p>Adelaide Strikers host Sydney Thunder.</p><h2>Pitch Report</h2><p>Pitch Behaviour</p><p>Batting-friendly</p><p>Best Suited To</p><p>Spin</p>"
         "<p>Average 1st innings score</p><p>171</p><p>The surface is flat and helps batters early on.</p><p>Dew is expected later, so chasing gets easier on this pitch.</p>")


@pytest.fixture(autouse=True)
def _espn_on(monkeypatch):
    monkeypatch.delenv("SPORTS_USE_ESPN", raising=False)      # on by default


def reader(monkeypatch, scoreboard, au="", sites=None, robots=None, agent="Claude-User", at="2026-12-23T08:00:00+00:00"):
    monkeypatch.setattr(live, "now", lambda: datetime.fromisoformat(at).astimezone(timezone.utc))
    sites, robots = sites or {}, robots or {}

    def opener(url):
        host = url.split("/")[2]
        if url.endswith("/robots.txt"):
            if host in robots:
                return robots[host]
            raise urllib.error.HTTPError(url, 404, "none", None, None)
        if "scoreboard/header" in url:
            return scoreboard[0]
        if "summary?event" in url:
            return scoreboard[1]
        if url == live.CA:
            return au
        if url in sites:
            return sites[url]
        if "sitemap" in url:
            return listing(*[(u, "Strikers vs Thunder") for u in sites if u.split("/")[2] == host])
        raise urllib.error.HTTPError(url, 404, "none", None, None)
    return live.Reader(agent, opener)


def test_whole_chain_gives_the_model_order_pitch_and_elevens(monkeypatch):
    site = {"https://crex.com/cricket-news/strikers-thunder-pitch-report-1": PITCH}
    text, got = live.fill(ASK, reader(monkeypatch, espn("Sydney Thunder , elected to field first"), ca("Sydney Thunder Men won the toss and elected to bowl."), site))
    g = got[0]
    assert g["toss"] == ("away", "bowl") and g["toss_status"] == "confirmed by 2 sources" and not g["started"]
    assert "Toss: Sydney Thunder won the toss and chose to bowl" in text and "Venue: Adelaide Oval" in text and "Lineups: " in text
    f = facts(parse_message(text))
    assert (f["toss_winner"], f["toss_decision"]) == ("away", "bowl")
    assert f["pitch"]["behaviour"] == "batting" and f["pitch"]["suited"] == "spin" and f["pitch"]["avg_first"] == 171 and f["pitch"]["dew"] == 1
    assert "dew is expected" in g["why"]
    assert "secret" not in json.dumps(g)


def test_a_request_line_the_owner_wrote_is_never_replaced(monkeypatch):
    text, _ = live.fill(ASK + "Batting first: Sydney Thunder\n", reader(monkeypatch, espn("Adelaide Strikers , elected to bat first")))
    assert "Toss:" not in text


def test_nothing_announced_yet(monkeypatch):
    text, got = live.fill(ASK, reader(monkeypatch, espn(), ca()))
    assert got[0]["toss"] is None and got[0]["toss_status"] == "not announced yet" and "Toss:" not in text


def test_wait_stops_at_the_toss_and_at_the_start(monkeypatch):
    boards = [espn(), espn(), espn("Adelaide Strikers , elected to bat first")]
    r = reader(monkeypatch, boards[0])
    real = r.opener
    r.opener = lambda u: boards[min(len(slept), 2)][0 if "header" in u else 1] if "espn" in u and "robots" not in u else real(u)
    slept = []
    text, got = live.fill(ASK, r, wait=True, sleep=slept.append, say=lambda *a, **k: None)
    assert len(slept) == 2 and got[0]["toss"] == ("home", "bat")
    _, got = live.fill(ASK, reader(monkeypatch, espn(), at="2026-12-23T08:16:00+00:00"), wait=True, sleep=lambda s: pytest.fail("game has started"))
    assert got[0]["started"]


def test_women_and_men_are_never_mixed(monkeypatch):
    _, got = live.fill(ASK, reader(monkeypatch, espn("Adelaide Strikers Women , elected to bat first", women=True)))
    assert got[0]["scoreboards"] == [] and got[0]["toss"] is None


H, A = ("home", "bat"), ("away", "bowl")


@pytest.mark.parametrize("boards,news,toss,words", [
    ([("E", H, "", "")], [], H, "one scoreboard only"),
    ([("E", H, "", ""), ("C", H, "", "")], [("x", A, "", "")], H, "confirmed by 2"),
    ([("E", H, "", ""), ("C", A, "", "")], [], None, "the scoreboards disagree"),
    ([("E", H, "", "")], [("x", A, "", "")], None, "disagree"),
    ([], [("x", H, "", "")], None, "one news report"),
    ([], [("x", H, "The same agency words", ""), ("y", H, "the same agency words!", "")], None, "one news report"),
    ([], [("x", H, "", ""), ("y", H, "", "")], H, "2 or more"),
    ([], [("x", H, "", ""), ("y", A, "", "")], None, "disagree"),
])
def test_toss_needs_agreement(boards, news, toss, words):
    got, status = live.settle_toss(boards, news)
    assert got == toss and words in status


def test_site_rules_follow_the_agent_that_runs_it(monkeypatch):
    rules = {"crex.com": "User-agent: *\nAllow: /\n\nUser-agent: Claude-User\nDisallow: /\n"}
    site = {"https://crex.com/cricket-news/strikers-thunder-pitch-report-1": PITCH}
    _, claude = live.fill(ASK, reader(monkeypatch, espn(), sites=site, robots=rules))
    _, other = live.fill(ASK, reader(monkeypatch, espn(), sites=site, robots=rules, agent="ChatGPT-User"))
    assert claude[0]["pitch"] == [] and len(other[0]["pitch"]) == 1
    assert any("crex.com (refused" in line for line in live.report(claude[0]))


@pytest.mark.parametrize("code", [403, 429, 503])
def test_unreadable_rules_mean_stay_out(monkeypatch, code):
    r = reader(monkeypatch, espn())

    def opener(url):
        raise urllib.error.HTTPError(url, code, "no", None, None)
    r.opener = opener
    assert not r.allowed("https://crex.com/x")


@pytest.mark.parametrize("text,want", [
    ("Will Sutherland is ready. Melbourne Renegades have won the toss and elected to bowl first against Perth Scorchers.", ("home", "bowl")),
    ("If Melbourne Renegades win the toss they elect to bat.", None),
    ("Whoever wins the toss will bat. Melbourne Renegades face Perth Scorchers.", None),
    ("Melbourne Renegades won the toss and opted to bat. Later: Melbourne Renegades won the toss and opted to bowl.", None),
    ("Perth Scorchers won the toss in the last match and chose to field.", ("away", "bowl")),
])
def test_read_toss(text, want):
    got = rep.read_toss(text, "Melbourne Renegades", "Perth Scorchers")
    assert (got[:2] if got else None) == want


def test_tips_and_player_notes_are_not_pitch_facts():
    s = rep.pitch_sentences("Pitch report\nThe pitch will help spinners from the middle overs on.\nBet on Strikers at odds of 1.80 on this flat pitch.\nJohn Smith has scored 103 runs in two matches on this pitch.\n")
    assert s == ["The pitch will help spinners from the middle overs on."]


def test_no_dew_is_not_dew():
    assert rep.read_pitch("Pitch report. Even dew is highly unlikely to occur on this pitch tonight.")["dew"] == 0


def test_line_round_trip():
    f = {"n": 2.0, "behaviour": "bowling", "suited": "pace", "avg_first": 154.5, "bat_words": 0.0, "bowl_words": 1.5, "spin_words": 0.0, "seam_words": 2.0, "slow_words": 0.0, "dew": 1.0}
    assert rep.read_line(rep.write_line(f)) == f
    assert rep.read_line("Dry, two-paced surface that grips for spinners")["bowl_words"] == 1
    assert rep.read_line("nice weather") == {}


@pytest.mark.parametrize("line,first", [("Adelaide Strikers bats: first", True), ("Adelaide Strikers bats: second", False), ("Toss: Sydney Thunder won the toss and chose to bat", False), ("Batting first: Adelaide Strikers", True)])
@pytest.mark.parametrize("free", [True, False])
def test_both_models_use_the_known_batting_order(line, first, free):
    ask = ASK.replace("Adelaide Strikers 1st", line + "\nAdelaide Strikers 1st") if "bats:" in line else ASK + line + "\n"
    got, blind = predict_message(ask, free=free)[0], predict_message(ASK, free=free)[0]
    r, b = got["rows"][0], blind["rows"][0]
    assert not got["error"]
    assert r["p"] == pytest.approx(r["p_if_first"] if first else r["p_if_chasing"], abs=1e-6)
    assert b["p"] == pytest.approx(0.5 * (b["p_if_first"] + b["p_if_chasing"]), abs=1e-3)


def _parsed(home, away, comp, when="Wed, 23 December 2026, 7:15 PM AEDT"):
    return parse_message(f"Upcoming Cricket Game: {home} vs {away}, {comp},\nEstimated Game Time Start: {when}\n{home} 1st Innings Runs at end of 20 overs Total: Over/Under 150.5 Runs\n")


def _boards(monkeypatch, pages, at="2026-12-23T08:00:00+00:00"):
    monkeypatch.setattr(live, "now", lambda: datetime.fromisoformat(at))
    return live.Reader("Claude-User", lambda u: "User-agent: *\nAllow: /" if u.endswith("robots.txt") else pages[u])


def test_supersport_layout(monkeypatch):
    row = {"eventDateStart": "2026-12-23T08:15:00+00:00", "tour": {"name": "Big Bash"}, "scores": [{"team": {"name": "Adelaide Strikers"}}, {"team": {"name": "Sydney Thunder"}}],
           "venue": {"venueName": "Adelaide Oval, Adelaide"}, "toss": {"description": "Sydney Thunder won the toss and elected to field."}}
    page = "<script>self.__next_f.push([1," + json.dumps('x"fixturesData":[' + json.dumps(row) + "],y") + "])</script>"
    got = live.supersport(GAME, live._when(START), _boards(monkeypatch, {live.SUPERSPORT: page}))
    assert got["toss"] == ("away", "bowl") and got["city"] == "Adelaide"


def test_mykhel_layout(monkeypatch):
    page = ('<div data-panel="live"><div class="match-card"> <a href="/cricket/adelaide-strikers-vs-sydney-thunder-2026-match-10-live-score-m1/"> <div class="match-footer"> Toss :Adelaide Strikers won the toss and elected to bat.'
            ' <div class="venue"><span>P</span> Adelaide Oval, Adelaide</div></div></a></div></div><div data-panel="upcoming"></div>')
    got = live.mykhel(GAME, live._when(START), _boards(monkeypatch, {live.MYKHEL: page}))
    assert got["toss"] == ("home", "bat") and got["venue"] == "Adelaide Oval"
    assert live.mykhel(GAME, live._when(START), _boards(monkeypatch, {live.MYKHEL: page}, at="2026-12-22T20:00:00+00:00")) is None


def test_sportzwiki_layout(monkeypatch):
    card = ('<a class="match-row match-status-1" href= "https://livescore.sportzwiki.com/matches/x-1" ><span class="day">Today </span><span class="title">T20 at Adelaide Oval </span><div class="venue">Adelaide Oval, Adelaide</div>'
            '<span class="time">01:45 PM </span><div class="status_note status_note-1">ST elected to bowl</div><div class="teamName">Adelaide Strikers</div><div class="teamAbbr">AS</div><div class="teamName">Sydney Thunder</div><div class="teamAbbr">ST</div></a>')
    side = lambda n, k: f'<div class="tab-content" id="team{n}-players">' + "".join(f'<span class="player-name">{k}{i}</span>' for i in range(13)) + "</div>"  # noqa: E731
    pages = {live.SPORTZWIKI: card, "https://livescore.sportzwiki.com/matches/x-1/squads/": side(1, "A") + side(2, "B")}
    got = live.sportzwiki(GAME, live._when(START), _boards(monkeypatch, pages))
    assert got["toss"] == ("away", "bowl") and got["eleven_shown"]["home"][0] == "A0" and len(got["eleven_shown"]["away"]) == 11


def test_crex_layout_with_the_names_the_other_way_round(monkeypatch):
    game = _parsed("Quetta Bears", "Rawalpindi Rams", "National T20 Cup")
    url = "https://crex.com/cricket-live-score/qub-vs-rar-23rd-t20-cup-2026-match-updates-15O3"
    pages = {live.CREX: '"@type":"SportsEvent","name":"Rawalpindi Rams vs Quetta Bears","startDate":"2026-12-23T08:15:00+00:00","url":"' + url + '"',
             url + "/match-details": "<div>RAR opt to Bowl</div><div>Wednesday, 23 December, 8:15 AM</div><div>Rawalpindi Cricket Stadium, Rawalpindi</div><div>Win Bowl first 58%</div><div>Avg 1st Inns 171</div>"
                                     "<div>Pace</div><div>62 Wkt</div><div>66%</div><div>34%</div><div>Spin</div>"}
    got = live.crex(game, live._when(START), _boards(monkeypatch, pages))
    assert got["toss"] == ("away", "bowl") and got["venue"] == "Rawalpindi Cricket Stadium"
    assert got["ground"] == {"avg_first": 171, "chase_win_pct": 58, "pace_wicket_pct": 66, "suited": "pace"}


def test_espn_can_be_turned_off(monkeypatch):
    r = reader(monkeypatch, espn("Adelaide Strikers , elected to bat first"))
    monkeypatch.setenv("SPORTS_USE_ESPN", "0")
    _, got = live.fill(ASK, r)
    assert got[0]["toss"] is None and not any("espn" in x["url"] for x in got[0]["reads"])


def _refusing(rules, page="{}"):
    def opener(url):
        got = rules if url.endswith("robots.txt") else page
        if isinstance(got, int):
            raise urllib.error.HTTPError(url, got, "no", None, None)
        return got
    return live.Reader("Claude-User", opener)


def test_owner_approval_covers_only_espns_unreadable_rules(monkeypatch):
    url = "https://site.api.espn.com/apis/x"
    assert _refusing(403).get(url) == "{}"
    assert _refusing(403).get("https://site.api.espn.com.example.org/x") is None and _refusing(403).get("https://www.espncricinfo.com/x") is None
    assert _refusing("User-agent: *\nDisallow: /").get(url) is None
    assert _refusing(503).get(url) is None and _refusing(429).get(url) is None
    r = _refusing(403, page=403)
    assert r.get(url) is None and r.log[-1]["result"] == "HTTP 403"
    monkeypatch.setenv("SPORTS_USE_ESPN", "0")
    assert _refusing(403).get(url) is None
