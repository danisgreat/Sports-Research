"""Re-estimate availability under a common intraday collection rule for 2021."""

import sys

import pandas as pd

from .. import minutes
from ..availability import clubs, nba
from . import BASE, DATA, cached, download, save


def plan():
    q = pd.read_csv(DATA / "espn_schedules.csv.gz", low_memory=False).query(
        "league=='nba'"
    )
    t = pd.to_datetime(q.start, utc=True, format="mixed").dt.tz_convert(
        "America/New_York"
    )
    t = t[t.dt.year == 2021]
    for day, x in t.groupby(t.dt.date):
        for h in ["06PM", "07PM"] + (["11AM"] if x.dt.hour.min() < 14 else []):
            yield f"https://ak-static.cms.nba.com/referee/injury/Injury-Report_{day}_{h}.pdf"


def main():
    urls = list(plan())
    download(urls)
    old = pd.read_csv(DATA / "portfolio/reports.csv.gz")
    sources = set(old.source)
    roster = clubs()
    new = []
    log = []
    for u in urls:
        if u in sources:
            continue
        if not (b := cached(u)):
            log.append((u, "missing", 0))
            continue
        try:
            r = nba(b, u, roster)
        except ValueError as exc:
            log.append((u, str(exc), 0))
            continue
        if any(a["report_time"][:10] != u.split("_")[-2] for a in r):
            raise ValueError(u)
        new += r
        log.append((u, "read", len(r)))
    r = pd.concat([old, pd.DataFrame(new)]).drop_duplicates()
    print(len(r), len(new), flush=True)
    save("availability", r, True)
    save("nba_log", pd.DataFrame(log, columns=["source", "state", "rows"]))
    path = BASE / "availability.csv.gz"
    fresh = minutes.reports(path)
    save("statuses", fresh, True)
    first = pd.read_csv(DATA / "portfolio/late_changes.csv.gz")
    ids = ["date", "match", "team", "name"]
    after = first[ids].merge(fresh, on=ids, how="left", validate="1:1")
    print(after[["date", "name", "status", "lead"]])
    save("rechecked", after, True)
    if "--fit" in sys.argv:
        minutes.main(path, writer=save)
        import numpy as np

        from ..portfolio import intervals
        from ..portfolio import roster as model

        rng = np.random.default_rng(814)
        batch = []
        for _, g in pd.read_csv(BASE / "nba_minutes.csv.gz").groupby(
            ["team", "game_id"]
        ):
            star = g.minutes.to_numpy().argmax()
            v = model.simulate(
                g.p_play.where(~g.out, 0).to_numpy(),
                g.conditional.to_numpy(),
                star,
                rng,
            )
            if v is None:
                continue
            z, alt = v
            batch.append(
                g.assign(
                    sim_mean=z.mean(axis=0),
                    absent_mean=alt.mean(axis=0),
                    draws=len(z),
                    p10=np.quantile(z, 0.1, axis=0),
                    p90=np.quantile(z, 0.9, axis=0),
                )
            )
        d = pd.concat(batch)
        save("rotations", d, True)
        d["bucket"] = d.status.fillna(
            "unlisted "
            + pd.cut(
                d.sim_mean, [-1, 5, 15, 25, 49], labels=["0-5", "5-15", "15-25", "25+"]
            ).astype(str)
        )
        z = intervals.widen(d[d.date < "2021-07-01"], d[d.date >= "2021-07-01"])
        z = z.assign(
            before=z.target.between(z.p10, z.p90),
            after=z.target.between(z.lo, z.hi),
            width=z.hi - z.lo,
        )
        save("intervals", z, True)
        print(len(z), z[["before", "after", "width"]].mean())


if __name__ == "__main__":
    main()
