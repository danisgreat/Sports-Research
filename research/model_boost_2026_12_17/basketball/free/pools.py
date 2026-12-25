"""Which competitions share one set of team ratings.

A competition keeps its own ratings unless the same teams really play in both: NBA preseason with the NBA, the three PBA cups with each other,
and national teams with national teams, men and women apart. National teams never meet clubs, so they never share a pool with them.
Scoring level and home edge stay separate for every competition."""
import re

MEN, WOMEN, PBA = "Basketball/National teams Men", "Basketball/National teams Women", "Basketball/PBA cups"
_NATIONAL = re.compile(r"^Basketball/(EuroBasket|FIBA (?!Europe Cup)|Olympic |Asian Games|Women's international friendly)")
CALENDAR = ("Basketball/WNBA", "Basketball/El Salvador LMB", "Basketball/Mexico LNBP", PBA)      # one season inside a calendar year


def is_national(comp):
    return comp in (MEN, WOMEN) or bool(_NATIONAL.match(comp))


def is_qualifier(comp):
    return is_national(comp) and "Qualif" in comp


def pool_of(comp):
    if comp == "Basketball/NBA Preseason":
        return "Basketball/NBA"
    if comp.startswith("Basketball/PBA "):
        return PBA
    if is_national(comp):
        return WOMEN if "Women" in comp else MEN
    return comp


def season_of(comp, day):
    """The year a season began. China's NBL has played from November or December to April since 2025: that season carries the later year."""
    pool = pool_of(comp)
    if pool == "Basketball/China NBL":
        return day.year + (day.month >= 11)
    return day.year if pool in CALENDAR or day.month >= 7 else day.year - 1


# other spellings of a country -> the name its results are kept under
COUNTRY_NAMES = {"Cote d'Ivoire": "Ivory Coast", "Côte d'Ivoire": "Ivory Coast", "Korea": "South Korea", "Republic of Korea": "South Korea", "Korea Republic": "South Korea", "DPR Korea": "North Korea",
                 "Czechia": "Czech Republic", "Türkiye": "Turkey", "Turkiye": "Turkey", "USA": "United States", "United States of America": "United States", "US Virgin Islands": "Virgin Islands",
                 "Virgin Islands (US)": "Virgin Islands", "UK": "Great Britain", "Democratic Republic of the Congo": "DR Congo", "Democratic Republic of Congo": "DR Congo", "Congo DR": "DR Congo",
                 "Cabo Verde": "Cape Verde", "Hong Kong, China": "Hong Kong", "Hong Kong China": "Hong Kong", "Macao": "Macau", "UAE": "United Arab Emirates", "KSA": "Saudi Arabia",
                 "Bosnia & Herzegovina": "Bosnia and Herzegovina", "Bosnia-Herzegovina": "Bosnia and Herzegovina", "Bosnia": "Bosnia and Herzegovina", "Macedonia": "North Macedonia",
                 "Islamic Republic of Iran": "Iran", "Syrian Arab Republic": "Syria", "Taiwan": "Chinese Taipei", "Viet Nam": "Vietnam", "Holland": "Netherlands"}


def competition_of(text):
    """National-team, Champions League and PBA competitions named in a request. None: not one of these. "": one of these without results on file, or not clear which, so it must be refused."""
    t = " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower().replace("'", "").replace("’", "")).split())
    has = lambda p: re.search(rf"\b({p})\b", t)
    b = "Basketball/"
    if has("3x3|3 x 3|wheelchair"):
        return ""
    if has("champions league"):
        return "" if has("asia|americas|africa|women") else b + ("Basketball Champions League Qualification" if has("qualif\\w*|qualification|preliminary") else "Basketball Champions League")
    if has("pba|philippine cup"):
        return b + ("PBA Philippine Cup" if has("philippine cup") else "PBA Commissioner's Cup" if has("commissioners?") else "PBA Governors' Cup")
    women, pre, q = bool(has("women|womens|ladies|w")), bool(has("pre ?qualif\\w*")), bool(has("qualif\\w*|qualification"))
    stage = " Pre-Qualifiers" if pre else " Qualifiers" if q else ""
    if has("euro ?basket"):
        return "" if women and pre else b + "EuroBasket" + (" Women" if women else "") + stage
    if has("afro ?basket|ameri ?cup|asia cup"):
        cup = "AfroBasket" if has("afro ?basket") else "AmeriCup" if has("ameri ?cup") else "Asia Cup"
        if women:
            if cup == "Asia Cup" and has("division b|div b"):
                return b + "FIBA Women's Asia Cup Division B"
            return "" if pre or q and cup != "AfroBasket" else b + f"FIBA Women's {cup}" + stage
        return "" if pre and cup == "AfroBasket" else b + f"FIBA {cup}" + stage
    if has("olympic|olympics"):
        return b + ("Olympic Qualifiers " if q else "Olympic Games ") + ("Women" if women else "Men")
    if has("asian games"):
        return "" if women else b + "Asian Games Men"
    if has("world cup|worldcup") or has("fiba") and q or has("(european|asian|african|americas?) qualifiers"):
        if women:
            return b + "FIBA Women's World Cup" + (" Qualifiers" if q else "")
        if not q:
            return b + "FIBA World Cup"
        where = [n for p, n in (("europe|european", "European"), ("asia|asian", "Asian"), ("africa|african", "African"), ("americas?|american", "Americas")) if has(p)]
        return "" if len(where) != 1 or pre and where[0] in ("Asian", "African") else b + f"FIBA World Cup {where[0]}" + stage
    return None
