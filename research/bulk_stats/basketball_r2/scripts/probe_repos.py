import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = Fetcher(D, delay=2.5)
B = "https://raw.githubusercontent.com/"
urls = []
for r in ["hoopR-nba-data","wehoop-wnba-data","hoopR-mbb-data","hoopR-nba-stats-data","ncaa-mbb-hoops-data","hoopR-nba-stats-raw","ncaa-mbb-hoops-raw"]:
    for f in ["LICENSE","LICENSE.md","README.md"]:
        urls.append(f"{B}sportsdataverse/{r}/main/{f}")
urls += [f"{B}shufinskiy/nba_data/main/README.md", f"{B}shufinskiy/nba_data/main/LICENSE", f"{B}NocturneBear/NBA-Data-2010-2024/main/README.md"]
for u in urls:
    try:
        st, b = F.get(u, "probe3/" + u.replace(B, "").replace("/", "_"))
        print(st, len(b) if b else 0, u, flush=True)
    except Exception as e: print("ERR", u, e)
