"""Download the tennis gap-fill source files at pinned commits and write receipts.

Run: python3 -I capture.py            (skips files already present with the recorded hash)
Hosts used: raw.githubusercontent.com only.
Raw files go to ~/sports_private_data/audit_20261217/gap_fill/tennis/raw/<source_id>/ untouched.
Receipts go to sources.csv next to this script.

The Jeff Sackmann repositories (JeffSackmann/tennis_atp, JeffSackmann/tennis_wta) answered 404 on
17 Dec 2026, so unmodified forks are used. Each fork's head commit is authored by Jeff Sackmann and
the same commit id is the head of many other forks; they are labelled source_type=workaround.
"""
import csv
import hashlib
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = Path.home() / "sports_private_data/audit_20261217/gap_fill/tennis/raw"
YEARS = range(2011, 2027)

SOURCES = {
    "sackmann_atp_fork": dict(
        provider="Jeff Sackmann / Tennis Abstract (via unmodified fork)",
        repo="wawkua/tennis_atp", commit="712be0c5ade693cdab9e69c23a71a0edf5a23c44",
        licence="CC BY-NC-SA 4.0", source_type="workaround",
        notes="fork of JeffSackmann/tennis_atp (original 404 on 2026-12-17); head commit by Jeff Sackmann 'thru 8 jun 2026'; tournament start dates only",
        files=[f"atp_matches_{y}.csv" for y in YEARS]
        + [f"atp_matches_qual_chall_{y}.csv" for y in YEARS]
        + [f"atp_matches_futures_{y}.csv" for y in YEARS] + ["README.md"]),
    "sackmann_wta_fork": dict(
        provider="Jeff Sackmann / Tennis Abstract (via unmodified fork)",
        repo="VictorSquidWei/tennis_wta", commit="85ef6efaa04ca860ed592a935498dcda9460ea91",
        licence="CC BY-NC-SA 4.0", source_type="workaround",
        notes="fork of JeffSackmann/tennis_wta (original 404 on 2026-12-17); head commit by Jeff Sackmann '6 may 2026'; tournament start dates only",
        files=[f"wta_matches_{y}.csv" for y in YEARS]
        + [f"wta_matches_qual_itf_{y}.csv" for y in YEARS] + ["README.md"]),
    "tml_atp": dict(
        provider="TennisMyLife", repo="Tennismylife/TML-Database",
        commit="9aecc242e98b41fb6a69ecfc188a58ebb4cf2f6f",
        licence="NO_LICENCE_FILE; README: educational/analytical/research only, no commercial use without written permission",
        source_type="original",
        notes="ATP tour-level only; tournament start dates only; GitHub copy stops in Jan 2026 (README says the database moved to the website)",
        files=[f"{y}.csv" for y in YEARS] + ["README.md"]),
    "tdcouk_dagbolade": dict(
        provider="tennis-data.co.uk (via third-party copy)", repo="dagbolade/PL_prediction",
        commit="04b9ecb2a59d6039898327df6f7cbeb6ca74e8ca",
        licence="repo LICENSE is MIT (covers the repo owner's code); tennis-data.co.uk data terms NONE_STATED in repo",
        source_type="workaround",
        notes="per-tournament CSV copies of tennis-data.co.uk; match dates; betting-odds columns present in raw and dropped by normalize.py",
        files=[f"scrapers/tennis_scraper/winstonsalem/{y}_winstonsalem.csv" for y in (2012, 2013, 2014, 2016, 2017, 2018, 2021)]
        + [f"scrapers/tennis_scraper/stockholm/{y}_stockholm.csv" for y in (2013, 2023)]
        + [f"scrapers/tennis_scraper/seoul/{y}w_seoul.csv" for y in (2012, 2013, 2014, 2016, 2017, 2018, 2023)]
        + ["scrapers/tennis_scraper/winstonsalem/www.tennis-data.co.uk_notes.txt", "LICENSE"]),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    old = {}
    out = HERE / "sources.csv"
    if out.exists():
        for r in csv.DictReader(out.open(encoding="utf-8")):
            old[(r["source_id"], r["file"])] = r
    rows = []
    for sid, s in SOURCES.items():
        for f in s["files"]:
            dest = RAW / sid / f
            url = f"https://raw.githubusercontent.com/{s['repo']}/{s['commit']}/{f}"
            prev = old.get((sid, f))
            if dest.exists() and prev and prev["sha256"] == sha(dest):
                rows.append(prev)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(dest.suffix + ".part")
            for attempt in range(4):
                r = subprocess.run(["curl", "-sS", "-L", "--fail", "-o", str(tmp), url])
                if r.returncode == 0:
                    break
                time.sleep(2 * 2 ** attempt)
            else:
                print("FAILED", url, file=sys.stderr)
                continue
            tmp.replace(dest)
            rows.append(dict(
                source_id=sid, provider=s["provider"], repo_or_url=f"https://github.com/{s['repo']}",
                commit_or_tag=s["commit"], file=f, bytes=dest.stat().st_size, sha256=sha(dest),
                retrieved_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                licence=s["licence"], source_type=s["source_type"], notes=s["notes"]))
    cols = "source_id,provider,repo_or_url,commit_or_tag,file,bytes,sha256,retrieved_utc,licence,source_type,notes".split(",")
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "files recorded")


if __name__ == "__main__":
    main()
