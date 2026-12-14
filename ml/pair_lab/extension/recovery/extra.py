from . import YEARS, download
from .sources import WIKI


def cricket():
    for y in range(2014, 2022):
        for r, n in [
            (11, "Sheffield_Shield_season"),
            (14, "Matador_BBQ%27s_One-Day_Cup"),
            (14, "JLT_One-Day_Cup"),
            (14, "Marsh_One-Day_Cup"),
            (15, "Super_Smash"),
            (16, "Women%27s_Super_Smash"),
            (18, "Syed_Mushtaq_Ali_Trophy"),
        ]:
            if r == 14 and not n.startswith(
                "Matador" if y <= 2016 else "JLT" if y <= 2018 else "Marsh"
            ):
                continue
            yield r, y, f"{WIKI}{y}%E2%80%93{(y + 1) % 100:02}_{n}"


def domestic():
    for y in YEARS:
        for r, n in [
            (6, "European_League_of_Football"),
            (15, "The_Spring_League"),
            (20, "Fan_Controlled_Football"),
        ]:
            if y < (2017 if r == 15 else 2021):
                continue
            yield r, y, f"{WIKI}{y}_{n}_season"


def alternatives():
    for code in ["msl", "wsl", "wtc", "bwt", "pks", "odc", "ssh", "ssm", "sma", "ctc"]:
        yield code, f"https://cricsheet.org/downloads/{code}_json.zip"


if __name__ == "__main__":
    download([t[-1] for f in (alternatives, cricket, domestic) for t in f()])
