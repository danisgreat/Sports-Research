#!/usr/bin/env python3
"""Re-runnable capture for the soccer_leagues gap fill (17 Dec 2026).
Only github.com / raw.githubusercontent.com / codeload.github.com / release-asset hosts are contacted.
Raw files go to ~/sports_private_data/audit_20261217/gap_fill/soccer_leagues/raw/<source_id>/ untouched.
A receipt line per file is written to raw/receipts.csv (bytes, sha256, UTC time, url).
Run:  python3 capture.py [source_id ...]
"""
import csv, hashlib, os, subprocess, sys, time

PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_leagues")
RAW = os.path.join(PRIV, "raw")

# source_id -> list of (url, relative file name)
PINS = {
    "schochastics": "6ba5e7e8f8657b6ccdeb0e89778765423f8d5aaf",
    "of_json": "254520874b77d916d77ce64888e7889963b4efc6",
    "of_world": "93418aaeb775b5c038a92c7c234bf4672de69c32",
    "of_europe": "63df627f3c87ce71708f016522ea236cf74332c3",
    "of_southamerica": "f51b2dcf5e0fab9f0abd5206ab8c24a413e67277",
    "engsoccerdata": "872c5c354161ace8408f3091b758c6af4cccca94",
}
WF_COUNTRIES = ["ARG", "BEL", "BRA", "CHN", "CZE", "DEN", "ENG", "ESP", "FRA", "GER", "IND", "ITA",
                "JPN", "KOR", "KSA", "MEX", "NED", "SWE", "USA", "VEN"]
SOURCES = {
    "schochastics": [
        ("https://raw.githubusercontent.com/schochastics/football-data/%s/data/results/games.parquet" % PINS["schochastics"], "games.parquet"),
        ("https://raw.githubusercontent.com/schochastics/football-data/%s/README.md" % PINS["schochastics"], "README.md"),
    ],
    "engsoccerdata": [("https://raw.githubusercontent.com/jalapic/engsoccerdata/%s/data-raw/%s.csv" % (PINS["engsoccerdata"], f), f + ".csv")
                      for f in ["england", "germany2", "belgium", "holland", "france", "italy", "spain", "mls"]]
                     + [("https://raw.githubusercontent.com/jalapic/engsoccerdata/%s/DESCRIPTION" % PINS["engsoccerdata"], "DESCRIPTION")],
    # 2026 NWSL results file of a fan pick'em site (its script reads the ESPN scoreboard API)
    "nwslfan_espn": [("https://raw.githubusercontent.com/nwslfan/nwslfan.github.io/514ed705c6a16a129612e60515ed49d7b036ed55/" + f, f.replace("/", "_"))
                     for f in ["results.json", "scripts/fetch-results.js", "README.md"]],
    # release assets are not versioned: the receipt sha256 is the only pin
    "wfr_fbref": [("https://github.com/JaseZiv/worldfootballR_data/releases/download/match_results/%s_match_results.rds" % c,
                   "%s_match_results.rds" % c) for c in WF_COUNTRIES],
}
EXTRA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "capture_extra.csv")
if os.path.exists(EXTRA):  # source_id,url,file  (added as more sources were found)
    for r in csv.DictReader(open(EXTRA, encoding="utf-8")):
        SOURCES.setdefault(r["source_id"], []).append((r["url"], r["file"]))

# codeload/archive tarballs are refused by the proxy (HTTP 403), so whole-repo sources are fetched with git
# at a pinned commit into raw/<source_id>/unpacked (the .git folder is removed afterwards).
GIT_SOURCES = {
    "of_json": ("https://github.com/openfootball/football.json", PINS["of_json"]),
    "of_world": ("https://github.com/openfootball/world", PINS["of_world"]),
    "of_europe": ("https://github.com/openfootball/europe", PINS["of_europe"]),
    "of_southamerica": ("https://github.com/openfootball/south-america", PINS["of_southamerica"]),
    # third-party mirror of football-data.co.uk (contains betting odds columns: dropped by normalize.py)
    "fdcouk_mirror": ("https://github.com/huhao930422-debug/football-odds-mirror", "60b83bfd11463d9b7ddc61613f61d367291536a5"),
    # daily compilation of free providers, 2026/27 season files (non-commercial terms, see NOTES.md)
    "open_matchday": ("https://github.com/oladeeayo/open-matchday", "5645b9847950fceee03a9723eb56e0614905aec9"),
    # Swedish leagues 2011-2025 collected from Transfermarkt matchday pages (CC BY 4.0)
    "swe_tm": ("https://github.com/Mongosaurusrex/swedish-football-dataset", "9e6b8b480bf7a9afb3ff011581f8c9f379a8d334"),
}
EXTRA_GIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "capture_extra_git.csv")
if os.path.exists(EXTRA_GIT):  # source_id,repo_url,commit
    for r in csv.DictReader(open(EXTRA_GIT, encoding="utf-8")):
        GIT_SOURCES[r["source_id"]] = (r["repo_url"], r["commit"])

ALLOWED = ("https://github.com/", "https://raw.githubusercontent.com/", "https://codeload.github.com/")


def fetch(url, dest):
    assert url.startswith(ALLOWED), url
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    r = subprocess.run(["curl", "-sSL", "--fail", "--retry", "3", "-m", "600", "-o", tmp, url])
    if r.returncode != 0:
        if os.path.exists(tmp):
            os.remove(tmp)
        return False
    os.replace(tmp, dest)
    return True


def main():
    want = sys.argv[1:] or (list(SOURCES) + list(GIT_SOURCES))
    os.makedirs(RAW, exist_ok=True)
    rec = os.path.join(RAW, "receipts.csv")
    new = not os.path.exists(rec)
    with open(rec, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["source_id", "file", "bytes", "sha256", "retrieved_utc", "url", "status"])
        for sid in want:
            if sid in GIT_SOURCES:
                url, sha = GIT_SOURCES[sid]
                assert url.startswith("https://github.com/")
                out = os.path.join(RAW, sid, "unpacked")
                subprocess.run(["rm", "-rf", out], check=True)
                os.makedirs(out)
                ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                try:
                    for cmd in (["git", "init", "-q"], ["git", "fetch", "-q", "--depth", "1", url, sha],
                                ["git", "checkout", "-q", "FETCH_HEAD"]):
                        subprocess.run(cmd, cwd=out, check=True)
                    subprocess.run(["rm", "-rf", os.path.join(out, ".git")], check=True)
                    n = sum(len(f) for _, _, f in os.walk(out))
                    w.writerow([sid, "git checkout (%d files)" % n, "", "commit:" + sha, ts, url, "OK"])
                except subprocess.CalledProcessError:
                    w.writerow([sid, "git checkout", "", "commit:" + sha, ts, url, "FAILED"])
                    print("FAILED", url)
                fh.flush()
            for url, name in SOURCES.get(sid, []):
                dest = os.path.join(RAW, sid, name)
                ok = fetch(url, dest)
                ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                if ok:
                    b = open(dest, "rb").read()
                    w.writerow([sid, name, len(b), hashlib.sha256(b).hexdigest(), ts, url, "OK"])
                else:
                    w.writerow([sid, name, "", "", ts, url, "FAILED"])
                    print("FAILED", url)
                fh.flush()


if __name__ == "__main__":
    main()
