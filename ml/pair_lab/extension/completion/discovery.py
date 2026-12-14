from . import download

DATABASE = "https://bet-done.com/en/knowledge/databases"


def urls():
    return [
        DATABASE,
        *[
            DATABASE + "/" + s
            for s in [
                "basketball",
                "ice-hockey",
                "baseball",
                "football",
                "rugby",
                "american-football",
                "tennis",
                "australian-football",
                "cricket",
                "hockey",
                "rugby-league",
                "rugby-union",
            ]
        ],
        DATABASE + "/basketball/spain-liga-acb/2019.csv",
        "https://www.top-league.jp/schedule/detail/13041/",
        "https://treizemondial.fr/",
        "https://www.wafl.com.au/competition/colts/2017",
        "https://www.vafa.com.au/news-media/amateur-footballer-record/",
        "https://www.rugbyallgames.com/competitions",
        "https://www.rugbyallgames.com/matchs?competition=rfu-championship&saison=2016-2017",
        "https://www.rugbyallgames.com/matchs?competition=top-10&saison=2017-2018",
        "https://www.rugbyleagueproject.org/competitions/pacific-cup/summary.html",
        "https://www.rugbyleagueproject.org/competitions/",
    ]


if __name__ == "__main__":
    download(urls())
