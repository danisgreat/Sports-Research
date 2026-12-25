"""Run from anywhere: python test_free.py   (checks the free basketball model through ml.boost, as the product loads it)"""
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from ml import boost as B  # noqa: E402

SPORT = "Basketball"
mod = B.model(SPORT, "free")
FOLDER = Path(mod.__file__).parent
G = dict(sport=SPORT, competition="NBA", home="Boston Celtics", away="LA Lakers", scheduled_start="2026-12-16T19:40:00-05:00")
LATE = dict(G, scheduled_start="2026-12-23T19:40:00-05:00")                      # three days after the last NBA result on file
COLLEGE = dict(G, competition="NCAA", home="Duke Blue Devils", away="Gonzaga Bulldogs")
GAMES = [G, LATE, COLLEGE, dict(COLLEGE, neutral=True), dict(G, competition="WNBA", home="Las Vegas Aces", away="New York Liberty", scheduled_start="2027-06-01T19:00:00-04:00"),
         dict(G, competition="EuroLeague", home="Real Madrid", away="Olympiacos"), dict(G, competition="NBL", home="Sydney Kings", away="Perth Wildcats"),
         dict(G, competition="B.League", home="Alvark Tokyo", away="Chiba Jets")]


def c(fam, side, line="", endpoint=""):
    return dict(family=fam, side=side, line=str(line), endpoint=endpoint)


def run(game, rows, as_of=None):
    with B._folder(FOLDER):
        return mod.predict(game, rows, as_of)


def joint(game, as_of=None):
    with B._folder(FOLDER):
        return mod.joint(game, as_of)


def flagged(row, text):
    return any(m.startswith(text) or f" {text}" in m for m in row["info_missing"])


def board(game):
    r = run(game, [c("TOTAL", "OVER", 0.5), c("WINNER", "HOME")])
    t, m = round(r[0]["mean"]), round(r[1]["mean"])
    return ([c("WINNER", s) for s in ("HOME", "AWAY")] + [c("TOTAL", s, t + k) for s in ("OVER", "UNDER") for k in (-12.5, -6, -.5, .5, 6, 12.5)]
            + [c("HANDICAP", s, (-m if s == "HOME" else m) + k) for s in ("HOME", "AWAY") for k in (-8.5, -3, -.5, .5, 3, 8.5)])


def test_prices_and_text_never_matter():
    b = board(G)
    noisy = dict(G, price="1.91", odds=2.4, opener="-1.5", closer=220.5, info={"out": ["Celtics: Jayson Tatum"], "note": ["Lakers 1.50"]}, lines=["Lakers +1.5 @ 1.71"])
    rows = [dict(r, price="1.5", odds="-150", opener="-9.5", closer="199.5", request_excerpt="Celtics 1.01") for r in b]
    assert [r["p"] for r in run(G, b)] == [r["p"] for r in run(noisy, rows)]


def test_monotone_and_sums():
    for g in GAMES:
        m = round(run(g, [c("TOTAL", "OVER", 0.5)])[0]["mean"])
        for fam, side, sign, ks in (("TOTAL", "OVER", -1, range(2 * m - 80, 2 * m + 80, 3)), ("TOTAL", "UNDER", 1, range(2 * m - 80, 2 * m + 80, 3)),
                                    ("HANDICAP", "HOME", 1, range(-60, 61, 3)), ("HANDICAP", "AWAY", 1, range(-60, 61, 3))):
            ps = [r["p"] for r in run(g, [c(fam, side, k / 2) for k in ks])]
            assert all(sign * (b - a) >= -1e-12 for a, b in zip(ps, ps[1:])) and abs(ps[0] - ps[-1]) > 0.5, (g, fam, side)
        for k in (m - 7.5, m - 3, m, m + 4.5):
            a, b = run(g, [c("TOTAL", "OVER", k), c("TOTAL", "UNDER", k)])
            assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-5 and a["p_push"] == b["p_push"] and (a["p_push"] > 0) == (k == int(k))
        for k in (-7, -1.5, 2, 5.5):
            a, b = run(g, [c("HANDICAP", "HOME", k), c("HANDICAP", "AWAY", -k)])
            assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-5
        w, l, x = run(g, [c("WINNER", "HOME"), c("WINNER", "AWAY"), c("HANDICAP", "HOME", -.5)])
        assert abs(w["p"] + l["p"] - 1) < 1e-5 and w["p_push"] == 0 and w["p"] == x["p"]


def test_joint_agrees():
    for g in GAMES:
        j = joint(g)
        assert abs(j["w"].sum() - 1) < 1e-9 and len(j["w"]) <= 20000 and (j["home"] != j["away"]).all()
        assert (j["home"] % 1 == 0).all() and (j["away"] >= 0).all()
        m, t = j["home"] - j["away"], j["home"] + j["away"]
        for r in run(g, board(g)):
            k = float(r["line"] or 0)
            v = {"TOTAL": t - k if r["side"] == "OVER" else k - t}.get(r["family"], (m if r["side"] == "HOME" else -m) + k)
            assert abs(j["w"][v > 0].sum() - r["p"]) < 0.02
        assert abs(t.mean() - run(g, board(g))[2]["mean"]) < 1.5


def test_odd_input_is_refused_or_flagged():
    b = board(G)
    r = run(dict(G, home="Nowhere Unicorns"), b)[0]
    assert r["p"] is None and flagged(r, "home team not in the ratings")
    r = run(dict(G, competition="China NBL", home="张家口体文旅", away="安徽皖江龙"), b)[0]      # names without Latin letters match exactly
    assert not [m for m in r["info_missing"] if "team" in m]
    r = run(dict(G, competition="Moon League"), b)[0]
    assert r["p"] is None and flagged(r, "competition not in the ratings")
    for bad in (dict(G, scheduled_start="soon"), dict(G, home="LA Lakers"), dict(G, scheduled_start="2024-01-05T00:00:00+00:00"), None):
        assert all(x["p"] is None and x["basis"].startswith("refused") for x in run(bad, b)) and joint(bad) is None
    assert run(G, b, "2020-01-01")[0]["p"] is None and run(G, b, "rubbish")[0]["p"] is None
    rows = run(G, [c("TOTAL", "OVER", "abc"), c("TOTAL", "OVER"), c("PERIOD", "OVER", 80.5), {}, c("TOTAL", "OVER", "nan")])
    assert all(x["p"] is None and x["basis"].startswith("refused") for x in rows)
    for odd in ({}, dict(G, home=None), dict(G, home=7, away=["x"]), dict(G, competition=None), dict(G, scheduled_start=None), dict(G, venue=None)):
        for x in run(odd, b):
            assert x["p"] is None or 0 < x["p"] < 1


def test_short_names_find_the_right_team():
    for comp, name, want in (("NBA", "LA Lakers", "Los Angeles Lakers"), ("NBA", "Lakers", "Los Angeles Lakers"), ("NBA", "LA Clippers", "LA Clippers"), ("NBA", "Los Angeles Clippers", "LA Clippers"),
                             ("NCAA", "Duke", "Duke Blue Devils"), ("NCAA", "Alabama", "Alabama Crimson Tide"), ("NCAA", "Michigan St", "Michigan State Spartans")):
        assert f": {want} v " in run(dict(G, competition=comp, home=name, away="Boston Celtics" if comp == "NBA" else "Kansas Jayhawks"), [c("WINNER", "HOME")])[0]["basis"], name


def test_replay_ignores_later_games():
    g = dict(G, scheduled_start="2026-12-01T19:40:00-05:00")
    a, b = run(g, board(G)), run(g, board(G), "2026-12-31")
    assert [r["p"] for r in a] == [r["p"] for r in b] and "through 2026-11-30" in a[0]["basis"]


def test_rest():
    day = lambda k: (date(2026, 12, 23) - timedelta(days=k)).isoformat()
    w = [c("WINNER", "HOME")]
    base = run(LATE, w)[0]
    assert mod.GAP in base["info_missing"]
    both = run(dict(LATE, home_last_played=day(2), away_last_played=day(2)), w)[0]
    assert mod.GAP not in both["info_missing"] and abs(both["p"] - base["p"]) < 0.01
    tired = run(dict(LATE, home_last_played=day(1), away_last_played=day(2)), w)[0]
    fresh = run(dict(LATE, home_last_played=day(2), away_last_played=day(1)), w)[0]
    assert tired["p"] < base["p"] - 0.02 and fresh["p"] > base["p"] + 0.02 and fresh["p"] - tired["p"] < 0.25
    assert mod.GAP in run(dict(LATE, home_last_played=day(1)), w)[0]["info_missing"]
    for bad in ("2026-12-23", "2026-12-30", "yesterday"):
        assert run(dict(LATE, home_last_played=bad), w)[0]["p"] is None
    assert run(dict(LATE, home_games_7d="lots"), w)[0]["p"] is None
    assert mod.GAP not in run(G, w)[0]["info_missing"]                # the day after the saved state: complete


def test_same_instant_any_time_zone():
    for extra in ({}, dict(home_last_played="2026-12-22", away_last_played="2026-12-21")):
        a, b = (run(dict(LATE, scheduled_start=s, **extra), board(LATE)) for s in ("2026-12-23T19:40:00-05:00", "2026-12-24T11:40:00+11:00"))
        assert [r["p"] for r in a] == [r["p"] for r in b]
    a, b = (run(dict(G, scheduled_start=s), board(G)) for s in ("2026-12-16T19:40:00-05:00", "2026-12-17T11:40:00+11:00"))
    assert [r["p"] for r in a] == [r["p"] for r in b] and mod.GAP not in b[0]["info_missing"]


def test_kinds_are_never_mixed():
    """Women's, junior and reserve sides never get the ratings of the men's first team, in either direction."""
    w = [c("WINNER", "HOME"), c("TOTAL", "OVER", 150.5)]
    look = lambda comp, h, a: run(dict(G, competition=comp, home=h, away=a), w)[0]
    for comp, h, a in (("USA: NCAA Women", "Duke W", "Gonzaga W"), ("NCAA", "Duke W", "Gonzaga W"), ("USA: NBA G League", "Lakers", "Celtics"),
                       ("GERMANY: DBBL Women", "Alba Berlin W", "Keltern W"), ("FINLAND: Korisliiga Women", "Helsinki", "Kouvot"), ("CZECH REPUBLIC: NBL", "Nymburk", "Brno"),
                       ("DENMARK: Dameligaen Women", "Aabyhoj W", "Horsens W"), ("HUNGARY: NB I. A Women", "Sopron", "DVTK"), ("LITHUANIA: LMKL Women", "Rokiskis W", "Alytus W"), ("Baltic WBBL Women", "Rokiskis(W)", "Alytus(W)"),
                       ("JAPAN: B.League One", "Kobe Storks", "Ryukyu Golden Kings"), ("Japan B.League B2", "Koshigaya Alphas", "Fighting Eagles Nagoya"),
                       ("AUSTRIA: Bundesliga", "Gmunden", "Graz"), ("CZECH REPUBLIC: Czech Cup", "Brno", "Opava"), ("NCAA Division II", "Duke", "Gonzaga")):
        r = look(comp, h, a)
        assert flagged(r, "competition not in the ratings: ") and flagged(r, f"home team not in the ratings: {h}") and r["p"] is None, (comp, r)
    for comp, h, a in (("SPAIN: ACB", "Real Madrid B", "Barcelona"), ("LITHUANIA: LKL", "Zalgiris 2", "Rytas"), ("LITHUANIA: NKL", "Zalgiris", "Rytas 2")):
        r = look(comp, h, a)
        assert flagged(r, f"home team not in the ratings: {h}") and not flagged(r, "competition") and r["p"] is None, (comp, r)
    for comp, h, a, want in (("EuroLeague", "Fenerbahce W", "USK Prague W", "EuroLeague Women: Fenerbah\u00e7e Spor Kul\u00fcb\u00fc v ZVVZ USK Praha"),
                             ("EuroLeague", "Fenerbahce", "Real Madrid", "EuroLeague: Fenerbahce Tarfin Istanbul v Real Madrid"),
                             ("LITHUANIA: NKL", "Rytas 2", "Zalgiris 2", "Rytas 2 v Zalgiris Kaunas 2"), ("USA: WNBA", "Las Vegas Aces W", "New York Liberty W", "WNBA: Las Vegas Aces v New York Liberty")):
        r = look(comp, h, a)
        assert want in r["basis"] and not flagged(r, "not in the ratings"), (comp, r)
    assert mod.kind("Junior Casale", True) == (False, None, False)                 # a club name, not a junior side
    r = look("ITALY: Lega A", "Junior Casale", "Olimpia Milano")                 # it left Serie A in 2012: refused, not priced from the ratings of that time
    assert r["p"] is None and flagged(r, "home team not in the ratings: Junior Casale")
    a = look("AUSTRIA: Bundesliga", "Gmunden", "Graz")
    look("GERMANY: DBBL Women", "Alba Berlin W", "Keltern W")
    assert a["p"] == look("AUSTRIA: Bundesliga", "Gmunden", "Graz")["p"]          # no memory of the request before


def test_official_site_leagues_use_only_their_own_games():
    """Liga ACB, Serie A and the Israeli league are priced from the results on their own sites and from nothing else; no other league's side gets in."""
    ex, w = mod._extra, [c("WINNER", "HOME"), c("TOTAL", "OVER", 150.5)]
    states, row, asked = ex._states, mod.M.make_row, []
    look = lambda comp, h, a: run(dict(G, competition=comp, home=h, away=a), w)[0]
    def main_model(*_):
        raise AssertionError("the main ratings were used")
    try:
        ex._states, mod.M.make_row = (lambda key: asked.append(key) or states(key)), main_model
        for comp, key, h, a in (("SPAIN: ACB", "Basketball/Liga ACB", "Real Madrid", "Unicaja"), ("ITALY: Lega A", "Basketball/LBA Serie A", "Umana Reyer Venezia", "Dolomiti Energia Trentino"),
                                ("ISRAEL: Super League", "Basketball/Israel Super League", "Hapoel Midtown Jerusalem", "Hapoel Irony Eilat")):
            asked.clear()
            r = look(comp, h, a)
            own = ex.rating(key, h, a, date(2026, 12, 17).toordinal())            # the start in G is 17 December in Europe
            assert r["p"] is not None and r["basis"].startswith(f"{key}: {h} v {a}") and set(asked) == {key} and abs(r["mean"] - own["margin"]) < 0.1, (comp, asked, r)
    finally:
        ex._states, mod.M.make_row = states, row
    for comp, h, a in (("SPAIN: ACB", "Real Madrid U19", "Unicaja"), ("SPAIN: ACB", "Real Madrid W", "Unicaja W"), ("ITALY: Lega A", "Real Madrid", "Umana Reyer Venezia"), ("SPAIN: Primera FEB", "Real Madrid", "Unicaja"),
                       ("ITALY: Serie A2", "Umana Reyer Venezia", "Varese"), ("ISRAEL: Liga Leumit", "Hapoel Midtown Jerusalem", "Hapoel Irony Eilat")):
        assert look(comp, h, a)["p"] is None, (comp, h, a)


def test_ratings_of_years_ago_are_not_used():
    """The Greek league has only seven dated games since July 2025: a refusal that says so, not a number from the sides of years ago."""
    r = run(dict(G, competition="GREECE: Basket League", home="Panathinaikos", away="Olympiacos"), [c("WINNER", "HOME")])[0]
    assert r["p"] is None and "7 dated games since July 2025" in r["basis"] and "no number is given" in r["basis"].lower(), r


def test_no_number_for_an_unrated_college_side():
    g = dict(G, competition="USA: NCAA", home="Unheard Of School", away="Vermont Catamounts")
    r = run(g, [c("WINNER", "HOME")])[0]
    assert r["p"] is None and flagged(r, "home team not in the ratings: Unheard Of School") and mod.joint(g) is None


def test_college_travel():
    w = [c("HANDICAP", "HOME", 0.5)]
    near = run(dict(COLLEGE, scheduled_start="2026-12-23T19:40:00-05:00", away_last_city="Durham", away_last_played="2026-12-18"), w)[0]["mean"]
    far = run(dict(COLLEGE, scheduled_start="2026-12-23T19:40:00-05:00", away_last_city="Honolulu", away_last_played="2026-12-18"), w)[0]["mean"]
    assert 0 < far - near < 3                             # a side coming from far away loses a little


def test_national_teams_are_never_clubs():
    """Men's and women's national teams have ratings of their own; qualifiers of men are refused with the reason; a tournament has no home side unless the venue says so."""
    w = [c("WINNER", "HOME"), c("TOTAL", "OVER", 150.5)]
    look = lambda comp, h, a, **k: run(dict(G, competition=comp, home=h, away=a, **k), w)
    pools = mod.pools
    P = mod.params()
    assert {pools.pool_of(x) for x in P["competitions"] if pools.is_national(x)} == {pools.MEN, pools.WOMEN} and all(pools.is_national(x) == (pools.pool_of(x) in (pools.MEN, pools.WOMEN)) for x in P["competitions"])
    men, women = look("FIBA EuroBasket", "Spain", "Lithuania"), look("FIBA Women's EuroBasket", "Spain", "Lithuania")
    assert men[0]["p"] is not None and women[0]["p"] is not None and men[1]["mean"] > women[1]["mean"] + 5 and "EuroBasket Women: Spain v Lithuania" in women[0]["basis"]
    assert abs(men[0]["p"] + look("FIBA EuroBasket", "Lithuania", "Spain")[0]["p"] - 1) < 0.03 and "neutral" in men[0]["basis"]
    assert look("FIBA EuroBasket", "Spain", "Lithuania", venue="Madrid, Spain")[0]["p"] > men[0]["p"] + 0.02
    assert look("EuroBasket", "Türkiye", "Czechia")[0]["basis"].startswith("Basketball/EuroBasket: Turkey v Czech Republic")
    for comp in ("FIBA World Cup European Qualifiers", "FIBA World Cup 2027 Asian Qualifiers", "EuroBasket Pre-Qualifiers"):
        r = look(comp, "Spain", "Japan")[0]
        assert r["p"] is None and "men's national-team qualifiers" in r["basis"], (comp, r)
    for comp, h, a in (("FIBA World Cup", "Real Madrid", "Barcelona"), ("EuroLeague", "Spain", "Lithuania"), ("FIBA World Cup Qualifiers", "Spain", "Italy"), ("Men's international friendly", "Spain", "Italy")):
        assert look(comp, h, a)[0]["p"] is None, comp


def test_champions_league_and_pba_cups():
    w = [c("WINNER", "HOME"), c("TOTAL", "OVER", 160.5)]
    look = lambda comp, h, a: run(dict(G, competition=comp, home=h, away=a), w)[0]
    assert "Basketball/Basketball Champions League: " in look("Basketball Champions League", "AEK Athens", "Unicaja")["basis"]
    assert "PBA Philippine Cup: " in look("PBA Philippine Cup", "Barangay Ginebra", "Meralco")["basis"] and "no home edge" in look("PBA Philippine Cup", "Barangay Ginebra", "Meralco")["basis"]
    for comp, word in (("PBA Commissioner's Cup", "Commissioner"), ("Turkish Super League", "4 dated games of this season"), ("LMKL Women", "64 of its top division")):
        r = look(comp, "Barangay Ginebra", "Meralco")
        assert r["p"] is None and word in r["basis"], r


def test_missing_line_ups_are_not_called_available():
    """The saved NBA line-ups end on 15 December: a side that has played since has no known line-up, and the answer says so."""
    assert mod.params()["line_ups_to"] == "2026-12-15"
    r = run(dict(G, scheduled_start="2026-12-21T19:40:00-05:00"), [c("WINNER", "HOME")])[0]
    assert flagged(r, "who is available") and "NOT known" in r["basis"] and "no player is assumed in or out" in r["basis"]


def test_nothing_learned_after_the_cutoff():
    """Training cutoff 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z: no result, rating or state that this model reads comes from a game that finished later."""
    import csv, gzip, io, json
    iso, last = "2026-12-20", date(2026, 12, 20).toordinal()                       # the last day on which every game had finished by then
    early = {"Basketball/NBL", "Basketball/WNBL", "Basketball/KBL"}                # their games of 21 December ended before 13:00Z (refit.py checks each start time)
    top = lambda pool: last + (pool in early)
    zipped = lambda p: json.loads(gzip.decompress(p.read_bytes()))
    P, S, ex, main = mod.params(), FOLDER.parent / "params", mod._extra, mod._main
    assert mod.CUTOFF == "2026-12-21T13:00:00Z" and P["state_date"] <= "2026-12-21" and P["last_result"] <= "2026-12-21" and all(r[0] <= top(p) for (p, _), v in mod._recent().items() for r in v)
    for f in ("state_final.json.gz", "state_snapshot.json.gz"):
        z = zipped(S / f)
        assert z["last_date"] <= "2026-12-21" and all(v[4] <= top(p) for k in ("main", "fast", "slow") for p, t in z[k]["teams"].items() for v in t.values()), f
    for f in (S / "recent_games.csv.gz", FOLDER / "params/state/recent_games.csv.gz"):
        assert all(r["date"] <= iso or r["date"] == "2026-12-21" and r["competition"] in early for r in csv.DictReader(io.StringIO(gzip.decompress(f.read_bytes()).decode("utf8")))), f
    z = zipped(FOLDER / "params/state/state_final.json.gz")
    assert z["last_date"] <= "2026-12-21" and all(v[4] <= top(p) for k in ("main", "fast", "slow") for p, t in z[k]["teams"].items() for v in t.values())
    assert max(d[1][4] for v in zipped(S / "joined_teams.json.gz")["rows"].values() for rows in v.values() for d in rows) <= last
    assert ex.info()["training_cutoff"] == "finished by 2026-12-21T13:00Z (22 December 2026, 12:00 AM AEDT)"
    for key, v in ex.info()["leagues"].items():
        assert date.fromisoformat(v["through"]).toordinal() <= top(key) and max(t[2] for r in ex._states(key) for t in r[7].values()) <= top(key), key
    assert all(v["state_date"] <= iso for v in mod._feat.league_ratings()["leagues"].values())
    assert "training cutoff 22 December 2026, 12:00 AM AEDT (2026-12-21T13:00:00Z)" in run(G, [c("WINNER", "HOME")])[0]["basis"]


def test_weights_never_saw_the_day_they_price():
    """Games up to the last day of the training results are priced with the weights fitted before 2026; only later games get the final weights."""
    day = date.fromisoformat(mod.params()["state_date"])
    with B._folder(FOLDER):
        for d, which in ((day, "y2026"), (day + timedelta(days=1), "final")):
            for g in (dict(G, scheduled_start=d.isoformat()), dict(COLLEGE, scheduled_start=d.isoformat()), dict(G, competition="SPAIN: ACB", home="Real Madrid", away="Unicaja", scheduled_start=d.isoformat())):
                assert mod._means(g, None)["which"] == which, (g, d)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
