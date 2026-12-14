from . import YEARS, download
from .sources import WIKI


def calendars():
    for y in YEARS:
        for g in ["Women", "Men"]:
            name = "World_Tennis_Tour" if y >= 2019 else "Circuit"
            for season in [
                "January%E2%80%93March",
                "April%E2%80%93June",
                "July%E2%80%93September",
                "October%E2%80%93December",
            ]:
                yield y, g, f"{WIKI}{y}_ITF_{g}%27s_{name}_({season})"


if __name__ == "__main__":
    download([v[-1] for v in calendars()])
