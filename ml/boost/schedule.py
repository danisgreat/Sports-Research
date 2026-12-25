"""Recent schedule: when and where each team last played, so rest and travel are right for games after the saved ratings.

Dates, team names and grounds only. No score, line or price is stored or read here.

    python -m ml.boost.schedule RESULTS.csv ...     # add finished games (columns: sport,date,home,away and optionally competition,neutral)
"""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from ml.boost import kinds
from ml.boost import travel as T

TABLE = T.PLACES.parent / "recent_schedule.csv"
FIELDS = ("sport", "competition", "date", "home", "away", "neutral")
SAVED = date(2026, 12, 15)  # last day inside the saved ratings
# The table must reach this close to the game day, or a missing game would look like rest.
WEEKLY = {"American Football", "Rugby Union", "Rugby League", "Australian Rules"}
REACH = {"Basketball": 1, "Ice Hockey": 1, "Baseball": 1, "Tennis": 1}
AMERICAS = re.compile(
    r"\b(NBA|WNBA|NCAA|G[ -]League|NHL|AHL|ECHL|WHL|OHL|QMJHL|NFL|CFL|MLB|MLS|LMB|LNBP|USA|Canada|Mexic\w*|Liga MX|Brazil\w*|Brasil\w*|Argentin\w*|Chile\w*|Peru\w*|"
    r"Hondura\w*|Guatemal\w*|Salvador\w*|Costa Ric\w*|Panam\w*|Nicaragu\w*|Jamaica\w*|West Indies|Caribbean|Colombia\w*|Ecuador\w*|Bolivia\w*|Venezuel\w*|Urugua\w*|Paragua\w*|Dominican\w*|Puerto Rico|Libertadores|Sudamericana|CONCACAF|Triple-A)\b", re.I)
OCEANIA = re.compile(r"^(?:NBL|WNBL)$|\b(AFLW?|NRLW?|A-League|Australia\w*|New Zealand|Women's National Cricket League|Big Bash|WBBL|BBL|Sheffield Shield|Super Rugby)\b", re.I)


US_COLLEGE = re.compile(r"\b(?:ncaa\w*|college|national (?:hockey|basketball|football) (?:league|association)|major league \w+|pwhl|sdhl usa|nwsl|usl|ushl|sphl|nahl|cbb|cfb|wcbb|mens? college|"
                        r"triple[- ]a|double[- ]a|milb|minor league baseball|canadian football|w?nba|g[- ]league|unrivaled)\b", re.I)
SPORT_ZONE = {"American Football": "America/New_York", "Australian Rules": "Australia/Sydney"}


def local_start(game: dict) -> str | None:
    """The same start time written in the league's own time zone, so its calendar date is the one the results are filed under."""
    try:
        t = datetime.fromisoformat(str(game.get("scheduled_start") or ""))
    except ValueError:
        return None
    if t.tzinfo is None:
        return None
    comp = str(game.get("competition") or "")
    sport = game.get("sport")
    oceania = OCEANIA.search(comp) and not (sport == "Basketball" and re.search(r"\bw?bbl\b", comp, re.I))      # the basketball BBL is German
    zone = SPORT_ZONE.get(sport) or ("America/New_York" if AMERICAS.search(comp) or US_COLLEGE.search(comp) else "Australia/Sydney" if oceania else "UTC")
    return t.astimezone(ZoneInfo(zone)).isoformat()


_WOMEN = re.compile(r"\b(?:women|womens|woman|ladies|femen\w*|femin\w*|w)\b|\b(?:wnba|wnbl|wbbl|wpl|wcpl|aflw|nrlw|wsl|pwhl|wcba)\b", re.I)
_CITY = {"la": "los angeles", "ny": "new york"}
_NORTH_AMERICA = ("Basketball", "Ice Hockey", "Baseball", "American Football")


@lru_cache(maxsize=4096)
def _womens(competition: str) -> bool:
    text = competition.replace("'", "").replace("\u2019", "")
    return bool(_WOMEN.search(text)) or any(kinds.women(s, competition) for s in ("Soccer", "Basketball", "Cricket", "Ice Hockey", "Rugby Union", "Rugby League", "Australian Rules"))


def _key(name: str, competition: str = "", sport: str = "") -> str:
    """Women's sides are kept apart even where the results give both sides of a country or club the same name. "LA Clippers" = "Los Angeles Clippers"."""
    n = T.norm(name)
    first, _, rest = n.partition(" ")
    if sport in _NORTH_AMERICA and rest and first in _CITY:
        n = f"{_CITY[first]} {rest}"
    return n + " w" if not _WOMEN.search(n) and _womens(str(competition or "")) else n


@lru_cache(maxsize=1)
def table() -> tuple:
    """({(sport, team): [(day, home team, neutral)]}, {sport: last day}), oldest first."""
    teams, through = {}, {}
    if TABLE.is_file():
        with open(TABLE, encoding="utf8", newline="") as fh:
            for r in csv.DictReader(fh):
                day = date.fromisoformat(r["date"])
                through[r["sport"]] = max(through.get(r["sport"], day), day)
                for t in {_key(r["home"], r["competition"], r["sport"]), _key(r["away"], r["competition"], r["sport"])}:
                    teams.setdefault((r["sport"], t), []).append((day, r["home"], r["neutral"] == "1"))
    for v in teams.values():
        v.sort(key=lambda x: x[0])
    return teams, through


_KIND = re.compile(r"^(?:w|women|womens|ladies|u\d\d|ii|iii|b|jr|junior|juniors|reserves?|academy|2|3)$")
_PLAIN = {"fc", "cf", "sc", "bc", "bk", "hc", "kk", "cb", "club", "the", "de", "of", "basket", "basketball", "hockey", "rugby"}


def _words(name: str) -> set:
    return set(re.findall(r"\w+", name))


@lru_cache(maxsize=32)
def unclear(sport: str) -> set:
    """Names with no game after 15 December that share a distinctive word with a name first seen after it: the saved history and newer results
    may spell one club two ways. Joining them by guess mixed up clubs (Ajax with Jong Ajax), so their last game counts as not known."""
    teams, _ = table()
    names = {k[1]: v for k, v in teams.items() if k[0] == sport}
    if sport == "Soccer":                                   # hundreds of clubs are spelt two ways, some with no word in common ("Inter", "Internazionale")
        return {n for n, rows in names.items() if rows[-1][0] <= SAVED}
    tag = {n: {w for w in _words(n) if _KIND.match(w)} for n in names}
    core = {n: _words(n) - _PLAIN - tag[n] for n in names}
    seen = Counter(w for c in core.values() for w in c)
    new = {}
    for n, rows in names.items():
        if rows[0][0] > SAVED:
            for w in core[n]:
                new.setdefault(w, []).append(n)
    return {n for n, rows in names.items() if rows[-1][0] <= SAVED and any(tag[m] == tag[n] for w in core[n] if seen[w] <= 4 for m in new.get(w, ()))}


def _short(want: str, name: set) -> bool:
    """A city written short: "sa" for San Antonio (its first letters), "tor" for Toronto (its beginning)."""
    rest = [w for w in name]
    return len(want) <= 3 and (any(w.startswith(want) for w in rest) or len(want) >= 2 and any(sorted(want) == sorted(a[0] + b[0]) for a in rest for b in rest if a != b))


def team_rows(sport: str, name: str, competition: str = "") -> list:
    """Games of one team: exact name, or the only name in the sport that contains every word asked for. Empty when the club may also be listed
    under another spelling, because an old date would make the side look rested."""
    teams, _ = table()
    key = _key(name, competition, sport)
    if (sport, key) not in teams:
        want = _words(key)
        same = [k[1] for k in teams if k[0] == sport and want and bool(_WOMEN.search(k[1])) == bool(_WOMEN.search(key))]
        hit = [n for n in same if want <= _words(n)]
        if not hit and sport in _NORTH_AMERICA and len(want) > 1:
            hit = [n for n in same if (left := want - _words(n)) and len(left) == 1 and _short(next(iter(left)), _words(n) - want)]
        if len(hit) != 1:
            return []
        key = hit[0]
    return [] if key in unclear(sport) else teams[(sport, key)]


def _itself(sport: str, day: date, home: list, away: list) -> date | None:
    """The day of this very game, when the table already holds it one or two days before the requested day (a start time typed as noon instead of
    midnight does that). Only for sports where the same two sides cannot meet twice in three days, so a series of games is never touched."""
    if sport != "Soccer" and sport not in WEEKLY or not home or not away:
        return None
    (d, h, _), (d2, h2, _) = home[-1], away[-1]
    return d if (d, h) == (d2, h2) and (day - d).days <= 2 else None


def fill(game: dict, as_of: str | None = None) -> tuple[dict, list[str]]:
    """Add last-played dates (when known and not already given) and describe each side's travel. Never guesses a missing game. With `as_of`, only games
    before that day are known."""
    out, notes = dict(game), []
    try:
        day = date.fromisoformat(str(game.get("scheduled_start") or "")[:10])
    except ValueError:
        return out, notes
    sport = game.get("sport", "")
    through = table()[1].get(sport)
    if as_of and through is not None:
        through = min(through, date.fromisoformat(as_of) - timedelta(days=1))
    current = through is not None and (day - through).days <= REACH.get(sport, 3)
    kind = {"Basketball": "team", "Ice Hockey": "team", "American Football": "team", "Australian Rules": "team", "Rugby Union": "team"}.get(sport)
    base = lambda t: (T.find(sport, kind, t, day.isoformat()) or T.find(sport, kind, _key(t, "", sport), day.isoformat())) if kind else None
    site = None if game.get("neutral") else base(game.get("home", ""))
    known = {s: [r for r in team_rows(sport, str(game.get(s) or ""), game.get("competition", "")) if r[0] < day and (not as_of or r[0] <= through)] for s in ("home", "away")}
    same = _itself(sport, day, known["home"], known["away"])
    if same:
        known = {s: v[:-1] for s, v in known.items()}
        notes.append(f"the table lists these two sides against each other on {same}: read as this game, not as an earlier one. Check the start time")
    for side in ("home", "away"):
        name = str(game.get(side) or "")
        off = out.pop(f"{side}_rest_days", None)  # days off, as the owner writes them: 0 is a back-to-back
        if off is not None and not out.get(f"{side}_last_played"):
            out[f"{side}_last_played"] = (day - timedelta(days=int(off) + 1)).isoformat()
        rows = known[side]
        if rows and sport in WEEKLY and through < day - timedelta(days=1) and (through - rows[-1][0]).days >= 6:
            rows = []                                       # a side of a weekly league that is due a game, and the table stops before yesterday: it may have played since
        if day > SAVED and current and rows and not out.get(f"{side}_last_played"):
            out[f"{side}_last_played"] = rows[-1][0].isoformat()
        if current and rows and site and base(name):
            stops = [(d.toordinal(), base(h)) for d, h, neutral in rows if not neutral and base(h)]
            notes.append(T.words(name, T.load(stops[-6:], site, day.toordinal(), base(name))) + f", last played {(day - rows[-1][0]).days} day(s) earlier")
    if day > SAVED and not current:
        notes.append(f"recent schedule ends {through or 'before the saved ratings'}: rest days since then are not known")
    return out, notes


def add(paths) -> int:
    """Merge finished games into the table. Existing rows are kept; a repeated game is stored once."""
    rows = {}
    for p in ([TABLE] if TABLE.is_file() else []) + list(paths):
        with open(p, encoding="utf8", newline="") as fh:
            for r in csv.DictReader(fh):
                day = date.fromisoformat(str(r["date"])[:10]).isoformat()
                if not r["home"] or not r["away"]:
                    continue
                neutral = "1" if str(r.get("neutral") or "").strip().lower() in ("1", "1.0", "true") else "0"
                comp = r.get("competition") or ""
                rows[(r["sport"], day, _key(r["home"], comp, r["sport"]), _key(r["away"], comp, r["sport"]))] = (r["sport"], r.get("competition") or "", day, r["home"], r["away"], neutral)
    TABLE.parent.mkdir(parents=True, exist_ok=True)
    with open(TABLE, "w", encoding="utf8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(FIELDS)
        w.writerows(sorted(rows.values(), key=lambda r: (r[2], r[0], r[1], r[3])))
    table.cache_clear()
    unclear.cache_clear()
    return len(rows)


if __name__ == "__main__":
    print(add(sys.argv[1:]), "games in", TABLE)
