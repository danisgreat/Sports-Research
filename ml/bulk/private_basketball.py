"""Private, local-only basketball box scores: Spanish ACB and Italian LBA, 2025-26 and 2026-27 to date.

Owner instruction of 8 December 2026: "download everything locally and store everything locally for now". Nothing this
module writes goes into the repository: raw bodies and tables stay under ``~/sports_private_data/basketball``.

Every request goes through ``ml.bulk_history.fetch`` (robots checked for all eight AI agent names). Terms read on
8 December 2026 through the same fetcher:
- https://www.acb.com/es/liga/aviso-legal allows private download and storage for personal use, naming the source.
- https://www.legabasket.it/termini-e-condizioni allows personal, non-commercial use.
Pages read: ACB calendar pages (the site's own ``competicion`` / ``temporada`` filter parameters) and the match
statistics pages those calendars link; LBA championship, calendar and match endpoints that legabasket.it's own pages call, and
its match pages. No API key, token, login or third-party data host is used.
No odds, lines or prices are read; only the sporting columns named below are written.

    python -m ml.bulk.private_basketball --download acb      # one process per site; safe to re-run, cache by URL
    python -m ml.bulk.private_basketball --download lba
    python -m ml.bulk.private_basketball --build            # rebuild the tables from the cache, no network

Listing pages are cached like every other URL, so a re-run completes an interrupted download but does not look for
games played since the first run.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from ml.bulk_history import RECEIPT_FIELDS, _write, fetch

HOME = (Path.home() / "sports_private_data/basketball")

ACB = "https://acb.com/es/liga/calendario"
ACB_COMPETITIONS = {1: "Basketball/Liga ACB", 2: "Basketball/Copa del Rey", 3: "Basketball/Supercopa de Espana"}
ACB_SEASONS = {90: "2025-26", 91: "2026-27"}            # the site's own season ids
ACB_PHASES = {293: "quarterfinal", 292: "semifinal", 291: "final"}

LBA = "https://www.legabasket.it"
LBA_SEASONS = {2025: "2025-26", 2026: "2026-27"}
LBA_SERIES = {1: "Basketball/LBA Serie A", 5: "Basketball/Coppa Italia", 6: "Basketball/Supercoppa Italiana"}
LBA_SENIOR_SERIES = tuple(LBA_SERIES)                   # series 21 (Next Gen Cup) is an under-19 event: left out

GAP = {"acb": 1.7, "lba": 2.3}                          # legabasket.it asks Crawl-delay 2
NOT_HELD = (            # competition, season, why there are no rows (as the sites stood on 8 December 2026)
    ("Basketball/Copa del Rey", "2026-27", "no matches listed yet by the acb.com calendar"),
    ("Basketball/Coppa Italia", "2026-27", "no match days listed yet by the legabasket.it calendar"),
    ("Basketball/Liga ACB pre-season", "2025-26 and 2026-27", "not among the competitions acb.com publishes"),
    ("Basketball/LBA pre-season", "2025-26 and 2026-27", "not among the championships legabasket.it publishes"),
    ("Basketball/Minicopa Endesa", "2025-26 and 2026-27", "youth event: not downloaded"),
    ("Basketball/Next Gen Cup", "2025-26 and 2026-27", "under-19 event: not downloaded"),
)

KEY = ("competition", "season", "game_id", "date")
SRC = ("source", "source_url")
STAT = ("points", "two_made", "two_att", "three_made", "three_att", "ft_made", "ft_att", "off_reb", "def_reb", "tot_reb",
        "assists", "steals", "turnovers", "blocks", "blocks_received", "dunks", "fouls", "fouls_drawn", "plus_minus",
        "rating")
EXTRA = ("fouls_technical_tc1", "fouls_flagrant_fla", "oer")            # LBA only
GAMES_FIELDS = KEY + ("tipoff_utc", "phase", "round", "status", "home_team", "away_team", "home_team_id", "away_team_id",
                      "home_pts", "away_pts", "home_q1", "home_q2", "home_q3", "home_q4", "away_q1", "away_q2",
                      "away_q3", "away_q4", "ot_periods", "home_ot_pts", "away_ot_pts", "venue", "attendance",
                      "referees", "home_coach", "away_coach", "home_assistants", "away_assistants", "note") + SRC
TEAM_FIELDS = KEY + ("team", "team_id", "side", "opponent") + STAT + EXTRA + SRC
TEAM_PERIOD_FIELDS = KEY + ("team", "team_id", "side", "period") + STAT + SRC
PLAYER_FIELDS = KEY + ("team", "team_id", "side", "player_id", "player", "shirt", "position", "starter",
                       "seconds") + STAT + EXTRA + SRC
PLAYER_PERIOD_FIELDS = KEY + ("team", "team_id", "side", "period", "player_id", "player", "seconds") + STAT + SRC
OFFICIAL_FIELDS = KEY + ("official", "order") + SRC
COACH_FIELDS = KEY + ("team", "team_id", "side", "coach", "role") + SRC
TABLES = {"GAMES": GAMES_FIELDS, "TEAM_GAME_STATS": TEAM_FIELDS, "TEAM_PERIOD_STATS": TEAM_PERIOD_FIELDS,
          "PLAYER_GAME_STATS": PLAYER_FIELDS, "PLAYER_PERIOD_STATS": PLAYER_PERIOD_FIELDS,
          "OFFICIALS": OFFICIAL_FIELDS, "COACHES": COACH_FIELDS}

ACB_STAT = {"points": "points", "two_made": "twoPointersMade", "two_att": "twoPointersAttempted",
            "three_made": "threePointersMade", "three_att": "threePointersAttempted", "ft_made": "freeThrowsMade",
            "ft_att": "freeThrowsAttempted", "off_reb": "offRebounds", "def_reb": "defRebounds",
            "tot_reb": "totalRebounds", "assists": "assists", "steals": "steals", "turnovers": "turnovers",
            "blocks": "blocks", "blocks_received": "receivedBlocks", "dunks": "dunks", "fouls": "personalFouls",
            "fouls_drawn": "foulsDrawn", "plus_minus": "plusMinus", "rating": "rating"}
LBA_STAT = {"points": "pun", "two_made": "t2_r", "two_att": "t2_t", "three_made": "t3_r", "three_att": "t3_t",
            "ft_made": "tl_r", "ft_att": "tl_t", "off_reb": "rimbalzi_o", "def_reb": "rimbalzi_d",
            "tot_reb": "rimbalzi_t", "assists": "ass", "steals": "palle_r", "turnovers": "palle_p",
            "blocks": "stoppate_dat", "blocks_received": "stoppate_sub", "dunks": "sc", "fouls": "falli_c",
            "fouls_drawn": "falli_sf", "plus_minus": "plus_minus", "rating": "val_lega",
            "fouls_technical_tc1": "falli_tc1", "fouls_flagrant_fla": "falli_fla", "oer": "val_oer"}


# ------------------------------------------------------------------ cached, polite access
class Getter:
    """One site's downloader. A URL already in the index is read from the cache and never requested again."""

    def __init__(self, site: str, home: Path = HOME, offline: bool = False):
        self.site, self.offline = site, offline
        self.raw = Path(home) / "raw"
        self.raw.mkdir(parents=True, exist_ok=True)
        self.index_path = self.raw / f"url_index_{site}.jsonl"
        self.fail_path = self.raw / f"failures_{site}.jsonl"
        self.index = {r["url"]: r for r in _jsonl(self.index_path)}
        self.last = 0.0
        self.new = 0

    def get(self, url: str) -> bytes | None:
        row = self.index.get(url)
        if row and (self.raw / row["cache_file"]).exists():
            return (self.raw / row["cache_file"]).read_bytes()
        if self.offline:
            return None
        for attempt, backoff in enumerate((30, 120, 0), start=1):
            time.sleep(max(0.0, self.last + GAP[self.site] - time.monotonic()))
            receipts: list = []
            try:
                body = fetch(url, self.raw, f"private-basketball-{self.site}", receipts)
            except Exception as exc:      # a refusal or a 4xx stays refused; only 429, 5xx and timeouts are retried
                text = f"{type(exc).__name__}: {exc}"[:300]
                _append_jsonl(self.fail_path, dict(url=url, at=_now(), attempt=attempt, error=text))
                code = getattr(exc, "code", None)
                retry = code == 429 or (code or 0) >= 500 or isinstance(exc, (TimeoutError, ConnectionError)) \
                    or (code is None and type(exc).__name__ == "URLError")
                self.last = time.monotonic()
                if not retry or attempt == 3:
                    print("FAILED", url, text, flush=True)
                    return None
                time.sleep(backoff)
                continue
            self.last = time.monotonic()
            self.new += 1
            self.index[url] = receipts[-1]
            _append_jsonl(self.index_path, receipts[-1])
            return body
        return None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text("utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def _append_jsonl(path: Path, row: dict) -> None:
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


# ------------------------------------------------------------------ page parsing
_PUSH = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')


def rsc_text(page: str) -> str:
    """The data stream a Next.js app-router page embeds in itself."""
    return "".join(json.loads(p) for p in _PUSH.findall(page))


def next_data(page: str) -> dict:
    """The ``__NEXT_DATA__`` object of a Next.js pages-router page."""
    start = page.index(">", page.index('id="__NEXT_DATA__"')) + 1
    return json.loads(page[start:page.index("</script>", start)])


def _object_after(text: str, marker: str) -> dict | None:
    """The first JSON object that follows ``marker`` (a later repeat of the key may be a "$..." reference string)."""
    at = text.find(marker + "{")
    if at < 0:
        return None
    return json.JSONDecoder().raw_decode(text[at + len(marker):])[0]


def acb_calendar(page: str) -> list[dict]:
    """Matches of one ACB calendar page (one competition, one season), with the site's match links."""
    text = rsc_text(page)
    at = text.find('{"availableFilters"')
    if at < 0:
        return []
    data = json.JSONDecoder().raw_decode(text[at:])[0]
    comp, season = data["selectedFilters"]["competition"], data["selectedFilters"]["season"]
    links = {int(i): u for u, i in re.findall(r'(https://live\.acb\.com/partidos/[a-z0-9-]+-(\d+)/estadisticas)', page + text)}

    def team(ref):
        return data["teams"][int(ref.rsplit(":", 1)[1])] if isinstance(ref, str) else ref

    out = []
    for rnd in data["rounds"]:
        sub = rnd.get("subphase") or {}
        phase = ACB_PHASES.get(sub.get("id"), "regular" if not sub else f"subphase {sub.get('id')}")
        if comp == 1 and phase != "regular":
            phase = "playoff " + phase
        number = rnd.get("roundNumber")
        label = f"game {sub['subphaseNumber']}" if sub.get("subphaseNumber") else (f"round {number}" if not sub else "")
        for m in rnd["matches"]:
            home, away = team(m["homeTeam"]), team(m["awayTeam"])
            out.append(dict(game_id=m["id"], competition_id=comp, season_id=season, phase=phase, round=label,
                            tipoff_utc=m.get("startDateTime") or "", status=m.get("matchStatus") or "",
                            home_team=home["fullName"], away_team=away["fullName"], home_team_id=home.get("clubId"),
                            away_team_id=away.get("clubId"), home_pts=m.get("homeTeamScore"),
                            away_pts=m.get("awayTeamScore"), url=links.get(m["id"], "")))
    return out


def _local_date(iso: str, zone: str) -> str:
    if not iso:
        return ""
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ZoneInfo(zone)).date().isoformat()


def _seconds(clock: str) -> str:
    if not clock or ":" not in clock:
        return ""
    minutes, seconds = clock.split(":")[:2]
    return int(minutes) * 60 + int(seconds)


def _stats(row: dict, names: dict) -> dict:
    return {ours: ("" if row.get(theirs) is None else row.get(theirs)) for ours, theirs in names.items()}


def _quarters(home: list, away: list) -> dict:
    """home/away points by period (1-4 = quarters, 5+ = overtime) into the GAMES columns."""
    out = {}
    for side, scores in (("home", home), ("away", away)):
        for n in range(4):
            out[f"{side}_q{n + 1}"] = scores[n] if n < len(scores) else ""
        out[f"{side}_ot_pts"] = sum(scores[4:]) if len(scores) > 4 else ""
    out["ot_periods"] = max(len(home) - 4, 0) if home else ""
    return out


def acb_game(page: str, listing: dict) -> dict:
    """All rows of one ACB match statistics page; ``listing`` is its calendar entry."""
    text = rsc_text(page)
    stats = _object_after(text, '"initialStatistics":')
    header = _object_after(text, '"initialMatchHeader":')
    rows = {name: [] for name in TABLES}
    if not stats or not header or not stats.get("teamBoxscores"):
        return rows
    url = listing["url"]
    base = dict(competition=ACB_COMPETITIONS[listing["competition_id"]], season=ACB_SEASONS[listing["season_id"]],
                game_id=f"acb:{listing['game_id']}", date=_local_date(header.get("start") or listing["tipoff_utc"], "Europe/Madrid"),
                source="acb.com", source_url=url)
    periods = sorted(header.get("quarterScores") or [], key=lambda q: q["quarter"])
    game = dict(base, tipoff_utc=header.get("start", ""), phase=listing["phase"], round=listing["round"],
                status=header.get("status", ""), home_team=listing["home_team"], away_team=listing["away_team"],
                home_team_id=listing["home_team_id"], away_team_id=listing["away_team_id"],
                home_pts=header.get("currentHomeScore"), away_pts=header.get("currentAwayScore"),
                venue=stats.get("arena") or "", attendance=stats.get("attendance") if stats.get("attendance") else "",
                referees="; ".join(stats.get("referees") or []), note="",
                **_quarters([q["home"] for q in periods], [q["away"] for q in periods]))
    by_club = {box["team"]["clubId"]: box for box in stats["teamBoxscores"]}
    boxes = [by_club.get(listing["home_team_id"]), by_club.get(listing["away_team_id"])]
    if None in boxes:
        boxes = stats["teamBoxscores"][:2]
        game["note"] = "box score order used for home/away: club ids differ from the calendar"
    for side, box, opponent in (("home", boxes[0], boxes[1]), ("away", boxes[1], boxes[0])):
        team = dict(team=box["team"]["fullName"], team_id=box["team"].get("clubId"), side=side)
        game[f"{side}_coach"] = box.get("headCoach") or ""
        game[f"{side}_assistants"] = "; ".join(box.get("assistantCoaches") or [])
        for role, names in (("head coach", [box.get("headCoach")]), ("assistant coach", box.get("assistantCoaches") or [])):
            rows["COACHES"] += [dict(base, **team, coach=n, role=role) for n in names if n]
        for period in box.get("statsByPeriods") or []:
            number, data = period["quarter"], period["stats"]
            total = data.get("total") or {}
            if number == 0:
                rows["TEAM_GAME_STATS"].append(dict(base, **team, opponent=opponent["team"]["fullName"],
                                                    **_stats(total, ACB_STAT)))
            else:
                rows["TEAM_PERIOD_STATS"].append(dict(base, **team, period=number, **_stats(total, ACB_STAT)))
            for line in data.get("players") or []:
                who = line["player"]
                name = f"{who.get('firstName') or ''} {who.get('lastName') or ''}".strip() or who.get("nickname", "")
                common = dict(base, **team, player_id=who.get("id"), player=name,
                              seconds=_seconds(line.get("playTime") or ""), **_stats(line, ACB_STAT))
                if number == 0:
                    rows["PLAYER_GAME_STATS"].append(dict(common, shirt=who.get("shirtNumber", ""),
                                                          position=who.get("gameRole") or "",
                                                          starter="Y" if line.get("isStarted") else "N"))
                else:
                    rows["PLAYER_PERIOD_STATS"].append(dict(common, period=number))
    rows["OFFICIALS"] = [dict(base, official=n, order=i) for i, n in enumerate(stats.get("referees") or [], start=1)]
    rows["GAMES"] = [game]
    return rows


def lba_data(body: str) -> dict:
    """The match object, from a match page or from the JSON the match page requests itself."""
    if body.lstrip().startswith("{"):
        return json.loads(body)
    return next_data(body)["props"]["pageProps"].get("game") or {}


def lba_game(page: str, url: str, championship: dict, listing: dict | None = None) -> dict:
    """All rows of one LBA match; ``championship`` is the entry of the site's championship list."""
    data = lba_data(page)
    match = data.get("match") or {}
    rows = {name: [] for name in TABLES}
    if not match:
        return rows
    scores = data.get("scores") or {}
    base = dict(competition=LBA_SERIES[championship["championship_series_id"]], season=LBA_SEASONS[championship["year"]],
                game_id=f"lba:{match['id']}", date=(match.get("match_datetime") or "")[:10], source="legabasket.it",
                source_url=url)
    referees = [" ".join(filter(None, (r.get("name"), r.get("surname")))) for r in data.get("referees") or []]
    home = [match.get(f"q{n}_hs") or 0 for n in range(1, 5)]
    away = [match.get(f"q{n}_vs") or 0 for n in range(1, 5)]
    note = []
    overtime = (match.get("ot_hs") or 0, match.get("ot_vs") or 0)
    quarters = _quarters(home, away)
    if any(overtime):            # the site gives one overtime total, not the number of overtime periods
        quarters.update(home_ot_pts=overtime[0], away_ot_pts=overtime[1], ot_periods="")
        note.append("overtime total published; period count not published")
    if not any(home + away):
        quarters = {k: "" for k in quarters}
        note.append("no period scores published")
    elif (sum(home) + overtime[0], sum(away) + overtime[1]) != (match.get("home_final_score"), match.get("visitor_final_score")):
        note.append("period scores do not add to the final; kept as published")
    phase = championship.get("ctype_name") or ""
    utc = ""
    if match.get("match_datetime"):
        utc = datetime.fromisoformat(match["match_datetime"]).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    game = dict(base, tipoff_utc=utc, phase=phase, round=match.get("day_name") or (listing or {}).get("day_name", ""),
                status="FINALIZED" if str(match.get("game_status")) == "2" else f"status {match.get('game_status')}",
                home_team=match.get("h_team_name"), away_team=match.get("v_team_name"), home_team_id=match.get("h_team_id"),
                away_team_id=match.get("v_team_id"), home_pts=match.get("home_final_score"),
                away_pts=match.get("visitor_final_score"), venue=match.get("plant_name") or "",
                attendance=match.get("spectators") or "", referees="; ".join(referees),
                home_coach=match.get("home_coach_fullname") or "", away_coach=match.get("visitor_coach_fullname") or "",
                home_assistants="", away_assistants="", **quarters)
    boxed = 0
    for side, key, other, prefix in (("home", "ht", "away_team", "home"), ("away", "vt", "home_team", "visitor")):
        team = dict(team=game[f"{side}_team"], team_id=game[f"{side}_team_id"], side=side)
        coach = match.get(f"{prefix}_coach_fullname")
        if coach:
            rows["COACHES"].append(dict(base, **team, coach=coach, role="head coach"))
        box = scores.get(key) or {}
        totals = box.get("totals") or {}
        players = box.get("rows") or []
        if not players or not any(p.get("sec") or p.get("pun") for p in players):
            continue
        boxed += 1
        rows["TEAM_GAME_STATS"].append(dict(base, **team, opponent=game[other], **_stats(totals, LBA_STAT)))
        for p in players:
            rows["PLAYER_GAME_STATS"].append(dict(
                base, **team, player_id=p.get("player_id"),
                player=f"{p.get('player_name') or ''} {p.get('player_surname') or ''}".strip(), shirt=p.get("player_num", ""),
                position="", starter="Y" if str(p.get("sf")) == "1" else "N", seconds=p.get("sec", ""), **_stats(p, LBA_STAT)))
    if boxed < 2:
        note.append("no box score published")
    game["note"] = "; ".join(note)
    rows["OFFICIALS"] = [dict(base, official=n, order=i) for i, n in enumerate(referees, start=1)]
    rows["GAMES"] = [game]
    return rows


# ------------------------------------------------------------------ what to fetch
def acb_listing(getter: Getter) -> list[dict]:
    out = []
    for season in ACB_SEASONS:
        for comp in ACB_COMPETITIONS:
            url = f"{ACB}?competicion={comp}&temporada={season}"
            if comp == 1:                       # the URL form the site itself shows for the league
                url = f"{ACB}?temporada={season}"
            body = getter.get(url)
            if body is None:
                continue
            games = acb_calendar(body.decode("utf-8", "replace"))
            games = [g for g in games if g["competition_id"] == comp and g["season_id"] == season]
            for g in games:
                g["calendar_url"] = url
            print(f"acb competition {comp} season {season}: {len(games)} listed, "
                  f"{sum(g['status'] == 'FINALIZED' for g in games)} final", flush=True)
            out += games
    return out


def lba_listing(getter: Getter) -> list[dict]:
    """Every match of the senior championships of the two seasons, from the endpoints legabasket.it's pages call."""
    out = []
    for year in LBA_SEASONS:
        body = getter.get(f"{LBA}/api/championships/get-championships?s={year}&items=1000")
        if body is None:
            continue
        for champ in json.loads(body)["competitions"]:
            if champ["championship_series_id"] not in LBA_SENIOR_SERIES:
                continue
            base = f"{LBA}/api/championships/get-championships-calendar-by-id?id={champ['id']}"
            first = getter.get(base)
            if first is None:
                continue
            for day in (json.loads(first).get("filters") or {}).get("days") or []:
                url = f"{base}&d={day['event_serial']}"
                body = getter.get(url)
                if body is None:
                    continue
                for m in json.loads(body).get("matches") or []:
                    out.append(dict(championship=champ, game_id=m["id"], status=str(m.get("game_status")),
                                    day_name=m.get("day_name", ""), datetime=m.get("match_datetime") or "",
                                    home_team=m.get("h_team_name"), away_team=m.get("v_team_name"),
                                    home_pts=m.get("home_final_score"), away_pts=m.get("visitor_final_score"),
                                    calendar_url=url))
    unique = {m["game_id"]: m for m in out}
    return list(unique.values())


def lba_urls(getter: Getter) -> dict:
    """Match-page address per id: the site's sitemap where it lists the match, else the bare /game/<id> address."""
    body = getter.get(f"{LBA}/games.xml")
    listed = {}
    if body:
        for url, gid in re.findall(r"<loc>(https://www\.legabasket\.it/game/(\d+)[^<]*)</loc>", body.decode("utf-8", "replace")):
            listed[int(gid)] = url
    return listed


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def lba_url(entry: dict, listed: dict) -> str:
    """The sitemap's address, else the site's own /game/<id>/<home>-<away> form for a match the sitemap omits."""
    return listed.get(entry["game_id"]) or \
        f"{LBA}/game/{entry['game_id']}/{_slug(entry['home_team'])}-{_slug(entry['away_team'])}"


def lba_referenced(pages: list[bytes], listing: list[dict]) -> list[int]:
    """Match ids that downloaded match pages point to (recent-results data) but the calendar no longer shows, within
    the id range of a championship's calendar: for example results voided when a club was excluded. Ids are only ever
    taken from the site's own pages, never counted up."""
    shown = {m["game_id"] for m in listing}
    spans: dict = {}
    for m in listing:
        low, high = spans.get(m["championship"]["id"], (m["game_id"], m["game_id"]))
        spans[m["championship"]["id"]] = (min(low, m["game_id"]), max(high, m["game_id"]))
    found = set()
    for body in pages:
        game = lba_data(body.decode("utf-8", "replace"))
        found |= {r.get("match_id") for r in game.get("prev_matches") or []}
    return sorted(g for g in found - shown if g and any(low <= g <= high for low, high in spans.values()))


def lba_match(getter: Getter, entry: dict, listed: dict) -> tuple[str, bytes | None]:
    """The match page; where the page was served without its match data, the endpoint that page calls for it."""
    url = lba_url(entry, listed)
    body = getter.get(url)
    if body is not None and not lba_data(body.decode("utf-8", "replace")).get("match"):
        url = f"{LBA}/api/championships/get-championships-matches-by-id?id={entry['game_id']}"
        body = getter.get(url)
    return url, body


def download(site: str, home: Path = HOME) -> dict:
    getter = Getter(site, home)
    if site == "acb":
        listing = [g for g in acb_listing(getter) if g["status"] == "FINALIZED"]
        targets = [g["url"] for g in listing if g["url"]]
    else:
        listed = lba_urls(getter)
        listing = lba_listing(getter)
        targets = [m for m in listing if m["status"] == "2"]
    print(f"{site}: {len(targets)} match pages wanted", flush=True)
    got = 0
    pages = []
    for n, target in enumerate(targets, start=1):
        body = getter.get(target) if site == "acb" else lba_match(getter, target, listed)[1]
        got += body is not None
        if body is not None and site == "lba":
            pages.append(body)
        if n % 25 == 0:
            print(f"{site}: {n}/{len(targets)} ({got} held, {getter.new} new requests)", flush=True)
    if site == "lba":
        extra = lba_referenced(pages, listing)
        print(f"lba: {len(extra)} further match ids referenced by those pages: {extra}", flush=True)
        for gid in extra:
            getter.get(f"{LBA}/game/{gid}")
    result = dict(site=site, wanted=len(targets), held=got, new_requests=getter.new)
    print(result, flush=True)
    return result


# ------------------------------------------------------------------ tables from the cache
def build(home: Path = HOME) -> dict:
    home = Path(home)
    rows = {name: [] for name in TABLES}
    coverage = []

    def add(found: dict) -> None:
        for name, part in found.items():
            rows[name] += part

    def cover(competition, season, listing, extra):
        final = {f"{g['prefix']}:{g['game_id']}" for g in listing if g["final"]}
        for name in TABLES:
            part = [r for r in rows[name] if r["competition"] == competition and r["season"] == season]
            ids = {r["game_id"] for r in part}
            note = f"{len(listing)} listed by the site's calendar"
            if "PERIOD" in name and any(g["prefix"] == "lba" for g in listing):
                note += "; per-period team and player stats are not on the LBA match pages (quarter scores are in GAMES)"
            elif final - ids:
                note += f"; {len(final - ids)} final games without rows"
            if extra:
                note += f"; plus {extra} matches the calendar no longer shows (not counted in games_found)"
            coverage.append(dict(competition=competition, season=season, table=name, rows=len(part),
                                 games_expected=len(final), games_found=len(final & ids), note=note))

    acb = Getter("acb", home, offline=True)
    groups: dict = {}
    for entry in acb_listing(acb):
        key = (ACB_COMPETITIONS[entry["competition_id"]], ACB_SEASONS[entry["season_id"]])
        entry["final"], entry["prefix"] = entry["status"] == "FINALIZED", "acb"
        groups.setdefault(key, []).append(entry)
        if not entry["final"] or not entry["url"]:
            continue
        body = acb.get(entry["url"])
        if body is None:
            continue
        found = acb_game(body.decode("utf-8", "replace"), entry)
        if found["GAMES"]:
            game = found["GAMES"][0]
            if (game["home_pts"], game["away_pts"]) != (entry["home_pts"], entry["away_pts"]):
                game["note"] = "; ".join(filter(None, (game["note"], "final differs from the calendar page")))
        add(found)

    lba = Getter("lba", home, offline=True)
    listed = lba_urls(lba)
    lba_calendar = lba_listing(lba)
    champs = {m["championship"]["id"]: m["championship"] for m in lba_calendar}
    voided: dict = {}
    pages = [lba_match(lba, m, listed)[1] for m in lba_calendar if m["status"] == "2"]
    for gid in lba_referenced([b for b in pages if b], lba_calendar):
        url = f"{LBA}/game/{gid}"
        body = lba.get(url)
        if body is None:
            continue
        match = lba_data(body.decode("utf-8", "replace")).get("match") or {}
        champ = champs.get(match.get("championship_id"))
        if champ is None or str(match.get("game_status")) != "2":
            continue
        found = lba_game(body.decode("utf-8", "replace"), url, champ)
        if not found["GAMES"]:
            continue
        game = found["GAMES"][0]
        game["note"] = "; ".join(filter(None, (game["note"], "not in the site calendar (voided or withdrawn result)")))
        voided[(game["competition"], game["season"])] = voided.get((game["competition"], game["season"]), 0) + 1
        add(found)
    for entry in lba_calendar:
        champ = entry["championship"]
        key = (LBA_SERIES[champ["championship_series_id"]], LBA_SEASONS[champ["year"]])
        entry["final"], entry["prefix"] = entry["status"] == "2", "lba"
        groups.setdefault(key, []).append(entry)
        if not entry["final"]:
            continue
        url, body = lba_match(lba, entry, listed)
        if body is None:
            continue
        found = lba_game(body.decode("utf-8", "replace"), url, champ, entry)
        if found["GAMES"]:
            game = found["GAMES"][0]
            if (game["home_pts"], game["away_pts"]) != (entry["home_pts"], entry["away_pts"]):
                game["note"] = "; ".join(filter(None, (game["note"], "final differs from the calendar listing")))
        add(found)

    for (competition, season), listing in sorted(groups.items()):
        cover(competition, season, listing, voided.get((competition, season), 0))

    coverage += [dict(competition=c, season=season, table="ALL", rows=0, games_expected="", games_found=0, note=why)
                 for c, season, why in NOT_HELD
                 if not any(r["competition"] == c and r["season"] == season for r in rows["GAMES"])]
    for name, fields in TABLES.items():
        rows[name].sort(key=lambda r: (r["competition"], r["season"], r["date"], str(r["game_id"])))
        _write(home / "tables" / f"{name}.csv", fields, rows[name])
    _write(home / "COVERAGE.csv", ("competition", "season", "table", "rows", "games_expected", "games_found", "note"), coverage)
    receipts, attempts = [], []
    for site in GAP:
        receipts += _jsonl(home / "raw" / f"url_index_{site}.jsonl")
        attempts += [dict(url=r["url"], at=r.get("retrieved_at", ""), site=site, outcome="OK", detail=r["sha256"])
                     for r in _jsonl(home / "raw" / f"url_index_{site}.jsonl")]
        attempts += [dict(url=r["url"], at=r["at"], site=site, outcome="FAILED", detail=r["error"])
                     for r in _jsonl(home / "raw" / f"failures_{site}.jsonl")]
    attempts += [dict(url=r["url"], at=r.get("at", ""), site=r.get("site", ""), outcome=r["outcome"], detail=r["detail"])
                 for r in _jsonl(home / "raw" / "other_attempts.jsonl")]
    _write(home / "RECEIPTS.csv", RECEIPT_FIELDS, receipts + _jsonl(home / "raw" / "other_receipts.jsonl"))
    _write(home / "SOURCE_ATTEMPTS.csv", ("url", "at", "site", "outcome", "detail"), attempts)
    return {name: len(part) for name, part in rows.items()}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--download", choices=sorted(GAP), help="fetch one site's missing pages")
    parser.add_argument("--build", action="store_true", help="rebuild the tables from the cache (no network)")
    parser.add_argument("--home", type=Path, default=HOME)
    args = parser.parse_args(argv)
    if not args.download and not args.build:
        parser.error("give --download acb|lba and/or --build")
    if args.download:
        download(args.download, args.home)
    if args.build:
        print(build(args.home))


if __name__ == "__main__":
    main()
