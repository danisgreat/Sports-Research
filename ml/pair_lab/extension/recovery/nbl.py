from . import download
from .sources import WIKI


def fixtures():
    for y in range(2018, 2022):
        yield 6, y, f"{WIKI}{y}_NBL_pre-season"
        yield 6, y, f"{WIKI}{y}%E2%80%93{(y + 1) % 100:02}_NBL_regular_season"
        if y < 2021:
            yield 6, y, f"{WIKI}{y + 1}_NBL_Finals"


if __name__ == "__main__":
    download([v[-1] for v in fixtures()])
