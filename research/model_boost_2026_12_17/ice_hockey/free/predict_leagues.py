"""Ice hockey without any bookmaker number: the served free model plus the leagues added on 23 December 2026.

    predict(game, contracts, as_of=None)   joint(game, as_of=None)      same interface as predict_free.py

A game in one of the 17 leagues predict_free.py already serves is passed to it untouched, so those numbers cannot change. A game in a
league listed in params/hockey_leagues.json.gz is priced by a second copy of the same code with that league's own ratings and
settings (fitted by retrain/engine.py and retrain/ship.py; tests in free/plan_20261223.md). Everything else is refused, with the reason.
Training cutoff of every rating and setting: 22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z).

Dates: the added leagues are filed under the league's LOCAL day everywhere (local_day). predict_free.py files its own leagues under the UTC day."""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import importlib.util
import io
import json
import re
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
MIN_CLUB_GAMES = 5                       # held-out tests only scored clubs with at least this many earlier games


def _load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / "predict_free.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


old, new = _load("_hockey_free_served"), _load("_hockey_free_new_leagues")

# (competition, words in the request, country that must be named or None, home country: another country named means another league)
LEAGUES = [
    ("QMJHL", r"\bqmjhl\b|\blhjmq\b", None, "canada"),
    ("WHL", r"\bwhl\b|western hockey league", None, "canada"),
    ("OHL", r"\bohl\b|ontario hockey league", None, "canada"),
    ("USHL", r"\bushl\b|united states hockey league", None, None),
    ("ECHL", r"\bechl\b", None, None),
    ("SPHL", r"\bsphl\b|southern professional hockey", None, None),
    ("MHL", r"\bmhl\b|molodezhnaya", None, "russia"),
    ("VHL", r"\bvhl\b|vysshaya hockey", None, "russia"),
    ("Czech Maxa liga", r"\b(maxa|chance) liga\b", None, "czech"),
    ("Czech Maxa liga", r"\b1 liga\b", "czech", "czech"),
    ("DEL2", r"\bdel ?2\b", None, "germany"),
    ("ICE Hockey League", r"\bicehl\b|win2day|\bice hl\b", None, "austria"),
    ("ICE Hockey League", r"\bice hockey league\b", "austria", "austria"),
    ("HockeyEttan", r"\bhockey ?ettan\b", None, "sweden"),
    ("Belarus Extraleague", r"\b(extraleague|extraliga|ekstraliga)\b", "belarus", "belarus"),
    ("Erste Liga", r"\berste liga\b", None, "hungary"),
    ("Slovakia 1. Liga", r"\b1 liga\b", "slovakia", "slovakia"),
    ("Slovakia Tipsport liga", r"\b(tipsport|nike|tipos)\b|\b(extraliga|extraleague)\b", "slovakia", "slovakia"),
    ("Alps Hockey League", r"\balps hockey|\balpshl\b", None, None),
    ("Ligue Magnus", r"\bligue magnus\b", None, "france"),
    ("UK Elite League", r"\beihl\b|\b(united kingdom|uk|british|great britain|england)\b.*\belite\b|\belite ice hockey league\b", None, "england"),
    ("Mestis", r"\bmestis\b", None, "finland"),
    ("Auroraliiga Women", r"\bauroraliiga\b|\bnaisten liiga\b", None, "finland"),
    ("Swiss League", r"\bswiss league\b", None, "switzerland"),
    ("Polish Hockey League", r"\bpolish hockey league\b|\b(polska|tauron) hokej liga\b", None, "poland"),
    ("Polish Hockey League", r"\b(phl|thl|ekstraliga)\b", "poland", "poland"),
    ("SDHL Women", r"\bsdhl\b", None, "sweden"),
    ("PWHL Women", r"\bpwhl\b", None, None),
    ("Norway EHL", r"\b(ehl|eliteserien|elitehockey|fjordkraft)\b", "norway", "norway"),
    ("Italy IHL", r"\bihl\b", "italy", "italy"),
    ("NCAA Division I Men", r"^(?!.*\b(division (ii|iii|2|3)|d2|d3|acha)\b).*\bncaa\b", None, None),
    ("Champions Hockey League", r"\bchampions (hockey )?league\b", None, None),
    ("IIHF World Championship", r"^(?!.*\b(u ?\d\d|juniors?|division|div|qualif\w*|friendl\w+|inline|para|sledge)\b).*\bworld (ice hockey )?championships?\b", None, None),
    ("Winter Olympics (men)", r"^(?!.*\b(qualif\w*|youth)\b).*\b(winter olympics|olympic (winter )?games|olympics)\b", None, None),
    ("Austria U20", r"\bebysl\b|\boehv\b.*\bu20\b", None, "austria"),
    ("Austria U20", r"^(?!.*\b(world|championships?|international|friendl\w+|nations?|cup|tournament)\b).*\bu20\b", "austria", "austria"),
]


def _u20(text):
    """Austria's under-20 league also calls itself U20i and EBYSL; the shared code only knows the word U20."""
    text = re.sub(r"\bu20i\b", "U20", str(text), flags=re.I)
    return text + " U20" if re.search(r"\bebysl\b", text, re.I) and not re.search(r"\bu\W?\d\d\b", text, re.I) else text


def resolve(text):
    """The added competition a request's words name, or None. A country that contradicts the league rules it out."""
    text = _u20(text)
    exact = next((c for c, *_ in LEAGUES if c.lower() == str(text).strip().lower()), None)
    if exact:
        return exact
    words = new._plain(text)
    s, named = " ".join(words), {new._COUNTRY[w] for w in words if w in new._COUNTRY}
    for comp, pat, need, home in LEAGUES:
        if re.search(pat, s) and (need is None or need in named) and not (home and named - {home}):
            return comp
    return None


@lru_cache(maxsize=1)
def _params():
    return json.loads(gzip.decompress((HERE / "params/hockey_leagues.json.gz").read_bytes()))


@lru_cache(maxsize=1)
def _recent():
    text = gzip.decompress((HERE / "params/hockey_leagues_recent.csv.gz").read_bytes()).decode("utf8")
    return [dict(day=int(r["day"]), comp=r["comp"], stage=r["stage"], home=r["home"], away=r["away"], neutral=r["neutral"] == "1", lo=int(r["lo"]) if r.get("lo") else None,
                 rh=float(r["rh"]), ra=float(r["ra"]), xh=None, xa=None, sh=None, sa=None) for r in csv.DictReader(io.StringIO(text))]


def _competition(text, sides):
    text = _u20(text)
    gk = new._game_kind(text, sides)
    comp = resolve(text)
    if comp is None or comp not in _params()["mix"] or not new._same(new.kind(comp), gk):
        return None, gk
    if all(k[1] is not None or k[2] for k in sides):         # two junior or reserve sides in a league that has none: another competition
        ck = new.kind(comp)
        have = {new._join(ck, new.kind(t, True)) for t in _params()["final"]["v4"]["teams"].get(comp, {})}
        if not any(new._same(new._join(ck, k), h) for k in sides for h in have):
            return None, gk
    return comp, gk


_served_state = new._state


@lru_cache(maxsize=24)
def _state(cut):
    out = _served_state(cut)
    for r in out.values():
        r.teams = {p: {t: v for t, v in tm.items() if v[3] >= MIN_CLUB_GAMES} for p, tm in r.teams.items()}
    return out


# Other names of a club, written by hand (the tables use the spelling of the source).
ALSO = {
    "Linz": ("Black Wings Linz",), "Graz": ("Graz99ers", "Graz 99ers"), "Ljubljana": ("Olimpija Ljubljana", "HK Olimpija", "Olimpija"), "Pustertal": ("HC Pustertal", "Val Pusteria"),
    "Feldkirch": ("Vorarlberg", "Pioneers Vorarlberg", "Pioneers Feldkirch"), "Villach": ("EC VSV", "Villacher SV"), "Klagenfurt": ("EC KAC", "KAC"), "Bolzano": ("HCB Südtirol", "HC Bozen", "Südtirol Alperia"),
    "Fehérvár": ("Fehérvár AV19",), "Ferencváros": ("FTC Telekom", "FTC"), "Vienna": ("Vienna Capitals",), "Milano": ("Milan",),
    "HD Jesenice": ("Acroni Jesenice", "HDD Jesenice", "SIJ Acroni Jesenice"), "EK Zell am See": ("Zeller Eisbären", "EK Zeller Eisbären", "Eisbären"), "EC-KAC Future Team": ("Klagenfurt II", "KAC II", "EC KAC II"),
    "Red Bull Hockey Juniors": ("Salzburg II", "Salzburg 2", "Red Bull Salzburg II", "RB Hockey Juniors"), "Rittner Buam": ("Ritten", "Renon", "Ritten Sport"), "Wipptal Broncos": ("Vipiteno", "Sterzing", "Sterzing Broncos", "Vipiteno Broncos"),
    "Baranovichi": ("Baranavichy",), "Slavutich": ("Slavutych",), "Dresden": ("Dresdner Eislöwen",), "Weißwasser": ("Weisswasser", "Lausitzer Füchse"),
    "Podhale Nowy Targ": ("MMKS Podhale", "Podhale", "Nowy Targ"), "Banská Bystrica": ("Ban. Bystrica",),
    "Dynamo St. Petersburg": ("Dinamo St. Petersburg", "Dinamo SPb", "Dynamo SPb"), "Dinamo-Altay Barnaul": ("Dyn. Altay", "Dynamo Altay", "Dinamo-Altay"), "Olimpiya Kirovo-Chepetsk": ("Olympia", "Olimpiya", "Olympia Kirovo-Chepetsk"),
    "AIC": ("American International",), "RIT": ("Rochester Institute of Technology", "Rochester"), "RPI": ("Rensselaer",), "LIU": ("Long Island", "Long Island University"), "Massachusetts": ("UMass", "UMass Amherst"),
    "UMass Lowell": ("Massachusetts Lowell", "Mass Lowell", "Lowell"), "Connecticut": ("UConn",), "Omaha": ("Nebraska Omaha",), "Army": ("Army West Point",), "Lake Superior": ("Lake Superior State",), "Alaska": ("Alaska Fairbanks",),
    "Minnesota State": ("Minnesota State Mankato",), "Miami": ("Miami (OH)", "Miami Ohio", "Miami University"), "Bowling Green": ("Bowling Green State",), "Augustana": ("Augustana (SD)", "Augustana University"),
}
# Champions Hockey League: the source names clubs by their town. Current clubs and those of the last seasons.
ALSO.update({
    "Göteborg": ("Frölunda", "Frölunda HC", "Frolunda Gothenburg"), "Skelleftea": ("Skellefteå AIK",), "Växjö": ("Växjö Lakers",), "Rögle": ("Rögle BK", "Rogle Angelholm"), "Lulea": ("Luleå HF", "Luleå Hockey"), "Brynäs": ("Brynäs IF", "Brynas Gavle"),
    "Karlstad": ("Färjestad", "Färjestad BK"), "Berlin": ("Eisbären Berlin", "Eisbären"), "Mannheim": ("Adler Mannheim", "Adler"), "Köln": ("Kölner Haie", "Cologne Sharks", "Cologne"), "München": ("Red Bull München", "EHC Red Bull Munich", "Munich"),
    "Bremerhaven": ("Fischtown Pinguins", "Pinguins Bremerhaven"), "Ingolstadt": ("ERC Ingolstadt",), "Straubing": ("Straubing Tigers",), "Wolfsburg": ("Grizzlys Wolfsburg",), "Fribourg": ("Fribourg-Gottéron", "Gottéron"),
    "Genf": ("Genève-Servette", "Geneve-Servette HC", "Servette", "Geneva"), "Zürich": ("ZSC Lions", "Zurich Lions"), "Zug": ("EV Zug", "EVZ"), "Bern": ("SC Bern",), "Davos": ("HC Davos",), "Lausanne": ("Lausanne HC",), "Biel": ("EHC Biel", "Biel-Bienne"),
    "Rapperswil": ("Rapperswil-Jona Lakers",), "Tappara": ("Tappara Tampere",), "Ilves": ("Ilves Tampere",), "Rauma": ("Lukko Rauma", "Lukko"), "Lappeenranta": ("SaiPa", "SaiPa Lappeenranta"), "KooKoo": ("KooKoo Kouvola",), "Kuopio": ("KalPa", "KalPa Kuopio"),
    "Lahti": ("Pelicans", "Pelicans Lahti", "Lahti Pelicans"), "Turku": ("TPS", "TPS Turku"), "Helsinki": ("HIFK", "IFK Helsinki", "HIFK Helsinki"), "Oulu": ("Kärpät", "Kärpät Oulu"), "Jyväskylä": ("JYP", "JYP Jyväskylä"),
    "Pardubice": ("Dynamo Pardubice",), "Plzen": ("Škoda Plzeň",), "Liberec": ("Bílí Tygři Liberec",), "Trinec": ("Oceláři Třinec",), "Prag": ("Sparta Praha", "Sparta Prague"), "Brno": ("Kometa Brno",), "Králové": ("Mountfield HK", "Hradec Králové"),
    "Ostrava": ("Vítkovice", "Vítkovice Ridera", "HC Vítkovice"), "Boleslav": ("Mladá Boleslav",), "Kosice": ("HC Košice",), "Nitra": ("HK Nitra",), "Bratislava": ("Slovan Bratislava",), "Salzburg": ("Red Bull Salzburg", "RB Salzburg"),
    "Bozen": ("Bolzano", "HCB Südtirol", "Bolzano Alto Adige"), "Tychy": ("GKS Tychy",), "Oswiecim": ("Unia Oświęcim",), "Katowice": ("GKS Katowice",), "Krakow": ("Cracovia", "Cracovia Krakow"), "Bordeaux": ("Boxers de Bordeaux", "Bordeaux Boxers"),
    "Rouen": ("Dragons de Rouen", "Rouen Dragons"), "Grenoble": ("Brûleurs de Loups", "Brûleurs de Loups Grenoble"), "Storhamar": ("Storhamar Hamar", "Storhamar IL"), "Stavanger": ("Stavanger Oilers",), "Herning": ("Herning Blue Fox",),
    "Odense": ("Odense Bulldogs",), "Vojens": ("SønderjyskE", "Sønderjyske Vojens"), "Aalborg": ("Aalborg Pirates",), "Belfast": ("Belfast Giants",), "Sheffield": ("Sheffield Steelers",), "Cardiff": ("Cardiff Devils",),
    "Czechia": ("Czech Republic",), "USA": ("United States", "United States of America"), "Great Britain": ("Britain", "GB", "Team GB"), "South Korea": ("Korea", "Korea Republic")})
# US colleges: a school's name is often part of another school's ("Michigan" and "Michigan Dearborn"), so only the name alone or with its own nickname counts.
NICK = {"AIC": "Yellow Jackets", "Air Force": "Falcons", "Alaska": "Nanooks", "Alaska Anchorage": "Seawolves", "Arizona State": "Sun Devils", "Army": "Black Knights", "Augustana": "Vikings", "Bemidji State": "Beavers",
        "Bentley": "Falcons", "Boston College": "Eagles", "Boston University": "Terriers", "Bowling Green": "Falcons", "Brown": "Bears", "Canisius": "Golden Griffins", "Clarkson": "Golden Knights", "Colgate": "Raiders",
        "Colorado College": "Tigers", "Connecticut": "Huskies", "Cornell": "Big Red", "Dartmouth": "Big Green", "Denver": "Pioneers", "Ferris State": "Bulldogs", "Harvard": "Crimson", "Holy Cross": "Crusaders", "LIU": "Sharks",
        "Lake Superior": "Lakers", "Lindenwood": "Lions", "Maine": "Black Bears", "Massachusetts": "Minutemen", "Merrimack": "Warriors", "Miami": "RedHawks", "Michigan": "Wolverines", "Michigan State": "Spartans",
        "Michigan Tech": "Huskies", "Minnesota": "Golden Gophers", "Minnesota Duluth": "Bulldogs", "Minnesota State": "Mavericks", "New Hampshire": "Wildcats", "Niagara": "Purple Eagles", "North Dakota": "Fighting Hawks",
        "Northeastern": "Huskies", "Northern Michigan": "Wildcats", "Notre Dame": "Fighting Irish", "Ohio State": "Buckeyes", "Omaha": "Mavericks", "Penn State": "Nittany Lions", "Princeton": "Tigers", "Providence": "Friars",
        "Quinnipiac": "Bobcats", "RIT": "Tigers", "RPI": "Engineers", "Robert Morris": "Colonials", "Sacred Heart": "Pioneers", "St. Cloud State": "Huskies", "St. Lawrence": "Saints", "St. Thomas": "Tommies", "Stonehill": "Skyhawks",
        "UMass Lowell": "River Hawks", "Union": "Garnet Chargers", "Vermont": "Catamounts", "Western Michigan": "Broncos", "Wisconsin": "Badgers", "Yale": "Bulldogs"}
_LETTERS = str.maketrans("łŁøØđĐ", "lLoOdD")


def _norm(name):
    return new._main._norm(str(name).translate(_LETTERS).replace("ß", "ss"))


def _forms(club):
    return (club, *ALSO.get(club, ()))


_FILLER = set(new._main.STOP) | {"w", "women", "ladies", "u18", "u19", "u20", "u21", "hockeyclub", "eishockey"}


def _words(name):
    t = _norm(name).replace("/", " ").split()
    return [x for x in t if x not in _FILLER] or t


def _alike(a, b):
    return a == b or (min(len(a), len(b)) >= 5 and (a.startswith(b) or b.startswith(a)))


def _club(raw, look, day):
    """Stricter than the served matcher, which finds "Reaktor" in "Nashville Predators": the same name, or every word of one name found in the
    other, and only one club of the league fits. Clubs not seen for 500 days are ignored when a current one fits."""
    typed = " ".join(str(raw).split()).casefold()
    same = [c for c in look if typed in [f.casefold() for f in _forms(c)]]
    if same:
        return max(same, key=lambda c: look[c]["last"] or 0)
    key = _norm(raw)
    if not re.search("[a-z0-9]", key):                       # Cyrillic and the like clean to nothing: all such names would look the same
        return None
    look = {c: v for c, v in look.items() if re.search("[a-z0-9]", _norm(c))}
    same = [c for c in look if key in [_norm(f) for f in _forms(c)]]
    if same:
        return max(same, key=lambda c: look[c]["last"] or 0)
    if any(c in NICK for c in look):
        plain = lambda t: re.sub("[^a-z0-9]", "", _norm(t))
        same = [c for c in look if c in NICK and plain(raw) in [plain(f) + x for f in _forms(c) for x in ("", plain(NICK[c]))]]
        return same[0] if len(same) == 1 else None
    q, hits = _words(raw), []
    for c in look:
        for w in map(_words, _forms(c)):
            if c not in hits and (all(any(_alike(x, y) for y in w) for x in q) or all(any(_alike(x, y) for y in q) for x in w)):
                hits.append(c)
    now = [c for c in hits if (look[c]["last"] or 0) >= day - 500]
    full = [c for c in now if any(sorted(_words(f)) == sorted(q) for f in _forms(c))]
    for group in (full, now, hits if not now else []):
        if len(group) == 1:
            return group[0]
    return None


NORTH_AMERICA = ("NCAA Division I Men", "ECHL", "WHL", "OHL", "QMJHL", "USHL", "SPHL", "PWHL Women")
# An evening game has the same date in New York as at its own rink, from Halifax to Alaska, so one zone serves all of North America.
ZONE = {"VHL": "Europe/Moscow", "MHL": "Europe/Moscow", "Belarus Extraleague": "Europe/Minsk", "Mestis": "Europe/Helsinki", "Auroraliiga Women": "Europe/Helsinki",
        "UK Elite League": "Europe/London", **{c: "America/New_York" for c in NORTH_AMERICA}}


def local_day(comp, ts):
    """The league's own calendar date of a start time (seconds since 1970, UTC). Every table and rating of the added leagues uses this day."""
    return dt.datetime.fromtimestamp(float(ts), dt.timezone.utc).astimezone(ZoneInfo(ZONE.get(comp, "Europe/Berlin"))).date()


_served_when, _served_basis = new._when, new._basis


def _when(game, comp):
    """The served code rates by UTC day; here the rating day is the local day, the same day the results are filed under."""
    local = _served_when(game, comp)[1]
    return (None if local is None else new._day(local)), local


# Decided on 25 December 2026 (free/plan_20261223.md, "Final refit"). For most of these leagues only play-off games have a source that may be used, and play-off games alone cannot rate a season.
NO_SOURCE = "only play-off games have a source that may be used, no regular season"
LEFT_OUT = {**{c: NO_SOURCE for c in ("SPHL", "WHL", "OHL", "QMJHL", "MHL", "Slovakia 1. Liga", "UK Elite League")}, "Italy IHL": "no source of its past results that may be used was found",
            "Erste Liga": "its last regular season on file is 2020-21, and only 15 games of the last two seasons could test it", "Winter Olympics (men)": "only 30 games could test it, 100 are needed",
            "PWHL Women": "only 77 games could test it, 100 are needed, and no 2026-27 result may be used (the league's terms forbid automated collection)", "ECHL": NO_SOURCE + " (the league's terms allow personal copies only)", "USHL": NO_SOURCE + " (the league's terms allow personal copies only)",
            "Mestis": NO_SOURCE + " (the Finnish federation bars this kind of reader)", "Auroraliiga Women": NO_SOURCE + " (the Finnish federation bars this kind of reader)"}
NOT_BETTER = "not shown better than the league's own average"
# ratings of the season before, 2024-26: Czech Maxa liga -0.0035 [-0.0098, +0.0032], 806 games; Slovakia -0.0064 [-0.0135, +0.0008], 716 games. Every other league's interval lies below zero.
WEAK = {"Czech Maxa liga": NOT_BETTER, "Slovakia Tipsport liga": NOT_BETTER}
TOURNAMENT = ("IIHF World Championship",)        # every game counts as on neutral ice, as in the test; once a year, so no "no results this season" note


def _basis(S):
    """The cautions come right after the league's name: ml.boost prints only the first 90 characters of a basis."""
    text, start = _served_basis(S), f"{S['comp']}: "
    weak = f"weak evidence ({WEAK[S['comp']]}); " if S["comp"] in WEAK else ""
    y = S["local"].year - (S["local"].month < 7)                 # hockey seasons turn on 1 July
    old_only = f"no {y}-{(y + 1) % 100:02d} results on file; " if S["through"] < new._day(dt.date(y, 7, 1)) and S["comp"] not in TOURNAMENT else ""
    return start + "never tested against bookmakers; " + weak + old_only + text[len(start):]


new.params, new._recent, new._competition, new._state, new._team = _params, _recent, _competition, _state, _club
new._when, new._basis, new.ZONE = _when, _basis, ZONE
new.NORTH_AMERICA = ()                   # its only use is a guard for UTC days, which local days do not need


def _which(game):
    """The module that owns the game: the served one unless the competition is one of the added leagues."""
    if not isinstance(game, dict):
        return old
    text, sides = str(game.get("competition") or ""), [old.kind(old._side_name(game, x), True) for x in ("home", "away")]
    if old._competition(text, sides)[0] is not None:
        return old
    if resolve(text) in LEFT_OUT:
        return None
    return new if _competition(text, sides)[0] is not None else old


def _neutral(mod, game):
    """National teams' tournament games are all on neutral ice in the table; the request need not say so."""
    return dict(game, neutral=True) if mod is new and resolve(str(game.get("competition") or "")) in TOURNAMENT else game


def predict(game, contracts, as_of=None):
    mod = _which(game)
    game = _neutral(mod, game)
    if mod is None:
        comp = resolve(str(game["competition"]))
        return [dict(c, p=None, p_push=None, basis=f"refused: {comp} is left out: {LEFT_OUT[comp]}, so no number is given",
                     info_missing=[f"competition left out: {comp}"]) for c in contracts]
    return mod.predict(game, contracts, as_of)


def joint(game, as_of=None):
    mod = _which(game)
    return None if mod is None else mod.joint(_neutral(mod, game), as_of)


GAP = old.GAP
