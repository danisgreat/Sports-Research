import hashlib

import pandas as pd

from .. import minutes
from ..availability import clubs, nba
from . import BASE, DATA, cached, save
from .more import bulletins


def main():
    t = clubs()
    paths = bulletins()
    original = pd.read_csv(DATA / "nba_reports_checked.csv.gz")
    rows = []
    log = []
    for u in paths:
        b = cached(u)
        if not b:
            if not (
                BASE / "attempts" / (hashlib.sha256(u.encode()).hexdigest() + ".json")
            ).exists():
                raise RuntimeError("Awaiting downloads")
            log.append((u, None, "unavailable", 0))
            continue
        try:
            new = nba(b, u, t)
            rows.extend(new)
            log.append((u, hashlib.sha256(b).hexdigest(), "read", len(new)))
        except ValueError as exc:
            log.append((u, hashlib.sha256(b).hexdigest(), str(exc), 0))
    extra = pd.DataFrame(rows)
    combined = pd.concat([original, extra]).drop_duplicates()
    save("reports", combined, True)
    save(
        "bulletins_log",
        pd.DataFrame(log, columns=["url", "sha256", "status", "parsed"]),
    )
    print(len(original), len(combined), combined.date.min(), flush=True)
    path = BASE / "reports.csv.gz"
    for old in (DATA / "nba_reports_checked.csv.gz", path):
        print(old.name, len(minutes.reports(old)), flush=True)
    minutes.main(path, save)


if __name__ == "__main__":
    main()
