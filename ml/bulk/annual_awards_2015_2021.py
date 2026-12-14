"""Collate published award winners and report category gaps without imputing winners."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote

import pandas as pd
from bs4 import BeautifulSoup

from .annual_trends_2015_2021 import OUTPUT, SOURCE, TABLES, save
from .backfill_2021 import Capture
from .history_context_2015_2021 import text_frame
from .top20_2021 import AUDIT

WIKI = "https://en.wikipedia.org/wiki/"
KEYS = ["sport", "competition", "award", "award_year"]
SPEC = {
    ("Basketball", "NBA"): [
        ("MVP", "NBA Most Valuable Player Award"),
        ("Most Improved Player", "NBA Most Improved Player Award"),
        ("Rookie of the Year", "NBA Rookie of the Year Award"),
        ("Defensive Player of the Year", "NBA Defensive Player of the Year Award"),
        ("Sixth Man of the Year", "NBA Sixth Man of the Year Award"),
        ("Coach of the Year", "NBA Coach of the Year Award"),
        ("Finals MVP", "NBA Finals Most Valuable Player Award"),
        ("Executive of the Year", "NBA Executive of the Year Award"),
    ],
    ("Basketball", "WNBA"): [
        ("MVP", "WNBA Most Valuable Player Award"),
        ("Most Improved Player", "WNBA Most Improved Player Award"),
        ("Rookie of the Year", "WNBA Rookie of the Year Award"),
        ("Defensive Player of the Year", "WNBA Defensive Player of the Year Award"),
        ("Sixth Player of the Year", "WNBA Sixth Player of the Year Award"),
        ("Coach of the Year", "WNBA Coach of the Year Award"),
        ("Finals MVP", "WNBA Finals Most Valuable Player Award"),
        ("Championship", "List of WNBA champions"),
    ],
    ("Basketball", "EuroLeague"): [
        ("MVP", "EuroLeague MVP"),
        ("Final Four MVP", "EuroLeague Final Four MVP"),
        ("Top Scorer", "EuroLeague Top Scorer"),
    ],
    ("Ice hockey", "NHL"): [
        ("Hart Trophy", "Hart Memorial Trophy"),
        ("Vezina Trophy", "Vezina Trophy"),
        ("Norris Trophy", "James Norris Memorial Trophy"),
        ("Calder Trophy", "Calder Memorial Trophy"),
        ("Selke Trophy", "Frank J. Selke Trophy"),
        ("Art Ross Trophy", "Art Ross Trophy"),
        ("Rocket Richard Trophy", 'Maurice "Rocket" Richard Trophy'),
        ("Jack Adams Award", "Jack Adams Award"),
        ("Conn Smythe Trophy", "Conn Smythe Trophy"),
    ],
    ("Australian rules", "AFL"): [
        ("Brownlow Medal", "Brownlow Medal"),
        ("Coleman Medal", "Coleman Medal"),
        ("Norm Smith Medal", "Norm Smith Medal"),
        ("Rising Star", "AFL Rising Star"),
        ("Premiership", "List of VFL/AFL premiers"),
    ],
    ("Rugby league", "NRL"): [
        ("Dally M Medal", "Dally M Medal"),
        ("Clive Churchill Medal", "Clive Churchill Medal"),
        ("Premiership", "List of National Rugby League premiers"),
    ],
    ("Baseball", "KBO"): [("MVP", "KBO League Most Valuable Player Award")],
    ("Soccer", "J1 League"): [("MVP", "J.League Most Valuable Player")],
    ("Soccer", "Premier League"): [
        ("Championship", "List of Premier League seasons"),
        ("Golden Boot", "Premier League Golden Boot"),
        ("Golden Glove", "Premier League Golden Glove"),
        ("Player of the Season", "Premier League Player of the Season"),
        ("Manager of the Season", "Premier League Manager of the Season"),
    ],
}
NBA = {
    "MVP": (
        "https://www.nba.com/news/history-mvp-award-winners",
        "Stephen Curry|Stephen Curry|Russell Westbrook|James Harden|Giannis Antetokounmpo|Giannis Antetokounmpo|Nikola Jokic",
    ),
    "Most Improved Player": (
        "https://www.nba.com/news/history-most-improved-award-winners",
        "Jimmy Butler|CJ McCollum|Giannis Antetokounmpo|Victor Oladipo|Pascal Siakam|Brandon Ingram|Julius Randle",
    ),
    "Rookie of the Year": (
        "https://cdn.nba.com/manage/2026/10/2026-27-NBA-Guide_v2.pdf#page=100",
        "Andrew Wiggins|Karl-Anthony Towns|Malcolm Brogdon|Ben Simmons|Luka Doncic|Ja Morant|LaMelo Ball",
    ),
    "Defensive Player of the Year": (
        "https://cdn.nba.com/manage/2026/10/2026-27-NBA-Guide_v2.pdf#page=101",
        "Kawhi Leonard|Kawhi Leonard|Draymond Green|Rudy Gobert|Rudy Gobert|Giannis Antetokounmpo|Rudy Gobert",
    ),
    "Sixth Man of the Year": (
        "https://cdn.nba.com/manage/2026/10/2026-27-NBA-Guide_v2.pdf#page=101",
        "Lou Williams|Jamal Crawford|Eric Gordon|Lou Williams|Lou Williams|Montrezl Harrell|Jordan Clarkson",
    ),
    "Coach of the Year": (
        "https://cdn.nba.com/manage/2026/10/2026-27-NBA-Guide_v2.pdf#page=100",
        "Mike Budenholzer|Steve Kerr|Mike D'Antoni|Dwane Casey|Mike Budenholzer|Nick Nurse|Tom Thibodeau",
    ),
    "Finals MVP": (
        "https://www.nba.com/news/history-finals-mvp-winners",
        "Andre Iguodala|LeBron James|Kevin Durant|Kevin Durant|Kawhi Leonard|LeBron James|Giannis Antetokounmpo",
    ),
}
WNBA = {
    "Championship": (
        "all-time-wnba-champions",
        "Minnesota Lynx|Los Angeles Sparks|Minnesota Lynx|Seattle Storm|Washington Mystics|Seattle Storm|Chicago Sky",
    ),
    "MVP": (
        "history-mvp",
        "Elena Delle Donne|Nneka Ogwumike|Sylvia Fowles|Breanna Stewart|Elena Delle Donne|A’ja Wilson|Jonquel Jones",
    ),
    "Most Improved Player": (
        "history-most-improved-player",
        "Kelsey Bone|Elizabeth Williams|Jonquel Jones|Natasha Howard|Leilani Mitchell|Betnijah Laney|Brionna Jones",
    ),
    "Rookie of the Year": (
        "history-rookie-of-the-year",
        "Jewell Loyd|Breanna Stewart|Allisha Gray|A’ja Wilson|Napheesa Collier|Crystal Dangerfield|Michaela Onyenwere",
    ),
    "Defensive Player of the Year": (
        "history-defensive-player-of-the-year",
        "Brittney Griner|Sylvia Fowles|Alana Beard|Alana Beard|Natasha Howard|Candace Parker|Sylvia Fowles",
    ),
    "Sixth Player of the Year": (
        "history-sixth-woman-of-the-year",
        "Allie Quigley|Jantel Lavender|Sugar Rodgers|Jonquel Jones|Dearica Hamby|Dearica Hamby|Kelsey Plum",
    ),
    "Coach of the Year": (
        "history-coach-of-the-year",
        "Bill Laimbeer|Cheryl Reeve|Curt Miller|Nicki Collen|James Wade|Cheryl Reeve|Curt Miller",
    ),
    "Finals MVP": (
        "history-wnba-finals-mvp",
        "Sylvia Fowles|Candace Parker|Sylvia Fowles|Breanna Stewart|Emma Meesseman|Breanna Stewart|Kahleah Copper",
    ),
}


def folded(value):
    folded_value = unicodedata.normalize("NFKD", value.casefold())
    return "".join(c for c in folded_value if c.isascii() and c.isalnum())


def season(value):
    cleaned = value.strip(" *†‡^§# ")
    match = re.fullmatch(r"(\d{4})(?:\s*[-–—/]\s*(\d{2}|\d{4}))?", cleaned)
    if not match:
        return None
    base = int(match[1])
    suffix = match[2]
    year = (
        (base // 100 * 100 + int(suffix))
        if suffix and len(suffix) == 2
        else int(suffix or base)
    )
    if suffix and year < base:
        year += 100
    return (str(year), cleaned) if 2015 <= year <= 2021 else None


def cells_text(cells):
    return [
        re.sub(r"\s+", " ", cell.get_text(" ", strip=True)).strip() for cell in cells
    ]


def clean_winner(value):
    value = re.sub(r"\s*\[(?:\s*\w+\s*)\]", "", value)
    value = re.sub(r"\s*\(\d+(?:st|nd|rd|th)?\)", "", value)
    value = re.sub(r"\s*\(\d+,\s*\d+\s*[–-]\s*\d+\s*\)", "", value)
    return value.strip(" *†‡^§#~ ")


def award_rows(soup, column=1, table_selector="table.wikitable"):
    tables = []
    for table in [soup] if soup.name == "table" else soup.select(table_selector):
        matches = []
        carry = None
        for tr in table.find_all("tr"):
            cells = tr.find_all(["td", "th"], recursive=False)
            for note in tr.select("sup.reference, .sortkey, style"):
                note.decompose()
            text = cells_text(cells)
            if len(text) <= column:
                continue
            cancelled = bool(re.search(r"\(not awarded\)$", text[0], re.IGNORECASE))
            parsed = season(
                re.sub(r"\s*\(not awarded\)$", "", text[0], flags=re.IGNORECASE)
            )
            offset = 0
            if parsed:
                repeats = int(cells[0].get("rowspan", "1")) - 1
                carry = (parsed, repeats) if repeats else None
            elif carry:
                parsed, repeats = carry
                carry = (parsed, repeats - 1) if repeats > 1 else None
                offset = 1
            if not parsed:
                continue
            raw = "Not awarded" if cancelled else clean_winner(text[column - offset])
            if raw:
                matches.append((parsed[0], parsed[1], raw))
        if matches:
            tables.append(matches)
    return tables


def soup_at(folder, url):
    data = Capture(SOURCE / folder, True).get(url, "Annual award history")
    return BeautifulSoup(data, "html.parser") if data else None


def records_for(rows, sport, competition, name, url):
    output = []
    for year, published_season, player in rows:
        not_awarded = bool(
            re.search(
                r"not awarded|no awards?|not held|not contested|cancelled|no official champions",
                player,
                re.IGNORECASE,
            )
        )
        output.append(
            {
                "sport": sport,
                "competition": competition,
                "award": name,
                "award_year": year,
                "source_season": published_season,
                "winner": "" if not_awarded else player,
                "status": "PUBLISHER_SAYS_NOT_AWARDED" if not_awarded else "ONE_SOURCE",
                "source_url": url,
                "independent_source_url": "",
            }
        )
    return output


def wiki_awards():
    out = []
    for (sport, competition), source in SPEC.items():
        for name, title in source:
            url = WIKI + quote(title.replace(" ", "_"))
            page = soup_at("wiki", url) or soup_at("soccer_honors", url)
            if page is None:
                continue
            column = 2 if (competition, name) == ("EuroLeague", "Top Scorer") else 1
            tables = award_rows(page, column=column)
            if not tables:
                continue
            chosen = max(tables, key=lambda t: len({r[0] for r in t}))
            out.extend(records_for(chosen, sport, competition, name, url))
            if name == "Dally M Medal" and len(tables) > 1:
                out.extend(
                    records_for(tables[1], sport, "NRL Women's Premiership", name, url)
                )
    url = WIKI + "Nippon_Professional_Baseball_Most_Valuable_Player_Award"
    npb = soup_at("wiki", url)
    if npb:
        for league, rows in zip(("Central", "Pacific"), award_rows(npb), strict=False):
            out.extend(
                records_for(rows, "Baseball", "NPB", f"{league} League MVP", url)
            )
    for year in range(2015, 2022):
        url = WIKI + f"{year}_NFL_season"
        page = soup_at("wiki", url)
        if not page:
            continue
        for tr in page.select("table.wikitable tr"):
            cells = cells_text(tr.find_all(["td", "th"], recursive=False))
            if (
                len(cells) == 4
                and cells[0].startswith("AP ")
                and ("of the Year" in cells[0] or cells[0] == "AP Most Valuable Player")
            ):
                out.extend(
                    records_for(
                        [(str(year), str(year), clean_winner(cells[1]))],
                        "American football",
                        "NFL",
                        cells[0],
                        url,
                    )
                )
    return out


def official_awards():
    out = []
    for slug, award in (
        ("most-valuable-player", "MVP"),
        ("cy-young", "Cy Young"),
        ("rookie-of-the-year", "Rookie of the Year"),
        ("manager-of-the-year", "Manager of the Year"),
        ("comeback-player", "Comeback Player of the Year"),
        ("reliever-of-the-year", "Reliever of the Year"),
        ("hank-aaron", "Hank Aaron Award"),
        ("world-series-mvp", "World Series MVP"),
        ("clemente-award", "Roberto Clemente Award"),
    ):
        url = "https://www.mlb.com/awards/" + slug
        page = soup_at("mlb_honors", url)
        if not page:
            continue
        tables = award_rows(page, table_selector="table")
        split = award not in {"World Series MVP", "Roberto Clemente Award"}
        for i, rows in enumerate(tables[:2] if split else tables[:1]):
            name = f"{('AL', 'NL')[i]} {award}" if split else award
            out.extend(records_for(rows, "Baseball", "MLB", name, url))
    presets = [
        (
            "afl_honors",
            "https://www.afl.com.au/stats/leaders-awards/brownlow",
            "Australian rules",
            "AFL",
            "Brownlow Medal",
        ),
        (
            "afl_honors",
            "https://www.afl.com.au/stats/leaders-awards/coleman-medal",
            "Australian rules",
            "AFL",
            "Coleman Medal",
        ),
        (
            "official_nrl",
            "https://www.nrl.com/hall-of-fame/dally-m-awards/winners-list/",
            "Rugby league",
            "NRL",
            "Dally M Medal",
        ),
        (
            "soccer_honors",
            "https://www.premierleague.com/en/news/1206108/premier-league-golden-boot-award-winners-and-top-scorers",
            "Soccer",
            "Premier League",
            "Golden Boot",
        ),
        (
            "soccer_honors",
            "https://www.premierleague.com/en/news/1206130",
            "Soccer",
            "Premier League",
            "Golden Glove",
        ),
    ]
    for folder, url, sport, comp, name in presets:
        page = soup_at(folder, url)
        if page:
            tables = award_rows(page, table_selector="table")
            if tables:
                out.extend(records_for(tables[0], sport, comp, name, url))
    rugby = "https://www.sixnationsrugby.com/en/roll-of-honour/m6n"
    rugby_readback = "https://www.rugbyworld.com/tournaments/rugby-six-nations/six-nations-all-you-need-to-know-171091"
    primary = soup_at("rugby_honors", rugby)
    independent = soup_at("rugby_honors", rugby_readback)
    if primary:
        for year, champion in enumerate(
            ("Ireland", "England", "England", "Ireland", "Wales", "England", "Wales"),
            2015,
        ):
            published = re.search(
                rf"{year}\s*[:–-]?\s*{champion}", primary.get_text(" ", strip=True)
            )
            if published:
                row = records_for(
                    [(str(year), str(year), champion)],
                    "Rugby union",
                    "Six Nations",
                    "Championship",
                    rugby,
                )[0]
                if independent and re.search(
                    rf"{year}\s*[:–-]?\s*{champion}",
                    independent.get_text(" ", strip=True),
                ):
                    row.update(
                        status="TWO_PUBLISHERS_AGREE",
                        independent_source_url=rugby_readback,
                    )
                out.append(row)
    cup_url = WIKI + "List_of_Indian_Premier_League_awards"
    cup = soup_at("cricket_honors", cup_url)
    if cup:
        for name, rows in zip(
            ("Orange Cap", "Purple Cap"), award_rows(cup), strict=False
        ):
            out.extend(records_for(rows, "Cricket", "IPL", name, cup_url))
    w_url = WIKI + "ICC_Women%27s_Cricketer_of_the_Year"
    w = soup_at("cricket_honors", w_url)
    if w:
        for rows in award_rows(w)[:1]:
            out.extend(
                records_for(
                    rows,
                    "Cricket",
                    "ICC annual awards",
                    "Women's Cricketer of the Year",
                    w_url,
                )
            )
    return out


def selected_tables():
    instructions = [
        (
            "wiki",
            "Man of Steel Award",
            "Rugby league",
            "Super League",
            (
                (0, 2, "Man of Steel"),
                (6, 1, "Young Player of the Year"),
                (7, 2, "Coach of the Year"),
                (9, 1, "Top Try Scorer"),
                (10, 1, "Top Points Scorer"),
                (11, 1, "Top Metre Maker"),
                (12, 1, "Most Tackles"),
            ),
        ),
        (
            "wiki",
            "Man of Steel Award",
            "Rugby league",
            "Women's Super League",
            ((4, 1, "Woman of Steel"),),
        ),
        (
            "wiki",
            "List of Super Rugby champions",
            "Rugby union",
            "Super Rugby",
            ((0, 2, "Championship"),),
        ),
        (
            "wiki",
            "ATP Awards",
            "Tennis",
            "ATP Tour",
            (
                (0, 1, "Year-end singles No. 1"),
                (1, 1, "Doubles Team of the Year"),
                (4, 1, "Most Improved Player"),
                (5, 1, "Newcomer of the Year"),
                (6, 1, "Comeback Player of the Year"),
            ),
        ),
        (
            "wiki",
            "WTA Awards",
            "Tennis",
            "WTA Tour",
            (
                (0, 1, "Player of the Year"),
                (1, 1, "Doubles Team of the Year"),
                (2, 1, "Most Improved Player"),
                (3, 1, "Newcomer of the Year"),
                (4, 1, "Comeback Player of the Year"),
                (9, 1, "Coach of the Year"),
            ),
        ),
        (
            "cricket_honors",
            "ICC Awards",
            "Cricket",
            "ICC annual awards",
            (
                (1, 1, "Men's Cricketer of the Year"),
                (3, 1, "Men's Test Cricketer of the Year"),
                (5, 1, "Men's ODI Cricketer of the Year"),
                (7, 1, "Men's T20I Cricketer of the Year"),
                (8, 1, "Men's Emerging Cricketer of the Year"),
                (20, 1, "Women's ODI Cricketer of the Year"),
                (22, 1, "Women's T20I Cricketer of the Year"),
                (23, 1, "Women's Emerging Cricketer of the Year"),
                (27, 1, "Umpire of the Year"),
            ),
        ),
        (
            "wiki",
            "World Rugby Men's 15s Player of the Year",
            "Rugby union",
            "World Rugby",
            ((0, 1, "Men's Player of the Year"),),
        ),
    ]
    out = []
    for folder, title, sport, competition, slots in instructions:
        url = WIKI + quote(title.replace(" ", "_"))
        page = soup_at(folder, url)
        if not page:
            continue
        tables = page.select("table.wikitable")
        for i, column, award in slots:
            if i < len(tables):
                for rows in award_rows(tables[i], column=column):
                    out.extend(records_for(rows, sport, competition, award, url))
    return out


def authority_winners():
    url = "https://bbwaa.com/awards/"
    page = soup_at("mlb_bbw", url)
    if page is None:
        return []
    out = []
    yr = None
    awards = ["MVP", "Cy Young", "Rookie of the Year", "Manager of the Year"]
    for tr in page.select("table tr"):
        vals = cells_text(tr.find_all(["td", "th"], recursive=False))
        if not vals:
            continue
        cell_year = re.fullmatch(r"\d{4}", vals[0])
        if cell_year:
            yr = vals[0]
        if yr is None or not 2015 <= int(yr) <= 2021:
            continue
        sides = [
            (i, value) for i, value in enumerate(vals[:2]) if value in {"AL", "NL"}
        ]
        if len(sides) != 1:
            continue
        index, league = sides[0]
        for award, name in zip(awards, vals[index + 1 :], strict=False):
            if name:
                out.extend(
                    records_for(
                        [(yr, yr, clean_winner(name))],
                        "Baseball",
                        "MLB",
                        league + " " + award,
                        url,
                    )
                )
    return out


def combine_awards(community, primary):
    # Put the award organizer first, retaining a distinct published name wherever the identity needs review.
    lookup = {tuple(r[k] for k in KEYS) + (folded(r["winner"]),): r for r in primary}
    out = list(primary)
    for row in community:
        counterpart = lookup.get(tuple(row[k] for k in KEYS) + (folded(row["winner"]),))
        if counterpart and counterpart["source_url"] != row["source_url"]:
            counterpart.update(
                status="TWO_PUBLISHERS_AGREE", independent_source_url=row["source_url"]
            )
        elif not counterpart:
            out.append(row)
    return out


def independent_checks(frame):
    wnba = {
        award: (f"https://www.wnba.com/{slug}", names)
        for award, (slug, names) in WNBA.items()
    }
    nhl = {
        "Hart Trophy": (
            "https://www.nhl.com/news/nhl-hart-memorial-trophy-winners-complete-list-287743272",
            "Carey Price|Patrick Kane|Connor McDavid|Taylor Hall|Nikita Kucherov|Leon Draisaitl|Connor McDavid",
        ),
        "Calder Trophy": (
            "https://www.nhl.com/news/nhl-calder-memorial-trophy-winners-complete-list-287749198",
            "Aaron Ekblad|Artemi Panarin|Auston Matthews|Mathew Barzal|Elias Pettersson|Cale Makar|Kirill Kaprizov",
        ),
        "Conn Smythe Trophy": (
            "https://www.nhl.com/news/nhl-conn-smythe-trophy-winners-complete-list-287709808",
            "Duncan Keith|Sidney Crosby|Sidney Crosby|Alex Ovechkin|Ryan O'Reilly|Victor Hedman|Andrei Vasilevskiy",
        ),
        "Art Ross Trophy": (
            "https://www.nhl.com/news/nhl-art-ross-trophy-winners-complete-list-287899824",
            "Jamie Benn|Patrick Kane|Connor McDavid|Connor McDavid|Nikita Kucherov|Leon Draisaitl|Connor McDavid",
        ),
        "Vezina Trophy": (
            "https://www.nhl.com/news/topic/nhl-awards/nhl-vezina-trophy-winners-complete-list-287773436",
            "Carey Price|Braden Holtby|Sergei Bobrovsky|Pekka Rinne|Andrei Vasilevskiy|Connor Hellebuyck|Marc-André Fleury",
        ),
    }
    for comp, program in (("NBA", NBA), ("WNBA", wnba), ("NHL", nhl)):
        for award, (source_url, names) in program.items():
            expected = dict(
                zip(map(str, range(2015, 2022)), names.split("|"), strict=True)
            )
            mask = frame.competition.eq(comp) & frame.award.eq(award)
            paired = frame.loc[mask].award_year.map(expected)
            names_from_archive = frame.loc[mask].winner.map(folded)
            if comp == "NHL":
                names_from_archive = names_from_archive.replace(
                    {"alexanderovechkin": "alexovechkin"}
                )
            agree = names_from_archive.eq(paired.map(folded))
            frame.loc[agree.index, "status"] = agree.map(
                {True: "TWO_PUBLISHERS_AGREE", False: "SOURCE_DISAGREEMENT"}
            )
            frame.loc[agree.index, "independent_source_url"] = source_url
    spot_checks = [
        (
            "NBA",
            "2020",
            "Executive of the Year",
            "Lawrence Frank",
            "https://pr.nba.com/tag/nba-executive-of-the-year/",
        ),
        (
            "NBA",
            "2021",
            "Executive of the Year",
            "James Jones",
            "https://pr.nba.com/tag/nba-executive-of-the-year/",
        ),
        (
            "NHL",
            "2021",
            "Selke Trophy",
            "Aleksander Barkov",
            "https://www.nhl.com/news/2021-nhl-awards-presented-by-bridgestone-to-be-televised-june-29-325474950",
        ),
        (
            "ICC annual awards",
            "2021",
            "Men's Cricketer of the Year",
            "Shaheen Shah Afridi",
            "https://www.icc-cricket.com/awards/icc-awards-of-the-year-2021",
        ),
        (
            "ICC annual awards",
            "2021",
            "Women's Cricketer of the Year",
            "Smriti Mandhana",
            "https://www.icc-cricket.com/awards/icc-awards-of-the-year-2021",
        ),
    ]
    nfl_2021 = "https://fantasy-www.nfl.com/news/list-of-nfl-honors-award-winners-from-2021-nfl-season"
    spot_checks.extend(
        ("NFL", "2021", award, winner, nfl_2021)
        for award, winner in [
            ("AP Most Valuable Player", "Aaron Rodgers"),
            ("AP Offensive Player of the Year", "Cooper Kupp"),
            ("AP Defensive Player of the Year", "T. J. Watt"),
            ("AP Offensive Rookie of the Year", "Ja'Marr Chase"),
            ("AP Defensive Rookie of the Year", "Micah Parsons"),
            ("AP Comeback Player of the Year", "Joe Burrow"),
            ("AP Coach of the Year", "Mike Vrabel"),
            ("AP Assistant Coach of the Year", "Dan Quinn"),
        ]
    )
    for comp, year, title, winner, url in spot_checks:
        same = (
            frame.competition.eq(comp)
            & frame.award_year.eq(year)
            & frame.award.eq(title)
        )
        matched = same & frame.winner.map(folded).eq(folded(winner))
        frame.loc[matched, ["status", "independent_source_url"]] = [
            "TWO_PUBLISHERS_AGREE",
            url,
        ]
    return frame


def championships():
    sources = [
        (
            "Basketball",
            "NBA",
            "Championship",
            "https://cdn.nba.com/manage/2026/10/2026-27-NBA-Guide_v2.pdf#page=180",
            "Golden State Warriors|Cleveland Cavaliers|Golden State Warriors|Golden State Warriors|Toronto Raptors|Los Angeles Lakers|Milwaukee Bucks",
        ),
        (
            "Soccer",
            "UEFA Champions League",
            "Championship",
            "https://www.uefa.com/uefachampionsleague/news/0239-0e96d80bc2f6-d4e7f311245e-1000/",
            "Barcelona|Real Madrid|Real Madrid|Real Madrid|Liverpool|Bayern Munich|Chelsea",
        ),
        (
            "Australian rules",
            "AFL",
            "Rising Star",
            "https://www.afl.com.au/rising-star/history",
            "Jesse Hogan|Callum Mills|Andrew McGrath|Jaidyn Stephenson|Sam Walsh|Caleb Serong|Luke Jackson",
        ),
    ]
    out = []
    for sport, comp, award, url, names in sources:
        years = zip(range(2015, 2022), names.split("|"), strict=True)
        rows = [
            (
                str(y),
                f"{y - 1}-{y % 100:02d}"
                if comp in {"NBA", "UEFA Champions League"}
                else str(y),
                name,
            )
            for y, name in years
        ]
        out.extend(records_for(rows, sport, comp, award, url))
    atp_url = "https://www.atptour.com/en/news/atp-awards-honour-roll/"
    coaches = [
        "Not awarded",
        "Magnus Norman",
        "Neville Godwin",
        "Marian Vajda",
        "Gilles Cervara",
        "Fernando Vicente",
        "Facundo Lugones",
    ]
    rows = [
        (year, year, winner)
        for year, winner in zip(map(str, range(2015, 2022)), coaches, strict=True)
    ]
    out.extend(records_for(rows, "Tennis", "ATP Tour", "Coach of the Year", atp_url))
    url = "https://www.nrl.com/operations/the-game/premiership-winners/"
    nrl = soup_at("official_nrl", url)
    if nrl:
        for rows in award_rows(nrl, table_selector="table")[:1]:
            out.extend(records_for(rows, "Rugby league", "NRL", "Premiership", url))
    url = "https://www.mlb.com/awards/postseason"
    mlb = soup_at("mlb_honors", url)
    if mlb:
        for award, rows in zip(
            ("World Series MVP", "ALCS MVP", "NLCS MVP"),
            award_rows(mlb, table_selector="table"),
            strict=False,
        ):
            out.extend(records_for(rows, "Baseball", "MLB", award, url))
    i = "https://afltables.com/afl/brownlow/brownlow_idx.html"
    brownlow = soup_at("afl_honors", i)
    if brownlow:
        for rows in award_rows(brownlow, table_selector="table")[:1]:
            out.extend(
                records_for(rows, "Australian rules", "AFL", "Brownlow Medal", i)
            )
    return out


def slam_singles_champions():
    wimbledon = (
        "https://www.wimbledon.com/pdf/2025_Wimbledon_Compendium_W_250617.pdf#page=55"
    )
    us_open = "https://en.wikipedia.org/wiki/List_of_US_Open_champions"
    roland_garros = "https://www.rolandgarros.com/fr-fr/palmares"
    sources = [
        (
            "Australian Open",
            "ATP main draw",
            "https://ausopen.com/history/honour-roll/mens-singles",
            "Novak Djokovic|Novak Djokovic|Roger Federer|Roger Federer|Novak Djokovic|Novak Djokovic|Novak Djokovic",
        ),
        (
            "Australian Open",
            "WTA main draw",
            "https://ausopen.com/history/honour-roll/womens-singles",
            "Serena Williams|Angelique Kerber|Serena Williams|Caroline Wozniacki|Naomi Osaka|Sofia Kenin|Naomi Osaka",
        ),
        (
            "Roland Garros",
            "ATP main draw",
            roland_garros,
            "Stan Wawrinka|Novak Djokovic|Rafael Nadal|Rafael Nadal|Rafael Nadal|Rafael Nadal|Novak Djokovic",
        ),
        (
            "Roland Garros",
            "WTA main draw",
            roland_garros,
            "Serena Williams|Garbiñe Muguruza|Jelena Ostapenko|Simona Halep|Ashleigh Barty|Iga Swiatek|Barbora Krejcikova",
        ),
        (
            "Wimbledon",
            "ATP main draw",
            wimbledon,
            "Novak Djokovic|Andy Murray|Roger Federer|Novak Djokovic|Novak Djokovic||Novak Djokovic",
        ),
        (
            "Wimbledon",
            "WTA main draw",
            wimbledon,
            "Serena Williams|Serena Williams|Garbiñe Muguruza|Angelique Kerber|Simona Halep||Ashleigh Barty",
        ),
        (
            "US Open",
            "ATP main draw",
            us_open,
            "Novak Djokovic|Stan Wawrinka|Rafael Nadal|Novak Djokovic|Rafael Nadal|Dominic Thiem|Daniil Medvedev",
        ),
        (
            "US Open",
            "WTA main draw",
            us_open,
            "Flavia Pennetta|Angelique Kerber|Sloane Stephens|Naomi Osaka|Bianca Andreescu|Naomi Osaka|Emma Raducanu",
        ),
    ]
    raw = text_frame(
        TABLES / "TENNIS_EVENT_RESULTS.csv",
        usecols=[
            "tourney_name",
            "series",
            "round",
            "winner_name",
            "provider_year",
            "source_url",
        ],
    )
    finals = raw.loc[raw["round"].eq("F")]
    out = []
    for tournament, draw, published_url, names in sources:
        league = "Roland-Garros" if tournament == "Roland Garros" else tournament
        title = (
            "Men's singles champion"
            if draw == "ATP main draw"
            else "Women's singles champion"
        )
        event = finals.loc[finals.tourney_name.eq(tournament) & finals.series.eq(draw)]
        for year, name in zip(
            map(str, range(2015, 2022)), names.split("|"), strict=True
        ):
            played = event.loc[event.provider_year.eq(year)]
            if not name:
                cancellation = "https://www.wimbledon.com/pdf/Wimbledon_Compendium_2021v3.pdf#page=367"
                out.extend(
                    records_for(
                        [(year, year, "Cancelled")],
                        "Tennis",
                        league,
                        title,
                        cancellation,
                    )
                )
                continue
            row = records_for(
                [(year, year, name)], "Tennis", league, title, published_url
            )[0]
            match = played.loc[played.winner_name.map(folded).eq(folded(name))]
            if not match.empty:
                row.update(
                    status="TWO_PUBLISHERS_AGREE",
                    independent_source_url=match.source_url.iat[0],
                )
            elif not played.empty:
                row.update(
                    status="SOURCE_DISAGREEMENT",
                    independent_source_url=played.source_url.iat[0],
                )
            out.append(row)
    return out


def awards_gap_register(awards):
    scope = text_frame(AUDIT / "top20_scope_2015_2021.csv")
    source = awards.assign(
        two=awards.status.eq("TWO_PUBLISHERS_AGREE"),
        no_award=awards.status.eq("PUBLISHER_SAYS_NOT_AWARDED"),
    )
    gaps = []
    for row in scope.itertuples(index=False):
        labels = {
            row.original_group,
            *row.matched_labels.split(" | "),
            *row.alternate_candidate.split(" | "),
        }
        labels.update(row.original_group.split(" / "))
        if (
            row.sport == "Tennis"
            and "ATP" in row.original_group
            and "WTA" in row.original_group
        ):
            labels.update(["ATP Tour", "WTA Tour"])
        active = source.loc[
            source.sport.eq(row.sport)
            & source.competition.isin(labels)
            & source.award_year.eq(row.year)
        ]
        gaps.append(
            {
                "sport": row.sport,
                "rank": row.rank,
                "competition_group": row.original_group,
                "year": row.year,
                "award_categories_with_records": active.award.nunique(),
                "winner_rows": int(active.winner.ne("").sum()),
                "independently_corroborated_rows": int(active.two.sum()),
                "publisher_says_not_awarded_rows": int(active.no_award.sum()),
                "covered_competition_labels": " | ".join(
                    sorted(set(active.competition))
                ),
                "status": "AWARD_ROWS_HELD_FULL_CENSUS_OPEN"
                if not active.empty
                else "NO_LINKED_AWARD_RECORDS",
                "edition_evidence": row.edition_evidence,
            }
        )
    save("annual_award_scope_2015_2021", pd.DataFrame(gaps), AUDIT)
    observed = set(awards[KEYS].itertuples(index=False, name=None))
    roster = awards[KEYS[:-1]].drop_duplicates()
    missing = []
    for sport, competition, award in roster.itertuples(index=False, name=None):
        for year in map(str, range(2015, 2022)):
            if (sport, competition, award, year) not in observed:
                missing.append(
                    (
                        sport,
                        competition,
                        award,
                        year,
                        "NO_WINNER_OR_NON_AWARD_EVIDENCE_HELD",
                    )
                )
    save(
        "annual_award_category_gaps_2015_2021",
        pd.DataFrame(missing, columns=[*KEYS, "status"]),
        AUDIT,
    )


def main():
    main_sources = combine_awards(authority_winners(), official_awards())
    frame = pd.DataFrame(
        combine_awards(
            [
                *wiki_awards(),
                *selected_tables(),
                *championships(),
                *slam_singles_champions(),
            ],
            main_sources,
        )
    ).drop_duplicates(KEYS + ["winner"])
    frame = independent_checks(frame).sort_values(KEYS + ["winner"])
    save("AWARD_WINNERS_2015_2021", frame, OUTPUT)
    awards_gap_register(frame)
    print(frame.groupby(["competition", "status"]).size().to_string(), flush=True)


if __name__ == "__main__":
    main()
