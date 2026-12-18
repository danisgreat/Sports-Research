"""Book-lines test set: one row per supplied side of every logged card whose result is known.

    python research/model_boost_2026_12_17/book_lines/build.py [--out DIR] [--matches FILE]

Reads only committed repository files (plus the optional match table written by match.py, committed beside this file
as MATCHES.csv) and writes BOOK_LINES.csv, EXCLUDED.csv and DUPLICATES.csv to --out (default: this folder).

The lines are the lines the owner supplied in his requests (they come from sportsbooks). No price, odds or closing line is
read or written. The file is an evaluation set only: never fit, tune or select a model on it.

Sources, in order of preference when the same game and line appear more than once:
  1. OneChat intake cards        research/one_chat/intake/*/CARDS.csv + PICKS.csv, grades research/one_chat/outcomes/*/OUTCOMES.csv
  2. Archived owner requests     archive/settled_minis_*/*/requests/*/EVENT.csv + CONTRACTS.csv (structure only; grades from 4)
  3. 16 Dec ZIP register         research/audit_2026_12_16/logs/{games,markets,supplemental_games,supplemental_markets}.csv
  4. Numbered P-register         research/audit_2026_12_16/actual/history/lines.csv (P-001..P-716, every logged view), with
                                 research/data/GAME_PREDICTION_RANK_LOG.csv (observed values) and
                                 research/audit_2026_12_16/actual/history_forecasts.csv (the audit's own side/line parser and
                                 provider-verified home/away/local date) and the prediction-log 'Scheduled start' lines.
"""
from __future__ import annotations

import argparse
import csv
import glob
import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R = ROOT / "research"
A = R / "audit_2026_12_16"

FIELDS = ["card_id", "source_file", "sport", "competition", "date", "home", "away", "neutral", "family", "subject", "side",
          "line", "period", "endpoint", "result", "observed_value", "card_p", "rank",
          # extra columns
          "side_team", "standard", "contract", "date_basis", "identity_basis", "result_basis", "synthetic_side", "cohort",
          "source_ref", "game_key", "duplicates", "notes"]

# Settlement definitions (ml/one_chat_ops.py ENDPOINTS; soccer and cricket from contracts_for).
ENDPOINTS = {
    "Basketball": ("FULL_GAME", "FULL_GAME_INCL_OT", "POINTS"),
    "Ice Hockey": ("FULL_GAME", "FULL_GAME_INCL_OT_SO", "GOALS"),
    "Rugby League": ("FULL_GAME", "FULL_GAME_INCL_GOLDEN_POINT", "POINTS"),
    "Rugby Union": ("FULL_GAME", "FULL_GAME_80_MINUTES", "POINTS"),
    "American Football": ("FULL_GAME", "FULL_GAME_INCL_OT", "POINTS"),
    "Australian Rules": ("FULL_GAME", "FULL_GAME_FINALS_INCL_EXTRA_TIME", "POINTS"),
    "Baseball": ("FULL_GAME", "FULL_GAME_INCL_EXTRAS", "RUNS"),
    "Tennis": ("FULL_MATCH", "COMPLETED_MATCH_RETIREMENT_PER_RULES_TENNIS_10_6", "GAMES"),
    "Soccer": ("FULL_MATCH", "REGULATION_90", "GOALS"),
    "Cricket": ("FIRST_INNINGS", "SCHEDULED_OVERS_OR_ALL_OUT", "RUNS"),
}
SPORT_OF = {"Australian Football": "Australian Rules", "Basketball": "Basketball", "Baseball": "Baseball",
            "Soccer": "Soccer", "Cricket": "Cricket", "Tennis": "Tennis", "Ice Hockey": "Ice Hockey",
            "American Football": "American Football", "Rugby League": "Rugby League", "Rugby Union": "Rugby Union",
            "basketball": "Basketball", "soccer": "Soccer", "cricket": "Cricket", "tennis": "Tennis",
            "ice hockey": "Ice Hockey", "baseball": "Baseball"}
DRAWS = {"Soccer", "Cricket", "Rugby Union", "Rugby League", "Australian Rules", "American Football"}  # WINNER may tie/draw


# ----------------------------------------------------------------------------------------------------------- helpers
def read(path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [{k: ("" if v in ("nan", "NaN", None) else v) for k, v in r.items()} for r in csv.DictReader(f)]


def rel(path) -> str:
    return Path(path).resolve().relative_to(ROOT).as_posix()


def words(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii").lower()
    return re.findall(r"[a-z0-9]+", plain)


STOP = {"the", "fc", "cf", "sc", "ac", "afc", "cd", "ca", "club", "de", "del", "la", "le", "w", "women", "womens", "men",
        "mens", "u20", "u19", "u21", "team", "and", "of", "city", "united", "real", "sporting", "athletic", "atletico",
        "deportivo", "hc", "hk", "if", "bk", "fk", "sk", "ik", "bc", "kk", "state", "university", "univ", "st",
        "ml", "moneyline", "to", "win", "match", "winner", "game", "games", "points", "point", "pts", "goals", "runs",
        "full", "incl", "including", "ot", "so", "over", "under", "total", "innings", "inning", "1st", "first",
        "handicap", "spread", "line", "run", "puck", "cover", "plus", "minus", "dog", "fav", "regulation", "time",
        "extra", "extras", "golden", "after", "overs", "over", "ball", "balls", "half", "1h", "on", "by", "or", "at",
        "vs", "v", "in", "a", "series", "map", "minutes", "min", "90", "80", "60", "and", "shootout", "sets", "set"}
ALIAS = {  # short names used in contract rows -> words of the full team name
    "a's": "athletics", "dbacks": "diamondbacks", "d-backs": "diamondbacks", "jays": "blue jays", "sox": "sox",
    "nyy": "yankees", "nym": "mets", "lad": "dodgers", "laa": "angels", "sd": "padres", "sf": "giants",
    "sea": "mariners", "tex": "rangers", "hou": "astros", "atl": "braves", "phi": "phillies", "mia": "marlins",
    "wsh": "nationals", "was": "nationals", "chc": "cubs", "cws": "white sox", "mil": "brewers", "stl": "cardinals",
    "pit": "pirates", "cin": "reds", "col": "rockies", "ari": "diamondbacks", "kc": "royals", "min": "twins",
    "det": "tigers", "cle": "guardians", "bal": "orioles", "bos": "red sox", "tb": "rays", "tor": "blue jays",
    "oak": "athletics", "ath": "athletics", "lg": "lg twins", "ssg": "ssg landers", "nc": "nc dinos",
    "kt": "kt wiz", "kia": "kia tigers", "36ers": "36ers adelaide", "sixers": "76ers sixers",
    "cavs": "cavaliers", "mavs": "mavericks", "blazers": "trail blazers trailblazers", "wolves": "timberwolves wolverhampton", "nyi": "islanders",
    "nyr": "rangers", "njd": "devils", "vgk": "golden knights", "tbl": "lightning", "lak": "kings",
    "sjs": "sharks", "nsh": "predators", "uta": "utah", "gaw": "guyana amazon warriors",
    # nicknames used in single register cards (checked against the card titles)
    "eagles": "west coast", "lyon": "lou", "hiroshima": "carp", "hanshin": "tigers", "hanwha": "eagles",
    "klaipeda": "neptunas", "klaipėda": "neptunas", "utena": "juventus", "kulager": "qulager", "alytus": "alytaus",
    "monterrey": "sultanes", "tijuana": "toros", "hradec": "mountfield",
}


def team_words(name: str) -> set[str]:
    out = set()
    for w in words(name):
        if w not in STOP and len(w) >= 2:
            out.add(w)
    return out


CODES = {"cgy": "calgary", "la": "los angeles", "lar": "los angeles rams", "lac": "los angeles chargers clippers",
         "ny": "new york", "nyl": "new york liberty", "sea": "seattle", "lv": "las vegas", "gs": "golden state",
         "no": "new orleans", "sa": "san antonio south africa", "tb": "tampa bay", "kc": "kansas city",
         "ne": "new england", "gb": "green bay", "sf": "san francisco", "jax": "jacksonville", "wpg": "winnipeg",
         "mtl": "montreal", "nj": "new jersey", "vgk": "vegas golden knights", "chi": "chicago", "phx": "phoenix"}


def initials(name: str) -> set[str]:
    ws = [w for w in words(re.sub(r"\(W\)", " women", name or "")) if w not in ("fc", "cf", "sc", "the", "de", "bc", "hc")]
    core = [w for w in ws if w not in ("women", "men", "w")]
    out = set()
    if len(core) >= 2:
        out.add("".join(w[0] for w in core))
        out.add("".join(w[0] for w in core) + "w")
    if core:
        out.add(core[0][:3])
    return out


def code_fits(code: str, name: str) -> bool:
    c = (code or "").lower().strip()
    if not c:
        return False
    if c in CODES and team_words(CODES[c]) & team_words(name):
        return True
    ini = initials(name)
    return c in ini or any(i.startswith(c) for i in ini if len(c) >= 2)


def side_of(text: str, home: str, away: str) -> str | None:
    """HOME/AWAY for a contract row naming one team; None if ambiguous or neither."""
    t = text or ""
    extra = []
    for k, v in ALIAS.items():
        if re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", t.lower()):
            extra.append(v)
    n = team_words(t + " " + " ".join(extra))
    h, a = team_words(home), team_words(away)
    hu, au = h - a, a - h
    hit_h, hit_a = bool(n & hu), bool(n & au)
    if hit_h != hit_a:
        return "HOME" if hit_h else "AWAY"
    # prefix matching (abbreviations such as "Oli" for "Olivetti", "Pyrinto" etc.)
    if not hit_h and not hit_a:
        def pref(ws, us):
            return any(len(w) >= 3 and any(u.startswith(w) or w.startswith(u) for u in us if len(u) >= 3) for w in ws)
        ph, pa = pref(n, hu), pref(n, au)
        if ph != pa:
            return "HOME" if ph else "AWAY"
    if not hit_h and not hit_a:  # initials / team codes in the contract ("MSG 100-ball", "LAR -6.5", "SA PP")
        toks = [w for w in re.findall(r"[A-Za-z0-9]+", t) if 2 <= len(w) <= 4 and w.lower() not in STOP - {"sa"}]
        ch = any(code_fits(w, home) for w in toks)
        ca = any(code_fits(w, away) for w in toks)
        if ch != ca:
            return "HOME" if ch else "AWAY"
        sub_h = any(len(w) >= 5 and any(w in u for u in hu) for w in n)
        sub_a = any(len(w) >= 5 and any(w in u for u in au) for w in n)
        if sub_h != sub_a:
            return "HOME" if sub_h else "AWAY"
    if not hit_h and not hit_a and not n:  # only generic words ("United -2.5"): use the raw words
        raw = set(words(t)) - {"ml", "to", "win", "over", "under", "plus", "minus"}
        rh, ra = set(words(home)) - set(words(away)), set(words(away)) - set(words(home))
        if bool(raw & rh) != bool(raw & ra):
            return "HOME" if raw & rh else "AWAY"
    if hit_h and hit_a:  # both named: the longer overlap wins only if strictly larger
        sh, sa = len(n & hu), len(n & au)
        if sh != sa:
            return "HOME" if sh > sa else "AWAY"
    return None


def num(text):
    try:
        return float(str(text).replace("−", "-").replace("–", "-").strip())
    except (TypeError, ValueError):
        return None


def fmt(x):
    if x is None or x == "":
        return ""
    x = float(x)
    return f"{x:g}"


def settle(family: str, side: str, line, value, sport: str) -> str:
    """Result of a side from the observed value: totals use the count; HANDICAP/WINNER use the home margin."""
    if value is None:
        return ""
    if family in ("TOTAL", "PERIOD", "TEAM_TOTAL", "CORNERS"):
        d = value - line
        if side == "UNDER":
            d = -d
    elif family == "HANDICAP":
        m = value if side == "HOME" else -value
        d = m + line
    elif family == "WINNER":
        m = value if side == "HOME" else -value
        d = m if m != 0 or sport not in DRAWS else -1  # a draw loses a two-way-quoted winner side in a draw sport
        if m == 0 and sport not in DRAWS:
            return "PUSH"
    else:
        return ""
    return "WIN" if d > 0 else "LOSS" if d < 0 else "PUSH"


FLIP = {"WIN": "LOSS", "LOSS": "WIN", "PUSH": "PUSH", "VOID": "VOID"}
OTHER = {"HOME": "AWAY", "AWAY": "HOME", "OVER": "UNDER", "UNDER": "OVER"}


# -------------------------------------------------------------------------------------------------- local game date
TZ_RULES = [  # (regex on competition, IANA zone)
    (r"MLB|NBA|WNBA|NHL|NFL|NCAA|AHL|MLS|NWSL|Leagues Cup|CFL|MEAC|Triple-A|US Open|Winston-Salem|UTR PTT|CPL|WCPL",
     "America/New_York"),
    (r"Liga MX|Mexico|LNBP|El Salvador|Guatemala", "America/Mexico_City"),
    (r"Brasileirao|Libertadores", "America/Sao_Paulo"),
    (r"Argentina", "America/Argentina/Buenos_Aires"),
    (r"Bolivia", "America/La_Paz"),
    (r"Venezuela", "America/Caracas"),
    (r"AFL|NRL|NBL|WNBL|WBBL|BBL|AIHL|Australia Cup|Rugby League World Cup|Bledisloe|Sheffield|A-League", "Australia/Sydney"),
    (r"NPC", "Pacific/Auckland"),
    (r"NPB|J1|J\.League|B\.LEAGUE", "Asia/Tokyo"),
    (r"KBO|KBL|K League|Korea Open|Coupang", "Asia/Seoul"),
    (r"CPBL", "Asia/Taipei"),
    (r"Chinese Super|China|Shanghai", "Asia/Shanghai"),
    (r"Indian Super|Sikkim|Bhutan", "Asia/Kolkata"),
    (r"Saudi", "Asia/Riyadh"),
    (r"UAE|ILT20", "Asia/Dubai"),
    (r"Uzbekistan", "Asia/Tashkent"),
    (r"Kazakhstan|Almaty|Jastar", "Asia/Almaty"),
    (r"Cambodia|ASEAN", "Asia/Bangkok"),
    (r"Singapore|PBA", "Asia/Singapore"),
    (r"Asian Games|Asia Cup|AFC Champions", "Asia/Shanghai"),
    (r"Egypt|Algeria|Uganda|Namibia|African", "Africa/Cairo"),
    (r"Premier League|EFL|Hundred|Championship|Metro Bank|Scot", "Europe/London"),
]


def zone_for(competition: str) -> ZoneInfo:
    for pat, z in TZ_RULES:
        if re.search(pat, competition or ""):
            return ZoneInfo(z)
    if re.search(r"Soccer/|Basketball/|Ice Hockey/|Tennis/", competition or ""):
        return ZoneInfo("Europe/Berlin")
    return ZoneInfo("UTC")


ISO = re.compile(r"(20\d\d-\d\d-\d\d)[T ](\d\d:\d\d)(?::\d\d)?(?:\.\d+)?\s*(Z|[+-]\d\d:?\d\d|UTC)?")
AUS_TZ = re.compile(r"^\s*\**\s*(AEST|AEDT|ACST|ACDT|AWST|Australia)", re.I)


def local_date_from_text(text: str, competition: str) -> str:
    """Local game date from a 'Scheduled start' line: a token with a numeric offset that is not Australian, or a local
    time followed by a non-Australian zone word, is taken as local; UTC and Australian times are converted."""
    zone = zone_for(competition)
    australian = zone.key.startswith(("Australia", "Pacific"))
    best = None
    for m in ISO.finditer(text):
        d, t, off = m.group(1), m.group(2), m.group(3)
        after = text[m.end():m.end() + 30]
        try:
            naive = datetime.fromisoformat(f"{d}T{t}")
        except ValueError:
            continue
        if off in ("Z", "UTC") or re.match(r"^\s*\**`?\s*(UTC|GMT|Z)\b", after):
            return naive.replace(tzinfo=timezone.utc).astimezone(zone).date().isoformat()
        if off:
            sign = 1 if off[0] == "+" else -1
            hh, mm = int(off[1:3]), int(off[-2:])
            offset = timezone(sign * timedelta(hours=hh, minutes=mm))
            aware = naive.replace(tzinfo=offset)
            if hh in (10, 11) and sign > 0 and not australian:
                return aware.astimezone(zone).date().isoformat()
            return aware.astimezone(zone).date().isoformat() if australian or sign < 0 or hh not in (10, 11) else d
        if AUS_TZ.match(after):
            if australian:
                return d
            aware = naive.replace(tzinfo=ZoneInfo("Australia/Sydney"))
            best = best or aware.astimezone(zone).date().isoformat()
            continue
        return d  # bare local time (venue-local is printed first in the logs)
    return best or ""


def scheduled_starts() -> dict[str, tuple[str, str]]:
    """Card -> ('Scheduled start' text, file:line) from the prediction logs (first card section that has one)."""
    key = re.compile(r"(scheduled[ _]start|scheduled first pitch|scheduled kick-?off|scheduled tip-?off|scheduled puck"
                     r" drop|scheduled:|first pitch:|kick-?off:|\*\*start:|start_at:|scheduled_start:)", re.I)
    head = re.compile(r"^#{1,4}\s*[`*]*\s*(P-\d{3})\b")
    found = {}
    for f in sorted(glob.glob(str(ROOT / "prediction logs" / "*.md"))):
        cur = None
        with open(f, encoding="utf-8") as fh:
            for i, ln in enumerate(fh, 1):
                if ln.startswith("#"):
                    m = head.match(ln)
                    cur = m.group(1) if m else (cur if ln.startswith("####") else None)
                    continue
                if cur and cur not in found and key.search(ln) and re.search(r"20\d\d-\d\d-\d\d", ln):
                    seg = ln[key.search(ln).start():][:300]
                    found[cur] = (seg, f"{rel(f)}:{i}")
    return found


# ------------------------------------------------------------------------------------------------- contract parsing
PROP = re.compile(r"\b(strikeouts?|ks\b|rebounds|assists|hits allowed|aces|player|batter|bowler|wickets?|sixes|fours|"
                  r"top (?:run|wicket)|to score|anytime|first goal|first try|disposals|shots on|saves|passing|rushing|"
                  r"receiving|touchdowns? scorer|points? \+ |double-double|home runs?|hr\b|tries scorer|"
                  r"fall of|partnership|highest|most (?!corners)|race to|odd|even|exact|correct score|both teams|btts|"
                  r"clean sheet|margin band|winning margin|\d+\+|draw\b|tie\b|3-way|three-way|double chance|or draw|"
                  r"\bx2\b|\b1x\b|\b12\b|dnb|draw no bet)", re.I)
HALF = re.compile(r"\b(1h|first[- ]half|1st[- ]half|half[- ]time|ht)\b", re.I)
OTHER_PERIOD = re.compile(r"\b(1q|q[1-4]|first quarter|1st quarter|quarter|first period|1st period|p1|f5|first five|"
                          r"first 5|1st inning|first inning|nrfi|yrfi|set [1-5]|[1-5](?:st|nd|rd|th) set|first set|"
                          r"second half|2h|2nd half|first 10|10 overs|15 overs|death)\b", re.I)
REG = re.compile(r"\b(regulation|60 min|60-minute|regular time|3-way)\b", re.I)


WORDNUM = {"six": 6, "five": 5, "ten": 10, "four": 4, "three": 3}
CHECKPOINT = re.compile(r"(?:first[- ]|\b)(?P<b>\d+)[- ]?balls?\b"
                        r"|\b(?:first |after |end of |at |1st )?(?P<n>\d+|six|five|ten)[- ](?:legal )?overs?\b"
                        r"|\bfirst[- ](?P<n2>\d+|six|five|ten)\b(?![- ]inn)"
                        r"|(?P<pp>\bpowerplay\b|\bpp\b)", re.I)


def checkpoint(low: str):
    """(n, unit) of a cricket checkpoint line (runs at the end of over n / ball n), or None."""
    for m in CHECKPOINT.finditer(low):
        if m.group("b"):
            if int(m.group("b")) == 100:
                continue
            return int(m.group("b")), "BALL"
        if m.group("pp"):
            return 6, "OVER"
        raw = m.group("n") or m.group("n2")
        n = WORDNUM.get(raw) or int(raw)
        if n in (20, 50, 100):
            continue
        return n, "OVER"
    return None


def clean_contract(text: str) -> str:
    t = (text or "").split(" [")[0].strip()
    t = t.replace("−", "-").replace("–", "-").replace("—", " - ")
    return re.sub(r"\s+", " ", t)


def colon_form(t: str):
    # NBA:FULL:TOTAL:UNDER:237.5:INCLUDING_OT  /  NHL:FULL:HANDICAP:HOME:-1.5:...
    m = re.match(r"^[A-Z0-9 .]+:(FULL|FIRST_HALF|1H|REG\w*):(TOTAL|HANDICAP|SPREAD|ML|MONEYLINE|WINNER):([A-Z]+):?"
                 r"([+-]?\d+(?:\.\d+)?)?", t)
    return m


def parse_contract(text: str, sport: str, home: str, away: str, first_innings_default: bool = False):
    """(family, subject, subject_side, side, line, period, endpoint, standard) or (None, reason)."""
    t = clean_contract(text)
    if not t:
        return None, "no contract text"
    low = t.lower()
    period, endpoint, _ = ENDPOINTS[sport]
    standard = 1
    cm = colon_form(t)
    if cm:
        part, fam, sd, ln = cm.groups()
        line = num(ln) if ln else None
        if part != "FULL":
            return None, "non full-game colon contract"
        if fam == "TOTAL" and sd in ("OVER", "UNDER") and line is not None:
            return ("TOTAL", "", "", sd, line, period, endpoint, 1), ""
        if fam in ("HANDICAP", "SPREAD") and sd in ("HOME", "AWAY") and line is not None:
            return ("HANDICAP", "", "", sd, line, period, endpoint, 1), ""
        if fam in ("ML", "MONEYLINE", "WINNER") and sd in ("HOME", "AWAY"):
            return ("WINNER", "", "", sd, None, period, endpoint, 1), ""
        return None, "colon contract not understood"
    if PROP.search(t) and not re.search(r"\bcorners?\b", low):
        return None, "prop/double-chance/draw/other market"
    if re.search(r"\bsets?\b", low) and sport == "Tennis" and not re.search(r"\bgames?\b", low):
        return None, "tennis sets market"
    # Age markers belong to the club name. Mask them only when the text also
    # carries a market, so standalone U20 and U20.5 remain valid unders.
    ou_text = t
    if re.search(r"(?i)(?:[+-]\d|\b(?:over|under|win|winner|ml|moneyline)\b|\b[ou]\s*\d+\.\d+)", t):
        ou_text = re.sub(r"(?i)\bu(?:1[0-9]|2[0-3])\b(?!\.\d)", "", t)
    ou = re.search(r"(?i)(?:\b(over|under)\b|(?<![a-z])([ou])(?=\s?\d))\s*:?\s*(\d+(?:\.\d+)?)", ou_text)
    if ou:
        side = (ou.group(1) or ou.group(2)).upper()
        side = "OVER" if side.startswith("O") else "UNDER"
        line = float(ou.group(3))
        named = side_of(re.sub(r"(?i)\b(over|under)\b.*$", "", t), home, away) if (home and away) else None
        if sport == "Soccer":
            if re.search(r"\bcorners?\b", low):
                if "team" in low or named or re.search(r"\bteam\b", low):
                    return None, "team corners"
                return ("CORNERS", "", "", side, line, "FULL_MATCH", "REGULATION_90", 1), ""
            if re.search(r"\bcards?\b|bookings|shots|offsides|fouls", low):
                return None, "soccer non-goal stat"
            if HALF.search(t):
                if "team" in low or named:
                    return None, "team first-half goals"
                return ("PERIOD", "", "", side, line, "FIRST_HALF", "FIRST_HALF_INCL_STOPPAGE", 1), ""
            if OTHER_PERIOD.search(t):
                return None, "soccer non-standard period"
            if "team" in low or named:
                subj = home if named == "HOME" else away if named == "AWAY" else ""
                if not subj:
                    return None, "team goals: team not matched"
                return ("TEAM_TOTAL", subj, named, side, line, "FULL_MATCH", "REGULATION_90", 0), ""
            return ("TOTAL", "", "", side, line, "FULL_MATCH", "REGULATION_90", 1), ""
        if sport == "Cricket":
            subj = home if named == "HOME" else away if named == "AWAY" else ""
            if not subj and first_innings_default:
                subj = "BATTING_FIRST"
            combined = bool(re.search(r"\b(combined|match (?:aggregate|total)|both innings|aggregate)\b", low))
            cp = checkpoint(low)
            if cp:
                n, unit = cp
                if not subj:
                    return None, "cricket checkpoint: batting team not matched"
                tag = re.sub(r"[^A-Z0-9]+", "_", subj.upper()).strip("_")
                std = 1 if (unit == "OVER" and n in (5, 6)) else 0
                return ("PERIOD", subj, named, side, line, f"FIRST_INNINGS_{tag}_{unit}_{n}",
                        f"END_OF_COMPLETED_{unit}_{n}", std), ""
            if re.search(r"\b(2nd|second)[- ]inn", low):
                if not subj:
                    return None, "cricket innings total: batting team not matched"
                tag = re.sub(r"[^A-Z0-9]+", "_", subj.upper()).strip("_")
                return ("TEAM_TOTAL", subj, named, side, line, f"SECOND_INNINGS_{tag}", "INNINGS_COMPLETE", 0), ""
            if combined or not subj:
                if combined:
                    return ("TOTAL", "", "", side, line, "MATCH", "MATCH_AGGREGATE_RUNS", 0), ""
                return None, "cricket innings total: batting team not matched"
            tag = re.sub(r"[^A-Z0-9]+", "_", subj.upper()).strip("_")
            fmtname = ("SCHEDULED_100_BALLS_OR_ALL_OUT" if re.search(r"100[- ]ball", low) else "INNINGS_COMPLETE")
            if re.search(r"\b20 overs\b|t20|\binnings\b|1st inn|first[- ]inn|\bruns\b|team total", low):
                fmtname = "SCHEDULED_OVERS_OR_ALL_OUT" if fmtname == "INNINGS_COMPLETE" else fmtname
            std = 1 if fmtname == "SCHEDULED_OVERS_OR_ALL_OUT" else 0
            return ("TEAM_TOTAL", subj, named, side, line, f"FIRST_INNINGS_{tag}", fmtname, std), ""
        # other sports
        if re.search(r"\bteam total\b|\bteam (?:runs|points|goals)\b", low) or (named and not re.search(r"combined", low)):
            if not named:
                return None, "team total: team not matched"
            if HALF.search(t) or OTHER_PERIOD.search(t):
                return None, "team total for a period"
            subj = home if named == "HOME" else away
            return ("TEAM_TOTAL", subj, named, side, line, period, endpoint, 0), ""
        if HALF.search(t):
            return ("PERIOD", "", "", side, line, "FIRST_HALF", "FIRST_HALF", 0), ""
        if OTHER_PERIOD.search(t):
            return None, "non-standard period total"
        if REG.search(t) and sport in ("Ice Hockey", "Soccer"):
            return ("TOTAL", "", "", side, line, "REGULATION", "REGULATION_60_MINUTES", 0), ""
        if sport == "Tennis" and re.search(r"\bsets?\b", low):
            return None, "tennis sets total"
        if sport == "Rugby Union" and re.search(r"incl|extra", low):
            standard = 0
        return ("TOTAL", "", "", side, line, period, endpoint, standard), ""
    # team-named lines: handicap or winner
    if not (home and away):
        return None, "team line without home/away"
    spread = re.search(r"(?<![\w.])([+-]\d+(?:\.\d+)?)(?![\w.])", t)
    named = side_of(t, home, away)
    if named is None:
        return None, "team not matched to home/away"
    if HALF.search(t) or OTHER_PERIOD.search(t):
        return None, "non-standard period handicap/winner"
    if REG.search(t) and sport == "Ice Hockey":
        return None, "regulation-time handicap/winner"
    if sport == "Tennis" and re.search(r"\bsets?\b", low):
        return None, "tennis sets handicap"
    if spread:
        line = float(spread.group(1))
        if sport == "Soccer":
            return ("HANDICAP", "", "", named, line, "FULL_MATCH", "REGULATION_90", 0), ""
        if sport == "Ice Hockey" and abs(line) == 0.5 and line < 0:
            pass  # -0.5 == winner incl OT/SO in the owner's format; kept as HANDICAP -0.5
        return ("HANDICAP", "", "", named, line, period, endpoint, 1), ""
    if re.search(r"\b(ml|moneyline|money line|to win|win|winner|match win|h2h|head to head|outright)\b", low) or \
            len(team_words(t)) <= 4:
        if sport == "Soccer":
            return ("WINNER", "", "", named, None, "FULL_MATCH", "REGULATION_90", 0), ""
        if sport == "Cricket":
            return ("WINNER", "", "", named, None, "MATCH", "MATCH_RESULT", 0), ""
        return ("WINNER", "", "", named, None, period, endpoint, 1 if sport not in DRAWS else 0), ""
    return None, "team line not understood"


# ------------------------------------------------------------------------------------------------------ title teams
def teams_from_title(title: str):
    """(home, away, sep) from a register title: 'Away @ Home' or 'Home vs Away'."""
    t = (title or "").replace("–", "-")
    segs = re.split(r"\s+[—]\s+|\s+·\s+|\s+-\s+|:\s+|\s*\|\s*", t)
    sep_re = re.compile(r"\s(@|vs\.?|v\.?|at)\s", re.I)
    for seg in segs:
        seg = re.sub(r"\([^)]*\)", "", seg).strip()
        m = sep_re.search(seg)
        if not m:
            continue
        a, b = seg[:m.start()].strip(), seg[m.end():].strip()
        a = re.sub(r"^.*?/\s*\S+\s+", "", a) if "/" in a else a
        b = re.split(r",| in | at | on | game \d| round| match| R\d|\bG\d", b)[0].strip()
        a = re.sub(r"^(MLB|NBA|NHL|NFL|WNBA|KBO|NPB|AFL|NRL|NBL|AHL)\s+", "", a).strip()
        a = re.sub(r"\s+\d+\s*$", "", a).strip()
        b = re.sub(r"\s+\d+\s*$", "", b).strip()
        if not a or not b:
            continue
        sep = m.group(1).lower().rstrip(".")
        return (b, a, "@") if sep in ("@", "at") else (a, b, "vs")
    m = re.search(r"^(.+?)\s+\d+\s*-\s*\d+\s+(.+?)(?:\s*\(|$)", t)
    if m:
        return m.group(1).strip(), m.group(2).strip(), "score"
    return "", "", ""


# ------------------------------------------------------------------------------------------------------ the sources
def onechat_rows():
    cards, picks, outs = {}, {}, {}
    for f in sorted(glob.glob(str(R / "one_chat/intake/*/CARDS.csv"))):
        for r in read(f):
            cards.setdefault(r["card_key"], dict(r, _file=rel(f)))
    for f in sorted(glob.glob(str(R / "one_chat/intake/*/PICKS.csv"))):
        for r in read(f):
            picks.setdefault((r["card_key"], r["label"], r["side"]), dict(r, _file=rel(f)))
    for f in sorted(glob.glob(str(R / "one_chat/outcomes/*/OUTCOMES.csv"))):  # later runs override earlier ones
        for r in read(f):
            outs[(r["card_key"], r["label"], r["side"])] = dict(r, _file=rel(f))
    graded = {(r["card"], r["label"], r["side"]): r for r in read(A / "actual/graded_sides.csv")}
    reqs = {}
    for f in glob.glob(str(ROOT / "archive/settled_minis_*/*/requests/*/CONTRACTS.csv")):
        k = Path(f).parent.name
        for r in read(f):
            reqs[(k, r["label"], r["side"])] = dict(r, _file=rel(f))
    rows = []
    for (k, lab, sd), p in picks.items():
        c = cards[k]
        o = outs.get((k, lab, sd))
        sport = SPORT_OF.get(c["sport"], c["sport"])
        period, endpoint, _ = ENDPOINTS[sport]
        fam = p["family"]
        subj = ""
        req = reqs.get((k, lab, sd))
        g = graded.get((k, lab, sd))
        if sport == "Soccer":
            period, endpoint = {"PERIOD": ("FIRST_HALF", "FIRST_HALF_INCL_STOPPAGE")}.get(fam, ("FULL_MATCH", "REGULATION_90"))
        if req and sport != "Cricket" and req["family"] in ("HANDICAP", "WINNER", "TOTAL", "PERIOD", "CORNERS"):
            fam = req["family"]
        if sport == "Cricket":
            n = None
            if req:
                m = re.match(r"(?P<team>.+?)\s+1st Innings Runs at (?:the )?end of (?:over )?(?P<n>\d+)", req["request_excerpt"], re.I)
                subj, n = m.group("team"), int(m.group("n"))
            elif g:
                subj, n = g["a"], (6 if g["metric"] == "SIX" else 20)
            subj_side = side_of(subj, c["home"], c["away"]) or ""
            subj = c["home"] if subj_side == "HOME" else c["away"] if subj_side == "AWAY" else subj
            tag = re.sub(r"[^A-Z0-9]+", "_", subj.upper()).strip("_")
            if n in (20, 50):
                fam, period, endpoint = "TEAM_TOTAL", f"FIRST_INNINGS_{tag}", f"SCHEDULED_{n}_OVERS_OR_ALL_OUT"
            else:
                fam, period, endpoint = "PERIOD", f"FIRST_INNINGS_{tag}_OVER_{n}", f"END_OF_COMPLETED_OVER_{n}"
        start = c["scheduled_start"]
        dt = datetime.fromisoformat(start).astimezone(zone_for(c["competition"]))
        day = g["date"] if g else dt.date().isoformat()
        line = num(p["line"])
        side_team = c["home"] if sd == "HOME" else c["away"] if sd == "AWAY" else (subj if fam in ("TEAM_TOTAL",) else "")
        rows.append(dict(
            card_id=k, source_file=p["_file"], sport=sport, competition=c["competition"], date=day,
            home=c["home"], away=c["away"], neutral="", family=fam, subject=subj if sport == "Cricket" or fam == "TEAM_TOTAL" else "",
            side=sd, line=fmt(line) if fam != "WINNER" else "", period=period, endpoint=endpoint,
            result=(o or {}).get("grade", ""), observed_value="", card_p=p["p"], rank=p["rank"],
            side_team=side_team, standard=1, contract=(req or {}).get("request_excerpt", f"{fam} {sd} {p['line']}"),
            date_basis="AUDIT_LOCAL_DATE" if g else "REQUEST_SCHEDULED_START", identity_basis="ONECHAT_CARD",
            result_basis="ONECHAT_OUTCOME" if o else "", synthetic_side=0, cohort="ONECHAT",
            source_ref=(o or {}).get("_file", ""), link=k, notes=f"label {lab}; event {p.get('game_id', '')}"))
    return rows


def zip_rows():
    rows = []
    games = {r["fixture_id"]: r for r in read(A / "logs/games.csv")}
    graded = {r["outcome_id"]: r for r in read(A / "actual/graded_sides.csv")}
    for m in read(A / "logs/markets.csv"):
        g = games[m["fixture_id"]]
        sport = SPORT_OF[g["sport"]]
        fam = {"FIRST_HALF_GOALS": "PERIOD", "TOTAL_CORNERS": "CORNERS", "TOTAL_GOALS": "TOTAL",
               "TOTAL_POINTS": "TOTAL", "HANDICAP": "HANDICAP"}[m["family"]]
        period, endpoint, _ = ENDPOINTS[sport]
        if sport == "Soccer":
            period, endpoint = ("FIRST_HALF", "FIRST_HALF_INCL_STOPPAGE") if fam == "PERIOD" else ("FULL_MATCH", "REGULATION_90")
        side = m["side"]
        val = num(m["sporting_value"])
        obs = val
        if fam == "HANDICAP" and val is not None:
            obs = val if side == "HOME" else -val  # sporting_value is the named side's margin
        day = datetime.fromisoformat(g["scheduled"]).astimezone(zone_for(g["competition"])).date().isoformat()
        rows.append(dict(
            card_id=m["fixture_id"], source_file=rel(A / "logs/markets.csv"), sport=sport, competition=g["competition"],
            date=day, home=g["home"], away=g["away"], neutral="", family=fam, subject="", side=side,
            line=fmt(num(m["line"])), period=period, endpoint=endpoint, result=m["sporting_outcome"],
            observed_value=fmt(obs) if obs is not None else "", card_p=m["forecast_probability"], rank="",
            side_team=g["home"] if side == "HOME" else g["away"] if side == "AWAY" else "", standard=1,
            contract=m["contract"], date_basis="REQUEST_SCHEDULED_START", identity_basis="ZIP_REGISTER_OFFICIAL",
            result_basis="ZIP_REGISTER_SPORTING_VALUE", synthetic_side=0, cohort="ZIP", source_ref=m["market_id"],
            notes=""))
    sg = {r["fixture_id"]: r for r in read(A / "logs/supplemental_games.csv")}
    for m in read(A / "logs/supplemental_markets.csv"):
        g = sg[m["fixture_id"]]
        sport = SPORT_OF[g["sport"]]
        home, away = g["home_team"], g["away_team"]
        if not m["recomputed_grade"]:
            continue  # unresolved: excluded below via EXCLUDED.csv
        mt, per = m["market_type"], m["period"]
        period, endpoint, _ = ENDPOINTS[sport]
        subj = ""
        if mt == "spread" or mt == "moneyline":
            fam = "HANDICAP"
            named = m["participant_as_requested"]
            side = "HOME" if named == home else "AWAY" if named == away else side_of(named, home, away)
        elif mt == "total":
            fam = "TOTAL"
            side = {"O": "OVER", "U": "UNDER"}[m["side"]]
        else:  # innings_total
            n = int(per.rsplit("_", 1)[1])
            subj = m["participant_as_requested"]
            subj_side = side_of(subj, home, away)
            subj = home if subj_side == "HOME" else away
            tag = re.sub(r"[^A-Z0-9]+", "_", subj.upper()).strip("_")
            side = {"O": "OVER", "U": "UNDER"}[m["side"]]
            if n in (20, 50):
                fam, period, endpoint = "TEAM_TOTAL", f"FIRST_INNINGS_{tag}", f"SCHEDULED_{n}_OVERS_OR_ALL_OUT"
            else:
                fam, period, endpoint = "PERIOD", f"FIRST_INNINGS_{tag}_OVER_{n}", f"END_OF_COMPLETED_OVER_{n}"
        s1, s2 = num(g["score_1"]), num(g["score_2"])
        obs = None
        if sport != "Cricket" and s1 is not None and s2 is not None and g["result_status"] == "FINAL":
            sh = s1 if g["team_1"] == home else s2
            sa = s2 if g["team_1"] == home else s1
            obs = sh + sa if fam == "TOTAL" else sh - sa
        elif sport == "Cricket" and fam == "TEAM_TOTAL" and m["fixture_id"] == "CA:40721":
            obs = 223.0  # register text: the first innings reached 223 at twenty overs
        elif sport == "Cricket" and fam == "PERIOD" and m["fixture_id"] == "CA:40721":
            obs = 61.0   # and 61 at six overs
        start = g["verified_scheduled_start_aedt"] or g["user_estimated_start_aedt"]
        day = datetime.fromisoformat(start).astimezone(zone_for(g["competition"])).date().isoformat()
        gr = graded.get(m["outcome_id"])
        if gr:
            day = gr["date"]
        rows.append(dict(
            card_id=m["fixture_id"], source_file=rel(A / "logs/supplemental_markets.csv"), sport=sport,
            competition=g["competition"], date=day, home=home, away=away, neutral="", family=fam, subject=subj,
            side=side, line=fmt(num(m["line"])), period=period, endpoint=endpoint, result=m["recomputed_grade"],
            observed_value=fmt(obs) if obs is not None else "", card_p=m["probability"], rank="",
            side_team=(home if side == "HOME" else away if side == "AWAY" else subj), standard=1,
            contract=m["original_outcome_text"], date_basis="AUDIT_LOCAL_DATE" if gr else "REQUEST_SCHEDULED_START",
            identity_basis="ZIP_REGISTER_OFFICIAL", result_basis="ZIP_REGISTER_RECOMPUTED", synthetic_side=0,
            cohort="ZIP_SUPPLEMENT", source_ref=m["outcome_id"], notes=""))
    return rows


COHORT_PRIORITY = ["RANK_LOG_LITERAL", "ANALYST_PRIMARY_V1", "LEGACY_VIEW_NOT_PRIMARY", "LEGACY_ANALYST_NOT_PRIMARY",
                   "LEGACY_ABSTENTION_NOT_PRIMARY", "RESEARCH_ONLY_NOT_PRIMARY"]


def register_rows(matches: dict, excluded: list):
    lines = read(A / "actual/history/lines.csv")
    forecasts = {r["label"]: r for r in read(A / "actual/history_forecasts.csv")}
    fdates = {}
    for r in read(A / "actual/history_forecasts.csv"):
        fdates.setdefault(r["card"], r)
    ranklog = defaultdict(list)
    for r in read(R / "data/GAME_PREDICTION_RANK_LOG.csv"):
        ranklog[r["card_id"]].append(r)
    starts = scheduled_starts()
    # Original local schedules outrank a reporting date or a series lower bound.
    schedules = {r["card"]: r for fn in ("early/joins.csv", "late/forecast_order.csv")
                 for r in read(A / "improve" / fn)}
    # archived owner requests: tag -> (EVENT row, CONTRACTS rows)
    req_event = {}
    for f in glob.glob(str(ROOT / "archive/settled_minis_*/*/requests/*/EVENT.csv")):
        req_event[Path(f).parent.name] = (read(f)[0], read(Path(f).parent / "CONTRACTS.csv"), rel(Path(f).parent / "CONTRACTS.csv"))
    repdate = {}
    for r in lines:
        if r["reporting_date"]:
            repdate.setdefault(r["card"], r["reporting_date"])
    rows = []
    for r in lines:
        card, comp = r["card"], r["competition"] or ""
        sport = SPORT_OF.get(comp.split("/")[0], "")
        src = r["source"].split(" ; ")[0]
        src_file = src.rsplit(":", 1)[0] if re.search(r":\d+$", src) else src
        if re.fullmatch(r"PREDICTION_LOG_COMBINED(_\d+)?\.md", src_file):
            src_file = "prediction logs/" + src_file
        base = dict(card_id=card, source_file=src_file,
                    competition=comp.split("/", 1)[-1], cohort=r["cohort"], contract=r["contract"])
        if not sport:
            excluded.append(dict(base, reason="no sport/competition", row_ref=r["row_id"]))
            continue
        if r["grade"] not in ("WIN", "LOSS", "PUSH", "VOID"):
            excluded.append(dict(base, reason=f"result not known ({r['grade']})", row_ref=r["row_id"]))
            continue
        if r["family"] in ("OTHER", "PLAYER", "BTTS"):
            excluded.append(dict(base, reason=f"family {r['family']}", row_ref=r["row_id"]))
            continue
        tag = re.search(r"\[(?:LOCAL-)?([^\]]+)\]", r["contract"] or "")
        tag = tag.group(1) if tag else ""
        # identity: archived request > audit forecast join (provider) > lines.csv identity > title
        home = away = ""
        ident = ""
        day = ""
        dbasis = ""
        neutral = ""
        if tag in req_event:
            ev = req_event[tag][0]
            home, away, ident = ev["home"], ev["away"], "ARCHIVED_REQUEST_EVENT"
            day = datetime.fromisoformat(ev["scheduled_start"]).astimezone(zone_for(comp)).date().isoformat()
            dbasis = "REQUEST_SCHEDULED_START"
        f = fdates.get(card)
        if f and not home:
            home, away, ident = f["a"], f["b"], "AUDIT_PROVIDER_JOIN"
            if all(len(x) <= 4 and x.upper() == x for x in (home, away)):
                th, ta, _ = teams_from_title(r["title"])
                if th and code_fits(f["a"], th) and code_fits(f["b"], ta) and not (code_fits(f["a"], ta) and code_fits(f["b"], th)):
                    home, away = th, ta
                elif th and code_fits(f["a"], ta) and code_fits(f["b"], th):
                    home, away = ta, th
                elif th and code_fits(f["a"], th) != code_fits(f["a"], ta):
                    home, away = (th, ta) if code_fits(f["a"], th) else (ta, th)
                elif th and code_fits(f["b"], ta) != code_fits(f["b"], th):
                    home, away = (th, ta) if code_fits(f["b"], ta) else (ta, th)
                ident = "AUDIT_PROVIDER_JOIN" + ("_TITLE_NAMES" if home != f["a"] else "")
        if f and not comp.startswith("Tennis"):
            day, dbasis = f["date"], "AUDIT_LOCAL_DATE"
        if not home and r["home"]:
            home, away, ident = r["home"], r["away"], "REGISTER_" + r["identity_basis"]
        if not day and r["date"] and r["identity_basis"] in ("GAP_PROVIDER", "SETTLEMENT_ORDER"):
            day, dbasis = r["date"], "REGISTER_" + r["identity_basis"]
        if not home:
            home, away, sep = teams_from_title(r["title"])
            ident = f"TITLE_{sep.upper()}" if home else ""
        mt = matches.get(card)
        if mt:
            if mt["home"] and side_of(mt["home"], home, away) == "AWAY":
                pass  # provider says the title order was reversed
            home, away, ident = mt["home"], mt["away"], "MATCHED_" + mt["source"]
            day, dbasis = mt["date"], "MATCHED_" + mt["source"]
            neutral = mt.get("neutral", "")
        if not day and card in starts:
            d = local_date_from_text(starts[card][0], comp)
            if d:
                day, dbasis = d, "LOG_SCHEDULED_START"
        if not day and r["date"]:
            day = (date.fromisoformat(r["date"]) - timedelta(days=1)).isoformat() if r["identity_basis"] == "ARCHIVE_SCHEDULE_OFFSET_DATE" and not comp.startswith(("Cricket", "Australian", "Rugby League")) else r["date"]
            dbasis = "REGISTER_" + r["identity_basis"]
        if not day and r["reporting_date"]:
            day, dbasis = r["reporting_date"], "REPORTING_DATE_UPPER_BOUND"
        if not day:  # undated row: the neighbouring numbered card's reporting date (cards are numbered in time order)
            n = int(card[2:])
            near = next((repdate[f"P-{n + k:03d}"] for k in (-1, 1, -2, 2) if f"P-{n + k:03d}" in repdate), "")
            if near:
                day, dbasis = near, "NEIGHBOUR_CARD_REPORTING_DATE"
        if card in schedules and (dbasis in {"REPORTING_DATE_UPPER_BOUND", "NEIGHBOUR_CARD_REPORTING_DATE"}
                                  or dbasis.endswith("_SERIES_EARLIEST")
                                  or card in {"P-148", "P-377", "P-523", "P-584"}):
            day = schedules[card]["date"]
            dbasis = "REVIEWED_LOCAL_SCHEDULE"
        # contract: the audit's own parser first
        fc = forecasts.get(r["row_id"])
        parsed = None
        reason = ""
        if fc and fc["metric"] in ("MARGIN", "TOTAL", "HALF"):
            fam = {"MARGIN": "HANDICAP", "TOTAL": "TOTAL", "HALF": "PERIOD"}[fc["metric"]]
            if fam == "HANDICAP" and r["family"] == "WINNER":
                fam = "WINNER"
            per, end, _ = ENDPOINTS[sport]
            std = 1
            if fam == "PERIOD":
                per, end = ("FIRST_HALF", "FIRST_HALF_INCL_STOPPAGE")
            elif sport == "Soccer":
                per, end = "FULL_MATCH", "REGULATION_90"
                std = 1 if fam == "TOTAL" else 0
            line = float(fc["line"]) if fam != "WINNER" else None
            if fam == "WINNER" and sport in DRAWS:
                std = 0
            parsed = (fam, "", "", fc["side"], line, per, end, std)
            if (fc["a"], fc["b"]) != (home, away):
                # side refers to the audit's a/b (home/away); re-express on our names
                s = fc["a"] if fc["side"] == "HOME" else fc["b"] if fc["side"] == "AWAY" else ""
                if s and fam in ("HANDICAP", "WINNER"):
                    ns = side_of(s, home, away)
                    if ns:
                        parsed = (fam, "", "", ns, line, per, end, std)
        if parsed is None:
            parsed, reason = parse_contract(r["contract"], sport, home, away)
        # The Czech provider omits the club name Motor. Resolve the nickname
        # against the original fixture when the provider has retained the order.
        if parsed is None and r["home"] and mt and mt["orientation"] == "SAME":
            parsed, reason = parse_contract(r["contract"], sport, r["home"], r["away"])
        if parsed is None and tag in req_event:  # the owner's own words for the same line
            text = clean_contract(r["contract"])
            ln = re.search(r"(\d+(?:\.\d+)?)\s*$", text) or re.search(r"(\d+(?:\.\d+)?)", text)
            for cr in req_event[tag][1]:
                if ln and num(cr["line"]) is not None and abs(num(cr["line"])) == float(ln.group(1)) and \
                        cr["side"] in ("OVER", "UNDER") and re.search(r"(?i)\b(over|under)\b", text):
                    ex = cr["request_excerpt"]
                    if cr["side"] in ("OVER", "UNDER"):
                        ex = re.sub(r"Over/Under", "Over" if re.search(r"(?i)\bover\b", text) else "Under", ex)
                        ex = re.sub(r"(?i)1st Innings Runs at (?:the )?end of (\d+) overs(?: Total)?:?", r"\1 overs", ex)
                    parsed, reason = parse_contract(ex, sport, home, away)
                    break
        if parsed is None and sport == "Cricket" and reason.startswith("cricket"):
            parsed, reason = parse_contract(r["contract"], sport, home, away, first_innings_default=True)
        if parsed is None:
            excluded.append(dict(base, reason=reason, row_ref=r["row_id"]))
            continue
        fam, subj, subj_side, side, line, per, end, std = parsed
        if fam not in ("HANDICAP", "WINNER", "TOTAL", "PERIOD", "TEAM_TOTAL", "CORNERS"):
            excluded.append(dict(base, reason=f"family {fam}", row_ref=r["row_id"]))
            continue
        if fam == "HANDICAP" and line is not None and line == 0 and sport not in ("Soccer",):
            fam, line = "HANDICAP", 0.0
        # observed value from the rank log (plain numbers only; text with scores is kept in notes)
        obs, note = None, ""
        for rl in ranklog.get(card, []):
            if clean_contract(rl["selection_or_contract"]) == clean_contract(r["contract"]):
                v = (rl["observed_settlement_value"] or "").strip()
                mv = re.fullmatch(r"\**\s*(\d+(?:\.\d+)?)\s*(?:runs?|goals?|points?|pts|corners?|games?)?\s*\**", v, re.I)
                if mv and fam in ("TOTAL", "PERIOD", "TEAM_TOTAL", "CORNERS"):
                    obs = float(mv.group(1))
                elif v:
                    note = "observed: " + v[:160]
                break
        ep_ok = mt and (mt.get("endpoint", "") in ("", "FT_90", "UNKNOWN_ET", "FINAL_INCL_OT", "FINAL_INCL_SO", "FINAL_INCL_EXTRA", "FT")
                        and not (sport == "Ice Hockey" and mt.get("endpoint") == "FINAL_REG"))
        if ep_ok and mt.get("home_score") not in (None, "") and std == 1 and per in ("FULL_GAME", "FULL_MATCH") and \
                fam in ("HANDICAP", "WINNER", "TOTAL") and obs is None:
            hs, as_ = float(mt["home_score"]), float(mt["away_score"])
            obs = hs + as_ if fam == "TOTAL" else hs - as_
        result = r["grade"]
        rbasis = "REGISTER_GRADE"
        if obs is not None and result in ("WIN", "LOSS", "PUSH"):
            calc = settle(fam, side, line, obs, sport)
            if calc and calc != result:
                note = (note + "; " if note else "") + f"register grade {result} disagrees with observed {fmt(obs)}; kept register grade"
                rbasis = "REGISTER_GRADE_CONFLICT"
        side_team = home if side == "HOME" else away if side == "AWAY" else subj
        rows.append(dict(
            card_id=card, source_file=base["source_file"], sport=sport, competition=base["competition"], date=day,
            home=home, away=away, neutral=neutral, family=fam, subject=subj, side=side,
            line="" if fam == "WINNER" else fmt(line), period=per, endpoint=end, result=result,
            observed_value=fmt(obs) if obs is not None else "", card_p=r["p"],
            rank=r["rank"] if r["rank"] not in ("0", "") else "", side_team=side_team, standard=std,
            contract=clean_contract(r["contract"]), date_basis=dbasis, identity_basis=ident, result_basis=rbasis,
            synthetic_side=0, cohort=r["cohort"], source_ref=r["source"], link=tag if tag in req_event or tag.startswith("MINI") else "",
            notes=(f"view {r['view']}; row {r['row_id']}"
                                                                              + (f"; tag {tag}" if tag else "")
                                                                              + (f"; {note}" if note else ""))))
    return rows


# -------------------------------------------------------------------------------------------------- consolidation
def norm_team(x):
    return " ".join(sorted(team_words(x)))


def game_key(r):
    return "|".join([r["sport"], r["date"], *sorted([norm_team(r["home"]), norm_team(r["away"])])])


def line_key(r):
    return (r["family"], norm_team(r["subject"]), r["period"].split("_")[0] if r["sport"] == "Cricket" else r["period"],
            r["side"] if r["family"] not in ("HANDICAP", "WINNER") else norm_team(r["side_team"]), r["line"])


def complete_sides(rows):
    """Add the missing side of every line (result flipped; pushes and voids carried) and mark it synthetic."""
    by = defaultdict(list)
    for r in rows:
        by[(r["card_id"], r["family"], r["subject"], r["period"], abs(num(r["line"]) or 0) if r["family"] != "TOTAL" else num(r["line"]))].append(r)
    out = list(rows)
    for key, grp in by.items():
        sides = {g["side"] for g in grp}
        for g in grp:
            other = OTHER.get(g["side"])
            if not other or other in sides:
                continue
            if g["family"] == "WINNER" and (g["sport"] in DRAWS or re.search(r"KBO|NPB|CPBL", g["competition"])):
                continue  # a draw/tie would lose both sides: cannot be inferred
            if g["family"] == "HANDICAP" and g["sport"] == "Soccer":
                continue
            line = num(g["line"])
            nl = "" if g["family"] == "WINNER" else fmt(-line if g["family"] == "HANDICAP" else line)
            if g["result"] not in FLIP:
                continue
            n = dict(g, side=other, line=nl, result=FLIP[g["result"]], synthetic_side=1, card_p="", rank="",
                     contract="complement of: " + g["contract"],
                     side_team=g["home"] if other == "HOME" else g["away"] if other == "AWAY" else g["side_team"],
                     notes=(g["notes"] + "; " if g["notes"] else "") + "complement of the logged side")
            if g["family"] == "WINNER" and g["result"] == "PUSH":
                n["result"] = "PUSH"
            out.append(n)
            sides.add(other)
    return out


def consolidate(rows):
    """One row per game+line+side. Keep the first source in priority order; list the others."""
    pri = {"ONECHAT": 0, "ZIP": 1, "ZIP_SUPPLEMENT": 1}
    for c in COHORT_PRIORITY:
        pri.setdefault(c, 2 + COHORT_PRIORITY.index(c))
    rows.sort(key=lambda r: (pri.get(r["cohort"], 9), r["synthetic_side"], r["card_id"]))
    kept, dups, seen = [], [], {}
    for r in rows:
        r["game_key"] = game_key(r)
        r.setdefault("duplicates", "")
        k = (r["game_key"], line_key(r))
        k2 = (r["card_id"], line_key(r))
        k3 = (r.get("link") or r["card_id"], line_key(r))
        hit = seen.get(k2) or seen.get(k3)
        if not hit and k in seen:
            h = seen[k]
            firm = ("REPORTING_DATE_UPPER_BOUND", "")
            # another card on the same teams, date and line: the same game only when both dates are firm and the
            # grades agree (series games between the same teams otherwise collide, e.g. P-296 and P-317)
            if h["date_basis"] not in firm and r["date_basis"] not in firm and h["result"] == r["result"]:
                hit = h
            elif not r["synthetic_side"]:
                r["notes"] = (r["notes"] + "; " if r["notes"] else "") + f"same teams/date/line as {h['card_id']} (kept separately)"
        if hit:
            same = hit["result"] == r["result"]
            if r["card_id"] != hit["card_id"] and r["card_id"] not in hit["duplicates"].split(";"):
                hit["duplicates"] = ";".join(x for x in [hit["duplicates"], r["card_id"]] if x)
            if not hit["rank"] and r["rank"] and r["card_id"] == hit["card_id"]:
                hit["rank"], hit["card_p"] = r["rank"], hit["card_p"] or r["card_p"]
            if not hit["observed_value"] and r["observed_value"]:
                hit["observed_value"] = r["observed_value"]
            dups.append(dict(kept_card=hit["card_id"], kept_cohort=hit["cohort"], dropped_card=r["card_id"],
                             dropped_cohort=r["cohort"], family=r["family"], side=r["side"], line=r["line"],
                             kept_result=hit["result"], dropped_result=r["result"], same_result=int(same),
                             dropped_ref=r["source_ref"]))
            if not same and not r["synthetic_side"]:
                hit["notes"] = (hit["notes"] + "; " if hit["notes"] else "") + f"{r['card_id']}/{r['cohort']} graded {r['result']}"
            continue
        seen.setdefault(k, r)
        seen[k2] = seen[k3] = r
        kept.append(r)
    return kept, dups


def recheck(rows):
    """A side's result follows its observed value where one is given."""
    for r in rows:
        v = num(r["observed_value"])
        if v is None or r["result"] not in ("WIN", "LOSS", "PUSH"):
            continue
        calc = settle(r["family"], r["side"], num(r["line"]) if r["line"] else None, v, r["sport"])
        if calc and calc != r["result"]:
            r["notes"] = (r["notes"] + "; " if r["notes"] else "") + f"grade {r['result']} -> {calc} from observed {r['observed_value']}"
            r["result"] = calc
            r["result_basis"] = "OBSERVED_VALUE"


def write(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def split_cutoff(rows):
    """Keep evidence beyond the exam window in a separate, unscored ledger."""
    sydney = ZoneInfo("Australia/Sydney")
    end = datetime(2026, 12, 16, tzinfo=sydney)
    times = {r["fixture_id"]: r["scheduled"] for r in read(A / "logs/games.csv")}
    times.update({r["fixture_id"]: r["verified_actual_start_aedt"] or r["verified_scheduled_start_aedt"]
                  for r in read(A / "logs/supplemental_games.csv")})
    kept, held = [], []
    for row in rows:
        t = times.get(row["card_id"])
        start = datetime.fromisoformat(t).astimezone(sydney) if t else None
        if start and start >= end:
            reason = "START_AFTER_CUTOFF"
        elif row["date"] >= "2026-12-15":
            # In particular, the 22:30 AEDT China NBL game lacks a verified
            # final timestamp by midnight. Never infer one from duration.
            reason = "FINISH_BY_CUTOFF_UNVERIFIED"
        else:
            kept.append(row)
            continue
        held.append(dict(row, scheduled_aedt=start.isoformat() if start else "", cutoff_reason=reason))
    return kept, held


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE))
    ap.add_argument("--matches", default=str(HERE / "MATCHES.csv"))
    args = ap.parse_args(argv)
    matches = {}
    if Path(args.matches).exists():
        for m in read(args.matches):
            if m.get("accepted") == "1":
                matches[m["card_id"]] = m
            elif m.get("accepted") == "2":  # series: earliest consistent game; date is a lower bound, no score
                matches[m["card_id"]] = dict(m, home_score="", away_score="", source=m["source"] + "_SERIES_EARLIEST")
    excluded = []
    oc = onechat_rows()
    zp = zip_rows()
    for m in read(A / "logs/supplemental_markets.csv"):
        if not m["recomputed_grade"]:
            excluded.append(dict(card_id=m["fixture_id"], source_file=rel(A / "logs/supplemental_markets.csv"),
                                 competition="", cohort="ZIP_SUPPLEMENT", contract=m["original_outcome_text"],
                                 reason="result unresolved in the register (identity conflict / team named Strikers)",
                                 row_ref=m["outcome_id"]))
    rg = register_rows(matches, excluded)
    for r in oc + zp + rg:
        if r["sport"] == "Ice Hockey" and r["family"] == "HANDICAP" and abs(num(r["line"]) or 0) == 0.5:
            r["notes"] = (r["notes"] + "; " if r["notes"] else "") + f"supplied as {r['line']} (hockey -0.5/+0.5 = winner incl OT/SO)"
            r["family"], r["line"] = "WINNER", ""
            if r["result"] == "PUSH":
                r["result"] = "VOID"
    ahl = {event["card_id"]: event for event in read(HERE / "AHL_SCHEDULE.csv")}
    for r in oc + zp + rg:
        event = ahl.get(r["card_id"])
        if not event:
            continue
        if (r["competition"], r["home"], r["away"]) != ("AHL", event["home"], event["away"]):
            raise ValueError(f"AHL participant mismatch: {r['card_id']}")
        r["date"] = event["local_date"]
        r["date_basis"] = "AHL_VENUE_SCHEDULE"
        r["notes"] = (r["notes"] + "; " if r["notes"] else "") + "AHL:" + event["fixture_id"]
    rows = complete_sides(oc + zp + rg)
    recheck(rows)
    kept, dups = consolidate(rows)
    kept = [r for r in kept if r["result"] in ("WIN", "LOSS", "PUSH", "VOID")]
    kept.sort(key=lambda r: (r["date"], r["card_id"], r["family"], r["period"], r["subject"], r["line"], r["side"]))
    out = Path(args.out)
    kept, held = split_cutoff(kept)
    write(out / "HELD_OUT.csv", held, FIELDS + ["scheduled_aedt", "cutoff_reason"])
    write(out / "BOOK_LINES.csv", kept, FIELDS)
    write(out / "EXCLUDED.csv", excluded, ["card_id", "source_file", "competition", "cohort", "contract", "reason", "row_ref"])
    write(out / "DUPLICATES.csv", dups, ["kept_card", "kept_cohort", "dropped_card", "dropped_cohort", "family", "side",
                                         "line", "kept_result", "dropped_result", "same_result", "dropped_ref"])
    print(f"rows {len(kept)}  excluded {len(excluded)}  duplicates {len(dups)}")


if __name__ == "__main__":
    main()
