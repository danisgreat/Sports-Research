"""Read the toss and the pitch report out of plain article text. Fixed rules only, no network, no price, tip or prediction is kept.

The same functions read the archive used for the back-test (cricket/pregame/REPORT_PREGAME.md) and today's pages, so what was
tested is what is used."""
from __future__ import annotations

import html
import re
import unicodedata

NOISE = re.compile(r"Select(?: Add Row Above| Add Row Below| Add Column Right| Add Column Left| Delete Row| Delete Column| Delete Table)+")
_TIP = re.compile(r"\b(?:odds|bet(?:ting)?|bookmakers?|win probability|will win|prediction|dream11|my11circle|fantasy|captain(?:cy)? picks?)\b|[@$£€]\s?\d", re.I)
_PITCH = re.compile(r"\b(?:pitch|surface|wicket|track|deck|strip|spinners|seamers|pacers|fast bowlers|quicks|bounce|dew|par score|first[- ]innings (?:score|total)|batters|batting (?:conditions|surface|first))\b", re.I)
_PLAYER = re.compile(r"\bhas (?:scored|taken|claimed|picked)|\bruns in\b|\bwickets in\b|\baveraging\b|strike rate|economy|\ball-?rounder\b|\bopener\b|right-(?:hand|arm)|left-(?:hand|arm)|\bh(?:is|er)\b", re.I)


def plain(raw: str) -> str:
    """Readable text of an HTML page, one block per line."""
    s = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw)
    s = re.sub(r"(?i)</(?:p|div|li|h\d|tr|td|th)>|<br[^>]*>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t\xa0]+", " ", s)).strip()


def words(name: str) -> list[str]:
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bwomen'?s?\b|\bmen'?s?\b|\(w\)|\bw\b", " ", s)
    return re.findall(r"[a-z0-9]+", s)


def named(text: str, team: str) -> bool:
    """The team's full name stands in the text (women's / men's markers aside)."""
    w = words(team)
    return bool(w) and re.search(r"\b" + r"\W+".join(map(re.escape, w)) + r"\b", unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode(), re.I) is not None


# --------------------------------------------------------------------------------------------------- pitch report
_BAT = re.compile(r"batting[- ]friendly|batter[- ]friendly|(?:good|great|excellent|ideal|better|easy|easier|perfect) (?:surface |wicket |pitch |track )?(?:for|to) bat|batting paradise|batting beauty|belter|"
                  r"\bflat(?:ter|test)?\b|(?:assist|help|favou?r|support|suit|aid)(?:s|ed|ing)?(?: the)? (?:batt|batsm|stroke)|high[- ]scoring|true bounce|even bounce|runs? galore|batters? (?:will|can|should) enjoy", re.I)
_BOWL = re.compile(r"bowl(?:ing|er)[- ]friendly|(?:assist|help|favou?r|support|suit|aid)(?:s|ed|ing)?(?: the)? bowlers|low[- ]scoring|(?:tough|difficult|hard|tricky|challenging|not (?:be )?(?:that |so |very )?easy)[^.]{0,40}\b(?:bat|batt|batters|batsmen|score|runs)|"
                   r"two[- ]paced|not (?:be )?a batting paradise|batters? (?:will|would|may|might|could) (?:struggle|find it)", re.I)
_SPIN = re.compile(r"spin(?:ners)?[^.]{0,60}(?:assist|purchase|help|crucial|key|turn|grip|dominat|come into|effective|handy|role|lethal|dangerous)|(?:assist|help|favou?r|suit|aid)[^.]{0,25}spin|\bturning\b|rank turner", re.I)
_SEAM = re.compile(r"seam movement|(?:seam|swing)|(?:pacers?|seamers?|fast bowlers?|quicks)[^.]{0,60}(?:assist|help|extra|bounce|advantage|early|movement|dominat|purchase)|new[- ]ball", re.I)
_SLOW = re.compile(r"\bslow(?:er|ish)?\b|sluggish|low bounce|keep(?:s|ing)? low|\bsticky\b|\bdry(?:er|ish)?\b|\bgrip(?:s|ping)?\b", re.I)
_DEW = re.compile(r"\bdew\b", re.I)
_NODEW = re.compile(r"\b(?:no|without|little|minimal)\s+(?:\w+\s+)?dew\b|dew[^.]{0,30}(?:unlikely|not (?:be |expected|play)|absent|won't)", re.I)
_PAR = re.compile(r"\b(?:par(?: score| total)?|total of|score of|scores? (?:around|above|between|over)|anything (?:around|above|between|over|in|more|near))\b[^.]{0,30}?\b(\d{2,3})(?:\s*(?:-|–|to|and)\s*(\d{2,3}))?", re.I)


def _number(x, low, high):
    m = re.search(r"\d+(?:\.\d+)?", str(x))
    v = float(m[0]) if m else None
    return v if v is not None and low <= v <= high else None


def _after(text, label, width=60):
    m = re.search(label + r"[\s:|\-–]*([^\n|]{1," + str(width) + r"})", text, re.I)
    return m[1].strip() if m else ""


def pitch_sentences(text: str, limit: int = 14) -> list[str]:
    """Sentences about the playing surface. Tips, predictions and prices are dropped."""
    text = NOISE.sub(" | ", text)
    starts = [m.start() for m in re.finditer(r"pitch report|pitch and weather|pitch behaviou?r|pitch conditions", text, re.I)]
    out, seen = [], set()
    for a in starts:
        for s in re.split(r"(?<=[.!?])\s+|\n", text[a:a + 2600]):
            s = s.strip(" |")
            if 35 <= len(s) <= 420 and s[-1] in ".!?" and s[0].isupper() and _PITCH.search(s) and not _TIP.search(s) and not _PLAYER.search(s) and s not in seen:
                seen.add(s)
                out.append(s)
    return out[:limit]


def read_pitch(text: str, overs: int = 20) -> dict:
    """Fields of one pitch report; a field the article does not state is absent."""
    text = NOISE.sub(" | ", text)
    low, high = (70, 260) if overs == 20 else (120, 420)
    r = {}
    b = _after(text, r"pitch behaviou?r").lower()
    if b:
        r["behaviour"] = "batting" if b.startswith("bat") else "bowling" if b.startswith("bowl") else "balanced" if re.match(r"balanc|neutral|sport", b) else None
    s = _after(text, r"best suited to").lower().replace(" ", "")
    if s:
        r["suited"] = "both" if "pa" in s and "spin" in s else "spin" if s.startswith("spin") else "pace" if s.startswith("pa") else None
    for lab in (r"average (?:1st|first)[- ]inn(?:ing)?s? scores?", r"average scores? batting (?:1st|first)", r"avg\.? (?:1st|first)[- ]inn(?:ing)?s? scores?"):
        v = _number(_after(text, lab), low, high)
        if v:
            r["avg_first"] = v
            break
    ch = _after(text, r"record of chasing teams[^%]{0,60}?winning %")
    v = _number(ch, 0, 100)
    if v is not None and "%" in ch:
        r["chase_win_pct"] = v
    sent = pitch_sentences(text)
    body = " ".join(sent)
    if body:
        r["bat_words"], r["bowl_words"] = len(_BAT.findall(body)), len(_BOWL.findall(body))
        r["spin_words"], r["seam_words"], r["slow_words"] = len(_SPIN.findall(body)), len(_SEAM.findall(body)), len(_SLOW.findall(body))
        r["dew"] = int(bool(_DEW.search(body)) and not _NODEW.search(body))
        par = []
        for m in _PAR.finditer(body):
            v = [float(x) for x in m.groups() if x and low <= float(x) <= high]
            if v:
                par.append(sum(v) / len(v))
        if par:
            r["par"] = sorted(par)[len(par) // 2]
    return {k: v for k, v in r.items() if v is not None}


def usable(r: dict) -> bool:
    return bool(r.get("behaviour") or r.get("suited") or r.get("avg_first") or r.get("par") or sum(r.get(k, 0) for k in ("bat_words", "bowl_words", "spin_words", "seam_words", "slow_words")))


_LABELS = (("behaviour", "behaviour"), ("suited", "suits"), ("avg_first", "average first innings"), ("par", "par"), ("chase_win_pct", "chasing sides won"), ("n", "reports"))
_COUNTS = (("bat_words", "helps batters"), ("bowl_words", "helps bowlers"), ("spin_words", "spin"), ("seam_words", "seam"), ("slow_words", "slow"), ("dew", "dew"))


def write_line(f: dict) -> str:
    """Merged fields as one readable request line; read_line gives the same fields back, so the request alone repeats the forecast."""
    return ", ".join([f"{lab} {f[k]:g}" if isinstance(f[k], (int, float)) else f"{lab} {f[k]}" for k, lab in _LABELS if k in f] + [f"{lab} x{f[k]:g}" for k, lab in _COUNTS if f.get(k)])


def read_line(text: str) -> dict:
    """Fields of a Pitch line: the form write_line makes, or a sentence or two of an ordinary pitch report."""
    text, r = str(text or "").strip(), {}
    if not text:
        return r
    for k, lab in _LABELS:
        m = re.search(r"(?:^|, )" + lab + r" ([a-z]+|\d+(?:\.\d+)?)(?=,|$)", text)
        if m:
            r[k] = float(m[1]) if m[1][0].isdigit() else m[1]
    marks = {k: float(m[1]) for k, lab in _COUNTS if (m := re.search(r"(?:^|, )" + lab + r" x(\d+(?:\.\d+)?)(?=,|$)", text))}
    if r or marks:
        return {**{k: 0.0 for k, _ in _COUNTS}, **r, **marks}
    free = read_pitch("Pitch report: " + text + ("" if text[-1] in ".!?" else "."))
    return dict(free, n=1) if usable(free) else {}


# --------------------------------------------------------------------------------------------------- toss
_WON = re.compile(r"\b(?:have |has |had )?(?:won|win|wins|winning)\s+(?:the\s+)?toss\b", re.I)
_CHOICE = re.compile(r"\b(?:elect(?:ed|s)?|opt(?:ed|s)?|cho(?:se|osen?|oses)|decid(?:ed|es)|have|will)\b[^.]{0,25}?\b(bat|bowl|field)(?:ting|ing)?\b", re.I)
_NOT_A_FACT = re.compile(r"\b(?:if|should|would|could|might|likely|whoever|expected|prefer|look to|in case|last (?:match|game|time)|previous|yesterday|will be won)\b", re.I)


def read_toss(text: str, home: str, away: str, lead: int = 6000):
    """(winner 'home' / 'away', 'bat' / 'bowl', the sentence) when the text states it as a fact and never contradicts itself; else None."""
    found = {}
    for s in re.split(r"(?<=[.!?])\s+|\n", text[:lead]):
        m = _WON.search(s)
        if not m or len(s) > 500 or _NOT_A_FACT.search(s[:m.end()]):
            continue
        c = _CHOICE.search(s[m.end():])
        if not c:
            continue
        before = s[:m.start()]
        side = [k for k, t in (("home", home), ("away", away)) if named(before, t)]
        if len(side) != 1:
            continue
        found.setdefault((side[0], "bat" if c[1].lower() == "bat" else "bowl"), s.strip()[:300])
    if len(found) != 1:
        return None
    (side, choice), s = next(iter(found.items()))
    return side, choice, s
