#!/usr/bin/env python3
"""raw -> matches.csv for the soccer_leagues gap fill (17 Dec 2026).  Run: python3 -I normalize.py

Deterministic. Reads only raw/<source_id>/ in the private folder (written by capture.py) and scope_gaps.csv.
Writes in the private folder: matches.csv, undated.csv, excluded.csv
Writes next to this script:   coverage.csv, conflicts.csv, crosscheck_summary.csv, sources.csv, still_open.csv

Rules applied here:
 * only rows whose (scope, calendar year of date) is a gap listed in scope_gaps.csv, and date in 2011-12-16..2026-12-15
 * betting-odds columns in football-data.co.uk mirror files are never read into the output (only date/teams/goals)
 * no score, date or team is inferred; rows without a full date go to undated.csv; unplayed rows are skipped
 * sources are kept separate (source_id); cross-source disagreements are listed in conflicts.csv, no winner picked
"""
import csv, datetime, glob, hashlib, json, os, re, sys, unicodedata, difflib
from collections import defaultdict, Counter

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rds_min  # noqa: E402

PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_leagues")
RAW = os.path.join(PRIV, "raw")
W0, W1 = "2011-12-16", "2026-12-15"
HDR = ["scope", "sport", "season", "date", "home", "away", "home_score", "away_score", "neutral", "stage",
       "endpoint", "source_id", "source_ref"]

GAPS = {}
for r in csv.DictReader(open(os.path.join(HERE, "scope_gaps.csv"), encoding="utf-8")):
    GAPS[r["scope"]] = set(int(y) for y in r["missing_years"].split())

PRE2011 = defaultdict(Counter)
LASTSEEN = defaultdict(str)  # last dated row per scope in any source, gap year or not
rows = []       # normalised dicts
excluded = []   # (reason, row)
undated = []
parse_notes = []  # free text notes produced while parsing


def S(name):
    return "Soccer/" + name


def add(scope, season, date, home, away, hs, as_, stage, endpoint, sid, ref, neutral=""):
    if scope not in GAPS:
        return
    home = home.strip() if isinstance(home, str) else ""
    away = away.strip() if isinstance(away, str) else ""
    r = dict(scope=scope, sport="Soccer", season=str(season or ""), date=date or "", home=home, away=away,
             home_score=hs, away_score=as_, neutral=neutral, stage=stage or "", endpoint=endpoint,
             source_id=sid, source_ref=ref)
    if not date or not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
        undated.append(r)
        return
    if W0 <= date <= W1 and date > LASTSEEN[scope]:
        LASTSEEN[scope] = date
    if "2011-01-01" <= date < W0:
        PRE2011[scope][sid] += 1  # evidence that a source does cover the 2011 season (used in still_open.csv)
    if not (W0 <= date <= W1) or int(date[:4]) not in GAPS[scope]:
        return
    if not home or not away:
        excluded.append(("MISSING_TEAM", r))
        return
    try:
        hs_i, as_i = int(hs), int(as_)
        if hs_i != float(hs) or as_i != float(as_) or hs_i < 0 or as_i < 0:
            raise ValueError
    except (TypeError, ValueError):
        excluded.append(("BAD_SCORE", r))
        return
    r["home_score"], r["away_score"] = hs_i, as_i
    rows.append(r)


# ---------------------------------------------------------------- schochastics/football-data (parquet)
SCHO = {"sweden": "Allsvenskan", "denmark": "Denmark Superliga", "algeria": "Algeria Ligue 1",
        "argentina": "Argentina Liga Profesional", "belgium": "Belgium First Division A",
        "brazil": "Brasileirao Serie A", "china-pr": "Chinese Super League", "czech-republic": "Czech Chance Liga",
        "egypt": "Egyptian Premier League", "netherlands": "Eredivisie", "guatemala": "Guatemala Liga Nacional",
        "japan": "J1 League", "korea-republic": "K League 1", "kazakhstan": "Kazakhstan Premier League",
        "spain": "La Liga", "mexico": "Liga MX", "france": "Ligue 1", "united-states": "MLS",
        "saudi-arabia": "Saudi Pro League", "italy": "Serie A", "united-arab-emirates": "UAE Pro League",
        "uganda": "Uganda Premier League", "venezuela": "Venezuela Primera Division"}
# not mapped on purpose: bhutan (rows are short Feb-Jul blocks that do not match Bhutan Premier League seasons and
# include U16/U17/U19 sides: which competition they belong to cannot be told from the file), india (file mixes I-League and Indian Super League under one label),
# uzbekistan / lithuania / bosnia-herzegovina (file holds the top tier; the gap scopes are second tiers).


SCHO_AMBIGUOUS_MX = ("Tigres UANL", "Guadalajara")


def load_schochastics():
    import pandas as pd
    p = os.path.join(RAW, "schochastics", "games.parquet")
    d = pd.read_parquet(p, columns=["home", "away", "date", "gh", "ga", "full_time", "competition", "level"])
    d = d[(d["level"] == "national") & d["competition"].isin(list(SCHO))]
    d = d[(d["date"].astype(str) >= "2011-01-01") & (d["date"].astype(str) <= W1)]
    ep = {"F": "FT_90", "E": "AET", "P": "UNKNOWN_ET"}
    for idx, r in zip(d.index, d.itertuples(index=False)):
        date = str(r.date)[:10]
        if r.gh != r.gh or r.ga != r.ga:
            continue  # no score in source
        if r.competition == "mexico" and (r.home in SCHO_AMBIGUOUS_MX or r.away in SCHO_AMBIGUOUS_MX):
            # in this file "Tigres UANL" also stands for Pumas UNAM and "Guadalajara" also for Atlas
            # (the same name plays two matches on one day ~250 times): team identity cannot be recovered
            if W0 <= date <= W1 and int(date[:4]) in GAPS.get(S("Liga MX"), ()):
                excluded.append(("SCHO_TEAM_NAME_AMBIGUOUS", dict(zip(HDR, [S("Liga MX"), "Soccer", "", date, r.home, r.away, r.gh, r.ga, "", "", "", "schochastics", "games.parquet#row%d" % idx]))))
            continue
        add(S(SCHO[r.competition]), "", date, r.home, r.away, r.gh, r.ga, "", ep.get(r.full_time, "UNKNOWN_ET"),
            "schochastics", "games.parquet#row%d" % idx)


# ---------------------------------------------------------------- worldfootballR_data release assets (FBref)
WFR = {("ARG", "Argentine Primera División", "M"): "Argentina Liga Profesional",
       ("ARG", "Liga Profesional de Fútbol Argentina", "M"): "Argentina Liga Profesional",
       ("BEL", "Belgian Pro League", "M"): "Belgium First Division A",
       ("BEL", "Belgian First Division A", "M"): "Belgium First Division A",
       ("BRA", "Campeonato Brasileiro Série A", "M"): "Brasileirao Serie A",
       ("CHN", "Chinese Football Association Super League", "M"): "Chinese Super League",
       ("CHN", "Chinese Super League", "M"): "Chinese Super League",
       ("CZE", "Czech First League", "M"): "Czech Chance Liga",
       ("DEN", "Superliga", "M"): "Denmark Superliga", ("DEN", "Danish Superliga", "M"): "Denmark Superliga",
       ("ENG", "EFL Championship", "M"): "EFL Championship", ("ESP", "La Liga", "M"): "La Liga",
       ("FRA", "Ligue 1", "M"): "Ligue 1", ("GER", "2. Fußball-Bundesliga", "M"): "2. Bundesliga",
       ("IND", "Indian Super League", "M"): "Indian Super League", ("ITA", "Serie A", "M"): "Serie A",
       ("JPN", "J1 League", "M"): "J1 League", ("KOR", "K League 1", "M"): "K League 1",
       ("KSA", "Saudi Professional League", "M"): "Saudi Pro League", ("MEX", "Liga MX", "M"): "Liga MX",
       ("NED", "Eredivisie", "M"): "Eredivisie", ("NED", "Dutch Eredivisie", "M"): "Eredivisie",
       ("SWE", "Allsvenskan", "M"): "Allsvenskan", ("USA", "Major League Soccer", "M"): "MLS",
       ("USA", "National Women's Soccer League", "F"): "NWSL",
       ("VEN", "Venezuelan Primera División", "M"): "Venezuela Primera Division"}


def demojibake(s):
    if s is None:
        return s
    try:
        return s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def load_wfr():
    seen_unmapped = Counter()
    for p in sorted(glob.glob(os.path.join(RAW, "wfr_fbref", "*_match_results.rds"))):
        names, cols = rds_min.read_rds_dataframe(p)
        c = dict(zip(names, cols))
        n = len(c["Date"])
        fn = os.path.basename(p)
        for i in range(n):
            key = (c["Country"][i], demojibake(c["Competition_Name"][i]), c["Gender"][i])
            if key not in WFR:
                seen_unmapped[key] += 1
                continue
            if c["Tier"][i] not in ("1st", "2nd"):
                continue
            hg, ag, date = c["HomeGoals"][i], c["AwayGoals"][i], c["Date"][i]
            if hg is None or ag is None:
                continue  # unplayed / cancelled fixture
            notes = c["Notes"][i] or ""
            rnd = (c["Round"][i] or "").strip()
            url = c["MatchURL"][i] or ""
            m = re.search(r"/matches/([0-9a-f]+)/", url)
            ref = "%s#fbref:%s" % (fn, m.group(1) if m else "row%d" % i)
            if notes:
                ref += " | " + notes
            stage = "REG" if (rnd == "" or "regular season" in rnd.lower()) else rnd.upper()
            scope = S(WFR[key])
            row = (scope, c["Season_End_Year"][i], date if isinstance(date, str) else "", demojibake(c["Home"][i]),
                   demojibake(c["Away"][i]), hg, ag, stage)
            if "penalt" in notes.lower():
                # worldfootballR mis-reads the "(4) 2-1 (2)" shoot-out notation of FBref: score not trustworthy
                if scope in GAPS and row[2] and W0 <= row[2] <= W1 and int(row[2][:4]) in GAPS[scope]:
                    excluded.append(("WFR_SHOOTOUT_SCORE_UNRELIABLE", dict(zip(HDR, [scope, "Soccer", row[1], row[2], row[3], row[4], hg, ag, "", stage, "", "wfr_fbref", ref]))))
                continue
            if "cancel" in notes.lower() or "awarded" in notes.lower() or "postponed" in notes.lower():
                if scope in GAPS and row[2] and W0 <= row[2] <= W1 and int(row[2][:4]) in GAPS[scope]:
                    excluded.append(("WFR_NOTE_" + re.sub(r"[^A-Z]+", "_", notes.upper())[:40], dict(zip(HDR, [scope, "Soccer", row[1], row[2], row[3], row[4], hg, ag, "", stage, "", "wfr_fbref", ref]))))
                continue
            ep = "AET" if "extra time" in notes.lower() else "FT_90"
            add(scope, row[1], row[2], row[3], row[4], hg, ag, stage, ep, "wfr_fbref", ref)


# ---------------------------------------------------------------- openfootball football.json
OFJ = {"be.1": "Belgium First Division A"}
# only be.1 is taken from football.json: every other league of interest is read from the Football.TXT
# repositories (world / europe / south-america) from which football.json is generated, to avoid double counting.


def load_of_json():
    base = os.path.join(RAW, "of_json", "unpacked")
    for p in sorted(glob.glob(os.path.join(base, "*", "*.json"))):
        code = os.path.basename(p)[:-5]
        if code not in OFJ:
            continue
        season = os.path.basename(os.path.dirname(p))
        d = json.load(open(p, encoding="utf-8"))
        for i, m in enumerate(d.get("matches", [])):
            sc = m.get("score")
            if isinstance(sc, list) and len(sc) == 2:
                sc = {"ft": sc}
            if not isinstance(sc, dict) or "ft" not in sc or m.get("status"):
                continue
            ep, hs, as_ = "FT_90", sc["ft"][0], sc["ft"][1]
            ref = "%s/%s.json#%d" % (season, code, i)
            if "et" in sc:
                ep, hs, as_ = "AET", sc["et"][0], sc["et"][1]
                ref += " | ft %s-%s" % tuple(sc["ft"])
            if "p" in sc:
                ep = "AET;PENS_SEPARATE"
                ref += " | pens %s-%s" % tuple(sc["p"])
            rnd = m.get("round") or ""
            stage = "REG" if re.search(r"^(Matchday|Round|Regular)", rnd) else rnd.upper()
            add(S(OFJ[code]), season, m.get("date"), m.get("team1"), m.get("team2"), hs, as_, stage, ep, "of_json", ref)


# ---------------------------------------------------------------- openfootball Football.TXT
OFT = {  # source_id, glob below unpacked/, scope
    ("of_world", "africa/egypt/*_eg1.txt"): "Egyptian Premier League",
    ("of_world", "africa/algeria/*_dz1.txt"): "Algeria Ligue 1",
    ("of_world", "africa/uganda/*_ug1.txt"): "Uganda Premier League",
    ("of_world", "asia/china/*_cn1.txt"): "Chinese Super League",
    ("of_world", "asia/japan/*_jp1.txt"): "J1 League",
    ("of_world", "asia/kazakhstan/*_kz1.txt"): "Kazakhstan Premier League",
    ("of_world", "middle-east/saudi-arabia/*_sa1.txt"): "Saudi Pro League",
    ("of_world", "north-america/major-league-soccer/*_mls.txt"): "MLS",
    ("of_world", "north-america/mexico/*_mx1.txt"): "Liga MX",
    ("of_europe", "sweden/*_se1.txt"): "Allsvenskan",
    ("of_europe", "denmark/*_dk1.txt"): "Denmark Superliga",
    ("of_europe", "czech-republic/*_cz1.txt"): "Czech Chance Liga",
    ("of_europe", "france/*_fr1.txt"): "Ligue 1",
    ("of_europe", "netherlands/*_nl1.txt"): "Eredivisie",
    ("of_southamerica", "argentina/*_ar1.txt"): "Argentina Liga Profesional",
    ("of_southamerica", "brazil/*_br1.txt"): "Brasileirao Serie A",
}
OFT_SKIP = {"africa/egypt/2019-20_eg1.txt": "dates unreliable: second half of the season (played Aug-Oct 2020) carries "
                                             "2019 dates, clubs appear twice on one day, header range ends 11 Mar 2020 for 306 matches"}
MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
RE_DATE = re.compile(r"^\s*\[?(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s+)?(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?[\s/]+(\d{1,2})(?:,?\s+(\d{4}))?\]?\s*$")
RE_MATCH = re.compile(r"^\s+(?:(\d{1,2}[:.]\d{2})\s+)?(\S.*?)\s+v\s+(\S.*?)(?:\s{2,}(\S.*))?$")
RE_MATCH2 = re.compile(r"^\s+(?:(\d{1,2}[:.]\d{2})\s+)?(\S.*?)\s{2,}(\d+-\d+(?:\s\S+)*?)\s{2,}(\S.*)$")
RE_SC = re.compile(r"(\d+)\s*-\s*(\d+)")


def parse_txt(path, sid, scope, rel):
    season = os.path.basename(path).split("_")[0]
    year = None
    m0 = re.match(r"(\d{4})", season)
    cur_date, stage, n_ok, n_noscore, expected, bad = None, "", 0, 0, None, []
    for ln, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.rstrip("\n")
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            mm = re.match(r"#\s*Matches\s+(\d+)", s)
            if mm:
                expected = int(mm.group(1))
            continue
        if s.startswith("="):
            continue
        if s[0] in "▪»":
            stage = s[1:].strip()
            continue
        md = RE_DATE.match(line)
        if md:
            if md.group(3):
                year = int(md.group(3))
            if year is None:
                cur_date = None
                bad.append((ln, "date without year: " + s))
                continue
            try:
                cur_date = datetime.date(year, MON[md.group(1)], int(md.group(2))).isoformat()
            except ValueError:
                cur_date = None
                bad.append((ln, "bad date: " + s))
            continue
        mm = RE_MATCH.match(line)
        m3 = None if mm else RE_MATCH2.match(line)
        if mm or m3:
            if mm:
                t1, t2, rest = mm.group(2).strip(), mm.group(3).strip(), (mm.group(4) or "").strip()
            else:  # newer layout: "Team A  3-1 (1-0)  Team B"
                t1, rest, t2 = m3.group(2).strip(), m3.group(3).strip(), m3.group(4).strip()
            if not rest:
                # "A v B 2-1" with a single space before the score, or an unplayed fixture
                m2 = re.match(r"^(.*?)\s+(\d+-\d+.*)$", t2)
                if m2:
                    t2, rest = m2.group(1).strip(), m2.group(2)
            t2 = re.sub(r"\s+@\s.*$", "", t2)
            scs = RE_SC.findall(rest.split("(")[0]) if rest else []
            if not scs:
                n_noscore += 1
                continue
            low = rest.lower()
            ref = "%s:%d | %s" % (rel, ln, rest)
            if "pen" in low:
                if len(scs) >= 2:
                    hs, as_, ep = scs[1][0], scs[1][1], "AET;PENS_SEPARATE"
                else:
                    # "5-3 pen. (1-1, 0-0)": shoot-out straight after 90 minutes; first bracket value is full time
                    par = RE_SC.findall(rest.split("(", 1)[1]) if "(" in rest else []
                    if not par:
                        excluded.append(("OF_TXT_PENS_ONLY_SCORE", dict(zip(HDR, [S(scope), "Soccer", season, cur_date, t1, t2, "", "", "", stage, "", sid, ref]))))
                        continue
                    hs, as_, ep = par[0][0], par[0][1], "FT_90;PENS_SEPARATE"
            elif "a.e.t" in low or "aet" in low:
                hs, as_, ep = scs[0][0], scs[0][1], "AET"
            else:
                hs, as_, ep = scs[0][0], scs[0][1], "FT_90"
            if re.search(r"awd|awarded|w/o|walkover|abandon|cancel|annull", low):
                ep = "AWARDED_OR_ABANDONED"
            st = "REG" if re.match(r"^(Matchday|Round|Regular|Week|Jornada)\b", stage) or re.match(r"^(Apertura|Clausura|[\w ]+ (Stage|Phase)),? (Matchday|Round)", stage) else stage.upper()
            add(S(scope), season, cur_date, t1, t2, hs, as_, st, ep, sid, ref)
            n_ok += 1
            continue
        bad.append((ln, s))
    return n_ok, n_noscore, expected, bad


def load_of_txt():
    for (sid, pat), scope in sorted(OFT.items()):
        base = os.path.join(RAW, sid, "unpacked")
        for p in sorted(glob.glob(os.path.join(base, pat))):
            rel = os.path.relpath(p, base)
            if rel in OFT_SKIP:
                parse_notes.append("%s %s: file skipped, %s" % (sid, rel, OFT_SKIP[rel]))
                continue
            n_ok, n_ns, exp, bad = parse_txt(p, sid, scope, rel)
            if bad or (exp is not None and exp != n_ok + n_ns):
                parse_notes.append("%s %s: parsed %d with score, %d without score, header says %s matches, %d unparsed lines%s" % (
                    sid, rel, n_ok, n_ns, exp, len(bad), (" e.g. L%d %r" % bad[0]) if bad else ""))


# ---------------------------------------------------------------- jalapic/engsoccerdata
def load_eng():
    base = os.path.join(RAW, "engsoccerdata")

    def rd(f):
        return list(csv.DictReader(open(os.path.join(base, f), encoding="utf-8", errors="replace")))
    spec = [("england.csv", "EFL Championship", lambda r: r["tier"] == "2"),
            ("germany2.csv", "2. Bundesliga", lambda r: r["tier"] == "2"),
            ("spain.csv", "La Liga", lambda r: r["tier"] == "1" and r["round"] == "league"),
            ("italy.csv", "Serie A", lambda r: r["tier"] == "1"),
            ("france.csv", "Ligue 1", lambda r: r["tier"] == "1"),
            ("holland.csv", "Eredivisie", lambda r: r["tier"] == "1"),
            ("belgium.csv", "Belgium First Division A", lambda r: r["tier"] == "1")]
    for f, scope, ok in spec:
        for i, r in enumerate(rd(f), 2):
            if ok(r):
                add(S(scope), r["Season"], r["Date"], r["home"], r["visitor"], r["hgoal"], r["vgoal"], "", "FT_90",
                    "engsoccerdata", "%s:%d" % (f, i))
    for i, r in enumerate(rd("mls.csv"), 2):
        stage = "REG" if r["round"] == "regular" else r["round"].upper()
        ep, hs, as_, ref = "FT_90", r["hgoal"], r["vgoal"], "mls.csv:%d" % i
        if r.get("hgoalaet") not in ("", "NA", None) and r.get("vgoalaet") not in ("", "NA", None):
            ep, hs, as_ = "AET", r["hgoalaet"], r["vgoalaet"]
            ref += " | ft %s" % r["FT"]
            if r.get("hpen") not in ("", "NA", None):
                ep = "AET;PENS_SEPARATE"
                ref += " | pens %s-%s" % (r["hpen"], r["vpen"])
        add(S("MLS"), r["Season"], r["Date"], r["home"], r["visitor"], hs, as_, stage, ep, "engsoccerdata", ref)


# ---------------------------------------------------------------- football-data.co.uk mirror (odds dropped)
FD_SEASON = {"championship": "EFL Championship", "bundesliga-2": "2. Bundesliga", "la-liga": "La Liga",
             "serie-a": "Serie A", "ligue-1": "Ligue 1", "eredivisie": "Eredivisie",
             "jupiler-league": "Belgium First Division A"}
FD_ALL = {"sweden": ("Allsvenskan", "Allsvenskan"), "denmark": ("Superliga", "Denmark Superliga"),
          "usa": ("MLS", "MLS"), "brazil": ("Serie A", "Brasileirao Serie A"), "japan": ("J1 League", "J1 League")}


def fd_date(s):
    s = (s or "").strip()
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})$", s)
    if not m:
        return ""
    y = int(m.group(3))
    if y < 100:
        y += 2000 if y < 80 else 1900
    try:
        return datetime.date(y, int(m.group(2)), int(m.group(1))).isoformat()
    except ValueError:
        return ""


def load_fd():
    base = os.path.join(RAW, "fdcouk_mirror", "unpacked", "data")
    keep = ("Div", "Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "Country", "League", "Season", "Home", "Away", "HG", "AG")
    for folder, scope in sorted(FD_SEASON.items()):
        for p in sorted(glob.glob(os.path.join(base, folder, "season-*.csv"))):
            rel = os.path.relpath(p, base)
            season = os.path.basename(p)[7:11]
            with open(p, encoding="utf-8-sig", errors="replace", newline="") as fh:
                for i, r in enumerate(csv.DictReader(fh), 2):
                    r = {k: r.get(k) for k in keep}  # odds and every other column dropped here
                    if not (r["HomeTeam"] or "").strip() or (r["FTHG"] or "") == "":
                        continue
                    add(S(scope), season, fd_date(r["Date"]), r["HomeTeam"], r["AwayTeam"], r["FTHG"], r["FTAG"], "",
                        "FT_90", "fdcouk_mirror", "%s:%d" % (rel, i))
    for folder, (league, scope) in sorted(FD_ALL.items()):
        p = os.path.join(base, folder, "all-seasons.csv")
        rel = os.path.relpath(p, base)
        with open(p, encoding="utf-8-sig", errors="replace", newline="") as fh:
            for i, r in enumerate(csv.DictReader(fh), 2):
                r = {k: r.get(k) for k in keep}
                if (r["League"] or "").strip() != league:
                    excluded.append(("FD_OTHER_LEAGUE_LABEL_" + (r["League"] or ""), dict(zip(HDR, [S(scope), "Soccer", r["Season"], fd_date(r["Date"]), r["Home"], r["Away"], r["HG"], r["AG"], "", "", "", "fdcouk_mirror", "%s:%d" % (rel, i)]))))
                    continue
                if not (r["Home"] or "").strip() or (r["HG"] or "") == "":
                    continue
                add(S(scope), r["Season"], fd_date(r["Date"]), r["Home"], r["Away"], r["HG"], r["AG"], "",
                    "FT_90", "fdcouk_mirror", "%s:%d" % (rel, i))


# ---------------------------------------------------------------- open-matchday (2026/27 files)
OMD = {"ARG_1_liga-profesional": ("Argentina Liga Profesional", "UNKNOWN_ET"),
       "BEL_1_pro-league": ("Belgium First Division A", "FT_90"),
       "CHN_1_super-league": ("Chinese Super League", "FT_90"),
       "CZE_1_chance-liga": ("Czech Chance Liga", "FT_90"),
       "DEN_1_superliga": ("Denmark Superliga", "FT_90"),
       "EGY_1_premier-league": ("Egyptian Premier League", "FT_90"),
       "FRA_3_ligue-3": ("France Ligue 3", "FT_90"),
       "IND_1_super-league": ("Indian Super League", "UNKNOWN_ET"),
       "KAZ_1_premier-league": ("Kazakhstan Premier League", "FT_90"),
       "KOR_1_k-league-1": ("K League 1", "FT_90"),
       "MEX_1_liga-mx": ("Liga MX", "UNKNOWN_ET"),
       "SAU_1_pro-league": ("Saudi Pro League", "FT_90"),
       "SWE_1_allsvenskan": ("Allsvenskan", "FT_90"),
       "UAE_1_uae-league": ("UAE Pro League", "FT_90")}


def load_omd():
    base = os.path.join(RAW, "open_matchday", "unpacked", "data")
    for folder, (scope, ep) in sorted(OMD.items()):
        for p in sorted(glob.glob(os.path.join(base, folder, "results_*.csv"))):
            rel = os.path.relpath(p, base)
            season = os.path.basename(p)[8:12]
            with open(p, encoding="utf-8-sig", newline="") as fh:
                for i, r in enumerate(csv.DictReader(fh), 2):
                    if r["ft_home"] == "" or r["ft_away"] == "":
                        continue
                    add(S(scope), season, r["date"], r["home"], r["away"], r["ft_home"], r["ft_away"], "", ep,
                        "open_matchday", "%s:%d | via %s" % (rel, i, r.get("source", "")))


# ---------------------------------------------------------------- swedish-football-dataset (Transfermarkt pages)
def load_swe():
    p = os.path.join(RAW, "swe_tm", "unpacked", "data", "raw", "SE1_2011_2025.csv")
    with open(p, encoding="utf-8-sig", newline="") as fh:
        for i, r in enumerate(csv.DictReader(fh), 2):
            if r["league"] != "SE1" or r["home_goals"] == "":
                continue
            add(S("Allsvenskan"), r["season"], fd_date(r["date"]), r["home_team"], r["away_team"], r["home_goals"],
                r["away_goals"], "REG", "FT_90", "swe_tm", "data/raw/SE1_2011_2025.csv:%d | matchday %s" % (i, r["matchday"]))


# ---------------------------------------------------------------- nwslfan results.json (ESPN scoreboard, 2026 NWSL)
def load_nwslfan():
    p = os.path.join(RAW, "nwslfan_espn", "results.json")
    d = json.load(open(p, encoding="utf-8"))
    for i, g in enumerate(d["games"]):
        m = re.match(r"^(\d+)-(\d+)$", g.get("score") or "")
        if not m:
            continue
        # the file has no stage and does not say whether a play-off score includes extra time
        add(S("NWSL"), "2026", g["date"], g["home"], g["away"], m.group(1), m.group(2), "", "UNKNOWN_ET",
            "nwslfan_espn", "results.json#games[%d]" % i)


# ---------------------------------------------------------------- cross-check helpers
STOP = set("fc cf sc ac afc fk if ik bk sk club cd ca de del la el al the sv vfl vfb tsv ec se cr sport clube "
           "futbol football united city".split())


def nname(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    t = [w for w in s.split() if w not in STOP]
    return " ".join(t) or s.strip()


def dshift(d, k):
    return (datetime.date.fromisoformat(d) + datetime.timedelta(days=k)).isoformat()


def team_map(A, B):
    """Map team names of source A to source B inside one scope using shared (date+-1, goals for/against, venue)
    signatures, with name similarity as a tie-break. Returns dict a->b."""
    sa, sb = defaultdict(set), defaultdict(set)
    for r in A:
        sa[r["home"]].add((r["date"], r["home_score"], r["away_score"], "H"))
        sa[r["away"]].add((r["date"], r["away_score"], r["home_score"], "A"))
    for r in B:
        for k in (-1, 0, 1):
            d = dshift(r["date"], k)
            sb[r["home"]].add((d, r["home_score"], r["away_score"], "H"))
            sb[r["away"]].add((d, r["away_score"], r["home_score"], "A"))
    nb = Counter()
    for r in B:
        nb[r["home"]] += 1
        nb[r["away"]] += 1
    cand = []
    for a, xa in sa.items():
        for b, xb in sb.items():
            c = len(xa & xb)
            sim = difflib.SequenceMatcher(None, nname(a), nname(b)).ratio()
            if c >= 2 or sim >= 0.8:
                ratio = c / float(min(len(xa), nb[b]) or 1)
                cand.append((ratio + 0.5 * sim, c, sim, a, b))
    # not one-to-one on purpose: a source may use two spellings for one club (renamed clubs)
    cand.sort(key=lambda x: (-x[0], x[3], x[4]))
    m = {}
    for score, c, sim, a, b in cand:
        if a in m:
            continue
        if (c >= 3 and c / float(min(len(sa[a]), nb[b]) or 1) >= 0.5) or (sim >= 0.8 and c >= 1) or sim >= 0.93:
            m[a] = b
    return m


ROWBYID = {}


def resolution(typ, a, b, votes):
    g = votes.get(id(a)) or [a, b]
    by = defaultdict(set)
    for x in g:
        by[("%d-%d" % (x["home_score"], x["away_score"]), x["endpoint"])].add(x["source_id"])
    tally = "; ".join("%s %s x%d (%s)" % (k[0], k[1], len(v), ",".join(sorted(v))) for k, v in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])))
    if typ == "SCORE_ENDPOINT_DIFFERS":
        return "DIFFERENT_ENDPOINTS_NOT_NECESSARILY_AN_ERROR; ALL_ROWS_KEPT; seen: " + tally
    if typ == "SCORE":
        n = sorted((len(v) for v in by.values()), reverse=True)
        if len(n) >= 2 and n[0] >= 2 and n[1] == 1 and len(n) == 2:
            return "THIRD_SOURCE_AGREES_WITH_ONE_SIDE (no row changed or removed); seen: " + tally
        return "UNRESOLVED_BOTH_KEPT; seen: " + tally
    return "UNRESOLVED_BOTH_KEPT; seen: " + tally


def crosscheck(by_scope_src):
    conflicts, summary, maps = [], [], []
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def link(r1, r2):
        ROWBYID[id(r1)], ROWBYID[id(r2)] = r1, r2
        parent[find(id(r1))] = find(id(r2))
    for scope in sorted(by_scope_src):
        srcs = sorted(by_scope_src[scope])
        for i in range(len(srcs)):
            for j in range(i + 1, len(srcs)):
                a, b = srcs[i], srcs[j]
                RA, RB = by_scope_src[scope][a], by_scope_src[scope][b]
                ya, yb = set(r["date"][:4] for r in RA), set(r["date"][:4] for r in RB)
                common = ya & yb
                if not common:
                    continue
                A = [r for r in RA if r["date"][:4] in common]
                B = [r for r in RB if r["date"][:4] in common]
                tmy = {}
                tmall = team_map(A, B)  # fallback for years with only a handful of matches (e.g. Dec 2011)
                for yy in sorted(common):  # one map per calendar year: names are stable inside a year
                    Ay = [r for r in A if r["date"][:4] == yy]
                    tmy[yy] = team_map(Ay, [r for r in B if r["date"][:4] == yy])
                    for ta, tb in tmall.items():
                        tmy[yy].setdefault(ta, tb)
                    for ta in sorted(set([r["home"] for r in Ay] + [r["away"] for r in Ay])):
                        maps.append([scope, yy, a, ta, b, tmy[yy].get(ta, "")])
                idx = defaultdict(list)
                pair_year = defaultdict(list)
                for r in B:
                    idx[(r["date"], r["home"], r["away"])].append(r)
                    pair_year[(r["date"][:4], r["home"], r["away"])].append(r)
                pa = Counter((r["date"][:4], r["home"], r["away"]) for r in A)
                stat = defaultdict(Counter)
                usedB = set()
                for r in A:
                    y = r["date"][:4]
                    stat[y]["rows_a"] += 1
                    h, w = tmy[y].get(r["home"]), tmy[y].get(r["away"])
                    if not h or not w:
                        stat[y]["unmapped_team_a"] += 1
                        continue
                    hit = None
                    for k in (0, -1, 1):
                        x = idx.get((dshift(r["date"], k), h, w))
                        if x:
                            hit = x[0]
                            break
                    if hit:
                        usedB.add(id(hit))
                        link(r, hit)
                        if (hit["home_score"], hit["away_score"]) == (r["home_score"], r["away_score"]):
                            stat[y]["equal"] += 1
                            if hit["date"] != r["date"]:
                                stat[y]["equal_date_off_by_1"] += 1
                        else:
                            typ = "SCORE" if hit["endpoint"] == r["endpoint"] else "SCORE_ENDPOINT_DIFFERS"
                            stat[y]["score_conflict"] += 1
                            conflicts.append((scope, typ, r, hit))
                        continue
                    sw = None
                    for k in (0, -1, 1):
                        x = idx.get((dshift(r["date"], k), w, h))
                        if x:
                            sw = x[0]
                            break
                    if sw:
                        usedB.add(id(sw))
                        stat[y]["home_away_swapped"] += 1
                        conflicts.append((scope, "HOME_AWAY_SWAPPED", r, sw))
                        continue
                    py = [x for x in pair_year.get((y, h, w), [])
                          if abs((datetime.date.fromisoformat(x["date"]) - datetime.date.fromisoformat(r["date"])).days) <= 7
                          and (x["home_score"], x["away_score"]) == (r["home_score"], r["away_score"]) and id(x) not in usedB]
                    if len(py) == 1:
                        usedB.add(id(py[0]))
                        link(r, py[0])
                        stat[y]["date_conflict"] += 1
                        conflicts.append((scope, "DATE_2_TO_7_DAYS_APART", r, py[0]))
                        continue
                    stat[y]["only_in_a"] += 1
                for r in B:
                    y = r["date"][:4]
                    stat[y]["rows_b"] += 1
                    if id(r) not in usedB:
                        stat[y]["only_in_b"] += 1
                for y in sorted(stat):
                    s = stat[y]
                    summary.append([scope, y, a, b, s["rows_a"], s["rows_b"], s["equal"], s["equal_date_off_by_1"],
                                    s["score_conflict"], s["home_away_swapped"], s["date_conflict"],
                                    s["unmapped_team_a"], s["only_in_a"], s["only_in_b"]])
    clusters = defaultdict(list)
    for i in list(parent):
        clusters[find(i)].append(ROWBYID[i])
    votes = {}
    for root, g in clusters.items():
        for x in g:
            votes[id(x)] = g
    return conflicts, summary, maps, votes


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


SRC_META = {  # source_id: provider, repo, licence label, source_type, notes
    "schochastics": ("David Schoch (schochastics)", "https://github.com/schochastics/football-data", "ODC-BY-1.0 (README)", "original",
                     "Author's own compiled results file (top tiers, 1888-Sep 2025). Not a league body. No stage column; dates look like UTC for the Americas (+1 day vs local)."),
    "wfr_fbref": ("JaseZiv/worldfootballR_data (FBref scrape)", "https://github.com/JaseZiv/worldfootballR_data/releases/tag/match_results", "NONE_STATED", "workaround",
                  "Release assets, not versioned (sha256 is the pin). Scraped from FBref. Shoot-out and awarded/cancelled rows not used."),
    "of_json": ("openfootball", "https://github.com/openfootball/football.json", "CC0-1.0", "original", "Community-maintained public-domain data; only be.1 read from here."),
    "of_world": ("openfootball", "https://github.com/openfootball/world", "CC0-1.0", "original", "Community-maintained Football.TXT files (some typed from RSSSF)."),
    "of_europe": ("openfootball", "https://github.com/openfootball/europe", "CC0-1.0", "original", "Community-maintained Football.TXT files."),
    "of_southamerica": ("openfootball", "https://github.com/openfootball/south-america", "CC0-1.0", "original", "Community-maintained Football.TXT files."),
    "engsoccerdata": ("James Curley (jalapic/engsoccerdata)", "https://github.com/jalapic/engsoccerdata", "GPL (>= 2) (DESCRIPTION)", "original", "Author's own compiled R data package, csv in data-raw/."),
    "fdcouk_mirror": ("huhao930422-debug/football-odds-mirror (mirror of football-data.co.uk)", "https://github.com/huhao930422-debug/football-odds-mirror", "NONE_STATED (README: copyright football-data.co.uk, follow its terms; football-data.co.uk asks for personal non-commercial use with credit)", "workaround",
                      "Files carry betting odds columns: only date/teams/full-time goals are read, odds never written. Extra-league files use UK clock (dates +1 day for evening games in the Americas)."),
    "open_matchday": ("oladeeayo/open-matchday (ESPN / Soccerway / fixturedownload compilation)", "https://github.com/oladeeayo/open-matchday", "NON_COMMERCIAL_WITH_ATTRIBUTION (README/DISCLAIMER, no OSI licence)", "workaround",
                      "2026/27 season files only; dates are UTC. Reuse is limited to non-commercial use with attribution."),
    "swe_tm": ("Mongosaurusrex/swedish-football-dataset (Transfermarkt matchday pages)", "https://github.com/Mongosaurusrex/swedish-football-dataset", "CC-BY-4.0", "workaround", "Allsvenskan 2011-2025 collected from Transfermarkt."),
    "nwslfan_espn": ("nwslfan/nwslfan.github.io (ESPN scoreboard API)", "https://github.com/nwslfan/nwslfan.github.io", "NONE_STATED", "workaround", "2026 NWSL results of a fan pick'em site; dates are UTC; no stage or extra-time flag."),
}
USED_GLOBS = {"of_json": ["*/be.1.json"], "of_world": [k[1] for k in OFT if k[0] == "of_world"],
              "of_europe": [k[1] for k in OFT if k[0] == "of_europe"], "of_southamerica": [k[1] for k in OFT if k[0] == "of_southamerica"],
              "fdcouk_mirror": ["data/%s/season-*.csv" % f for f in FD_SEASON] + ["data/%s/all-seasons.csv" % f for f in FD_ALL],
              "open_matchday": ["data/%s/results_*.csv" % f for f in OMD], "swe_tm": ["data/raw/SE1_2011_2025.csv"]}


def write_sources():
    rec = {}
    for r in csv.DictReader(open(os.path.join(RAW, "receipts.csv"), encoding="utf-8")):
        if r["status"] == "OK":
            rec[(r["source_id"], r["file"])] = r  # last successful capture wins
    used = Counter(r["source_id"] for r in rows)
    with open(os.path.join(HERE, "sources.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["source_id", "provider", "repo_or_url", "commit_or_tag", "file", "bytes", "sha256", "retrieved_utc",
                    "licence", "source_type", "notes"])
        for (sid, f), r in sorted(rec.items()):
            prov, repo, lic, typ, notes = SRC_META[sid]
            notes = "%s Rows in matches.csv: %d." % (notes, used.get(sid, 0))
            if r["sha256"].startswith("commit:"):
                commit = r["sha256"][7:]
                files = sorted(set(p for g in USED_GLOBS[sid] for p in glob.glob(os.path.join(RAW, sid, "unpacked", g))))
                h = hashlib.sha256()
                tot = 0
                for p in files:
                    tot += os.path.getsize(p)
                    h.update((os.path.relpath(p, os.path.join(RAW, sid, "unpacked")) + ":" + sha256(p) + "\n").encode())
                w.writerow([sid, prov, repo, commit, "%d files read: %s" % (len(files), " ; ".join(USED_GLOBS[sid])), tot,
                            "listhash:" + h.hexdigest(), r["retrieved_utc"], lic, typ,
                            notes + " sha256 column = sha256 over the sorted list of 'path:sha256' lines of the files read."])
            else:
                m = re.search(r"/([0-9a-f]{40})/", r["url"])
                commit = m.group(1) if m else ("release tag match_results (unversioned asset)" if "releases/download" in r["url"] else "")
                w.writerow([sid, prov, r["url"], commit, f, r["bytes"], r["sha256"], r["retrieved_utc"], lic, typ, notes])


NOT_HELD = {"Soccer/NWSL": ({2011, 2012}, "COMPETITION_NOT_HELD: first NWSL season was 2013"),
            "Soccer/Indian Super League": ({2011, 2012, 2013}, "COMPETITION_NOT_HELD: first Indian Super League season started Oct 2014"),
            "Soccer/MLS NEXT Pro": (set(range(2011, 2022)), "COMPETITION_NOT_HELD: first MLS NEXT Pro season was 2022"),
            "Soccer/Liga MX Femenil": (set(range(2011, 2017)), "COMPETITION_NOT_HELD: first Liga MX Femenil tournament started Jul 2017")}
SPECIAL = {("Soccer/NWSL", 2020): "REGULAR_SEASON_NOT_HELD_IN_SOURCE: 2020 league season was cancelled (Challenge Cup and Fall Series were held instead); the one source has no 2020 rows under this league",
           ("Soccer/NWSL", 2018): ""}
SCOPE_REASON = {
    "Soccer/Bhutan Premier League": "SOURCE_COMPETITION_IDENTITY_UNCERTAIN: schochastics has 'bhutan' rows (2016-2025) but they are short Feb-Jul blocks with U16/U17/U19 sides that do not match Bhutan Premier League seasons; not used. No other GitHub-hosted source found",
    "Soccer/France Ligue 3": "NO_GITHUB_HOSTED_SOURCE_FOUND for the third tier before the 2026/27 files of open-matchday (competition was called Championnat National)",
}


def write_still_open(cov):
    filled = set((k[0], int(k[1])) for k in cov)
    last = LASTSEEN
    out = defaultdict(list)
    for scope in sorted(GAPS):
        for y in sorted(GAPS[scope]):
            if (scope, y) in filled:
                continue
            if scope in NOT_HELD and y in NOT_HELD[scope][0]:
                reason = NOT_HELD[scope][1]
            elif (scope, y) in SPECIAL:
                reason = SPECIAL[(scope, y)]
            elif scope in SCOPE_REASON:
                reason = SCOPE_REASON[scope]
            elif y == 2011 and PRE2011.get(scope):
                reason = ("NO_MATCH_16_31_DEC_2011: only 16-31 Dec 2011 is inside the window and no source lists a match then; "
                          "sources that do hold 2011 matches before 16 Dec for this league: " +
                          ", ".join("%s (%d rows)" % kv for kv in sorted(PRE2011[scope].items())))
            elif y == 2011 and any((scope, yy) in filled for yy in GAPS[scope]):
                reason = "NO_SOURCE_ROWS_FOR_2011: the sources used for later years hold no 2011 rows for this league (cannot tell whether matches were played 16-31 Dec 2011)"
            elif any((scope, yy) in filled for yy in GAPS[scope]):
                reason = "SOURCE_ENDS_%s: last dated row in any source used is %s; no GitHub-hosted source found for later matches" % (last[scope][:4], last[scope])
            else:
                reason = "NO_GITHUB_HOSTED_SOURCE_FOUND: GitHub repository search (names, descriptions) and the hinted datasets hold no dated results for this competition"
            out[(scope, reason)].append(y)
    with open(os.path.join(HERE, "still_open.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["scope", "years", "reason"])
        for (scope, reason), ys in sorted(out.items()):
            w.writerow([scope, " ".join(str(y) for y in ys), reason])
    print("scope-years still open", sum(len(v) for v in out.values()))


def write_assessment(cov):
    best = defaultdict(lambda: (0, "", "", ""))
    for (scope, y, sid), g in cov.items():
        if len(g) > best[(scope, y)][0]:
            best[(scope, y)] = (len(g), sid, min(x["date"] for x in g), max(x["date"] for x in g))
    nsrc = Counter((k[0], k[1]) for k in cov)
    per_scope = defaultdict(list)
    for (scope, y), b in best.items():
        if "2012" <= y <= "2024" and y != "2020":
            per_scope[scope].append(b[0])
    with open(os.path.join(HERE, "coverage_assessment.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["scope", "year", "sources", "best_source", "best_rows", "first_date", "last_date",
                    "scope_median_rows_2012_2024", "assessment"])
        for (scope, y) in sorted(best):
            n, sid, d0, d1 = best[(scope, y)]
            v = sorted(per_scope.get(scope, []))
            med = v[len(v) // 2] if v else ""
            if y == "2011":
                a = "SLICE_16_31_DEC_ONLY"
            elif med == "":
                a = "NO_BASELINE (row count cannot be compared with other years)"
            elif n >= 0.9 * med:
                a = "LOOKS_COMPLETE"
            elif y == "2020" and n >= 0.4 * med:
                a = "REDUCED_2020 (shortened/abandoned seasons; not checked match by match)"
            else:
                a = "BELOW_USUAL (%d%% of the scope's median calendar-year row count: partial coverage or a genuinely smaller season)" % round(100.0 * n / med)
            w.writerow([scope, y, nsrc[(scope, y)], sid, n, d0, d1, med, a])


def main():
    global rows
    load_schochastics(); load_wfr(); load_of_json(); load_of_txt(); load_eng(); load_fd(); load_omd(); load_swe(); load_nwslfan()
    # ---- intra-source duplicates
    grp = defaultdict(list)
    for r in rows:
        grp[(r["scope"], r["date"], r["home"], r["away"], r["source_id"])].append(r)
    out, intra = [], []
    for k in sorted(grp):
        g = grp[k]
        if len(g) == 1:
            out.append(g[0])
        elif len(set((x["home_score"], x["away_score"]) for x in g)) == 1:
            out.append(g[0])
            for x in g[1:]:
                excluded.append(("INTRA_SOURCE_EXACT_DUPLICATE", x))
        else:
            for x in g:
                excluded.append(("INTRA_SOURCE_DUPLICATE_SCORES_DIFFER", x))
            intra.append(g)
    rows = sorted(out, key=lambda r: (r["scope"], r["date"], r["source_id"], r["home"], r["away"]))
    # ---- checks
    keys = Counter((r["scope"], r["date"], r["home"], r["away"], r["source_id"]) for r in rows)
    assert max(keys.values() or [1]) == 1, "duplicate key"
    for r in rows:
        assert W0 <= r["date"] <= W1 and r["home_score"] >= 0 and r["away_score"] >= 0
        datetime.date.fromisoformat(r["date"])
    # ---- a club listed in two matches on one day inside one source: at least one date/team is wrong in the source
    seen = defaultdict(list)
    for r in rows:
        seen[(r["scope"], r["source_id"], r["date"], r["home"])].append(r)
        seen[(r["scope"], r["source_id"], r["date"], r["away"])].append(r)
    twice = []
    done = set()
    for k in sorted(seen):
        g = seen[k]
        if len(g) > 1:
            key = tuple(sorted(x["source_ref"] for x in g))
            if key not in done:
                done.add(key)
                twice.append(g)
    # ---- write private files
    for name, data in (("matches.csv", rows), ("undated.csv", undated)):
        with open(os.path.join(PRIV, name), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=HDR, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    with open(os.path.join(PRIV, "excluded.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["reason"] + HDR)
        for reason, r in sorted(excluded, key=lambda x: (x[0], x[1]["scope"], x[1]["date"] or "", x[1]["source_id"], x[1]["home"], x[1]["source_ref"])):
            w.writerow([reason] + [r[h] for h in HDR])
    # ---- coverage
    cov = defaultdict(list)
    for r in rows:
        cov[(r["scope"], r["date"][:4], r["source_id"])].append(r)
    with open(os.path.join(HERE, "coverage.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["scope", "year", "source_id", "rows", "first_date", "last_date", "endpoint_mix"])
        for k in sorted(cov):
            g = cov[k]
            mix = Counter(x["endpoint"] for x in g)
            w.writerow(list(k) + [len(g), min(x["date"] for x in g), max(x["date"] for x in g),
                                  ";".join("%s=%d" % (e, n) for e, n in sorted(mix.items()))])
    # ---- cross-check
    bss = defaultdict(lambda: defaultdict(list))
    for r in rows:
        bss[r["scope"]][r["source_id"]].append(r)
    conflicts, summary, maps, votes = crosscheck(bss)
    with open(os.path.join(HERE, "conflicts.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["scope", "conflict_type", "source_a", "date_a", "home_a", "away_a", "score_a", "endpoint_a",
                    "source_b", "date_b", "home_b", "away_b", "score_b", "endpoint_b", "resolution"])
        for g in intra:
            for x in g[1:]:
                w.writerow([g[0]["scope"], "INTRA_SOURCE_DUPLICATE_SCORES_DIFFER", g[0]["source_id"], g[0]["date"], g[0]["home"], g[0]["away"],
                            "%d-%d" % (g[0]["home_score"], g[0]["away_score"]), g[0]["endpoint"], x["source_id"], x["date"], x["home"], x["away"],
                            "%d-%d" % (x["home_score"], x["away_score"]), x["endpoint"], "BOTH_ROWS_REMOVED_FROM_MATCHES"])
        for g in twice:
            a, b = g[0], g[1]
            w.writerow([a["scope"], "INTRA_SOURCE_CLUB_TWICE_SAME_DAY", a["source_id"], a["date"], a["home"], a["away"], "%d-%d" % (a["home_score"], a["away_score"]), a["endpoint"],
                        b["source_id"], b["date"], b["home"], b["away"], "%d-%d" % (b["home_score"], b["away_score"]), b["endpoint"],
                        "UNRESOLVED_BOTH_KEPT; one of the two dates is probably wrong in the source"])
        for scope, typ, a, b in conflicts:
            w.writerow([scope, typ, a["source_id"], a["date"], a["home"], a["away"], "%d-%d" % (a["home_score"], a["away_score"]), a["endpoint"],
                        b["source_id"], b["date"], b["home"], b["away"], "%d-%d" % (b["home_score"], b["away_score"]), b["endpoint"],
                        resolution(typ, a, b, votes)])
    with open(os.path.join(HERE, "crosscheck_summary.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["scope", "year", "source_a", "source_b", "rows_a", "rows_b", "equal", "of_which_date_off_by_1",
                    "score_conflict", "home_away_swapped", "date_conflict", "a_rows_with_unmapped_team", "only_in_a", "only_in_b"])
        w.writerows(summary)
    with open(os.path.join(PRIV, "team_name_maps.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["scope", "year", "source_a", "team_a", "source_b", "team_b"])
        w.writerows(maps)
    with open(os.path.join(PRIV, "parse_notes.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(parse_notes) + "\n")
    write_sources()
    write_still_open(cov)
    write_assessment(cov)
    # ---- console summary
    filled = set((r["scope"], int(r["date"][:4])) for r in rows)
    total = sum(len(v) for v in GAPS.values())
    print("rows", len(rows), "undated", len(undated), "excluded", len(excluded))
    print("scope-years filled", len(filled), "of", total)
    print("conflicts", len(conflicts), "intra", len(intra), "twice_same_day", len(twice), Counter(c[1] for c in conflicts))
    print("excluded reasons", Counter(e[0] for e in excluded).most_common(12))
    print("per source", Counter(r["source_id"] for r in rows))
    print("parse notes", len(parse_notes))


if __name__ == "__main__":
    main()
