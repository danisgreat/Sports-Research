"""Independent annual totals. Keep original conflicting standings columns."""

import pandas as pd
from bs4 import BeautifulSoup

from . import REPORT, cached, save
from .standings import CODES


def url(y):
    return f"https://en.wikipedia.org/wiki/{y}%E2%80%93{str(y + 1)[-2:]}_NHL_season"


def extract(y):
    codes = {**CODES, "Montreal Canadiens": "MTL"}
    rows = set()
    for t in BeautifulSoup(cached(url(y)), "html.parser").select("table"):
        for r in t.select("tr"):
            cells = [
                v.get_text(strip=True)
                for v in r.find_all(["td", "th"], recursive=False)
            ]
            for i, text in enumerate(cells[:3]):
                names = [k for k in codes if text.endswith(k)]
                if (
                    not names
                    or len(cells) < i + 8
                    or not all(v.isdigit() for v in cells[i + 1 : i + 8])
                ):
                    continue
                gp, w, l, o, _, f, a = map(int, cells[i + 1 : i + 8])
                if 50 <= gp <= 82 and gp == w + l + o:
                    rows.add((y, codes[names[0]], gp, w, f, a, url(y)))
    return sorted(rows)


def main():
    t = pd.DataFrame(
        [r for y in range(2015, 2021) for r in extract(y)],
        columns=[
            "season",
            "team",
            "played",
            "victories",
            "scored_ref",
            "conceded_ref",
            "second",
        ],
    )
    d = pd.read_csv(REPORT / "regular_teams.csv").query("full_window")
    q = d.merge(t, on=["season", "team"], how="outer", validate="1:1")
    print(q[q.played.isna()][["season", "team"]].head(12))
    q["count_confirmed"] = q.observed.eq(q.played)
    q["wins_confirmed"] = q.observed_wins.eq(q.victories)
    q["goals_confirmed"] = q.scored.eq(q.scored_ref) & q.allowed.eq(q.conceded_ref)
    print(q[["count_confirmed", "wins_confirmed", "goals_confirmed"]].sum())
    if q.played.notna().all():
        save("season_review", q)


if __name__ == "__main__":
    main()
