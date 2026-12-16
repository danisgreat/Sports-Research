"""Separate pinned recaps from human-readable corroboration of supplied scores."""

from bs4 import BeautifulSoup

from .capture import HERE, URLS, get
from .settle import read, write

URLS["laval"] = (
    "https://insidetherink.com/ahl-game-recap-rocket-take-north-division-lead-with-win-over-marlies/"
)


def run():
    meta, data = get("laval")
    page = BeautifulSoup(data, "lxml")
    text = " ".join(page.stripped_strings)
    assert page.select_one("time")["datetime"].startswith("2026-12-15")
    assert (
        "Laval Rocket and Toronto Marlies met Tuesday night" in text
        and "Rocket came away with a convincing 4-1 victory" in text
    )
    evidence = [
        (
            "AHL:1029508",
            "Laval 4 Toronto 1",
            meta["url"],
            meta["sha256"],
            [3.5, -3.5, -0.5, 0.5],
        ),
        (
            "SPORTYBELL:3879999",
            "Hefei 95 Jiangsu 90",
            "https://nba.zhiyunsports.com/cn/Normal.aspx?SclassID=41&matchSeason=2026-2027",
            "",
            [-2.5, 2.5, 2.5, -2.5],
        ),
        (
            "CA:40721",
            "Adelaide 223/3 after 20 and 61/0 after six",
            "https://thetopbookies.app/live-cricket-scores/scorecard/a-rz--cricket--vP2089614164887756805",
            "",
            [56.5, -56.5, 13.5, -13.5],
        ),
    ]
    rows = read(HERE.parent / "logs/supplemental_markets.csv")
    out = []
    for fixture, description, url, digest, margins in evidence:
        matches = [r for r in rows if r["fixture_id"] == fixture]
        for r, delta in zip(matches, margins, strict=True):
            assert r["recomputed_grade"] == ("WIN" if delta > 0 else "LOSS")
            out.append(
                {
                    "fixture_id": fixture,
                    "contract": r["original_outcome_text"],
                    "result": description,
                    "grade": r["recomputed_grade"],
                    "source": url,
                    "capture_sha256": digest,
                    "basis": "CAPTURED_RECAP"
                    if digest
                    else "MANUAL_SEARCH_ONLY_NO_ADMITTED_DOWNLOAD",
                }
            )
    write(HERE / "lastgames.csv", out)


if __name__ == "__main__":
    run()
