from bs4 import BeautifulSoup

from . import YEARS, cached, download


def npb():
    for y in YEARS:
        for m in range(3, 12):
            yield y, m, f"https://npb.jp/bis/eng/{y}/calendar/index_{m:02}.html"


def cfl():
    for y in [2015, 2016, 2017, 2018, 2019, 2021]:
        yield y, f"https://www.cfl.ca/schedule/{y}/"


def ncaa():
    for y in range(2014, 2022):
        yield y, f"https://www.collegehockeynews.com/schedules/?season={y}{y + 1}"


def japan():
    for y in range(2016, 2022):
        for m in [1, 2, 3, 4, 5, 6, 9, 10, 11, 12]:
            if (y == 2016 and m < 9) or (y == 2020 and m in [4, 5, 6]):
                continue
            yield y, m, f"https://www.bleague.jp/schedule/?tab=1&year={y}&mon={m}"


def days():
    for y, m, url in japan():
        raw = cached(url)
        if raw:
            for day in sorted(
                {
                    t["data-day"]
                    for t in BeautifulSoup(raw, "html.parser").select("[data-day]")
                }
            ):
                if day.isdigit():
                    yield y, m, int(day), url + "&day=" + day


def misc():
    return [
        "https://college-football-results.com/",
        "https://api.github.com/repos/cjk5642/CFB_all_scores/git/trees/master?recursive=1",
        "https://mykbostats.com/schedule/week_of/2019-04-01",
        "https://mykbostats.com/schedule/2019/week_of/2019-04-01",
        "https://www.hockeyarchives.info/Archives.html",
        "https://www.hockeyarchives.info/archives.htm",
        "https://www.hockeyarchives.info/USA2018.htm",
        "https://www.eliteprospects.com/league/ahl/2018-2019/games",
        "https://www.rugbyarchiv.de/",
        "https://www.rugbyarchive.net/",
        "https://www.rugbyfootballhistory.com/",
        "https://www.allrugby.com/competitions/top-14/calendrier.html",
        "https://www.prosportstransactions.com/football/Search/SearchResults.php?BeginDate=2017-01-01&EndDate=2017-01-31&InjuriesChkBx=yes&Submit=Search",
        "https://www.baseballamerica.com/",
        "https://www.cpbl.com.tw/schedule",
        "https://www.americanfootballinternational.com/",
        "https://www.american-football.com/",
        "https://waflfootyfacts.net/season/games/results.php?Season=2019",
    ]


if __name__ == "__main__":
    download([*misc(), *(t[-1] for f in (npb, cfl, ncaa, japan) for t in f())])
    download([t[-1] for t in days()])
