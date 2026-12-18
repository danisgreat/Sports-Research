"""Match Charting Project (original source: Jeff Sackmann tennis_MatchChartingProject on raw.githubusercontent.com, CC BY-NC-SA 4.0).
Additional raw files not saved in round 2: point-by-point (2020s) and the remaining aggregate '-stats-' files, README."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from politefetch import Fetcher
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = "https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/master/"
f = Fetcher(ROOT, delay=3.0)
names = ["README.md"]
for g in "mw":
    names += [f"charting-{g}-points-2020s.csv"]
    names += [f"charting-{g}-stats-{s}.csv" for s in ["ReturnDepth", "ServeDirection", "ShotDirection", "ShotDirOutcomes", "SnV", "NetPoints", "SwingingBodyServe", "DirectionOutcomes", "ReturnOutcomes", "Rally"]]
for g in "mw":
    names += [f"charting-{g}-points-2010s.csv"]
for n in names:
    st, body, _ = f.get(B + n)
    print(st, len(body), n, flush=True)
