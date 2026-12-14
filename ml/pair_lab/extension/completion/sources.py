from . import WIKI, YEARS, download


def split(y):
    return f"{y}%E2%80%93{(y + 1) % 100:02}"


def foreign():
    for y in range(2014, 2022):
        yield "Japan", y, f"https://www.top-league.jp/schedule/{y}/"
        for rank in (1, 2):
            yield (
                f"Elite {rank}",
                y,
                f"https://treizemondial.fr/calendrier-et-resultats-elite-{rank}-{y}-{y + 1}/",
            )
        for c in [
            "japan-rugby-league",
            "championship",
            "premiership-rugby",
            "top-12",
            "top-league",
        ]:
            yield (
                c,
                y,
                f"https://www.rugbyallgames.com/matchs?competition={c}&saison={y}-{y + 1}",
            )


def cups():
    for y in YEARS:
        for r, name in [
            (4, "ACB_playoffs"),
            (11, "CBA_playoffs"),
            (13, "LBA_playoffs"),
            (14, "LNB_Pro_A_playoffs"),
            (15, "Basketball_Bundesliga_playoffs"),
            (16, "ABA_League_playoffs"),
            (17, "VTB_United_League_playoffs"),
            (19, "LKL_playoffs"),
            (
                10,
                "NBA_G_League_playoffs"
                if y >= 2018
                else "NBA_Development_League_playoffs",
            ),
        ]:
            yield r, y, WIKI + str(y) + "_" + name
        for r, name in [
            (4, "ACB_playoffs"),
            (12, "Basketball_Champions_League_playoffs"),
            (11, "Chinese_Basketball_Association_playoffs"),
            (16, "ABA_League_First_Division"),
            (19, "LKL_season"),
        ]:
            yield r, y, WIKI + split(y - 1) + "_" + name


def union():
    for y in range(2014, 2022):
        for r, name in [
            (12, "RFU_Championship"),
            (9, "Top_League"),
            (16, "Premier_15s"),
            (19, "Top12"),
            (19, "Eccellenza"),
        ]:
            if r == 16 and y < 2017:
                continue
            yield r, y, WIKI + split(y) + "_" + name
        if y in [2015, 2016]:
            yield 17, y, WIKI + str(y) + "_European_Nations_Cup_First_Division"
    yield 14, 2021, WIKI + "2021_S%C3%BAper_Liga_Americana_de_Rugby_season"


def aus():
    for y in YEARS:
        for r, n in [
            (8, "TAC_Cup" if y < 2019 else "NAB_League"),
            (11, "TAC_Cup_Girls" if y < 2019 else "NAB_League_Girls"),
            (13, "AFL_Under_18_Championships"),
            (12, "AFL_Women%27s_Under_18_Championships"),
            (16, "Sydney_AFL"),
            (17, "VAFA"),
            (18, "Eastern_Football_League"),
            (19, "Essendon_District_Football_League"),
            (20, "Geelong_Football_League"),
        ]:
            if r in (11, 12) and y < 2017:
                continue
            yield (
                r,
                y,
                WIKI + str(y) + "_" + n + ("_season" if r not in (12, 13) else ""),
            )


def local():
    for y in YEARS:
        for r, n in [
            (4, "Liga_ACB"),
            (13, "Serie_A"),
            (14, "Championnat_de_France_de_basket-ball"),
            (15, "Basketball-Bundesliga"),
            (16, "ABA_liga"),
            (19, "Lietuvos_krep%C5%A1inio_lyga"),
        ]:
            label = {
                4: f"Liga_ACB_{y - 1}-{str(y)[2:]}",
                13: f"Serie_A_{y - 1}-{y}_(pallacanestro_maschile)",
                14: f"{n}_{y - 1}-{y}",
                15: f"{n}_{y - 1}/{str(y)[2:]}",
                16: f"{n}_{y - 1}./{y}.",
                19: f"{y - 1}%E2%80%93{y}_m._LKL_sezonas",
            }[r]
            lang = {4: "es", 13: "it", 14: "fr", 15: "de", 16: "hr", 19: "lt"}[r]
            yield r, y, f"https://{lang}.wikipedia.org/wiki/{label}"


def probes():
    return [
        "https://basketelo.com/data-sources",
        "https://bet-done.com/en/knowledge/databases/basketball/spain-liga-acb",
        "https://www.footyindustry.com/",
        "https://australianfootball.com/leagues",
        "https://www.vafa.com.au/results/",
        "https://www.vafa.com.au/history/",
        "https://www.afl.com.au/talent-league/fixture",
        "https://www.playhq.com/afl/",
        "https://www.wafl.com.au/fixtures-and-results",
        "https://www.footyalmanac.com.au/",
        "https://www.rugbyfancentral.com/rugby-results/archive/?tournament=RFU+Championship",
        "https://www.soccerbase.com/",
        "https://www.footywire.com/",
        "https://www.footyscores.com.au/",
        "https://www.wafootball.com.au/",
        "https://www.sanfl.com.au/",
        "https://www.rugbyleagueproject.org/competitions/women-s-challenge-cup-2019/results.html",
        "https://www.basketball-reference.com/international/",
        "https://stats.wnba.com/",
        "https://www.basketball-reference.com/international/spain-liga-acb/2016-schedule.html",
        "https://www.basketball-reference.com/gleague/years/2018_games.html",
        "https://www.acb.com/calendario/index/temporada_id/2018/competicion_id/1/fase_id/1",
        "https://www.waflfootyfacts.net/colts/",
        "https://www.rugbyasia247.com/",
        "https://www.rugby-japan.jp/match/",
        "https://www.sports-reference.com/",
        "https://www.rugbyeurope.eu/",
        "https://www.basketball-bund.net/",
        "https://www.basketball.de/",
        "https://www.lnb.fr/elite/",
        "https://www.basketballcl.com/en/",
    ]


if __name__ == "__main__":
    download(
        [*probes(), *[v[-1] for fn in [foreign, local, union, cups, aus] for v in fn()]]
    )
