#!/usr/bin/env python3
"""capture.py - soccer_cups_intl gap fill (17 Dec 2026).

Downloads the raw public files used by normalize.py into the private folder
and writes sources.csv (one receipt row per file) next to this script.
Only github.com / raw.githubusercontent.com (and the release-asset redirect
host) are contacted, through `git ls-remote` and `curl`.  Re-runnable: files
are re-downloaded and receipts rewritten.  Commits are pinned (PIN) so a
re-run fetches the same bytes; release assets are mutable, so their sha256 is
the receipt.

Usage: python3 -I capture.py [--head]   (--head = use current HEAD, not PIN)
"""
import csv, datetime, hashlib, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_cups_intl")
RAW = os.path.join(PRIV, "raw")

# commit pins resolved with `git ls-remote <repo> HEAD` on 2026-12-17
PIN = {
    "openfootball/south-america": "f51b2dcf5e0fab9f0abd5206ab8c24a413e67277",
    "openfootball/england": "6e4993ec11ef5f5951ad0d6406f2c98eafa57c34",
    "openfootball/italy": "a2397b0ffd9cbbb609c77950f9e496de28f4db99",
    "openfootball/europe": "63df627f3c87ce71708f016522ea236cf74332c3",
    "openfootball/world": "93418aaeb775b5c038a92c7c234bf4672de69c32",
    "openfootball/champions-league": "abfaeddc2ee3d14f99ecc163c9ddb46cb4d67cef",
    "schochastics/football-data": "6ba5e7e8f8657b6ccdeb0e89778765423f8d5aaf",
    "jalapic/engsoccerdata": "872c5c354161ace8408f3091b758c6af4cccca94",
    "martj42/international_results": "ca84241bb3eed854a1956a2fab442fe4daad40dd",
    "JaseZiv/worldfootballR_data": "2df143967509ff45584e261a2a033687346d654b",
}

def seasons(a, b):
    return ["%d-%02d" % (y, (y + 1) % 100) for y in range(a, b + 1)]

# source_id -> (provider, repo, licence, source_type, notes, [files])
SOURCES = [
    ("openfootball_south_america", "openfootball (community-maintained open data)", "openfootball/south-america",
     "CC0-1.0", "original", "Copa Libertadores football.txt files; scores give FT, a.e.t. and pens separately",
     ["LICENSE.md"] + ["copa-libertadores/%d_copal.txt" % y for y in range(2012, 2020)]),
    ("openfootball_england", "openfootball (community-maintained open data)", "openfootball/england",
     "CC0-1.0", "original", "EFL Cup football.txt files 2018-19..2024-25",
     ["LICENSE.md"] + ["%s/eflcup.txt" % s for s in seasons(2018, 2024)]),
    ("openfootball_italy", "openfootball (community-maintained open data)", "openfootball/italy",
     "CC0-1.0", "original", "Coppa Italia football.txt files 2020-21..2024-25",
     ["LICENSE.md"] + ["%s/cup.txt" % s for s in seasons(2020, 2024)]),
    ("openfootball_europe", "openfootball (community-maintained open data)", "openfootball/europe",
     "CC0-1.0", "original", "Czech and Danish cup 2024-25",
     ["LICENSE.md", "czech-republic/2024-25_czcup.txt", "denmark/2024-25_dkcup.txt"]),
    ("openfootball_world", "openfootball (community-maintained open data)", "openfootball/world",
     "CC0-1.0", "original", "Israel State Cup 2024-25",
     ["LICENSE.md", "middle-east/israel/2024-25_ilcup.txt"]),
    ("openfootball_champions_league", "openfootball (community-maintained open data)", "openfootball/champions-league",
     "CC0-1.0", "original", "REFERENCE ONLY (no rows in matches.csv): proper-stage calendars and the 2024-25 qualifying "
     "files used to test the qualifying/proper date split applied to schochastics rows",
     ["LICENSE.md"] + ["%s/el.txt" % s for s in seasons(2020, 2024)] + ["%s/conf.txt" % s for s in seasons(2021, 2024)]
     + ["2024-25/elq.txt", "2024-25/confq.txt", "2025-26/elq.txt", "2025-26/confq.txt"]),
    ("schochastics_football_data", "David Schoch (schochastics), worldclubratings.com", "schochastics/football-data",
     "ODC-BY-1.0", "original", "games.parquet: club results; international club cups used here. Scores exclude "
     "shoot-outs; full_time flag F/E/P. No stage or season columns.",
     ["README.md", "data/results/games.parquet"]),
    ("engsoccerdata", "James Curley (jalapic), engsoccerdata R package", "jalapic/engsoccerdata",
     "GPL (>= 2)", "original", "League Cup results to 2018-19; aet/pens columns are empty for the window",
     ["DESCRIPTION", "data-raw/leaguecup.csv"]),
    ("martj42_international_results", "Mart Juerisoo (martj42)", "martj42/international_results",
     "CC0-1.0", "original", "EVIDENCE ONLY (no rows in matches.csv): used to confirm which ASEAN Cup / UEFA Nations "
     "League gap years had no matches",
     ["LICENSE", "results.csv"]),
    ("worldfootballr_fbref", "JaseZiv/worldfootballR_data (third-party scrape of fbref.com)", "JaseZiv/worldfootballR_data",
     "NONE_STATED", "workaround", "repo README (archived project) states no licence and does not forbid reuse; "
     "upstream is fbref.com. xG, attendance, referee columns are not carried into matches.csv",
     ["README.md"]),
]
# release assets (tag match_results_cups) of JaseZiv/worldfootballR_data
RELEASE_TAG = "match_results_cups"
RELEASE_FILES = ["coppa_italia", "efl_cup", "copa_libertadores_de_america", "uefa_europa_league",
                 "uefa_conference_league", "uefa_europa_conference_league"]


def curl(url, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    r = subprocess.run(["curl", "-sSL", "--fail", "--retry", "4", "--retry-delay", "3", "-o", dest, url])
    if r.returncode != 0:
        raise SystemExit("download failed: %s" % url)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    use_head = "--head" in sys.argv
    rows = []
    for sid, prov, repo, lic, stype, notes, files in SOURCES:
        commit = PIN[repo]
        if use_head:
            out = subprocess.run(["git", "ls-remote", "https://github.com/%s" % repo, "HEAD"],
                                 capture_output=True, text=True).stdout
            commit = out.split()[0]
        for f in files:
            dest = os.path.join(RAW, sid, f)
            curl("https://raw.githubusercontent.com/%s/%s/%s" % (repo, commit, f), dest)
            rows.append([sid, prov, "https://github.com/%s" % repo, commit, f, os.path.getsize(dest), sha(dest),
                         datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), lic, stype, notes])
    sid = "worldfootballr_fbref"
    meta = [s for s in SOURCES if s[0] == sid][0]
    for name in RELEASE_FILES:
        f = "%s_match_results.rds" % name
        dest = os.path.join(RAW, sid, f)
        curl("https://github.com/JaseZiv/worldfootballR_data/releases/download/%s/%s" % (RELEASE_TAG, f), dest)
        rows.append([sid, meta[1], "https://github.com/JaseZiv/worldfootballR_data/releases/tag/" + RELEASE_TAG,
                     "release:" + RELEASE_TAG, f, os.path.getsize(dest), sha(dest),
                     datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), meta[3], meta[4],
                     "release asset (mutable; sha256 is the receipt). " + meta[5]])
    hdr = ["source_id", "provider", "repo_or_url", "commit_or_tag", "file", "bytes", "sha256", "retrieved_utc",
           "licence", "source_type", "notes"]
    for path in (os.path.join(HERE, "sources.csv"), os.path.join(PRIV, "receipts.csv")):
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(hdr)
            w.writerows(rows)
    print("captured %d files -> %s" % (len(rows), RAW))


if __name__ == "__main__":
    main()
