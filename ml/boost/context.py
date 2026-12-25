"""Map REQ-v7 information to the recovered price-independent model interfaces.

The first checklist column records model inputs. The second records useful
manual checks from REQUEST_INFO.md and the sport reports. Those checks are
never passed on as if the recovered score models used them.
"""

import re
from datetime import date

from ml.one_chat_ops import PrepareError, _side

CHECKLIST = {
    "Basketball": (("neutral",), ("lineups", "injuries", "rest")),
    "Soccer": (("neutral",), ("lineups", "injuries", "weather", "referee")),
    "Cricket": (("venue", "city"), ("batting first", "toss", "lineups", "weather")),
    "Tennis": (("surface", "best_of", "round"), ("injuries", "rest")),
    "Ice Hockey": (("neutral",), ("goalies", "injuries", "rest")),
    "Baseball": (
        ("neutral", "home_starter", "away_starter"),
        ("lineups", "weather", "umpire"),
    ),
    "American Football": (("neutral",), ("qb", "injuries", "weather")),
    "Rugby League": (("neutral",), ("lineups", "injuries", "rest")),
    "Rugby Union": (("neutral",), ("lineups", "injuries", "weather")),
    "Australian Rules": (
        ("neutral", "venue", "venue_state", "stage"),
        ("lineups", "injuries", "weather"),
    ),
}
# Short and sponsors' names of cricket grounds, as the results spell them
GROUNDS = {"scg": "Sydney Cricket Ground", "mcg": "Melbourne Cricket Ground", "gabba": "Brisbane Cricket Ground", "optus stadium": "Perth Stadium", "waca ground": "WACA",
           "blundstone arena": "Bellerive Oval", "ninja stadium": "Bellerive Oval", "docklands stadium": "Marvel Stadium", "docklands": "Marvel Stadium", "chinnaswamy": "M Chinnaswamy Stadium",
           "chinnaswamy stadium": "M Chinnaswamy Stadium", "premadasa": "R Premadasa Stadium", "premadasa stadium": "R Premadasa Stadium"}
IDENTITY = ("sport", "competition", "home", "away", "scheduled_start")
_MARKET = re.compile(
    r"[@;\r\n]|\b(?:prices?|odds|open(?:ing)?|clos(?:e|ing)|book(?:maker)?|bet time|notes)\s*:"
    r"|(?<!\w)[+-]\d{3,}\b|\b\d+\.\d+\b",
    re.IGNORECASE,
)
_NEUTRAL = re.compile(
    r"(?:^|[\s,(])neutral(?:\s+(?:venue|ground|site))?\)?\s*$", re.IGNORECASE
)


def _clean(value):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return None
    text = str(value).strip()
    return text if text and not _MARKET.search(text) else None


def _unique(values):
    choices = {v.casefold(): v for v in values if v}
    return next(iter(choices.values())) if len(choices) == 1 else None


def _surface(s):
    s = re.sub(r"\b(?:in|out)doors?\b|[\s()/-]+", "", s.lower())
    return (
        re.sub(r"court$", "", s).title()
        if re.fullmatch(r"(hard|clay|grass|carpet)(court)?", s)
        else None
    )


def _best_of(s):
    match = re.fullmatch(
        r"(?:best[ -]*of[ -]*|bo\s*)?([35])(?:\s+sets?)?", s, re.IGNORECASE
    )
    return match[1] if match else None


def _round(s):
    if re.fullmatch(r"Q[1-4]|QF|SF|F|RR|R(?:[1-4]|8|16|32|64|128)", s, re.IGNORECASE):
        return s.upper()
    if re.fullmatch(
        r"(?:quarter|semi)?[ -]?finals?|round(?: of)? \d+|qualif(?:ying|ication|iers?)(?: (?:round )?[1-4]| final)?",
        s,
        re.IGNORECASE,
    ):
        return s
    return None


def _starters(game, info):
    pitchers = {k: [_clean(game.get(k))] for k in ("home_starter", "away_starter")}
    for label in ("starting pitchers", "starters"):
        for value in info.get(label, ()):
            if not isinstance(value, str):
                continue
            for entry in value.split(";"):
                # "Yankees = Gerrit Cole", "Yankees: Gerrit Cole"; "(RHP, 2.95 ERA)" is a note about the player
                m = re.fullmatch(r"([^=:]+)[=:]([^=:]+)", re.sub(r"\([^()]*\)", " ", entry))
                if not m:
                    continue
                team, player = m[1], m[2]
                try:
                    side = _side(
                        team.strip(), game.get("home", ""), game.get("away", "")
                    )
                except PrepareError:
                    continue
                pitchers[side.lower() + "_starter"].append(_clean(player))
    return {k: _unique(v) for k, v in pitchers.items()}


def _rest(game, info):
    """`Rest: Spurs 0 (back-to-back); Raptors 2` (days off before this game), or `Rest: Spurs = 2026-12-21` (the date last played)."""
    found = {k: [_clean(game.get(k))] for k in ("home_last_played", "away_last_played")}
    found |= {"home_rest_days": [], "away_rest_days": []}
    for value in info.get("rest", ()):
        for entry in re.split(r"[;,]", value) if isinstance(value, str) else ():
            m = re.fullmatch(r"\s*(.+?)\s*(?:[=:]?\s*(\d{4}-\d\d-\d\d)|[\s=:]+(\d{1,2})\s*(?:days?(?: off| rest)?)?|[\s=:]+(?:on )?(?:a |the )?(back[- ]to[- ]back|b2b))\s*(?:\([^()]*\))?\s*", entry, re.I)
            if not m:
                continue
            try:
                side = _side(m[1], game.get("home", ""), game.get("away", "")).lower()
                if m[2]:
                    found[side + "_last_played"].append(date.fromisoformat(m[2]).isoformat())
                else:
                    found[side + "_rest_days"].append("0" if m[4] else m[3])
            except (PrepareError, ValueError):
                continue
    return {k: _unique(v) for k, v in found.items()}


def prepare(game):
    """Return fresh model inputs, missing fields and routed optional fields. Never require a checklist to be complete."""
    sport = game.get("sport")
    fields, _ = CHECKLIST.get(sport, ((), ()))
    prepared = {
        k: game[k] for k in IDENTITY if isinstance(game.get(k), str) and _clean(game[k])
    }
    info = {
        str(k).strip().lower(): v if isinstance(v, (list, tuple)) else [v]
        for k, v in (game.get("info") or {}).items()
    }

    def field(key, normalize=str, *aliases):
        values = [game.get(key), *info.get(key.replace("_", " "), ()), *aliases]
        return _unique(normalize(s) for value in values if (s := _clean(value)))

    venue = field("venue")
    neutral = bool(
        venue
        and _NEUTRAL.search(venue)
        and not re.search(r"\b(?:non|not)[ -]+neutral\b", venue, re.IGNORECASE)
    )
    if neutral:
        venue = _NEUTRAL.sub("", venue).rstrip(" (,") or None
    if "neutral" in fields and (neutral or isinstance(game.get("neutral"), bool)):
        prepared["neutral"] = neutral or game["neutral"]
    if "venue" in fields and venue:
        prepared["venue"] = venue
    if sport == "Cricket":
        if venue and (full := GROUNDS.get(re.sub(r"^the ", "", venue.split(",")[0].strip().lower()))):
            prepared["venue"] = full
        prepared["city"] = field("city")
    elif sport == "Baseball":
        prepared.update(_starters(game, info))
    elif sport == "Tennis":
        prepared["surface"] = field("surface", _surface)
        best = field("best_of", _best_of)
        prepared["best_of"] = int(best) if best else None
        prepared["round"] = field("round", _round, game.get("stage"))
    elif sport == "Australian Rules":
        prepared["venue_state"] = field("venue_state", str.upper)
        prepared["stage"] = field("stage", str, *info.get("round", ()))
        if isinstance(game.get("final"), bool):
            prepared["final"] = game["final"]
    # Hockey checks only the preseason marker. Never forward the raw request lines.
    elif sport == "Ice Hockey" and any(
        isinstance(s, str)
        and re.fullmatch(r"(?:NHL\s+)?pre-?season", s.strip(), re.IGNORECASE)
        for s in (game.get("lines") or ())
    ):
        prepared["lines"] = ["preseason"]
    prepared.update(_rest(game, info))
    prepared = {k: v for k, v in prepared.items() if v is not None}
    missing = [k for k in (*IDENTITY, *fields) if k not in prepared]
    used = [k for k in prepared if k not in IDENTITY]
    return prepared, missing, used
