"""Independent archived tables and timestamped source retrieval."""

import calendar

from . import YEARS, download

SCORES = "https://bet-done.com/en/knowledge/databases/ice-hockey/north-america-nhl/"
HQ = "https://www.raptorshq.com/2021/5/13/22434245/game-thread-toronto-raptors-chicago-bulls-updates"


def transactions():
    for y in YEARS:
        for m in range(1, 13):
            yield f"https://statsapi.mlb.com/api/v1/transactions?startDate={y}-{m:02d}-01&endDate={y}-{m:02d}-{calendar.monthrange(y, m)[1]}&sportId=1"


if __name__ == "__main__":
    download(
        [SCORES + str(y) + ".csv" for y in range(2015, 2023)]
        + [f"https://www.hockeyarchives.info/NHL{y}.htm" for y in range(2015, 2023)]
    )
    download([*transactions(), HQ])
