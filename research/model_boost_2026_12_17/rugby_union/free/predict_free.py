"""Rugby union without any bookmaker number. 80 minutes; a draw is a push for WINNER rows.

    rows = predict(game, contracts, as_of=None)      p, p_push, basis, info_missing, mean, sd per contract
    dist = joint(game, as_of=None)                   weighted final scores (home, away)

Men's fifteens keep the retrain of 23 December 2026: the refit on the completed table failed its test on 25 December. Sevens (men and women), the English Championship, Italy, Portugal, the PWR and women's
internationals (small_leagues.py) were refitted on the completed table (params/results.csv.gz, table.py).

Score model: main's `predict.py` (attack/defence ratings plus ridge), with 2,500 more results in the ratings (Pro D2 2020-2026, League One 2022) and ground
altitude in the total, and the share of regular starters in the two named fifteens in the margin. A side is matched only to earlier games of its own kind (senior men, women, under-20, second sides);
a side with fewer than three stored games in the last three years is refused. The contract line is used only as the threshold. Prices, odds, openers, closers, book names and notes are never read.
p is unconditional here (p + p_push + p of the other side = 1); main's WINNER p is given "if not drawn".

Optional game keys: neutral, venue, home_last_played, away_last_played (dates of each side's last game),
home_games_7d, away_games_7d (games in the last seven days), and info lines Venue and Lineups
("Bulls: name, name, ...; Leinster: name, ...", shirts 1 to 15 first)."""
import datetime as dt
import gzip
import importlib.util
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(SPORT, "..", "..", ".."))
for _p in (ROOT, SPORT, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import free_lib as L  # noqa: E402
import small_leagues as SM  # noqa: E402
import table as T  # noqa: E402

_s = importlib.util.spec_from_file_location("ru_free_base", os.path.join(SPORT, "predict.py"))
B = importlib.util.module_from_spec(_s)
_s.loader.exec_module(B)
M = B.M
MR, TR = M.MGRID, M.TGRID
NEUTRAL = "neutral ground: depends on which side is typed first, use the official order; less certain"      # in front of the basis: the start is all that ml.boost prints
CUTOFF = dt.datetime(2026, 12, 21, 13, tzinfo=dt.timezone.utc)      # 22 December 2026, 12:00 AM AEDT: no result that finished later is in the table, the ratings or any fitted number
KNOWN = "results known by 22 Dec 2026 12:00 AM AEDT (21 Dec 13:00 UTC)"
STATE_DAY = dt.date(2026, 12, 21).toordinal()                        # games up to this day are answered from the results before them
COMPLETE = dt.date(2026, 12, 15).toordinal()                         # last day whose results are all in the table (the rounds of 18 to 20 December are missing)
_C = {}
# South African grounds: words of the ground or city -> altitude in metres
HIGH = [(r"loftus|pretoria|tshwane|centurion", 1332), (r"ellis park|emirates airline park|johannesburg|soweto|fnb stadium|soccer city", 1767), (r"bloemfontein|free state stadium|toyota stadium|vodacom park", 1396),
        (r"kimberley|griqua park|suzuki stadium|tafel lager park", 1224), (r"potchefstroom|olen park|profert", 1335), (r"welkom", 1376), (r"polokwane|mokaba", 1310),
        (r"witbank|emalahleni|puma stadium", 1600), (r"nelspruit|mbombela", 658),
        (r"cape town|newlands|dhl stadium|stellenbosch|danie craven|durban|kings park|gqeberha|port elizabeth|nelson mandela bay|east london|wellington, south", 25)]


def _par():
    if "par" not in _C:
        with open(os.path.join(HERE, "params", "free_params.json"), encoding="utf8") as f:
            _C["par"] = json.load(f)
    return _C["par"]


def _names():
    if "names" not in _C:
        with open(os.path.join(HERE, "params", "names.json"), encoding="utf8") as f:
            _C["names"] = json.load(f)
    return _C["names"]


def _when(game, as_of):
    """free_lib.when for the training cutoff: a game that starts after the cutoff is answered from the saved state even on 21 December; rest is only counted from days whose results are complete."""
    day, cut, through = L.when(game, as_of, STATE_DAY)
    if as_of is None and cut is not None and day == STATE_DAY:
        try:
            t = dt.datetime.fromisoformat(str(game.get("scheduled_start")).strip())
            cut = None if t.tzinfo and t >= CUTOFF else cut
        except ValueError:
            pass
    return day, cut, min(COMPLETE, STATE_DAY if cut is None else through)


def _corrected(h):
    """Facts put right in main's stored table (params/corrections.json): one name and key per club, points, neutral grounds, dates, and games whose host was listed second. Sets the day of every game."""
    import pandas as pd
    with open(os.path.join(HERE, "params", "corrections.json"), encoding="utf8") as f:
        fix = json.load(f)
    for comp, names in fix["names"].items():
        for s in ("home", "away"):
            k = h.competition.eq(comp) & h[s].isin(names)
            old = h.loc[k, s]
            h.loc[k, s + "_key"], h.loc[k, s] = old.map({n: v[1] for n, v in names.items()}), old.map({n: v[0] for n, v in names.items()})
    at = h.reset_index().drop_duplicates("source_ref").set_index("source_ref")["index"]
    for ref, values in fix["games"].items():
        for c, v in values.items():
            h.loc[at[ref], c] = v
    i = at[fix["turned"]].to_numpy()
    for a, b in (("home", "away"), ("home_key", "away_key"), ("home_score", "away_score"), ("tries_home", "tries_away"), ("pens_home", "pens_away")):
        h.loc[i, a], h.loc[i, b] = h.loc[i, b].to_numpy(), h.loc[i, a].to_numpy()
    h["day"] = pd.to_datetime(h.date).map(dt.date.toordinal)
    return h


def _results(cut=None, old=False):
    """All stored results (main's plus the added ones), with one key per club; only games before the day `cut` if given.

    old: the table of the release before 23 December 2026, for the parts that keep their earlier settings (sevens, small_leagues.py)."""
    import pandas as pd
    c = ("results", old)
    if c not in _C:
        x = pd.read_csv(os.path.join(HERE, "params", "extra_history.csv.gz"), dtype={"home_key": str, "away_key": str}, keep_default_na=False, na_values=[""])
        for k in ("home_key", "away_key"):                 # the added rows write club 25913 as 25913.0
            x[k] = x[k].str.replace(r"\.0$", "", regex=True)
        if old:
            h = pd.concat([B._history(), x[x.source_ref.str.startswith("kaggle:")]], ignore_index=True)
            h["day"] = pd.to_datetime(h.date).map(dt.date.toordinal)
        else:
            h = _corrected(pd.concat([B._history(), x], ignore_index=True))
        _C[c] = h
    h = _C[c]
    return h if cut is None else h[h.day < cut].copy()


def _part(name, cut=None):
    """Sevens ("sevens") or the men's fifteens behind small_leagues.py ("base") of the completed table (table.py), before the day `cut` if given."""
    if ("part", name) not in _C:
        _C["part", name] = getattr(T, name)(T.load())
    h = _C["part", name]
    return h if cut is None else h[h.day < cut].reset_index(drop=True)


def _recent(cut, key, day):
    """Stored games of a side in the three years before the game."""
    old = key.startswith("7s")
    c = ("days", cut, old)
    if c not in _C:
        h, d = _part("sevens", cut) if old else _results(cut), {}
        for k in ("home_key", "away_key"):
            for t, v in zip(h[k], h.day):
                d.setdefault(t, []).append(v)
        _C[c] = d
    span = _par()["few"]["days"]
    return sum(day - span <= v < day for v in _C[c].get(re.sub(r"(:e\d+)\.0$", r"\1", key), ()))


SEVENS = r"\b7['\u2019`]?s\b|\bsevens\b|supersevens|\bsvns\b|\bolympics?\b|\bolympic games\b|\brugby (?:7|seven|vii)\b|\b[a\u00e0] (?:7|sept)\b"


def _competition(text):
    """Main's reading of the competition, except a league of another country with the same name ("SCOTLAND: Premiership" is not the English one)
    and sevens events that main would miss or take for fifteens ("World Cup 7's", "HSBC SVNS International"). Rugby at the Olympics has been sevens since 2016."""
    lane, comp = B.resolve_competition(text)
    if lane == "7s" or re.search(SEVENS, text, re.I):
        return "7s", "SuperSevens" if "super" in text.lower() else "Olympic Sevens" if re.search(r"\bolympics?\b", text, re.I) else "World Rugby Sevens Men"
    home = _names()["league_country"].get(comp)
    m = re.match(r"\s*([A-Za-z .&-]+?)\s*:", text) or re.search(r"\(([A-Za-z .&-]+)\)\s*$", text)
    other = m and L.plain(m[1]) in _names()["countries"] and L.plain(m[1]) not in (home or ())
    return lane, None if home and other else comp


NATIONS = ("Tests", "Six Nations", "The Rugby Championship", "Rugby World Cup")
FILLER = {"ca", "us", "cs", "as", "sc", "ac", "su", "union", "stade", "olympique", "sporting", "china", "republic", "islands", "of", "and"}
NICKNAMES = {"all", "blacks", "springboks", "boks", "wallabies", "los", "pumas", "lelos", "teros", "oaks", "stejarii", "blossoms", "brave", "eagles", "manu", "ikale", "tahi", "flying", "fijians", "azzurri", "bleus"}


def _side(raw, text, lane, comp, S, cut, day):
    """History key of a side, matched only among sides of the same kind; refuses when there are too few earlier games to say anything."""
    need, sel, teams = _par()["few"]["min_games"], r"\bxv$|\bwolfhounds\b|\bclub xv\b|\bfiji warriors\b", S["teams"]
    what = L.kind(raw, text, sel)
    if lane == "7sw":                                       # the stored women's sevens sides are all women and carry no "W"
        what, raw = what.replace("women", "").strip() or "men", re.sub(r"\s+(?:women|w|\(w\))$", "", raw, flags=re.I)
    pool = {k: v for k, v in teams.items() if L.kind(v["name"], reserve=sel) == what}
    name = _names()["clubs"].get(L.plain(raw), raw) if lane == "15s" else raw
    if name == raw:                                        # "Hawkes Bay" is spelled "Hawke's Bay" in the results
        name = next((v["name"] for v in pool.values() if L.plain(v["name"]) == L.plain(raw)), raw)
    key, how = B.resolve_team(name, lane, comp, pool)
    if key is not None and how.startswith("matched"):       # a loose match: extra words are fine only within the club's own competition
        extra = B._tokens(name) - B._tokens(teams[key]["name"]) - FILLER
        if extra - (NICKNAMES if comp in NATIONS else set()) and (comp in NATIONS or comp not in teams[key]["comps"]):
            key = None
    n = _recent(cut, key, day) if key else 0
    if key and (n < need or comp not in teams[key]["comps"]):      # the same club under another name in another table
        for g in _names()["same_club"]:
            if teams[key]["name"] in g:
                alt = [(comp in v["comps"], _recent(cut, k, day), k) for k, v in pool.items() if v["name"] in g and k.startswith("15s:") and (":cc:" in k) == (":cc:" in key)]
                alt = max((a for a in alt if a[1] >= need), default=None)
                if alt and (alt[0] or n < need):
                    n, key = alt[1:]
    if n < need:
        raise L.no_history(raw, what, n, need)
    return key, n


def settings(old=False):
    """Fitted settings that a refit starts from: the full retrain of 23 December 2026 for fifteens, the earlier ones for sevens and small_leagues.py."""
    if "settings" not in _C:
        with open(os.path.join(HERE, "params", "settings.json"), encoding="utf8") as f:
            _C["settings"] = json.load(f)
    return _C["settings"]["before_23_december" if old else "fifteens"]


def _state(cut, lane="15s"):
    """(P, S): the saved state, or a refit on results before the day `cut`. Sevens have their own state: settings and results of the release before 23 December 2026."""
    c = (lane, cut)
    if c not in _C:
        if lane != "15s" and cut is not None:
            _C[c] = _sevens(cut)
        elif cut is None:
            with gzip.open(os.path.join(HERE, "params", "state.json.gz" if lane == "15s" else "state_sevens.json.gz"), "rt", encoding="utf8") as f:
                d = json.load(f)
            _C[c] = d["P"], d["S"]
        else:
            day, h = dt.date.fromordinal(cut).isoformat(), _results(cut)
            if len(h) < 3000:
                raise L.Refuse(f"too few results before {day}")
            P, S = _refit(h, settings(), day)
            _C[c] = P, json.loads(json.dumps(S, default=B._jsonable))
    return _C[c]


def _sevens(cut):
    """(P, S) of men's and women's sevens after every game before the day `cut`: the engine with the settings of before 23 December 2026; spread and key numbers
    fitted on earlier sevens games alone, up to the last 1 January or 1 July (the saved state: up to the cutoff)."""
    h, eng, d = _part("sevens", cut), settings(True)["engines"], dt.date.fromordinal(cut)
    d = min(d, dt.date.fromordinal(STATE_DAY))
    r = {e: M.run_ratings(h, M.Params(**eng[e]), return_state=True) for e in ("margin", "total")}
    pm, pt, comp = r["margin"][0][:, 0] - r["margin"][0][:, 1], r["total"][0][:, 0] + r["total"][0][:, 1], (h.lane + "/" + h.competition).to_numpy()
    k = (SM.recent(h).min(1) >= 3) & (h.day.to_numpy() < (cut if cut > STATE_DAY else dt.date(d.year, 7 if d.month > 6 else 1, 1).toordinal()))
    if k.sum() < 500:
        raise L.Refuse(f"too few sevens results before {d}")
    dist = M.fit_dist(pm[k], pt[k], h.margin.to_numpy(float)[k], h.total.to_numpy(float)[k], comp[k])
    teams = {}
    for s in ("home", "away"):
        for key, n, c, day in zip(h[s + "_key"], h[s], h.competition, h.day):
            v = teams.setdefault(key, {"name": n, "comps": {}, "last": 0})
            v["name"], v["last"] = (n, int(day)) if day >= v["last"] else (v["name"], v["last"])
            v["comps"][c] = max(v["comps"].get(c, 0), int(day))
    return dict(engines=eng, dist=dist, through=d.isoformat()), dict(as_of=d.isoformat(), engines={e: v[1] for e, v in r.items()}, teams=teams, last_played={k: v["last"] for k, v in teams.items()})


def _refit(h, start, through, **k):
    """model.fit_final on the results `h` with the settings `start`."""
    import pandas as pd
    h = h.sort_values(["day", "source_ref"], kind="stable")
    for c in ("tries_home", "tries_away", "pens_home", "pens_away", "home_score", "away_score", "neutral"):
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h["margin"], h["total"] = h.home_score - h.away_score, h.home_score + h.away_score
    before, known = sys.path[:], set(sys.modules)
    sys.path[:0] = [SPORT, ROOT]                           # the refit imports the sport folder's own modules by name
    try:
        return M.fit_final(h.reset_index(drop=True), start, through, **k)
    finally:
        sys.path[:] = before
        for m in ("baseline", "features", "validate"):
            if m not in known:
                sys.modules.pop(m, None)


def _lineup_shift(inf, game, name, day):
    """(points on the home margin, note): share of each named fifteen that are the team's regular starters (its last ten line-ups), home minus away."""
    named = {}
    for k in ("lineups", "lineup"):
        for v in inf.get(k, []):
            named.update(L.team_map([v], game, ":="))
    named = {s: [n.strip() for n in t.split(",") if n.strip()] for s, t in named.items()}
    if any(len(named.get(s, ())) < 13 for s in ("HOME", "AWAY")):
        return 0.0, ""
    if "sel" not in _C:
        spec = importlib.util.spec_from_file_location("ru_free_lineups", os.path.join(SPORT, "improve_data", "features.py"))
        _C["sel"] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_C["sel"])
        _C["starters"] = _C["sel"].load_state()["starters"]
    x = {s: _C["sel"].selection_share(name[s.lower()], named[s], _C["starters"], day)[0] for s in named}
    if not all(np.isfinite(v) for v in x.values()):
        return 0.0, ""
    add = _par()["lineup"]["per_share"] * (x["HOME"] - x["AWAY"])
    return add, f"line-ups: {x['HOME']:.0%} regular starters against {x['AWAY']:.0%}, margin {add:+.1f}"


def _altitude(comp, home, neutral, text, year):
    """(points on the total, note, whether the ground is unknown)."""
    p = _par()["altitude"]
    b = p[str(min(max(year, 2012), 2027))]
    from ml.boost import travel
    site = travel.find("Rugby Union", "team", home) if home else None
    at_home = home == "South Africa" or (site is not None and site.tz == "Africa/Johannesburg")
    text = text.lower() if at_home else text.lower().replace("toyota stadium", "")          # Japan and Texas have one too
    alt = next((a for rx, a in HIGH if re.search(rx, text)), None)
    if alt is None and site and not neutral:
        alt = site.alt
    comps = _par()["altitude_competitions"]
    level = b[1 + comps.index(comp)] if comp in comps else 0.0
    if alt is None:
        return level, "", home == "South Africa"
    add = b[0] * alt / 1000 + level
    return add, f"ground {alt:,.0f} m above sea level: total {add:+.1f}" if alt >= 300 else "", False


def _rested(t, day, last, recent):
    """A team of the feature engine whose last game was on `last`; its rating keeps the fade for the real gap in the state."""
    if not t.get("last"):
        return t
    f = 0.5 ** (max(day - t["last"] - 45, 0) / 220)
    return dict(t, last=last, recent=recent, rating=t["rating"] * f, surface={k: v * f for k, v in t["surface"].items()})


def _small(game, comp, day, cut):
    """A game of a league the main model has no results for (small_leagues.py), when "small_leagues" is on in free_params.json."""
    raw = [str(game.get(s) or "").strip() for s in ("home", "away")]
    if not all(raw):
        raise L.Refuse("a team name is missing")
    neutral = str(game.get("neutral")).lower() in ("true", "1") or bool(re.search(r"\bneutral\b", " ".join(L.info(game).get("venue", [])) + " " + str(game.get("venue") or ""), re.I))
    pm, pt, mm, mt, a, b = SM.distribution(comp, *raw, day, cut, neutral, L, M, lambda: (settings(True), _part("base", cut)))
    few = min((a, b), key=lambda x: x[1])
    basis = (NEUTRAL + "; " if neutral else "") + (f"rugby union ratings of {comp} alone, no bookmaker number used; {KNOWN if cut is None else 'results before ' + str(dt.date.fromordinal(cut))}; expected margin {mm:+.1f} (home), "
             f"total {mt:.1f}; 80 minutes, a draw is a push for the winner; earlier games in the last three years {a[1]} and {b[1]}; "
             "this league was tested only against a league average (its usual score, home edge and spread), never against bookmakers")
    return dict(pm=pm, pt=pt, basis=basis, missing=["line-ups (both starting fifteens)"] + ([f"few earlier games ({few[1]} in the last three years) for {few[0]}: the real spread is wider than shown"] if few[1] < 10 else []))


def _womens(game):
    """The women's competition of a request that names a men's one but two women's sides ("Six Nations", "England W" against "France W"), else None."""
    text = str(game.get("competition") or "")
    if re.search(SEVENS, text, re.I) or not all(L.kind(str(game.get(s) or "")) == "women" for s in ("home", "away")):
        return None
    c = _competition(text)[1]
    return {"Six Nations": "Women's Six Nations", "Rugby World Cup": "Women's Rugby World Cup", "Tests": "Women's Internationals", "Premiership": "Premiership Women's Rugby"}.get(c)


def _dist(game, as_of):
    inf = L.info(game)
    day, cut, through = _when(game, as_of)
    if _par().get("small_leagues"):
        small = SM.league(game.get("competition"), L.plain) or _womens(game)
        if small:
            return _small(game, small, day, cut)
    last, notes, missing = L.last_played(game, day, through, _par()["typical_rest"])
    week = L.games_7d(game, day, last)
    text = str(game.get("competition") or "")
    lane, comp = _competition(text)
    if comp is None:
        raise L.Refuse(f"competition {text[:40]!r} is not one of the modelled ones, so its level is not known and no number is given", [f"results of {text!r}"])
    raw = {s: str(game.get(s) or "").strip() for s in ("home", "away")}
    if not all(raw.values()):
        raise L.Refuse("a team name is missing")
    if lane == "15s" and any(re.search(SEVENS, v, re.I) for v in raw.values()):
        raise L.Refuse(f"a side is named as a sevens side but {text[:40]!r} reads as a fifteen-a-side competition; the two are different games, so no number is given", ["whether this is sevens or fifteen-a-side"])
    P, S = _state(cut, lane)
    prefix = lane
    if lane == "7s" and all(L.kind(v, text) == "women" for v in raw.values()):
        lane, prefix, comp = "7s_women", "7sw", "Olympic Sevens Women" if comp == "Olympic Sevens" else "World Rugby Sevens Women"
    found = {s: _side(raw[s], text, prefix, comp, S, cut, day) for s in raw}
    key, recent = {s: v[0] for s, v in found.items()}, {s: v[1] for s, v in found.items()}
    if key["home"] == key["away"]:
        raise L.Refuse(f"both sides read as {S['teams'][key['home']]['name']}")
    name = {s: S["teams"][k]["name"] for s, k in key.items()}
    text = " ".join(inf.get("venue", [])) + " " + str(game.get("venue") or "")
    neutral = str(game.get("neutral")).lower() in ("true", "1") or bool(re.search(r"\bneutral\b", text, re.I))
    cname, k2 = lane + "/" + comp, key
    turned = False
    if lane != "15s" and comp != "SuperSevens" and str(game.get("neutral")).lower() not in ("false", "0"):
        land = None if neutral else T.host(L.plain(str(game.get("competition") or "") + " " + text), dt.date.fromordinal(day).year)
        turned = land is not None and land == name["away"]
        if turned:                                         # the host is typed second: priced as the home side and turned back
            k2 = dict(home=key["away"], away=key["home"])
        if not neutral:
            notes.append(f"the home edge goes to the host, {land}" if land in name.values() else "no home edge: neither side is known to be the host")
        ground = neutral or land not in name.values()
    else:
        ground = neutral
    om, ot = (M.engine_row(S["engines"][e], M.Params(**P["engines"][e]), k2["home"], k2["away"], cname, day, ground)[None, :] for e in ("margin", "total"))
    if lane == "15s":
        import pandas as pd
        from ml.sport_models import engine
        ds, lp = S["design"], S["last_played"]
        pool, blank, side = ds["teams"].get(cname, {}), engine.blank(9), {}
        played = {s: last[s.upper()] if last[s.upper()] is not None else lp.get(k2[s], day - 60) for s in raw}
        for s in raw:
            t = pool.get(name[s], blank)
            side[s] = t if last[s.upper()] is None else _rested(t, day, last[s.upper()], week[s.upper()])
        x = engine.row("rugby_union", ds["groups"].get(cname, engine.blank(2)), side["home"], side["away"], day, cname, neutral)
        g1 = pd.DataFrame(dict(date=[dt.date.fromordinal(day).isoformat()], competition=[comp], neutral=[float(neutral)]))
        rest = np.array([[min(day - played["home"], 60), min(day - played["away"], 60)]], float)
        XM, XT, _, _ = M.feature_blocks(g1, om, ot, np.asarray([x], float), P["comps"], rest=rest)
        pm, pt = float(M.ridge_apply(P["ridge_m"], XM)[0]), float(M.ridge_apply(P["ridge_t"], XT)[0])
        add, how, unknown = _altitude(comp, name["home"], neutral, text, dt.date.fromordinal(day).year if cut else 2027)
        pt += add
        if how:
            notes.append(how)
        add, how = _lineup_shift(inf, game, name, cut if cut is not None else day)
        pm += add
        if how:
            notes.append(how)
        else:
            missing.append("line-ups (both starting fifteens)")
        if unknown:
            missing.append("venue (altitude of the ground matters in South Africa)")
    else:
        pm, pt = float(om[0, 0] - om[0, 1]) * (-1 if turned else 1), float(ot[0, 0] + ot[0, 1])
        notes.append(f"read as sevens ({comp}): ratings only, settings from before the retrain of 23 Dec 2026"
                     + ("; tested only against a tournament average, never against bookmakers" if comp.startswith("World") or lane == "7s_women" else ""))
    n = [S["engines"]["margin"]["ngames"].get(k, 0) for k in key.values()]
    few = min(recent, key=recent.get)
    if recent[few] < 10:
        missing.append(f"few earlier games ({recent[few]} in the last three years) for {raw[few]}: the real spread is wider than shown")
    fm, ft = M.pmfs(P["dist"], [-pm if turned else pm], [pt], [cname])
    if turned:
        fm = fm[:, ::-1]
    basis = (NEUTRAL + "; " if neutral else "") + (f"rugby union score model, no bookmaker number used; {KNOWN if cut is None else 'results before ' + str(dt.date.fromordinal(cut))}; expected margin {pm:+.1f} (home), "
             f"total {pt:.1f}; 80 minutes, a draw is a push for the winner; earlier games {n[0]} and {n[1]} (last three years {recent['home']} and {recent['away']})" + "".join("; " + v for v in notes))
    return dict(pm=fm[0], pt=ft[0], basis=basis, missing=missing)


def predict(game, contracts, as_of=None):
    try:
        d = _dist(game, as_of)
    except L.Refuse as e:
        return L.refused(contracts, str(e), e.missing)
    return L.rows(contracts, d["pm"], MR, d["pt"], TR, d["basis"], d["missing"])


def joint(game, as_of=None):
    try:
        d = _dist(game, as_of)
    except L.Refuse:
        return None
    ws, c = np.asarray(_par()["score"]), _par()["tilt"]
    (mm, sm), (mt, st) = L.moments(d["pm"], MR), L.moments(d["pt"], TR)

    def seed(h, a):
        zm, zt = (h - a - mm) / sm, (h + a - mt) / st
        return ws[np.minimum(h, len(ws) - 1)] * ws[np.minimum(a, len(ws) - 1)] * np.exp(np.clip(c[0] * np.abs(zm) * zt + c[1] * zm * zt, -12, 12))

    h, a, w = L.couple(d["pm"], MR, d["pt"], TR, seed)
    return L.joint_dict(h, a, w, d["basis"], "Margin and total follow predict(); team scores carry the learned weights of common rugby scores.")
