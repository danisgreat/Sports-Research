from . import WIKI, YEARS, download
from .sources import split


def regional():
    for y in range(2014, 2022):
        yield (
            "Rugby league",
            10,
            y,
            f"https://fr.wikipedia.org/wiki/Championnat_de_France_de_rugby_%C3%A0_XIII_{y}-{y + 1}",
        )
        yield (
            "Rugby league",
            19,
            y,
            f"https://fr.wikipedia.org/wiki/Championnat_de_France_de_rugby_%C3%A0_XIII_de_2e_division_{y}-{y + 1}",
        )
        yield (
            "Rugby union",
            19,
            y,
            f"https://it.wikipedia.org/wiki/{'Eccellenza' if y < 2018 else 'TOP12' if y < 2020 else 'TOP10'}_{y}-{y + 1}_(rugby_a_15)",
        )
        yield (
            "Rugby union",
            20,
            y,
            f"https://ru.wikipedia.org/wiki/%D0%A7%D0%B5%D0%BC%D0%BF%D0%B8%D0%BE%D0%BD%D0%B0%D1%82_%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D0%B8_%D0%BF%D0%BE_%D1%80%D0%B5%D0%B3%D0%B1%D0%B8_{y}",
        )
        yield "Rugby league", 19, y, f"{WIKI}{split(y)}_%C3%89lite_2_season"
    for y in YEARS:
        for rank, stem in [
            (7, f"German_Football_League_{y}"),
            (17, f"Austrian_Football_League_{y}"),
        ]:
            yield "American football", rank, y, "https://de.wikipedia.org/wiki/" + stem
        yield (
            "American football",
            16,
            y,
            f"https://it.wikipedia.org/wiki/Prima_Divisione_FIDAF_{y}",
        )
        yield (
            "American football",
            16,
            y,
            f"https://it.wikipedia.org/wiki/Italian_Football_League_{y}",
        )
        yield (
            "Baseball",
            6,
            y,
            f"https://zh.wikipedia.org/wiki/{y}%E5%B9%B4%E5%8F%B0%E7%81%A3%E5%A4%A7%E8%B3%BD",
        )
        yield (
            "Baseball",
            16,
            y,
            f"https://es.wikipedia.org/wiki/Serie_Nacional_de_B%C3%A9isbol_{y - 1}-{y}",
        )
        yield (
            "Baseball",
            20,
            y,
            f"{WIKI}{split(y - 1)}_Nicaraguan_Professional_Baseball_League_season",
        )


def extra():
    for y in YEARS:
        yield "Rugby league", 13, y, WIKI + f"{y}_Women%27s_Challenge_Cup"
        yield "Rugby league", 20, y, WIKI + f"{y}_New_Zealand_rugby_league_season"
        if y < 2018:
            yield (
                "Rugby league",
                16,
                y,
                WIKI + f"{y}_National_Youth_Competition_(rugby_league)",
            )
        if y < 2020:
            yield "Rugby league", 4, y, WIKI + f"{y}_Pacific_Rugby_League_International"
        yield "Rugby league", 4, y, WIKI + f"{y}_Pacific_Tests"
        if y >= 2017:
            yield "American football", 15, y, WIKI + f"{y}_The_Spring_League_season"
    yield "American football", 6, 2021, WIKI + "2021_European_League_of_Football_season"
    yield "American football", 20, 2021, WIKI + "2021_Fan_Controlled_Football_season"
    yield (
        "Rugby union",
        17,
        2015,
        WIKI + "2014%E2%80%9316_European_Nations_Cup_First_Division",
    )
    yield (
        "Rugby union",
        14,
        2020,
        WIKI + "2020_S%C3%BAper_Liga_Americana_de_Rugby_season",
    )


def alternate():
    return [
        "https://www.rugbyarchive.net/compseasons/25",
        "https://www.scoresway.com/en_GB/rugbyunion/",
        "https://www.footyjumpers.com/",
        "https://www.afl.com.au/talent-league/",
        "https://www.afl.com.au/draft/u18s",
        "https://www.afl.com.au/draft/u18s/fixture",
        "https://www.sportsaustralia.com/",
        "https://australianfootball.com/leagues/season/victorian+football+association/126/premiership+season/2015",
        "https://www.afl.com.au/fixture",
        "https://www.footyalmanac.com.au/2017-vafa-premier-grand-final/",
        "https://www.vafa.com.au/news/",
        "https://www.vafa.com.au/sections/premier/",
        "https://www.vafa.com.au/wp-sitemap.xml",
        "https://www.vafa.com.au/sitemap_index.xml",
        "https://www.geelongadvertiser.com.au/",
        "https://essendondfl.com.au/sitemap_index.xml",
        "https://www.aflbarwon.com.au/",
        "https://www.efnl.org.au/",
        "https://www.aflsydney.com.au/",
        "https://central.rookieme.com/afl/",
        "https://central.rookieme.com/afl/sitemap_index.xml",
        "https://wafootball.com.au/sitemap_index.xml",
        "https://sanfl.com.au/sitemap_index.xml",
        "https://www.afl.com.au/news/",
        "https://www.nswrl.com.au/draw/data?competition=162&season=2017&round=1",
        "https://www.qrl.com.au/draw/data?competition=179&season=2019&round=1",
        "https://www.rugby-league.com/competitions/elite-competitions/womens-challenge-cup/fixtures",
        "https://www.womensrugbyleague.co.uk/",
        "https://www.rugbyleagueproject.org/competitions/women-s-challenge-cup-2019/summary.html",
        "https://www.rugbyleagueproject.org/competitions/pacific-tests-2019/results.html",
        "https://www.rugbyworldcup.com/2019/matches",
        "https://www.rugbyworldcup.com/2015/matches",
    ]


if __name__ == "__main__":
    download([*[v[-1] for f in (regional, extra) for v in f()], *alternate()])
