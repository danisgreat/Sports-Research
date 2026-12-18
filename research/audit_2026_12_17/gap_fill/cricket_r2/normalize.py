#!/usr/bin/env python3
"""Gap-fill normaliser, cricket second pass (cricket_r2), 17 Dec 2026.  Run: python3 -I normalize.py

Inputs (all captured by capture.py, nothing is fetched here):
  ORIGINAL   cricsheet.org all_json.zip            source_id cricsheet_org_all_json_2026_12_16
  SECONDARY  en.wikipedia.org tournament articles  source_id wikipedia_en_cricket_pages_2026_12_17
  READ-ONLY  the first pass's private matches.csv (cross-check only, never modified)
Outputs:
  private  matches.csv          gap scope-year rows, one row per match per source (spec schema)
  private  incomplete.csv       dated matches where a side has no score in the source (no result / abandoned)
  private  undated.csv          secondary rows whose year is not stated by the source (header only if none)
  private  extension_2026.csv   NOT gap rows: 2026 matches (to 15 Dec) of the three event scopes the first pass filled
  repo     coverage.csv, crosscheck.csv, crosscheck_secondary.csv, conflicts.csv, scope_evidence.csv,
           still_open.csv, checks.txt
Rules: nothing is inferred. Cricsheet totals = sum of runs.total of every delivery of a regular innings plus the
penalty runs the file records; super-over innings are not added. Wikipedia totals = the integer in the scorecard
template's score1/score2 field. No betting or fantasy fields exist in either source.
"""
import csv, html, json, os, re, zipfile
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/cricket_r2")
FIRST = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/cricket/matches.csv")
GAPS = "/tmp/claude-0/s/040641852826/scratchpad/GAPS.csv"
WIN_LO, WIN_HI = "2011-12-16", "2026-12-15"
CS = "cricsheet_org_all_json_2026_12_16"
WP = "wikipedia_en_cricket_pages_2026_12_17"
COLS = "scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref".split(",")

# ---------------------------------------------------------------- scope mapping (same rules as the first pass)
TRI = re.compile(r"Tri-Series|Tri-Nation|Triangular", re.I)
ODI_TRI_ALLOW = {("Commonwealth Bank Series", "2011/12")}  # three-team ODI tournament without "tri" in its name
W_ASIA = {"Asian Cricket Council Women's Twenty20 Asia Cup", "Women's Twenty20 Asia Cup", "Women's Asia Cup"}
CLUB = {  # (gender, Cricsheet event name) -> repository scope
    ("male", "Caribbean Premier League"): "Cricket/CPL",
    ("female", "Women's Caribbean Premier League"): "Cricket/WCPL",
    ("male", "International League T20"): "Cricket/ILT20",
    ("male", "The Hundred Men's Competition"): "Cricket/The Hundred Men",
    ("female", "The Hundred Women's Competition"): "Cricket/The Hundred Women",
    ("female", "Women's Big Bash League"): "Cricket/WBBL",
    ("male", "European T20 Premier League"): "Cricket/European T20 Premier League",
    ("female", "ECB Women's One-Day Cup"): "Cricket/Metro Bank One Day Cup Women",
}
EVENT_SCOPES = ("Cricket/ODI Tri-Series", "Cricket/Namibia T20I Tri-Series", "Cricket/Women's T20 Asia Cup")


def gap_years():
    g = {}
    with open(GAPS, newline="") as f:
        for r in csv.DictReader(f):
            if r["sport"] == "Cricket":
                g[r["competition"]] = set(r["missing_slices"].split())
    return g


def scopes_for(info):
    out = []
    g, mt = info.get("gender"), info.get("match_type")
    ev = (info.get("event") or {}).get("name", "")
    if info.get("team_type") == "club":
        s = CLUB.get((g, ev))
        return [s] if s else []
    if info.get("team_type") != "international":
        return out
    season = str(info.get("season", ""))
    if mt == "ODI":
        out.append("Cricket/Men's ODI" if g == "male" else "Cricket/Women's ODI")
        if g == "male" and (TRI.search(ev) or (ev, season) in ODI_TRI_ALLOW):
            out.append("Cricket/ODI Tri-Series")
    elif mt == "T20":
        out.append("Cricket/Men's T20I" if g == "male" else "Cricket/Women's T20I")
        if g == "male" and ev.startswith("Namibia ") and TRI.search(ev):
            out.append("Cricket/Namibia T20I Tri-Series")
        if g == "female" and ev in W_ASIA:
            out.append("Cricket/Women's T20 Asia Cup")
    return out


# ---------------------------------------------------------------- Cricsheet (original)
def innings_summary(j):
    res, so = {}, 0
    for inn in j.get("innings", []):
        if inn.get("super_over"):
            so += 1
            continue
        runs = wk = legal = 0
        for ov in inn.get("overs", []):
            for d in ov.get("deliveries", []):
                runs += d["runs"]["total"]
                wk += len(d.get("wickets", []))
                ex = d.get("extras", {})
                if "wides" not in ex and "noballs" not in ex:
                    legal += 1
        pen = inn.get("penalty_runs") or {}
        runs += int(pen.get("pre", 0)) + int(pen.get("post", 0))
        if inn["team"] in res:
            raise ValueError("two regular innings for " + inn["team"])
        res[inn["team"]] = (runs, wk, legal)
    return res, so


def outcome_txt(o):
    if "winner" in o:
        by = o.get("by", {})
        s = "%s won %s" % (o["winner"], " ".join("by %s %s" % (v, k) for k, v in by.items()))
    elif "eliminator" in o:
        s = "tie; %s won eliminator" % o["eliminator"]
    elif "bowl_out" in o:
        s = "tie; %s won bowl-out" % o["bowl_out"]
    else:
        s = str(o.get("result", "unknown"))
    if o.get("method"):
        s += " (%s)" % o["method"]
    return s.strip()


def cs_endpoint(info, so):
    mt = info["match_type"]
    base = "ODI" if mt == "ODI" else ("ODM" if mt == "ODM" else "T20")
    if info.get("balls_per_over", 6) == 5 or "Hundred" in (info.get("event") or {}).get("name", ""):
        base = "100B"
    o = info["outcome"]
    if o.get("result") == "no result":
        return base + "_NO_RESULT"
    if "eliminator" in o or "bowl_out" in o or so:
        return base + "_TIE_SUPER_OVER_SEPARATE"
    if o.get("result") == "tie":
        return base + "_TIE"
    if o.get("method"):
        return base + "_DLS"
    return base


def cs_stage(info):
    ev = info.get("event") or {}
    if ev.get("stage"):
        return re.sub(r"[^A-Z0-9]+", "_", str(ev["stage"]).upper()).strip("_")
    return "GROUP" if ev.get("group") else ""


def cs_row(scope, mid, j):
    info = j["info"]
    t1, t2 = info["teams"]
    inn, so = innings_summary(j)
    bpo = info.get("balls_per_over", 6)
    ev = info.get("event") or {}

    def side(t):
        if t not in inn:
            return "did not bat"
        r, w, l = inn[t]
        return "%d/%d (%d.%d ov)" % (r, w, l // bpo, l % bpo)
    ref = ["cricsheet:%s" % mid, "event=%s" % ev.get("name", ""), "match_no=%s" % ev.get("match_number", ""),
           "venue=%s" % info.get("venue", ""), "result=%s" % outcome_txt(info["outcome"]),
           "%s %s" % (t1, side(t1)), "%s %s" % (t2, side(t2))]
    if len(info["dates"]) > 1:
        ref.append("all_dates=%s" % "/".join(info["dates"]))
    if so:
        ref.append("super_over_innings=%d (not in totals)" % so)
    return dict(scope=scope, sport="Cricket", season=str(info.get("season", "")), date=info["dates"][0],
                home=t1, away=t2, home_score=inn[t1][0] if t1 in inn else "",
                away_score=inn[t2][0] if t2 in inn else "", neutral="", stage=cs_stage(info),
                endpoint=cs_endpoint(info, so), source_id=CS, source_ref=" | ".join(ref))


# ---------------------------------------------------------------- Wikipedia (secondary)
# file -> (scope, format, first date, last date) ; only scorecards dated inside [first,last] are read, which keeps
# warm-up games and the other series printed on the same page out. The date limits are the article's own
# infobox dates for that tournament.
WIKI_PAGES = {
    "2011-12_Commonwealth_Bank_Series.html": ("Cricket/ODI Tri-Series", "ODI", "2012-02-05", "2012-03-08"),
    "West_Indies_Triangular_Series_in_2013.html": ("Cricket/ODI Tri-Series", "ODI", "2013-06-28", "2013-07-11"),
    "2014_Zimbabwe_Tri-Series.html": ("Cricket/ODI Tri-Series", "ODI", "2014-08-25", "2014-09-06"),
    "Carlton_Mid_Triangular_Series_in_Australia_in_2014-15.html": ("Cricket/ODI Tri-Series", "ODI", "2015-01-16", "2015-02-01"),
    "Dubai_Triangular_Series_2014-15.html": ("Cricket/ODI Tri-Series", "ODI", "2015-01-08", "2015-01-19"),
    "2016_West_Indies_Tri-Series.html": ("Cricket/ODI Tri-Series", "ODI", "2016-06-03", "2016-06-26"),
    "2016-17_Zimbabwe_Tri-Series.html": ("Cricket/ODI Tri-Series", "ODI", "2016-11-14", "2016-11-27"),
    "2016-17_United_Arab_Emirates_Tri-Nation_Series.html": ("Cricket/ODI Tri-Series", "ODI", "2017-01-22", "2017-01-26"),
    "2017_Ireland_Tri-Nation_Series.html": ("Cricket/ODI Tri-Series", "ODI", "2017-05-12", "2017-05-24"),
    "2017-18_Bangladesh_Tri-Nation_Series.html": ("Cricket/ODI Tri-Series", "ODI", "2018-01-15", "2018-01-27"),
    "2017-18_United_Arab_Emirates_Tri-Nation_Series.html": ("Cricket/ODI Tri-Series", "ODI", "2018-01-11", "2018-01-23"),
    "2019_Ireland_Tri-Nation_Series.html": ("Cricket/ODI Tri-Series", "ODI", "2019-05-05", "2019-05-17"),
    "2024-25_Pakistan_Tri-Nation_Series.html": ("Cricket/ODI Tri-Series", "ODI", "2025-02-08", "2025-02-14"),
    "2024_Namibia_T20I_Tri-Nation_Series.html": ("Cricket/Namibia T20I Tri-Series", "T20", "2024-09-29", "2024-10-05"),
    "2012_Womens_Twenty20_Asia_Cup.html": ("Cricket/Women's T20 Asia Cup", "T20", "2012-10-24", "2012-10-31"),
    "2016_Womens_Twenty20_Asia_Cup.html": ("Cricket/Women's T20 Asia Cup", "T20", "2016-11-26", "2016-12-04"),
    "2018_Womens_Twenty20_Asia_Cup.html": ("Cricket/Women's T20 Asia Cup", "T20", "2018-06-03", "2018-06-10"),
}
CODES = {"AUS": "Australia", "Australia": "Australia", "IND": "India", "SRI": "Sri Lanka", "SL": "Sri Lanka",
         "Sri Lanka": "Sri Lanka", "PAK": "Pakistan", "BAN": "Bangladesh", "THA": "Thailand", "HKG": "Hong Kong",
         "HK": "Hong Kong", "CHN": "China", "NEP": "Nepal", "ZIM": "Zimbabwe", "RSA": "South Africa",
         "SA": "South Africa", "SCO": "Scotland", "UAE": "United Arab Emirates", "WIN": "West Indies",
         "WI": "West Indies", "IRE": "Ireland", "NZ": "New Zealand", "MAS": "Malaysia", "ENG": "England",
         "AFG": "Afghanistan", "NAM": "Namibia", "USA": "United States of America"}
MONTHS = {m: i + 1 for i, m in enumerate("January February March April May June July August September October "
                                         "November December".split())}
TEAM_RE = re.compile(r"^\{\{crw?(?:-rt)?\|([A-Za-z ]+)(?:\|\d{4})?\}\}$")   # a national side, no name= override


def wiki_templates(text):
    for m in re.finditer(r"data-mw='([^']*)'|data-mw=\"([^\"]*)\"", text):
        try:
            d = json.loads(html.unescape(m.group(1) or m.group(2)))
        except ValueError:
            continue
        for p in d.get("parts", []):
            if isinstance(p, dict) and "template" in p:
                t = p["template"]
                yield t["target"].get("wt", "").strip(), {k: v.get("wt", "").strip() for k, v in t["params"].items()}


def wiki_score(s):
    """'191/6 (48.1 overs)' / '5/216 (32 overs)' / '188 (46.5 overs)' -> runs, or None when absent/ambiguous."""
    s = s.strip()
    m = re.match(r"^(\d+)(?:/(\d+))?\b", s)
    if not m:
        return None
    a, b = int(m.group(1)), m.group(2)
    if b is None:
        return a
    b = int(b)
    if a > 10 and b <= 10:
        return a
    if b > 10 and a <= 10:
        return b          # Australian notation wickets/runs
    return None           # both <= 10 or both > 10: cannot tell which is the run total


def wiki_rows(fname, text):
    scope, fmt, lo, hi = WIKI_PAGES[fname]
    title = html.unescape(re.search(r"<title>(.*?) - Wikipedia</title>", text).group(1))
    good, incomplete, undated, rejected = [], [], [], []
    n = 0
    for name, p in wiki_templates(text):
        if "team1" not in p or "score1" not in p:
            continue
        n += 1
        raw_date = p.get("date", "")
        m = re.match(r"^(\d{1,2})(?:[–-]\d{1,2})?\s+([A-Z][a-z]+)(?:\s+(\d{4}))?$", raw_date)
        if not m or m.group(2) not in MONTHS:
            rejected.append((fname, n, "date not parsed: " + raw_date))
            continue
        day, mon, yr = int(m.group(1)), MONTHS[m.group(2)], m.group(3)
        if yr is None and lo[:4] == hi[:4]:
            yr = lo[:4]       # the article's infobox gives the tournament's dates, all inside one calendar year
        t = [TEAM_RE.match(p["team1"]), TEAM_RE.match(p["team2"])]
        ref = "wikipedia:%s#scorecard%d | date_as_written=%s | %s %s | %s %s | result=%s" % (
            title, n, raw_date, p["team1"], p.get("score1", ""), p["team2"], p.get("score2", ""),
            re.sub(r"\s+", " ", re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", p.get("result", ""))))
        if not (t[0] and t[1]) or t[0].group(1) not in CODES or t[1].group(1) not in CODES:
            rejected.append((fname, n, "not two national sides (warm-up or unknown code): %s v %s" % (p["team1"], p["team2"])))
            continue
        if yr is None:
            undated.append(dict(scope=scope, sport="Cricket", season=title, date="", home=CODES[t[0].group(1)],
                                away=CODES[t[1].group(1)], home_score="", away_score="", neutral="", stage="",
                                endpoint=fmt, source_id=WP, source_ref=ref))
            continue
        date = "%s-%02d-%02d" % (yr, mon, day)
        if not (lo <= date <= hi):
            rejected.append((fname, n, "outside the tournament dates of this scope: " + date))
            continue
        s1, s2 = wiki_score(p.get("score1", "")), wiki_score(p.get("score2", ""))
        res = p.get("result", "")
        if re.search(r"no result|abandon", res, re.I):
            ep = fmt + "_NO_RESULT"
        elif re.search(r"tied", res, re.I):
            ep = fmt + "_TIE"
        elif re.search(r"D/L|DLS|Duckworth", res, re.I):
            ep = fmt + "_DLS"
        else:
            ep = fmt
        row = dict(scope=scope, sport="Cricket", season=title, date=date, home=CODES[t[0].group(1)],
                   away=CODES[t[1].group(1)], home_score="" if s1 is None else s1,
                   away_score="" if s2 is None else s2, neutral="", stage="", endpoint=ep, source_id=WP,
                   source_ref=ref)
        (incomplete if (s1 is None or s2 is None) else good).append(row)
    return good, incomplete, undated, rejected


# ---------------------------------------------------------------- helpers
def write_rows(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def mkey(r):
    return (r["scope"], r["date"], frozenset((r["home"], r["away"])))


def scores(r):
    return {r["home"]: str(r["home_score"]), r["away"]: str(r["away_score"])}


def main():
    gaps = gap_years()
    rows, incomplete, ext = [], [], []
    by_scope_year = defaultdict(Counter)          # scope -> year -> matches in the original (whole window)
    first_last = {}                                # scope -> [first date, last date, event names]
    dec2011 = Counter()
    league2 = Counter()
    zf = zipfile.ZipFile(os.path.join(PRIV, "raw", CS, "all_json.zip"))
    names = sorted(n for n in zf.namelist() if n.endswith(".json"))
    archive_last = ""
    for n in names:
        j = json.loads(zf.read(n))
        info = j["info"]
        date = info["dates"][0]
        archive_last = max(archive_last, date)
        ev = (info.get("event") or {}).get("name", "")
        for scope in scopes_for(info):
            fl = first_last.setdefault(scope, [date, date, set()])   # all dates, even before the window
            fl[0], fl[1] = min(fl[0], date), max(fl[1], date)
            fl[2].add(ev)
        if not (WIN_LO <= date <= WIN_HI):
            continue
        if "2011-12-16" <= date <= "2011-12-31":
            dec2011[(info.get("team_type"), info.get("gender"), info.get("match_type"))] += 1
        if info.get("gender") == "male" and info.get("match_type") == "ODI" and "World Cup League 2" in ev:
            league2[date[:4]] += 1
        mid = n[:-5]
        for scope in scopes_for(info):
            by_scope_year[scope][date[:4]] += 1
            in_gap = date[:4] in gaps.get(scope, ())
            in_ext = scope in EVENT_SCOPES and date[:4] == "2026"
            if not (in_gap or in_ext):
                continue
            row = cs_row(scope, mid, j)
            if in_ext and not in_gap:
                if row["home_score"] != "" and row["away_score"] != "":
                    ext.append(row)
            elif row["home_score"] == "" or row["away_score"] == "":
                incomplete.append(row)
            else:
                rows.append(row)

    # Wikipedia
    undated, rejected, wiki_all = [], [], []
    wdir = os.path.join(PRIV, "raw", WP)
    for fname in sorted(WIKI_PAGES):
        with open(os.path.join(wdir, fname), encoding="utf-8") as f:
            g, inc, und, rej = wiki_rows(fname, f.read())
        scope = WIKI_PAGES[fname][0]
        for r in g:
            if r["date"][:4] in gaps.get(scope, ()):
                rows.append(r)
                wiki_all.append(r)
        incomplete += [r for r in inc if r["date"][:4] in gaps.get(scope, ())]
        undated += und
        rejected += rej

    key = lambda r: (r["scope"], r["date"], r["home"], r["away"], r["source_id"], r["source_ref"])
    rows.sort(key=key); incomplete.sort(key=key); ext.sort(key=key); undated.sort(key=key)
    write_rows(os.path.join(PRIV, "matches.csv"), rows)
    write_rows(os.path.join(PRIV, "incomplete.csv"), incomplete)
    write_rows(os.path.join(PRIV, "undated.csv"), undated)
    write_rows(os.path.join(PRIV, "extension_2026.csv"), ext)

    # coverage
    cov = defaultdict(list)
    for r in rows:
        cov[(r["scope"], r["date"][:4], r["source_id"])].append(r)
    with open(os.path.join(HERE, "coverage.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("scope,year,source_id,rows,first_date,last_date,endpoint_mix".split(","))
        for k in sorted(cov):
            rs = cov[k]
            mix = Counter(r["endpoint"] for r in rs)
            w.writerow([*k, len(rs), min(r["date"] for r in rs), max(r["date"] for r in rs),
                        " ".join("%s:%d" % kv for kv in sorted(mix.items()))])

    # ---- cross-check 1: every first-pass (workaround) row against the original, by date + teams + score
    conflicts = []
    orig = defaultdict(list)
    for r in rows + incomplete:
        if r["source_id"] == CS:
            orig[mkey(r)].append(r)
    xc = defaultdict(lambda: [0, 0, 0])            # (scope, first-pass source) -> compared, agree, disagree
    with open(FIRST, newline="", encoding="utf-8") as f:
        first = list(csv.DictReader(f))
    for r in first:
        k = (r["scope"], r["source_id"])
        xc[k][0] += 1
        cands = orig.get(mkey(r), [])
        if len(cands) == 1 and scores(cands[0]) == scores(r):
            xc[k][1] += 1
        else:
            xc[k][2] += 1
            why = "no match with the same date and teams in the original" if not cands else (
                "more than one original match on that date for these teams" if len(cands) > 1 else "score differs")
            conflicts.append([r["scope"], r["date"], r["home"], r["away"], r["source_id"], CS,
                              "%s-%s" % (r["home_score"], r["away_score"]),
                              ";".join("%s-%s" % (c["home_score"], c["away_score"]) for c in cands), why,
                              "NOT_RESOLVED"])
    with open(os.path.join(HERE, "crosscheck.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("scope,first_pass_source,original_source,compared,agree,disagree".split(","))
        for k in sorted(xc):
            w.writerow([k[0], k[1], CS, *xc[k]])

    # ---- cross-check 2: secondary (Wikipedia) against the original, every match both hold
    xs = defaultdict(lambda: [0, 0, 0, 0])         # (scope, year) -> compared, agree, disagree, wikipedia-only
    for r in wiki_all:
        k = (r["scope"], r["date"][:4])
        cands = [c for c in orig.get(mkey(r), []) if c["home_score"] != "" and c["away_score"] != ""]
        if not cands:
            # same teams in the original one day either side? (reserve days / local-date differences)
            near = [c for kk, cs in orig.items() if kk[0] == r["scope"] and kk[2] == mkey(r)[2]
                    for c in cs if abs(int(c["date"][8:]) - int(r["date"][8:])) == 1 and c["date"][:7] == r["date"][:7]]
            if near:
                xs[k][0] += 1; xs[k][2] += 1
                conflicts.append([r["scope"], r["date"], r["home"], r["away"], WP, CS,
                                  "%s-%s" % (r["home_score"], r["away_score"]),
                                  ";".join("%s %s-%s" % (c["date"], c["home_score"], c["away_score"]) for c in near),
                                  "date differs by one day", "NOT_RESOLVED"])
            else:
                xs[k][3] += 1
            continue
        xs[k][0] += 1
        if len(cands) == 1 and scores(cands[0]) == scores(r):
            xs[k][1] += 1
        else:
            xs[k][2] += 1
            conflicts.append([r["scope"], r["date"], r["home"], r["away"], WP, CS,
                              "%s:%s %s:%s" % (r["home"], r["home_score"], r["away"], r["away_score"]),
                              ";".join("%s:%s %s:%s" % (c["home"], c["home_score"], c["away"], c["away_score"])
                                       for c in cands), "score differs", "NOT_RESOLVED (no third source)"])
    with open(os.path.join(HERE, "crosscheck_secondary.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("scope,year,secondary_source,original_source,compared,agree,disagree,secondary_only_rows".split(","))
        for k in sorted(xs):
            w.writerow([k[0], k[1], WP, CS, *xs[k]])
    with open(os.path.join(HERE, "conflicts.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("scope,date,home,away,source_a,source_b,value_a,value_b,what_differs,resolution".split(","))
        w.writerows(sorted(conflicts))

    # ---- evidence: what the original holds for each cricket gap scope
    with open(os.path.join(HERE, "scope_evidence.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("scope,cricsheet_event_names,first_match_date_in_original,last_match_date_in_original,"
                   "matches_by_year_in_window".split(","))
        for scope in sorted(gaps):
            fl = first_last.get(scope)
            w.writerow([scope, " ; ".join(sorted(fl[2] - {""})) if fl and scope not in (
                            "Cricket/Men's ODI", "Cricket/Men's T20I", "Cricket/Women's ODI", "Cricket/Women's T20I")
                        else ("(all events of this format)" if fl else ""),
                        fl[0] if fl else "", fl[1] if fl else "",
                        " ".join("%s:%d" % kv for kv in sorted(by_scope_year[scope].items()))])

    # ---- still open after both passes
    filled = defaultdict(set)
    for r in rows:
        filled[r["scope"]].add(r["date"][:4])
    for r in first:
        filled[r["scope"]].add(r["date"][:4])
    arch = "Cricsheet all-matches archive (cricsheet.org, modified 16 Dec 2026, 23,621 matches)"
    WIKI_EDITIONS = "2004 2005-06 2006 2008 2012 2016 2018 2022 2024 2026"

    def reason(scope, yrs):
        fl = first_last.get(scope)
        if scope in CLUB.values():
            return ("COMPETITION_NOT_HELD_THAT_YEAR: the %s holds '%s' from %s onwards and nothing earlier "
                    "(matches by year: %s)" % (arch, " ; ".join(sorted(fl[2])), fl[0],
                                               " ".join("%s:%d" % kv for kv in sorted(by_scope_year[scope].items()))))
        if scope in ("Cricket/Men's ODI", "Cricket/Men's T20I", "Cricket/Women's ODI", "Cricket/Women's T20I"):
            extra = ("; Wikipedia 'International cricket in 2011-12' lists only Test matches for men on those dates"
                     if "Men" in scope else "")
            return ("NO_MATCH_IN_WINDOW_PART_OF_YEAR: only 16-31 Dec 2011 is inside the window and the %s holds no "
                    "match of this format on those dates (international matches it holds there: %s)%s%s" % (
                        arch, "; ".join("%s %s x%d" % (k[1], k[2], v) for k, v in sorted(dec2011.items())
                                        if k[0] == "international") or "none", extra,
                        "; Afghanistan men's matches are withheld by Cricsheet" if "Men" in scope else ""))
        if scope == "Cricket/ODI Tri-Series":
            if yrs == ["2011"]:
                return ("NO_MATCH_IN_WINDOW_PART_OF_YEAR: only 16-31 Dec 2011 is inside the window; no men's ODI on "
                        "those dates in the " + arch)
            return ("NO_EVENT_IN_ORIGINAL_SOURCE: the %s has no men's ODI event named tri-series / tri-nation / "
                    "triangular in these years (it has them in %s). Not mapped on purpose: ICC Cricket World Cup "
                    "League 2 three-team rounds (men's ODIs by year in Cricsheet: %s), which Wikipedia titles "
                    "'<host> Tri-Nation Series' but Cricsheet and the repository's own mapping treat as league "
                    "fixtures. A tri-series involving Afghanistan would be withheld by Cricsheet" % (
                        arch, " ".join(sorted(by_scope_year[scope])),
                        " ".join("%s:%d" % kv for kv in sorted(league2.items()))))
        if scope == "Cricket/Namibia T20I Tri-Series":
            return ("COMPETITION_NOT_HELD_THAT_YEAR: the %s has a men's T20I tri-series hosted by Namibia only in "
                    "%s; the 2013 'Twenty20 Quadrangular (in Namibia)' has four teams and bilateral tours of Namibia "
                    "are other scopes" % (arch, " ".join(sorted(by_scope_year[scope]))))
        if scope == "Cricket/Women's T20 Asia Cup":
            return ("COMPETITION_NOT_HELD_THAT_YEAR: Wikipedia 'Women's Asia Cup' lists editions %s (T20 format from "
                    "2012); the %s has Women's Asia Cup T20 matches only in %s" % (
                        WIKI_EDITIONS, arch, " ".join(sorted(by_scope_year[scope]))))
        return "NO_PERMITTED_SOURCE"

    open_total = 0
    with open(os.path.join(HERE, "still_open.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["scope", "years", "reason"])
        for scope in sorted(gaps):
            left = sorted(gaps[scope] - filled[scope])
            if scope == "Cricket/ODI Tri-Series":
                groups = [[y for y in left if y == "2011"], [y for y in left if y != "2011"]]
            else:
                groups = [left]
            for g in groups:
                if g:
                    open_total += len(g)
                    w.writerow([scope, " ".join(g), reason(scope, g)])

    # ---- checks
    out = []
    dup = Counter((r["scope"], r["date"], r["home"], r["away"], r["source_id"]) for r in rows)
    out.append("1 duplicates on (scope,date,home,away,source_id): %d" % sum(1 for v in dup.values() if v > 1))
    out.append("2 rows outside %s..%s: %d" % (WIN_LO, WIN_HI, sum(1 for r in rows if not WIN_LO <= r["date"] <= WIN_HI)))
    out.append("3 non-numeric or negative scores: %d" % sum(
        1 for r in rows if not (str(r["home_score"]).isdigit() and str(r["away_score"]).isdigit())))
    out.append("rows in matches.csv: %d (%s)" % (len(rows), dict(Counter(r["source_id"] for r in rows))))
    out.append("incomplete.csv rows: %d ; undated.csv rows: %d ; extension_2026.csv rows: %d" % (
        len(incomplete), len(undated), len(ext)))
    out.append("gap scope-years: %d ; filled after both passes: %d ; still open: %d" % (
        sum(len(v) for v in gaps.values()), sum(len(gaps[s] & filled[s]) for s in gaps), open_total))
    out.append("first-pass rows compared with the original: %d, agree %d, disagree %d" % tuple(
        sum(v[i] for v in xc.values()) for i in range(3)))
    out.append("secondary rows compared with the original: %d, agree %d, disagree %d, secondary-only %d" % tuple(
        sum(v[i] for v in xs.values()) for i in range(4)))
    out.append("last match date in the original archive: %s" % archive_last)
    out.append("wikipedia scorecards rejected (not admitted): %d" % len(rejected))
    out += ["   %s #%d %s" % x for x in rejected]
    with open(os.path.join(HERE, "checks.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
