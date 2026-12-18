import sys, os, gzip
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = Fetcher(D, delay=2.5)
B = "https://raw.githubusercontent.com/sportsdataverse/hoopR-nba-stats-data/main/"
for d in ["schedules","schedule_v3","pbp","pbpv3","lineups","possessions","team_boxscores","player_boxscores","injury_report","shots"]:
    st, b = F.get(B+f"docs/datasets/{d}.md", f"probe3/nbastats_doc_{d}.md")
    s = ""
    if b:
        for l in b.decode().splitlines():
            if "File stem" in l or "Release tag" in l or "In-repo" in l or "Path" in l: s += l[:160]+" | "
    print(st, d, s, flush=True)
