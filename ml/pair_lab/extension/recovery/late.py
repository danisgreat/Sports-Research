import hashlib

import pandas as pd

from .. import minutes
from ..availability import clubs, nba
from . import BASE, DATA, cached, download, save


def urls():
    s = pd.read_csv(DATA / "espn_schedules.csv.gz", low_memory=False).query(
        "league=='nba'"
    )
    times = pd.to_datetime(s.start, utc=True, format="mixed").dt.tz_convert(
        "America/New_York"
    )
    dates = times[
        (times.dt.year == 2021) & (times.dt.hour + times.dt.minute / 60 >= 20.75)
    ].dt.date
    return [
        f"https://ak-static.cms.nba.com/referee/injury/Injury-Report_{day}_08PM.pdf"
        for day in sorted(set(dates))
    ]


def main():
    t = clubs()
    u = urls()
    download(
        [
            *u,
            *[
                f"https://api.github.com/repos/JeffSackmann/tennis_{c}/git/trees/master?recursive=1"
                for c in ["atp", "wta"]
            ],
        ]
    )
    rows = []
    log = []
    for v in u:
        b = cached(v)
        if not b:
            log.append((v, None, "unavailable", 0))
            continue
        try:
            new = nba(b, v, t)
            rows.extend(new)
            log.append((v, hashlib.sha256(b).hexdigest(), "read", len(new)))
        except ValueError as exc:
            log.append((v, hashlib.sha256(b).hexdigest(), str(exc), 0))
    original = pd.read_csv(BASE / "reports.csv.gz")
    combined = pd.concat([original, pd.DataFrame(rows)]).drop_duplicates()
    save("reports_late", combined, True)
    save("late_log", pd.DataFrame(log, columns=["url", "sha256", "status", "parsed"]))
    path = BASE / "reports_late.csv.gz"
    print(len(combined), len(minutes.reports(path)), flush=True)

    def writer(n, t, private=False):
        save(n + "_late", t, private)

    minutes.main(path, writer)


if __name__ == "__main__":
    main()
