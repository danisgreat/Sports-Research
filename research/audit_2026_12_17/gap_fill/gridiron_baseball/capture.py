"""Download the public GitHub-hosted files used for the American football and baseball gap fill.

Run: python3 -I capture.py            (re-runnable; files already present are re-hashed, not re-fetched)
Only github.com / raw.githubusercontent.com / release-asset hosts are contacted (git and curl).
Raw files go to ~/sports_private_data/audit_20261217/gap_fill/gridiron_baseball/raw/<source_id>/ and one
receipt line per file is written to sources.csv next to this script.
"""
import csv
import hashlib
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = Path.home() / "sports_private_data/audit_20261217/gap_fill/gridiron_baseball/raw"
Y = range

# source_id, provider, repo, licence, source_type, notes, list of path prefixes or exact files (git tree)
GIT = [
    ("cfbd_sched", "sportsdataverse cfbfastR-data (CollegeFootballData schedules)", "sportsdataverse/cfbfastR-data",
     "CC-BY-4.0 (LICENSE)", "workaround",
     "CFBD game list per season; start_date is a UTC timestamp; home/away_division fbs|fcs|ii|iii; odds-free file",
     [f"schedules/csv/cfb_schedules_{y}.csv" for y in Y(2011, 2027)]),
    ("espn_cfb_sched", "sportsdataverse cfbfastR-cfb-data (schedule table, ESPN ids)", "sportsdataverse/cfbfastR-cfb-data",
     "CC-BY-4.0 (LICENSE)", "workaround",
     "second college schedule table incl. postseason and notes; start_date UTC timestamp",
     [f"cfb/cfb_schedules/parquet/cfb_schedules_{y}.parquet" for y in Y(2011, 2027)]),
    ("ngs_sched", "sportsdataverse nfl-ngs-data (NFL Next Gen Stats schedule)", "sportsdataverse/nfl-ngs-data",
     "CC-BY-4.0 (LICENSE)", "workaround",
     "NFL schedule with season_type PRE/REG/POST/PRO; game_date MM/DD/YYYY US local; phase FINAL or FINAL_OVERTIME",
     [f"ngs/schedules/csv/ngs_schedule_{y}.csv" for y in Y(2011, 2025)]),
    ("cq_cfl", "CoderQuan2 betmodel-v5 cache (CFL results, upstream provider not stated)", "CoderQuan2/betmodel-v5",
     "NONE_STATED", "workaround",
     "third-party cache: date, season, home, away, hs, as only; no stage field; team names modernised (Edmonton Elks in 2016)",
     ["data/cache/cfl_games_2016-26.json"]),
    ("daattali_cfl", "daattali shiny-server CFL app data (cfl.ca 2013 game table)", "daattali/shiny-server",
     "MIT (LICENSE)", "workaround",
     "2013 CFL season incl. pre-season; quarter and OT scores per side, final = sum of the quarter columns",
     ["cfl/data/cfl_games_trim.csv"]),
    ("dentearl_kbo", "dentearl kbo-data (scrape of official KBO site)", "dentearl/kbo-data",
     "NONE_STATED", "workaround",
     "per-season JSON of KBO games; README says regular season; team names are current English names",
     [f"data/kbo/{y}.json" for y in Y(2011, 2021)] + ["data/kbo/metadata.json", "data/kbo/postseason.json", "README.md"]),
    ("dentearl_npb", "dentearl npb-data (scrape of npb.jp)", "dentearl/npb-data",
     "NONE_STATED", "workaround",
     "per-season JSON of NPB games; README says regular season, Central and Pacific",
     [f"data/npb/{y}.json" for y in Y(2011, 2021)] + ["data/npb/metadata.json", "data/npb/postseason.json", "README.md"]),
    ("armstjc_npb", "armstjc Nippon-Baseball-Data-Repository (schedule files)", "armstjc/Nippon-Baseball-Data-Repository",
     "MIT (LICENSE)", "workaround",
     "NPB schedule 2018-2020 with game_kind_id; used to cross-check dentearl_npb",
     [f"schedules/{y}_npb_schedule.csv" for y in Y(2018, 2021)]),
    ("pickgold_lmb", "emilioandrade0 PickGOLD (LMB history table, MLB gamePk ids)", "emilioandrade0/PickGOLD",
     "NONE_STATED", "workaround",
     "RAW FILE CONTAINS ODDS COLUMNS (odds_*, *_moneyline_odds, closing_*): dropped by normalize.py, raw kept private only",
     ["src/data/lmb/raw/lmb_advanced_history.csv"]),
    ("axelmora_lmb", "axelmora lmb_statsapp cache (milb.com game logs)", "axelmora/lmb_statsapp",
     "NONE_STATED", "workaround",
     "R .rds game logs (date, away, home, scores); used to cross-check pickgold_lmb",
     ["cache/logs_2025.rds", "cache/game_logs.rds"]),
    ("derek_cpbl", "derek9501 get (daily CPBL official API schedule JSON)", "derek9501/get",
     "NONE_STATED", "workaround",
     "one JSON per day 2026; KindCode A=regular C=Taiwan Series E=playoff D/F=farm G=exhibition",
     ["schedule/"]),
    ("lokcyi_cpbl", "lokcyi cpbl (daily CPBL official API schedule JSON)", "lokcyi/cpbl",
     "NONE_STATED", "workaround",
     "one JSON per day 2026; used to cross-check derek_cpbl",
     ["data/schedule/"]),
]

# GitHub release assets (no commit; the tag is recorded)
REL = [
    ("armstjc_milb", "armstjc milb-data-repository (MLB Stats API schedule, Triple-A)", "armstjc/milb-data-repository",
     "schedule", "MIT (LICENSE)", "workaround",
     "sportId 11 schedule; no league column, league comes from the teams release of the same season",
     [f"{y}_aaa_schedule.csv" for y in Y(2011, 2027) if y != 2020]),
    ("armstjc_milb", "armstjc milb-data-repository (MLB Stats API team list)", "armstjc/milb-data-repository",
     "teams", "MIT (LICENSE)", "workaround",
     "team_id -> league_name per season (Pacific Coast League, Triple-A West, Mexican League ...)",
     [f"{y}_teams.csv" for y in Y(2011, 2027)]),
]


def run(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def receipt(rows, sid, provider, repo, ref, rel, path, licence, stype, notes):
    data = path.read_bytes()
    rows.append([sid, provider, repo, ref, rel, len(data), hashlib.sha256(data).hexdigest(),
                 datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 licence, stype, notes])


def main():
    rows = []
    for sid, provider, repo, licence, stype, notes, paths in GIT:
        dest = RAW / sid
        marker = dest / ".commit"
        if not marker.exists():
            with tempfile.TemporaryDirectory() as tmp:
                run("git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout",
                    f"https://github.com/{repo}", tmp)
                sha = run("git", "rev-parse", "HEAD", cwd=tmp)
                tree = run("git", "ls-tree", "-r", "--name-only", "HEAD", cwd=tmp).splitlines()
                want = [t for t in tree if any(t == p or (p.endswith("/") and t.startswith(p)) for p in paths)]
                for t in want:
                    out = dest / t
                    out.parent.mkdir(parents=True, exist_ok=True)
                    subprocess.run(["curl", "-sfL", "--retry", "3", "-o", str(out),
                                    f"https://raw.githubusercontent.com/{repo}/{sha}/{t}"], check=True)
                marker.write_text(sha)
        sha = marker.read_text().strip()
        for f in sorted(p for p in dest.rglob("*") if p.is_file() and p.name != ".commit"):
            receipt(rows, sid, provider, repo, sha, str(f.relative_to(dest)), f, licence, stype, notes)
        print(sid, sha[:10], sum(1 for r in rows if r[0] == sid), "files", file=sys.stderr)
    for sid, provider, repo, tag, licence, stype, notes, names in REL:
        dest = RAW / sid / f"release_{tag}"
        dest.mkdir(parents=True, exist_ok=True)
        for n in names:
            out = dest / n
            if not out.exists():
                r = subprocess.run(["curl", "-sfL", "--retry", "3", "-o", str(out),
                                    f"https://github.com/{repo}/releases/download/{tag}/{n}"])
                if r.returncode != 0:
                    out.unlink(missing_ok=True)
                    print("MISSING", repo, tag, n, file=sys.stderr)
                    continue
            receipt(rows, sid, provider, repo, f"release:{tag}", f"release_{tag}/{n}", out, licence, stype, notes)
    with open(HERE / "sources.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow("source_id,provider,repo_or_url,commit_or_tag,file,bytes,sha256,retrieved_utc,licence,source_type,notes".split(","))
        w.writerows(rows)
    print(len(rows), "receipt rows", file=sys.stderr)


if __name__ == "__main__":
    main()
