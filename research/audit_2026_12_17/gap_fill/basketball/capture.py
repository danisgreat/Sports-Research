"""Download the basketball gap-fill sources (GitHub-hosted only) and write receipts.

Run: python3 -I capture.py            (re-runnable; files already present are re-hashed, not re-fetched)
     python3 -I capture.py --refetch  (download everything again)
Writes raw files to ~/sports_private_data/audit_20261217/gap_fill/basketball/raw/<source_id>/
and the receipt table sources.csv next to this script.
Only github.com / raw.githubusercontent.com are contacted (release assets redirect to
release-assets.githubusercontent.com). No other host is used.
"""
import csv
import hashlib
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = Path.home() / "sports_private_data/audit_20261217/gap_fill/basketball/raw"
RAWHOST = "https://raw.githubusercontent.com"

SDV = "CC-BY-4.0 (LICENSE.md)"
NBA_REF = "c8a16a59d0129d7f8eb767c48ac16d9cfa884c9c"
MBB_REF = "268728022143f2dd3eb7e3ca94357421eaf2834e"
WNBA_REF = "b884923233858e03d36c6658839c6b2ca50fc96c"
WBB_REF = "HEAD"

SOURCES = []  # (source_id, provider, repo, ref, path, licence, source_type, notes)


def add(source_id, provider, repo, ref, paths, licence, source_type, notes):
    for p in paths:
        SOURCES.append((source_id, provider, repo, ref, p, licence, source_type, notes))


add("sdv_espn_nba", "sportsdataverse (ESPN scoreboard scrape)", "sportsdataverse/hoopR-nba-data", NBA_REF,
    [f"nba/schedules/parquet/nba_schedule_{y}.parquet" for y in range(2012, 2028)], SDV, "workaround",
    "ESPN NBA schedule, one row per game; season_type 1=preseason; notes_headline flags NBA Cup")
add("sdv_espn_mbb", "sportsdataverse (ESPN scoreboard scrape)", "sportsdataverse/hoopR-mbb-data", MBB_REF,
    [f"mbb/schedules/parquet/mbb_schedule_{y}.parquet" for y in range(2012, 2021)], SDV, "workaround",
    "ESPN men's college basketball schedule, one row per game")
add("sdv_espn_wnba", "sportsdataverse (ESPN scoreboard scrape)", "sportsdataverse/wehoop-wnba-data", WNBA_REF,
    [f"wnba/schedules/parquet/wnba_schedule_{y}.parquet" for y in range(2012, 2021)], SDV, "workaround",
    "ESPN WNBA schedule, one row per game")
add("nblr_results", "JaseZiv/nblr_data (NBL Australia API scrape)", "JaseZiv/nblr_data", "release:match_results",
    ["results_wide.csv"], "NONE_STATED", "workaround", "NBL (Australia) match results 1979-, one row per match")
add("euroleaguer_results", "JaseZiv/euroleagueR_data (EuroLeague API scrape)", "JaseZiv/euroleagueR_data",
    "release:match_results", ["euroleague_match_results.rds"], "NONE_STATED", "workaround",
    "EuroLeague match results 2000-01 to 2024-25, one row per game")
add("plusminus_il", "noamt6/Basketball-Analytics (basket.co.il scrape)", "noamt6/Basketball-Analytics",
    "e8dc19e3d5ba51f25b5688eabd66cd80caf52b4d",
    [f"games/{y}-{y + 1}/index.json" for y in range(2016, 2026)] + ["data.json"], "NONE_STATED", "workaround",
    "Israeli Basketball Super League game index per season (regular season and playoffs); data.json gives team id -> name")
add("krepsinis_lkl", "tomlebedev-cloud/krepsinis (lkl.lt scrape)", "tomlebedev-cloud/krepsinis",
    "63b9b9d259c3fe4dc548d8c3405ef359b3a86409", ["lkl/js/data.js"], "NONE_STATED", "workaround",
    "LKL 2026-27 season games; file also holds model predictions, which the normaliser does not read")
add("wwc2026_viewer", "ismayc/fiba-womens-world-cup-viewer (FIBA schedule + ESPN scores)", "ismayc/fiba-womens-world-cup-viewer",
    "407728fbcb268d304f22dd1d4ce8727c936567e3", ["src/data/games.js"], "MIT", "workaround",
    "All 36 games of the FIBA Women's Basketball World Cup 2026 (Berlin)")
add("francaises_europe", "eliottcaillotTaille6/francaises-europe-2026 (fiba.basketball scrape)",
    "eliottcaillotTaille6/francaises-europe-2026", "f8f42b8141ad81473d26b5d17b898b97204e09b8", ["data/games.json"],
    "NONE_STATED", "workaround",
    "EuroLeague Women / EuroCup Women 2026-27 games that had a French player on the roster only (partial by design)")
add("vass_wnbl", "vass1138/wnbl (wnbl.basketball scrape)", "vass1138/wnbl", "83052c324e6ddf77d3b5047a7cbc4d17aa3f6a26",
    ["data/results2020.csv"], "MIT", "workaround", "WNBL 2020 hub season results with local tip-off time")
add("wnblr", "jacquietran/wnblr (WNBL FIBA LiveStats scrape)", "jacquietran/wnblr", "d49169ffdf0a95a613ea847f35a9f6602dd83f73",
    [f"data-raw/team_box_scores_{y}.csv" for y in range(2014, 2021)], "MIT", "workaround",
    "WNBL team box scores 2014-2020; NO game date in the files, so used only for undated.csv and to cross-check 2020 scores")
add("octonion", "octonion/basketball (euroleague.net / eurocupbasketball.com scrape)", "octonion/basketball",
    "2225e086247f19415316dc07bf75287467f32eb7",
    ["eurocup/csv/games_2002-2013.csv", "eurocup/csv/games_2014.csv", "eurocup/csv/games_2015.csv",
     "euroleague/csv/games_2000-2013.csv", "euroleague/csv/games_2014.csv", "euroleague/csv/games_2015.csv"],
    "MIT", "workaround",
    "Team-game rows for EuroLeague/EuroCup to 2015-16; NO game date, so used only for undated.csv and to cross-check EuroLeague scores")
# --- more sources above ---


def url_for(repo, ref, path):
    if ref.startswith("release:"):
        return f"https://github.com/{repo}/releases/download/{ref.split(':', 1)[1]}/{path}"
    return f"{RAWHOST}/{repo}/{ref}/{path}"


def fetch(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    r = subprocess.run(["curl", "-sS", "-L", "--fail", "--retry", "3", "--max-time", "600", "-o", str(tmp), url],
                       capture_output=True, text=True)
    if r.returncode != 0:
        tmp.unlink(missing_ok=True)
        return r.stderr.strip()[:200] or f"curl exit {r.returncode}"
    tmp.replace(dest)
    return ""


def main():
    refetch = "--refetch" in sys.argv
    old = {}
    receipts = HERE / "sources.csv"
    if receipts.exists():
        for row in csv.DictReader(receipts.open(encoding="utf-8")):
            old[(row["source_id"], row["file"])] = row
    rows = []
    for source_id, provider, repo, ref, path, licence, source_type, notes in SOURCES:
        dest = RAW / source_id / path.replace("/", "__")
        err = ""
        fetched = False
        if refetch or not dest.exists():
            err = fetch(url_for(repo, ref, path), dest)
            fetched = not err
        if err:
            print("FAILED", source_id, path, err)
            rows.append([source_id, provider, repo, ref, path, "", "", "", licence, source_type, f"DOWNLOAD_FAILED: {err}"])
            continue
        data = dest.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        prev = old.get((source_id, path))
        if fetched or not prev or prev["sha256"] != digest:
            stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        else:
            stamp = prev["retrieved_utc"]
        rows.append([source_id, provider, repo, ref, path, len(data), digest, stamp, licence, source_type, notes])
    with receipts.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("source_id,provider,repo_or_url,commit_or_tag,file,bytes,sha256,retrieved_utc,licence,source_type,notes".split(","))
        w.writerows(rows)
    print(f"{len(rows)} files listed, {sum(1 for r in rows if r[6])} present")


if __name__ == "__main__":
    main()
