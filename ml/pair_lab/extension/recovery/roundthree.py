from . import YEARS, download
from .roundtwo import euros


def euro_scores():
    for c, y, _ in euros():
        yield (
            c,
            y,
            f"https://api-live.euroleague.net/v2/competitions/{c}/seasons/{c}{y}/games",
        )


def rsssf():
    for y in YEARS:
        for stem, r in [
            ("tablesa/ascup", 13),
            ("tablesa/afcup", 14),
            ("tablesc/cacups", 15),
            ("sacups/sudamcup", 19),
            ("tablesj/jpn", 17),
            ("tablesb/braz", 9),
            ("tablesm/mex", 11),
            ("tablesa/arg", 12),
            ("tabless/scot", 18),
            ("tablest/tur", 20),
            ("tablese/eng", 8),
            ("tablesn/ned", 10),
        ]:
            yield r, y, f"https://www.rsssf.org/{stem}{y}.html"


def mlb():
    for sport in (51, 17, 31):
        for y in YEARS:
            yield (
                sport,
                y,
                f"https://statsapi.mlb.com/api/v1/schedule?sportId={sport}&startDate={y}-01-01&endDate={y}-12-31",
            )


def checks():
    return [
        "https://www.collegefootballdata.com/",
        "https://masseyratings.com/scores.php?s=308075&sub=11590&all=1",
        "https://www.d3football.com/teams/Mount_Union/2019/index",
        "https://www.d2football.com/scores/2019/",
        "https://www.cfl.ca/schedule/2019/",
        "https://www.hockey.com/ahl/teams/rochester-americans/schedule/2018-19",
        "https://www.hockeyarchives.info/Archives.htm",
        "https://www.hockeyarchives.info/Canada.htm",
        "https://www.hockeyarchives.info/AmNord.htm",
        "https://www.hockeyarchives.info/Amerique.htm",
        "https://npb.jp/bis/eng/2019/calendar/index_04.html",
        "https://mykbostats.com/schedule/2019-04",
        "https://www.koreabaseball.com/Schedule/Schedule.aspx",
        "https://basketball.realgm.com/international/league/4/Spanish-ACB/schedules/2019-04-01",
        "https://www.basketball-reference.com/international/spain-liga-acb/2019-schedule.html",
        "https://www.bleague.jp/schedule/?tab=1&year=2019&mon=11",
        "https://www.lnb.fr/elite/calendrier/",
        "https://www.nbl.com.au/schedule",
        "https://www.ausbasket.com/",
        "https://www.footyindustry.com/",
        "https://www.theroar.com.au/afl/aflw-fixture/",
        "https://www.espncricinfo.com/series/sheffield-shield-2015-16-895825/match-schedule-fixtures-and-results",
        "https://www.cricketarchive.com/Archive/Events/",
        "https://www.tennisabstract.com/",
        "https://www.atptour.com/en/scores/archive/australian-open/580/2019/results",
        "https://www.wtatennis.com/tournaments/901/australian-open/2019/scores",
        "https://www.itftennis.com/en/tournament-calendar/mens-world-tennis-tour-calendar/",
        "https://www.rugbyleagueproject.org/competitions/super-league-2019/summary.html",
        "https://www.flashscore.com/basketball/spain/acb-2018-2019/results/",
        "https://www.ultimaterugby.com/womens-six-nations-2019/matches",
        "https://www.collegehockeynews.com/schedules/?season=20182019",
        "https://www.collegehockeystats.net/1819/schedules/BC_M",
        "https://www.baseball-cuba.com/",
        "https://www.rugbyworldcup.com/2019/matches",
        "https://www.livesport.com/football/usa/ncaa-2019/results/",
        "https://www.aflsydney.com.au/fixtures-results/",
        "https://www.playhq.com/",
        "https://www.aflq.com.au/qafl/",
        "https://www.nfl.com/injuries/league/2015/pre1",
        "https://www.prosportstransactions.com/basketball/Search/SearchResults.php?BeginDate=2015-01-01&EndDate=2015-01-31&InjuriesChkBx=yes&Submit=Search",
    ]


if __name__ == "__main__":
    download([*checks(), *(x[-1] for f in (euro_scores, mlb, rsssf) for x in f())])
