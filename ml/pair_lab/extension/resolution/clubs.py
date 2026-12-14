"""Annual men's senior coaching records. No personal contacts, no imputed start dates."""

import pandas as pd
import pymupdf

from . import cached, save
from .honours import GFL
from .regional import cells, page

REPORTS = dict(
    zip(
        [2015, 2016, 2017, 2018, 2019, 2021],
        [
            "https://www.aflbarwon.com.au/images/documents/governance-documents/2015_AFL_Barwon_Annual_Report_Web_01.pdf",
            "https://www.aflbarwon.com.au/images/documents/governance-documents/2016-AFL-Barwon-Annual-Report.pdf",
            "https://www.aflbarwon.com.au/images/documents/governance-documents/Annual-Report-2017.pdf",
            "https://www.aflbarwon.com.au/images/documents/governance-documents/Annual-Report-2018.pdf",
            "https://www.aflbarwon.com.au/images/documents/governance-documents/2019-AFL-Barwon-Annual-Report.pdf",
            "https://www.aflbarwon.com.au/images/documents/governance-documents/2021-AFL-Barwon-Annual-Report.pdf",
        ],
    )
)
HANDBOOK = "https://qfnc.com.au/wp-content/uploads/2021/09/AFL-Barwon-Handbook_2021.pdf"
CLUBS = [
    "Bell Park",
    "Colac",
    "Grovedale",
    "Geelong West",
    "Lara",
    "Leopold",
    "Newtown & Chilwell",
    "North Shore",
    "South Barwon",
    "St Albans",
    "St Joseph’s",
    "St Mary’s",
]


def staff():
    handbook = pymupdf.open(stream=cached(HANDBOOK), filetype="pdf")
    for (year, url), first in zip(REPORTS.items(), [25, 25, 26, 26, 29, 21]):
        with pymupdf.open(stream=cached(url), filetype="pdf") as doc:
            for j, club in enumerate(CLUBS):
                extra = ""
                annual = ""
                if year == 2021:
                    # Two clubs per PDF spread. Check the header position, not the PDF text order.
                    n = first + j // 2
                    p = doc[n - 1]
                    right = j % 2 == 1
                    if j in [2, 3]:
                        right = not right
                    header = " ".join(
                        w[4]
                        for w in p.get_text("words")
                        if w[1] < 80 and (w[0] > 600) == right
                    )
                    if club.split()[-1][:4].upper() not in header:
                        raise ValueError((club, header))
                    center = 193 if j == 9 else 176
                    annual = " ".join(
                        s
                        for x, y, _, _, s, *rest in p.get_text("words")
                        if abs(y - center) < 4
                        and (740 < x < 865 if right else 110 < x < 243)
                    )
                    entry = {
                        4: "Shayne Stone",
                        6: "Damien McMahon",
                        11: "Glenn Keast / Travis Robertson",
                    }.get(j, "")
                    if entry:
                        if annual:
                            raise ValueError("check manual match")
                        if not all(
                            name in " ".join(handbook[17 + j].get_text().split())
                            for name in entry.split(" / ")
                        ):
                            raise ValueError(entry)
                        extra = HANDBOOK + f"#page={18 + j}"
                    coach = annual or entry
                else:
                    n = first + j
                    lines = [
                        s.strip()
                        for s in doc[n - 1].get_text().splitlines()
                        if s.strip()
                    ]
                    v = lines[lines.index("Senior") :]
                    coach = v[1]
                    if v[4] == "Senior":
                        coach += " / " + v[5]
                    if (year, j) == (2017, 0):
                        coach = coach.removesuffix(" Todd Stevenson")
                    if (year, j) == (2017, 9):
                        coach += " / " + v[2]
                if not coach:
                    raise ValueError((year, club))
                yield {
                    "year": year,
                    "club": club,
                    "senior_coaching_entry": coach,
                    "annual_report": url + f"#page={n}",
                    "handbook_if_missing": extra,
                }
    handbook.close()


def finals():
    # The annual reports provide quarter scores. 2017 repeats the same partial scores three times.
    scores = {
        2016: ("Leopold", "St Mary’s", [22, 29, 55, 93], [14, 41, 49, 57], 37),
        2017: ("St Joseph’s", "St Mary’s", [124], [61], 38),
        2018: ("St Joseph’s", "St Mary’s", [26, 28, 60, 86], [27, 44, 68, 77], 38),
        2019: ("St Mary’s", "Colac", [25, 38, 58, 74], [0, 17, 46, 72], 41),
    }
    t = page(GFL)
    for y, (a, b, x, z, n) in scores.items():
        u = REPORTS[y]
        with pymupdf.open(stream=cached(u), filetype="pdf") as doc:
            raw = " ".join(doc[n - 1].get_text().split())
        for total in [x[-1], z[-1]]:
            if f"({total})" not in raw:
                raise ValueError(y)
        row = next(
            cells(tr) for tr in t.select("tr") if cells(tr) and cells(tr)[0] == str(y)
        )
        if any(f"({v})" not in row[3] for v in [x[-1], z[-1]]):
            raise ValueError(row)
        yield {
            "year": y,
            "winner": a,
            "runner_up": b,
            "score_a": x[-1],
            "score_b": z[-1],
            "cumulative_a": x if len(x) == 4 else "",
            "cumulative_b": z if len(z) == 4 else "",
            "source": u + f"#page={n}",
            "reference": GFL,
            "status": "date_unknown",
        }


if __name__ == "__main__":
    c = pd.DataFrame(staff())
    d = pd.DataFrame(finals())
    if len(c) != 72 or c.duplicated(["year", "club"]).any():
        raise ValueError("staff")
    print(c[c.year == 2021][["club", "senior_coaching_entry"]])
    print(c[c.senior_coaching_entry.str.contains(" / ")].iloc[:, :3])
    save("geelong_staff", c)
    save("geelong_undated", d)
