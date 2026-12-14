from . import WIKI, YEARS, download


def pages():
    for y in YEARS:
        if y != 2020:
            yield "Australian rules", "VAFA", y, f"{WIKI}{y}_VAFA_season"
        for event in [
            "World_Rugby_Under_20_Championship",
            "World_Rugby_Pacific_Nations_Cup",
            "Americas_Rugby_Championship",
            "Rugby_Africa_Cup",
            "National_Rugby_Championship",
            "World_Rugby_Under_20_Trophy",
            "Rugby_Europe_Trophy",
            "Autumn_Nations_Cup",
            "World_Rugby_Nations_Cup",
            "Nations_Cup_(rugby_union)",
        ]:
            if (event == "Autumn_Nations_Cup" and y != 2020) or (
                event == "Americas_Rugby_Championship" and y < 2016
            ):
                continue
            if y >= 2020 and event in [
                "World_Rugby_Under_20_Championship",
                "World_Rugby_Pacific_Nations_Cup",
                "National_Rugby_Championship",
                "World_Rugby_Under_20_Trophy",
                "World_Rugby_Nations_Cup",
                "Nations_Cup_(rugby_union)",
                "Americas_Rugby_Championship",
            ]:
                continue
            name = (
                "Nations Cup"
                if event in ["World_Rugby_Nations_Cup", "Nations_Cup_(rugby_union)"]
                else event.replace("_", " ")
            )
            yield "Rugby union", name, y, f"{WIKI}{y}_{event}"
        for comp in [
            "Arena_Football_League",
            "Indoor_Football_League",
            "Champions_Indoor_Football",
            "National_Arena_League",
            "Professional_Indoor_Football",
            "Canadian_Interuniversity_Sport_football",
            "U_Sports_football",
            "Alliance_of_American_Football",
            "Legends_Football_League",
            "American_Arena_League",
            "China_Arena_Football_League",
        ]:
            if (
                comp == "Arena_Football_League"
                and y >= 2020
                or comp == "Alliance_of_American_Football"
                and y != 2019
                or comp == "National_Arena_League"
                and y < 2017
            ):
                continue
            yield (
                "American football",
                comp.replace("_", " "),
                y,
                f"{WIKI}{y}_{comp}_season",
            )
        if y != 2020:
            yield (
                "American football",
                "University football Canada",
                y,
                f"{WIKI}{50 + y - 2014 - (y > 2020)}{('st' if y == 2015 else 'nd' if y == 2016 else 'rd' if y == 2017 else 'th')}_Vanier_Cup",
            )
        for event in [
            "IFAF_European_Championship",
            "World_University_American_Football_Championship",
            "IFAF_U-19_World_Championship",
            "Koshien_Bowl",
            "IFAF_Women%27s_World_Championship",
        ]:
            if event.startswith("IFAF_Women") and y != 2017:
                continue
            if event.startswith("IFAF_U") and y not in (2016, 2018):
                continue
            yield "American football", event.replace("_", " "), y, f"{WIKI}{y}_{event}"
        for event in [
            "Four_Nations",
            "European_Cup",
            "European_Championship",
            "Auckland_Nines",
            "Rugby_League_Nines_World_Cup",
        ]:
            label = {
                "Auckland_Nines": "NRL_Auckland_Nines",
                "Four_Nations": "Rugby_League_Four_Nations",
                "European_Cup": "European_Cup_(rugby_league)",
                "European_Championship": "Rugby_League_European_Championship",
            }.get(event, event)
            yield "Rugby league", label.replace("_", " "), y, f"{WIKI}{y}_{label}"
    yield (
        "American football",
        "World Games",
        2017,
        WIKI + "American_football_at_the_2017_World_Games",
    )
    for y in [2017, 2019, 2021]:
        yield (
            "Rugby union",
            "Rugby Europe Trophy",
            y,
            f"{WIKI}{y - 1}%E2%80%93{str(y)[-2:]}_Rugby_Europe_Trophy",
        )


if __name__ == "__main__":
    download([a[-1] for a in pages()])
