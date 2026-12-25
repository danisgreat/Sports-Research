"""Find the sides and the competition of a request in the stored history, only ever inside the same kind (kinds.py) and never in
another country. No match means unknown; nothing here looks at results, prices or lines."""
from __future__ import annotations

import difflib
import re
import unicodedata

import kinds as K
import predict as BASE

# country words of requests -> the country names of the stored tables (which are added automatically)
WORDS = {
    "england": "english", "scotland": "scottish", "wales": "welsh", "northern-ireland": "northern irish", "ireland": "irish|ireland republic|republic of ireland|ireland republic",
    "germany": "german", "spain": "spanish", "italy": "italian", "france": "french", "portugal": "portuguese", "netherlands": "dutch|holland",
    "belgium": "belgian", "turkey": "turkish|turkiye", "greece": "greek", "austria": "austrian", "switzerland": "swiss", "denmark": "danish",
    "sweden": "swedish", "norway": "norwegian", "finland": "finnish", "iceland": "icelandic", "poland": "polish", "romania": "romanian",
    "russia": "russian", "ukraine": "ukrainian", "czech-republic": "czech|czechia", "slovakia": "slovak", "slovenia": "slovenian",
    "croatia": "croatian", "serbia": "serbian", "bosnia-herzegovina": "bosnia|bosnian|bosnia and herzegovina", "bulgaria": "bulgarian",
    "hungary": "hungarian", "albania": "albanian", "macedonia-fyr": "macedonia|north macedonia|macedonian", "montenegro": "montenegrin",
    "israel": "israeli", "cyprus": "cypriot", "malta": "maltese", "georgia": "georgian", "armenia": "armenian", "azerbaijan": "azerbaijani",
    "belarus": "belarusian", "lithuania": "lithuanian", "latvia": "latvian", "estonia": "estonian", "moldova": "moldovan",
    "kazakhstan": "kazakh", "uzbekistan": "uzbek", "kosovo": "kosovan", "faroe-islands": "faroese", "japan": "japanese",
    "korea-republic": "south korea|korea|korean|south korean", "china-pr": "china|chinese", "chinese-taipei": "taiwan|taiwanese", "hong-kong": "hong kong",
    "thailand": "thai", "vietnam": "vietnamese", "indonesia": "indonesian", "malaysia": "malaysian", "singapore": "singaporean", "india": "indian",
    "saudi-arabia": "saudi|saudi arabian", "united-arab-emirates": "uae|emirati|emirates", "qatar": "qatari", "iran": "iranian", "iraq": "iraqi",
    "jordan": "jordanian", "kuwait": "kuwaiti", "bahrain": "bahraini", "oman": "omani", "egypt": "egyptian", "morocco": "moroccan",
    "tunisia": "tunisian", "algeria": "algerian", "south-africa": "south african", "nigeria": "nigerian", "ghana": "ghanaian", "kenya": "kenyan",
    "uganda": "ugandan", "congo-dr": "dr congo|congo dr", "cote-divoire": "ivory coast", "swaziland": "eswatini", "cape-verde-islands": "cape verde",
    "australia": "australian", "new-zealand": "new zealand", "brazil": "brazilian|brasil", "argentina": "argentinian|argentine|argentinean",
    "uruguay": "uruguayan", "paraguay": "paraguayan", "chile": "chilean", "bolivia": "bolivian", "peru": "peruvian", "ecuador": "ecuadorian",
    "colombia": "colombian", "venezuela": "venezuelan", "mexico": "mexican", "united-states": "usa|us|united states of america|american",
    "canada": "canadian", "costa-rica": "costa rican", "guatemala": "guatemalan", "honduras": "honduran", "el-salvador": "salvadoran",
    "panama": "panamanian", "jamaica": "jamaican", "surinam": "suriname", "trinidad-and-tobago": "trinidad", "myanmar": "burma"}
REGION = {"europe": "uefa", "africa": "caf", "asia": "afc", "south america": "conmebol", "north and central america": "concacaf",
          "north america": "concacaf", "central america": "concacaf", "australia and oceania": "ofc", "oceania": "ofc", "world": "",
          "international": ""}
SAME = {"ireland-republic": "ireland", "north-macedonia": "macedonia-fyr", "india-sikkim": "india", "nat": "intl", "ofc cc": "intl", "unknown": "intl"}
NEAR = [{"england", "wales"}, {"england", "scotland"}, {"united-states", "canada"}, {"ireland", "northern-ireland"}, {"switzerland", "liechtenstein"},
        {"australia", "new-zealand"}, {"serbia", "serbia-and-montenegro"}, {"montenegro", "serbia-and-montenegro"}, {"serbia", "montenegro"},
        {"china-pr", "hong-kong"}, {"italy", "san-marino"}, {"spain", "andorra"}, {"england", "gibraltar"}, {"united-states", "puerto-rico"},
        {"singapore", "brunei-darussalam"}]       # leagues that take clubs from over the border
CODE3 = {"eng": "england", "esp": "spain", "ger": "germany", "ita": "italy", "fra": "france", "ned": "netherlands", "por": "portugal",
         "bel": "belgium", "tur": "turkey", "gre": "greece", "sco": "scotland", "aut": "austria", "sui": "switzerland", "den": "denmark",
         "swe": "sweden", "nor": "norway", "pol": "poland", "rou": "romania", "rus": "russia", "ukr": "ukraine", "cze": "czech-republic",
         "cro": "croatia", "srb": "serbia", "hun": "hungary", "isr": "israel", "cyp": "cyprus", "bul": "bulgaria", "svk": "slovakia",
         "slo": "slovenia", "svn": "slovenia", "aze": "azerbaijan", "kaz": "kazakhstan", "blr": "belarus", "fin": "finland", "irl": "ireland",
         "nir": "northern-ireland", "wal": "wales", "lat": "latvia", "ltu": "lithuania", "est": "estonia", "geo": "georgia", "arm": "armenia",
         "bih": "bosnia-herzegovina", "mkd": "macedonia-fyr", "alb": "albania", "mne": "montenegro", "isl": "iceland", "lux": "luxembourg",
         "bra": "brazil", "arg": "argentina", "uru": "uruguay", "par": "paraguay", "chi": "chile", "bol": "bolivia", "per": "peru",
         "ecu": "ecuador", "col": "colombia", "ven": "venezuela", "mex": "mexico", "usa": "united-states", "can": "canada", "jpn": "japan",
         "kor": "korea-republic", "chn": "china-pr", "ksa": "saudi-arabia", "uae": "united-arab-emirates", "qat": "qatar", "egy": "egypt",
         "aus": "australia", "nzl": "new-zealand", "ind": "india", "tha": "thailand", "idn": "indonesia", "mys": "malaysia"}
ALIAS = {("japan", "j league"): "j1 league", ("japan", "j1"): "j1 league", ("spain", "laliga"): "la liga", ("england", "epl"): "premier league",
         ("england", "championship"): "efl championship", ("england", "league one"): "efl league one", ("england", "league two"): "efl league two",
         ("england", "carabao cup"): "efl cup", ("england", "league cup"): "efl cup", ("korea-republic", "k league"): "k league 1",
         ("china-pr", "csl"): "super league", ("brazil", "brasileirao"): "brasileirao serie a", ("brazil", "serie a"): "brasileirao serie a",
         ("brazil", "serie a betano"): "brasileirao serie a", ("brazil", "serie b"): "brasileirao serie b", ("portugal", "liga portugal"): "primeira liga",
         ("saudi-arabia", "professional league"): "pro league", ("saudi-arabia", "roshn league"): "pro league", ("saudi-arabia", "roshn saudi league"): "pro league",
         ("united-states", "major league soccer"): "mls", ("france", "ligue 1 mcdonald s"): "ligue 1", ("france", "ligue 1 mcdonalds"): "ligue 1",
         ("france", "national"): "ligue 3", ("france", "cup"): "coupe de france", ("spain", "laliga2"): "segunda division", ("spain", "la liga 2"): "segunda division",
         ("belgium", "jupiler pro league"): "first division a", ("belgium", "pro league"): "first division a", ("australia", "a league"): "a league",
         ("scotland", "premiership"): "scottish premiership", ("scotland", "championship"): "scottish championship",
         ("argentina", "primera division"): "liga profesional", ("argentina", "torneo betano"): "liga profesional", ("germany", "bundesliga 1"): "bundesliga",
         ("italy", "serie a tim"): "serie a", ("usa", "nwsl"): "nwsl", ("england", "league championship"): "efl championship",
         ("spain", "laliga 2"): "segunda division", ("romania", "superliga"): "liga i", ("israel", "ligat haal"): "premier league",
         ("mexico", "liga bbva mx"): "liga mx"}
# names that can only be a country's first division, for a league stored as "<Country> top tier"
TOP = {"premier league", "super league", "superliga", "super liga", "ligue 1", "ligue professionnelle 1", "premiership", "first division a"}
TOP_IN = {("cameroon", "elite one"), ("croatia", "hnl"), ("croatia", "supersport hnl"), ("hungary", "nb i"), ("nigeria", "npfl"), ("vietnam", "v league 1"),
          ("northern-ireland", "nifl premiership"), ("wales", "cymru premier"), ("cyprus", "league"), ("cyprus", "cyprus league"), ("cambodia", "cpl"),
          ("myanmar", "m league"), ("bangladesh", "bfl"), ("albania", "abissnet superiore"), ("georgia", "crystalbet erovnuli liga"),
          ("georgia", "erovnuli liga"), ("honduras", "liga nacional"), ("el-salvador", "primera division")}
FREE_ALIAS = {"champions league": "uefa champions league", "europa league": "uefa europa league", "conference league": "uefa conference league",
              "bundesliga 1": "bundesliga", "j league": "j1 league", "j1": "j1 league", "laliga": "la liga", "epl": "premier league",
              "championship": "efl championship", "league one": "efl league one", "league two": "efl league two", "carabao cup": "efl cup",
              "league cup": "efl cup", "k league": "k league 1", "csl": "chinese super league", "brasileirao": "brasileirao serie a",
              "major league soccer": "mls", "roshn saudi league": "saudi pro league", "saudi professional league": "saudi pro league",
              "liga portugal": "primeira liga", "serie a tim": "serie a", "club friendlies": "club friendly", "friendly": "club friendly",
              "club friendly games": "club friendly", "friendly international": "international friendly", "international friendlies": "international friendly"}
STAGE = re.compile(r"\s+-\s+.*$|\b(apertura|clausura|regular season|(?:championship|relegation|promotion) (?:group|round)|play[- ]?offs?)\b.*$", re.I)
NUMBERS = {"one", "two", "three", "four", "first", "second", "third", "primera", "segunda", "tercera", "erste", "zweite"}


def same_country(c):
    c = str(c).lower()
    c = re.sub(r"-(w|res|u\d\d)$", "", c)
    return SAME.get(c, c)


def level(name):
    """The parts of a competition name that say which division it is: these must be equal, never merely similar."""
    return {t for t in name.split() if t.isdigit() or len(t) <= 2 or t in NUMBERS}


LOWER = re.compile(r"\b(2|3|4|ii|iii|b|c|d|two|three|second|third|segunda|tercera|championship|challenger?|division 1|first division|leumit|national|reserves?|"
                   r"north|south|east|west|regional\w*|promotion|amateur\w*)\b")


def same_league(text, stored, active):
    """May `text` be another name of the league both sides play in? Never a cup; and when the stored league is not running now
    (its coverage or season has ended), only the country's top league, and only when the text names no lower division."""
    return not cup_text(text) and (active or stored.endswith(" top tier") and not LOWER.search(K.plain(STAGE.sub("", text))))


def cup_text(text):
    return bool(re.search(r"\b(trofeo|trophee|super(?:cup|copa|coppa|taca)|cup|pokal\w*|coppa|copa|coupe|taca|beker|cupa|kupa|kup|puchar|shield|trophy|super ?cup|friendl\w+)\b", K.plain(text)))


class Finder:
    """teams, comps: the rows of ../params/state_teams.csv.gz and state_comps.csv. info: params/identity.json."""

    def __init__(self, teams, comps, info):
        self.teams, self.info = teams, info
        self.kind = [info["keys"].get(t["key"], "men") for t in teams]
        self.country = [same_country(t["key"].split("|", 1)[0]) for t in teams]
        self.comps = {c["comp"]: tuple(info["comps"][c["comp"]]) for c in comps if c["comp"] in info["comps"]}     # kind, country
        self.words = {}
        for ctry in {same_country(c) for c in self.country} | {c for _, c in self.comps.values()} | set(WORDS):
            for w in [ctry.replace("-", " "), *WORDS.get(ctry, "").split("|")]:
                if w and ctry != "intl":
                    self.words[w] = ctry
        self.short = {c: self._cut(K.plain(K.strip_kind(c.replace("Soccer/", ""))), v[1])[0] for c, v in self.comps.items()}
        self.league = {k: c for c, v in info.get("league", {}).items() for k in v["sides"]}
        self._res = {}
        row = {t["key"]: i for i, t in enumerate(teams)}
        # spellings.py: names that the rules below would give to another club than the one the games are stored under
        self.spelt = {(c, n): row[k] for c, d in info.get("spellings", {}).items() for n, k in d.items() if k in row}

    # ------------------------------------------------------------------ competitions
    def _cut(self, name, country=None):
        """(name without its leading or closing country words, country)."""
        toks = name.split()
        for n in (4, 3, 2, 1):
            for part, rest in ((toks[:n], toks[n:]), (toks[-n:], toks[:-n])):
                c = self.words.get(" ".join(part))
                if c and rest and (country in (None, c)):
                    return " ".join(rest), c
        return name, country

    def competition(self, text):
        """(stored competition or None, kind, country or None, name without the country)."""
        text = re.sub(r"^\s*Soccer/", "", str(text or "")).strip()
        kind = K.of_competition(text)
        mine = {c: v[1] for c, v in self.comps.items() if v[0] == kind}
        full = K.plain(text)
        for c in mine:                                                             # the stored name itself
            if K.plain(c.replace("Soccer/", "")) == full:
                return c, kind, mine[c], self.short[c]
        country, confed, body = None, None, text
        m = re.match(r"^([^:]{3,40}):\s*(.+)$", text)
        if m:
            pre = K.plain(m[1])
            body = m[2]
            if pre in REGION:
                country, confed = "intl", REGION[pre]
            else:
                country = self.words.get(pre) or same_country(pre.replace(" ", "-"))
        for b in dict.fromkeys((body, STAGE.sub("", body))):
            name = K.plain(K.strip_kind(b)).replace("qualification", "qualifying")
            name, country2 = self._cut(name, country)
            hit = self._comp(name, country2, confed, mine)
            if hit:
                return hit, kind, mine[hit], self.short[hit]
        return None, kind, country2, name

    def misspelt(self, text):
        """The stored competition of a text with one misspelt country word ("Sapin La Liga"), and the word meant; or (None, "").
        The caller must check that both clubs play there: a similar name alone is never enough."""
        toks = K.plain(re.sub(r"^\s*Soccer/", "", str(text or ""))).split()
        hits = {}
        for i, t in enumerate(toks):
            if t in self.words or len(t) < 4 or len(toks) < 2:
                continue
            near = [w for w in self.words if " " not in w and BASE.misspelt(t, w)]
            if len({self.words[w] for w in near}) == 1:
                c = self.competition(" ".join([*toks[:i], near[0], *toks[i + 1:]]))[0]
                if c:
                    hits[c] = near[0]
        return next(iter(hits.items())) if len(hits) == 1 else (None, "")

    def _comp(self, name, country, confed, mine):
        if country == "intl" or country is None:
            pool = [c for c in mine if country is None or mine[c] == "intl"]
            tries = [f"{confed} {name}"] if confed and not name.startswith(confed) else []
            tries += [name] if country is None or not confed else []
            tries += [FREE_ALIAS[t] for t in (name,) if t in FREE_ALIAS and (country is None or not confed or confed == "uefa")]
        else:
            pool = [c for c in mine if mine[c] == country]
            tries = [name, ALIAS.get((country, name), ""), "top tier" if name in TOP or (country, name) in TOP_IN else ""]
        names = {}
        for c in pool:
            names.setdefault(self.short[c], []).append(c)
            names.setdefault(K.plain(K.strip_kind(c.replace("Soccer/", ""))), []).append(c)
        for t in tries:
            hit = list(dict.fromkeys(names.get(t, []))) if t else []
            if len(hit) == 1:
                return hit[0]
            if len(hit) > 1:                                                       # "premier league" without a country: only its own exact name
                own = [c for c in hit if K.plain(K.strip_kind(c.replace("Soccer/", ""))) == t]
                return own[0] if len(own) == 1 else None
        for t in tries:
            for near in difflib.get_close_matches(t, list(names), n=3, cutoff=0.85) if t else []:
                hit = list(dict.fromkeys(names[near]))
                if level(near) == level(t) and len(hit) == 1 and BASE.misspelt(t, near):
                    return hit[0]
        return None

    # ------------------------------------------------------------------ sides
    def _resolver(self, kind, country):
        """BASE.Resolver over the sides of one kind that may play in `country` (None: anywhere)."""
        k = (kind, country)
        if k not in self._res:
            near = {country}.union(*(s for s in NEAR if country in s)) if country not in (None, "intl") else None
            rows, back = [], []
            for i, t in enumerate(self.teams):
                if self.kind[i] != kind or near and self.country[i] not in near | {"intl"}:
                    continue
                names = [x for x in t["names"].split("|") if x and K.of_side(x) in ("men", kind)]
                pre, own = t["key"].split("|", 1)
                if kind != "men":
                    names = list(dict.fromkeys(names + [K.bare_name(x) for x in names]))
                    own = K.bare_name(own)
                rows.append(dict(t, key=f"{pre}|{own}", names="|".join(names)))
                back.append(i)
            comps = [dict(comp=c) for c, v in self.comps.items()]
            self._res[k] = BASE.Resolver(rows, comps), back
        return self._res[k]

    def side(self, name, comp, comp_kind, country, comp_text=""):
        """(row number or None, how, kind). comp: the stored competition or None."""
        i = self.spelt.get((comp, str(name or "").strip().casefold()))
        if i is not None:
            return i, "exact", self.kind[i]
        kind = K.of_side(name, comp_text)
        low = str(name or "").strip().casefold()
        if low and not re.search(r"[a-z0-9]", unicodedata.normalize("NFKD", low).encode("ascii", "ignore").decode()):      # Hebrew, Arabic: the rules below read
            own = [j for j, t in enumerate(self.teams) if self.kind[j] == kind and low in (n.strip().casefold() for n in t["names"].split("|"))]      # Latin letters only
            return (own[0], "exact", kind) if len(own) == 1 else (None, "unknown", kind)
        code = re.search(r"\(([A-Za-z]{3})\)\s*$", str(name))
        ctry = CODE3.get(code[1].lower()) if code else None
        ctry = ctry or (country if country not in (None, "intl") else None)
        res, back = self._resolver(kind, ctry)
        if not back:
            return None, "unknown", kind
        i, how = res.team(name, comp, None, kind.startswith("women"))
        if kind != "men" and how != "exact":                                        # "Arsenal U21" as such first, then as the under-21 "Arsenal"
            i, how = res.team(K.bare_name(name), comp, None, kind.startswith("women"))
        if i is None:
            return None, "unknown", kind
        t = self.teams[back[i]]
        if how != "exact" and not K.soft(name) <= set().union(*(K.soft(x) for x in [t["name"], *t["names"].split("|")])):
            return None, "unknown", kind                                            # "Arsenal Youth" is not Arsenal
        return back[i], how, kind
