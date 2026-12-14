import json
import re

from . import YEARS, cached, download
from .sources import RL, WIKI

RUG = "https://api.github.com/repos/transientlunatic/Rugby-Data/git/trees/master?recursive=1"
RANK = {
    "celtic": 7,
    "championship": 12,
    "currie-cup": 10,
    "euro-challenge": 10,
    "euro-champions": 4,
    "japan-league-one": 9,
    "npc": 10,
    "premiership": 8,
    "pro-d2": 11,
    "rugby-championship": 3,
    "rugby-europe-championship": 17,
    "rugby-world-cup": 1,
    "six-nations": 2,
    "super-rugby": 5,
    "top14": 6,
}


def union():
    tree = json.loads(cached(RUG))
    urls = {}
    for item in tree["tree"]:
        p = item["path"]
        m = re.fullmatch(r"json/(.+?)-(\d{4})(?:-(\d{4}))?\.json", p)
        if m and m[1] in RANK and int(m[2]) <= 2021 and int(m[3] or m[2]) >= 2015:
            urls[m[1], int(m[2])] = (
                f"https://raw.githubusercontent.com/transientlunatic/Rugby-Data/{tree['sha']}/{p}"
            )
    return urls


def rl_entries():
    rules = {
        2: r"(?:Holden|Ampol) State Of Origin",
        3: r"(?:First Utility|Betfred) Super League(?: [XVI]+ Finals)?",
        4: "World Cup",
        5: r".+ NRLW Premiership",
        6: r"(?:Coral|Betfred|Ladbrokes) Challenge Cup",
        7: r".+ NSW Cup",
        8: r".*QLD Cup.*",
        9: r"(?:Kingstone Press|Betfred) Championship",
        11: r"(?:Kingstone Press|Betfred) League (?:1|One)",
        12: r".*Women's Super League",
        13: r".*Women's Challenge Cup",
    }
    for y in YEARS:
        raw = cached(f"{RL}/calendar/{y}/comps.html")
        if not raw:
            continue
        for cid, name in re.findall(
            r'<a href="/competitions/(\d+)">(.*?)</a>', raw.decode()
        ):
            for rank, pattern in rules.items():
                if re.fullmatch(pattern, name.strip(), re.IGNORECASE):
                    yield y, rank, name.strip(), f"{RL}/competitions/{cid}"


def results():
    for y, rank, name, url in rl_entries():
        b = cached(url)
        if not b:
            continue
        m = re.search(r'<link rel="canonical" href="([^"]+)"', b.decode())
        if m:
            yield y, rank, name, m[1].replace("summary.html", "results.html")


def state():
    for domain, items in [
        ("www.nswrl.com.au", {162: 14, 159: 16, 144: 17, 143: 18}),
        ("www.qrl.com.au", {179: 15, 114: 8}),
    ]:
        for y in range(2015, 2021):
            for c, rank in items.items():
                yield (
                    y,
                    rank,
                    c,
                    f"https://{domain}/draw/data?competition={c}&season={y}&round=1",
                )


def rounds():
    for y, rank, c, url in state():
        if not cached(url):
            continue
        obj = json.loads(cached(url))
        if str(obj.get("selectedSeasonId")) == str(y) and str(
            obj.get("selectedCompetitionId")
        ) == str(c):
            for r in obj.get("filterRounds", []):
                if str(r["value"]).isdigit():
                    yield y, rank, c, url[:-1] + str(r["value"])


def opfootball():
    for c, r in {
        "jp.1": 17,
        "br.1": 9,
        "ar.1": 12,
        "mx.1": 11,
        "mls": 10,
        "us.1": 10,
        "cn.1": 0,
    }.items():
        if not r:
            continue
        for y in YEARS:
            yield (
                c,
                r,
                y,
                f"https://raw.githubusercontent.com/openfootball/football.json/master/{y}/{c}.json",
            )


def wikis():
    for y in YEARS:
        for name in [
            "CFL",
            "German_Football_League",
            "Italian_Football_League",
            "Austrian_Football_League",
            "X-League",
            "LFA",
            "Chinese_Professional_Baseball_League",
            "KBO_League",
            "Nippon_Professional_Baseball",
        ]:
            if name == "CFL" and y == 2020:
                continue
            yield name, y, f"{WIKI}{y}_{name}_season"


def euros():
    for code in ("E", "U"):
        for y in range(2014, 2022):
            yield (
                code,
                y,
                f"https://api-live.euroleague.net/v1/schedules?seasonCode={code}{y}",
            )


def stage():
    download([RUG])
    extra = [
        "https://api-live.euroleague.net/v1/results?seasonCode=E2018",
        "https://api-live.euroleague.net/v1/results?seasonCode=E2018&gameDay=1",
        "https://live.euroleague.net/api/Boxscore?gamecode=6&seasoncode=E2018",
        "https://api-live.euroleague.net/v2/competitions/E/seasons/E2018/games",
        "https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/master/charting-m-matches.csv",
        "https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/master/charting-w-matches.csv",
        "https://api.github.com/repos/openfootball/football.json/git/trees/master?recursive=1",
        "https://api.github.com/repos/nickth3man/basketball-data-index/git/trees/main?recursive=1",
        "https://www.rsssf.org/tablesa/ascup2019.html",
        "https://www.rsssf.org/tablesa/afcup2019.html",
        "https://www.rsssf.org/sacups/sudamcup2019.html",
        "https://www.rsssf.org/tablesc/cacups2019.html",
        "https://www.rsssf.org/tablese/eng2017.html",
        "https://www.espn.com/college-football/schedule/_/week/1/year/2019/seasontype/2/group/81",
        "https://www.hockeyarchives.info/Canadajunior2019.htm",
    ]
    download(
        [
            *extra,
            *(
                x[-1]
                for f in [state, rl_entries, wikis, euros, opfootball]
                for x in f()
            ),
            *union().values(),
        ]
    )
    download([x[-1] for f in [rounds, results] for x in f()])


if __name__ == "__main__":
    stage()
