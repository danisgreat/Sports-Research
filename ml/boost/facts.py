"""Match facts from the request's information lines, for the bookmaker-free models. Facts only: a value that looks like a price is dropped."""
from __future__ import annotations

import re

from ml.boost import cricket_reports
from ml.boost.context import _clean, _unique
from ml.one_chat_ops import PrepareError, _side

# Passed on as text to the models that read them (each model keeps its own list and ignores the rest).
TEXT = ("qb", "qbs", "goalies", "out", "injuries", "lineups", "lineup", "weather", "venue")
_PRICE = re.compile(r"[@;]|(?<![\w.])[+-]\d{3,}\b|\b(?:odds|prices?|bookmakers?|sportsbook|moneyline)\b|\b(?:close|closing|opening|open|book)(?: line| price)?\s*[:=]?\s*[+-]?\d", re.I)


def _weather(text):
    """Weather may hold decimals (12.5C); anything price-like is still refused."""
    text = text.replace(";", ",").strip() if isinstance(text, str) else ""
    return text if text and not _PRICE.search(text) else None


def _temperature_f(text):
    """One temperature, or the middle of a range ("18-24C"), in Fahrenheit. A bare number of degrees has no known scale and is not read."""
    m = re.search(r"(?<![\w.])(-?\d+(?:\.\d+)?)(?:\s*(?:-|\u2013|to)\s*(-?\d+(?:\.\d+)?))?\s*(?:°|deg(?:rees)?\b)?\s*(C|F|celsius|fahrenheit)\b", text, re.I)
    if not m:
        return None
    t = (float(m[1]) + float(m[2] or m[1])) / 2
    t = round(t * 1.8 + 32, 1) if m[3][0].lower() == "c" else t
    return t if -30 <= t <= 130 else None


def _wind(text):
    """(mph, 'out' / 'in' / None)"""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(km/h|kph|kmh|mph)\b", text, re.I)
    if not m:
        return None, None
    # "out of the north" and "in the evening" say nothing about the field; "out to centre", "in from left" and a plain "blowing out" do.
    ways = {w.lower() for w in re.findall(r"\b(out|in)\b(?=\s*(?:$|[,.)]|(?:to|towards?|from|at)\b))", text, re.I)}
    return round(float(m[1]) * (1 if m[2].lower() == "mph" else 0.621371), 1), ways.pop() if len(ways) == 1 else None


def _toss(text, game):
    """(side that won the toss, "bat" or "bowl" as that side chose), or (None, None) when the line does not say it plainly."""
    m = re.fullmatch(r"\s*(.+?)\s*,?\s*(?:won(?: the toss)?|elected|chose|opted|decided)\b(.*)", text, re.I)
    side = _named(m[1], game) if m else None
    if not side:
        return None, None
    rest = m[2]
    if re.search(r"\b(?:put|sent|insert\w*|invit\w*|ask\w*)\b", rest, re.I):   # "put Sydney in to bat": the other side bats
        return side, "bowl"
    first = re.search(r"(.*?)\s*\b(bat|bowl|field)\w*\s+first\b", rest, re.I)
    if first and (words := re.sub(r"\b(?:and|the|toss|to|will|are|is|chose|elected|opted|decided|won)\b|[^\w ]", " ", first[1], flags=re.I).split()):
        who = _named(" ".join(words), game)                                    # "won the toss, Sixers batting first" names the side
        if who is None:
            return None, None
        bat = first[2].lower() == "bat"
        return side, "bat" if (who == side) == bat else "bowl"
    m = re.search(r"\b(bat|bowl|field)", rest or text, re.I)
    return (side, "bat" if m[1].lower() == "bat" else "bowl") if m else (None, None)


def _bats(game):
    """The template's own line, "Team A bats: first | second": the side that bats first."""
    for ln in game.get("lines") or ():
        m = re.fullmatch(r"\s*(.+?)\s+bats\s*:\s*(first|second|1st|2nd)\b.*", ln, re.I) if isinstance(ln, str) else None
        side = _named(m[1], game) if m else None
        if side:
            yield side if m[2].lower() in ("first", "1st") else "away" if side == "home" else "home"


def _named(text, game):
    try:
        return _side(text.strip(), game.get("home", ""), game.get("away", "")).lower()
    except PrepareError:
        return None


def facts(game: dict) -> dict:
    info = {str(k).strip().lower(): v if isinstance(v, (list, tuple)) else [v] for k, v in (game.get("info") or {}).items()}
    sport, out = game.get("sport"), {}
    weather = _unique(_weather(v) for v in info.get("weather", ()))
    if sport == "Cricket":
        out["batting_first"] = _unique([*(_named(v, game) for v in info.get("batting first", ()) if _clean(v)), *_bats(game)])
        out["pitch"] = cricket_reports.read_line(" ".join(v for k in ("pitch", "pitch report") for v in info.get(k, ()) if isinstance(v, str) and not _PRICE.search(v.replace(";", ",")))) or None
        for v in info.get("toss", ()):
            won, chose = _toss(v, game) if _clean(v) else (None, None)
            if won:
                out["toss_winner"], out["toss_decision"] = won, chose
        if re.search(r"\b(?:50[- ]overs?|odi|one[- ]day)\b", " ".join([str(game.get("competition") or ""), *(v for v in info.get("format", ()) if _clean(v))]), re.I):
            out["overs"] = 50
    elif sport == "Baseball":
        form = " ".join(v for v in info.get("format", ()) if _clean(v))
        m = re.search(r"\b([579])[ -]?inning", form, re.I)
        out["scheduled_innings"] = int(m[1]) if m else None
        if re.search(r"double[ -]?header", form, re.I):
            out["doubleheader"] = not re.search(r"\b(?:not?|no) (?:a )?double", form, re.I)
        if weather:
            mph, way = _wind(weather)
            out["temp_f"] = _temperature_f(weather)
            if way:
                out[f"wind_{way}_mph"] = mph
        if re.search(r"\b(?:roof closed|closed roof|dome|indoors?)\b", " ".join([weather or "", *(v for v in info.get("venue", ()) if _clean(v))]), re.I):
            out["roof_closed"] = True
    elif sport == "Tennis":
        for key, name, top in (("ranking", "rank", 5000), ("recent matches", "matches_7d", 9)):
            for v in info.get(key, ()):
                for entry in v.split(";") if isinstance(v, str) else ():
                    m = re.fullmatch(r"\s*(.+?)\s*(?:=|:|\s)\s*#?(\d{1,4})\s*", entry)
                    side = _named(m[1], game) if m else None
                    if side and int(m[2]) <= top and (name != "rank" or int(m[2]) >= 1):
                        out[f"{side}_{name}"] = int(m[2])
    text = {k: [v for v in info.get(k, ()) if isinstance(v, str) and (_weather(v) if k == "weather" else not _PRICE.search(v.replace(";", " ")))] for k in TEXT}
    out["info"] = {k: v for k, v in text.items() if v} or None
    return {k: v for k, v in out.items() if v is not None}
