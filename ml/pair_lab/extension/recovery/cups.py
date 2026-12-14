from . import YEARS, download
from .sources import WIKI


def ice():
    for y in YEARS:
        for r, n in [
            (9, "Calder_Cup_playoffs"),
            (15, "Kelly_Cup_playoffs"),
            (17, "QMJHL_season"),
            (18, "WHL_season"),
            (19, "OHL_season"),
            (20, "NWHL_season"),
        ]:
            if r in (9, 15) and y == 2020 or (r == 20 and y == 2015):
                continue
            if r == 20 and y == 2021:
                n = "NWHL_(women)_season"
            link = f"{y - 1}%E2%80%93{y % 100:02}_{n}" if r > 15 else f"{y}_{n}"
            yield r, y, WIKI + link


def extra():
    for n in [
        "Calder_Cup",
        "Kelly_Cup",
        "Isobel_Cup",
        "List_of_Memorial_Cup_champions",
        "J._Ross_Robertson_Cup",
        "Ed_Chynoweth_Cup",
        "Gilles-Courteau_Trophy",
        "German_Football_League",
        "Japan_X_Bowl",
        "LFA_(Mexico)",
        "Taz%C3%B3n_M%C3%A9xico",
        "Casque_de_Diamant",
        "List_of_Australian_Football_League_pre-season_and_night_series_premiers",
        "2017_Australian_Football_International_Cup",
        "2017_Australian_Football_International_Cup_%E2%80%93_Men%27s_tournament",
        "List_of_AFL_Sydney_premiers",
        "AFL_Sydney",
        "Premier_15s",
        "Top10_(rugby_union)",
        "Russian_Rugby_Championship",
        "Elite_One_Championship",
        "Elite_Two_Championship",
        "Rugby_league_in_France",
        "Coupe_de_France_Lord_Derby",
        "2021_European_League_of_Football_Championship_Game",
        "Lega_Basket_Serie_A",
        "Basketball_Bundesliga_Finals",
        "Taiwan_Series",
        "Cuban_National_Series",
    ]:
        yield WIKI + n


if __name__ == "__main__":
    download([*[v[-1] for v in ice()], *extra()])
