import concurrent.futures as cf
import sys
from pathlib import Path
from urllib.parse import quote

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / "soccer"))
import capture

P = capture.P.parent / "extra"
P.mkdir(exist_ok=True, parents=True)
capture.P = P
pages = {}


def page(league, title):
    pages[
        "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"), safe="'()")
    ] = "Soccer/" + league


for year in range(2014, 2027):
    if year != 2020:
        page(
            "Australia Cup",
            f"{year} " + ("FFA Cup" if year <= 2021 else "Australia Cup"),
        )
for year in [2019, 2021, 2023, 2024, 2025, 2026]:
    for suffix in ["", " group stage", " knockout stage"]:
        page("Leagues Cup", f"{year} Leagues Cup" + suffix)
for year in [2024, 2025, 2026]:
    page("FIFA Intercontinental Cup", f"{year} FIFA Intercontinental Cup")
    season = f"{year}–{str(year + 1)[-2:]}"
    for comp, stage in [
        ("AFC Champions League Elite", "league stage"),
        ("AFC Champions League Two", "group stage"),
    ]:
        for suffix in [stage, "knockout stage", "qualifying play-offs"]:
            page(comp, f"{season} {comp} {suffix}")
for year in range(2012, 2027):
    season = f"{year}–{str(year + 1)[-2:]}"
    page(
        "UEFA Women's Champions League Qualifying",
        f"{season} UEFA Women's Champions League qualifying rounds",
    )
    if year >= 2025:
        page("UEFA Women's Europa Cup", f"{season} UEFA Women's Europa Cup")
        for suffix in ["qualifying rounds", "knockout stage"]:
            page(
                "UEFA Women's Europa Cup", f"{season} UEFA Women's Europa Cup {suffix}"
            )
for year in range(2022, 2027):
    page("Coupang Play Series", f"{year} Coupang Play Series")
    page("MLS NEXT Pro", f"{year} MLS Next Pro season")
    page("Liga MX Femenil", f"{year}–{str(year + 1)[-2:]} Liga MX Femenil season")
page("Bolivia Copa de la Division Profesional", "2023 Copa de la División Profesional")
if __name__ == "__main__":

    def run(url):
        body = capture.fetch(url)
        if body:
            print(url.split("/")[-1], body.count(b"footballbox"), flush=True)

    with cf.ThreadPoolExecutor(5) as pool:
        list(pool.map(run, pages))
