from bs4 import BeautifulSoup
from capture import cf, fetch


def url(code, year):
    return f"https://www.rsssf.org/tables{code[0]}/{code}{year}.html"


def txt(code, year):
    b = fetch(url(code, year))
    if not b:
        return ""
    soup = BeautifulSoup(b.decode("latin1"), "html.parser")
    return soup.get_text()


codes = [
    "den",
    "zwed",
    "skor",
    "kaz",
    "oeg",
    "ven",
    "uae",
    "guat",
    "uzb",
    "bhut",
    "lit",
    "arm",
    "aus",
    "eng",
    "ita",
    "fra",
    "chin",
    "bol",
    "isr",
    "tsje",
    "slowak",
]


def collect(item):
    code, year = item
    t = txt(code, year)
    print(code, year, len(t), t.strip()[:50], flush=True)


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(4) as pool:
        list(
            pool.map(
                collect,
                [
                    (x, 2024)
                    for x in [
                        "den",
                        "zwed",
                        "skor",
                        "kaz",
                        "oeg",
                        "uae",
                        "guat",
                        "oez",
                        "venez",
                        "arme",
                        "bhutan",
                        "isra",
                        "slow",
                        "tsje",
                        "ital",
                        "china",
                        "lito",
                        "fran",
                        "bih",
                        "eng",
                    ]
                ]
                + [
                    (x, y)
                    for y in range(2025, 2011, -1)
                    if y != 2024
                    for x in [
                        "den",
                        "zwed",
                        "skor",
                        "kaz",
                        "oeg",
                        "uae",
                        "guat",
                        "oez",
                        "venez",
                        "arme",
                        "bhutan",
                        "isra",
                        "slow",
                        "tsje",
                        "ital",
                        "china",
                        "lito",
                        "fran",
                        "bih",
                        "eng",
                    ]
                ],
            )
        )
