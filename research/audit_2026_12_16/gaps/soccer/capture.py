import concurrent.futures as cf
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from ml import source_access

P = Path.home() / "sports_private_data/audit_20261216/gaps/soccer"
P.mkdir(parents=True, exist_ok=True)


def fetch(url):
    key = hashlib.sha256(url.encode()).hexdigest()
    dest = P / key
    if dest.exists() and (P / (key + ".json")).exists():
        return dest.read_bytes()
    try:
        raw, final = source_access.fetch(url, timeout=20)
        dest.write_bytes(raw)
        (P / (key + ".json")).write_text(
            json.dumps(
                {"url": url, "final": final, "sha256": hashlib.sha256(raw).hexdigest()}
            ),
            encoding="utf8",
        )
        return raw
    except (OSError, ValueError) as exc:
        (P / (key + ".err")).write_text(str(exc), encoding="utf8")
        return b""


spi = "https://raw.githubusercontent.com/fivethirtyeight/data/master/soccer-spi/spi_matches.csv"


def espn(code, year):
    return f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={year}0101-{year}1231&limit=1000"


def probe(url):
    raw = fetch(url)
    try:
        j = json.loads(raw)
        print(
            url.split("soccer/")[-1][:36],
            len(raw),
            len(j.get("events", [])),
            [x.get("name") for x in j.get("leagues", [])][:1],
            flush=True,
        )
    except (ValueError, AttributeError):
        print(url[:70], len(raw), flush=True)


codes = [
    "swe.1",
    "den.1",
    "kor.1",
    "eng.league_cup",
    "ita.coppa_italia",
    "usa.leagues_cup",
    "afc.champions",
    "afc.cup",
    "mex.w.1",
    "uae.1",
    "gua.1",
    "ven.1",
    "aus.faa_cup",
    "club.friendly",
    "fra.3",
    "uefa.wchampions",
    "fifa.intercontinental_cup",
]
if __name__ == "__main__":
    with cf.ThreadPoolExecutor(4) as pool:
        list(
            pool.map(
                probe,
                [
                    spi,
                    "https://projects.fivethirtyeight.com/soccer-api/club/spi_matches.csv",
                    *[espn(c, 2025) for c in codes],
                ],
            )
        )
