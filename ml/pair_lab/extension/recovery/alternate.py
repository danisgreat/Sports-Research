from . import YEARS, download
from .sources import WIKI


def wikipedia():
    single = {
        3: "Calgary_Stampeders",
        4: "North_Dakota_State_Bison_football",
        11: "Northwest_Missouri_State_Bearcats_football",
        12: "Mount_Union_Purple_Raiders_football",
        13: "Marian_Knights_football",
    }
    for y in YEARS:
        for rank, club in single.items():
            if y == 2020 and rank == 3:
                continue
            yield rank, y, f"{WIKI}{y}_{club}_{'season' if rank == 3 else 'team'}"
        for rank, name in [
            (4, "NCAA_Division_I_FCS_football_season"),
            (11, "NCAA_Division_II_football_season"),
            (12, "NCAA_Division_III_football_season"),
            (13, "NAIA_football_season"),
            (14, "NJCAA_football_season"),
        ]:
            yield rank, y, f"{WIKI}{y}_{name}"


def teams():
    for y in YEARS:
        for rank, title in [(4, "World_Baseball_Classic"), (9, "WBSC_Premier12")]:
            if y in ({4: [2017], 9: [2015, 2019]})[rank]:
                yield "Baseball", rank, y, WIKI + str(y) + "_" + title
        for rank, title in [
            (15, "Women%27s_Six_Nations_Championship"),
            (18, "British_%26_Irish_Lions_tour_to_New_Zealand"),
            (13, "Major_League_Rugby_season"),
            (17, "Rugby_Europe_Championship"),
        ]:
            if (
                (rank == 18 and y != 2017)
                or (rank == 13 and y < 2018)
                or (rank == 17 and y < 2017)
            ):
                continue
            yield "Rugby union", rank, y, WIKI + str(y) + "_" + title
        for rank, title in [(3, "FIBA_Basketball_World_Cup"), (20, "AfroBasket")]:
            if (rank == 3 and y == 2019) or (rank == 20 and y in [2015, 2017, 2021]):
                yield (
                    "Basketball",
                    rank,
                    y,
                    WIKI
                    + (str(y) + "_" + title if rank == 3 else title + "_" + str(y)),
                )
        if y in [2016, 2021]:
            yield (
                "Basketball",
                3,
                y,
                WIKI
                + f"Basketball_at_the_{2016 if y == 2016 else 2020}_Summer_Olympics_%E2%80%93_Men%27s_tournament",
            )


def extra():
    return [
        f"https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/master/charting-{g}-stats-Overview.csv"
        for g in "mw"
    ] + [
        "https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/master/charting-m-points-2010s.csv",
        "https://api.github.com/repos/JeffSackmann/tennis_MatchChartingProject/git/trees/master?recursive=1",
        "https://www.hockeyarchives.info/NHL2019.htm",
        "https://www.nfl.com/injuries/league/2019/pre1",
        "https://www.rugby-league.com/match-centre/",
        "https://www.world.rugby/tournaments/rankings/",
        "https://www.basketballcl.com/",
        "https://www.cfbdatawarehouse.com/",
        "https://www.cfl.ca/schedule/2016",
        "https://cricsheet.org/downloads/",
        "https://www.ourfootyteam.com.au/",
        "https://www.allblacks.com/fixtures/",
        "https://www.nfl.com/injuries/league/2019/pre2",
        "https://www.bleague.jp/schedule/?tab=1&year=2017&mon=01",
        "https://www.uscho.com/scoreboard/division-i-men/2019-01-18/",
        "https://www.hockey.com/ahl/scores/2019-01-18",
        "https://www.mlb.com/news/2017-world-baseball-classic-results-c212348224",
        "https://www.rugbypass.com/womens-six-nations/fixtures-results/",
    ]


if __name__ == "__main__":
    download([*extra(), *(t[-1] for f in [wikipedia, teams] for t in f())])
