import datetime
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from ml.source_access import SourceAccessError, fetch

STORE = ROOT.parent / "one_chat_captures" / "2026-12-17-rechecks-admitted"
STORE.mkdir(exist_ok=True)
urls = {
    "wb": "https://cricsheet.org/downloads/wbb_json.zip",
    "au": "https://cricsheet.org/downloads/t20s_male_json.zip",
    "odi2": "https://www.rediff.com/sports/commentary/2026/dec/16/ind-vs-sl-2nd-odi-live-sri-lanka-opt-to-field-siraj-returns/c7de9a4254a9fe2f871992b0eed43e8b",
    "ahlUT": "https://insidetherink.com/stats/ahl/games/2026-12-02-hammers-at-comets-1029430/",
    "shlB2": "https://hockeynews.se/matcher/if-bjorkloven-lulea-hf-2026-12-05-425354",
    "fin": "https://liiga.fi/api/v2/games?tournament=runkosarja&season=2027",
    "nhl5": "https://www.statmuse.com/nhl/ask/capitals-vs-flames-box-score-december-5-2026",
    "ahlGR": "https://insidetherink.com/stats/ahl/games/2026-12-02-moose-at-griffins-1029426/",
    "01781": "https://www.statmuse.com/nhl/ask/sabres-vs-canucks-box-score-december-4-2026",
    "125a4": "https://www.futbol24.com/match/2026/12/05/national/Germany/Bundesliga/2026-2027/Augsburg/vs/Koln",
    "30098": "https://www.futbol24.com/match/2026/12/05/national/Germany/Bundesliga/2026-2027/RB-Leipzig/vs/Mainz-05",
    "592b2": "https://www.futbol24.com/match/2026/12/05/national/England/Premier-League/2026-2027/Manchester-United/vs/Coventry-City",
    "d069b": "https://www.statmuse.com/nba/ask/spurs-vs-mavericks-box-score-december-4-2026",
    "d79a4": "https://www.futbol24.com/match/2026/12/05/national/Germany/Bundesliga/2026-2027/Freiburg/vs/Hoffenheim",
    "e0846": "https://www.futbol24.com/match/2026/12/05/national/Germany/Bundesliga/2026-2027/Union-Berlin/vs/HSV",
    "eee6f": "https://www.futbol24.com/match/2026/12/05/national/Germany/Bundesliga/2026-2027/Leverkusen/vs/Mgladbach",
}


def get(k):
    p = STORE / (k + ".json")
    if p.exists():
        return (STORE / json.loads(p.read_bytes())["sha256"]).read_bytes()
    data, final = fetch(urls[k], timeout=30)
    sha = hashlib.sha256(data).hexdigest()
    (STORE / sha).write_bytes(data)
    p.write_text(
        json.dumps(
            {
                "url": urls[k],
                "final_url": final,
                "admission": "ml.source_access.fetch",
                "sha256": sha,
                "checked": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "bytes": len(data),
            }
        )
    )
    return data


def run(k):
    try:
        print(k, len(get(k)))
    except (SourceAccessError, OSError) as e:
        print(e)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(run, urls))
