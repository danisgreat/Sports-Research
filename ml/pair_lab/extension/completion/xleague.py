"""Scores and published gamebook links from the X League library."""

import json

from . import cached, download
from .match import row

URL = "https://www.xleague.jp/library"


def archive():
    text = cached(URL).decode().replace('\\"', '"')
    for y in range(2018, 2022):
        i = text.index('{"$typeName":"xleague.v1.LibraryYear","year":' + str(y))
        season = json.JSONDecoder().raw_decode(text[i:])[0]
        for section in season["conferences"]:
            label = section["label"]
            if label not in (
                "X1",
                "X1_SUPER",
                "Japan_X_Bowl",
                "Pearl_Bowl",
                "Postseason",
                "Rice_Bowl",
            ):
                continue
            for g in section["games"]:
                a = g["home"]
                b = g["visitor"]
                if "finalScore" not in a or "finalScore" not in b:
                    continue
                if int(g["date"][:4]) != y or a["finalScore"] + b["finalScore"] == 0:
                    continue
                phase = (
                    "regular"
                    if label.startswith("X1")
                    else "cup"
                    if label == "Pearl_Bowl"
                    else "playoff"
                )
                yield row(
                    "American football",
                    8,
                    "Japan X League",
                    g["date"],
                    a["shortCode"],
                    b["shortCode"],
                    a["finalScore"],
                    b["finalScore"],
                    stage=label,
                    phase=phase,
                    feed="xleague",
                    source=URL,
                    reference=g["pdfUrl"],
                )


if __name__ == "__main__":
    download([URL])
    games = list(archive())
    print(len(games))
    download([g["reference"] for g in games])
