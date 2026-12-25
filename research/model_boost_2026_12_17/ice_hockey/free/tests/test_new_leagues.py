"""Run from anywhere: python test_new_leagues.py   (added ice hockey leagues, predict_leagues.py; and the ELJ name fix in predict_free.py)"""
import json
import sys
from pathlib import Path

import numpy as np

FREE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FREE), str(FREE / "retrain")]
import predict_free as F      # noqa: E402
import predict_leagues as N   # noqa: E402

T = "2026-12-23T18:00:00+00:00"
P = N._params()
LEAGUES = [c for c in P["mix"] if c != "_other"]


def c(fam, side, line="", endpoint=""):
    return dict(family=fam, side=side, line=str(line), endpoint=endpoint)


BOARD = [c("WINNER", "HOME"), c("WINNER", "AWAY"), *[c("HANDICAP", s, k) for s in ("HOME", "AWAY") for k in (-2.5, -1.5, -1, 1, 1.5, 2.5)],
         *[c("TOTAL", s, k) for s in ("OVER", "UNDER") for k in (4.5, 5, 5.5, 6.5)]]


def clubs(comp):
    """Two clubs of the league seen in the last 60 days of its results on file, the busiest first."""
    tm = P["final"]["v4"]["teams"][comp]
    end = max(v[2] for v in tm.values())
    t = {k: v for k, v in tm.items() if v[3] >= 5 and v[2] > end - 60}
    return sorted(t, key=lambda k: (-t[k][3], k))[:2]


def game(comp, home=None, away=None, **k):
    a, b = clubs(comp)
    return dict(sport="Ice Hockey", competition=comp, home=home or a, away=away or b, scheduled_start=T, **k)


def test_served_leagues_are_untouched():
    for comp, h, a in (("NHL", "PHI Flyers", "NY Rangers"), ("AHL", "Hershey Bears", "Providence Bruins"), ("KHL", "CSKA Moscow", "Ak Bars Kazan"),
                       ("SHL", "Frolunda", "Brynas IF"), ("Czech Extraliga", "Sparta Praha", "Kometa Brno"), ("GERMANY: DEL", "Kolner Haie", "Eisbaren Berlin"),
                       ("Moon League", "A", "B"), ("NHL", "Nowhere Unicorns", "NY Rangers"), (None, None, None)):
        g = dict(sport="Ice Hockey", competition=comp, home=h, away=a, scheduled_start=T)
        assert N.predict(g, BOARD) == F.predict(g, BOARD), comp
    assert N.predict(None, BOARD) == F.predict(None, BOARD) and N.joint(None) is None


def test_every_added_league_is_priced_from_its_own_clubs():
    for comp in LEAGUES:
        r = N.predict(game(comp), BOARD)
        assert all(0 < x["p"] < 1 for x in r) and r[0]["basis"].startswith(comp + ": "), (comp, r[0]["basis"])
        assert abs(r[0]["p"] + r[1]["p"] + r[0]["p_push"] - 1) < 1e-6 and (r[0]["p_push"] == 0 or comp == "NCAA Division I Men")      # only US college games can end level
        j = N.joint(game(comp))
        t = j["home"] + j["away"]
        won = [g["rh"] + g["ra"] + (g["rh"] == g["ra"]) for g in N._recent() if g["comp"] == comp]       # league average of real results in 2026
        assert abs(j["w"].sum() - 1) < 1e-9 and abs(float(j["w"] @ t) - np.mean(won)) < 1.5, comp
        over, under = N.predict(game(comp), [c("TOTAL", "OVER", 5), c("TOTAL", "UNDER", 5)])
        assert abs(over["p"] + under["p"] + over["p_push"] - 1) < 1e-6


def test_prices_never_matter():
    for comp in LEAGUES[:3]:
        a = N.predict(game(comp), BOARD)
        b = N.predict(game(comp, price="1.9", odds=2.1, opener="-1.5", lines=["Home -1.5 @ 1.71"]), [dict(r, price="1.4", odds="-150") for r in BOARD])
        assert [r["p"] for r in a] == [r["p"] for r in b]


def test_every_game_is_filed_once_and_under_the_local_day():
    """No two games with the same league, date, home and away; the date is the league's local day of the start time wherever that is known."""
    import csv, gzip, io
    text = gzip.decompress((FREE / "params/hockey_leagues_recent.csv.gz").read_bytes()).decode("utf8")
    rows = list(csv.DictReader(io.StringIO(text)))
    keys = [(r["comp"], r["day"], r["home"], r["away"]) for r in rows if not r["lo"]]          # a game without a printed day sits on its last possible day: the next test
    assert len(keys) == len(set(keys)), len(keys) - len(set(keys))
    timed = [r for r in rows if r["ts"]]
    assert len(timed) >= 90 and "Norway EHL" in {r["comp"] for r in timed}         # the other permitted sources print a local date, no start time
    wrong = [r for r in timed if N.new._day(N.local_day(r["comp"], r["ts"])) != int(r["day"])]
    assert not wrong, (len(wrong), wrong[:2])


def test_a_game_without_a_printed_day_counts_only_after_its_last_possible_day():
    rows = [g for g in N._recent() if g["lo"] is not None]
    assert len(rows) > 50 and all(g["lo"] <= g["day"] <= P["state_day"] for g in rows)
    import engine as E, pandas as pd
    q = {**E.FIXED, **E.served_settings("KHL")}
    row = lambda day, h, a, x, y, lo=None: dict(day=day, comp="KHL", pool="KHL", stage="REG", home=h, away=a, reg_h=x, reg_a=y, neutral=0, xg_h=np.nan, xg_a=np.nan, sa_h=np.nan, sa_a=np.nan, lo=day if lo is None else lo)
    base = [row(20000 + 3 * i, "A" if i % 2 else "B", "B" if i % 2 else "A", 3, 2) for i in range(12)]
    with_it = E.ratings(pd.DataFrame(sorted(base + [row(20021, "A", "B", 9, 0, 20015)], key=lambda r: r["day"])).reset_index(drop=True), q)
    without = E.ratings(pd.DataFrame(base), q)
    d = np.array(sorted([r["day"] for r in base] + [20021])); a = with_it["lh"][[i for i, r in enumerate(sorted(base + [row(20021, "A", "B", 9, 0, 20015)], key=lambda r: r["day"])) if r["reg_h"] != 9]]
    day = np.array([r["day"] for r in base])
    assert np.allclose(a[day <= 20021], without["lh"][day <= 20021], atol=0) and (np.abs(a[day > 20021] - without["lh"][day > 20021]) > 1e-6).all()
    R = N.new.Rater(q)
    for dy in sorted(set(d)):
        R.day(int(dy), [dict(comp="KHL", stage="REG", home=r["home"], away=r["away"], neutral=False, rh=r["reg_h"], ra=r["reg_a"], xh=None, xa=None, sh=None, sa=None, lo=r["lo"]) for r in base + [row(20021, "A", "B", 9, 0, 20015)] if r["day"] == dy])
    T = E.ratings(pd.DataFrame(sorted(base + [row(20021, "A", "B", 9, 0, 20015)], key=lambda r: r["day"])).reset_index(drop=True), q, keep=True)[1]["teams"]
    assert all(np.allclose(R.teams["KHL"][k], T[k], atol=1e-9) for k in "AB")


def test_national_teams_share_ratings_only_with_each_other():
    """World Championship and Olympics are one set of ratings of 23 national teams; no club, women's or youth side is in it, and asking for one gives no number."""
    import engine as E
    assert F.POOL == E.POOL == {"NHL Preseason": "NHL", "Winter Olympics (men)": "IIHF World Championship"}
    tm = P["final"]["v4"]["teams"]
    assert {"Canada", "USA", "Czechia", "Finland"} <= set(tm["IIHF World Championship"]) and len(tm["IIHF World Championship"]) < 30 and not set(tm["IIHF World Championship"]) & set(tm["Champions Hockey League"])
    look = lambda comp, h, a, **k: N.predict(dict(sport="Ice Hockey", competition=comp, home=h, away=a, scheduled_start="2027-05-15T18:00:00+00:00", **k), BOARD)
    r = look("WORLD: World Championship", "Czech Republic", "United States")
    assert r[0]["p"] is not None and "Czechia v USA" in r[0]["basis"] and [x["p"] for x in r] == [x["p"] for x in look("IIHF World Championship", "Czechia", "USA", neutral=True)]      # always neutral ice
    a, b = look("World Championship", "Canada", "Finland"), look("World Championship", "Finland", "Canada")
    assert abs(a[0]["p"] - b[1]["p"]) < .02
    for comp, h, w in (("World Championship Women", "Canada W", "USA W"), ("World Championship", "Canada W", "USA W"), ("World Junior Championship", "Canada U20", "USA U20"), ("World Championship Division I", "Poland", "Japan"), ("Winter Olympics", "Canada", "USA"),
                       ("Champions Hockey League", "Canada", "USA"), ("World Championship", "Davos", "Berlin")):
        assert look(comp, h, w)[0]["p"] is None, (comp, h, w)


def test_table_marks():
    """Play-off-only leagues, games without a 60-minute score and the reasons stay in the file; the refit reads only the rows marked rated."""
    table = FREE.parents[4] / "data/ice_hockey/final_training/training_table.csv.gz"
    if not table.exists():
        return
    import engine as E, pandas as pd, table_refit as TR
    d = pd.read_csv(table, low_memory=False); used = E.load(table)
    assert len(used) == (d.use == "rated").sum() and not set(used.comp) & set(TR.PLAYOFF_ONLY) and set(TR.PLAYOFF_ONLY) - {"MHL", "Italy IHL"} <= set(N.LEFT_OUT)
    r = d[d.use == "rated"]
    assert r[["reg_h", "reg_a", "final_h", "final_a"]].notna().all().all() and ((r.reg_h <= r.final_h) & (r.reg_a <= r.final_a)).all()
    level = r.decided.isin(["OT", "SO"])
    assert (r.reg_h == r.reg_a)[level].all() and ((r.final_h - r.final_a).abs() == 1)[level].all() and ((r.reg_h == r.final_h) & (r.reg_a == r.final_a))[~level].all()
    assert (d.date_from.isna() | ((d.date_from <= d.date_to) & (d.date_to == d.date))).all() and used.bounded.sum() == r.date_from.notna().sum()
    dated = d[d.date_from.isna()]
    first = dated.comp.isin(E.ORIGINAL)
    assert not dated[~first].duplicated(["comp", "date", "home", "away"]).any() and not dated[first & dated.ts.notna()].duplicated(["comp", "ts", "home", "away"]).any() and not dated[first & dated.ts.isna()].duplicated(["comp", "date", "home", "away"]).any()
    assert not [c for c in d.columns if any(w in c.lower() for w in ("price", "odds", "line", "close"))]


def test_a_table_with_utc_days_or_doubles_cannot_be_loaded():
    import pandas as pd, table as L
    ok = pd.DataFrame([dict(comp="NCAA Division I Men", date="2026-12-11", ts=1797044700.0, home="A", away="B"), dict(comp="NCAA Division I Men", date="2026-12-12", ts=None, home="A", away="B")])   # 12 Dec 03:05 UTC = 11 Dec, 22:05 in New York
    L.check_dates(ok)
    for bad in (ok.assign(date=["2026-12-12", "2026-12-13"]), pd.concat([ok, ok.iloc[1:]])):
        try:
            L.check_dates(bad)
        except ValueError:
            continue
        raise AssertionError("a wrong table was accepted")


def test_rest_counts_local_evenings():
    """Two games on two evenings are one day apart, although the second one starts on the next UTC day; a matinee after an evening too."""
    assert N._when(dict(scheduled_start="2026-12-13T03:05:00+00:00"), "NCAA Division I Men")[0] == N.new._day(N.dt.date(2026, 12, 12))
    seen = 0
    recent = sorted((g for g in N._recent() if g["comp"] == "NCAA Division I Men" and g["day"] > P["state_day"] - 60), key=lambda g: g["day"])
    last = {}
    for g in recent:
        a, b = last.get((g["comp"], g["home"])), last.get((g["comp"], g["away"]))
        if a and b and seen < 40:
            day = N.new.EPOCH + N.dt.timedelta(days=g["day"])
            for clock in ("14:05:00", "20:05:00"):
                q = N.predict(dict(sport="Ice Hockey", competition=g["comp"], home=g["home"], away=g["away"], scheduled_start=f"{day}T{clock}-05:00"), BOARD[:1], day.isoformat())[0]
                if q["p"] is not None:
                    assert f"rest {min(g['day'] - a, 30)} v {min(g['day'] - b, 30)} days" in q["basis"], (g, q["basis"])
                    seen += 1
        last[g["comp"], g["home"]] = last[g["comp"], g["away"]] = g["day"]
    assert seen >= 20, seen


def test_basis_says_what_is_not_known():
    """Within the first 90 characters, because ml.boost prints no more than that."""
    for comp in LEAGUES:
        weak = comp in N.WEAK
        for text in [x["basis"] for x in N.predict(game(comp), BOARD)] + [N.joint(game(comp))["basis"]]:
            assert text.startswith(comp + ": never tested against bookmakers; ") and " v " in text and "ratings through" in text, text
            assert ("weak evidence (not shown" in text[:90]) == weak and ("not shown better than the league's own average" in text) == weak, text
    assert "bookmakers" not in N.predict(dict(sport="Ice Hockey", competition="NHL", home="PHI Flyers", away="NY Rangers", scheduled_start=T), BOARD)[0]["basis"]


def test_leagues_without_results_this_season_say_so():
    """Their ratings are those of last spring (tested that way: retrain/stale.py); the first 90 characters must show it unless the weak label fills them."""
    old_only = {comp for comp in LEAGUES if "; no 2026-27 results on file; " in N.predict(game(comp), BOARD[:1])[0]["basis"]}
    assert old_only == {"Slovakia Tipsport liga", "Czech Maxa liga"}
    assert all("no 2026-27 results on file" in N.predict(game(comp), BOARD[:1])[0]["basis"][:90] for comp in old_only - set(N.WEAK))


def test_leagues_without_permitted_history_are_refused_with_a_reason():
    """Leagues with play-off games only, or with too few games to test, stay refused and say why."""
    for text, comp, h, a in (("USA: SPHL", "SPHL", "Peoria Rivermen", "Evansville Thunderbolts"), ("CANADA: WHL", "WHL", "Everett Silvertips", "Portland Winterhawks"), ("CANADA: OHL", "OHL", "London Knights", "Ottawa 67's"),
                             ("CANADA: QMJHL", "QMJHL", "Halifax Mooseheads", "Moncton Wildcats"), ("USA: ECHL", "ECHL", "Indy Fuel", "Toledo Walleye"), ("USA: USHL", "USHL", "Dubuque", "Green Bay"),
                             ("RUSSIA: MHL", "MHL", "Loko Yaroslavl U20", "Chaika U20"), ("USA: PWHL Women", "PWHL Women", "Toronto W", "Boston W"), ("FINLAND: Mestis", "Mestis", "KeuPa HT", "Jokipojat"),
                             ("UNITED KINGDOM: Elite League", "UK Elite League", "Cardiff Devils", "Belfast Giants"), ("HUNGARY: Erste Liga", "Erste Liga", "DEAC", "Gyergyoi"), ("ITALY: IHL", "Italy IHL", "Varese", "Caldaro"),
                             ("SLOVAKIA: 1. Liga", "Slovakia 1. Liga", "Skalica", "Martin"), ("FINLAND: Auroraliiga Women", "Auroraliiga Women", "Ilves W", "Karpat W"), ("Winter Olympics", "Winter Olympics (men)", "Canada", "USA")):
        assert comp in N.LEFT_OUT and comp not in LEAGUES, comp
        g = dict(sport="Ice Hockey", competition=text, home=h, away=a, scheduled_start=T)
        r = N.predict(g, BOARD)
        assert len(r) == len(BOARD) and all(x["p"] is None and x["p_push"] is None and x["basis"].startswith(f"refused: {comp} is left out") and x["info_missing"] for x in r), (comp, r[0])
        assert [(x["family"], x["side"], x["line"]) for x in r] == [(x["family"], x["side"], x["line"]) for x in BOARD] and N.joint(g) is None


def test_every_known_league_is_either_served_or_refused_with_a_reason():
    for comp in {c for c, *_ in N.LEAGUES}:
        assert (comp in LEAGUES) != (comp in N.LEFT_OUT), comp
    assert not set(N.WEAK) - set(LEAGUES)


def test_unknown_club_is_refused():
    for comp in LEAGUES:
        for wrong in ("Nowhere Unicorns", "Nashville Predators", "London Lions", "Real Madrid", "HC"):
            r = N.predict(game(comp, home=wrong), BOARD)[0]
            assert r["p"] is None and any(m.startswith("home team not in the ratings") for m in r["info_missing"]), (comp, wrong, r["basis"])


def test_usual_ways_to_write_a_club():
    for comp, typed, club in (("ICE Hockey League", "Black Wings Linz", "Linz"), ("ICE Hockey League", "HK Olimpija Ljubljana", "Ljubljana"), ("ICE Hockey League", "Pioneers Vorarlberg", "Feldkirch"),
                              ("Swiss League", "EHC Basel", "Basel"), ("SDHL Women", "Lulea W", "Luleå HF"), ("Slovakia Tipsport liga", "HC Košice", "Košice"), ("DEL2", "Dresdner Eislowen", "Dresden"),
                              ("Polish Hockey League", "Zaglebie Sosnowiec", "Zagłębie Sosnowiec"), ("VHL", "Dinamo St. Petersburg", "Dynamo St. Petersburg"), ("Alps Hockey League", "Vipiteno", "Wipptal Broncos"),
                              ("Alps Hockey League", "Salzburg 2", "Red Bull Hockey Juniors"), ("Norway EHL", "Valerenga", "Vålerenga"), ("HockeyEttan", "Vita Hasten", "HC Vita Hästen"),
                              ("Austria U20", "IHC Icehawks U20", "Icehawks U20"), ("Austria U20", "Bled U20", None), ("Champions Hockey League", "Frolunda HC", "Göteborg"), ("Champions Hockey League", "Eisbaren Berlin", "Berlin"), ("Champions Hockey League", "ZSC Lions", "Zürich"),
                              ("Champions Hockey League", "Sparta Prague", "Prag"), ("Champions Hockey League", "Kolner Haie", "Köln"), ("Champions Hockey League", "Mountfield HK", "Králové"), ("Champions Hockey League", "Red Bull Salzburg", "Salzburg"),
                              ("Champions Hockey League", "SC Bern", "Bern"), ("Champions Hockey League", "Bolzano", "Bozen"), ("IIHF World Championship", "United States", "USA"), ("IIHF World Championship", "Czech Republic", "Czechia"), ("NCAA Division I Men", "Michigan State Spartans", "Michigan State"),
                              ("NCAA Division I Men", "UMass", "Massachusetts"), ("NCAA Division I Men", "Massachusetts Lowell", "UMass Lowell"), ("NCAA Division I Men", "Michigan Dearborn", None),
                              ("NCAA Division I Men", "Boston", None), ("NCAA Division I Men", "Bulldogs", None)):
        if comp in LEAGUES:
            look = {k: {"last": v[2]} for k, v in P["final"]["v4"]["teams"][comp].items() if v[3] >= 5}
            assert N._club(typed, look, P["state_day"]) == club, (comp, typed, N._club(typed, look, P["state_day"]))


def test_names_in_another_alphabet_never_stand_for_each_other():
    look = {"Торпедо-Горький": {"last": 20541}, "Челны": {"last": 20530}, "Rubin Tyumen": {"last": 20800}}
    assert N._club("Челны", look, 20803) == "Челны" and N._club("ТОРПЕДО-ГОРЬКИЙ", look, 20803) == "Торпедо-Горький"
    for wrong in ("Спартак", "Югра", "???", ""):
        assert N._club(wrong, look, 20803) is None, wrong
    if "VHL" in LEAGUES:
        r = N.predict(game("VHL", home="Спартак"), BOARD)[0]
        assert r["p"] is None and any(m.startswith("home team not in the ratings") for m in r["info_missing"])


def test_names_resolve_to_one_league():
    yes = {"USA: ECHL": "ECHL", "CANADA: WHL": "WHL", "CANADA: OHL": "OHL", "CANADA: QMJHL": "QMJHL", "RUSSIA: VHL": "VHL", "RUSSIA: MHL": "MHL", "GERMANY: DEL2": "DEL2", "DEL 2": "DEL2",
           "CZECH REPUBLIC: Maxa liga": "Czech Maxa liga", "AUSTRIA: ICE Hockey League": "ICE Hockey League", "win2day ICE Hockey League": "ICE Hockey League",
           "SWEDEN: HockeyEttan Sodra": "HockeyEttan", "SWEDEN: HockeyEttan Norra": "HockeyEttan", "BELARUS: Extraleague": "Belarus Extraleague", "HUNGARY: Erste Liga": "Erste Liga",
           "SLOVAKIA: Tipsport liga": "Slovakia Tipsport liga", "SLOVAKIA: 1. Liga": "Slovakia 1. Liga", "EUROPE: Alps Hockey League": "Alps Hockey League", "FRANCE: Ligue Magnus": "Ligue Magnus",
           "UNITED KINGDOM: Elite League": "UK Elite League", "FINLAND: Mestis": "Mestis", "FINLAND: Auroraliiga Women": "Auroraliiga Women", "SWITZERLAND: Swiss League": "Swiss League",
           "POLAND: Polish Hockey League": "Polish Hockey League", "SWEDEN: SDHL Women": "SDHL Women", "USA: PWHL Women": "PWHL Women", "NORWAY: EHL": "Norway EHL", "ITALY: IHL": "Italy IHL",
           "USA: USHL": "USHL", "USA: SPHL": "SPHL", "ICE Hockey League": "ICE Hockey League", "NCAA Division I Men (ice hockey)": "NCAA Division I Men", "Austria EBYSL U20": "Austria U20",
           "ÖEHV U20i": "Austria U20", "AUSTRIA: U20 League": "Austria U20",
           "EUROPE: Champions Hockey League": "Champions Hockey League", "Champions League": "Champions Hockey League", "WORLD: World Championship": "IIHF World Championship", "IIHF World Championship 2027": "IIHF World Championship",
           "Ice Hockey World Championship - Playoffs": "IIHF World Championship", "Winter Olympics": "Winter Olympics (men)", "Olympic Games": "Winter Olympics (men)"}
    for text, comp in yes.items():
        assert N.resolve(text) == comp, (text, N.resolve(text))
    for text in ("NHL", "AHL", "KHL", "GERMANY: DEL", "SWEDEN: SHL", "SWITZERLAND: National League", "CZECH REPUBLIC: Extraliga", "FINLAND: Liiga", "Elite League", "EHL", "IHL",
                 "1. Liga", "Extraliga", "GERMANY: Oberliga", "SLOVAKIA: 2. Liga", "NCAA Division III", "NCAA D2 Men", "World U20 Championship: Austria", "World Championship U18", "World Junior Championship", "World Championship Division I", "World Championship Qualification", "CHL", "GERMANY: U20 DNL", "", "POLAND: 1. Liga", "UKRAINE: Erste Liga"):
        assert N.resolve(text) is None, (text, N.resolve(text))


def test_kinds_are_never_mixed():
    for comp in LEAGUES:
        women, age, _ = F.kind(comp)
        a, b = clubs(comp)
        if not women:
            r = N.predict(game(comp, home="Frolunda W", away="Lulea W"), BOARD)[0]
            assert r["p"] is None, comp
        if age is None and not women:
            r = N.predict(dict(game(comp), competition=comp + " U20", home=a + " U20", away=b + " U20"), BOARD)[0]
            assert r["p"] is None, comp


def test_college_women_and_juniors_never_get_the_mens_ratings():
    look = lambda comp, h, a: N.predict(dict(sport="Ice Hockey", competition=comp, home=h, away=a, scheduled_start=T), BOARD)[0]
    for comp, h, a in (("NCAA Division I Women", "Wisconsin W", "Minnesota W"), ("NCAA Division I Women", "Wisconsin", "Minnesota"), ("NCAA Division I Men", "Wisconsin W", "Minnesota W"),
                       ("NCAA Division III", "Wisconsin", "Minnesota"), ("AUSTRIA: ICE Hockey League", "Vienna Capitals U20", "Black Wings Linz U20"), ("AUSTRIA: ICE Hockey League U20", "Vienna Capitals U20", "Black Wings Linz U20"),
                       ("Austria EBYSL U20", "Frolunda W", "Lulea W"), ("Austria U18", "Vienna Capitals U18", "Icehawks U18")):
        assert look(comp, h, a)["p"] is None, (comp, h, a)
    if "Austria U20" in LEAGUES:                      # its level is its own: no number of the senior league is in it
        assert P["final"]["v4"]["pools"]["Austria U20"] != P["final"]["v4"]["pools"].get("ICE Hockey League")
        r = look("Austria EBYSL U20", "IHC Icehawks U20", "Alps Ice Academy U20")
        assert r["p"] is not None and r["basis"].startswith("Austria U20: ") and "Icehawks U20 v Alps Ice Academy U20" in r["basis"], r["basis"]


def test_college_games_can_end_level():
    """US college games level after overtime are official draws outside the play-offs: stake back on the winner, exact totals below the usual one."""
    if "NCAA Division I Men" not in LEAGUES:
        return
    g = game("NCAA Division I Men")
    win, reg = N.predict(g, [c("WINNER", "HOME"), c("WINNER", "AWAY")]), N.predict(g, [c("WINNER", "HOME", endpoint="REG"), c("WINNER", "AWAY", endpoint="REG")])
    j = N.joint(g)
    level = float(j["w"][j["home"] == j["away"]].sum())
    assert 0.03 < level < 0.16 and abs(win[0]["p_push"] - level) < 0.02 and win[0]["p_push"] < reg[0]["p_push"] and abs(win[0]["p"] + win[1]["p"] + win[0]["p_push"] - 1) < 1e-6
    k = N.joint(dict(g, stage="play-off"))
    assert (k["home"] != k["away"]).all()


def test_nothing_after_the_training_cutoff():
    """Training cutoff: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z. A game counts when its start plus 2 h 45 min is not later; with a date only, 20 December or earlier."""
    import csv, gzip, io
    cutoff, last = 1797858000, F._day(F.dt.date(2026, 12, 20))
    for m, name in ((F, "hockey_recent"), (N, "hockey_leagues_recent")):
        rows = list(csv.DictReader(io.StringIO(gzip.decompress((FREE / f"params/{name}.csv.gz").read_bytes()).decode("utf8"))))
        assert len(rows) > 1000 and all(int(float(r["ts"])) + 9900 <= cutoff if r["ts"] else int(r["day"]) <= last for r in rows), name
        q = m.params() if m is F else m._params()
        assert "2026-12-21T13:00Z" in q["training_cutoff"] and "AEDT" in q["training_cutoff"]
        newest = {}
        for r in rows:
            for t in (r["home"], r["away"]):
                k = (F.POOL.get(r["comp"], r["comp"]), t)
                newest[k] = max(newest.get(k, 0), int(r["day"]))
        for rater in q["final"].values():
            for comp, tm in rater["teams"].items():
                assert all(v[2] <= max(newest.get((comp, t), 0), q["snapshot_day"]) for t, v in tm.items()), comp
        for rater in q["snapshot"].values():
            assert all(v[2] <= q["snapshot_day"] for tm in rater["teams"].values() for v in tm.values())
    table = FREE.parents[4] / "data/ice_hockey/final_training/training_table.csv.gz"
    if table.exists():
        import pandas as pd
        d = pd.read_csv(table, usecols=["ts", "date", "day"], low_memory=False)
        assert ((d.ts + 9900 <= cutoff) | (d.ts.isna() & (d.date <= "2026-12-20"))).all()


def test_test_code_and_served_code_agree():
    """The rater of retrain/engine.py (fit and test) must give the forecasts and the state the served rater gives when it replays the same games."""
    import engine as E, pandas as pd
    rng = np.random.default_rng(5)
    t = [f"Club {i}" for i in range(8)]
    for comp in ("KHL", "NHL"):                # NHL: with expected goals and shot attempts; KHL: goals only
        rows = []
        for day in range(20000, 20420, 3):
            o = rng.permutation(8)
            for i in range(0, 8, 2):
                x = [float(rng.gamma(9, .33)), float(rng.gamma(9, .3)), float(rng.poisson(45)), float(rng.poisson(43))] if comp == "NHL" else [np.nan] * 4
                rows.append(dict(day=day + (day > 20200) * 120, comp=comp, pool=comp, stage="PLAYOFF" if day % 100 > 90 else "REG", home=t[o[i]], away=t[o[i + 1]], reg_h=int(rng.poisson(3)), reg_a=int(rng.poisson(2.5)),
                                 neutral=int(day % 17 == 0), xg_h=x[0], xg_a=x[1], sa_h=x[2], sa_a=x[3]))
        d = pd.DataFrame(rows)
        for m in (F, N.new):
            for part in m.params()["raters"].values():
                q = {k: v for k, v in part.items() if k != "per_pool"} | part["per_pool"].get(comp, {})
                f, st = E.ratings(d, {k: q[k] for k in E.KEYS}, keep=True)
                R = m.Rater(q)
                for dy, g in d.groupby("day"):
                    R.day(int(dy), [dict(comp=comp, stage=r.stage, home=r.home, away=r.away, neutral=bool(r.neutral), rh=r.reg_h, ra=r.reg_a, xh=None if r.xg_h != r.xg_h else r.xg_h, xa=None if r.xg_a != r.xg_a else r.xg_a,
                                         sh=None if r.sa_h != r.sa_h else r.sa_h, sa=None if r.sa_a != r.sa_a else r.sa_a) for r in g.itertuples()])
                for k in t:
                    assert np.allclose(R.teams[comp][k], st["teams"][k], atol=1e-9), (comp, k)
                assert np.allclose([x for x in R.pools[comp] if x is not None], [x for x in st["pool"] if x is not None], atol=1e-9)


def test_replay_uses_earlier_games_only():
    comp = LEAGUES[0]
    g = dict(game(comp), scheduled_start="2026-11-20T18:00:00+00:00")
    a, b = N.predict(g, BOARD), N.predict(g, BOARD, "2026-12-31")
    assert [r["p"] for r in a] == [r["p"] for r in b] and ("through 2026-11-19" in a[0]["basis"] or a[0]["p"] is None)


def test_czech_juniors_are_not_the_senior_league():
    for m in (F, N):
        for h, a in (("Trinec U20", "Kladno U20"), ("Trinec", "Kladno")):
            r = m.predict(dict(sport="Ice Hockey", competition="CZECH REPUBLIC: ELJ", home=h, away=a, scheduled_start=T), BOARD)[0]
            assert r["p"] is not None and r["basis"].startswith("Czech U20 Extraliga: "), r["basis"]
        r = m.predict(dict(sport="Ice Hockey", competition="CZECH REPUBLIC: Extraliga", home="Trinec", away="Kladno", scheduled_start=T), BOARD)[0]
        assert r["basis"].startswith("Czech Extraliga: ")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
