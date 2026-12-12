"""TML-Database (TennisMyLife; ATP matches in Sackmann format incl. serve stats; non-commercial research use) from raw.githubusercontent.com."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://raw.githubusercontent.com/Tennismylife/TML-Database/master/"
f = Fetcher(ROOT, delay=2.0)
for fn in ["README.md", "2021.csv", "2022.csv", "2023.csv", "2024.csv", "2025.csv", "2026.csv", "ongoing_tourneys.csv", "ATP_Database.csv"]:
    st, body, _ = f.get(BASE + fn)
    print(st, len(body), fn, flush=True)
