#!/usr/bin/env python3
"""Writes sources.csv, still_open.csv, coverage_assessment.csv and runs the final checks for agent soccer_leagues_r2.
Run after capture.py, normalize.py and crosscheck.py:  python3 -I finalize.py   (reads only; first-pass folders untouched)"""
import csv, os, collections, hashlib, re

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_leagues_r2")
RAW = os.path.join(PRIV, "raw")
FP = os.path.join(HERE, "..", "soccer_leagues")


def rd(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def wr(p, head, rows):
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(head); w.writerows(rows)


# ---------------- sources.csv (one line per downloaded file, from the capture receipts)
META = {"espn": ("ESPN site API (scoreboard JSON)", "TERMS_OF_SITE", "original",
                 "one file per league code and calendar year; no odds fields are read"),
        "rsssf": ("RSSSF (Rec.Sport.Soccer Statistics Foundation)", "RSSSF_COPYRIGHT_NOTICE: free use with acknowledgement of authors and RSSSF",
                  "original", "season page; year of each date comes from the page's season heading"),
        "wiki": ("Wikipedia (English)", "CC BY-SA 4.0", "secondary", "season article, football box templates only")}
src = []
for r in rd(os.path.join(RAW, "receipts.csv")):
    sid = r["file"].split("/")[0]
    if r["http_status"] != "200" or sid not in META:
        continue
    prov, lic, typ, note = META[sid]
    src.append([sid, prov, r["url"], "", r["file"], r["bytes"], r["sha256"], r["retrieved_utc"], lic, typ, note])
for fn in sorted(os.listdir(os.path.join(RAW, "robots"))):
    p = os.path.join(RAW, "robots", fn); b = open(p, "rb").read()
    src.append(["robots", fn[:-4], "https://%s/robots.txt" % fn[:-4], "", "robots/" + fn, len(b), hashlib.sha256(b).hexdigest(),
                "2026-12-17", "", "access_check", "robots.txt answer kept as received (see NOTES.md)"])
p = os.path.join(RAW, "espn_meta", "dropdown.json"); b = open(p, "rb").read()
src.append(["espn_meta", "ESPN site API", "https://site.api.espn.com/apis/site/v2/leagues/dropdown?sport=soccer&limit=1000", "",
            "espn_meta/dropdown.json", len(b), hashlib.sha256(b).hexdigest(), "2026-12-17", "TERMS_OF_SITE", "original",
            "league code list, used to see which scopes have an ESPN code"])
wr(os.path.join(HERE, "sources.csv"), ["source_id", "provider", "repo_or_url", "commit_or_tag", "file", "bytes", "sha256",
                                       "retrieved_utc", "licence", "source_type", "notes"], src)

# ---------------- coverage of both passes
gaps = {r["scope"]: r["missing_years"].split() for r in rd(os.path.join(HERE, "scope_gaps.csv"))}
c1, c2 = collections.defaultdict(dict), collections.defaultdict(dict)
for r in rd(os.path.join(FP, "coverage.csv")):
    c1[(r["scope"], r["year"])][r["source_id"]] = int(r["rows"])
for r in rd(os.path.join(HERE, "coverage.csv")):
    c2[(r["scope"], r["year"])][r["source_id"]] = (int(r["rows"]), r["first_date"], r["last_date"])
M = rd(os.path.join(PRIV, "matches.csv"))
X = rd(os.path.join(PRIV, "excluded.csv"))

# evidence for 16-31 Dec 2011: dated rows of the 2011 calendar year that the second-pass sources hold outside the window
ev2011 = collections.defaultdict(lambda: collections.defaultdict(list))
for r in X:
    if r["reason"] == "OUTSIDE_WINDOW" and r["date"][:4] == "2011":
        ev2011[r["scope"]][r["source_id"]].append(r["date"])
first2012 = collections.defaultdict(dict)
for r in M + X:
    if r["date"][:4] == "2012" and r["reason" if "reason" in r else "scope"] not in ("OTHER_COMPETITION_UNDER_LEAGUE_CODE",):
        k = first2012[r["scope"]]
        k[r["source_id"]] = min(k.get(r["source_id"], "9"), r["date"])

NOT_HELD = {
    "Soccer/Indian Super League": (("2011", "2012", "2013"), "first season started 12 Oct 2014 (RSSSF India 2014/15 page, section 'ISL 2014'; ESPN ind.1 has no event before 2015)"),
    "Soccer/Liga MX Femenil": (("2011", "2012", "2013", "2014", "2015", "2016"), "first tournament was Apertura 2017 (Wikipedia 2017-18 Liga MX Femenil season is the first season article; ESPN mex.w.1 has no event before 2026)"),
    "Soccer/MLS NEXT Pro": (tuple(str(y) for y in range(2011, 2022)), "first season was 2022 (Wikipedia 2022 MLS Next Pro season = inaugural season)"),
    "Soccer/NWSL": (("2011", "2012"), "first season was 2013 (ESPN usa.nwsl has no event before 2013)"),
}
SPECIAL = {
    ("Soccer/NWSL", "2020"): "COMPETITION_NOT_HELD_THAT_YEAR: 2020 regular season cancelled (COVID-19); ESPN usa.nwsl lists 108 fixtures for 2020, none with a final status; Wikipedia 2020 NWSL season confirms. The Challenge Cup and Fall Series are other competitions",
    ("Soccer/Bhutan Premier League", "2011"): "NO_DATED_ROWS_IN_WINDOW: RSSSF's first national-league season page starts 15 Dec 2012 (National League 2012/13); nothing for 16-31 Dec 2011",
}
TABLE_ONLY = {
    "Soccer/France Ligue 3": "SOURCE_HAS_NO_DATES: RSSSF France pages give only the final table of the 'National' section (third tier, renamed Ligue 3 in 2026); Wikipedia Championnat National articles checked (2018-19, 2024-25) have a results matrix without dates; no ESPN code",
    "Soccer/China League One": "SOURCE_HAS_NO_DATES: RSSSF China pages give dated League One results only for 2014 and 2015 (final table only in the other years, no page section in 2020); Wikipedia articles checked (2019, 2024) have a results matrix without dates; no ESPN code",
    "Soccer/Lithuania I Lyga": "SOURCE_HAS_NO_DATES: RSSSF Lithuania pages give dated I Lyga results only for 2022 and 2026 (final table only in the other years); Wikipedia 2023 article has no dated results; no ESPN code",
    "Soccer/Prva Liga Republike Srpske": "SOURCE_HAS_NO_DATES: RSSSF Bosnia pages give dated Prva Liga RS results only for 2011/12 (final tables only from 2012/13); Wikipedia 2018-19 article has no dated results; no ESPN code",
    "Soccer/Uzbekistan Pro Liga": "SOURCE_HAS_NO_DATES: RSSSF Uzbekistan pages give only final tables for Pro Liga 2018-2021; Wikipedia articles 2018-2021 hold no dated league results",
    "Soccer/Mexico Liga Premier Serie A": "SOURCE_HAS_NO_DATES: Wikipedia Serie A de Mexico season articles date only the play-off (liguilla) matches; articles for 2018-19, 2019-20, 2020-21 not found (404); no RSSSF section and no ESPN code for the third tier",
    "Soccer/UAE Pro League": "SOURCE_HAS_NO_DATES: RSSSF page for this season gives only the table; Wikipedia article has a results matrix without dates; no ESPN code",
    "Soccer/Chinese Super League": "SOURCE_HAS_NO_DATES: RSSSF China 2011 page gives only the table; ESPN chn.1 has no event before 2016",
    "Soccer/K League 1": "SOURCE_HAS_NO_DATES: RSSSF page for this season gives only the table; no ESPN code",
    "Soccer/Kazakhstan Premier League": "SOURCE_HAS_NO_DATES: RSSSF 2011 page gives only the table; no ESPN code",
    "Soccer/Uganda Premier League": "SOURCE_HAS_NO_DATES: RSSSF 2011/12 page gives only the table; no ESPN code",
    "Soccer/Egyptian Premier League": "SOURCE_HAS_NO_DATES: RSSSF page gives only tables; Wikipedia article has a results matrix without dates; no ESPN code",
}
NO_SOURCE = {
    "Soccer/Argentina Primera C Reserves": "NO_PERMITTED_SOURCE: RSSSF Argentina pages list first teams only (no reserve tables); no ESPN code (arg.1, arg.2, arg.3 are first-team leagues); Wikipedia Primera C article has no reserve results",
    "Soccer/Israel U19 Elite Division": "NO_PERMITTED_SOURCE: RSSSF Israel pages cover Ligat Ha'Al, cups and Liga Leumit only; no ESPN code; Wikipedia Israeli Noar Premier League article is a list of champions (season article 2025-26 not found)",
    "Soccer/Sikkim SFA A Division S-League": "NO_PERMITTED_SOURCE: RSSSF India pages hold only the Sikkim Governor's Gold Cup (another competition); no ESPN code; Wikipedia Sikkim Premier Division League article has no dated results",
}
open_rows, filled, partial_only = [], 0, 0
by_reason = collections.OrderedDict()
for scope, years in gaps.items():
    for y in years:
        if c1.get((scope, y)) or c2.get((scope, y)):
            filled += 1
            continue
        if (scope, y) in SPECIAL:
            reason = SPECIAL[(scope, y)]
        elif scope in NOT_HELD and y in NOT_HELD[scope][0]:
            reason = "COMPETITION_NOT_HELD_THAT_YEAR: " + NOT_HELD[scope][1]
        elif scope == "Soccer/Uzbekistan Pro Liga" and int(y) < 2018:
            reason = ("COMPETITION_NOT_HELD_UNDER_THIS_NAME: the second tier was the Birinchi Liga until 2017 and became the Pro Liga in 2018 "
                      "(RSSSF Uzbekistan pages); RSSSF gives only tables for it in any case")
        elif scope in NO_SOURCE:
            reason = NO_SOURCE[scope]
        elif y == "2011":
            e = ev2011.get(scope, {})
            if e:
                bits = []
                for sid, ds in sorted(e.items()):
                    before = [d for d in ds if d < "2011-12-16"]
                    nxt = first2012.get(scope, {}).get(sid, "")
                    bits.append(f"{sid} holds {len(ds)} dated 2011 matches, the last on {max(before) if before else 'n/a'}"
                                + (f", the next on {nxt}" if nxt and nxt < "9" else ""))
                reason = "NO_MATCH_16_31_DEC_2011: only 16-31 Dec 2011 is inside the window; " + "; ".join(bits)
            elif scope in TABLE_ONLY:
                reason = TABLE_ONLY[scope] + " (only 16-31 Dec 2011 is inside the window)"
            else:
                reason = ("NO_DATED_SOURCE_FOR_16_31_DEC_2011: no second-pass source has dated 2011 rows for this league "
                          "(first pass: its sources hold 2011 matches only before 16 Dec)")
        elif scope in TABLE_ONLY:
            reason = TABLE_ONLY[scope]
        else:
            reason = "NO_PERMITTED_SOURCE"
        by_reason.setdefault((scope, reason), []).append(y)
for (scope, reason), ys in by_reason.items():
    open_rows.append([scope, " ".join(ys), reason])
wr(os.path.join(HERE, "still_open.csv"), ["scope", "years", "reason"], open_rows)
n_open = sum(len(r[1].split()) for r in open_rows)

# ---------------- coverage_assessment.csv
rep = collections.defaultdict(list)
for r in rd(os.path.join(HERE, "rsssf_parse_report.csv")):
    rep[r["scope"]].append(r)
ass = []
for scope, years in gaps.items():
    for y in years:
        a = c1.get((scope, y), {}); b = c2.get((scope, y), {})
        if not a and not b:
            continue
        best1 = max(a.values()) if a else 0
        for sid, (n, fd, ld) in sorted(b.items()) or [("", (0, "", ""))]:
            if not sid:
                flag = "FIRST_PASS_ONLY"
            elif scope in ("Soccer/Liga MX Femenil", "Soccer/Mexico Liga Premier Serie A", "Soccer/MLS NEXT Pro") and sid == "wiki":
                flag = "PARTIAL_PLAYOFF_MATCHES_ONLY"
            elif y == "2011":
                flag = "16_31_DEC_ONLY"
            elif best1 and n < 0.97 * best1:
                flag = "FEWER_ROWS_THAN_FIRST_PASS_SOURCE"
            elif best1 and n > 1.03 * best1:
                flag = "MORE_ROWS_THAN_FIRST_PASS_SOURCE"
            elif best1:
                flag = "SAME_SIZE_AS_FIRST_PASS_SOURCE"
            else:
                flag = "NO_FIRST_PASS_ROWS_TO_COMPARE"
            ass.append([scope, y, sid, n, fd, ld, best1, ";".join(f"{k}={v}" for k, v in sorted(a.items())), flag])
wr(os.path.join(HERE, "coverage_assessment.csv"), ["scope", "year", "r2_source", "r2_rows", "r2_first_date", "r2_last_date",
                                                   "largest_first_pass_source_rows", "first_pass_rows_by_source", "flag"], ass)

# ---------------- checks
keys = collections.Counter((r["scope"], r["date"], r["home"], r["away"], r["source_id"]) for r in M)
assert max(keys.values()) == 1, "duplicate key"
assert all("2011-12-16" <= r["date"] <= "2026-12-15" for r in M)
assert all(r["home_score"].isdigit() and r["away_score"].isdigit() for r in M)
assert all(int(r["date"][:4]) in map(int, gaps[r["scope"]]) for r in M)
r2_sy = set((r["scope"], r["date"][:4]) for r in M)
new_sy = [k for k in r2_sy if not c1.get(k)]
tot = sum(len(v) for v in gaps.values())
print("rows", len(M), "| scope-years in GAPS", tot, "| filled after both passes", filled, "| still open", n_open,
      "| r2 scope-years", len(r2_sy), "| of which not filled by first pass", len(new_sy))
print("by source", dict(collections.Counter(r["source_id"] for r in M)))
print("checks passed: no duplicate key, dates in window, scores numeric, only gap years")
