#!/usr/bin/env python3
"""normalize.py - soccer_cups_intl gap fill (17 Dec 2026).

raw/<source_id>/...  ->  matches.csv (private folder) + coverage.csv,
conflicts.csv, still_open.csv (repository folder).  Deterministic; run with
`python3 -I normalize.py`.  Needs pandas, pyarrow and pyreadr (for the .rds
release assets).

Rules applied (see GAPFILL_SPEC.md):
  * only rows inside 2011-12-16..2026-12-15 and only for gap scope-years;
  * every source keeps its own source_id, nothing is merged;
  * home_score/away_score = final score EXCLUDING any shoot-out; `endpoint`
    says whether that is 90 minutes or after extra time (or unknown);
  * no odds/price columns exist in any raw file used here; fbref xG,
    attendance, referee and venue columns are dropped.
"""
import csv, difflib, os, re, sys, unicodedata
from collections import defaultdict

import pandas as pd
import pyreadr

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_cups_intl")
RAW = os.path.join(PRIV, "raw")
WIN_A, WIN_B = "2011-12-16", "2026-12-15"
ALL = list(range(2011, 2027))

# gap scope-years for this agent, copied from GAPS.csv (17 Dec 2026)
GAPS = {
    "Soccer/AFC Champions League Elite": ALL,
    "Soccer/AFC Champions League Two": ALL,
    "Soccer/ASEAN Cup": [2011, 2013, 2015, 2017, 2019, 2020],
    "Soccer/Armenian Cup": ALL,
    "Soccer/Australia Cup": ALL,
    "Soccer/Bolivia Copa de la Division Profesional": ALL,
    "Soccer/Cambodia KCC Pre-Season Cup": ALL,
    "Soccer/China FA Cup": ALL,
    "Soccer/Copa Libertadores": list(range(2011, 2020)),
    "Soccer/Coppa Italia": ALL,
    "Soccer/Coupang Play Series": ALL,
    "Soccer/Czech MOL Cup": ALL,
    "Soccer/Denmark DBU Pokalen": ALL,
    "Soccer/EFL Cup": ALL,
    "Soccer/FIFA Intercontinental Cup": ALL,
    "Soccer/Israel State Cup": ALL,
    "Soccer/J.League Levain Cup": [2011],
    "Soccer/Leagues Cup": ALL,
    "Soccer/Men's club friendly": ALL,
    "Soccer/Slovakia Slovnaft Cup": ALL,
    "Soccer/UEFA Champions League": [2011],
    "Soccer/UEFA Conference League Qualifying": list(range(2011, 2024)) + [2026],
    "Soccer/UEFA Europa League": list(range(2011, 2020)),
    "Soccer/UEFA Europa League Qualifying": list(range(2011, 2024)) + [2026],
    "Soccer/UEFA Nations League": list(range(2011, 2018)),
    "Soccer/UEFA Women's Champions League Qualifying": ALL,
    "Soccer/UEFA Women's Europa Cup": ALL,
}

HDR = ["scope", "sport", "season", "date", "home", "away", "home_score", "away_score", "neutral", "stage",
       "endpoint", "source_id", "source_ref"]
MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print(s)


# ----------------------------------------------------------------- openfootball
DATE_RE = re.compile(r"^\s*(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+)?(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2})(?:\s+(\d{4}))?\s*$")
HDR_DATE_RE = re.compile(r"^#\s*Date\s+\w{3}\s+(\w{3})\s+(\d{1,2})(?:\s+(\d{4}))?\s+-\s+\w{3}\s+(\w{3})\s+(\d{1,2})\s+(\d{4})")
TAG_RE = re.compile(r"\s*\[([^\]]*)\]\s*$")
V_RE = re.compile(r"^\s*(?:\d{1,2}[:.]\d{2}\s+)?(.+?)\s+v\s+(.+?)\s+(\d+-\d+(?:\s.*)?)$")
MID_RE = re.compile(r"^\s*(?:\d{1,2}[:.]\d{2}\s+)?(.+?)\s{2,}(\d+-\d+.*?)\s{2,}(.+?)\s*$")
SC = r"(\d+)-(\d+)"
SCORE_FORMS = [
    ("PEN_AET", re.compile(r"^%s pen\. %s a\.e\.t\.(?: \(%s(?:, %s)?\))?$" % (SC, SC, SC, SC))),
    ("PEN", re.compile(r"^%s pen\. \(%s(?:, %s)?\)$" % (SC, SC, SC))),
    ("AET", re.compile(r"^%s a\.e\.t\.(?: \(%s(?:, %s)?\))?$" % (SC, SC, SC))),
    ("FT", re.compile(r"^%s(?: \(%s\))?$" % (SC, SC))),
]
CC_RE = re.compile(r"^(.*\S)\s+\(([A-Z]{3})\)$")


def stage_code(label):
    l = label.strip()
    low = l.lower()
    if low.startswith("group") or low.startswith("gruppe"):
        return "GROUP"
    m = re.match(r"^(?:round|matchday)\s+(\d+)$", low)
    if m:
        return "R%s" % m.group(1)
    fixed = {"round of 16": "R16", "round of 32": "R32", "round of 64": "R64", "quarterfinals": "QF",
             "quarter-finals": "QF", "semifinals": "SF", "semi-finals": "SF", "final": "FINAL", "finals": "FINAL",
             "league phase": "LEAGUE_PHASE", "group stage": "GROUP"}
    if low in fixed:
        return fixed[low]
    return re.sub(r"[^A-Z0-9]+", "_", l.upper()).strip("_")


def parse_score(txt):
    """-> (home, away, endpoint, extra) ; score excludes shoot-out."""
    t = re.sub(r"\s+", " ", txt.strip())
    for form, rx in SCORE_FORMS:
        m = rx.match(t)
        if not m:
            continue
        g = m.groups()
        if form == "PEN_AET":
            ex = "pens=%s-%s" % (g[0], g[1])
            if g[4] is not None:
                ex += " | ft90=%s-%s" % (g[4], g[5])
            return int(g[2]), int(g[3]), "AET+PENS_SEPARATE", ex
        if form == "PEN":
            return int(g[2]), int(g[3]), "FT_90+PENS_SEPARATE", "pens=%s-%s" % (g[0], g[1])
        if form == "AET":
            ex = "ft90=%s-%s" % (g[2], g[3]) if g[2] is not None else ""
            return int(g[0]), int(g[1]), "AET", ex
        return int(g[0]), int(g[1]), "FT_90", ""
    return None


def split_cc(name):
    m = CC_RE.match(name.strip())
    return (m.group(1), m.group(2)) if m else (name.strip(), "")


def parse_openfootball(source_id, relpath, scope, season):
    path = os.path.join(RAW, source_id, relpath)
    rows, bad, unplayed = [], [], 0
    year = month = None
    stage_raw = ""
    hdr_start = hdr_end = None
    with open(path, encoding="utf-8") as fh:
        for ln, line in enumerate(fh, 1):
            line = line.rstrip("\n")
            if not line.strip():
                continue
            mh = HDR_DATE_RE.match(line)
            if mh:
                year = int(mh.group(3) or mh.group(6))
                hdr_start = "%04d-%02d-%02d" % (year, MONTHS[mh.group(1)], int(mh.group(2)))
                hdr_end = "%s-%02d-%02d" % (mh.group(6), MONTHS[mh.group(4)], int(mh.group(5)))
                continue
            if line.startswith("#") or line.startswith("="):
                continue
            s = line.strip()
            if s[0] in "\u25aa\u00bb":
                stage_raw = s[1:].strip()
                continue
            md = DATE_RE.match(line)
            if md:
                mon = MONTHS[md.group(1)]
                day = int(md.group(2))
                if md.group(3):
                    year = int(md.group(3))
                elif hdr_start:
                    # no year on the line: take the year that puts the date inside the
                    # file's own "# Date <start> - <end>" header range (ranges are < 1 year)
                    ok = [yy for yy in range(int(hdr_start[:4]), int(hdr_end[:4]) + 1)
                          if hdr_start <= "%04d-%02d-%02d" % (yy, mon, day) <= hdr_end]
                    if len(ok) == 1:
                        year = ok[0]
                    else:
                        year = None  # cannot be dated from the file -> line is reported as unparsed
                elif month is not None and mon < month:
                    year += 1
                month = mon
                continue
            tag = TAG_RE.search(line)
            if tag:
                line = line[:tag.start()]
            mv = V_RE.match(line)
            home = away = sc = None
            if mv:
                home, away, sc = mv.group(1), mv.group(2), mv.group(3)
            else:
                mm = MID_RE.match(line)
                if mm:
                    home, sc, away = mm.group(1), mm.group(2), mm.group(3)
            if home is None:
                if " v " in line:
                    unplayed += 1  # fixture line without a score
                else:
                    bad.append((ln, line))
                continue
            ps = parse_score(sc)
            if ps is not None and tag:
                if tag.group(1).strip().lower() == "awarded":
                    ps = (ps[0], ps[1], "AWARDED", ps[3])
                else:
                    ps = None
            if ps is None or year is None or month is None:
                bad.append((ln, line))
                continue
            (h, hc), (a, ac) = split_cc(home), split_cc(away)
            ref = "%s#L%d | stage=%s" % (relpath, ln, stage_raw)
            if tag:
                ref += " | tag=[%s]" % tag.group(1).strip()
            if hc or ac:
                ref += " | cc=%s/%s" % (hc, ac)
            if ps[3]:
                ref += " | " + ps[3]
            rows.append(dict(scope=scope, sport="Soccer", season=season, date="%04d-%02d-%02d" % (year, month, day),
                             home=h, away=a, home_score=ps[0], away_score=ps[1], neutral="",
                             stage=stage_code(stage_raw), endpoint=ps[2], source_id=source_id, source_ref=ref))
    last = max(r["date"] for r in rows) if rows else None
    log("openfootball %s/%s: %d rows, %d unplayed, %d unparsed, last=%s header_end=%s%s" % (
        source_id, relpath, len(rows), unplayed, len(bad), last, hdr_end,
        "" if last == hdr_end else "  <-- last date differs from header"))
    for ln, line in bad[:8]:
        log("   unparsed L%d: %s" % (ln, line.strip()[:110]))
    return rows


def seasons(a, b):
    return ["%d-%02d" % (y, (y + 1) % 100) for y in range(a, b + 1)]


def load_openfootball():
    rows = []
    for y in range(2012, 2020):
        rows += parse_openfootball("openfootball_south_america", "copa-libertadores/%d_copal.txt" % y,
                                   "Soccer/Copa Libertadores", str(y))
    for s in seasons(2018, 2024):
        rows += parse_openfootball("openfootball_england", "%s/eflcup.txt" % s, "Soccer/EFL Cup", s)
    for s in seasons(2020, 2024):
        rows += parse_openfootball("openfootball_italy", "%s/cup.txt" % s, "Soccer/Coppa Italia", s)
    rows += parse_openfootball("openfootball_europe", "czech-republic/2024-25_czcup.txt", "Soccer/Czech MOL Cup", "2024-25")
    rows += parse_openfootball("openfootball_europe", "denmark/2024-25_dkcup.txt", "Soccer/Denmark DBU Pokalen", "2024-25")
    rows += parse_openfootball("openfootball_world", "middle-east/israel/2024-25_ilcup.txt", "Soccer/Israel State Cup", "2024-25")
    return rows


def load_reference_qual():
    """openfootball qualifying files: reference only, never written to matches.csv."""
    ref = {}
    for key, files in (("UEFA EL", ["2024-25/elq.txt", "2025-26/elq.txt"]), ("UEFA CONF L", ["2024-25/confq.txt", "2025-26/confq.txt"])):
        r = []
        for f in files:
            r += parse_openfootball("openfootball_champions_league", f, "REF/" + key, f[:7])
        ref[key] = r
    return ref


# ------------------------------------------------------------------------ fbref
FB_CC = re.compile(r"^(?:[a-z]{2,3}\s+)?(.*?)(?:\s+[a-z]{2,3})?$")
FB_ROUND = {"Group stage": "GROUP", "League phase": "LEAGUE_PHASE", "Round of 16": "R16", "Round of 32": "R32",
            "Quarter-finals": "QF", "Semi-finals": "SF", "Final": "FINAL", "Finals": "FINAL",
            "Knockout round play-offs": "KO_PLAYOFF"}


def read_rds(name):
    df = pyreadr.read_r(os.path.join(RAW, "worldfootballr_fbref", name + "_match_results.rds"))[None]
    df = df.reset_index(drop=True)
    df["Date"] = df["Date"].astype(str)
    return df


def fb_name(n):
    n = str(n).strip()
    m = re.match(r"^[a-z]{2,3}\s+(.+)$", n)
    if m:
        return m.group(1).strip()
    m = re.match(r"^(.+?)\s+[a-z]{2,3}$", n)
    if m:
        return m.group(1).strip()
    return n


def load_fbref(name, scope, cross_year):
    df = read_rds(name)
    rows, skipped = [], 0
    for i, r in df.iterrows():
        if pd.isna(r["HomeGoals"]) or pd.isna(r["AwayGoals"]) or r["Date"] in ("NaT", "nan", "None"):
            skipped += 1
            continue
        notes = "" if pd.isna(r["Notes"]) else str(r["Notes"])
        if "awarded" in notes.lower():
            ep = "AWARDED"
        elif "penalty kicks" in notes:
            # fbref uses the wording "won on penalty kicks following extra time" even for
            # competitions that go straight to penalties, so extra time is not reliable here
            ep = "UNKNOWN_ET+PENS_SEPARATE"
            if "Leg 2 of 2" in notes:
                # cross-checks show the fbref-derived score of a second leg decided on penalties
                # often disagrees with the other sources (see NOTES.md); labelled, not corrected
                ep += "+SUSPECT_2ND_LEG_SCORE"
        elif "Required Extra Time" in notes:
            ep = "AET"
        else:
            ep = "FT_90"
        y = int(r["Season_End_Year"])
        season = "%d-%02d" % (y - 1, y % 100) if cross_year else str(y)
        rnd = "" if pd.isna(r["Round"]) else str(r["Round"])
        ref = "%s_match_results.rds#row%d | round=%s" % (name, i, rnd)
        if notes:
            ref += " | notes=" + notes
        rows.append(dict(scope=scope, sport="Soccer", season=season, date=r["Date"], home=fb_name(r["Home"]),
                         away=fb_name(r["Away"]), home_score=int(r["HomeGoals"]), away_score=int(r["AwayGoals"]),
                         neutral="", stage=FB_ROUND.get(rnd, stage_code(rnd) if rnd else ""), endpoint=ep,
                         source_id="worldfootballr_fbref", source_ref=ref))
    log("fbref %s: %d played rows, %d without a score skipped, %s..%s" % (
        name, len(rows), skipped, min(r["date"] for r in rows), max(r["date"] for r in rows)))
    return rows


def proper_starts(rows):
    """first group-stage / league-phase date per season label, from fbref rows."""
    out = {}
    for r in rows:
        if r["stage"] in ("GROUP", "LEAGUE_PHASE"):
            y = int(r["season"][:4])  # calendar year in which the season starts
            out[y] = min(out.get(y, "9999"), r["date"])
    return out


# ------------------------------------------------------------------ engsoccerdata
def load_engsoccerdata():
    df = pd.read_csv(os.path.join(RAW, "engsoccerdata", "data-raw", "leaguecup.csv"), dtype=str, keep_default_na=False)
    rows = []
    for i, r in df.iterrows():
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", r["Date"]) or not r["hgoal"].isdigit() or not r["vgoal"].isdigit():
            continue
        y = int(r["Season"])
        ep = "UNKNOWN_ET"
        if r["pens"] not in ("", "NA"):
            ep = "UNKNOWN_ET+PENS_SEPARATE"
        elif r["aet"] not in ("", "NA"):
            ep = "AET"
        ref = "data-raw/leaguecup.csv#L%d | round=%s | tie=%s | leg=%s" % (i + 2, r["round"], r["tie"], r["leg"])
        rnd = r["round"].strip().lower()
        st = {"final": "FINAL", "semi": "SF", "semi-final": "SF", "5": "QF"}.get(rnd, ("R" + rnd) if rnd.isdigit() else stage_code(rnd))
        rows.append(dict(scope="Soccer/EFL Cup", sport="Soccer", season="%d-%02d" % (y, (y + 1) % 100), date=r["Date"],
                         home=r["home"], away=r["visitor"], home_score=int(r["hgoal"]), away_score=int(r["vgoal"]),
                         neutral="", stage=st, endpoint=ep, source_id="engsoccerdata", source_ref=ref))
    return rows


# -------------------------------------------------------------------- name match
STOP = set("fc cf sc ac afc cfc fk sk as ss ssc us cd ca club de the calcio sv if bk ik sd ud rc cs ks nk hsk og".split())
ALIAS = {"utd": "united", "nott'ham": "nottingham", "wolves": "wolverhampton", "spurs": "tottenham", "inter": "internazionale",
         "man": "manchester", "qpr": "queens park rangers", "psg": "paris saint germain", "s-g": "saint germain",
         "ath": "athletic", "dag": "dagenham", "red": "redbridge", "sheff": "sheffield", "weds": "wednesday",
         "wimbledon": "wimbledon", "b&h": "brighton", "albion": "albion", "munchen": "munich", "monchengladbach": "gladbach",
         "m'gladbach": "gladbach", "sp": "sao paulo", "rj": "", "mg": "", "rs": ""}


def nk(name):
    s = unicodedata.normalize("NFKD", name)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = s.replace("\u00f8", "o").replace("\u00e6", "ae").replace("\u00df", "ss").replace("\u0142", "l").replace("\u0131", "i")
    toks = []
    for t in re.split(r"[^a-z0-9'&-]+", s):
        t = ALIAS.get(t, t)
        for u in t.split():
            u = re.sub(r"[^a-z0-9]", "", u)
            if u and u not in STOP:
                toks.append(u)
    return " ".join(toks) or re.sub(r"[^a-z0-9]", "", s)


def sim(a, b):
    a, b = nk(a), nk(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    r = difflib.SequenceMatcher(None, a, b).ratio()
    ta, tb = set(a.split()), set(b.split())
    inter = ta & tb
    if inter and any(len(t) >= 3 for t in inter):
        r = max(r, 0.6 + 0.4 * len(inter) / max(len(ta), len(tb)))
    if (a.startswith(b) or b.startswith(a)) and min(len(a), len(b)) >= 4:
        r = max(r, 0.8)
    return r


def pair_rows(A, B):
    """Pair rows of two sources (same scope). Returns (pairs, only_a, only_b); pair = (a, b, kind).

    Pass 1: best-first on names, both sides must agree (min similarity >= 0.6), same date or up to 2 days apart.
    Pass 2: leftovers with the same score within 2 days where one side of the names agrees.
    kind is "same" or "swapped" (home/away reversed), with "+date<n>" appended when the dates differ by n days.
    """
    by_date = defaultdict(list)
    for ib, b in enumerate(B):
        by_date[b["date"]].append(ib)
    days = {}

    def near(d):
        if d not in days:
            t = pd.Timestamp(d)
            days[d] = [(0, d)] + [(abs(k), (t + pd.Timedelta(days=k)).strftime("%Y-%m-%d")) for k in (-1, 1, -2, 2)]
        return days[d]

    cand = []
    for ia, a in enumerate(A):
        for off, d in near(a["date"]):
            for ib in by_date.get(d, []):
                b = B[ib]
                s1 = min(sim(a["home"], b["home"]), sim(a["away"], b["away"]))
                s2 = min(sim(a["home"], b["away"]), sim(a["away"], b["home"])) - 0.02
                sc, kind = (s1, "same") if s1 >= s2 else (s2, "swapped")
                if sc >= 0.6:
                    cand.append((-(sc - 0.05 * off), ia, ib, kind + ("+date%d" % off if off else "")))
    cand.sort()
    da, db, pairs = set(), set(), []
    for _, ia, ib, kind in cand:
        if ia in da or ib in db:
            continue
        da.add(ia)
        db.add(ib)
        pairs.append((A[ia], B[ib], kind))
    for ia, a in enumerate(A):
        if ia in da:
            continue
        best = None
        for off, d in near(a["date"]):
            for ib in by_date.get(d, []):
                b = B[ib]
                if ib in db or (b["home_score"], b["away_score"]) != (a["home_score"], a["away_score"]):
                    continue
                sc = max(sim(a["home"], b["home"]), sim(a["away"], b["away"])) - 0.05 * off
                if sc >= 0.6 and (best is None or sc > best[0]):
                    best = (sc, ib, "same" + ("+date%d" % off if off else ""))
        if best:
            da.add(ia)
            db.add(best[1])
            pairs.append((a, B[best[1]], best[2]))
    only_a = [a for ia, a in enumerate(A) if ia not in da]
    only_b = [b for ib, b in enumerate(B) if ib not in db]
    return pairs, only_a, only_b


# ------------------------------------------------------------------ schochastics
def load_schochastics(fb_el, fb_conf, ref_qual):
    df = pd.read_parquet(os.path.join(RAW, "schochastics_football_data", "data", "results", "games.parquet"))
    df = df.reset_index(drop=True)
    df["date"] = df["date"].astype(str)
    df = df[(df["level"] == "international") & (df["date"] >= WIN_A) & (df["date"] <= WIN_B)]
    df = df[df["gh"].notna() & df["ga"].notna()]
    EP = {"F": "FT_90", "E": "AET", "P": "UNKNOWN_ET+PENS_SEPARATE"}

    def mk(r, i, scope, stage, extra=""):
        ref = "data/results/games.parquet#row%d | competition=%s | full_time=%s | %s vs %s" % (
            i, r["competition"], r["full_time"], r["home_ident"], r["away_ident"])
        if extra:
            ref += " | " + extra
        return dict(scope=scope, sport="Soccer", season="", date=r["date"], home=r["home"], away=r["away"],
                    home_score=int(r["gh"]), away_score=int(r["ga"]), neutral="", stage=stage,
                    # the file carries no E/P flag at all from 2023 on (every row is "F"), so the
                    # flag cannot tell 90 minutes from extra time for those years
                    endpoint=EP.get(r["full_time"], "UNKNOWN_ET") if r["date"] < "2023-01-01" else "UNKNOWN_ET",
                    source_id="schochastics_football_data", source_ref=ref)

    rows = []
    for i, r in df[df["competition"] == "AFC CL"].iterrows():
        rows.append(mk(r, i, "Soccer/AFC Champions League Elite", "",
                       "source label 'AFC CL' (AFC Champions League; renamed 'Elite' from 2024-25); may include qualifying play-offs"))
    for i, r in df[df["competition"] == "AFC Pokal"].iterrows():
        rows.append(mk(r, i, "Soccer/AFC Champions League Two", "",
                       "source label 'AFC Pokal' (AFC Cup to 2023-24, AFC Champions League Two from 2024-25); may include qualifying play-offs"))
    for i, r in df[df["competition"] == "Copa Lib"].iterrows():
        rows.append(mk(r, i, "Soccer/Copa Libertadores", "", "all stages incl. first/qualifying stages; date is the provider's (European) calendar date, often one day after the local date for evening kick-offs in the Americas"))
    for i, r in df[(df["competition"] == "Fifa Club") & (df["date"] >= "2024-09-01") & ~((df["date"] >= "2025-06-01") & (df["date"] <= "2025-07-31"))].iterrows():
        rows.append(mk(r, i, "Soccer/FIFA Intercontinental Cup", "",
                       "source label 'Fifa Club'; rows from Sep 2024 on are the FIFA Intercontinental Cup (first edition 2024); "
                       "earlier rows are the FIFA Club World Cup and are not mapped"))

    # ---- UEFA EL / Conference League: split qualifying from proper by calendar
    def split(comp, fb_rows, scope_q, scope_p, ref_rows):
        starts = proper_starts(fb_rows)
        log("   %s proper-stage first matchday per year (fbref): %s" % (comp, sorted(starts.items())))
        sub = df[df["competition"] == comp]
        fb_by_date = defaultdict(list)
        for f in fb_rows:
            fb_by_date[f["date"]].append(f)
        out, counts = [], defaultdict(lambda: [0, 0, 0])
        for i, r in sub.iterrows():
            y = int(r["date"][:4])
            st = starts.get(y)
            is_q = False
            extra = ""
            if st and "%d-06-15" % y <= r["date"] < st:
                # previous season's knock-out games played late (Aug 2020) are in fbref's proper rows
                hit = [f for f in fb_by_date.get(r["date"], [])
                       if f["home_score"] == int(r["gh"]) and f["away_score"] == int(r["ga"])
                       and max(sim(f["home"], r["home"]), sim(f["away"], r["away"])) >= 0.5]
                if hit:
                    counts[y][2] += 1
                else:
                    is_q = True
                    extra = "stage inferred: dated on/after %d-06-15 and before the first group/league-phase matchday %s (fbref) and not an fbref proper-stage match" % (y, st)
            elif st is None:
                extra = "no proper-stage calendar for %d; not classified" % y
                counts[y][2] += 0
                continue
            if is_q:
                counts[y][0] += 1
                out.append(mk(r, i, scope_q, "QUAL", extra))
            else:
                counts[y][1] += 1
                if scope_p:
                    out.append(mk(r, i, scope_p, "", "proper stage by calendar (not in the qualifying date window)"))
        log("   %s split per year {year: [qualifying, proper, late prior-season KO kept as proper]}: %s" % (
            comp, {k: v for k, v in sorted(counts.items())}))
        # test of the split against openfootball qualifying files (2024-25, 2025-26); not written to matches
        if ref_rows:
            mine = [mk(r, i, "x", "QUAL") for i, r in sub.iterrows()
                    if starts.get(int(r["date"][:4])) and "%s-06-15" % r["date"][:4] <= r["date"] < starts[int(r["date"][:4])]]
            for yy in sorted(set(x["date"][:4] for x in ref_rows)):
                a = [x for x in mine if x["date"][:4] == yy]
                b = [x for x in ref_rows if x["date"][:4] == yy]
                if not a:
                    log("   split test %s %s: no schochastics rows classified (no fbref calendar or source ends) vs %d openfootball qualifying rows" % (comp, yy, len(b)))
                    continue
                pairs, oa, ob = pair_rows(a, b)
                sd = sum(1 for p, q, k in pairs if (p["home_score"], p["away_score"]) != ((q["home_score"], q["away_score"]) if not k.startswith("swapped") else (q["away_score"], q["home_score"])))
                log("   split test %s %s: schochastics-inferred qualifying=%d, openfootball qualifying=%d, paired=%d, score differences=%d, only_schochastics=%d, only_openfootball=%d" % (
                    comp, yy, len(a), len(b), len(pairs), sd, len(oa), len(ob)))
                for x in oa[:5]:
                    log("      only schochastics: %s %s v %s %s-%s" % (x["date"], x["home"], x["away"], x["home_score"], x["away_score"]))
                for x in ob[:5]:
                    log("      only openfootball: %s %s v %s %s-%s" % (x["date"], x["home"], x["away"], x["home_score"], x["away_score"]))
        return out

    rows += split("UEFA EL", fb_el, "Soccer/UEFA Europa League Qualifying", "Soccer/UEFA Europa League", ref_qual.get("UEFA EL"))
    rows += split("UEFA CONF L", fb_conf, "Soccer/UEFA Conference League Qualifying", None, ref_qual.get("UEFA CONF L"))
    return rows


# ------------------------------------------------------------------------- main
def reason_open(scope, year, filled_years):
    n = scope.split("/", 1)[1]
    none = "NO_GITHUB_HOSTED_SOURCE: no openly published GitHub-hosted results dataset found for this competition (searched repositories and code search on 2026-12-17)"
    if n in ("UEFA Champions League", "UEFA Europa League", "Copa Libertadores", "J.League Levain Cup") and year == 2011:
        if n == "J.League Levain Cup":
            return "NO_MATCHES_IN_WINDOW: the window opens 2011-12-16; the 2011 edition ended in October 2011 (competition calendar from general knowledge; no source file held for this cup)"
        return "NO_MATCHES_IN_WINDOW: the window opens 2011-12-16 and the sources held here (schochastics; fbref-derived) have no match of this competition dated 16-31 Dec 2011"
    if n in ("UEFA Europa League Qualifying", "UEFA Conference League Qualifying", "AFC Champions League Elite", "AFC Champions League Two") and year == 2011:
        if n == "UEFA Conference League Qualifying":
            return "COMPETITION_NOT_HELD: first UEFA Conference League qualifying round was July 2021"
        return "NO_MATCHES_IN_WINDOW: the window opens 2011-12-16; no match of this competition between 16 and 31 Dec 2011 in the source"
    if n == "UEFA Conference League Qualifying" and year <= 2020:
        return "COMPETITION_NOT_HELD: first UEFA Conference League qualifying round was July 2021"
    if n in ("UEFA Europa League Qualifying", "UEFA Conference League Qualifying") and year == 2026:
        return "SOURCE_ENDS_2025: schochastics results end 2025-09; openfootball has qualifying files only for 2024-25 and 2025-26; nothing GitHub-hosted for summer 2026 found"
    if n in ("AFC Champions League Elite", "AFC Champions League Two") and year == 2026:
        return "SOURCE_ENDS_2025: schochastics results end 2025-09-18"
    if n == "ASEAN Cup":
        return "COMPETITION_NOT_HELD: no AFF/ASEAN Championship finals match is dated in this year in martj42/international_results (finals were played 2012, 2014, 2016, 2018, Dec 2021-Jan 2022, Dec 2022-Jan 2023, 2024); qualification is a separate scope"
    if n == "UEFA Nations League":
        return "COMPETITION_NOT_HELD: first UEFA Nations League match was 6 Sep 2018 (martj42/international_results has no earlier row)"
    if n == "FIFA Intercontinental Cup":
        if year <= 2023:
            return "COMPETITION_NOT_HELD: FIFA Intercontinental Cup first played Sep-Dec 2024; its predecessor (annual FIFA Club World Cup, 2011-2023) is in the schochastics raw file under 'Fifa Club' but was not mapped to this scope"
        return "SOURCE_ENDS_2025: schochastics ends 2025-09 (only the first 2025 match is present); no source for 2026"
    if n == "Copa Libertadores":
        return none
    if n == "Coppa Italia":
        if year in (2012, 2013):
            return "SOURCE_STARTS_2014: fbref-derived file starts with the 2014-15 season (Aug 2014); openfootball starts 2020-21"
        if year == 2011:
            return "SOURCE_STARTS_2014: no GitHub-hosted source found before Aug 2014 (not checked whether any 2011-12 tie fell on 16-31 Dec 2011)"
        return "SOURCE_ENDS_2025: openfootball ends with the May 2025 final; no 2025-26 or later file"
    if n == "EFL Cup":
        if year == 2011:
            return "NO_MATCHES_IN_WINDOW: no EFL Cup match between 16 and 31 Dec 2011 (2011-12 semi-finals were in Jan 2012)"
        return "SOURCE_ENDS_2025: openfootball ends with the Mar 2025 final; no 2025-26 or later file"
    if n in ("Czech MOL Cup", "Denmark DBU Pokalen", "Israel State Cup"):
        if year <= 2023:
            return "SOURCE_STARTS_2024: openfootball has only the 2024-25 season file for this cup; nothing GitHub-hosted found for earlier seasons"
        return "SOURCE_ENDS_2025: openfootball has only the 2024-25 season file"
    if n == "Leagues Cup":
        if year <= 2018 or year in (2020, 2022):
            return "COMPETITION_NOT_HELD: Leagues Cup was first played in 2019; the 2020 edition was cancelled and none was held in 2022 (stated from general knowledge, not from a captured file)"
        return none
    if n == "Coupang Play Series":
        if year <= 2021:
            return "COMPETITION_NOT_HELD: the Coupang Play Series exhibition matches began in July 2022 (general knowledge, not from a captured file)"
        return none
    if n == "UEFA Women's Europa Cup":
        if year <= 2024:
            return "COMPETITION_NOT_HELD: the UEFA Women's Europa Cup started in the 2025-26 season (general knowledge, not from a captured file)"
        return none
    if n == "Bolivia Copa de la Division Profesional":
        if year <= 2022:
            return "COMPETITION_NOT_HELD_OR_NO_SOURCE: to my knowledge this cup was introduced in 2023; no GitHub-hosted source found for any year"
        return none
    if n == "UEFA Women's Champions League Qualifying":
        return none + "; the fbref-derived UEFA Women's Champions League file has only the main rounds (round of 32 / group stage onward)"
    return none


def main():
    of_rows = load_openfootball()
    ref_qual = load_reference_qual()
    fb_el = load_fbref("uefa_europa_league", "Soccer/UEFA Europa League", True)
    fb_conf = load_fbref("uefa_conference_league", "REF/UEFA Conference League", True)
    fb_rows = (fb_el + load_fbref("coppa_italia", "Soccer/Coppa Italia", True) + load_fbref("efl_cup", "Soccer/EFL Cup", True)
               + load_fbref("copa_libertadores_de_america", "Soccer/Copa Libertadores", False))
    eng_rows = load_engsoccerdata()
    sch_rows = load_schochastics(fb_el, fb_conf, ref_qual)
    allrows = of_rows + fb_rows + eng_rows + sch_rows

    # window + numeric checks
    kept, outside = [], 0
    for r in allrows:
        if not (WIN_A <= r["date"] <= WIN_B):
            outside += 1
            continue
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", r["date"]) and r["home_score"] >= 0 and r["away_score"] >= 0
        if not isinstance(r["home"], str) or not isinstance(r["away"], str) or not r["home"].strip() or not r["away"].strip():
            log("row without a team name dropped: %s %s %s" % (r["scope"], r["date"], r["source_ref"][:90]))
            continue
        kept.append(r)
    log("rows parsed %d, outside window dropped %d" % (len(allrows), outside))

    # exact duplicates inside one source
    seen, dedup, dups = {}, [], []
    for r in kept:
        k = (r["scope"], r["date"], r["home"], r["away"], r["source_id"])
        if k in seen:
            dups.append((seen[k], r))
            continue
        seen[k] = r
        dedup.append(r)
    for a, b in dups:
        log("duplicate key dropped (second row): %s | scores %s-%s vs %s-%s | %s" % (
            (a["scope"], a["date"], a["home"], a["away"], a["source_id"]), a["home_score"], a["away_score"],
            b["home_score"], b["away_score"], b["source_ref"][:60]))

    gap = [r for r in dedup if r["scope"] in GAPS and int(r["date"][:4]) in GAPS[r["scope"]]]
    log("rows in gap scope-years: %d (of %d in window)" % (len(gap), len(dedup)))
    gap.sort(key=lambda r: (r["scope"], r["date"], r["source_id"], r["home"], r["away"]))
    with open(os.path.join(PRIV, "matches.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HDR, lineterminator="\n")
        w.writeheader()
        w.writerows(gap)
    with open(os.path.join(PRIV, "undated.csv"), "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh, lineterminator="\n").writerow(HDR)  # no season-only rows in these sources

    # coverage
    cov = defaultdict(list)
    for r in gap:
        cov[(r["scope"], int(r["date"][:4]), r["source_id"])].append(r)
    with open(os.path.join(HERE, "coverage.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["scope", "year", "source_id", "rows", "first_date", "last_date", "endpoint_mix"])
        for (sc, y, sid), rs in sorted(cov.items()):
            mix = defaultdict(int)
            for r in rs:
                mix[r["endpoint"]] += 1
            w.writerow([sc, y, sid, len(rs), min(r["date"] for r in rs), max(r["date"] for r in rs),
                        ";".join("%s=%d" % kv for kv in sorted(mix.items()))])

    # cross-source conflicts (gap scope-years, years where both sources have rows)
    chdr = ["scope", "date", "type", "source_a", "home_a", "away_a", "score_a", "endpoint_a", "source_b", "home_b",
            "away_b", "score_b", "endpoint_b", "settled_by", "note"]
    conf = []
    by_scope = defaultdict(lambda: defaultdict(list))
    for r in gap:
        by_scope[r["scope"]][r["source_id"]].append(r)
    summary = []
    for sc in sorted(by_scope):
        sids = sorted(by_scope[sc])
        results = {}
        for i in range(len(sids)):
            for j in range(i + 1, len(sids)):
                A, B = by_scope[sc][sids[i]], by_scope[sc][sids[j]]
                # compare only inside the date span both sources cover
                lo = max(min(r["date"] for r in A), min(r["date"] for r in B))
                hi = min(max(r["date"] for r in A), max(r["date"] for r in B))
                lo2 = (pd.Timestamp(lo) - pd.Timedelta(days=2)).strftime("%Y-%m-%d")
                hi2 = (pd.Timestamp(hi) + pd.Timedelta(days=2)).strftime("%Y-%m-%d")
                A2 = [r for r in A if lo2 <= r["date"] <= hi2]
                B2 = [r for r in B if lo2 <= r["date"] <= hi2]
                if not A2 or not B2:
                    continue
                pairs, oa, ob = pair_rows(A2, B2)
                results[(sids[i], sids[j])] = pairs
                nsd = ndd = nsw = 0
                for a, b, kind in pairs:
                    sb = (b["home_score"], b["away_score"]) if not kind.startswith("swapped") else (b["away_score"], b["home_score"])
                    typ = []
                    if (a["home_score"], a["away_score"]) != sb:
                        typ.append("SCORE_DIFF")
                        nsd += 1
                    if kind.startswith("swapped"):
                        typ.append("HOME_AWAY_SWAPPED")
                        nsw += 1
                    if "+date" in kind:
                        typ.append("DATE_DIFF_%sD" % kind[-1])
                        ndd += 1
                    if typ:
                        conf.append([sc, a["date"], "+".join(typ), a["source_id"], a["home"], a["away"],
                                     "%d-%d" % (a["home_score"], a["away_score"]), a["endpoint"], b["source_id"], b["home"],
                                     b["away"], "%d-%d" % (b["home_score"], b["away_score"]), b["endpoint"], "",
                                     "date_b=%s" % b["date"] if "+date" in kind else ""])
                for a in oa:
                    conf.append([sc, a["date"], "ONLY_IN_A", a["source_id"], a["home"], a["away"],
                                 "%d-%d" % (a["home_score"], a["away_score"]), a["endpoint"], sids[j], "", "", "", "", "",
                                 "no counterpart found in source_b inside the common date span %s..%s (may be a team-name mismatch)" % (lo, hi)])
                for b in ob:
                    conf.append([sc, b["date"], "ONLY_IN_B", sids[i], "", "", "", "", b["source_id"], b["home"], b["away"],
                                 "%d-%d" % (b["home_score"], b["away_score"]), b["endpoint"], "",
                                 "no counterpart found in source_a inside the common date span %s..%s (may be a team-name mismatch)" % (lo, hi)])
                summary.append("%s | %s vs %s | span %s..%s | rows %d/%d | paired %d | score_diff %d | date_diff %d | swapped %d | only_a %d | only_b %d" % (
                    sc, sids[i], sids[j], lo, hi, len(A2), len(B2), len(pairs), nsd, ndd, nsw, len(oa), len(ob)))
    # third-source settlement for score differences
    idx = defaultdict(list)
    for r in gap:
        idx[(r["scope"], r["date"])].append(r)
    for c in conf:
        if "SCORE_DIFF" not in c[2]:
            continue
        votes = []
        for r in idx[(c[0], c[1])]:
            if r["source_id"] in (c[3], c[8]):
                continue
            if max(sim(r["home"], c[4]), sim(r["away"], c[5])) >= 0.6:
                votes.append((r["source_id"], "%d-%d" % (r["home_score"], r["away_score"])))
        if votes:
            agree_a = [v for v in votes if v[1] == c[6]]
            agree_b = [v for v in votes if v[1] == c[11]]
            if agree_a and not agree_b:
                c[13] = "%s agrees with source_a (%s)" % (agree_a[0][0], c[6])
            elif agree_b and not agree_a:
                c[13] = "%s agrees with source_b (%s)" % (agree_b[0][0], c[11])
            else:
                c[13] = "third source gives %s; unsettled" % votes[0][1]
    conf.sort(key=lambda c: (c[0], c[1], c[2], c[3], c[8], c[4], c[9]))
    with open(os.path.join(HERE, "conflicts.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(chdr)
        w.writerows(conf)
    for s in summary:
        log("xcheck " + s)

    # still open
    filled = defaultdict(set)
    for (sc, y, sid) in cov:
        filled[sc].add(y)
    nopen = 0
    with open(os.path.join(HERE, "still_open.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["scope", "years", "reason"])
        for sc in sorted(GAPS):
            groups = defaultdict(list)
            for y in GAPS[sc]:
                if y not in filled[sc]:
                    groups[reason_open(sc, y, filled[sc])].append(y)
                    nopen += 1
            for reason, ys in sorted(groups.items(), key=lambda kv: kv[1][0]):
                w.writerow([sc, " ".join(str(y) for y in ys), reason])
    nfilled = sum(len(v & set(GAPS[k])) for k, v in filled.items())
    log("scope-years in gap list: %d | filled (>=1 row): %d | still open: %d | conflict rows: %d" % (
        sum(len(v) for v in GAPS.values()), nfilled, nopen, len(conf)))
    with open(os.path.join(PRIV, "normalize_log.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
