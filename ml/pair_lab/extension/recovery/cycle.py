from . import YEARS, download
from .sources import WIKI


def tours():
    for y in YEARS:
        for g in "mw":
            t = "atp" if g == "m" else "wta"
            for c in ["doubles", "qual_chall"] if g == "m" else ["qual_itf"]:
                yield (
                    g,
                    c,
                    y,
                    f"https://raw.githubusercontent.com/JeffSackmann/tennis_{t}/master/{t}_matches_{c}_{y}.csv",
                )


def extra():
    for y in YEARS:
        for rank, club in [
            (11, "Ferris_State_Bulldogs"),
            (11, "Minnesota_State_Mavericks"),
            (12, "Wisconsin%E2%80%93Whitewater_Warhawks"),
            (12, "Mary_Hardin%E2%80%93Baylor_Crusaders"),
            (13, "Morningside_Mustangs"),
            (13, "Saint_Francis_Cougars"),
            (13, "Lindsey_Wilson_Blue_Raiders"),
        ]:
            yield rank, y, f"{WIKI}{y}_{club}_football_team"


def more():
    for y in range(2014, 2022):
        for r, n in [
            (4, "ACB"),
            (6, "NBL"),
            (10, "NBA_G_League" if y >= 2017 else "NBA_Development_League"),
            (11, "Chinese_Basketball_Association"),
            (12, "Basketball_Champions_League"),
            (13, "LBA"),
            (14, "LNB_Pro_A"),
            (15, "Basketball_Bundesliga"),
            (16, "ABA_League"),
            (17, "VTB_United_League"),
            (19, "Lietuvos_krep%C5%A1inio_lyga"),
        ]:
            if y < 2016 and r == 12:
                continue
            yield (
                r,
                y,
                f"{WIKI}{y}%E2%80%93{(y + 1) % 100:02}_{n}"
                + ("" if r == 12 else "_season"),
            )


def more_ice():
    for y in range(2014, 2022):
        for r, n in [
            (9, "Toronto_Marlies"),
            (15, "Florida_Everblades"),
            (17, "Quebec_Ramparts"),
            (18, "Calgary_Hitmen"),
            (19, "London_Knights"),
            (20, "Boston_Pride"),
        ]:
            if y == 2014 and r == 20:
                continue
            yield r, y, f"{WIKI}{y}%E2%80%93{(y + 1) % 100:02}_{n}_season"


def leads():
    return [
        "https://www.hockeydb.com/ihdb/stats/leagues/seasons/ahl19412019.html",
        "https://www.hockeyarchives.info/AHL2019.htm",
        "https://www.hockeyarchives.info/Canada2019.htm",
        "https://www.hockeyarchives.info/USA2019.htm",
        "https://www.hockey-reference.com/minors/leagues/ahl/2019.html",
        "https://www.hockeycanada.ca/en-ca/national-championships/men/memorial-cup/2019",
        "https://www.hockeydb.com/ihdb/stats/leagues/seasons/ohl19892019.html",
        "https://www.eliteprospects.com/league/ahl/2018-2019",
        "https://www.rugbyleagueproject.org/competitions/nrlw-premiership-2018/results.html",
        "https://www.rugbyleagueproject.org/competitions/nrlw-premiership-2020/results.html",
        "https://www.rugbyleagueproject.org/competitions/nrlw-premiership-2021/results.html",
        "https://www.basketball-reference.com/international/australia-nbl/2019-schedule.html",
        "https://nbl.com.au/schedule",
        "https://www.nbl.com.au/stats",
        "https://www.basketball.com.au/",
        "https://www.espn.com/nbl/schedule",
        "https://www.cfbdatawarehouse.com/data/div_ii/d2_index.php",
        "https://en.wikipedia.org/wiki/2015%E2%80%9316_Matador_BBQs_One-Day_Cup",
        "https://en.wikipedia.org/wiki/2016%E2%80%9317_Matador_BBQs_One-Day_Cup",
        "https://en.wikipedia.org/wiki/2014%E2%80%9315_Matador_BBQs_One-Day_Cup",
        "https://en.wikipedia.org/wiki/2021_British_%26_Irish_Lions_tour_to_South_Africa",
        "https://raw.githubusercontent.com/sportsdataverse/hoopR/main/README.md",
    ]


if __name__ == "__main__":
    download([*leads(), *(u[-1] for f in [tours, more, extra, more_ice] for u in f())])
