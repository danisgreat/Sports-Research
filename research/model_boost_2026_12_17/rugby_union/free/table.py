"""The completed results table of rugby union (params/results.csv.gz) and the parts the models learn from.

    t = load()           every row that may move a rating: role "train", and "bounded" rows, which move ratings and are never scored nor fitted on
    sevens(t)            men's and women's sevens: all of it is used
    small(t)             the leagues of small_leagues.py: English Championship, Italy, Portugal and women's fifteens
    base(t)              men's fifteens as small_leagues.py knows them (the level of a new league and the spread formula start there)
    fifteens(t)          all men's fifteens: tried for the main model on 25 December 2026 and NOT used, the refit on them failed (plan_20261223.md). The main model keeps its own table (predict_free._results)

Not returned, but in the file with their role: fifteens games before 1 July 1992 (other points for a try) and tour games against clubs and selections.
A bounded row is a result whose source prints no day. It stands on the last day it can have been played, and further games of a club on that day follow a day later each."""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "params", "results.csv.gz")
NUMBERS = ("tries_home", "tries_away", "pens_home", "pens_away", "home_score", "away_score", "neutral")
CLUBS_SERVED = ("Pro D2", "Premiership", "Top 14", "United Rugby Championship", "Japan League One")
POOL = {"ENG Championship": "ENG Championship", "Premiership Women's Rugby": "PWR", "Allianz Cup": "PWR", "Women's Internationals": "WNAT", "Women's Rugby World Cup": "WNAT", "Women's Six Nations": "WNAT", "Super W": "SUPERW", "Super Rugby Aupiki": "AUPIKI",
        "Italy Serie A Elite": "ITALY", "Portugal Divisao de Honra": "PORTUGAL"}


def stagger(d):
    """Day of every row: bounded ones on their last possible day, a club's further ones a day later each, in the order of the file."""
    seen, day = {}, d.day.tolist()
    for i in [i for i, b in enumerate(d.bounded) if b]:
        ks = [(d[c].iat[i], d.day.iat[i]) for c in ("home_key", "away_key")]
        j = max(seen.get(k, 0) for k in ks)
        day[i] += j
        seen.update({k: j + 1 for k in ks})
    return day


def rows(path=None):
    """The file as it is: all rows, text columns."""
    import pandas as pd
    return pd.read_csv(path or FILE, dtype=str, keep_default_na=False)


def load(path=None):
    import datetime as dt
    import pandas as pd
    d = rows(path)
    d = d[d.role.isin(["train", "bounded"])].reset_index(drop=True)
    for c in NUMBERS:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["bounded"], d["day"] = d.role.eq("bounded"), pd.to_datetime(d.date).map(dt.date.toordinal)
    d["day"] = stagger(d)
    d["margin"], d["total"] = d.home_score - d.away_score, d.home_score + d.away_score
    return d.sort_values(["day", "source_ref"], kind="stable").reset_index(drop=True)


def fifteens(t):
    return t[t.lane == "15s"].reset_index(drop=True)


def sevens(t):
    return t[t.lane.str.startswith("7s")].reset_index(drop=True)


def base(t):
    """Rows of the retrain of 23 December 2026 with the facts corrected, and this season's added rows of the club competitions it serves."""
    d = t[(t.lane == "15s") & ~t.bounded & (t.competition != "ENG Championship")]
    return d[(d.part != "gap fill") | (d.date >= "2026-07-01") & d.competition.isin(CLUBS_SERVED)].reset_index(drop=True)


def small(t):
    return pooled(t[t.competition.isin(list(POOL))].reset_index(drop=True))


def pooled(d):
    """One key per side and pool: clubs of the PWR and the Allianz Cup, women's national sides, Super W, Aupiki, English Championship, Italy, Portugal."""
    return d.assign(home_key=d.competition.map(POOL) + ":" + d.home, away_key=d.competition.map(POOL) + ":" + d.away)


# Host country by the name of a sevens leg; the World Cup and the Olympics move
LEGS = {"bordeaux|paris|toulouse|france|marseille": "France", "cape town|nelson mandela|port elizabeth|south africa": "South Africa", "edmonton|vancouver|canada|langford": "Canada", "glasgow|scotland": "Scotland",
        "gold coast|sydney|perth|australia": "Australia", "hamilton|wellington|new zealand": "New Zealand", "hong kong": "Hong Kong", "las vegas|los angeles|new york|usa|atlanta": "United States of America",
        "london|england|birmingham": "England", "madrid|malaga|seville|valladolid|spain": "Spain", "singapore": "Singapore", "tokyo|japan|kitakyushu": "Japan", "dubai": "United Arab Emirates", "china": "China",
        "netherlands|amsterdam": "Netherlands", "sao paulo|brazil": "Brazil"}
OLYMPICS = {2016: "Brazil", 2021: "Japan", 2024: "France", 2028: "United States of America"}


def host(text, year):
    """Host country of a sevens tournament named in the plain text, else None."""
    if re.search(r"\bolympics?\b", text):
        return OLYMPICS.get(year)
    return next((c for rx, c in LEGS.items() if re.search(rf"\b(?:{rx})\b", text)), None)
