"""Checks of the leagues in small_leagues.py. Run: python tests/test_small_leagues.py (from anywhere), or with pytest."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_free as T  # noqa: E402

M, SM = T.M, T.M.SM
CS = T.both([-14.5, -7, -3.5, 0, 3, 7.5, 17.5], [34.5, 41, 48.5, 55, 62.5])
START = "2027-01-09T15:00:00+00:00"


def game(c, h, a, start=START, **k):
    return dict(sport="Rugby Union", competition=c, home=h, away=a, scheduled_start=start, **k)


def sample():
    """One game of two current sides per league: (league, request text, home, away)."""
    h = SM.history()
    for c, v in SM.params()["leagues"].items():
        x = h[(h.competition == c) & (h.day <= SM.params()["state_day"])].iloc[-1]
        yield c, v, v["names"][0], x.home, x.away


def test_served_leagues_answer_and_the_rest_refuse():
    n = 0
    for c, v, text, h, a in sample():
        r = M.predict(game(text, h, a), CS)
        if not v["served"]:
            assert all(x["p"] is None and x["basis"].startswith("refused") for x in r), c
            continue
        n += 1
        p = np.array([[x["p"], x["p_push"]] for x in r], float)
        assert np.isfinite(p).all() and np.allclose(p[0::2, 0] + p[1::2, 0] + p[0::2, 1], 1, atol=1e-5), c
        assert (v["games"] >= 150 or c == "Women's Rugby World Cup") and v["finished_seasons"] >= 2      # one decision for women's national sides together (576 games)
        info = {"price": [f"{h} 1.05"], "close": [f"{h} -30.5"], "odds": ["2.0"]}
        assert [x["p"] for x in M.predict(game(text, h, a, info=info, close=-9.5, odds=1.2), CS)] == [x["p"] for x in r]
        j = M.joint(game(text, h, a))
        for x in r:
            L = 0 if x["line"] is None else float(x["line"])
            z = (j["home"] + j["away"] - L) * (1 if x["side"] == "OVER" else -1) if x["family"] == "TOTAL" else (j["home"] - j["away"]) * (1 if x["side"] == "HOME" else -1) + L
            assert abs(j["w"][z > 0].sum() - x["p"]) < 0.02
    assert n == 7 and {c for c, v in SM.params()["leagues"].items() if not v["served"]} == {"Allianz Cup", "Super W", "Super Rugby Aupiki"}
    return f"{n} league served"


def test_only_clubs_of_the_league():
    """No club of another league, no men for women and no second side is ever used."""
    for c, v, text, h, a in sample():
        for bad in ("Leinster", "Zzyzx", h + " U20", h + " A", h + " II", "Leicester Tigers" if SM.T.POOL[c] != "PWR" else "Bath"):
            r = M.predict(game(text, bad, a), CS)
            assert all(x["p"] is None and x["basis"].startswith("refused") for x in r), (c, bad)
        if "Women" not in c:
            assert M.predict(game(text, h + " W", a), CS)[0]["p"] is None
        assert M.predict(game(text, h, h), CS)[0]["p"] is None
    for text in ("Premiership", "ENGLAND: Premiership", "Top 14", "Six Nations", "ITALY: Serie A", "PORTUGAL: Super XV Series", "Super XV", "FRANCE: Elite 1 Women U18", "Moon League"):
        assert SM.league(text, M.L.plain) is None, text


def test_leagues_taken_out_again_are_refused():
    """These leagues rested on results from a site whose terms forbid copying by programs. They stay refused until a permitted source carries them through the test.
    The PWR passed on 25 December 2026; Nationale had 146 usable games of the 150 needed. Italy and Portugal passed later that day with results from other sources."""
    for c, h, a in (("WALES: Super Rygbi Cymru", "Cardiff RFC", "RGC 1404"), ("SCOTLAND: Premiership", "Ayr", "Hawick"), ("SPAIN: Division de Honor", "Complutense Cisneros", "El Salvador"),
                    ("FRANCE: Elite 1 Women", "Lyon W", "Bobigny W"), ("FRANCE: Nationale", "Narbonne", "Suresnes")):
        assert SM.league(c, M.L.plain) is None
        assert all(x["p"] is None and x["basis"].startswith("refused") for x in M.predict(game(c, h, a), CS)), c


def test_italy_and_portugal():
    """Both are read under their usual names, also with the spellings of other sites; second sides are not; a bounded row moves ratings after its last day and never counts for a spread."""
    ask = lambda c, h, a: M.predict(game(c, h, a), CS)  # noqa: E731
    for c, h, a, h2, a2 in (("ITALY: Serie A Elite", "Petrarca Padova", "Rovigo", "Rugby Petrarca", "Rugby Rovigo Delta"), ("PORTUGAL: Super XV", "Benfica", "Setubal", "SL Benfica", "Vitória Setúbal"),
                            ("Serie A Elite", "Valorugby Emilia", "Viadana", "Valorugby", "Rugby Viadana 1970")):
        p = [x["p"] for x in ask(c, h, a)]
        assert None not in p and p == [x["p"] for x in ask(c, h2, a2)], c
        assert ask(c, h + " Cadetti", a)[0]["p"] is None and ask(c, h + " B", a)[0]["p"] is None
    h = SM.history()
    b = h[h.bounded]
    assert b.competition.value_counts().to_dict() == {"Italy Serie A Elite": 245, "Portugal Divisao de Honra": 30} and (b.date >= b.date_to).all()
    odd = b[b.competition.str.startswith("Italy")].index[-1]
    P, p, main = M.settings(True), SM.params(), M._part("base", M.STATE_DAY + 1)
    x = h[(h.competition == "Italy Serie A Elite") & (h.day <= h.day[odd])].reset_index(drop=True)
    i = x.index[x.source_ref == h.source_ref[odd]][0]
    y = x.assign(home_score=np.where(x.index == i, x.home_score + 70, x.home_score))
    s, t = (SM.fit(z.assign(margin=z.home_score - z.away_score, total=z.home_score + z.away_score), main, M.M, P, p["starts"], p["variant"]) for z in (x, y))
    k = x.home_key[i]
    assert s["engines"]["margin"]["att"][k] != t["engines"]["margin"]["att"][k] and s["dist"]["cm"] == t["dist"]["cm"]
    return f"{len(b)} bounded rows"


def test_switch_never_changes_the_main_model():
    """Shipped on. Off, the other leagues answer the same to the last digit and every league of small_leagues.py is refused."""
    assert M._par()["small_leagues"] is True
    a = [T.ps(g) for g in T.GAMES]
    M._par()["small_leagues"] = False
    try:
        assert all(np.array_equal(x, T.ps(g)) for x, g in zip(a, T.GAMES))
        for c, v, text, h, a_ in sample():
            assert M.predict(game(text, h, a_), CS)[0]["p"] is None
    finally:
        M._par()["small_leagues"] = True


def test_a_replay_sees_earlier_games_only():
    """The forecast of a past game equals the walk-forward one, and does not move when later results are changed."""
    c, v, text, _, _ = next(x for x in sample() if x[1]["served"])
    h = SM.history()
    x = h[(h.competition == c) & (h.day <= SM.params()["state_day"])].iloc[-40]
    P, p = M.settings(True), SM.params()
    o = SM.run(h, M.M.Params(**P["engines"]["margin"]), p["starts"]["margin"], M.M)[0]
    i = h.index[(h.source_ref == x.source_ref)][0]
    g = game(text, x.home, x.away, x.date, neutral=bool(x.neutral))
    first = SM.distribution(c, x.home, x.away, int(x.day), int(x.day), bool(x.neutral), M.L, M.M, lambda: (P, M._part("base", int(x.day))))
    s = SM._C["s", int(x.day)]["slope"].get("15s/" + c, 1.0)
    assert abs(first[2] - (o[i, 0] - o[i, 1]) * s) < 1e-6, (first[2], o[i, 0] - o[i, 1])
    before = [r["p"] for r in M.predict(g, CS)]
    keep, SM._C["h"] = SM._C["h"], h.assign(home_score=np.where(h.day >= x.day, 99, h.home_score))
    SM._C.pop(("s", int(x.day)))
    try:
        assert before == [r["p"] for r in M.predict(g, CS)] and "before " + x.date in M.predict(g, CS)[0]["basis"]
    finally:
        SM._C["h"] = keep
    return f"{x.home} v {x.away}, {x.date}: expected margin {first[2]:+.1f}"


def test_history_is_clean():
    h = SM.history()
    assert not h.source_ref.duplicated().any() and not h.duplicated(["competition", "date", "home", "away"]).any()
    assert ((h.home_score >= 0) & (h.away_score >= 0) & (h.home_score + h.away_score > 0) & (h.home != h.away)).all()
    men = set(M._results().home_key) | set(M._part("sevens").home_key)
    for c, x in h.groupby("competition"):
        assert (x.home_key.str.startswith(SM.T.POOL[c] + ":") & x.away_key.str.startswith(SM.T.POOL[c] + ":")).all() and not set(x.home_key) & men, c
        assert set(x.lane) == {"15s" if c in ("ENG Championship", "Italy Serie A Elite", "Portugal Divisao de Honra") else "15s_women"}, c
    return f"{len(h)} games"


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            print("ok", k, f() or "", flush=True)
            n += 1
    print(n, "checks passed")
