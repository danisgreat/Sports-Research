"""Match the club's date evidence with the association's published results."""

import pandas as pd
import pymupdf
from bs4 import BeautifulSoup

from . import OUT, cached, save

ROOT = "https://stmaryssc.com/"
HANDBOOK = "https://qfnc.com.au/wp-content/uploads/2021/09/AFL-Barwon-Handbook_2021.pdf"


def notice(path, *phrases):
    u = ROOT + path + "/"
    h = BeautifulSoup(cached(u), "html.parser").select_one("article")
    body = " ".join(" ".join(h.stripped_strings).split()).lower()
    for x in phrases:
        if x.lower() not in body:
            raise ValueError((path, x))
    return u, pd.Timestamp(h.find("time")["datetime"])


def finals():
    records = pd.read_csv(OUT / "resolution/geelong_undated.csv").set_index("year")
    for year, path in [
        (2016, "2016/09/senior-football-team-going-grand-final-glory"),
        (2017, "2017/09/grand-final-week-2"),
    ]:
        u, t = notice(path, "Saturday", "Grand Final", "Senior")
        d = t.date() + pd.Timedelta(days=5 - t.weekday())
        assert 0 < 5 - t.weekday() < 5
        r = records.loc[year]
        assert r.runner_up == "St Mary’s"
        yield {
            "year": year,
            "date": d.isoformat(),
            "a": r.winner,
            "b": r.runner_up,
            "score_a": r.score_a,
            "score_b": r.score_b,
            "stage": "senior grand final",
            "method": "Saturday following dated club notice, matched to annual final",
            "notice": u,
            "published": t.isoformat(),
            "reference": r.source,
            "extra": r.reference,
            "venue": "Simonds Stadium",
            "start_local": "14:10" if year == 2017 else None,
        }
    u, t = notice(
        "2018/07/worksafe-game-of-the-month-july-29",
        "Sunday July 29",
        "Senior Football",
    )
    post, after = notice("2018/08/worksafe-game-of-the-month", "hosted", "Tom Hawkins")
    assert t.date() < pd.Timestamp("2018-07-29").date() < after.date()
    yield {
        "year": 2018,
        "date": "2018-07-29",
        "a": "St Mary’s",
        "b": "Lara",
        "stage": "WorkSafe Game of the Month",
        "method": "dated club announcement, opposition from fixture and follow-up confirms hosting",
        "notice": u,
        "published": t.isoformat(),
        "reference": post,
        "extra": "https://www.countryfootyscores.com/from-the-papers/28-south-west-news/24544-worksafe-game-of-the-month-returns-for-2018.html",
    }
    post, after = notice(
        "2021/04/a-night-of-celebrations",
        "last weekend",
        "football and netball wins over Leopold",
    )
    with pymupdf.open(stream=cached(HANDBOOK), filetype="pdf") as pdf:
        s = " ".join(pdf[3].get_text().split())
        assert "Saturday 10 GFNL Round 1 - St Albans v Colac / St Mary's v Leopold" in s
    assert after.date() == pd.Timestamp("2021-04-16").date()
    yield {
        "year": 2021,
        "date": "2021-04-10",
        "a": "St Mary’s",
        "b": "Leopold",
        "stage": "round 1",
        "method": "handbook fixture and subsequent club account of football and netball wins, no senior score",
        "notice": post,
        "published": after.isoformat(),
        "reference": HANDBOOK + "#page=4",
        "extra": "https://timesnewsgroup.com.au/geelongtimes/sport/torquay-to-kick-off-bfnl-season-on-good-friday/",
        "venue": "Anthony Costa Oval",
    }


if __name__ == "__main__":
    d = pd.DataFrame(finals())
    d["exact_score"] = d.score_a.notna() & d.score_b.notna()
    d["eligible_for_training"] = False
    print(d[["date", "a", "b", "score_a", "score_b"]])
    save("geelong", d)
