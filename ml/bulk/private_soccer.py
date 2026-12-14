"""Private, local-only soccer download (8 December 2026): 11v11.com match pages and StatsBomb open data.

Nothing here writes inside the repository: raw bodies, tables, receipts and coverage go to the private folder
(default ``~/sports_private_data/soccer``). Neither source's rows may be published or committed
(11v11: "download ... for private use"; StatsBomb user agreement 1.2.1: no distribution to third parties).
Rows captured now are history, never point-in-time evidence for an earlier forecast.

Every request goes through ``ml.bulk_history.fetch``. One process, at least 1.5 s between requests, resumable
(url -> sha index; nothing is downloaded twice).

    python -m ml.bulk.private_soccer 11v11     [--minutes 9]
    python -m ml.bulk.private_soccer statsbomb [--minutes 9]
    python -m ml.bulk.private_soccer build

No prices are read: every table is written from an allow-list of sporting fields.

aleagues.com.au is not downloaded here: its match pages carry no results without JavaScript, and the session's
permission classifier refused the calls to its match API on 8 December 2026.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import time
import urllib.error
import urllib.parse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

from ml import source_access
from ml.bulk_history import RECEIPT_FIELDS, ROOT, _now, _write, fetch

PRIVATE = (Path.home() / "sports_private_data/soccer")
HELD_11V11 = ROOT / "research" / "bulk_stats" / "soccer_r2" / "data" / "m11_matches.csv"
DATASET = "private_soccer"
SPACING = 1.6
B11 = "https://www.11v11.com"
SB = "https://raw.githubusercontent.com/statsbomb/open-data/master"
ATTEMPT_FIELDS = ("checked_at", "url", "outcome", "detail")
WINDOW_FROM = "2025-07-01"

# 11v11 competition slug -> (repository competition name, priority; lower is fetched first)
COMPS = {
    "premier-league": ("Soccer/Premier League", 1),
    "uefa-champions-league": ("Soccer/UEFA Champions League", 2),
    "league-championship": ("Soccer/EFL Championship", 3),
    "league-cup": ("Soccer/EFL Cup", 4),
    "fa-cup": ("Soccer/FA Cup", 4),
    "fa-community-shield": ("Soccer/FA Community Shield", 4),
    "uefa-super-cup": ("Soccer/UEFA Super Cup", 4),
    "uefa-europa-league": ("Soccer/UEFA Europa League", 5),
    "uefa-conference-league": ("Soccer/UEFA Conference League", 5),
    "fifa-club-world-cup": ("Soccer/FIFA Club World Cup", 6),
    "fifa-world-cup": ("Soccer/FIFA World Cup", 6),
    "uefa-nations-league": ("Soccer/UEFA Nations League", 7),
    "international-friendly": ("Soccer/International Friendly", 7),
    "league-one": ("Soccer/EFL League One", 8),
    "league-two": ("Soccer/EFL League Two", 8),
    "football-league-trophy": ("Soccer/EFL Trophy", 9),
}
WITH_QUALIFYING = ("uefa-champions-league", "uefa-europa-league", "uefa-conference-league")
CALENDAR_YEAR = ("fifa-world-cup", "fifa-club-world-cup", "international-friendly")
LIST_YEARS = (2027, 2026)

MATCH_FIELDS = ("competition", "season", "game_id", "date", "kickoff", "home", "away", "home_score", "away_score",
                "home_pens", "away_pens", "score_as_written", "status", "home_manager", "away_manager", "referee", "venue", "attendance",
                "competition_as_written", "source", "source_url")
KEY = ("competition", "season", "game_id", "date")
TAIL = ("source", "source_url")
LINEUP_FIELDS = KEY + ("team", "side", "role", "order", "player", "player_id", "position") + TAIL
SUB_FIELDS = KEY + ("team", "side", "player_on", "player_off", "minute") + TAIL
GOAL_FIELDS = KEY + ("team", "side", "player", "qualifier", "minute", "type") + TAIL
CARD_FIELDS = KEY + ("team", "side", "player", "minute", "card") + TAIL


class HostStopped(RuntimeError):
    pass


class Budget(RuntimeError):
    pass


# ------------------------------------------------------------------ fetching
class Client:
    """Cache-first wrapper round the one checked fetcher. One instance, one process: requests are serial."""

    def __init__(self, root: Path = PRIVATE, minutes: float | None = None):
        self.root = Path(root)
        self.cache = self.root / "raw"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.deadline = time.monotonic() + minutes * 60 if minutes else None
        self.last = 0.0
        self.fetched = 0
        self.index: dict[str, str] = {}
        for row in _read(self.root / "RECEIPTS.csv"):
            if row["cache_file"]:
                self.index[row["url"]] = row["cache_file"]
        self.failed = {r["url"] for r in _read(self.root / "SOURCE_ATTEMPTS.csv") if r["outcome"] in ("REFUSED", "NOT_FOUND")}
        self.stopped = {urllib.parse.urlparse(r["url"]).hostname for r in _read(self.root / "SOURCE_ATTEMPTS.csv")
                        if r["outcome"] == "HOST_STOPPED"}

    def cached(self, url: str) -> bytes | None:
        name = self.index.get(url)
        if name and (self.cache / name).exists():
            return (self.cache / name).read_bytes()
        return None

    def attempt(self, url: str, outcome: str, detail: str) -> None:
        _append(self.root / "SOURCE_ATTEMPTS.csv", ATTEMPT_FIELDS,
                dict(checked_at=_now(), url=url, outcome=outcome, detail=detail[:200]))

    def get(self, url: str) -> bytes | None:
        body = self.cached(url)
        if body is not None:
            return body
        host = urllib.parse.urlparse(url).hostname
        if url in self.failed:
            return None
        if host in self.stopped:
            raise HostStopped(host)
        error = ""
        for trial in range(3):
            if self.deadline and time.monotonic() > self.deadline:
                raise Budget("time budget used")
            wait = SPACING - (time.monotonic() - self.last)
            if wait > 0:
                time.sleep(wait)
            receipts: list = []
            try:
                body = fetch(url, self.cache, DATASET, receipts)
            except source_access.SourceAccessError as exc:
                self.last = time.monotonic()
                error = str(exc)
                if "RULES_UNKNOWN" in error:          # robots.txt did not answer: wait and ask again, never bypass
                    time.sleep(20 * (trial + 1))
                    continue
                self.attempt(url, "REFUSED", error)
                self.failed.add(url)
                return None
            except urllib.error.HTTPError as exc:
                self.last = time.monotonic()
                error = f"HTTP {exc.code}"
                if exc.code in (404, 410):
                    self.attempt(url, "NOT_FOUND", error)
                    self.failed.add(url)
                    return None
                if exc.code in (401, 403):
                    self.attempt(url, "HOST_STOPPED", error)
                    self.stopped.add(host)
                    raise HostStopped(f"{host} {error}")
                time.sleep(30 * (trial + 1))
                continue
            except Exception as exc:                  # timeout or reset
                self.last = time.monotonic()
                error = f"{type(exc).__name__}: {exc}"
                time.sleep(10 * (trial + 1))
                continue
            self.last = time.monotonic()
            self.fetched += 1
            for row in receipts:
                _append(self.root / "RECEIPTS.csv", RECEIPT_FIELDS, row)
                self.index[url] = row["cache_file"]
            return body
        self.attempt(url, "GAVE_UP", error)
        if "429" in error:
            self.attempt(url, "HOST_STOPPED", error)
            raise HostStopped(f"{host} {error}")
        return None


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _append(path: Path, fields, row: dict) -> None:
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fields), lineterminator="\n", extrasaction="ignore")
        if new:
            writer.writeheader()
        writer.writerow(row)


def _quote(url: str) -> str:
    return urllib.parse.quote(url, safe=":/?&=%-._~!$'()*+,;@")


# ------------------------------------------------------------------ 11v11 parsing
class Node:
    def __init__(self, tag: str, attrs: dict, parent=None):
        self.tag, self.attrs, self.parent, self.kids = tag, attrs, parent, []

    @property
    def classes(self) -> list[str]:
        return (self.attrs.get("class") or "").split()

    def walk(self):
        stack = [self]
        while stack:
            node = stack.pop()
            yield node
            stack.extend(reversed([k for k in node.kids if isinstance(k, Node)]))

    def find(self, tag: str | None = None, cls: str | None = None) -> list["Node"]:
        return [n for n in self.walk() if n is not self and (tag is None or n.tag == tag) and (cls is None or cls in n.classes)]

    def first(self, tag: str | None = None, cls: str | None = None):
        found = self.find(tag, cls)
        return found[0] if found else None

    def text(self) -> str:
        parts, stack = [], [self]
        while stack:
            node = stack.pop()
            if isinstance(node, str):
                parts.append(node)
            else:
                stack.extend(reversed(node.kids))
        return re.sub(r"\s+", " ", "".join(parts)).strip()


class _Tree(HTMLParser):
    VOID = {"br", "img", "input", "meta", "link", "hr", "area", "base", "col", "embed", "source", "track", "wbr"}
    CLOSES = {"tr": ("tr", "td", "th"), "td": ("td", "th"), "th": ("td", "th"), "li": ("li",), "p": ("p",)}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root", {})
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        while self.cur.tag in self.CLOSES.get(tag, ()):
            self.cur = self.cur.parent
        node = Node(tag, {k: v or "" for k, v in attrs}, self.cur)
        self.cur.kids.append(node)
        if tag not in self.VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        self.cur.kids.append(Node(tag, {k: v or "" for k, v in attrs}, self.cur))

    def handle_endtag(self, tag):
        node = self.cur
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.cur = node.parent

    def handle_data(self, data):
        self.cur.kids.append(data)


def tree(text: str) -> Node:
    parser = _Tree()
    parser.feed(text)
    return parser.root


def slug_date(url: str) -> str:
    m = re.search(r"-(\d{1,2})-([a-z]+)-(\d{4})-\d+/?$", url)
    if not m:
        return ""
    try:
        return datetime.strptime(" ".join(m.groups()), "%d %B %Y").date().isoformat()
    except ValueError:
        return ""


def list_links(text: str) -> list[str]:
    """Every match path on a competition list page (some score cells nest unclosed anchors; the set is what matters)."""
    return sorted(set(re.findall(r'href="(/matches/[^"]+-\d+/)"', text)))


def _sides(block: Node) -> dict:
    out = {}
    for kid in block.kids:
        if isinstance(kid, Node) and kid.tag == "div":
            for side in ("home", "away"):
                if side in kid.classes:
                    out[side] = kid
    return out


def _cells(row: Node) -> list[Node]:
    return [k for k in row.kids if isinstance(k, Node) and k.tag == "td"]


def split_score(value: str) -> tuple[str, str]:
    """"2 (4)" is two goals and four in the penalty shoot-out."""
    m = re.fullmatch(r"(\d+)\s*\((\d+)\)", value)
    return (m.group(1), m.group(2)) if m else (value, "")


def _by_class(cells: list[Node], cls: str) -> str:
    return next((c.text() for c in cells if cls in c.classes), "")


def parse_match(text: str) -> dict | None:
    """One 11v11 match page -> match header, lineups, substitutions, goals and cards (desktop block only, so the
    mobile copy of the same data is never counted twice). Position and name are read per player block because the
    two columns write them in different orders."""
    root = tree(text)
    title = root.first("h1")
    desk = root.first("div", "teams-new")
    if title is None or desk is None:
        return None
    basic = {}
    box = root.first("div", "basicData")
    for row in (box.find("tr") if box else []):
        cells = _cells(row)
        if len(cells) == 2:
            basic[cells[0].text()] = cells[1].text()
    head = desk.first("div", "headers")
    teams = {}
    for side, node in (_sides(head) if head else {}).items():
        name = node.first("h2")
        score = node.first("span", "score")
        full = name.text() if name else ""
        value = score.text() if score else ""
        if value and full.startswith(value):
            full = full[len(value):].strip()
        manager = next((p.first("b").text() for p in node.find("p") if "Manager" in p.text() and p.first("b")), "")
        score_value, pens = split_score(value)
        teams[side] = dict(team=full, score=score_value, pens=pens, manager=manager)
    if set(teams) != {"home", "away"}:
        return None
    kick = ""
    comments = root.first("div", "comments")
    if comments is not None and "match" in comments.classes:
        m = re.search(r"Kick-off:\s*(\d{1,2}[.:]\d{2}\s*[ap]\.?m\.?|\d{1,2}[.:]\d{2}|\d{1,2}\s*[ap]m|noon)", comments.text())
        kick = m.group(1) if m else ""
    date_match = re.search(r"(\d{1,2} \w+ \d{4})$", title.text())
    match = dict(date=datetime.strptime(date_match.group(1), "%d %B %Y").date().isoformat() if date_match else "",
                 kickoff=kick, home=teams["home"]["team"], away=teams["away"]["team"],
                 home_score=teams["home"]["score"], away_score=teams["away"]["score"],
                 home_pens=teams["home"]["pens"], away_pens=teams["away"]["pens"],
                 home_manager=teams["home"]["manager"], away_manager=teams["away"]["manager"],
                 score_as_written=basic.get("Score", ""), referee=basic.get("Referee", ""), venue=basic.get("Venue", ""),
                 attendance=basic.get("Attendance", "").replace(",", ""), competition_as_written=basic.get("Competition", ""))
    out = dict(match=match, lineups=[], subs=[], goals=[], cards=[])
    for block in [k for k in desk.kids if isinstance(k, Node) and k.tag == "div"]:
        kinds = block.classes
        for side, node in _sides(block).items():
            base = dict(team=teams[side]["team"], side=side)
            if "lineup" in kinds:
                heading = node.first("h4")
                role = "bench" if heading and "bench" in heading.text().lower() else "starter"
                for order, player in enumerate(node.find("div", "player"), 1):
                    position = player.first("span", "position")
                    pos = position.text() if position else ""
                    link = player.first("a")
                    name = link.text() if link else player.text().replace(pos, "").strip()
                    ident = re.search(r"-(\d+)/?$", link.attrs.get("href", "")) if link else None
                    out["lineups"].append(dict(base, role=role, order=order, player=name, position=pos,
                                               player_id=ident.group(1) if ident else ""))
            elif "substitutions" in kinds:
                for row in node.find("tr"):
                    on, off = row.first("span", "substitute"), row.first("span", "substituted")
                    if on or off:
                        out["subs"].append(dict(base, player_on=on.text() if on else "", player_off=off.text() if off else "",
                                                minute=_by_class(_cells(row), "time")))
            elif "goals" in kinds:
                for row in node.find("tr"):
                    cells = _cells(row)
                    if not cells:
                        continue
                    titles = [n.attrs.get("title", "") for c in cells if "type" in c.classes for n in c.walk()]
                    out["goals"].append(dict(base, player=cells[0].text(), qualifier=_by_class(cells, "goal-qualifiers"),
                                             minute=_by_class(cells, "time"), type=",".join(t for t in titles if t)))
            elif "cards" in kinds:
                for row in node.find("tr"):
                    cells = _cells(row)
                    if not cells:
                        continue
                    titles = [n.attrs.get("title", "") for c in cells if "type" in c.classes for n in c.walk()]
                    out["cards"].append(dict(base, player=cells[0].text(), minute=_by_class(cells, "time"),
                                             card=",".join(t for t in titles if t) or _by_class(cells, "type")))
    return out


# ------------------------------------------------------------------ 11v11 download
def held_pages() -> dict[str, str]:
    """Match pages the repository's soccer_r2 round already has with a score: url -> its competition code."""
    return {r["source_url"]: r["competition_code"] for r in _read(HELD_11V11) if r["home_score"] != ""}


def season_of(slug: str, year: int, day: str) -> str:
    return day[:4] if slug in CALENDAR_YEAR else f"{year - 1}-{str(year)[2:]}"


def queue_11v11(client: Client, until: str) -> list[dict]:
    """Competition list pages first, then the match queue in priority order."""
    held = held_pages()
    seen: dict[str, dict] = {}
    for slug, (competition, priority) in COMPS.items():
        for year in LIST_YEARS + ((2025,) if slug == "international-friendly" else ()):
            tabs = ("matches", "qualifying") if slug in WITH_QUALIFYING else ("matches",)
            for tab in tabs:
                body = client.get(f"{B11}/competitions/{slug}/{year}/{tab}/")
                if body is None:
                    continue
                for path in list_links(body.decode("utf-8", "replace")):
                    url = B11 + path
                    day = slug_date(url)
                    if not day or day < WINDOW_FROM or url in seen:
                        continue
                    code = held.get(url, "")
                    # held pages are skipped, except PL and CL where the held parse has no away starting line-ups
                    refetch = code in ("ENG-PL", "UEFA-CL")
                    seen[url] = dict(url=url, competition=competition, season=season_of(slug, year, day), date=day,
                                     priority=priority, year=year, played=day <= until,
                                     held_elsewhere=bool(code) and not refetch)
    return sorted(seen.values(), key=lambda r: (r["priority"], -r["year"], r["date"], r["url"]))


def run_11v11(root: Path, minutes: float | None, until: str) -> dict:
    client = Client(root, minutes)
    todo, left, complete = [], 0, False
    try:
        todo = queue_11v11(client, until)
        _write(root / "tables" / "m11_queue.csv",
               ("url", "competition", "season", "date", "priority", "played", "held_elsewhere"), todo)
        wanted = [r for r in todo if r["played"] and not r["held_elsewhere"]]
        left = len(wanted)
        for row in wanted:
            client.get(_quote(row["url"]))
            left -= 1
        complete = True
    except Budget:
        pass
    except HostStopped as exc:
        print("STOPPED", exc)
    return dict(fetched_now=client.fetched, listed=len(todo), still_to_fetch=left, complete=complete)


def build_11v11(root: Path) -> dict:
    client = Client(root)
    queue = _read(root / "tables" / "m11_queue.csv")
    tables = dict(matches=[], lineups=[], subs=[], goals=[], cards=[])
    state = Counter()
    for row in queue:
        body = client.cached(_quote(row["url"]))
        if body is None:
            continue
        parsed = parse_match(body.decode("utf-8", "replace"))
        if parsed is None:
            state["unparsed"] += 1
            client.attempt(row["url"], "UNPARSED", "no match block")
            continue
        match = parsed.pop("match")
        key = dict(competition=row["competition"], season=row["season"],
                   game_id="11v11-" + row["url"].rstrip("/").rsplit("-", 1)[1], date=match["date"] or row["date"])
        tail = dict(source="11v11.com", source_url=row["url"])
        scored = match["home_score"].isdigit() and match["away_score"].isdigit()
        tables["matches"].append({**match, **key, **tail, "status": "played" if scored else "no_score"})
        for name, rows in parsed.items():
            tables[name].extend({**item, **key, **tail} for item in rows)
    out = root / "tables"
    for name, fields in (("matches", MATCH_FIELDS), ("lineups", LINEUP_FIELDS), ("subs", SUB_FIELDS),
                         ("goals", GOAL_FIELDS), ("cards", CARD_FIELDS)):
        tables[name].sort(key=lambda r: (r["competition"], r["season"], r["date"], r["game_id"]))
        _write(out / f"m11_{name}.csv", fields, tables[name])
    return {**{k: len(v) for k, v in tables.items()}, **state}


# ------------------------------------------------------------------ StatsBomb
def sb_recent(competitions: list[dict]) -> list[dict]:
    """Seasons from 2025-26 / 2025 / 2026 onwards."""
    return [c for c in competitions if c["season_name"][:4] >= "2025"]


SB_MATCH_FIELDS = KEY + ("kickoff", "home", "away", "home_score", "away_score", "stage", "match_week", "venue", "referee",
                         "home_manager", "away_manager") + TAIL
SB_LINEUP_FIELDS = KEY + ("team", "player_id", "player", "jersey_number", "role", "positions", "from", "to", "cards") + TAIL
SB_STAT_NAMES = ("shots", "shots_on_target", "goals", "xg", "passes", "passes_completed", "key_passes", "assists",
                 "dribbles", "dribbles_completed", "tackles", "interceptions", "clearances", "blocks", "pressures",
                 "ball_recoveries", "fouls_committed", "fouls_won", "yellow_cards", "red_cards", "corners", "offsides",
                 "saves", "carries", "own_goals_for")
SB_TEAM_FIELDS = KEY + ("team",) + SB_STAT_NAMES + ("goals_p1", "goals_p2", "goals_p3", "goals_p4") + TAIL
SB_PLAYER_FIELDS = KEY + ("team", "player_id", "player") + SB_STAT_NAMES + TAIL


def sb_stats(events: list[dict]) -> tuple[dict, dict]:
    """Team and player counts from one match's event file. Penalty shoot-out events (period 5) are left out."""
    teams: dict = defaultdict(Counter)
    players: dict = defaultdict(Counter)
    for e in events:
        if e.get("period") == 5:
            continue
        team = (e.get("team") or {}).get("name", "")
        player = e.get("player") or {}
        kind = (e.get("type") or {}).get("name", "")

        def add(name, value=1):
            teams[team][name] += value
            if player:
                players[(team, player.get("id"), player.get("name"))][name] += value

        def goal():
            add("goals")
            teams[team][f"goals_p{e.get('period')}"] += 1

        card = ""
        if kind == "Shot":
            shot = e.get("shot", {})
            add("shots")
            add("xg", shot.get("statsbomb_xg", 0.0))
            outcome = shot.get("outcome", {}).get("name", "")
            if outcome in ("Goal", "Saved", "Saved to Post"):
                add("shots_on_target")
            if outcome == "Goal":
                goal()
        elif kind == "Own Goal For":
            teams[team]["own_goals_for"] += 1
            teams[team][f"goals_p{e.get('period')}"] += 1
        elif kind == "Pass":
            p = e.get("pass", {})
            add("passes")
            if "outcome" not in p:
                add("passes_completed")
            if p.get("shot_assist") or p.get("goal_assist"):
                add("key_passes")
            if p.get("goal_assist"):
                add("assists")
            sub = p.get("type", {}).get("name")
            if sub == "Corner":
                add("corners")
            if p.get("outcome", {}).get("name") == "Pass Offside":
                add("offsides")
        elif kind == "Dribble":
            add("dribbles")
            if e.get("dribble", {}).get("outcome", {}).get("name") == "Complete":
                add("dribbles_completed")
        elif kind == "Duel" and e.get("duel", {}).get("type", {}).get("name") == "Tackle":
            add("tackles")
        elif kind == "Interception":
            add("interceptions")
        elif kind == "Clearance":
            add("clearances")
        elif kind == "Block":
            add("blocks")
        elif kind == "Pressure":
            add("pressures")
        elif kind == "Ball Recovery":
            add("ball_recoveries")
        elif kind == "Foul Committed":
            add("fouls_committed")
            card = e.get("foul_committed", {}).get("card", {}).get("name", "")
        elif kind == "Bad Behaviour":
            card = e.get("bad_behaviour", {}).get("card", {}).get("name", "")
        elif kind == "Foul Won":
            add("fouls_won")
        elif kind == "Offside":
            add("offsides")
        elif kind == "Goal Keeper":
            if e.get("goalkeeper", {}).get("type", {}).get("name", "") in ("Shot Saved", "Penalty Saved", "Shot Saved to Post"):
                add("saves")
        elif kind == "Carry":
            add("carries")
        if card == "Yellow Card":
            add("yellow_cards")
        elif card in ("Red Card", "Second Yellow"):
            add("red_cards")
    return teams, players


def _stat_row(counts: Counter, fields) -> dict:
    return {f: round(counts.get(f, 0), 3) if f == "xg" else counts.get(f, 0) for f in fields}


def run_statsbomb(root: Path, minutes: float | None) -> dict:
    client = Client(root, minutes)
    matches, left, complete = [], 0, False
    try:
        listing = client.get(f"{SB}/data/competitions.json")
        if listing is None:
            return dict(complete=False, note="competitions.json unavailable")
        for comp in sb_recent(json.loads(listing)):
            body = client.get(f"{SB}/data/matches/{comp['competition_id']}/{comp['season_id']}.json")
            if body:
                matches.extend(json.loads(body))
        left = len(matches)
        for m in matches:
            for kind in ("lineups", "events"):
                client.get(f"{SB}/data/{kind}/{m['match_id']}.json")
            left -= 1
        complete = True
    except Budget:
        pass
    except HostStopped as exc:
        print("STOPPED", exc)
    return dict(fetched_now=client.fetched, matches=len(matches), still_to_fetch=left, complete=complete)


def build_statsbomb(root: Path) -> dict:
    client = Client(root)
    listing = client.cached(f"{SB}/data/competitions.json")
    if listing is None:
        return {}
    games, lineups, team_rows, player_rows = [], [], [], []
    for comp in sb_recent(json.loads(listing)):
        url = f"{SB}/data/matches/{comp['competition_id']}/{comp['season_id']}.json"
        body = client.cached(url)
        if body is None:
            continue
        for m in json.loads(body):
            home, away = m["home_team"], m["away_team"]
            key = dict(competition="Soccer/" + comp["competition_name"], season=comp["season_name"],
                       game_id=f"statsbomb-{m['match_id']}", date=m["match_date"])
            games.append({**key, "kickoff": m.get("kick_off", ""), "home": home["home_team_name"], "away": away["away_team_name"],
                          "home_score": m.get("home_score"), "away_score": m.get("away_score"),
                          "stage": (m.get("competition_stage") or {}).get("name", ""), "match_week": m.get("match_week", ""),
                          "venue": (m.get("stadium") or {}).get("name", ""), "referee": (m.get("referee") or {}).get("name", ""),
                          "home_manager": "; ".join(x.get("name", "") for x in home.get("managers", [])),
                          "away_manager": "; ".join(x.get("name", "") for x in away.get("managers", [])),
                          "source": "StatsBomb open data", "source_url": url})
            lurl = f"{SB}/data/lineups/{m['match_id']}.json"
            lbody = client.cached(lurl)
            for team in json.loads(lbody) if lbody else []:
                for p in team["lineup"]:
                    spells = p.get("positions", [])
                    role = "starter" if any(s.get("start_reason") == "Starting XI" for s in spells) else (
                        "used_sub" if spells else "unused")
                    lineups.append({**key, "team": team["team_name"], "player_id": p["player_id"], "player": p["player_name"],
                                    "jersey_number": p.get("jersey_number"), "role": role,
                                    "positions": "; ".join(s.get("position", "") for s in spells),
                                    "from": spells[0].get("from", "") if spells else "",
                                    "to": (spells[-1].get("to") or "") if spells else "",
                                    "cards": "; ".join(f"{c.get('card_type')} {c.get('time')}" for c in p.get("cards", [])),
                                    "source": "StatsBomb open data", "source_url": lurl})
            eurl = f"{SB}/data/events/{m['match_id']}.json"
            ebody = client.cached(eurl)
            if ebody is None:
                continue
            teams, players = sb_stats(json.loads(ebody))
            tail = dict(source="StatsBomb open data", source_url=eurl)
            for team, counts in teams.items():
                team_rows.append({**key, "team": team, **_stat_row(counts, SB_TEAM_FIELDS[5:-2]), **tail})
            for (team, pid, name), counts in players.items():
                player_rows.append({**key, "team": team, "player_id": pid, "player": name,
                                    **_stat_row(counts, SB_STAT_NAMES), **tail})
    out = root / "tables"
    for name, fields, rows in (("matches", SB_MATCH_FIELDS, games), ("lineups", SB_LINEUP_FIELDS, lineups),
                               ("team_match_stats", SB_TEAM_FIELDS, team_rows),
                               ("player_match_stats", SB_PLAYER_FIELDS, player_rows)):
        rows.sort(key=lambda r: (r["competition"], r["season"], r["date"], r["game_id"]))
        _write(out / f"sb_{name}.csv", fields, rows)
    return dict(matches=len(games), lineups=len(lineups), team_rows=len(team_rows), player_rows=len(player_rows))


# ------------------------------------------------------------------ coverage and provenance
def coverage(root: Path) -> list[dict]:
    out = []
    queue = _read(root / "tables" / "m11_queue.csv")
    matches = _read(root / "tables" / "m11_matches.csv")
    expected = Counter((r["competition"], r["season"]) for r in queue if r["played"] == "True")
    held = Counter((r["competition"], r["season"]) for r in queue if r["played"] == "True" and r["held_elsewhere"] == "True")
    found = Counter((r["competition"], r["season"]) for r in matches if r["status"] == "played")
    unscored = Counter((r["competition"], r["season"]) for r in matches if r["status"] != "played")
    per_table = {name: _read(root / "tables" / f"m11_{name}.csv") for name in ("matches", "lineups", "subs", "goals", "cards")}
    for name, rows in per_table.items():
        count = Counter((r["competition"], r["season"]) for r in rows)
        games = defaultdict(set)
        for r in rows:
            games[(r["competition"], r["season"])].add(r["game_id"])
        for key in sorted(expected):
            note = []
            if held[key]:
                note.append(f"{held[key]} more held in research/bulk_stats/soccer_r2, not re-downloaded")
            if unscored[key]:
                note.append(f"{unscored[key]} pages with no score (postponed or not yet entered)")
            if name == "lineups":
                full = Counter()
                for r in rows:
                    if (r["competition"], r["season"]) == key and r["role"] == "starter":
                        full[(r["game_id"], r["side"])] += 1
                both = {g for g, s in full if full[(g, "home")] >= 11 and full[(g, "away")] >= 11}
                note.append(f"{len(both)} games with both starting XIs")
            out.append(dict(competition=key[0], season=key[1], table=f"m11_{name}", rows=count[key],
                            games_expected=expected[key] - held[key],
                            games_found=found[key] if name == "matches" else len(games[key]), note="; ".join(note)))
    for name in ("matches", "lineups", "team_match_stats", "player_match_stats"):
        rows = _read(root / "tables" / f"sb_{name}.csv")
        groups = defaultdict(list)
        for r in rows:
            groups[(r["competition"], r["season"])].append(r)
        listed = Counter((r["competition"], r["season"]) for r in _read(root / "tables" / "sb_matches.csv"))
        for key, group in sorted(groups.items()):
            out.append(dict(competition=key[0], season=key[1], table=f"sb_{name}", rows=len(group),
                            games_expected=listed[key], games_found=len({r["game_id"] for r in group}),
                            note="games published in the open-data release, not the whole competition"))
    _write(root / "COVERAGE.csv", ("competition", "season", "table", "rows", "games_expected", "games_found", "note"), out)
    return out


PROVENANCE = """# Private soccer copies - provenance

Local, private use only. Not to be committed, published or passed on. Rows captured now are history, never
point-in-time evidence for an earlier forecast. No odds, lines or prices are stored in any table.

## Terms relied on (read through ml.bulk_history.fetch on 2026-12-08)
- 11v11.com, https://www.11v11.com/terms-and-conditions/ : "You may read, print and download it for private use. You
  may not commercialise or otherwise copy it without our permission." and "You may download information from the Site
  for your own personal use only. Except as otherwise expressly permitted under copyright law, no copying,
  redistribution, retransmission, publication or commercial exploitation of downloaded material will be permitted".
  No clause on robots, scrapers, automated access or data mining was found. robots.txt allows /matches/ and
  /competitions/.
- StatsBomb open data, https://raw.githubusercontent.com/statsbomb/open-data/master/LICENSE.pdf (8 September 2023):
  1.1 access "to be used for analysis, research"; 1.2.1 the User may not "edit, distort, distribute, reproduce, sell or
  in any way provide the data to any external or third party"; 1.4 publications of analysis must credit StatsBomb with
  its logo. Clause 2.2 asks users to register name and email at statsbomb.com/resource-centre before access; that has
  not been done by this download (no personal details are sent anywhere). The owner can register if they wish.
- A-Leagues, https://aleagues.com.au/terms-and-conditions/ part 11: "view, download and/or print a small number of
  copies of the content ... for your personal, non-commercial use". No match data was downloaded: the match pages hold
  no results without JavaScript and the session's permission classifier refused the match API calls.

## Files
- raw/ : bodies named by SHA-256; RECEIPTS.csv maps url to file. SOURCE_ATTEMPTS.csv lists refusals and failures.
- tables/m11_*.csv : 11v11 match header, line-ups, substitutions, goals, cards. tables/m11_queue.csv: every listed match.
- tables/sb_*.csv : StatsBomb matches, line-ups, and team and player counts derived from event files (periods 1-4).
- 11v11 pages already parsed in research/bulk_stats/soccer_r2 were not re-downloaded, except Premier League and
  Champions League 2025-26 and 2026-27: that round's parser stored no away starting line-ups.

## Not available from these sources
In European matches 11v11 lists line-ups, goals and cards for the English club only (a few exceptions), and for many
lower-league and cup matches only the score, venue and attendance.

11v11 has no Scottish Premiership, Ligue 2, La Liga, Serie A, Bundesliga or Ligue 1 league pages and lists no club
pre-season friendlies; it gives no shots, possession, xG or half-time score.

## Resume
python -m ml.bulk.private_soccer 11v11
python -m ml.bulk.private_soccer statsbomb
python -m ml.bulk.private_soccer build
"""


def build(root: Path) -> dict:
    result = dict(m11=build_11v11(root), statsbomb=build_statsbomb(root))
    result["coverage_rows"] = len(coverage(root))
    (root / "PROVENANCE.md").write_text(PROVENANCE, encoding="utf-8", newline="\n")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("11v11", "statsbomb", "build"))
    parser.add_argument("--root", type=Path, default=PRIVATE)
    parser.add_argument("--minutes", type=float)
    parser.add_argument("--until", default=(date.today() - timedelta(days=1)).isoformat(),
                        help="last match date to fetch (default: yesterday)")
    args = parser.parse_args(argv)
    if args.root.resolve().is_relative_to(ROOT.resolve()):
        parser.error("the private folder must be outside the repository")
    if args.step == "11v11":
        print(run_11v11(args.root, args.minutes, args.until))
    elif args.step == "statsbomb":
        print(run_statsbomb(args.root, args.minutes))
    else:
        print(build(args.root))


if __name__ == "__main__":
    main()
