import sys
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / "soccer"))
import capture

P = capture.P.parent / "football3"
P.mkdir(exist_ok=True, parents=True)
capture.P = P
from bs4 import BeautifulSoup

links = [
    "https://theawayend.co/sikkim-premier-division-league/",
    "https://dangkorsenchey.com/en/matches/league/6a8d9eadabbd63528e666ce4",
    "https://www.lequipe.fr/Football/Actualites/Amiens-gagne-enfin-thionville-accroche-mais-toujours-leader-le-resume-de-la-quatrieme-journee-de-ligue-3/1714460",
    "https://fcbayern.com/en/news/matchreports/2024/08/match-report-fc-bayern-v-tottenham-hotspur-030824",
]
if __name__ == "__main__":
    with capture.cf.ThreadPoolExecutor(4) as pool:
        for b in pool.map(capture.fetch, links):
            s = BeautifulSoup(b, "lxml")
            print(len(b), s.get_text(" ", strip=True)[:340])
            print([t.get_text(" ", strip=True)[:145] for t in s.select("table")][:4])
