#!/usr/bin/env python3
"""Squiggle public Standard API (api.squiggle.com.au, robots ALLOWED). Only q=games, q=standings, q=teams (fixture, scores, ladder).
NEVER q=tips / ladder / power / sources (model predictions). One request per 2.5 s, descriptive generic User-Agent
(no contact email available to this job: noted in README)."""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "gap_common"))
from gapfetch import Gap
ROOT = os.path.join(HERE, "..", "official_1210"); os.makedirs(ROOT, exist_ok=True)
g = Gap(ROOT, delay=2.5); g.stopfile = os.path.join(ROOT, "..", "STOPPED_HOSTS.txt")
UA = {"User-Agent": "sports-research-bulk-data/1.0 (non-commercial research download; low volume)"}
for y in (2026, 2025, 2024, 2023, 2022, 2021):
    for q in (f"games;year={y}", f"standings;year={y}", f"teams;year={y}"):
        u = f"https://api.squiggle.com.au/?q={q}"
        if u in g.f.done: continue
        st, b = g.get(u, headers=UA)
        print(u, st, len(b), flush=True)
        if st is None: sys.exit(2)
