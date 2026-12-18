#!/usr/bin/env python3
"""Checks quoted in NOTES.md.   Run:  python3 -I verify.py   (reads the private folder, writes nothing)

1. spec checks on matches.csv (duplicates, window, numeric scores)
2. Wikipedia game boxes: is the first-listed club the home club?  Tested with the venue column: a venue's home
   club is the club that appears there most often across all pages of that competition.
3. AIHL regular-season tables: Score column orientation tested against the page's own Home \\ Away grid.
"""
import collections, csv, glob, importlib.util, os, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("normalize", os.path.join(HERE, "normalize.py"))
N = importlib.util.module_from_spec(spec); spec.loader.exec_module(N)

rows = list(csv.DictReader(open(os.path.join(N.BASE, "matches.csv"), encoding="utf-8")))
keys = [(r["scope"], r["date"], r["home"], r["away"], r["source_id"]) for r in rows]
print("1. rows", len(rows), "| duplicate keys", len(keys) - len(set(keys)),
      "| outside window", sum(1 for r in rows if not (N.WIN_LO <= r["date"] <= N.WIN_HI)),
      "| bad scores", sum(1 for r in rows if not (r["home_score"].isdigit() and r["away_score"].isdigit())),
      "| year not in GAPS", sum(1 for r in rows if int(r["date"][:4]) not in N.GAPS[r["scope"]]))


def venue_test(label, pages):
    games = []
    for p in pages:
        if os.path.exists(N.wp(p)):
            for b in N.wiki_boxes(N.wp(p)):
                b["page"] = p
                games.append(b)
    cnt = collections.defaultdict(collections.Counter)
    for g in games:
        cnt[g["venue"]][g["team1"]] += 1
        cnt[g["venue"]][g["team2"]] += 1
    home = {}
    for v, c in cnt.items():
        mc = c.most_common(2)
        if v and (len(mc) == 1 or mc[0][1] > mc[1][1]):
            home[v] = mc[0][0]
    per = collections.defaultdict(collections.Counter)
    for g in games:
        h = home.get(g["venue"])
        per[g["page"]]["first_is_home" if h == g["team1"] else "second_is_home" if h == g["team2"] else "venue_undecided"] += 1
    for p in pages:
        if p in per:
            print("   ", label, p, dict(per[p]))


print("2. home side of Wikipedia boxes, by venue")
venue_test("AHL", ["%d_Calder_Cup_playoffs.html" % y for y in list(range(2012, 2020)) + [2021]])
venue_test("SHL", ["2011-12_Elitserien_season.html", "2012-13_Elitserien_season.html"] +
           ["%d-%02d_SHL_season.html" % (y - 1, y % 100) for y in range(2014, 2020)])
venue_test("HockeyAllsvenskan", ["%d-%02d_HockeyAllsvenskan_season.html" % (y - 1, y % 100) for y in range(2013, 2020)])

print("3. AIHL regular-season Score column v Home \\ Away grid")
import bs4
for y in range(2012, 2020):
    p = N.wp("%d_AIHL_season.html" % y)
    if not os.path.exists(p):
        continue
    soup = bs4.BeautifulSoup(open(p, encoding="utf-8"), "lxml")
    grid = collections.defaultdict(list)          # home club -> list of "h-a" strings in its row
    for t in soup.find_all("table", class_="wikitable"):
        trs = t.find_all("tr")
        if not N.txt(trs[0]).startswith("Home"):
            continue
        for tr in trs[1:]:
            c = [N.txt(x) for x in tr.find_all(["th", "td"])]
            for cell in c[1:]:
                m = N.SCORE.match(cell)
                if m:
                    grid[c[0]].append((int(m.group(1)), int(m.group(2))))
    if not grid:
        print("   ", y, "no grid on page")
        continue
    ok = rev = miss = 0
    for r in csv.DictReader(open(os.path.join(N.BASE, "extra_not_in_gaps.csv"), encoding="utf-8")):
        if r["season"] != str(y):
            continue
        sc = (int(r["home_score"]), int(r["away_score"]))
        g = grid.get(r["home"], [])
        if sc in g:
            ok += 1
        elif sc[::-1] in g:
            rev += 1
        else:
            miss += 1
    print("   ", y, "score found in home club's grid row:", ok, "| only reversed:", rev, "| not in grid:", miss)
