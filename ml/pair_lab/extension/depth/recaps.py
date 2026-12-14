"""MLB editorial coverage in bounded date windows."""

from datetime import date, timedelta

from . import YEARS, download


def links():
    for y in YEARS:
        start = date(y, 2, 1)
        while start < date(y, 12, 1):
            end = min(start + timedelta(days=13), date(y, 11, 30))
            yield f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&startDate={start}&endDate={end}&hydrate=game(content(editorial(recap)))"
            start = end + timedelta(days=1)


if __name__ == "__main__":
    download(list(links()))
