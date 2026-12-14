from . import download
from .build import build, ha
from .roundthree import rsssf
from .sixth import soccer
from .sources import HA, HSTEMS
from .third import football


def hockey():
    for c in HSTEMS:
        if c != "mondial":
            yield c, 2022, f"{HA}{c}2022.htm"


def fall():
    for rank, y, u in rsssf():
        if y == 2021 and rank in [8, 10, 11, 12, 18, 20]:
            yield rank, 2022, u.replace("2021.html", "2022.html")


def regular(blob, stem, y):
    for g in ha(blob, stem, y):
        if "2021-07-01" <= g["date"] < "2022":
            yield g


def autumn(blob, r, y):
    for g in (soccer if r == 11 else football)(blob, r, y):
        if "2021-07-01" <= g["date"] < "2022":
            yield g


if __name__ == "__main__":
    download([v[-1] for f in (hockey, fall) for v in f()])
    build("fall", [(regular, hockey()), (autumn, fall())])
