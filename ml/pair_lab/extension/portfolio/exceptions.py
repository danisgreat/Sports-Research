"""Outcome-selected report follow-up. Keep outside all historical evaluation."""

import pandas as pd

from .. import minutes
from ..availability import clubs, nba
from . import BASE, cached, download, save


def main():
    d = pd.read_csv(BASE / "nba_minutes.csv.gz").query("out==True and played==1")
    urls = [
        f"https://ak-static.cms.nba.com/referee/injury/Injury-Report_{day}_{hour}PM.pdf"
        for day in sorted(d.date.unique())
        for hour in ["02", "03", "04", "06", "07", "09"]
    ]
    download(urls)
    teams = clubs()
    r = pd.DataFrame(
        [r for url in urls if (b := cached(url)) for r in nba(b, url, teams)]
    )
    expanded = pd.concat([pd.read_csv(BASE / "reports.csv.gz"), r]).drop_duplicates()
    save("followup", expanded, True)
    after = minutes.reports(BASE / "followup.csv.gz")
    q = d[
        ["date", "match", "team", "name", "target", "status", "report_time", "source"]
    ].merge(
        after,
        on=["date", "match", "team", "name"],
        how="left",
        suffixes=("_before", "_after"),
        validate="1:1",
    )
    print(q[["date", "team", "name", "status_after", "report_time_after"]])
    save("late_changes", q, True)
    save(
        "late_summary",
        q.groupby(["status_before", "status_after"], dropna=False)
        .size()
        .reset_index(name="cases"),
    )


if __name__ == "__main__":
    main()
