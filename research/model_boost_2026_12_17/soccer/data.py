"""Assemble the soccer training table (private output) with receipts.

Output: ~/sports_private_data/model_boost_2026_12_17/soccer/tables/games.parquet  (one row per game)
        ~/sports_private_data/model_boost_2026_12_17/soccer/tables/teams.csv       (team key, display names)
        research/model_boost_2026_12_17/soccer/results/data_rows.csv              (rows by competition and year)
        research/model_boost_2026_12_17/soccer/results/data_sources.csv           (receipts: source, files, rows)
        research/model_boost_2026_12_17/soccer/results/crosscheck.csv             (source agreement on shared games)

Sources (priority order; one source per competition-year, preferring a source with half-time scores):
  fd_main   football-data.co.uk main divisions (FT, HT, corners, shots); odds dropped at download (fetch_fdcouk.py)
  fd_extra  football-data.co.uk extra leagues (FT only)
  bulk      research/bulk_history/soccer/MATCHES.csv (openfootball football.json, FT + HT), committed
  ofcl      openfootball champions-league Football.TXT (UEL/UECL 2020-26, FT + HT), gap-fill raw cache
  gapfill   ~/sports_private_data/audit_20261217/gap_fill/combined.csv, FT_90 rows with fit_allowed=1
  scho      schochastics/football-data games.parquet (ODC-By), 90-minute rows only (full_time == 'F')
  intl      martj42/international_results (CC0), national teams; finals with extra time cannot be told apart
            except via shootouts, so only friendlies and qualifiers/league phases are kept as 90-minute rows.

Team identity: key = "<country>|<normalised name>". Names from a new source are linked to existing keys by
(1) votes from games both sources hold (same competition country, date +-1 day, same score), then (2) exact
normalised name in the same country, then (3) a close string match in the same country; otherwise a new key.
International club rows are linked by the club's country (code or schochastics country) or, failing that, by a
unique name across all countries.
"""
from __future__ import annotations

import csv
import difflib
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
GAP = Path.home() / "sports_private_data/audit_20261217/gap_fill"
FD = PRIV / "raw/fdcouk"
OUT = PRIV / "tables"
RES = HERE / "results"
START = date(2005, 7, 1)
CUTOFF = date(2026, 12, 15)

FD_MAIN = {
    "E0": ("Premier League", "england"), "E1": ("EFL Championship", "england"), "E2": ("EFL League One", "england"),
    "E3": ("EFL League Two", "england"), "EC": ("National League", "england"),
    "SC0": ("Scottish Premiership", "scotland"), "SC1": ("Scottish Championship", "scotland"),
    "SC2": ("Scottish League One", "scotland"), "SC3": ("Scottish League Two", "scotland"),
    "D1": ("Bundesliga", "germany"), "D2": ("2. Bundesliga", "germany"), "I1": ("Serie A", "italy"),
    "I2": ("Serie B", "italy"), "SP1": ("La Liga", "spain"), "SP2": ("Segunda Division", "spain"),
    "F1": ("Ligue 1", "france"), "F2": ("Ligue 2", "france"), "N1": ("Eredivisie", "netherlands"),
    "B1": ("Belgium First Division A", "belgium"), "P1": ("Primeira Liga", "portugal"), "T1": ("Super Lig", "turkey"),
    "G1": ("Greek Super League", "greece"),
}
FD_EXTRA = {
    "ARG": ("Argentina Liga Profesional", "argentina"), "AUT": ("Austrian Bundesliga", "austria"),
    "BRA": ("Brasileirao Serie A", "brazil"), "CHN": ("Chinese Super League", "china-pr"),
    "DNK": ("Denmark Superliga", "denmark"), "FIN": ("Veikkausliiga", "finland"),
    "IRL": ("League of Ireland Premier Division", "ireland"), "JPN": ("J1 League", "japan"), "MEX": ("Liga MX", "mexico"),
    "NOR": ("Eliteserien", "norway"), "POL": ("Ekstraklasa", "poland"), "ROU": ("Liga I", "romania"),
    "RUS": ("Russian Premier League", "russia"), "SWE": ("Allsvenskan", "sweden"), "SWZ": ("Swiss Super League", "switzerland"),
    "USA": ("MLS", "united-states"),
}
# top-tier name for schochastics' country slugs where the repository uses a named competition
SCHO_TOP = {c: n for n, c in list(FD_MAIN.values()) + list(FD_EXTRA.values()) if n not in (
    "EFL Championship", "EFL League One", "EFL League Two", "National League", "Scottish Championship",
    "Scottish League One", "Scottish League Two", "2. Bundesliga", "Serie B", "Segunda Division", "Ligue 2")}
SCHO_TOP.update({"korea-republic": "K League 1", "saudi-arabia": "Saudi Pro League", "egypt": "Egyptian Premier League",
                 "algeria": "Algeria Ligue 1", "united-arab-emirates": "UAE Pro League", "kazakhstan": "Kazakhstan Premier League",
                 "uganda": "Uganda Premier League", "venezuela": "Venezuela Primera Division", "guatemala": "Guatemala Liga Nacional",
                 "czech-republic": "Czech Chance Liga", "australia": "A-League Men", "india": "Indian Super League",
                 "uzbekistan": "Uzbekistan Pro Liga", "bhutan": "Bhutan Premier League", "morocco": "Botola Pro",
                 "colombia": "Colombia Primera A", "lithuania": "Lithuania A Lyga", "bosnia-herzegovina": "Bosnia Premier League",
                 "bolivia": "Bolivia Division Profesional", "china-pr": "Chinese Super League", "slovakia": "Slovakia Niké liga",
                 "israel": "Israel Premier League", "armenia": "Armenian Premier League", "qatar": "Qatar Stars League",
                 "iran": "Persian Gulf Pro League", "thailand": "Thai League 1"})
SCHO_INTL = {"UEFA CL": "UEFA Champions League", "UEFA EL": "UEFA Europa League", "UEFA CONF L": "UEFA Conference League",
             "Copa Lib": "Copa Libertadores", "Copa Sud": "Copa Sudamericana", "AFC CL": "AFC Champions League Elite",
             "AFC Pokal": "AFC Champions League Two", "CONCACAF CC": "CONCACAF Champions Cup", "CAF CL": "CAF Champions League",
             "CAF CC": "CAF Confederation Cup", "Fifa Club": "FIFA Club World Cup", "CONCACAF L": "CONCACAF League",
             "OFC CC": "OFC Champions League", "UEFA SC": "UEFA Super Cup", "Recopa": "Recopa Sudamericana",
             "AFC Pres. Cup": "AFC Presidents Cup", "CFU CC": "CFU Club Championship", "UEFA ITC": "UEFA Intertoto Cup",
             "CAF SC": "CAF Super Cup"}
CONFED = {"UEFA": "uefa", "AFC": "afc", "Copa": "conmebol", "CONCACAF": "concacaf", "Leagues Cup": "concacaf",
          "CAF": "caf", "OFC": "ofc"}
# competition -> country pool for repository / gap-fill names ("intl" = clubs from several countries)
COUNTRY = {
    "2. Bundesliga": "germany", "3. Liga": "germany", "A-League Men": "australia", "Algeria Ligue 1": "algeria",
    "Allsvenskan": "sweden", "Argentina Liga Profesional": "argentina", "Armenian Cup": "armenia", "Australia Cup": "australia",
    "Austrian 2. Liga": "austria", "Austrian Bundesliga": "austria", "Belgian Pro League": "belgium",
    "Belgium First Division A": "belgium", "Bhutan Premier League": "bhutan", "Bolivia Copa de la Division Profesional": "bolivia",
    "Botola Pro": "morocco", "Brasileirao Serie A": "brazil", "Brasileirao Serie B": "brazil", "Bundesliga": "germany",
    "Cambodia KCC Pre-Season Cup": "cambodia", "China FA Cup": "china-pr", "China League One": "china-pr",
    "Chinese Super League": "china-pr", "Colombia Primera A": "colombia", "Coppa Italia": "italy", "Coupang Play Series": "intl",
    "Czech Chance Liga": "czech-republic", "Czech MOL Cup": "czech-republic", "Denmark DBU Pokalen": "denmark",
    "Denmark Superliga": "denmark", "EFL Championship": "england", "EFL Cup": "england", "EFL League One": "england",
    "EFL League Two": "england", "Egyptian Premier League": "egypt", "Eredivisie": "netherlands", "France Ligue 3": "france",
    "Greek Super League": "greece", "Guatemala Liga Nacional": "guatemala", "Indian Super League": "india",
    "Israel State Cup": "israel", "Israel U19 Elite Division": "israel-u19", "J1 League": "japan", "K League 1": "korea-republic",
    "Kazakhstan Premier League": "kazakhstan", "La Liga": "spain", "Liga MX": "mexico", "Liga MX Femenil": "mexico-w",
    "Ligue 1": "france", "Ligue 2": "france", "Lithuania I Lyga": "lithuania", "MLS": "united-states", "MLS NEXT Pro": "united-states",
    "Mexico Liga Premier Serie A": "mexico", "NWSL": "united-states-w", "Premier League": "england", "Primeira Liga": "portugal",
    "Prva Liga Republike Srpske": "bosnia-herzegovina", "Saudi Pro League": "saudi-arabia", "Scottish Premiership": "scotland",
    "Segunda Division": "spain", "Serie A": "italy", "Serie B": "italy", "Sikkim SFA A Division S-League": "india-sikkim",
    "Slovakia Slovnaft Cup": "slovakia", "Super Lig": "turkey", "UAE Pro League": "united-arab-emirates",
    "Uganda Premier League": "uganda", "Uzbekistan Pro Liga": "uzbekistan", "Venezuela Primera Division": "venezuela",
    "Argentina Primera C Reserves": "argentina-res", "Brasileirao Serie B ": "brazil",
    "Eliteserien": "norway", "Swiss Super League": "switzerland", "Colombia Primera A": "colombia",
    "Chile Primera Division": "chile", "Russian Premier League": "russia", "FA Cup": "england", "Copa del Rey": "spain",
    "DFB Pokal": "germany", "Coupe de France": "france", "J.League Levain Cup": "japan", "Ekstraklasa": "poland",
    "Veikkausliiga": "finland", "League of Ireland Premier Division": "ireland", "Liga I": "romania",
    "Men's international friendly": "nat", "UEFA Nations League": "nat", "ASEAN Cup": "nat", "International qualifier": "nat",
}
COMP_ALIAS = {"Belgian Pro League": "Belgium First Division A", "LaLiga": "La Liga"}
CODE3 = {"ENG": "england", "ESP": "spain", "GER": "germany", "ITA": "italy", "FRA": "france", "NED": "netherlands",
         "POR": "portugal", "BEL": "belgium", "TUR": "turkey", "GRE": "greece", "SCO": "scotland", "AUT": "austria",
         "SUI": "switzerland", "DEN": "denmark", "SWE": "sweden", "NOR": "norway", "POL": "poland", "ROU": "romania",
         "RUS": "russia", "UKR": "ukraine", "CZE": "czech-republic", "CRO": "croatia", "SRB": "serbia", "HUN": "hungary",
         "ISR": "israel", "CYP": "cyprus", "BUL": "bulgaria", "SVK": "slovakia", "SVN": "slovenia", "AZE": "azerbaijan",
         "KAZ": "kazakhstan", "BLR": "belarus", "FIN": "finland", "IRL": "ireland", "NIR": "northern-ireland", "WAL": "wales",
         "LVA": "latvia", "LTU": "lithuania", "EST": "estonia", "MDA": "moldova", "GEO": "georgia", "ARM": "armenia",
         "BIH": "bosnia-herzegovina", "MKD": "north-macedonia", "ALB": "albania", "MNE": "montenegro", "KOS": "kosovo",
         "ISL": "iceland", "FRO": "faroe-islands", "LUX": "luxembourg", "MLT": "malta", "AND": "andorra", "GIB": "gibraltar",
         "SMR": "san-marino", "LIE": "liechtenstein", "BRA": "brazil", "ARG": "argentina", "JPN": "japan",
         "KOR": "korea-republic", "CHN": "china-pr", "SAU": "saudi-arabia", "KSA": "saudi-arabia", "USA": "united-states",
         "MEX": "mexico", "AUS": "australia", "QAT": "qatar", "UAE": "united-arab-emirates", "ARE": "united-arab-emirates",
         "IRN": "iran", "URU": "uruguay", "CHI": "chile", "COL": "colombia", "EGY": "egypt", "MAR": "morocco",
         "TUN": "tunisia", "ALG": "algeria", "RSA": "south-africa", "IND": "india", "THA": "thailand", "VIE": "vietnam",
         "IDN": "indonesia", "MAS": "malaysia", "UZB": "uzbekistan", "CAN": "canada", "PAR": "paraguay", "PER": "peru",
         "ECU": "ecuador", "BOL": "bolivia", "VEN": "venezuela", "CRC": "costa-rica", "HON": "honduras",
         "GUA": "guatemala", "SLV": "el-salvador", "PAN": "panama", "JAM": "jamaica", "NGA": "nigeria", "GHA": "ghana",
         "KEN": "kenya", "UGA": "uganda", "CMR": "cameroon", "SEN": "senegal", "IRQ": "iraq", "JOR": "jordan",
         "KUW": "kuwait", "BHR": "bahrain", "OMA": "oman", "LBN": "lebanon", "SYR": "syria", "SIN": "singapore",
         "HKG": "hong-kong", "PHI": "philippines", "CAM": "cambodia", "MYA": "myanmar", "NZL": "new-zealand"}

STOP = {"fc", "cf", "afc", "sc", "cd", "club", "the", "fk", "sk", "nk", "ac", "sad", "cp", "ssd", "1.", "sv", "ss", "as",
        "calcio", "football", "futbol", "clube", "de", "kv", "kaa", "krc", "rsc", "us", "ud", "rcd", "cfc", "bk", "if", "ff"}


def norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("'", "")
    s = re.sub(r"\((?:[a-z]{2,4}|\w+)\)", " ", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    toks = [t for t in s.split() if t not in STOP]
    return " ".join(toks) or s.strip()


def comp_country(comp: str) -> str:
    c = comp.replace("Soccer/", "")
    if c in COUNTRY:
        return COUNTRY[c]
    if c.startswith(("UEFA Women", "Women")):
        return "intl-w"
    if c.startswith(("UEFA", "AFC", "Copa", "CONCACAF", "CAF", "OFC", "FIFA", "Leagues Cup", "Men's club", "Recopa", "CFU")):
        return "intl"
    return "c:" + norm(c)


def confed(comp: str) -> str:
    c = comp.replace("Soccer/", "")
    for k, v in CONFED.items():
        if c.startswith(k):
            return v
    return ""


# --------------------------------------------------------------------------- readers
def _int(x):
    try:
        v = float(x)
        return int(v) if np.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _date(s):
    s = str(s).strip()
    for f in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def read_fd():
    rows = []
    rec = pd.read_csv(FD / "receipts.csv")
    rec = rec[rec.status == 200]
    for r in rec.itertuples():
        path = FD / r.file
        d = pd.read_csv(path, dtype=str, keep_default_na=False)
        if r.file.startswith("new_"):
            code = r.file[4:7]
            comp, ctry = FD_EXTRA[code]
            src, h, a, fh, fa = "fd_extra", "Home", "Away", "HG", "AG"
        else:
            code = r.file.split("_")[2].split(".")[0]
            comp, ctry = FD_MAIN[code]
            src, h, a, fh, fa = "fd_main", "HomeTeam", "AwayTeam", "FTHG", "FTAG"
            if "HomeTeam" not in d:
                h, a = "Home", "Away"
        for x in d.to_dict("records"):
            dt = _date(x.get("Date", ""))
            hg, ag = _int(x.get(fh)), _int(x.get(fa))
            if dt is None or hg is None or ag is None or not x.get(h) or not x.get(a):
                continue
            rows.append(dict(comp="Soccer/" + comp, country=ctry, date=dt, home=x[h].strip(), away=x[a].strip(),
                             ft_h=hg, ft_a=ag, ht_h=_int(x.get("HTHG")), ht_a=_int(x.get("HTAG")),
                             c_h=_int(x.get("HC")), c_a=_int(x.get("AC")), s_h=_int(x.get("HS")), s_a=_int(x.get("AS")),
                             st_h=_int(x.get("HST")), st_a=_int(x.get("AST")), neutral=0, src=src,
                             ref=f"{r.url}#{r.sha256_original[:12]}", hc_home=None, hc_away=None))
    return pd.DataFrame(rows)


def read_bulk():
    d = pd.read_csv(ROOT / "research/bulk_history/soccer/MATCHES.csv")
    d = d.dropna(subset=["ft_home", "ft_away"])
    out = pd.DataFrame(dict(comp=d.competition.map(lambda c: "Soccer/" + COMP_ALIAS.get(c[7:], c[7:])),
                            date=pd.to_datetime(d.date).dt.date, home=d.home, away=d.away,
                            ft_h=d.ft_home.astype(int), ft_a=d.ft_away.astype(int), ht_h=d.ht_home, ht_a=d.ht_away,
                            neutral=0, src="bulk", ref=d.source_url))
    out["country"] = out.comp.map(comp_country)
    return out


LINE = re.compile(r"^\s*(?:(\d{1,2}[.:]\d{2})\s+)?(?P<h>.+?)\s+v\s+(?P<a>.+?)\s{2,}(?P<fh>\d+)-(?P<fa>\d+)"
                  r"(?:\s*\((?P<hh>\d+)-(?P<ha>\d+)\))?(?P<rest>.*)$")
DAY = re.compile(r"^\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\w*\s+(?P<m>[A-Z][a-z]{2})\w*\s+(?P<d>\d{1,2})(?:\s+(?P<y>\d{4}))?")
MON = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}


def read_ofcl():
    rows = []
    base = GAP / "soccer_cups_intl/raw/openfootball_champions_league"
    names = {"cl": "UEFA Champions League", "el": "UEFA Europa League", "conf": "UEFA Conference League",
             "clq": "UEFA Champions League Qualifying", "elq": "UEFA Europa League Qualifying",
             "confq": "UEFA Conference League Qualifying"}
    for p in sorted(base.glob("*/*.txt")):
        season, kind = p.parent.name, p.stem
        y0 = int(season[:4])
        cur, year = None, y0
        for ln in p.read_text(encoding="utf-8").splitlines():
            m = DAY.match(ln)
            if m and " v " not in ln:
                mo = MON.get(m["m"])
                yy = int(m["y"]) if m["y"] else (y0 if mo >= 7 else y0 + 1)
                cur = date(yy, mo, int(m["d"]))
                continue
            m = LINE.match(ln)
            if not m or cur is None:
                continue
            rest = m["rest"]
            if re.search(r"a\.e\.t|pen|aet", rest, re.I):
                continue  # 90-minute score not certain
            def team(t):
                c = re.search(r"\(([A-Z]{3})\)\s*$", t.strip())
                return re.sub(r"\s*\([A-Z]{3}\)\s*$", "", t.strip()), CODE3.get(c[1], "") if c else ""
            (h, hc), (a, ac) = team(m["h"]), team(m["a"])
            rows.append(dict(comp="Soccer/" + names[kind], country="intl", date=cur, home=h, away=a,
                             ft_h=int(m["fh"]), ft_a=int(m["fa"]), ht_h=_int(m["hh"]), ht_a=_int(m["ha"]), neutral=0,
                             src="ofcl", ref=f"openfootball/champions-league/{season}/{kind}.txt", hc_home=hc, hc_away=ac))
    return pd.DataFrame(rows)


def read_gapfill():
    d = pd.read_csv(GAP / "combined.csv", low_memory=False)
    d = d[(d.sport == "Soccer") & (d.fit_allowed == 1) & d.endpoint.astype(str).str.match(r"^FT_90")]
    d = d.dropna(subset=["home_score", "away_score", "date"])
    # one source per competition-year: the one holding the most rows
    n = d.groupby(["scope", "year", "source_id"]).size().rename("n").reset_index()
    best = n.sort_values("n", ascending=False).drop_duplicates(["scope", "year"])
    d = d.merge(best[["scope", "year", "source_id"]], on=["scope", "year", "source_id"])
    ctry_ref = d.source_ref.astype(str).str.extract(r"\| (?P<h>[^|]+?) \((?P<hc>[^)]+)\) vs (?P<a>[^|]+?) \((?P<ac>[^)]+)\) \|")
    out = pd.DataFrame(dict(comp=d.scope.map(lambda c: "Soccer/" + COMP_ALIAS.get(c[7:], c[7:])),
                            date=pd.to_datetime(d.date).dt.date, home=d.home.astype(str), away=d.away.astype(str),
                            ft_h=d.home_score.astype(int), ft_a=d.away_score.astype(int), ht_h=None, ht_a=None,
                            neutral=d.neutral.fillna(0).astype(int), src="gapfill:" + d.source_id,
                            ref=d.source_ref.astype(str).str[:120],
                            hc_home=ctry_ref.hc.fillna("").str.lower().str.replace(" ", "-").values,
                            hc_away=ctry_ref.ac.fillna("").str.lower().str.replace(" ", "-").values))
    out["country"] = out.comp.map(comp_country)
    return out


def read_scho():
    g = pd.read_parquet(GAP / "soccer_leagues/raw/schochastics/games.parquet")
    g = g[(g.date >= START) & (g.full_time == "F")].dropna(subset=["competition", "home", "away", "gh", "ga"])
    g = g.astype({"competition": str, "home": str, "away": str})
    nat = g.level == "national"
    comp = np.where(nat, g.competition.map(lambda c: "Soccer/" + SCHO_TOP.get(c, c.replace("-", " ").title() + " top tier")),
                    g.competition.map(lambda c: "Soccer/" + SCHO_INTL.get(c, c)))
    out = pd.DataFrame(dict(comp=comp, country=np.where(nat, g.competition, "intl"), date=g.date, home=g.home, away=g.away,
                            ft_h=g.gh.astype(int), ft_a=g.ga.astype(int), ht_h=None, ht_a=None, neutral=0, src="scho",
                            ref="schochastics/football-data games.parquet", hc_home=g.home_country.values,
                            hc_away=g.away_country.values, id_h=g.home_ident.values, id_a=g.away_ident.values))
    return out


def read_intl():
    p = GAP / "soccer_cups_intl/raw/martj42_international_results/results.csv"
    d = pd.read_csv(p)
    d = d.dropna(subset=["home_score", "away_score"])
    d["date"] = pd.to_datetime(d.date).dt.date
    d = d[d.date >= START]
    t = d.tournament.astype(str)
    keep = t.str.contains("Friendly|qualification|Nations League", case=False) & ~t.str.contains("play-off", case=False)
    # tournaments' knockout games may include extra time; keep group-stage-like tournaments only when not a final round
    d = d[keep]
    comp = np.where(t[keep].str.contains("Friendly"), "Soccer/Men's international friendly",
                    np.where(t[keep].str.contains("Nations League"), "Soccer/UEFA Nations League", "Soccer/International qualifier"))
    return pd.DataFrame(dict(comp=comp, country="nat", date=d.date, home=d.home_team, away=d.away_team,
                             ft_h=d.home_score.astype(int), ft_a=d.away_score.astype(int), ht_h=None, ht_a=None,
                             neutral=(d.neutral.astype(str).str.upper() == "TRUE").astype(int), src="intl",
                             ref="martj42/international_results results.csv:" + t[keep]))


def read_espn():
    p = PRIV / "raw/espn/games.csv"
    if not p.exists():
        return pd.DataFrame()
    d = pd.read_csv(p, low_memory=False).drop_duplicates(["slug", "event_id"])
    d = d[~d.status.astype(str).str.contains("AET|PEN|ABANDON|CANCEL|POSTPONE|FORFEIT", case=False)]
    dt = pd.to_datetime(d.date_utc, utc=True).dt.date
    out = pd.DataFrame(dict(comp="Soccer/" + d.comp, date=dt, home=d.home.astype(str), away=d.away.astype(str),
                            ft_h=d.ft_h.astype(int), ft_a=d.ft_a.astype(int), ht_h=d.ht_h, ht_a=d.ht_a, c_h=d.c_h,
                            c_a=d.c_a, s_h=d.s_h, s_a=d.s_a, st_h=d.st_h, st_a=d.st_a, neutral=d.neutral.fillna(0).astype(int),
                            src="espn", ref="espn:" + d.slug + ":" + d.event_id.astype(str)))
    # corner misreports: ESPN sometimes lists near-zero corners or no shots for a game; treat those as missing
    badc = (pd.to_numeric(out.c_h, errors="coerce") + pd.to_numeric(out.c_a, errors="coerce") < 4) | \
        (pd.to_numeric(out.s_h, errors="coerce").fillna(0) + pd.to_numeric(out.s_a, errors="coerce").fillna(0) == 0)
    out.loc[badc, ["c_h", "c_a", "s_h", "s_a", "st_h", "st_a"]] = np.nan
    out["country"] = out.comp.map(comp_country)
    return out


# --------------------------------------------------------------------------- linking
class Registry:
    def __init__(self):
        self.keys = {}            # key -> Counter(display names)
        self.by_norm = defaultdict(set)   # norm -> keys (all countries)
        self.games = defaultdict(list)    # country -> list of (date ordinal, ft_h, ft_a, key_h, key_a)
        self.by_country = defaultdict(set)  # country -> norms
        self.alias = {}                     # (country, norm) -> key, learned from shared-game votes
        self.alias_norm = defaultdict(set)  # norm -> keys reached through aliases

    def add_key(self, key, name):
        self.keys.setdefault(key, Counter())[name] += 1
        c, n = key.split("|", 1)
        self.by_norm[n].add(key)
        self.by_country[c].add(n)

    def register(self, df):
        for r in df[["country", "date", "ft_h", "ft_a", "kh", "ka"]].itertuples(index=False):
            self.games[r.country].append((r.date.toordinal(), r.ft_h, r.ft_a, r.kh, r.ka))


def link(reg: Registry, df: pd.DataFrame, intl_country=None) -> pd.DataFrame:
    """Map df.home/df.away to registry keys (columns kh, ka)."""
    df = df.copy()
    df["nh"], df["na"] = df.home.map(norm), df.away.map(norm)
    mapping = {}
    agree = []
    for ctry, part in df.groupby("country"):
        if ctry in ("intl", "intl-w"):
            continue
        idx = defaultdict(list)
        for o, gh, ga, kh, ka in reg.games.get(ctry, []):
            idx[(o, gh, ga)].append((kh, ka))
        votes = defaultdict(Counter)
        for r in part[["date", "ft_h", "ft_a", "nh", "na"]].itertuples(index=False):
            o = r.date.toordinal()
            for dd in (0, -1, 1):
                cands = idx.get((o + dd, r.ft_h, r.ft_a), [])
                for kh, ka in cands:
                    w = (1.0 if dd == 0 else 0.5) / len(cands)
                    votes[r.nh][kh] += w
                    votes[r.na][ka] += w
        names = set(part.nh) | set(part.na)
        n_games = Counter(list(part.nh) + list(part.na))
        for nm in names:
            key = reg.alias.get((ctry, nm))
            v = votes.get(nm) if key is None else None
            if v:
                top = v.most_common(2)
                k1, c1 = top[0]
                c2 = top[1][1] if len(top) > 1 else 0.0
                # coincidental same-day same-score games spread their votes; require a clear winner
                if c1 >= 3 and c1 >= 2.5 * c2 and c1 >= 0.1 * n_games[nm]:
                    key = k1
                    reg.alias[(ctry, nm)] = k1
                    reg.alias_norm[nm].add(k1)
            if key is None and f"{ctry}|{nm}" in reg.keys:
                key = f"{ctry}|{nm}"
            if key is None:
                best = difflib.get_close_matches(nm, list(reg.by_country.get(ctry, ())), n=1, cutoff=0.88)
                if best:
                    key = f"{ctry}|{best[0]}"
            if key is None:
                key = f"{ctry}|{nm}"
            mapping[(ctry, nm)] = key
    # international club rows
    cache = {}
    for col, raw in (("hc_home", "home"), ("hc_away", "away")):
        suf = df[raw].astype(str).str.extract(r"\(([A-Za-z]{3})\)\s*$")[0].str.upper().map(CODE3).fillna("")
        if col in df:
            df[col] = df[col].fillna("").astype(str)
            df[col] = df[col].where(df[col] != "", suf)
        else:
            df[col] = suf
    for side, ncol, ccol in (("kh", "nh", "hc_home"), ("ka", "na", "hc_away")):
        out = []
        for r in df[["country", ncol] + ([ccol] if ccol in df else [])].itertuples(index=False):
            ctry, nm = r[0], r[1]
            if ctry not in ("intl", "intl-w"):
                out.append(mapping[(ctry, nm)])
                continue
            home_c = (r[2] if len(r) > 2 else "") or ""
            home_c = home_c if isinstance(home_c, str) else ""

            if ctry == "intl-w":
                home_c = ""
            if (ctry, home_c, nm) in cache:
                out.append(cache[(ctry, home_c, nm)])
                continue
            key = reg.alias.get((home_c, nm)) if home_c else None
            if key is None and home_c:
                k = f"{home_c}|{nm}"
                if k in reg.keys:
                    key = k
                else:
                    best = difflib.get_close_matches(nm, list(reg.by_country.get(home_c, ())), n=1, cutoff=0.86)
                    key = f"{home_c}|{best[0]}" if best else k
            if key is None:
                ks = set(reg.by_norm.get(nm, set())) | reg.alias_norm.get(nm, set())
                if ctry == "intl-w":
                    ks = {k for k in ks if k.endswith("-w") or "-w|" in k}
                if len(ks) == 1:
                    key = next(iter(ks))
                elif len(ks) > 1:
                    key = max(ks, key=lambda k: sum(reg.keys[k].values()))
                else:
                    key = f"{ctry}|{nm}"
            cache[(ctry, home_c, nm)] = key
            out.append(key)
        df[side] = out
    for k, nm in zip(list(df.kh) + list(df.ka), list(df.home) + list(df.away)):
        reg.add_key(k, nm)
    return df


def crosscheck(reg_df, new_df, label):
    """Agreement on shared games: same competition, same date, same team keys; compare scores."""
    reg_df, new_df = reg_df.reset_index(drop=True), new_df.reset_index(drop=True)
    a = reg_df[["comp", "date", "kh", "ka", "ft_h", "ft_a"]].copy()
    b = new_df[["comp", "date", "kh", "ka", "ft_h", "ft_a"]].copy()
    m = a.merge(b, on=["comp", "date", "kh", "ka"], suffixes=("_a", "_b"))
    if not len(m):
        return dict(check=label, shared=0, agree=np.nan)
    ok = (m.ft_h_a == m.ft_h_b) & (m.ft_a_a == m.ft_a_b)
    out = dict(check=label, shared=len(m), agree=float(ok.mean()))
    for c in ("ht", "c"):
        if f"{c}_h" in reg_df and f"{c}_h" in new_df:
            mm = a.join(reg_df[[f"{c}_h", f"{c}_a"]]).merge(
                b.join(new_df[[f"{c}_h", f"{c}_a"]]), on=["comp", "date", "kh", "ka"], suffixes=("_a", "_b"))
            mm = mm.dropna(subset=[f"{c}_h_a", f"{c}_a_a", f"{c}_h_b", f"{c}_a_b"])
            mm = mm[(mm[f"{c}_h_a"].astype(str) != "") & (mm[f"{c}_h_b"].astype(str) != "")]
            if len(mm):
                eq = (pd.to_numeric(mm[f"{c}_h_a"]) == pd.to_numeric(mm[f"{c}_h_b"])) & \
                     (pd.to_numeric(mm[f"{c}_a_a"]) == pd.to_numeric(mm[f"{c}_a_b"]))
                out[f"{c}_shared"], out[f"{c}_agree"] = len(mm), float(eq.mean())
    return out


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    RES.mkdir(parents=True, exist_ok=True)
    reg = Registry()
    parts, checks, receipts = [], [], []
    PRIO = {"fd_main": 0, "bulk": 1, "ofcl": 1, "espn": 2, "fd_extra": 2, "scho": 3, "intl": 3}

    fd = read_fd()
    receipts.append(dict(source="football-data.co.uk (owner robots override, odds dropped)", files=fd.ref.str.split("#").str[0].nunique(), rows=len(fd)))
    for src in ("fd_main", "fd_extra"):
        part = fd[fd.src == src].copy()
        part["kh"] = part.country + "|" + part.home.map(norm)
        part["ka"] = part.country + "|" + part.away.map(norm)
        for k, nm in zip(list(part.kh) + list(part.ka), list(part.home) + list(part.away)):
            reg.add_key(k, nm)
        reg.register(part)
        parts.append(part)
    print("fd", len(fd), flush=True)

    scho = read_scho()
    receipts.append(dict(source="schochastics/football-data games.parquet (ODC-By), full_time=F", files=1, rows=len(scho)))
    nat = scho[scho.country != "intl"]
    nat = link(reg, nat)
    checks.append(crosscheck(pd.concat(parts), nat, "schochastics vs football-data.co.uk"))
    reg.register(nat)
    parts.append(nat)
    # schochastics idents -> keys (from national rows) for its international club rows
    ident = {}
    for i, k in zip(list(nat.id_h) + list(nat.id_a), list(nat.kh) + list(nat.ka)):
        ident.setdefault(i, Counter())[k] += 1
    ident = {i: c.most_common(1)[0][0] for i, c in ident.items()}
    it = scho[scho.country == "intl"].copy()
    it = link(reg, it)
    it["kh"] = [ident.get(i, k) for i, k in zip(it.id_h, it.kh)]
    it["ka"] = [ident.get(i, k) for i, k in zip(it.id_a, it.ka)]
    parts.append(it)
    reg.register(it.assign(country="intl"))
    print("scho", len(scho), flush=True)

    bulk = link(reg, read_bulk())
    checks.append(crosscheck(pd.concat(parts), bulk, "openfootball (bulk_history) vs earlier sources"))
    reg.register(bulk)
    parts.append(bulk)
    receipts.append(dict(source="research/bulk_history/soccer/MATCHES.csv (openfootball)", files=1, rows=len(bulk)))

    ofcl = link(reg, read_ofcl())
    checks.append(crosscheck(pd.concat(parts), ofcl, "openfootball champions-league vs earlier sources"))
    reg.register(ofcl.assign(country="intl"))
    parts.append(ofcl)
    receipts.append(dict(source="openfootball/champions-league txt (gap-fill raw cache)", files=ofcl.ref.nunique(), rows=len(ofcl)))

    gf = link(reg, read_gapfill())
    checks.append(crosscheck(pd.concat(parts), gf, "gap-fill combined.csv vs earlier sources"))
    reg.register(gf.assign(country=gf.country.where(~gf.country.str.startswith("intl"), "intl")))
    parts.append(gf)
    receipts.append(dict(source="gap-fill combined.csv FT_90 fit_allowed=1", files=gf.src.nunique(), rows=len(gf)))

    es = read_espn()
    if len(es):
        es = link(reg, es)
        prev = pd.concat(parts)
        checks.append(crosscheck(prev[prev.src == "fd_main"], es, "ESPN scoreboards vs football-data.co.uk (FT, HT, corners)"))
        checks.append(crosscheck(prev[prev.src != "fd_main"], es, "ESPN scoreboards vs other earlier sources (FT)"))
        for src in ("bulk", "ofcl"):
            checks.append(crosscheck(prev[prev.src == src], es, f"ESPN scoreboards vs {src} (FT, HT)"))
        reg.register(es.assign(country=es.country.where(~es.country.str.startswith("intl"), "intl")))
        parts.append(es)
        receipts.append(dict(source="ESPN site API scoreboards (owner robots override; odds never read)",
                             files=int(es.ref.str.split(":").str[1].nunique()), rows=len(es)))

    intl = read_intl()
    intl["kh"] = "nat|" + intl.home.map(norm)
    intl["ka"] = "nat|" + intl.away.map(norm)
    for k, nm in zip(list(intl.kh) + list(intl.ka), list(intl.home) + list(intl.away)):
        reg.add_key(k, nm)
    parts.append(intl)
    receipts.append(dict(source="martj42/international_results results.csv (CC0)", files=1, rows=len(intl)))

    d = pd.concat(parts, ignore_index=True)
    d["comp"] = d.comp.map(lambda c: "Soccer/" + COMP_ALIAS.get(c[7:], c[7:]))
    d = d[(d.date >= START) & (d.date <= CUTOFF) & (d.kh != d.ka)]
    d["prio"] = d.src.map(lambda s: PRIO.get(s, 4))
    d["has_ht"] = d.ht_h.notna() & d.ht_a.notna()
    d["year"] = [x.year for x in d.date]
    # one source per competition-year: prefer HT-carrying sources holding >= 85% of the most rows
    d["has_c"] = pd.to_numeric(d.c_h, errors="coerce").notna()
    g = d.groupby(["comp", "year", "src"]).agg(n=("date", "size"), ht=("has_ht", "mean"), cor=("has_c", "mean"),
                                               prio=("prio", "first")).reset_index()
    g["mx"] = g.groupby(["comp", "year"]).n.transform("max")
    g["ok"] = g.n >= 0.85 * g.mx
    g["score"] = 2 * (g.cor > 0.5) + (g.ht > 0.5)
    g = g.sort_values(["comp", "year", "ok", "score", "prio", "n"], ascending=[True, True, False, False, True, False])
    best = g.drop_duplicates(["comp", "year"])[["comp", "year", "src"]]
    d = d.merge(best, on=["comp", "year", "src"])
    # same game listed under two competitions (e.g. a top tier in two sources): keep the higher-priority row
    d = d.sort_values(["prio", "has_ht"], ascending=[True, False]).drop_duplicates(["date", "kh", "ka"])
    d = d.drop_duplicates(["comp", "date", "kh", "ka"])
    for c in ("ht_h", "ht_a", "c_h", "c_a", "s_h", "s_a", "st_h", "st_a"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    bad = (d.ht_h > d.ft_h) | (d.ht_a > d.ft_a)
    d.loc[bad, ["ht_h", "ht_a"]] = np.nan
    d = d.sort_values(["date", "comp", "kh"]).reset_index(drop=True)
    d["women"] = d.country.str.endswith("-w") | d.comp.str.contains("Women|Femenil|NWSL")
    d["intl_club"] = d.country.isin(["intl", "intl-w"])
    d["cup"] = d.comp.str.contains("Cup|Pokal|Coppa|Copa del|Taca|Coupe|Pokalen|Friendly|friendly|Series")
    d["date"] = pd.to_datetime(d.date)
    keep = ["comp", "country", "date", "home", "away", "kh", "ka", "ft_h", "ft_a", "ht_h", "ht_a", "c_h", "c_a", "s_h",
            "s_a", "st_h", "st_a", "neutral", "src", "ref", "women", "intl_club", "cup"]
    d = d[keep]
    d.to_parquet(OUT / "games.parquet", index=False)
    teams = pd.DataFrame([(k, c.most_common(1)[0][0], "|".join(n for n, _ in c.most_common(6)), sum(c.values()))
                          for k, c in reg.keys.items()], columns=["key", "name", "names", "n"])
    teams.to_csv(OUT / "teams.csv", index=False)
    yr = d.assign(year=d.date.dt.year).groupby(["comp", "year"]).agg(
        games=("ft_h", "size"), with_ht=("ht_h", lambda x: int(x.notna().sum())),
        with_corners=("c_h", lambda x: int(x.notna().sum())), source=("src", lambda x: "|".join(sorted(set(x))))).reset_index()
    yr.to_csv(RES / "data_rows.csv", index=False)
    pd.DataFrame(receipts).to_csv(RES / "data_sources.csv", index=False)
    pd.DataFrame(checks).to_csv(RES / "crosscheck.csv", index=False)
    man = dict(rows=len(d), comps=int(d.comp.nunique()), teams=int(len(set(d.kh) | set(d.ka))),
               first=str(d.date.min().date()), last=str(d.date.max().date()),
               with_ht=int(d.ht_h.notna().sum()), with_corners=int(d.c_h.notna().sum()),
               sha256=hashlib.sha256(pd.util.hash_pandas_object(d[["date", "kh", "ka", "ft_h", "ft_a"]], index=False).values.tobytes()).hexdigest())
    (RES / "data_manifest.json").write_text(json.dumps(man, indent=1))
    print(man, flush=True)
    print(pd.DataFrame(checks), flush=True)
    return d


if __name__ == "__main__":
    build()
