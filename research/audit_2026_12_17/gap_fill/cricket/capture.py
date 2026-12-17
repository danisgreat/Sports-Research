#!/usr/bin/env python3
"""Gap-fill capture, cricket, 17 Dec 2026.

Downloads two third-party GitHub mirrors of Cricsheet match files (cricsheet.org itself is not reachable
from this container). Only github.com / raw.githubusercontent.com are contacted. Commits are pinned.
Re-runnable: files already present are not downloaded again. Writes sources.csv next to this script and a
per-file manifest next to the raw files.

Run:  python3 -I capture.py
"""
import csv, hashlib, os, subprocess, sys, urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/cricket")
RAW = os.path.join(PRIV, "raw")

LICENCE = ("NONE_STATED (no LICENSE file in the mirror repo; README.txt inside the archive names cricsheet.org but states "
           "no licence; cricsheet.org unreachable so its terms were not read; coordinator hint: ODbL / CC BY, attribution Cricsheet)")

# source 1: folder of unzipped Cricsheet JSON files (snapshot to June 2025)
S1 = dict(source_id="cricsheet_mirror_saravanan_2025_08",
          repo="https://github.com/Saravanan9698/Cric_Sheet_Analysis",
          commit="7d342e8ade4ef773b42cdd4c6519e771f32a4e91",
          dirs=["Raw_Json_Files/odis_json", "Raw_Json_Files/t20s_json"])
# source 2: the Cricsheet zip archives as committed (snapshot to early Feb 2026)
S2 = dict(source_id="cricsheet_mirror_yash006_2026_02",
          repo="https://github.com/yash-006/Cricsheet-Match-Data-Analysis",
          commit="0e6b5774e860afec339cfa405db32288ec26b5dd",
          files=["data/raw_json/odis_json.zip", "data/raw_json/t20s_json.zip"])


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git(*a, cwd=None):
    subprocess.run(["git", *a], cwd=cwd, check=True, stdout=subprocess.DEVNULL)


def capture_s1(rows):
    d = os.path.join(RAW, S1["source_id"])
    repo = os.path.join(d, "repo")
    if not os.path.isdir(os.path.join(repo, S1["dirs"][0])):
        os.makedirs(repo, exist_ok=True)
        git("init", "-q", cwd=repo)
        git("remote", "add", "origin", S1["repo"], cwd=repo)
        git("sparse-checkout", "set", "--no-cone", *["/" + x + "/" for x in S1["dirs"]], cwd=repo)
        git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", S1["commit"], cwd=repo)
        git("checkout", "-q", "FETCH_HEAD", cwd=repo)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()
    assert head == S1["commit"], head
    ts = now()
    with open(os.path.join(d, "MANIFEST.csv"), "w", newline="") as mf:
        w = csv.writer(mf, lineterminator="\n")
        w.writerow(["file", "bytes", "sha256"])
        for sub in S1["dirs"]:
            full = os.path.join(repo, sub)
            names = sorted(os.listdir(full))
            agg = hashlib.sha256()
            total = 0
            for n in names:
                p = os.path.join(full, n)
                s = sha256(p)
                sz = os.path.getsize(p)
                total += sz
                agg.update(f"{n} {s}\n".encode())
                w.writerow([sub + "/" + n, sz, s])
            rows.append([S1["source_id"], "Cricsheet (via third-party GitHub mirror, unzipped JSON)", S1["repo"],
                         S1["commit"], sub + "/ (%d files)" % len(names), total, "manifest:" + agg.hexdigest(),
                         ts, LICENCE, "workaround",
                         "sha256 column = sha256 over sorted 'name sha256' lines of the folder; per-file list in "
                         "private raw/%s/MANIFEST.csv; only these two folders were checked out" % S1["source_id"]])


def capture_s2(rows):
    d = os.path.join(RAW, S2["source_id"])
    os.makedirs(d, exist_ok=True)
    for f in S2["files"]:
        dest = os.path.join(d, os.path.basename(f))
        if not os.path.isfile(dest) or os.path.getsize(dest) == 0:
            url = "https://raw.githubusercontent.com/%s/%s/%s" % (
                S2["repo"].split("github.com/")[1], S2["commit"], f)
            tmp = dest + ".part"
            with urllib.request.urlopen(url, timeout=300) as r, open(tmp, "wb") as o:
                for b in iter(lambda: r.read(1 << 20), b""):
                    o.write(b)
            os.replace(tmp, dest)
        rows.append([S2["source_id"], "Cricsheet (via third-party GitHub mirror, original zip archives)", S2["repo"],
                     S2["commit"], f, os.path.getsize(dest), sha256(dest), now(), LICENCE, "workaround",
                     "Cricsheet zip as committed by the mirror owner; README.txt inside names Cricsheet"])


def main():
    os.makedirs(RAW, exist_ok=True)
    rows = []
    capture_s1(rows)
    capture_s2(rows)
    with open(os.path.join(HERE, "sources.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("source_id,provider,repo_or_url,commit_or_tag,file,bytes,sha256,retrieved_utc,licence,"
                   "source_type,notes".split(","))
        w.writerows(rows)
    print("captured", len(rows), "receipt rows")


if __name__ == "__main__":
    sys.exit(main())
