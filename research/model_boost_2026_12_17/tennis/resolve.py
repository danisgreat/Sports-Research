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


def resolve_player(name: str, index: dict, by_token: dict, tour: str):
    """Return (key, basis). index: key -> (display, last_day_ordinal); by_token: token -> list of keys.

    1. exact normalised match; 2. surname tokens plus initials ("Sels J", "Juan Mano A"); 3. a single surname token.
    Ambiguity is settled by the most recent activity, and the basis says so.
    """
    nk = norm_name(name)
    k = f"{tour}|{nk}"
    if k in index:
        return k, "exact name"
    toks = [w for w in nk.split() if w]
    full = [w for w in toks if len(w) > 1]
    inits = [w for w in toks if len(w) == 1]
    if not full:
        return None, "no usable name"
    cands = None
    for w in full:
        c = set(x for x in by_token.get(w, []) if x.startswith(tour + "|") and x in index)
        cands = c if cands is None else cands & c
    cands = cands or set()
    if inits:
        cands = {c for c in cands if all(any(t.startswith(i) for t in c.split("|")[1].split() if t not in full)
                                         for i in inits)}
    if not cands:
        return None, "not found"
    best = max(cands, key=lambda c: index[c][1])
    basis = "matched surname/initials" if len(cands) == 1 else f"ambiguous ({len(cands)} candidates), most recent used"
    return best, basis
