from . import download
from .sources import RL, WIKI


def pro():
    for r, n, years in [
        (5, "nrlw", [2018, 2020]),
        (3, "super-league", [2020, 2021]),
        (9, "championship", [2017, 2018, 2020]),
        (8, "qld-cup", [2017]),
        (7, "nsw-cup", [2018]),
        (12, "women-s-super-league", [2019]),
        (14, "nswrl-women-s-premiership", [2017, 2018, 2019, 2020, 2021]),
        (15, "qrl-women-s-premiership", [2020, 2021]),
    ]:
        for y in years:
            yield y, r, n, f"{RL}/seasons/{n}-{y}/results.html"


def singles():
    for y in range(2015, 2022):
        for r, n in [
            (1, "Australian_Open"),
            (2, "French_Open"),
            (3, "Wimbledon_Championships"),
            (4, "US_Open"),
        ]:
            if r == 3 and y == 2020:
                continue
            for g in ("Men", "Women"):
                yield y, r, g, f"{WIKI}{y}_{n}_%E2%80%93_{g}%27s_doubles"


def baseball():
    for y in range(2015, 2022):
        for rank, n in [
            (3, "Korean_Series"),
            (6, "Taiwan_Series"),
            (16, "Cuban_National_Series"),
            (12, "Caribbean_Series"),
        ]:
            yield y, rank, f"{WIKI}{y}_{n}"


if __name__ == "__main__":
    download([v[-1] for f in (pro, singles, baseball) for v in f()])
