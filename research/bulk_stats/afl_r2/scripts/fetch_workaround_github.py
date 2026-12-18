"""Workaround mirror files (source_type=workaround) from raw.githubusercontent.com (NO_RULES_FILE). Only files that are
score/match CSVs and licence/readme; odds files are never requested. Original provider: afltables.com."""
import csv, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
f = Fetcher(ROOT, delay=2.5)
R = "https://raw.githubusercontent.com/akareen/AFL-Data-Analysis/main/"
paths = ["LICENSE", "README.md"] + [f"data/matches/matches_{y}.csv" for y in (2026, 2025, 2024, 2023, 2022, 2021)]
idx = os.path.join(ROOT, "data", "workaround_index.csv")
new = not os.path.exists(idx)
with open(idx, "a", newline="") as fh:
    w = csv.writer(fh)
    if new: w.writerow(["source_type", "competition", "season", "original_provider", "mirror_repo", "ref", "mirror_url", "licence", "http_status", "raw_path", "retrieved_note"])
    for p in paths:
        st, body, _ = f.get(R + p)
        season = p[-8:-4] if "matches_" in p else ""
        w.writerow(["workaround", "AFL" if season else "", season, "afltables.com", "github.com/akareen/AFL-Data-Analysis", "branch main (commit sha not retrievable: api.github.com is RULES_UNKNOWN)", R + p, "MIT (Copyright 2023 Adam Kareen)", st, f.done.get(R + p, ""), "retrieved 2026-12-09; match scores by quarter only, no player stats"])
        print(p, st, len(body), flush=True)
