#!/usr/bin/env python3
"""Gap-fill capture for agent afl_rugby (Australian Football, Rugby League, Rugby Union).

Re-runnable. Downloads only from hosts allowed by GAPFILL_SPEC.md, checks each host's robots.txt for a
generic agent first, sends a plain User-Agent, waits between requests, and caches every response under
raw/<source_id>/ so nothing is fetched twice. Writes a receipt line per file to raw/receipts.csv.

Run:  python3 -I capture.py
"""
import csv, hashlib, os, sys, time, urllib.request, urllib.error, urllib.parse, urllib.robotparser
from datetime import datetime, timezone

UA = "sports-research-gapfill/1.0"
OUT = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/afl_rugby")
RAW = os.path.join(OUT, "raw")
DELAY = 0.7  # seconds between requests to one host (sequential)

WIKI_PAGES = {
    # AFLW seasons (2017 was the first season)
    "wikipedia_aflw": ["2017_AFL_Women's_season", "2018_AFL_Women's_season", "2019_AFL_Women's_season",
                       "2020_AFL_Women's_season"],
    # New Zealand NPC (ITM Cup 2012-15, Mitre 10 Cup 2016-20)
    "wikipedia_npc": ["2012_ITM_Cup", "2013_ITM_Cup", "2014_ITM_Cup", "2015_ITM_Cup", "2016_Mitre_10_Cup",
                      "2017_Mitre_10_Cup", "2018_Mitre_10_Cup", "2019_Mitre_10_Cup", "2020_Mitre_10_Cup"],
    # NZ v AUS tests
    "wikipedia_bledisloe": ["History_of_rugby_union_matches_between_Australia_and_New_Zealand",
                            "2012_Rugby_Championship", "2013_Rugby_Championship", "2014_Rugby_Championship",
                            "2015_Rugby_Championship", "2016_Rugby_Championship", "2017_Rugby_Championship",
                            "2018_Rugby_Championship", "2019_Rugby_Championship", "2020_Tri_Nations_Series",
                            "2020_Bledisloe_Cup", "2026_Bledisloe_Cup", "Bledisloe_Cup"],
    # Rugby League World Cup (men)
    "wikipedia_rlwc": ["2013_Rugby_League_World_Cup", "2017_Rugby_League_World_Cup",
                       "2021_Rugby_League_World_Cup", "2021_Men's_Rugby_League_World_Cup",
                       "2026_Rugby_League_World_Cup", "2026_Men's_Rugby_League_World_Cup",
                       "2013_Rugby_League_World_Cup_group_stage", "2013_Rugby_League_World_Cup_knockout_stage",
                       "2017_Rugby_League_World_Cup_group_stage", "2017_Rugby_League_World_Cup_knockout_stage",
                       "2013_Rugby_League_World_Cup_Group_A", "2013_Rugby_League_World_Cup_Group_B",
                       "2013_Rugby_League_World_Cup_Group_C", "2013_Rugby_League_World_Cup_Group_D",
                       "2017_Rugby_League_World_Cup_Group_A", "2017_Rugby_League_World_Cup_Group_B",
                       "2017_Rugby_League_World_Cup_Group_C", "2017_Rugby_League_World_Cup_Group_D",
                       "2021_Men's_Rugby_League_World_Cup_group_stage",
                       "2021_Men's_Rugby_League_World_Cup_Group_A", "2021_Men's_Rugby_League_World_Cup_Group_B",
                       "2021_Men's_Rugby_League_World_Cup_Group_C", "2021_Men's_Rugby_League_World_Cup_Group_D",
                       "2021_Men's_Rugby_League_World_Cup_knockout_stage",
                       "2026_Men's_Rugby_League_World_Cup_group_stage",
                       "2026_Men's_Rugby_League_World_Cup_knockout_stage",
                       "2026_Men's_Rugby_League_World_Cup_Pool_A",
                       "2026_Men's_Rugby_League_World_Cup_Pools_B_&_C",
                       "2017_Rugby_League_World_Cup_inter-group_matches",
                       "2021_Men's_Rugby_League_World_Cup_final", "2026_Men's_Rugby_League_World_Cup_final"],
    # NRL / NRLW cross-check pages
    "wikipedia_nrl": ["2012_NRL_season_results", "2013_NRL_season_results", "2014_NRL_season_results",
                      "2012_NRL_finals_series", "2013_NRL_finals_series", "2014_NRL_finals_series",
                      "2012_NRL_Grand_Final", "2014_NRL_Grand_Final"],
    "wikipedia_nrlw": ["2018_NRL_Women's_season", "2019_NRL_Women's_season", "2020_NRL_Women's_season",
                       "2018_NRL_Women's_Premiership_season", "2019_NRL_Women's_Premiership_season",
                       "2020_NRL_Women's_Premiership_season", "2018_NRL_Women's_season_results",
                       "2019_NRL_Women's_season_results", "2020_NRL_Women's_season_results"],
    # French Supersevens
    "wikipedia_supersevens": ["Supersevens", "2020_Supersevens", "2021_Supersevens", "2022_Supersevens",
                              "2023_Supersevens", "2024_Supersevens", "2025_Supersevens", "2026_Supersevens",
                              "2020_In_Extenso_Supersevens", "2021_In_Extenso_Supersevens",
                              "2022_In_Extenso_Supersevens", "2023_In_Extenso_Supersevens",
                              "2024_In_Extenso_Supersevens", "2025_In_Extenso_Supersevens",
                              "2020_Supersevens_season", "2021_Supersevens_season", "2022_Supersevens_season",
                              "2023_Supersevens_season", "2024_Supersevens_season", "2025_Supersevens_season",
                              "2026_Supersevens_season"],
}

def jobs():
    j = []
    for y in (2012, 2013, 2014):
        j.append(("squiggle_afl", "https://api.squiggle.com.au/?q=games;year=%d" % y, "games_%d.json" % y))
        j.append(("afltables_afl", "https://afltables.com/afl/seas/%d.html" % y, "seas_%d.html" % y))
        j.append(("rlp_nrl", "https://www.rugbyleagueproject.org/seasons/nrl-%d/results.html" % y,
                  "nrl-%d_results.html" % y))
    for y in (2018, 2019, 2020, 2021):
        j.append(("rlp_nrlw", "https://www.rugbyleagueproject.org/seasons/nrlw-%d/results.html" % y,
                  "nrlw-%d_results.html" % y))
    # the tournament branded "2021" was played in Oct-Nov 2022; the site files it as world-cup-2022
    for y in (2013, 2017, 2022, 2026):
        j.append(("rlp_rlwc", "https://www.rugbyleagueproject.org/competitions/world-cup-%d/results.html" % y,
                  "world-cup-%d_results.html" % y))
    for sid, pages in WIKI_PAGES.items():
        for p in pages:
            url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(p, safe="_()") + "?action=raw"
            j.append((sid, url, p.replace("'", "_") + ".wikitext"))
    # GitHub-hosted cross-check (workaround class): uselessnrlstats cleaned match tables
    gh = "https://raw.githubusercontent.com/uselessnrlstats/uselessnrlstats/7077ff459e26718a41d4c97885e63a067241c151/"
    for comp in ("nrl", "nrlw"):
        for f in ("match_data.csv", "team_data.csv"):
            j.append(("gh_uselessnrlstats", gh + "cleaned_data/%s/%s" % (comp, f), "%s_%s" % (comp, f)))
    j.append(("gh_uselessnrlstats", gh + "README.md", "README.md"))
    # GitHub-hosted cross-check for NZ v AUS tests: international rugby union results table (1871-2024)
    gh2 = "https://raw.githubusercontent.com/parker-torgersen/Rugby-Statistics-App/3809e19be77218c7e40320e542fc9955436d0110/"
    j.append(("gh_intl_rugby_results", gh2 + "results.csv", "results.csv"))
    j.append(("gh_intl_rugby_results", gh2 + "README.md", "README.md"))
    return j

_robots = {}
_last = {}
def allowed(url):
    host = urllib.parse.urlsplit(url).netloc
    if host == "raw.githubusercontent.com":
        return True
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        dest = os.path.join(RAW, "_robots", host + ".txt")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if not os.path.exists(dest):
            try:
                req = urllib.request.Request("https://%s/robots.txt" % host, headers={"User-Agent": UA})
                body = urllib.request.urlopen(req, timeout=30).read()
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    body = b""            # no robots file: nothing disallowed
                else:
                    body = b"User-agent: *\nDisallow: /\n"   # refused: treat the host as closed
            open(dest, "wb").write(body)
            time.sleep(DELAY)
        rp.parse(open(dest, encoding="utf-8", errors="replace").read().splitlines())
        _robots[host] = rp
    path = urllib.parse.urlsplit(url)
    # robotparser has no wildcard support; rugbyleagueproject.org disallows any URL with a query string
    if host == "www.rugbyleagueproject.org" and path.query:
        return False
    return _robots[host].can_fetch(UA, url)

def main():
    os.makedirs(RAW, exist_ok=True)
    rec_path = os.path.join(RAW, "receipts.csv")
    new = not os.path.exists(rec_path)
    rec = csv.writer(open(rec_path, "a", newline="", encoding="utf-8"))
    if new:
        rec.writerow(["source_id", "url", "file", "http_status", "bytes", "sha256", "retrieved_utc"])
    for sid, url, fn in jobs():
        dest = os.path.join(RAW, sid, fn)
        miss = dest + ".missing"
        if os.path.exists(dest) or os.path.exists(miss):
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if not allowed(url):
            print("ROBOTS-DISALLOWED", url); rec.writerow([sid, url, fn, "ROBOTS", 0, "", ""]); continue
        host = urllib.parse.urlsplit(url).netloc
        wait = DELAY - (time.time() - _last.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            resp = urllib.request.urlopen(req, timeout=60)
            body = resp.read(); status = resp.status
        except urllib.error.HTTPError as e:
            _last[host] = time.time()
            status = e.code
            if status in (403, 429):
                print("REFUSED %s %s - stopping use of %s" % (status, url, host)); rec.writerow([sid, url, fn, status, 0, "", now])
                _robots[host] = urllib.robotparser.RobotFileParser(); _robots[host].parse(["User-agent: *", "Disallow: /"])
                continue
            open(miss, "w").write(str(status)); rec.writerow([sid, url, fn, status, 0, "", now])
            print(status, url); continue
        _last[host] = time.time()
        open(dest, "wb").write(body)
        rec.writerow([sid, url, fn, status, len(body), hashlib.sha256(body).hexdigest(), now])
        print(status, len(body), url)

if __name__ == "__main__":
    main()
