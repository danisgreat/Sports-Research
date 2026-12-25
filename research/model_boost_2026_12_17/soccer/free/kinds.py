"""Which kind of side is playing? One small module used for requests (predict_free.py) and for the stored history
(identity_scan.py): senior men, senior women, an age group (u21, u19, youth ...), reserves (B, II, 2, Jong ...), third teams
(C, III), or a mix such as "women u20". The kind comes from the name AND the competition, and sides or competitions of different kinds are never matched.

    of_side("Arsenal U21", "ENGLAND: Premier League 2") -> "u21"      of_competition("Liga MX Femenil") -> "women"
"""
from __future__ import annotations

import re
import unicodedata

CODE = r"(?:\s*\([A-Za-z]{2,4}\))?\s*$"                         # a country code may close the name: "Benfica B (Por)"
WOMEN = re.compile(r"\b(women'?s?|woman|ladies|girls|wfc|lfc women|fem|femen\w*|feminin[aoe]?s?|femminil[ei]|feminas|frauen|"
                   r"damen|dames|dam|kvinner|kvinnor|kvinder|naiset|nok|wsl\s?\d?|nwsl|w[- ]league|vrouwen|zhinky|kobiet|zeny)\b", re.I)
WOMEN_END = re.compile(r"(?:\s\(?w\)?|\((?:w|f)\))" + CODE, re.I)
AGE = re.compile(r"\b(?:u|under|sub|less than)[- ]?(1[3-9]|2[0-3])s?\b(?!\s*\+)", re.I)
YOUTH = re.compile(r"\b(primavera|\w*nachwuchs\w*|juvenil(?:es)?|juniores|junioren|youth (?:league|cup|championship|alliance)|juventude? sub|academy (?:league|cup)|"
                   r"beloften|cadete|espoirs)\b", re.I)
RESERVE_NAME = re.compile(r"(?:(?<=[\s-])(?:b|ii|2|res|reserves?|reservas?|next gen|amateure|promesas|futuro))" + CODE + r"|^jong\s|"
                          r"\b(?:castilla|atl[eè]tic)" + CODE, re.I)
THIRD_NAME = re.compile(r"(?<=[\s-])(?:c|iii|3)" + CODE, re.I)
RESERVE_COMP = re.compile(r"\b(reserves?|reservas?|next pro|development league|reserve league|premier reserve)\b", re.I)
# competitions whose name does not say so
AGE_COMP = ((re.compile(r"\bpremier league 2\b|\bpl ?2\b|\bprofessional development league\b", re.I), "u21"),
            (re.compile(r"\bliga revela[cç][aã]o\b", re.I), "u23"), (re.compile(r"\buefa youth league\b|\byouth league\b", re.I), "u19"))
WOMEN_COMP = re.compile(r"\breina\b|\barkema\b|\bfr\w+\W+premi[eè]re ligue\b|\bliga f\b|\bdamallsvenskan\b|\belitettan\b|\btoppserien\b|\bkvindeligaen\b|"
                        r"\bnadeshiko\b|\bwe league\b|\bwk league\b|\bkansallinen liiga\b|\buwe?cl\b|\bliga bpi\b|\bgainbridge\b|\bshe ?believes\b|\bswpl\b", re.I)
# senior clubs whose real name ends or starts like a marker
SENIOR = {"willem ii", "inverness c", "termalica b b", "bruk bet termalica b b", "triple b", "juan pablo ii", "jong holland", "jong colombia",
          "jong aruba", "jong rambaan", "zhytlobud 2", "havant and w", "khartoum 3", "taichung futuro", "entente ii", "yaounde ii",
          "commune ii", "as commune ii", "jeddeloh ii", "ssv jeddeloh ii", "clan juvenil"}
SOFT = {"youth", "academy"}                                     # often part of a senior club's name: "Puskas Academy"


def plain(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().replace("&", " and ").replace("'", "")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def _bare(s) -> str:
    """The text without accents: "Féminines" is read like "Feminines"."""
    return "".join(ch for ch in unicodedata.normalize("NFKD", str(s or "")) if not unicodedata.combining(ch)).strip()


def _base(name) -> str:
    return plain(re.sub(CODE, "", str(name)))


def _join(women, age, team) -> str:
    return " ".join(x for x in ("women" if women else "", age or team) if x) or "men"


def _age(text):
    m = AGE.search(text)
    return "u" + m[1] if m else "youth" if YOUTH.search(text) else ""


def _of_name(name):
    s = _bare(name)
    if _base(s) in SENIOR:
        return False, "", ""
    t = re.sub(r"\s\(?w\)?" + CODE, "", s, flags=re.I)
    return bool(WOMEN.search(s) or WOMEN_END.search(s)), _age(s), "third" if THIRD_NAME.search(t) else "reserve" if RESERVE_NAME.search(t) else ""


def _of_comp(text):
    s = re.sub(r"^Soccer/", "", _bare(text))
    age = _age(s) or next((k for rx, k in AGE_COMP if rx.search(s)), "")
    return bool(WOMEN.search(s) or WOMEN_END.search(s) or WOMEN_COMP.search(s)), age, "reserve" if RESERVE_COMP.search(s) else ""


def of_competition(text) -> str:
    return _join(*_of_comp(text))


def of_side(name, competition="") -> str:
    """The side's own marker decides; the competition fills in what the name leaves out."""
    (w1, a1, r1), (w2, a2, r2) = _of_name(name), _of_comp(competition)
    if r1 and not a1:                                           # "Ajax B" in a youth cup is still the B side
        return _join(w1 or w2, "", r1)
    return _join(w1 or w2, a1 or a2, r1 or r2)


def soft(name) -> set:
    """Words such as Youth or Academy: a request that has one is matched only to a stored name that has it too."""
    return SOFT & set(plain(name).split())


def group(kind) -> str:
    """Kind group used for priors and tests: men, women, or youth/reserve."""
    return kind if kind in ("men", "women") else "youth/reserve"


def bare_name(name) -> str:
    """A side's name without its kind marker, for matching inside one kind: "Barcelona II" and "Barcelona B" -> "Barcelona"."""
    s = _bare(name)
    if _base(s) in SENIOR:
        return s
    code = re.search(r"\s*\([A-Za-z]{2,4}\)\s*$", s)
    t = s[:code.start()] if code else s
    t = re.sub(r"\s\(?[wf]\)?\s*$", "", t, flags=re.I)
    t = THIRD_NAME.sub("", RESERVE_NAME.sub("", AGE.sub(" ", WOMEN.sub(" ", t))))
    return " ".join(t.replace("()", " ").split()).strip(" -") or s


def strip_kind(text) -> str:
    """Competition name without the words that only say the kind ("A-League Men", "Liga MX Femenil", "Bundesliga Women")."""
    s = WOMEN.sub(lambda m: m[0] if m[0].lower() in ("nwsl", "wsl") else " ", str(text))
    return AGE.sub(" ", re.sub(r"\bmen'?s?\b|\s\(?w\)?\s*$", " ", s, flags=re.I))
