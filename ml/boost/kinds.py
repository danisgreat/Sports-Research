"""Which kind of game is this: senior men, women, an age group, a reserve side, or something that is not the normal game at all?

Every sport's model reads plain markers ("Women", "U19", "Reserves") and keeps those results apart. Many real competitions carry no such word:
UWCL, Copa Catalunya Femeni, Tarsha Gale Cup, NPB Farm League. This module adds the plain marker to the competition text, so that no such game is
ever priced from the senior men's results, and names the kind so that a model without results of that kind refuses.

    mark("Soccer", "UWCL", "Barcelona", "Lyon") -> ("UWCL Women", "women")
"""
from __future__ import annotations

import re
import unicodedata


def plain(text) -> str:
    s = unicodedata.normalize("NFKD", str(text or "").replace("\u0131", "i")).encode("ascii", "ignore").decode().lower().replace("'", "").replace("&", " and ")
    return " ".join(re.findall(r"[a-z0-9]+", s))


def _any(*words):
    return re.compile(r"\b(?:" + "|".join(words) + r")\b")


# Words for women's sport in the languages the results use, in a side's or a competition's name.
WOMEN = _any(r"wom[ae]ns?", "ladies", "ladys", "girls", "female", r"femen\w*", r"femm?in\w*", "femmes?", "fem", "dames?", "damen", "damer", r"dam(?:ligan|allsvenskan|basket)?",
             r"frauen\w*", r"vrouwen\w*", r"kvinn\w*", r"kvinde\w*", r"nais(?:et|ten)", r"zhen\w*", "zeny", "kobiet", "mulheres", "donne", "wfc")
# Competitions that never say it. "" applies to every sport.
WOMEN_COMP = {
    "": _any("uwcl", "uwecl", "wncaa", "ncaaw", "ncaa w", "wcbb", "wta"),
    "Soccer": _any(r"wsl ?[12]?", "nwsl", "liga f", "copa de la reina", "supercopa de la reina", "arkema", "liga bpi", "elitettan", "toppserien", "kansallinen liiga", "we league", "nadeshiko",
                   "wk league", "gainbridge", "usl super league", "a league w", "w league", "she ?believes", "pinatar", "azzurre", "ekstraliga kobiet", "swpl"),
    "Basketball": _any("wnba", "wnbl", "wcba", "wkbl", "wbbl", "lfb", r"(?:la )?boulangere", "wonderligue", "unrivaled", "athletes unlimited", "w league", "dbbl", "liga femenina", "euroleague w", "eurocup w"),
    "Cricket": _any("wbbl", "wpl", "wcpl", "wncl", "wt20i?", "wodi", "rachael heyhoe flint", "charlotte edwards", "kia super league"),
    "Ice Hockey": _any("pwhl", "sdhl", "nwhl", "ewhl", "zhhl", "whl w", "phf"),
    "Rugby Union": _any("pacific four", "wxv", r"axa\b.*\belite 1", "elite 1", "pwr", "aupiki", "farah palmer", "super w", "celtic challenge"),
    "Rugby League": _any("nrlw", "wsl", "bmd premiership", "tarsha gale", "jillaroos"),
    "Australian Rules": _any("aflw", "vflw", "sanflw", "waflw", "qaflw"),
    "Baseball": _any("wpbl"),
    "American Football": _any("wfa", "wnfc", "x league w"),
}
AGE = re.compile(r"\b(?:u|under|sub|less than) ?(1[2-9]|2[0-3])s?\b")
YOUTH_COMP = {                                              # (words, age where it is known)
    "": [(_any("juniors?", "juniores", "junioren", "youth", r"juvenil\w*", "jugend", r"nachwuchs\w*", r"dfb nachwuchsliga", "espoirs?", r"school ?boys?", "high school", "schools", "cadets?", "colts", "jeunes", "boys",
                "academy (?:league|cup)"), None)],
    "Soccer": [(_any("primavera", "beloften"), 19), (_any("premier league 2", "pl ?2", "professional development league"), 21), (_any("liga revelacao"), 23)],
    "Basketball": [(_any("next generation", "angt", "nike hoop summit", "mcdonalds all american"), 18)],
    "Ice Hockey": [(_any("world juniors"), 20)],
    "Rugby League": [(_any("tarsha gale", "sg ball"), 19), (_any("mal meninga", "harold matthews", "cyril connell"), 18), (_any("jersey flegg", "hastings deering"), 21)],
    "Rugby Union": [(_any(r"(?:frantz )?reichel", "crabos"), 21), (_any("world rugby u20", "junior world"), 20)],
    "Australian Rules": [(_any("national championships", "tac cup", "nab league", "coates", "talent league", "futures"), 18)],
}
RESERVE_COMP = {
    "": _any("reserves?", "reservas?", "second xi", "2nd xi", "reserve league"),
    "Soccer": _any("next pro", "development league"),
    "Baseball": _any("farm league", "futures league", "npb (?:eastern|western|central)(?: league)?", "ni gun", "instructional league", "complex league"),
    "Ice Hockey": _any("rookie tournament", "rookie faceoff", "rookie showcase", "prospects? (?:tournament|challenge|game)"),
    "Rugby Union": _any("premiership (?:rugby )?shield", "a league"),
    "American Football": _any("jv", "junior varsity"),
    "Basketball": _any("jv", "junior varsity"),
}
# Not the normal game, or sides picked for one evening: past results of clubs and national teams say nothing about these.
OTHER = _any(r"e ?sports?", r"e ?soccer", r"e ?football", r"e ?basketball", "cyber", "2k", "fifa 2\\d", "simulated reality", "srl", "virtual", "beach", "futsal", "indoor soccer", "sevens", "rugby 7s?", "7s", "svns", "nines",
             "rugby x", "3x3", "masters", "legends", "veterans?", "alumni", "over 35s?", "wheelchair", "celebrity", "all stars?", "pro bowl", "hundred ball exhibition")
OTHER_OK = {"Tennis": _any("masters", "legends", "virtual"), "Soccer": _any("sevens"), "Cricket": _any("legends"), "Basketball": _any("masters", "legends"), "Baseball": _any("legends"), "Ice Hockey": _any("masters")}
NAME_WOMEN = re.compile(r"(?<=\S)\s\(?w\)?\s*(?:\([A-Za-z]{2,4}\)\s*)?$|\((?:w|f|women)\)", re.I)          # "India W", "Arsenal (W)"


def women(sport, competition, *sides) -> bool:
    """A bare "W" at the end of a name counts only when both sides carry it ("Havant & W" is a men's club)."""
    c = plain(competition)
    if WOMEN.search(c) or WOMEN_COMP[""].search(c) or (sport in WOMEN_COMP and WOMEN_COMP[sport].search(c)) or re.search(r"french premiere ligue", c):
        return True
    if re.search(r"\b(?:mens?|male)\b", c):
        return False
    return any(WOMEN.search(plain(s)) for s in sides) or bool(sides) and all(NAME_WOMEN.search(str(s or "").strip()) for s in sides)


def age(sport, competition, *sides):
    """A number, "youth" when no age is given, or None for seniors. Sides count only when both carry an age (a club's under-23 side may play in a
    senior league), and only by number ("Young Boys" and "Boca Juniors" are senior clubs)."""
    c = plain(competition)
    if m := AGE.search(c):
        return int(m[1])
    found = [AGE.search(plain(s)) for s in sides]
    if found and all(found):
        return int(found[0][1])
    for rx, n in [*YOUTH_COMP.get(sport, ()), *YOUTH_COMP[""]]:
        if rx.search(c):
            return n or "youth"
    return None


def reserve(sport, competition) -> bool:
    c = plain(competition)
    return bool(RESERVE_COMP[""].search(c) or (sport in RESERVE_COMP and RESERVE_COMP[sport].search(c)))


class Refused(ValueError):
    """No number is given, and the text says why."""


WORDS = {"women": r"wom[ae]n|wnba|wnbl|nwsl|wsl|nrlw|w_|aflw|wbbl|wpl|wcpl|femen|femin|frauen|vrouwen|wcba|reina|liga f\b|damallsv|toppserien"}


def _say(kind):
    text = kind.replace("women", "women's").replace("under ", "under-")
    return ("an " if text[0] in "aeiou" else "a ") + text


def check(sport, competition, kind, route, rows=()):
    """Refuse when the model has no results of this kind and would use the senior men's instead. Called before the model (rows empty) for what no model
    can price, and after the older model, which does not keep kinds apart, to see which results it used."""
    name = str(competition or "")[:60]
    if kind.startswith("other"):
        raise Refused(f"{name!r} ({kind[7:]}) is not the normal game or not the normal teams, so past results say nothing about it and no number is given")
    if kind and (sport in ("Baseball", "American Football") or sport == "Cricket" and kind != "women"):
        raise Refused(f"this is {_say(kind)} game ({name}) and no results of such games are on file; the senior men's results are not used instead")
    if not (kind and rows and route == "base") or sport in ("Cricket", "Tennis"):
        return
    used = " ".join(str(r.get("basis") or "") for r in rows).lower()
    own = plain(re.sub(r"^\w+/", "", str(competition or "")))
    if kind == "women":
        ok = re.search(r"(?:^|[/\[ ;])(?:\S+ )?(?:" + WORDS["women"] + ")", used.split("unknown")[0].split("matched")[0]) is not None and "not in dat" not in used.split("[")[0]
    else:
        ok = own in plain(used) and "not in dat" not in used and "not modelled" not in used and "not recognised" not in used
    if not ok:
        raise Refused(f"this is {_say(kind)} game ({name}) and the older model would price it from other teams' results. Run it with --free, which keeps such games apart")


def mark(sport, competition, home="", away=""):
    """(competition text with the plain markers it lacks, kind in words). The kind is "" for senior men's games. Soccer keeps its text: its model has a
    fuller reader of its own, and its competitions are matched by their exact names."""
    text, c = str(competition or "").strip(), plain(competition)
    if sport == "Tennis":                                   # a tennis player's name is unique, and men and women have their own tours
        return text, "youth" if _any("juniors?", "boys", "girls").search(c) else ""
    m = OTHER.search(c)
    if m and not (sport in OTHER_OK and OTHER_OK[sport].search(m[0])):
        return text, f"other: {m[0]}"
    kind = []
    if women(sport, text, home, away):
        kind.append("women")
        if not re.search(r"\bwomens?\b", c):
            text += " Women"
    years = age(sport, text, home, away)
    if years:
        kind.append(f"under {years}" if years != "youth" else "youth")
        if age(sport, text) and not AGE.search(c) and not re.search(r"\b(?:youth|juniors?)\b", c):
            text += f" U{years}" if years != "youth" else " Youth"
    if reserve(sport, text):
        kind.append("reserve")
        if not re.search(r"\breserves?\b", c):
            text += " Reserves"
    return str(competition or "").strip() if sport == "Soccer" else text, " ".join(kind)
