"""python test_names.py   Which team is meant? The same cases for both basketball models: right or refused, never another team (23 December 2026)."""
import datetime
import gzip
import json
import sys
from pathlib import Path

B = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(B.parents[2]), str(B)]
import colleges  # noqa: E402
import predict as base  # noqa: E402
from ml import boost  # noqa: E402

free = boost.model("Basketball", "free")
FOLDER = Path(free.__file__).parent
NCAA = "Basketball/NCAA Division I Men"
STATE = json.loads(gzip.decompress((B / "params/state_final.json.gz").read_bytes()))["main"]["teams"]
DAY = datetime.date(2026, 12, 16).toordinal()
REPORTED = {"USC Upstate": "South Carolina Upstate Spartans", "UL Lafayette": "Louisiana Ragin' Cajuns", "NC Central": "North Carolina Central Eagles", "Cal": "California Golden Bears",
            "Cal Baptist": "California Baptist Lancers", "Miami Ohio": "Miami (OH) RedHawks", "Texas A&M-CC": "Texas A&M-Corpus Christi Islanders", "Albany": "UAlbany Great Danes"}
ALIKE = {"Miami FL": "Miami Hurricanes", "Miami OH": "Miami (OH) RedHawks", "Miami (OH)": "Miami (OH) RedHawks", "Miami": "Miami Hurricanes", "Miami University": "Miami (OH) RedHawks",
         "Loyola Chicago": "Loyola Chicago Ramblers", "Loyola (IL)": "Loyola Chicago Ramblers", "Loyola Marymount": "Loyola Marymount Lions", "LMU": "Loyola Marymount Lions", "Loyola MD": "Loyola Maryland Greyhounds", "Loyola": None,
         "Saint Joseph's": "Saint Joseph's Hawks", "St. Joseph's": "Saint Joseph's Hawks", "Saint John's": "St. John's Red Storm", "St. John's": "St. John's Red Storm", "St. Mary's": "Saint Mary's Gaels", "Mount St. Mary's": "Mount St. Mary's Mountaineers",
         "UNC": "North Carolina Tar Heels", "UNC Asheville": "UNC Asheville Bulldogs", "UNC Greensboro": "UNC Greensboro Spartans", "UNCG": "UNC Greensboro Spartans", "UNC Wilmington": "UNC Wilmington Seahawks", "NC State": "NC State Wolfpack",
         "North Carolina State": "NC State Wolfpack", "NC A&T": "North Carolina A&T Aggies", "Northern Colorado": "Northern Colorado Bears", "UT Arlington": "UT Arlington Mavericks", "UT Martin": "UT Martin Skyhawks", "UTRGV": "UT Rio Grande Valley Vaqueros",
         "UTSA": "UTSA Roadrunners", "UTEP": "UTEP Miners", "UT": None, "Tennessee-Martin": "UT Martin Skyhawks", "Texas-Arlington": "UT Arlington Mavericks", "UC Davis": "UC Davis Aggies", "UC Irvine": "UC Irvine Anteaters", "UC San Diego": "UC San Diego Tritons",
         "UC Riverside": "UC Riverside Highlanders", "UCSB": "UC Santa Barbara Gauchos", "California": "California Golden Bears", "Cal Poly": "Cal Poly Mustangs", "Cal St Fullerton": "Cal State Fullerton Titans", "CSUN": "Cal State Northridge Matadors",
         "CSU Bakersfield": "Cal State Bakersfield Roadrunners", "Cal State": None, "Southern": "Southern Jaguars", "Southern Illinois": "Southern Illinois Salukis", "Southern Miss": "Southern Miss Golden Eagles", "Southern Utah": "Southern Utah Thunderbirds",
         "Southern Indiana": "Southern Indiana Screaming Eagles", "USC": "USC Trojans", "South Carolina": "South Carolina Gamecocks", "South Carolina State": "South Carolina State Bulldogs", "SC State": "South Carolina State Bulldogs",
         "Louisiana": "Louisiana Ragin' Cajuns", "Lafayette": "Lafayette Leopards", "Louisiana Monroe": "UL Monroe Warhawks", "Louisiana State": "LSU Tigers", "Southeastern Louisiana": "SE Louisiana Lions", "Texas A&M": "Texas A&M Aggies",
         "Texas A&M Commerce": "East Texas A&M Lions", "Prairie View": "Prairie View A&M Panthers", "Boston": None, "Boston College": "Boston College Eagles", "Boston U": "Boston University Terriers", "Connecticut": "UConn Huskies",
         "Central Connecticut": "Central Connecticut Blue Devils", "Massachusetts-Lowell": "UMass Lowell River Hawks", "UMass": "Massachusetts Minutemen", "Houston Baptist": "Houston Christian Huskies", "Houston": "Houston Cougars",
         "Illinois": "Illinois Fighting Illini", "Illinois-Chicago": "UIC Flames", "Illinois St.": "Illinois State Redbirds", "Notre Dame": "Notre Dame Fighting Irish", "North Dakota": "North Dakota Fighting Hawks", "N. Dakota St.": "North Dakota State Bison",
         "Hawaii": "Hawai'i Rainbow Warriors", "Washington University": None, "Mississippi": "Ole Miss Rebels", "Miss. Valley St.": "Mississippi Valley State Delta Devils", "Alabama": "Alabama Crimson Tide", "Alabama St.": "Alabama State Hornets",
         "Alabama Birmingham": "UAB Blazers", "Duke": "Duke Blue Devils", "#5 Duke": "Duke Blue Devils", "Jayhawks": "Kansas Jayhawks", "Bulldogs": None, "Tigers": None, "Duke Tigers": None, "USC Upstart": None, "Kansas Upstate": None,
         "Albany Great Danes": "UAlbany Great Danes", "George Washington Colonials": "George Washington Revolutionaries", "Miami (OH) Redhawks": "Miami (OH) RedHawks", "Saint Francis": None, "St. Francis (PA)": "Saint Francis Red Wolves"}       # the entry of the school that is still played under
OTHER = (("Basketball/NBA", "Boston Red Sox", None), ("Basketball/NBA", "New York Rangers", None), ("Basketball/NBA", "LA Lakers", "Los Angeles Lakers"), ("Basketball/NBA", "NY Knicks", "New York Knicks"), ("Basketball/NBA", "Sixers", "Philadelphia 76ers"),
         ("Basketball/NBA", "Los Angeles Clippers", "LA Clippers"), ("Basketball/WNBA", "Los Angeles Lakers", None), ("Basketball/WNBA", "Las Vegas Raiders", None), ("Basketball/NBL", "Sydney Swans", None), ("Basketball/NBL", "Melbourne Storm", None))


def both(name, pool=NCAA):
    from ml import boost as b
    with b._folder(FOLDER):
        return base.resolve(name, pool, STATE, DAY)[0], free._team(name, M_pool(pool), STATE, DAY)


def M_pool(comp):
    return base.M.pool_of(comp)


def test_reported_names():
    got = {n: both(n) for n in REPORTED}
    assert got == {n: (t, t) for n, t in REPORTED.items()}, {n: v for n, v in got.items() if v != (REPORTED[n],) * 2}


def test_look_alikes():
    got = {n: both(n) for n in ALIKE}
    assert got == {n: (t, t) for n, t in ALIKE.items()}, {n: v for n, v in got.items() if v != (ALIKE[n],) * 2}


def test_every_division_one_school():
    """Full name, name without the nickname and each short name: the right school, for all of them."""
    assert len(colleges.SCHOOLS) == 365 and all(t in STATE[NCAA] for t in colleges.SCHOOLS)
    want = {t: t for t in colleges.SCHOOLS} | {s: t for t, (s, _, _) in colleges.SCHOOLS.items() if s != "Saint Francis"} | colleges.COLLEGE_NAMES       # that one has namesakes: refused without (PA)
    wrong = {n: v for n, t in want.items() if (v := both(n)) != (t, t)}
    assert not wrong, wrong


def test_an_extra_word_is_never_ignored():
    """The cause of the fault: a word that is not the school's. Every school with another school's or a foreign word added is refused or is another real school that has both words."""
    for t, (s, _, _) in colleges.SCHOOLS.items():
        for extra in ("Upstate", "State", "Tech", "Baptist", "Central", "Southern", "Ohio", "Unicorns"):
            for name in (f"{s} {extra}", f"{extra} {s}"):
                got = colleges.find(name, {**{k: v for k, v in STATE[NCAA].items()}})[0]
                if got is not None:
                    have = set(colleges.words(got, True)) | {w for f in (colleges.SCHOOLS[got] if got in colleges.SCHOOLS else ("", [], ""))[2].split(",") for w in colleges.words(f, True)}
                    assert set(colleges.words(name, True)) - {"university"} <= have, (name, got)


def test_other_leagues():
    for pool, name, want in OTHER:
        got = both(name, pool)
        assert got[1] == want and (got[0] == want or want is None), (pool, name, got)


def test_the_reader_sees_the_team_that_was_priced():
    line = [dict(family="WINNER", side="HOME", line="")]
    for comp, home, away, want in (("NCAA", "USC Upstate", "Duke", "'USC Upstate' read as South Carolina Upstate Spartans; 'Duke' read as Duke Blue Devils"), ("NBA", "Lakers", "Boston Celtics", "'Lakers' read as Los Angeles Lakers"),
                                   ("EuroLeague", "Olympiacos", "Real Madrid", "'Olympiacos' read as Olympiacos Piraeus"), ("EuroLeague", "Olympiacos Piraeus", "Real Madrid", None)):
        game = dict(sport="Basketball", competition=comp, home=home, away=away, scheduled_start="2026-12-16T19:40:00-05:00")
        with boost._folder(FOLDER):
            r = free.predict(game, line)[0]
        assert r["p"] is not None and (want in r["basis"] if want else "read as" not in r["basis"]), r["basis"]
    with boost._folder(FOLDER):
        r = free.predict(dict(sport="Basketball", competition="NCAA", home="Loyola", away="Duke", scheduled_start="2026-12-16T19:40:00-05:00"), line)[0]
    assert r["p"] is None and "could be Loyola Chicago or Loyola Maryland or Loyola Marymount" in r["basis"], r["basis"]


def test_a_name_given_up_years_ago_is_not_an_old_rating():
    """"Olympiacos", "Zalgiris" and "Panathinaikos" last played under these exact names around 2008. They must be priced as the club of today, in both models."""
    line = [dict(family="WINNER", side="HOME", line="")]
    with boost._folder(FOLDER):
        for pool, names in ((p, base._old_names(p)) for p in ("Basketball/EuroLeague", "Basketball/EuroCup", "Basketball/NBA", NCAA)):
            assert names and all(base.resolve(old, pool, STATE, DAY)[0] == now for old, now in names.items()), pool
        for old, now in (("Olympiacos", "Olympiacos Piraeus"), ("Zalgiris", "Zalgiris Kaunas"), ("Panathinaikos", "Panathinaikos AKTOR Athens"), ("Alba Berlin", "ALBA Berlin")):
            for model in (base, free):
                a, b = (model.predict(dict(sport="Basketball", competition="EuroLeague", home=n, away="Real Madrid", scheduled_start="2026-12-17T19:00:00Z"), line)[0] for n in (old, now))
                assert a["p"] is not None and a["p"] == b["p"], (model.__name__, old, a, b)


if __name__ == "__main__":
    bad = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("ok", name)
            except AssertionError as e:
                bad += 1
                print("FAILED", name, str(e)[:700])
    sys.exit(bad > 0)
