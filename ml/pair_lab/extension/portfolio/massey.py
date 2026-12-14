"""Cross-check round one in both archives."""

import re
from datetime import datetime
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from . import REPORT, cached, download, save
from .coverage import KEY

DRAW = "https://leagueunlimited.com/competition/show/NSWRL-Ron-Massey-Cup/2015/draw/449?round="
CHECK = "https://www.nswrl.com.au/news/2015/03/14/rmc-ss-results-rd-1/"


def main():
    download([CHECK])
    u = DRAW + "59"
    rows = []
    # Some next-round links repeat the first round. Only take the verified table.
    if u:
        download([u])
        b = cached(u)
        h = BeautifulSoup(b, "html.parser")
        for a in h.select('a[href^="/live-update/show/449/"]'):
            if (
                not a.select_one(".draw-game-when")
                or a.select_one(".badge").get_text(strip=True) != "Full time"
            ):
                continue
            dt = a.select_one(".meta").get_text(strip=True)
            date = datetime.strptime(dt + " 2015", "%a %d %b %Y").date()  # noqa: DTZ007
            if date.strftime("%a") != dt[:3]:
                raise ValueError(dt)
            teams = [x.get_text(strip=True) for x in a.select(".match-team-name")]
            scores = [
                int(x.get_text(strip=True)) for x in a.select(".match-team-score")
            ]
            if len(teams) != 2 or len(scores) != 2:
                raise ValueError(u)
            rows.append([str(date), *teams, *scores, urljoin(u, a["href"]), u])
        assert "2015 Round 1:" in h.title.get_text()
    out = pd.DataFrame(
        rows, columns=["date", "a", "b", "score_a", "score_b", "game", "source"]
    )
    assert out.game.is_unique
    check = (
        " ".join(BeautifulSoup(cached(CHECK), "html.parser").stripped_strings)
        .upper()
        .split("##")[0]
    )
    check = re.sub(r"\s+", " ", check)
    first = out[out.source.eq(DRAW + "59")]
    assert len(first) == 5
    for row in first.itertuples():
        for name, score in [(row.a, row.score_a), (row.b, row.score_b)]:
            assert name.upper().replace(" TWO BLUES", "") + " " + str(score) in check, (
                name
            )
    out.loc[first.index, "second_score_source"] = CHECK
    save("massey", out, True)
    save(
        "rounds",
        out.groupby("source")
        .agg(
            first=("date", "min"),
            last=("date", "max"),
            games=("game", "size"),
            checked=("second_score_source", "count"),
        )
        .sort_values("first")
        .reset_index(),
    )
    s = pd.read_csv(REPORT / "register.csv")
    mask = s.remaining & s.sport.eq("Rugby league") & s.year.eq(2015)
    assert mask.sum() == 1
    s.loc[
        mask,
        [
            "proposed",
            "proposed_games",
            "series_source",
            "remaining",
            "nested",
            "action",
        ],
    ] = [
        "Ron Massey Cup",
        len(out),
        "massey",
        False,
        False,
        "Verify all rounds and ranking",
    ]
    save("current", s)
    save("unmatched", s[s.remaining][KEY + ["competition", "status_now", "action"]])
    print(len(out), s.remaining.sum())


if __name__ == "__main__":
    main()
