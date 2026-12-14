from . import YEARS, download

HA = "https://www.hockeyarchives.info/"
WIKI = "https://en.wikipedia.org/wiki/"
RL = "https://www.rugbyleagueproject.org"
RAG = "https://www.rugbyallgames.com/matchs?competition="
ESPN = "https://site.api.espn.com/apis/site/v2/sports/"
HSTEMS = {
    "Russie": 3,
    "Tcheque": 7,
    "Suisse": 5,
    "Allemagne": 8,
    "Autriche": 12,
    "Norvege": 14,
    "Slovaquie": 11,
    "Danemark": 10,
    "mondial": 2,
    "CHL": 10,
    "Suede": 4,
    "Finlande": 6,
}
AUS = {
    "AFL_Women%27s": 2,
    "VFL": 3,
    "SANFL": 4,
    "WAFL": 5,
    "VFL_Women%27s": 6,
    "SANFL_Women%27s_League": 7,
    "WAFL_Women%27s": 7,
    "TSL": 9,
    "QAFL": 9,
}


def ha_urls():
    return {
        (stem, y): f"{HA}{stem}{y}.htm" for y in range(2015, 2022) for stem in HSTEMS
    }


def aus_urls():
    return {
        (stem, y): f"{WIKI}{y}_{stem}_season"
        for y in YEARS
        for stem in AUS
        if y
        >= (
            2017
            if stem in ("AFL_Women%27s", "SANFL_Women%27s_League")
            else 2019
            if stem == "WAFL_Women%27s"
            else 2016
            if stem == "VFL_Women%27s"
            else 2015
        )
    }


def rugby_urls():
    return {
        (c, y): f"{RAG}{c}&saison={y}-{y + 1}"
        for c in ("top-14", "pro-d2")
        for y in range(2014, 2022)
    }


def espn(s, y):
    return f"{ESPN}{s}/scoreboard?dates={y}0101-{y}1231&limit=2000"


def probes():
    return [
        espn(c, 2019)
        for c in [
            "soccer/jpn.1",
            "football/cfl",
            "basketball/nba-g-league",
            "soccer/afc.champions",
            "rugby/180659",
            "soccer/conmebol.sudamericana",
            "soccer/bra.1",
            "hockey/mens-college-hockey",
        ]
    ] + [
        "https://raw.githubusercontent.com/martj42/international_results/master/results.csv",
        "https://raw.githubusercontent.com/JeffSackmann/tennis_atp/master/atp_matches_2019.csv",
        "https://raw.githubusercontent.com/JeffSackmann/tennis_wta/master/wta_matches_2019.csv",
        "https://raw.githubusercontent.com/openfootball/football.json/master/2019/jp.1.json",
        "https://www.euroleaguebasketball.net/euroleague/game-center/",
        "https://api-live.euroleague.net/v1/schedules?seasonCode=E2018",
        "https://www.nfl.com/injuries/league/2018/reg1",
        "https://statsapi.mlb.com/api/v1/schedule?sportId=51&startDate=2017-01-01&endDate=2017-12-31",
        "https://www.nswrl.com.au/draw/data?competition=162&season=2019&round=1",
        "https://www.qrl.com.au/draw/data?competition=114&season=2019&round=1",
        "https://www.rugbypass.com/results/2019/",
        "https://www.rugbydatabase.co.nz/competition/index.php",
        "https://www.footballdb.com/teams/cfl/toronto-argonauts/results/2019",
        "https://www.worldfootball.net/schedule/jpn-j-league-2019-spieltag/34/",
        "https://stats.ncaa.org/",
        "https://www.hockeydb.com/ihdb/stats/leagues/seasons/ahl19412019.html",
    ]


if __name__ == "__main__":
    download(
        [
            *probes(),
            *(f"{RL}/calendar/{y}/comps.html" for y in YEARS),
            *ha_urls().values(),
            *aus_urls().values(),
            *rugby_urls().values(),
        ]
    )
