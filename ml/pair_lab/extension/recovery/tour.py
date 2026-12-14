from . import YEARS, download
from .sources import WIKI


def tour():
    for y in YEARS:
        for r, n in [
            (15, "WTA_125K_series" if y < 2021 else "WTA_125_tournaments"),
            (13, "Laver_Cup"),
            (14, "Next_Generation_ATP_Finals"),
            (17, "ITF_Women%27s_World_Tennis_Tour"),
            (20, "ITF_Men%27s_World_Tennis_Tour"),
        ]:
            if r in (13, 14) and (y < 2017 or y == 2020) or r in (17, 20) and y < 2019:
                continue
            yield r, y, f"{WIKI}{y}_{n}"


def bowl():
    for y in YEARS:
        for r, n in [
            (11, "NCAA_Division_II_Football_Championship_Game"),
            (12, "Amos_Alonzo_Stagg_Bowl"),
            (13, "NAIA_Football_National_Championship"),
            (14, "NJCAA_National_Football_Championship"),
            (7, "German_Bowl"),
            (16, "Italian_Bowl"),
            (17, "Austrian_Bowl"),
        ]:
            yield r, y, f"{WIKI}{y}_{n}"


def other():
    for n in [
        "German_Bowl",
        "Italian_Bowl",
        "Austrian_Bowl",
        "BritBowl",
        "NJCAA_National_Football_Championship",
        "Australian_Football_International_Cup",
        "AFL_Under_18_Championships",
        "Memorial_Cup",
        "List_of_Calder_Cup_champions",
        "List_of_Kelly_Cup_champions",
        "List_of_Allan_Cup_champions",
        "List_of_Stanley_Cup_champions",
        "List_of_NAIA_football_national_champions",
    ]:
        yield WIKI + n


if __name__ == "__main__":
    download([*[u[-1] for f in (tour, bowl) for u in f()], *other()])
