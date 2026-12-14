from . import download
from .sources import WIKI


def hopman():
    for y in [2015, 2017, 2018, 2019]:
        yield y, f"{WIKI}{y}_Hopman_Cup"


def vic():
    for y in [2015, 2016]:
        yield y, f"{WIKI}{y}_Victorian_Women%27s_Football_League_season"


def extras():
    return [
        WIKI + n
        for n in [
            "Victorian_Women%27s_Football_League",
            "2015_VWFL_season",
            "2016_VWFL_season",
            "2016_VFL_Women%27s_season",
            "2017_AFL_International_Cup",
            "2015_Women%27s_Six_Nations_Championship",
            "2016_Italian_Football_League",
            "Japan_X_Bowl",
            "X_League_(Japan)",
            "Rice_Bowl",
            "Liga_de_F%C3%BAtbol_Americano_Profesional",
            "Taz%C3%B3n_M%C3%A9xico_I",
            "Taz%C3%B3n_M%C3%A9xico_II",
            "Taz%C3%B3n_M%C3%A9xico_III",
            "Taz%C3%B3n_M%C3%A9xico_IV",
            "2018_X-League",
            "2019_X-League",
            "2017_X-League",
            "2016_X-League",
            "2015_X-League",
        ]
    ]


if __name__ == "__main__":
    download([*[v[-1] for f in [vic, hopman] for v in f()], *extras()])
