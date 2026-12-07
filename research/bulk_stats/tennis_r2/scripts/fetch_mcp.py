"""Match Charting Project (Tennis Abstract, CC BY-NC-SA 4.0) aggregate files from raw.githubusercontent.com."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/master/"
FILES = ["charting-%s-matches.csv", "charting-%s-stats-Overview.csv", "charting-%s-stats-ServeBasics.csv",
         "charting-%s-stats-KeyPointsServe.csv", "charting-%s-stats-KeyPointsReturn.csv", "charting-%s-stats-ReturnOutcomes.csv",
         "charting-%s-stats-ServeInfluence.csv", "charting-%s-stats-Rally.csv"]
f = Fetcher(ROOT, delay=2.0)
for g in "mw":
    for fn in FILES:
        st, body, _ = f.get(BASE + fn % g)
        print(st, len(body), fn % g, flush=True)
