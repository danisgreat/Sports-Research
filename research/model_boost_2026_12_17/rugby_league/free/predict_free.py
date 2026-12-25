"""Rugby league (NRL, Super League and lower UK leagues, state cups, French Elite 1, women's, Origin, tests) without any bookmaker number. Golden point included.

    rows = predict(game, contracts, as_of=None)      p, p_push, basis, info_missing, mean, sd per contract
    dist = joint(game, as_of=None)                   weighted final scores (home, away)

A side is matched only to earlier games of its own kind (women, under-21 and second sides never get the first team's results); a side with no stored game in the
last three years is refused.

Score model: main's `predict.py` (three rating systems blended) with the settings and ratings of the final refit of 25 December 2026 on the completed table (params/, made by refit.py), plus the improvement round's price-free pieces: venue, player values of the named NRL seventeen,
rain on the total, and a correction of UK totals for one-sided games. The contract line is used only as the threshold. Prices, odds, openers, closers, book names and notes are never read.

Optional game keys: neutral, venue, home_last_played, away_last_played (dates of each side's last game), home_games_7d,
away_games_7d (games in the last seven days), and info lines Venue, Weather, Lineups, Out."""
import datetime as dt
import difflib
import importlib.util
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import free_lib as L  # noqa: E402


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B = _module("rl_free_base", os.path.join(SPORT, "predict.py"))
B.PDIR = os.path.join(HERE, "params")                                # the final refit of 25 December 2026 (refit.py); main's own params/ stay as they were
FRENCH = "FR_ELITE1"                                                 # French Elite 1 / Super XIII, men: ratings of its own, never Elite 2, women or juniors
B.POOL_RULES = [(r"\belite (?:1|one)\b|\bsuper xiii\b", FRENCH, FRENCH), *B.POOL_RULES]
I = _module("rl_free_pieces", os.path.join(SPORT, "improve_model", "predict_improved.py"))      # only its price-free pieces are used
MR, TR = B.MGRID, B.TGRID
NEUTRAL = "neutral ground: depends on which side is typed first, use the official order; less certain"      # in front of the basis: the start is all that ml.boost prints
CUTOFF = dt.datetime(2026, 12, 21, 13, tzinfo=dt.timezone.utc)      # 22 December 2026, 12:00 AM AEDT: no result that finished later is in the table, the ratings or any fitted number
KNOWN = "results known by 22 Dec 2026 12:00 AM AEDT (21 Dec 13:00 UTC)"
STATE_DAY = dt.date(2026, 12, 21).toordinal()                        # games up to this day are answered from the results before them
COMPLETE = dt.date(2026, 12, 15).toordinal()                         # last day that was checked for results (the last stored game is of 21 November)
CLUB = ("NRL", "UK", "NSW_CUP", "QLD_CUP")
WOMEN_POOL = {"NRL": "NRLW", "UK": "W_SL", "INTL": "W_INTL", "ORIGIN": "W_ORIGIN", "NSW_CUP": "W_STATE", "QLD_CUP": "W_STATE"}
FILLER = {"rlfc", "arlfc", "arl", "xiii", "city", "aitu", "kukis", "mate", "maa", "toa", "nz", "bati"}
_C = {}


def _par():
    if "par" not in _C:
        with open(os.path.join(HERE, "params", "free_params.json"), encoding="utf8") as f:
            _C["par"] = json.load(f)
    return _C["par"]


def _replay(day, pool):
    """main's replay on the completed table (table.py): results before the day only."""
    sys.path[:0] = [p for p in (SPORT, HERE) if p not in sys.path]
    import model
    import table
    keep = model.load_table
    model.load_table = table.load if keep is table._load else keep
    try:
        return B._replay(day, pool)
    finally:
        model.load_table = keep


def _rested(st, grp, pool, keys, day, last, week):
    """The state with each side's last game on the given (or typical) day. Ratings keep the fade for the real gap in the state."""
    groups = st["engine_state"]["teams"]
    teams = dict(groups.get(grp, {}))
    for k, s in zip(keys, ("HOME", "AWAY")):
        t = teams.get(f"{pool}:{k}")
        if t and t.get("last") and last[s] is not None:
            f = 0.5 ** (max(day - t["last"] - 45, 0) / 220)
            teams[f"{pool}:{k}"] = dict(t, last=last[s], recent=week[s], rating=t["rating"] * f, surface={g: v * f for g, v in t["surface"].items()})
    return dict(st, engine_state=dict(st["engine_state"], teams=dict(groups, **{grp: teams})))


def _pool(comp, raw):
    """(pool, group, guessed, kind). Women's sides and competitions go to the women's results, whatever the competition is called; the kind of the others is
    checked too, so that an under-21 or academy side never gets the first team's results."""
    pool, grp, guessed = B.resolve_pool(comp)
    kinds = [L.kind(n, comp) for n in raw]
    women = any("women" in k for k in kinds)
    if women and pool not in B.WOMEN:
        if guessed or pool not in WOMEN_POOL:
            raise L.no_history(next(n for n, k in zip(raw, kinds) if "women" in k), "women")
        pool = grp = WOMEN_POOL[pool]
    for n, k in zip(raw, kinds):
        k = k.replace("women", "").strip()
        if pool in ("NSW_CUP", "QLD_CUP", "W_STATE"):
            k = k.replace("reserve or select", "").strip()          # these are the clubs' second sides already
        if k and k != "men":
            raise L.no_history(n, ("women " if women else "") + k)
    return pool, grp, guessed


def _side(raw, pool, teams, day):
    """Team key: found by main's name search, then checked. Every word of the request must belong to the team (one typing slip is allowed for clubs)."""
    asked, words = raw, B._tokens(raw)
    if pool in ("INTL", "W_INTL"):                         # "NZ Kiwis" reads as "new zealand new zealand", which main matched to NZ Maori
        raw = " ".join(dict.fromkeys(words)) if len(set(words)) < len(words) else raw
    key = B.resolve_team(raw, pool, teams)[0]
    need, span = _par()["few"]["min_games"], _par()["few"]["days"]
    if key is None:
        raise L.no_history(asked, "men", 0, need)
    names, last = next((n, d) for k, n, d in teams[pool] if k == key)
    have = {t for n in names for t in B._tokens(n)}
    for t in set(B._tokens(raw)) - have - FILLER:
        if pool in ("INTL", "W_INTL") or not any(t[0] == h[0] and difflib.SequenceMatcher(None, t, h).ratio() >= 0.85 for h in have):
            raise L.no_history(asked, "men", 0, need)
    if day - last > span:
        raise L.no_history(asked, "men", 0, need)
    return key


def _when(game, as_of):
    """free_lib.when for the training cutoff: a game that starts after the cutoff is answered from the saved state even on 21 December; rest is only counted from days whose results were checked."""
    day, cut, through = L.when(game, as_of, STATE_DAY)
    if as_of is None and cut is not None and day == STATE_DAY:
        try:
            t = dt.datetime.fromisoformat(str(game.get("scheduled_start")).strip())
            cut = None if t.tzinfo and t >= CUTOFF else cut
        except ValueError:
            pass
    return day, cut, min(COMPLETE, STATE_DAY if cut is None else through)


def _dist(game, as_of):
    inf = L.info(game)
    day, cut, through = _when(game, as_of)
    last, notes, missing = L.last_played(game, day, through, _par()["typical_rest"])
    week = L.games_7d(game, day, last)
    comp = str(game.get("competition") or "")
    raw = [str(game.get(s) or "").strip() for s in ("home", "away")]
    if not all(raw):
        raise L.Refuse("a team name is missing")
    pool, grp, guessed = _pool(comp, raw)
    if guessed:                                             # main reads any unknown competition as the NRL; a cup for juniors or second sides may be behind the name
        raise L.Refuse(f"competition {comp[:40]!r} is not one of the modelled ones, so its level is not known and no number is given", [f"results of {comp!r}"])
    st = B._load_committed()
    if cut is not None:
        try:
            st = _replay(dt.date.fromordinal(cut), pool)
        except (FileNotFoundError, ValueError, KeyError) as e:
            raise L.Refuse(f"a game that started before the training cutoff (22 Dec 2026 12:00 AM AEDT) needs the private results table: {type(e).__name__} {e}") from None
    if pool == "CROSS" or pool not in st["par"]["years"][str(st["year"])]:
        raise L.Refuse(f"{comp} is not modelled", [f"results of {comp}"])
    keys = [_side(n, pool, st["teams"], day) for n in raw]
    if keys[0] == keys[1]:
        raise L.Refuse(f"both sides read as the same team ({raw[0]!r}, {raw[1]!r})")
    called = [next((x for x in [n, *next(t[1] for t in st["teams"][pool] if t[0] == k)] if B.resolve_team(x, pool, st["teams"])[0] == k), None)
              for n, k in zip(raw, keys)]                 # forecast() searches by name again: give it a name that leads to the same team
    if None in called:
        raise L.no_history(raw[called.index(None)], "men", 0, _par()["few"]["min_games"])
    venue = " ".join(inf.get("venue", [])) or str(game.get("venue") or "")
    neutral = str(game.get("neutral")).lower() in ("true", "1") or bool(re.search(r"\bneutral\b", venue, re.I))
    club = pool in CLUB
    final = bool(re.search(r"final|semi|elimination|qualif|grand", comp + " " + " ".join(inf.get("round", [])), re.I))
    f = B.forecast(pool, grp, called[0], called[1], day, 0.0 if neutral and not club else 1.0, final, _rested(st, grp, pool, keys, day, last, week))
    mu_m, mu_t = f["mu_m"], f["mu_t"]
    imp = I.params()
    if cut is not None:                                     # the saved shares of home grounds run to December 2026: a replay must not see them
        imp = dict(imp, venue=dict(imp["venue"], home_venue_shares={}))
    add, why = (0.0, None) if pool == FRENCH else I.venue_adjust(imp, pool, keys, venue, neutral and not club, club_neutral=neutral and club)      # the ground term was never fitted on French games
    mu_m += add
    notes += [why] if why else []
    lineups, outs = {}, {}
    for k in ("lineups", "lineup"):
        lineups.update(L.people(inf.get(k, []), game))
    for k in ("injuries", "out"):
        outs.update(L.people(inf.get(k, []), game))
    if pool == "NRL":
        if (lineups or outs) and cut is None:
            add, why = I.players_adjust(imp, keys, lineups, outs)
            mu_m += add
            notes += [why] if why else []
        else:
            missing.append("team lists (both final seventeens)")
    if pool in I.WEATHER_POOLS:
        w = L.weather(inf.get("weather", []))
        if w and not w.get("roof"):
            add = imp["weather"]["coef"][0] * float(w["wet"] or w.get("rain_mm", 0) > 0)
            mu_t += add
            notes.append(f"weather: total {add:+.1f}")
        elif not w:
            missing.append("weather")
    if pool == "UK":                                    # one-sided games in the UK competitions score more than the ratings alone expect
        y = _par()["uk_total"]
        lvl, bt, bm = y[str(min(max(dt.date.fromordinal(cut).year if cut else 2027, 2013), 2027))]
        add = lvl + bt * (mu_t - 42) / 10 + bm * min(abs(mu_m), 40) / 10
        mu_t += add
        notes.append(f"UK total level for a game this one-sided {add:+.1f}")
    if pool == FRENCH:
        notes.append("this league was tested only against a league average (its usual score and home edge), never against bookmakers; its totals are not proven better than that average")
    Pm, Pt, _, _ = B.distribution(st, pool, mu_m, mu_t)
    basis = (NEUTRAL + "; " if neutral else "") + (f"rugby league score model ({pool}/{grp}), no bookmaker number used; {KNOWN if cut is None else 'results before ' + str(dt.date.fromordinal(cut))}; expected margin {mu_m:+.1f} "
             f"(home), total {mu_t:.1f}, golden point included" + "".join("; " + n for n in notes))
    return dict(pm=Pm / Pm.sum(), pt=Pt / Pt.sum(), basis=basis, missing=missing)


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
    return L.joint_dict(h, a, w, d["basis"], "Margin and total follow predict(); team scores carry the learned weights of common rugby league scores (6, 12, 18, 24 ...).")
