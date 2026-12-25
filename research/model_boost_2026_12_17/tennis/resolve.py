"""Turn the owner's request text into model inputs: tour, level, format, surface and player keys.

Shared by predict.py and the book-line test. Needs only committed files (surfaces.csv and a state snapshot).
"""
from __future__ import annotations

import re
import unicodedata

SLAMS = {"us open": "Hard", "australian open": "Hard", "wimbledon": "Grass", "roland garros": "Clay",
         "french open": "Clay"}
GENERIC = {"atp", "wta", "itf", "challenger", "tour", "open", "men", "women", "mens", "womens", "s", "the", "masters",
           "qualifying", "qualifiers", "qualification", "q", "final", "finals", "semi", "quarter", "round", "of",
           "m15", "m25", "w15", "w35", "w50", "w75", "w100", "w125", "125", "250", "500", "1000", "utr", "ptt", "pro",
           "tennis", "series", "cup", "championships", "international", "ladies", "singles", "by", "and", "de"}


def norm_name(s: str) -> str:
    """Same normalisation as data.norm_name: accents dropped, lower case, tokens sorted."""
    s = re.sub(r"\(.*?\)", " ", str(s))
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z ]", " ", s.lower().replace("-", " "))
    return " ".join(sorted(s.split()))


def tokens(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]", " ", s.lower().replace("-", " ").replace("'", "")).split()


def competition(text: str, surfaces: dict | None = None) -> dict:
    """Tour (M/W or '' when the text does not say), level, best_of, final-set rule, surface and how it was found."""
    tl = " ".join(tokens(text))
    tk = set(tl.split())
    tour = ""
    if re.search(r"\b(wta|women|womens|ladies|w15|w35|w50|w75|w100|w125|bjk)\b", tl):
        tour = "W"
    elif re.search(r"\b(atp|men|mens|m15|m25|challenger|davis)\b", tl):
        tour = "M"
    slam = next((k for k in SLAMS if k in tl), None)
    qual = bool(re.search(r"\b(?:qualif\w*|q[1-4])\b", tl))
    if slam:
        level = "GQ" if qual else "G"
    elif "utr" in tk:
        level = "UTR"
    elif "itf" in tk or tk & {"m15", "m25", "w15", "w35", "w50", "w75", "w100"}:
        level = "ITF"
    elif "challenger" in tk:
        level = "CHQ" if qual else "CH"
    elif "125" in tk or "w125" in tk:
        level = "W125Q" if qual else "W125"
    else:
        level = "TQ" if qual else "T"
    surface, how = "", "unknown"
    if slam:
        surface, how = SLAMS[slam], "slam"
    elif surfaces:
        key = [w for w in tl.split() if w not in GENERIC and not w.isdigit() and len(w) > 2]
        best = None
        for w in key:
            hit = surfaces.get((tour or "M", w)) or surfaces.get(("W" if tour == "M" else "M", w))
            if hit and (best is None or hit[1] > best[1]):
                best = hit
        if best:
            surface, how = best[0], "tournament name lookup"
            # a tour-level default from the text ("WTA Limoges") takes the event's own level (WTA 125, Challenger)
            lv = best[2] if len(best) > 2 else ""
            if level in ("T", "TQ") and lv in ("CH", "W125", "ITF"):
                level = lv + ("Q" if qual and lv != "ITF" else "")
                how += f"; level {lv} from the same lookup"
    return {"tour": tour, "level": level, "surface": surface, "surface_basis": how, "slam": slam, "qual": qual}


def best_of(tour: str, level: str) -> int:
    return 5 if (tour == "M" and level == "G") else 3


UNCLEAR = "several players fit"


def _fits(name, index, by_token, tour):
    """Keys that hold every word of the name and a word for each initial."""
    toks = norm_name(name).split()
    full = [w for w in toks if len(w) > 1]
    inits = [w for w in toks if len(w) == 1]
    if not full:
        return None
    cands = None
    for w in full:
        c = set(x for x in by_token.get(w, []) if x.startswith(tour + "|") and x in index)
        cands = c if cands is None else cands & c
    if inits:
        cands = {c for c in cands if all(any(t.startswith(i) for t in c.split("|")[1].split() if t not in full) for i in inits)}
    return cands


def resolve_player(name: str, index: dict, by_token: dict, tour: str):
    """Return (key, basis). index: key -> (display, last_day_ordinal); by_token: token -> list of keys.

    1. exact full name; 2. surname plus initials ("Sels J", "Juan Mano A") or surname alone. The history also holds a few leftover
    records under a short name ("lagutin p"); the full record is used when there is one. If more than one player who fits was active
    in the same year, no player is returned: the most recent one was the wrong one in 23 of 62 checked cases (22 December 2026).
    """
    nk = norm_name(name)
    k = f"{tour}|{nk}"
    short = any(len(w) == 1 for w in nk.split())
    if k in index and not short:
        return k, "exact name"
    cands = _fits(name, index, by_token, tour)
    if cands is None:
        return (k, "exact name") if k in index else (None, "no usable name")
    whole = {c for c in cands if all(len(w) > 1 for w in c.split("|")[1].split())}
    if k in index and not whole:
        return k, "exact name"
    cands = whole or cands
    if not cands:
        return None, "not found"
    order = sorted(cands, key=lambda c: (-index[c][1], c))
    active = [c for c in order if index[order[0]][1] - index[c][1] <= 365]
    if len(active) > 1:
        return None, f"{UNCLEAR} {str(name).strip()!r}: " + ", ".join(c.split("|")[1] for c in active[:5]) + (" and others" if len(active) > 5 else "") + "; give the full name"
    return order[0], "matched surname/initials" if len(order) == 1 else f"matched surname/initials ({len(order) - 1} older namesakes not used)"


def suggestion(name: str, index: dict, by_token: dict, tour: str) -> str:
    """The player a misspelt or shortened first name probably means: same surname, same first letters ("Greetje Minnen": greet minnen)."""
    words = [w for w in norm_name(name).split() if len(w) > 1]
    near = sorted({k for i, w in enumerate(words) for k in by_token.get(w, []) if k.startswith(tour + "|")
                   and all(any(t[:2] == o[:2] for t in k.split("|")[1].split() if t != w) for j, o in enumerate(words) if j != i)}, key=lambda c: (-index[c][1], c))
    return f" (did you mean {near[0].split('|')[1]}?)" if near else ""
