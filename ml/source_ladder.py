"""SRC-LADDER-v1 (owner order, 3 December 2026): live internet sources, in order, moving to the next when one fails.

Owner order: "make it so that it goes to live internet sources for information. If one source don't give the
information then it will go to the next source and so on."

SRC-CYCLE-v2 says how to cycle, and ``ml source-cycle`` does it for addresses typed by hand. This module supplies the
list. For a game's sport and competition, and for each kind of fact a card needs, it builds the ladder: the sources to
open, in order. It reads [PREGAME_SOURCES.csv](../research/source_routes/PREGAME_SOURCES.csv) (the permitted pregame
sources) and [LIVE_FEEDS.csv](../research/source_routes/LIVE_FEEDS.csv) (official data feeds with a dated address).

    python -m ml source-ladder --sport Basketball --competition "NBA Regular Season"            the ladders
    python -m ml source-ladder --sport ... --competition ... --check                            ask every site live
    python -m ml source-ladder --sport Baseball --competition MLB --home "New York Mets" --away "Philadelphia Phillies" \
        --start 2026-09-20T13:10:00-04:00 --need starters --fetch --out <capture folder>        open them, in order

The order within one kind of fact (SOURCES.md, general order):
  1. an official feed for the competition;
  2. the competition's own official page for that fact;
  3. other sources listed for the competition (for starters, its team-news pages after them);
  4. the competition's official site (follow its links);
  5. sources that cover every competition of the sport;
  6. a news search.
A dated example of a page (one club's team-news article) comes last within its step.

A site may refuse a script and permit the other readers (the NHL score feed does). When the walk ends with nothing found, it lists the sources
it was refused at that the repository agent or the research chat may open (OPEN_BY_HAND.csv). The agent then opens
one such page itself, with its own page reader, or the chat does. The walk never opens them under another reader's
name (owner decision, 3 December 2026).

``--check`` reads each site's robots.txt now and reports, for each of the three readers of SRC-ALT-v3 (a ChatGPT
research chat, the repository agent, a script), whether it may open the page. No page is opened. ``--fetch`` then opens
the pages as the script reader through ``ml source-cycle``: each source in order, a refusal or failure logged and the
next one tried, until a page names both sides. Every attempt goes to ATTEMPTS.csv; a page with a registered reader
(for example the MLB schedule feed's probable pitchers) also gives its values in LIVE_FACTS.csv. ``one-chat prepare``
prints each game's ladders, checked live for the research chat, in the chat packet.

**Free sources only (owner order, 3 December 2026: "It has to be free source and don't need to pay for access").**
A source is on a ladder only when it can be read without paying, subscribing, starting a trial, logging in or holding
a key:
  - a feed must be marked ``FREE_NO_KEY`` in LIVE_FEEDS.csv;
  - a listed source must have been read that way by the repository (its ``retrieval`` record in PREGAME_SOURCES.csv);
  - a source named in [PAID_SOURCES.csv](../research/source_routes/PAID_SOURCES.csv) is left out, and so is its copy
    under any other name;
  - when a page turns out to ask for payment or a login on the day (HTTP 401/402, a redirect to a sign-in page, a
    subscriber wall, or a page marked ``isAccessibleForFree: false``), it has not given the information: the attempt
    is logged and the next source is opened. No credential, key or payment is ever sent.

Nothing here changes who may open a page (SRC-ALT-v3), reads a price (STATS-ONLY-v2) or feeds a number to a card
(ML-SEP-v1): it orders the permitted sources and reports what each one answered.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlparse
from zoneinfo import ZoneInfo

from ml import source_access, source_audit, source_cycle

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "research/source_routes/PREGAME_SOURCES.csv"
FEEDS = ROOT / "research/source_routes/LIVE_FEEDS.csv"
PAID = ROOT / "research/source_routes/PAID_SOURCES.csv"
OWNER_PAGES = ROOT / "research/source_routes/OPEN_YOURSELF.csv"   # pages only a person may read: the site refuses programs
VERSION = "SRC-LADDER-v1"
EASTERN = ZoneInfo("America/New_York")

NEEDS = {
    "availability": "Who is out: injuries, suspensions, squads and team news",
    "starters": "Confirmed starters and line-ups: goalie, pitcher, quarterback, named team",
    "form": "Results, scoring and schedule: season and recent games, rest days, standings, ratings",
    "weather": "Weather at the venue",
}
# What a listed source holds, read from its `field` text. The first two are specific; `form` is everything statistical.
KINDS = (
    ("availability", r"injur|availab|casualty|squad|team news|team list|ins.{0,5}outs|registration|status report|suspens|news"),
    ("starters", r"starting|probable|line.?up|line combination|named.team|projected|team list|team selection"),
    ("form", r"stats|score|box|result|game log|scorecard|standing|fixture|match cent|game book|histor|rating|elo\b|ranking|draw"
             r"|match data|game data|ball-by-ball|database|league table|expected goals|epa\b|play-by-play|calendar|leagues|events"),
)
SKIP = r"referee|officials assign|linesperson|service.incident"
TIERS = ("official feed", "official page for this", "listed for this competition", "team news: line-ups are named there",
         "official site: follow its links", "covers every competition", "listed for another competition: check it covers this game",
         "news search")
NEWS = len(TIERS) - 1
SPORT_WIDE = {"all", "international", "global", "uk and global"}
# Words a request uses for a competition, and the words the source list uses for the same one.
ALIASES = {"wbbl": ("big", "bash"), "bbl": ("big", "bash"), "australian": ("australia",), "epl": ("england", "premier"),
           "nrlw": ("nrl",), "ipl": ("india",), "j1": ("japan",), "j2": ("japan",), "ucl": ("uefa",), "ahl": (), "khl": ()}
STOP = {"fc", "cf", "sc", "afc", "ac", "the", "club", "de", "cd", "sv", "fk", "if", "bk", "cp", "ca", "sd", "and", "city", "united",
        # words shared by many sides, so they do not tell one game from another
        "union", "rugby", "football", "racing", "stade", "sporting", "athletic", "atletico", "real", "royal", "saint", "state",
        "york", "angeles", "north", "south", "east", "west", "women", "womens"}
NEWS_WORDS = {"availability": "injury team news", "starters": "starting lineup"}
READER_WORDS = {"CHATGPT_BROWSING": "a ChatGPT research chat", "CLAUDE_AGENT": "the repository agent", "SCRIPT": "a script"}
ACCESS_WORDS = {"ALLOWED": "open", "NO_RULES_FILE": "open (the site sets no rules)",
                "BLOCKED": "refused this reader: ask again, and skip it if it still refuses",
                "RULES_UNKNOWN": "its rules could not be read: ask again, and skip it if they still cannot",
                "NOT_CHECKED": "not asked: check before opening"}
STEP_FIELDS = ("need", "step", "tier", "source", "holds", "url", "listed_for", "note", "parser", "free", "chatgpt_browsing",
               "claude_agent", "script", "robots_http", "checked_at")
# Free sources only (owner order). The repository's own record that a listed page was read with no payment, login or key.
FREE_RETRIEVAL = ("PLAIN_FETCH", "RENDERER_ONLY")
FREE_FEED = "FREE_NO_KEY"
KEY_IN_URL = r"(?i)[?&](?:api[_-]?key|apikey|key|token|access[_-]?token|auth|password|secret)="
# A page that asks for payment or a login instead of showing its content. The markup is schema.org's own paywall flag;
# the phrases are those of a wall that stops the reader, not of a 'Subscribe' link in a menu.
WALL_MARKUP = r'(?i)"isAccessibleForFree"\s*:\s*"?false'
WALL_WORDS = (r"(?i)subscribe to (?:continue|keep) reading|subscribe to read (?:the|this) (?:full|rest)|to continue reading,? (?:please )?(?:subscribe|log ?in|sign ?in)"
              r"|already a subscriber\?|this (?:article|content|story|page) is (?:for|available to|exclusive to) (?:paid |premium )?(?:subscribers|members)"
              r"|(?:log ?in|sign ?in) to (?:continue|view this|read this|access this)|start your free trial to|you have reached your (?:free )?article limit"
              r"|subscription required|create a(?:n| free) account to (?:continue|read|view)")
WALL_ADDRESS = r"(?i)/(?:login|log-in|signin|sign-in|sso|subscribe|subscription|paywall|register|account/(?:login|signin))(?:[/?#]|$)"
FACT_FIELDS = ("side", "field", "value", "source", "observed_at", "parser")
HAND_FIELDS = ("need", "step", "source", "holds", "url", "repository_agent", "research_chat", "note", "free")
HAND_FILE = "OPEN_BY_HAND.csv"


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _tokens(text: str) -> set[str]:
    words = set(re.findall(r"[a-z0-9]+", text.lower().replace(".", " ")))
    for w in list(words):
        words.update(ALIASES.get(w, ()))
    return words


def paid_rule(url: str, paid=None) -> dict | None:
    """The PAID_SOURCES row that names this address (its host, or its host and the start of its path); None when free."""
    paid = _read(PAID) if paid is None else paid
    u = urlparse(url.strip())
    host, path = u.netloc.lower().removeprefix("www."), u.path
    for row in paid:
        m = row["match"].strip().lower().removeprefix("www.")
        m_host, _, m_path = m.partition("/")
        if (host == m_host or host.endswith("." + m_host)) and path.lower().startswith("/" + m_path if m_path else ""):
            return row
    return None


def not_free(row: dict, paid=None) -> str:
    """Why a listed source is not free to read ('' when it is): the owner's free-sources order."""
    rule = paid_rule(row["url"], paid)
    if rule:
        return f"{rule['kind']}: {rule['why']}"
    if re.search(KEY_IN_URL, row["url"]):
        return "KEY: the address carries a key or token"
    if not (row.get("retrieval") or "").startswith(FREE_RETRIEVAL):
        return f"NOT_READ_FREE: retrieval is recorded as {row.get('retrieval') or 'blank'}"
    return ""


def feed_not_free(row: dict, paid=None) -> str:
    rule = paid_rule(row["url"], paid)
    if rule:
        return f"{rule['kind']}: {rule['why']}"
    if re.search(KEY_IN_URL, row["url"]):
        return "KEY: the address carries a key or token"
    return "" if (row.get("cost") or "").strip() == FREE_FEED else f"NOT_MARKED_FREE: cost is {row.get('cost') or 'blank'}"


def wall(body: bytes, final_url: str = "") -> str:
    """Why a fetched page is a pay or login wall ('' when it is not)."""
    if final_url and re.search(WALL_ADDRESS, urlparse(final_url).path):
        return f"redirected to a sign-in or subscription page ({urlparse(final_url).path[:60]})"
    text = body[:2_000_000].decode("utf-8", errors="replace")
    if re.search(WALL_MARKUP, text):
        return "the page marks itself as not free to read (isAccessibleForFree: false)"
    visible = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", text)))
    m = re.search(WALL_WORDS, visible)
    return f"the page asks for payment or a login ({m.group(0)[:60]!r})" if m else ""


class NotFree(Exception):
    """A page that asked for payment or a login: it did not give the information, so the next source is opened."""


def need_of(field: str) -> str | None:
    """The kind of source a FACTS field is read from; None for a field the card works out itself."""
    f = field.lower()
    if f in ("adjustment_basis", "opponent_strength_method", "availability_effect"):
        return None
    if re.search(r"absence|retirement", f):
        return "availability"
    if re.search(r"starting_|starter_|lineup|batting_first|bullpen", f):
        return "starters"
    if "rain" in f or "weather" in f:
        return "weather"
    return "form"


def holds(row: dict) -> tuple[set[str], bool] | None:
    """(the needs a listed source serves, whether its field text names one of them specifically); None for a page that
    holds no fact a card requires (referee assignments, a service notice)."""
    text = row["field"].replace("_", " ").lower()
    if row["sport"] == "Weather":
        return {"weather"}, True
    if re.search(SKIP, text):
        return None
    found = {need for need, pattern in KINDS if re.search(pattern, text)}
    if "weather" in text:
        found.add("weather")
    return found, bool(found)


def is_official(row: dict) -> bool:
    return bool(re.search(r"official|federation", row["field"], re.I)) or row["field"].startswith(("OWNER_", "OFFICIAL_"))


def scope_match(scope: str, competition: str) -> tuple[str, int] | None:
    """('COMPETITION', words matched) when a listed scope names this competition, ('SPORT', 0) when it covers the whole sport."""
    comp, best = _tokens(competition), None
    for entry in re.split(r"[;/]", scope):
        entry = entry.strip()
        if not entry:
            continue
        if entry.lower() in SPORT_WIDE:
            best = best or ("SPORT", 0)
            continue
        words = _tokens(entry)
        if words and (words <= comp or comp <= words):
            n = len(words & comp)
            if best is None or best[0] == "SPORT" or n > best[1]:
                best = ("COMPETITION", n)
    return best


def game_dates(start: str) -> dict:
    """The placeholders a feed address may use, from the game's scheduled start."""
    if not start:
        return {}
    t = datetime.fromisoformat(start.replace("Z", "+00:00"))
    us = t.astimezone(EASTERN).date() if t.utcoffset() is not None else t.date()
    return dict(date=t.date().isoformat(), yyyymmdd=t.date().strftime("%Y%m%d"), date_us=us.isoformat(), yyyymmdd_us=us.strftime("%Y%m%d"))


def fill(url: str, game: dict | None) -> str:
    """A feed address with the game's date and sides filled in; an address with a blank it cannot fill is returned as ''."""
    values = dict(game_dates((game or {}).get("scheduled_start", "")))
    for side in ("home", "away"):
        if (game or {}).get(side):
            values[side] = quote(game[side])
    try:
        return url.format(**values) if "{" in url else url
    except (KeyError, IndexError, ValueError):
        return ""


def news_query(url: str, game: dict | None, need: str) -> str:
    """A news search for this game: the listed search address with both sides and the need as its query. The listed
    address searches one general word; a search that names the game is the one worth opening."""
    u = urlparse(url)
    query = parse_qsl(u.query, keep_blank_values=True)
    if not game or not game.get("home") or not game.get("away") or not any(k == "q" for k, _ in query):
        return url
    words = f"{game['home']} {game['away']} {NEWS_WORDS.get(need, '')}".strip()
    return u._replace(query=urlencode([(k, words if k == "q" else v) for k, v in query])).geturl()


def ladder(sport: str, competition: str, need: str, *, game: dict | None = None, sources=None, feeds=None, paid=None,
           left_out: list | None = None) -> list[dict]:
    """The ordered free sources for one kind of fact. Nothing is fetched and no source is left out for a past refusal;
    a source that needs payment, a login or a key is left out (owner order) and, when ``left_out`` is given, named there."""
    if need not in NEEDS:
        raise ValueError(f"need must be one of {', '.join(NEEDS)}")
    sources = _read(SOURCES) if sources is None else sources
    feeds = _read(FEEDS) if feeds is None else feeds
    paid = _read(PAID) if paid is None else paid
    costly = [(r, feed_not_free(r, paid)) for r in feeds if r["sport"] == sport and r["need"] == need]
    costly += [(r, not_free(r, paid)) for r in sources if r["sport"] in (sport, "News", "Weather")]
    dropped = {id(r): why for r, why in costly if why}
    if left_out is not None:
        left_out += [dict(need=need, source=r["source"], url=r["url"], why=why) for r, why in costly if why]
    feeds = [r for r in feeds if id(r) not in dropped]
    kept = [r for r in sources if id(r) not in dropped]
    ranked = []
    for n, r in enumerate(feeds):
        match = scope_match(r["competition"], competition) if r["sport"] == sport and r["need"] == need else None
        url = fill(r["url"], game) if match else ""
        if match and match[0] == "COMPETITION" and url:
            ranked.append((0, -match[1], n, dict(source=r["source"], holds=r["holds"], url=url, listed_for=r["competition"],
                                                  note=r.get("note", ""), parser=r.get("parser", ""),
                                                  free="official feed: no payment, account or key")))
    fed = {urlparse(step["url"])[1:3] for *_, step in ranked}   # a listed source that is the same page as a feed is not repeated
    fallback = []
    for n, r in enumerate(kept, start=len(feeds)):
        if need == "weather":
            if r["sport"] != "Weather" and not (r["sport"] == sport and "weather" in r["field"].lower()):
                continue
            match = ("SPORT", 0) if r["sport"] == "Weather" else scope_match(r["scope"], competition)
        elif r["sport"] == "News":
            match = ("NEWS", 0) if need in ("availability", "starters") else None
        elif r["sport"] != sport:
            continue
        else:
            match = scope_match(r["scope"], competition)
        held = holds(r)
        if held is None or urlparse(r["url"].strip())[1:3] in fed:
            continue
        served, specific = held
        official = is_official(r)
        step = dict(source=r["source"], holds=r["field"].replace("_", " ").lower(), url=r["url"].strip(), listed_for=r["scope"],
                    note=("prices on the page: read only the statistic. " if r.get("prices_on_page", "").startswith("YES") else "")
                    + ("a dated example of this kind of page: open the source's latest one"
                       if r["field"].startswith(("OWNER_", "OFFICIAL_")) and re.search(r"ARTICLE|NAMED|CLUB_|RELAY|INCIDENT|EVENT_STATE", r["field"]) else ""),
                    parser="", free=f"read with no payment or login on {(r.get('retrieved_at') or r.get('checked_at') or '')[:10]}")
        dated = bool(step["note"].endswith("latest one"))
        if match is None:
            if need == "form" and need in served and r["sport"] == sport and not dated:
                fallback.append((6, 0, n, step))
            continue
        if match[0] == "NEWS":
            tier = NEWS
            step["url"] = news_query(step["url"], game, need)
        elif need in served:
            tier = 5 if match[0] == "SPORT" else 1 if official else 2
        elif need == "starters" and "availability" in served and match[0] == "COMPETITION":
            tier = 3          # no line-up page is listed: the competition's team news and injury pages name the line-ups
        elif official and match[0] == "COMPETITION" and need != "weather" and not (specific and served & {"availability", "starters"}):
            tier = 4          # the competition's own site: its match pages and news carry the fact
        else:
            continue
        local = r["sport"] == "Weather" and r["scope"].strip().lower() not in SPORT_WIDE
        if local:         # one country's weather service: after the services that cover every ground, and labelled
            step["note"] = f"only for a ground in {r['scope'].strip()}. " + step["note"]
        ranked.append((max(tier, 2) + 0.5 if dated else tier + 0.25 if local else tier, -match[1], n, step))   # a dated example never leads a list
    if not any(t < NEWS for t, *_ in ranked):   # statistics only: a results site listed under another competition may cover this one
        ranked += fallback
    ranked.sort(key=lambda x: x[:3])
    out, seen = [], set()
    for tier, _, _, step in ranked:
        if step["url"] in seen:
            continue
        seen.add(step["url"])
        out.append(dict(need=need, step=len(out) + 1, tier=TIERS[int(tier)], **step, chatgpt_browsing="NOT_CHECKED", claude_agent="NOT_CHECKED",
                        script="NOT_CHECKED", robots_http="", checked_at=""))
    return out


def ladders(sport: str, competition: str, fields=None, *, game: dict | None = None, sources=None, feeds=None, paid=None,
            left_out: list | None = None) -> dict:
    """{need: steps} for the needs behind the given FACTS fields (every need when no fields are given)."""
    sources = _read(SOURCES) if sources is None else sources
    feeds = _read(FEEDS) if feeds is None else feeds
    paid = _read(PAID) if paid is None else paid
    wanted = [n for n in NEEDS if fields is None or any(need_of(f) == n for f in fields)]
    return {n: ladder(sport, competition, n, game=game, sources=sources, feeds=feeds, paid=paid, left_out=left_out) for n in wanted}


def owner_pages(sport: str, competition: str, need: str, rows=None) -> list[dict]:
    """Pages for this fact that a person may open and no program may: the site's terms or its server refuse automated
    reading. They are never a step of the ladder. The owner opens one and pastes the fact (OWNER-CAPTURE-v1)."""
    out = []
    for r in _read(OWNER_PAGES) if rows is None else rows:
        served = holds(r)
        if r["sport"] == sport and served and need in served[0] and scope_match(r["scope"], competition):
            out.append(r)
    return out


def check(steps: list[dict], audit=None) -> list[dict]:
    """Ask every site now (robots.txt, read live; no page is opened) and record each reader's answer on its step."""
    audit = audit or source_audit.audit
    try:
        answers = {r["url"]: r for r in audit([s["url"] for s in steps])}
    except Exception:   # no network: every step stays NOT_CHECKED, and the reader checks before opening
        return steps
    for s in steps:
        a = answers.get(s["url"].rstrip(".,;:"))
        if a:
            s.update(chatgpt_browsing=a["chatgpt_browsing"], claude_agent=a["claude_agent"], script=a["script"],
                     robots_http=a["robots_http"], checked_at=a["checked_at"])
    return steps


NEAR = 400   # characters: on a results, schedule or line-up page the two sides of one game are printed together


def side_words(name: str) -> list[str]:
    """The words that identify a side: its distinctive words, without those many sides share ('Union', 'York', 'FC')."""
    words = [w for w in re.findall(r"[^\W\d_]+", name.lower()) if w not in STOP]
    return [w for w in words if len(w) >= 4] or words


def names_pattern(game: dict | None) -> str | None:
    """A pattern that needs a distinctive word of each side somewhere in a text."""
    if not game or not game.get("home") or not game.get("away"):
        return None
    parts = []
    for side in ("home", "away"):
        words = side_words(game[side])
        if not words:
            return None
        parts.append("(?=.*\\b(?:" + "|".join(map(re.escape, words)) + ")\\b)")
    return "(?s)" + "".join(parts)


def shows_game(game: dict | None, need: str = ""):
    """The test a fetched page must pass to count as holding the field for this game; None when the sides are not known.

    The words a reader sees must name both sides. Names that sit only in a menu's code, in a script or in the page's
    echo of a search query do not count. On a results, schedule or line-up page the two sides must also be printed
    within ``NEAR`` characters of each other, as one game's line is; an injury list names every side, so there the two
    need only both appear. A data feed (JSON) is read as it is."""
    if names_pattern(game) is None:
        return None
    sides = [re.compile("\\b(?:" + "|".join(map(re.escape, side_words(game[s]))) + ")\\b", re.I) for s in ("home", "away")]

    def missing(url: str, text: str, visible: str) -> str:
        seen = text if text.lstrip()[:1] in "{[" else visible
        for _, query in parse_qsl(urlparse(url).query):          # a search page repeats the query it was sent
            if len(query) > 3:
                seen = re.sub(re.escape(query), " ", seen, flags=re.I)
        spots = [[m.start() for m in p.finditer(seen)] for p in sides]
        if not spots[0] or not spots[1]:
            return "the page a reader sees does not name both sides"
        if need in ("form", "starters") and seen is visible and min(abs(x - y) for x in spots[0] for y in spots[1]) > NEAR:
            return "both sides are named, but never together as one game"
        return ""

    return missing


# ---------------------------------------------------------------------------------------------- readers of structured feeds
def mlb_schedule(body: bytes, game: dict) -> list[dict]:
    """The official MLB schedule feed: each side's probable pitcher, record and the game's status. Sporting fields only."""
    data = json.loads(body.decode("utf-8"))
    home, away = _tokens(game["home"]) - STOP, _tokens(game["away"]) - STOP
    best = None
    for day in data.get("dates", []):
        for g in day.get("games", []):
            h, a = _tokens(g["teams"]["home"]["team"]["name"]) & home, _tokens(g["teams"]["away"]["team"]["name"]) & away
            if h and a and (best is None or len(h) + len(a) > best[0]):   # the game that names both sides best
                best = (len(h) + len(a), g)
    if best is None:
        return []
    g = best[1]
    rows = [dict(side="GAME", field="game_status", value=g.get("status", {}).get("detailedState", "")),
            dict(side="GAME", field="scheduled_start_utc", value=g.get("gameDate", ""))]
    for s, team in ((s, g["teams"][s]) for s in ("home", "away")):
        pitcher = team.get("probablePitcher", {}).get("fullName", "")
        record = team.get("leagueRecord", {})
        rows += [dict(side=s.upper(), field="team", value=team["team"]["name"]),
                 dict(side=s.upper(), field="probable_starter", value=pitcher or "NOT_ANNOUNCED"),
                 dict(side=s.upper(), field="season_record", value=f"{record.get('wins', '')}-{record.get('losses', '')}" if record else "")]
    return rows


PARSERS = {"mlb_schedule": mlb_schedule}


def by_hand(steps: list[dict], attempts: list[dict]) -> list[dict]:
    """The sources a script was refused at but another reader is permitted to open, in ladder order (owner decision,
    3 December 2026). The walk stays the script reader; it does not borrow a permission the site gave another reader.
    Instead it hands these on: the repository agent opens one such page itself with its own page reader, or the
    research chat does. Empty when a page answered, because then nothing more needs opening."""
    if any(a["outcome"] == "FOUND" for a in attempts):
        return []
    refused = {a["url"] for a in attempts if a["outcome"] == "REFUSED_BY_SITE"}
    rows = []
    for s in steps:
        agent, chat = s.get("claude_agent") in source_audit.OPEN, s.get("chatgpt_browsing") in source_audit.OPEN
        if s["url"] in refused and (agent or chat):
            rows.append(dict(need=s.get("need", ""), step=s.get("step", ""), source=s.get("source", ""), holds=s.get("holds", ""), url=s["url"],
                             repository_agent="MAY_OPEN" if agent else "REFUSED", research_chat="MAY_OPEN" if chat else "REFUSED",
                             note=s.get("note", ""), free=s.get("free", "")))
    return rows


def walk(steps: list[dict], game: dict | None, out, *, keep_going: bool = False, audit=None, fetch=None) -> dict:
    """Open the ladder as the script reader: each source in order until one names both sides (``source_cycle.cycle``).
    Returns the attempts and, where the page that answered has a registered reader, its values."""
    out = Path(out)
    opener = fetch or source_access.fetch

    def free_fetch(url: str) -> bytes:
        """Open the page; a pay or login wall is 'did not give the information', so it raises and the next source is opened."""
        got = opener(url)
        body, final = got if isinstance(got, tuple) else (got, "")
        why = wall(body, final if final != url else "")
        if why:
            raise NotFree(f"NOT_FREE: {why}")
        return body

    attempts = source_cycle.cycle([s["url"] for s in steps], out, find=shows_game(game, (steps[0].get("need", "") if steps else "")),
                                  keep_going=keep_going, audit=audit, fetch=free_fetch)
    by_url = {s["url"]: s for s in steps}
    facts = []
    for a in attempts:
        step = by_url.get(a["url"])
        if a["outcome"] != "FOUND" or not step or step["parser"] not in PARSERS or not game:
            continue
        try:
            rows = PARSERS[step["parser"]]((out / a["capture"]).read_bytes(), game)
        except (ValueError, KeyError, TypeError) as exc:   # the feed changed shape: the page is still captured for a hand reading
            a["detail"] = f"captured; reader {step['parser']} could not read it: {exc!r}"[:300]
            continue
        facts += [dict(r, source=a["url"], observed_at=a["attempted_at"], parser=step["parser"]) for r in rows]
    if facts:
        path = out / "LIVE_FACTS.csv"
        new = not path.exists()
        with path.open("a", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, FACT_FIELDS, lineterminator="\n")
            if new:
                w.writeheader()
            w.writerows(facts)
    hand = by_hand(steps, attempts)
    if hand:
        with (out / HAND_FILE).open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, HAND_FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(hand)
    return dict(attempts=attempts, facts=facts, by_hand=hand)


# ---------------------------------------------------------------------------------------------------------- chat packet
def owner_note(rows) -> list[str]:
    """The line that names the pages only the owner may open; nothing when there are none."""
    if not rows:
        return []
    return ["", "Only the owner may open these (the site refuses programs, so never open them yourself). If the sources above do not show "
            "the fact, name the page in the `MISSING` reason and the owner pastes what it says: "
            + "; ".join(f"{r['source']} {r['url']}" for r in rows) + "."]


def packet_section(by_need: dict, fields, reader: str = "CHATGPT_BROWSING", cap: int = 10, owner: dict | None = None) -> list[str]:
    """The game's ladders as the chat packet prints them: per kind of fact, the sources in the order to open them."""
    column = source_audit.READER_COLUMNS[reader]
    steps = [s for need in by_need.values() for s in need]
    stamps = sorted({s["checked_at"] for s in steps if s["checked_at"]})
    asked = (f"Each site was asked at {stamps[-1]} whether {READER_WORDS[reader]} may open the page (its robots.txt was read; no page was opened). "
             "Check again yourself before opening." if stamps else
             "The sites were not asked live when this packet was made: check each one before opening it.")
    lines = [f"Live sources for this game ({VERSION}). For each kind of fact, open the first source. If it refuses you, fails to "
             "load or does not show the fact for this game, open the next, and so on down the list. Follow a source's own links "
             "to its match page before moving on. Write `MISSING` only after the last source, and say in the reason how many you "
             "tried. No source is ruled out in advance, and a refusal is never got round (SRC-CYCLE-v2). " + asked, "",
             "**Free sources only (owner order).** Every source listed here was read with no payment and no login. Never pay, "
             "subscribe, start a trial, log in or use a key to read a source, and do not read a copy of a paid page from a cache "
             "or an archive. If a source asks for any of these, it has not given the information: note `asked for payment or a "
             "login` against it and open the next. The same holds for anything a search turns up.", "",
             "**Posts on X (Twitter).** X (Twitter) refuses every AI reader, so do not open it, a mirror of it or an embedded copy. "
             "Team news posted there is usually on the club's or league's own site too: look there first. If a fact is only on X, "
             "name the account and what to look for in the `MISSING` reason, and the owner opens it and pastes the post "
             "(OWNER-CAPTURE-v1).", ""]
    for need, rows in by_need.items():
        mine = [f for f in (fields or []) if need_of(f) == need]
        lines += [f"**{NEEDS[need]}**" + (f" (FACTS: {', '.join(mine)})" if mine else ""), ""]
        if not rows:
            lines += ["No source is listed for this competition: use the general order below.", *owner_note((owner or {}).get(need)), ""]
            continue
        lines += ["| # | source | it holds | address | when asked |", "|---|---|---|---|---|"]
        for s in rows[:cap]:
            what = s["holds"] + (f" ({s['tier']})" if s["tier"] not in (TIERS[0], TIERS[2]) else "") + (f". {s['note'].strip()}" if s["note"] else "")
            lines.append(f"| {s['step']} | {s['source'].replace('|', '/')} | {what.replace('|', '/')} | {s['url']} | {ACCESS_WORDS.get(s[column], s[column])} |")
        if len(rows) > cap:
            lines += ["", f"{len(rows) - cap} more follow in this game's SOURCE_LADDER.csv."]
        lines += owner_note((owner or {}).get(need))
        lines.append("")
    lines += ["If a list runs out, keep going in the general order: the competition's official site and its match pages, both "
              "clubs' official sites, a permitted statistics provider, then a reputable match report.", ""]
    return lines


def rows_for_csv(by_need: dict) -> list[dict]:
    return [{k: s.get(k, "") for k in STEP_FIELDS} for steps in by_need.values() for s in steps]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sport", required=True)
    parser.add_argument("--competition", required=True)
    parser.add_argument("--need", choices=list(NEEDS), action="append", help="a kind of fact (repeat); default: all")
    parser.add_argument("--home")
    parser.add_argument("--away")
    parser.add_argument("--start", help="scheduled start with its offset, for feeds addressed by date")
    parser.add_argument("--check", action="store_true", help="ask every site live which readers may open it (no page is opened)")
    parser.add_argument("--fetch", action="store_true", help="open the sources in order as the script reader (needs --out)")
    parser.add_argument("--all", action="store_true", help="with --fetch: keep going after the first page that answers")
    parser.add_argument("--out", help="capture folder, outside the repository")
    args = parser.parse_args(argv)
    if args.fetch and not args.out:
        raise SystemExit("--fetch needs --out <capture folder>")
    game = dict(home=args.home or "", away=args.away or "", scheduled_start=args.start or "")
    left_out: list = []
    plan = ladders(args.sport, args.competition, game=game, left_out=left_out)
    plan = {n: plan[n] for n in (args.need or NEEDS)}
    if args.check or args.fetch:
        check([s for steps in plan.values() for s in steps])
    found_all = True
    for need, steps in plan.items():
        print(f"\n{NEEDS[need]}")
        for s in steps:
            access = f"chat {s['chatgpt_browsing']}, agent {s['claude_agent']}, script {s['script']}" if s["checked_at"] else "not checked"
            print(f"  {s['step']:>2}. {s['source']}: {s['holds']} [{s['tier']}]\n      {s['url']}\n      {access}" + (f"\n      note: {s['note'].strip()}" if s["note"] else ""))
        if not steps:
            print("  no source is listed: start from the competition's official site and both clubs' sites")
        for r in owner_pages(args.sport, args.competition, need):
            print(f"  open yourself: {r['source']}: {r['field'].replace('_', ' ').lower()}\n      {r['url']}\n      {r['why']}")
        if args.fetch and steps:
            result = walk(steps, game, Path(args.out) / need, keep_going=args.all)
            for a in result["attempts"]:
                print(f"  -> {a['outcome']:<16} {a['site_answer']:<15} {a['url']}  {a['capture'] or a['detail']}")
            for f in result["facts"]:
                print(f"  == {f['side']:<5} {f['field']}: {f['value']}")
            if result["by_hand"]:
                print("  open by hand: a script was refused at these, and the reader named may open the page. One page each, in this\n"
                      "  order, stopping at the first that shows the fact; free pages only; never the price fields.")
                for h in result["by_hand"]:
                    who = " and ".join(w for w, ok in (("the repository agent", h["repository_agent"]), ("the research chat", h["research_chat"])) if ok == "MAY_OPEN")
                    print(f"  {h['step']:>4}. {h['source']} ({who})\n        {h['url']}")
                print(f"  written to {Path(args.out) / need / HAND_FILE}")
            found_all = found_all and any(a["outcome"] == "FOUND" for a in result["attempts"])
    shown = set()
    for row in left_out:   # free sources only (owner order): what was left out, and why
        if row["url"] not in shown:
            shown.add(row["url"])
            print(f"\nleft out (not free): {row['source']}  {row['url']}\n  {row['why']}")
    if args.out:
        path = Path(args.out) / "SOURCE_LADDER.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, STEP_FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows_for_csv(plan))
    if args.fetch and not found_all:
        raise SystemExit(1)   # raised, not returned: ml.run discards return values
    return 0


if __name__ == "__main__":
    sys.exit(main())
