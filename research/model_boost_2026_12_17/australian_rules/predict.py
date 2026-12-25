"""Australian rules (AFL, AFLW) probabilities for the owner's request format, from committed files only.

    from predict import predict
    game = ml.one_chat_ops.parse_message(text); contracts = ml.one_chat_ops.contracts_for(game)
    rows = predict(game, contracts)              # state as of 15 Dec 2026 (params/model_2026_12_15.json)

Each contract row comes back with "p" (probability the side wins), "p_push" (exact-line or draw mass; 0 for half-point
lines) and "basis". p + p_push + p(other side) = 1. Finals include extra time (AFL-ET-1); home-and-away draws stand
(WINNER draw = push). Model: mean of a points/scoring-shot attack-defence rating, a ridge and a gradient-boosted
correction; outcome distribution = jointly resampled standardized out-of-time residuals (margin, total), simulated to
integer scores. as_of earlier than the committed state needs the private history table (history= or
~/sports_private_data/model_boost_2026_12_17/australian_rules/tables/games.csv): then everything is refitted on games
known before as_of (no look-ahead).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import date

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import model as M  # noqa: E402
import fitting as FT  # noqa: E402

PARAMS = os.path.join(HERE, "params", "model_2026_12_15.json")
PRIVATE_GAMES = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules/tables/games.csv")
DRAWS = 200_000
_CACHE: dict = {}

TEAMS = ["Adelaide", "Brisbane Lions", "Carlton", "Collingwood", "Essendon", "Fremantle", "Geelong", "Gold Coast",
         "Greater Western Sydney", "Hawthorn", "Melbourne", "North Melbourne", "Port Adelaide", "Richmond", "St Kilda",
         "Sydney", "West Coast", "Western Bulldogs"]
ALIAS = {
    "gws": "Greater Western Sydney", "gws giants": "Greater Western Sydney", "gw sydney": "Greater Western Sydney",
    "giants": "Greater Western Sydney", "kangaroos": "North Melbourne", "roos": "North Melbourne", "north": "North Melbourne",
    "footscray": "Western Bulldogs", "bulldogs": "Western Bulldogs", "dogs": "Western Bulldogs", "swans": "Sydney",
    "sydney swans": "Sydney", "brisbane": "Brisbane Lions", "lions": "Brisbane Lions", "crows": "Adelaide",
    "adelaide crows": "Adelaide", "cats": "Geelong", "geelong cats": "Geelong", "suns": "Gold Coast", "gold coast suns": "Gold Coast",
    "eagles": "West Coast", "west coast eagles": "West Coast", "dockers": "Fremantle", "fremantle dockers": "Fremantle",
    "walyalup": "Fremantle", "euro-yroke": "St Kilda", "yartapuulti": "Port Adelaide", "kuwarna": "Adelaide",
    "narrm": "Melbourne", "waalitj marawar": "West Coast", "wurundjeri": "Collingwood", "power": "Port Adelaide",
    "port": "Port Adelaide", "hawks": "Hawthorn", "magpies": "Collingwood", "pies": "Collingwood", "blues": "Carlton",
    "bombers": "Essendon", "demons": "Melbourne", "dees": "Melbourne", "tigers": "Richmond", "saints": "St Kilda",
}
TEAM_STATE = {"Adelaide": "SA", "Port Adelaide": "SA", "West Coast": "WA", "Fremantle": "WA", "Brisbane Lions": "QLD",
              "Gold Coast": "QLD", "Sydney": "NSW", "Greater Western Sydney": "NSW"}


def team_name(x: str) -> str | None:
    t = re.sub(r"\((?:W|AFLW|Women)\)|\bAFLW\b|\bWomen\b|\bW\b", "", str(x), flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" -/")
    cands = [t] + [p.strip() for p in re.split(r"[/()]", t) if p.strip()]
    for part in cands:
        low = part.lower()
        for team in TEAMS:
            if low == team.lower():
                return team
        if low in ALIAS:
            return ALIAS[low]
        for k, v in ALIAS.items():
            if low.endswith(" " + k):
                return v
        for team in TEAMS:
            if len(low) >= 4 and team.lower().startswith(low):
                return team
    return None


def competition(name: str) -> str:
    n = str(name).upper()
    if "AFLW" in n or "WOMEN" in n:
        return "AFLW"
    if re.search(r"\bAFL\b", n) or "PREMIERSHIP" in n:
        return "AFL"
    return "OTHER"


def load(path: str = PARAMS) -> dict:
    if path not in _CACHE:
        _CACHE[path] = json.load(open(path, encoding="utf8"))
    return _CACHE[path]


def _fit_for(as_of: str | None, history=None) -> tuple[dict, str]:
    fit = load()
    if as_of is None or as_of[:10] >= fit["as_of"][:10]:
        return fit, f"state through {fit.get('built', {}).get('through', fit['as_of'])}"
    import pandas as pd
    if history is None:
        if not os.path.exists(PRIVATE_GAMES):
            raise ValueError(f"as_of {as_of} is before the committed state ({fit['as_of']}); pass history= (games table)")
        history = pd.read_csv(PRIVATE_GAMES)
        history = history[(history.comp == "AFLW") | (history.season >= 1985)]
    key = ("refit", as_of[:10], len(history), hashlib.sha1(pd.util.hash_pandas_object(history, index=False).values.tobytes()).hexdigest())
    if key not in _CACHE:
        _CACHE[key] = json.loads(json.dumps(FT.fit_all(history, fit["params"], as_of[:10]), default=float))
    f = _CACHE[key]
    return f, f"refitted on games known by {as_of[:10]}"


def ground(text: str, known=()) -> tuple[str, str | None]:
    """(the name the results use for this ground, its state). Reads sponsors' and short names and a city behind a comma: "SCG", "The Gabba, Brisbane"."""
    if "venues" not in _CACHE:
        with open(os.path.join(HERE, "params", "venues.json"), encoding="utf8") as fh:
            _CACHE["venues"] = json.load(fh)["venues"]
    plain = lambda s: " ".join(w for w in re.findall(r"[a-z0-9]+", str(s).lower().replace("'", "").replace(".", "")) if w != "the")  # noqa: E731
    for part in dict.fromkeys((text, text.split(",")[0], text.split(" - ")[0])):
        for state, names in _CACHE["venues"]:
            if plain(part) in [plain(n) for n in names]:
                return next((n for n in names if n in known), names[0]), state
    return text, None


def _features(fit: dict, comp: str, home: str | None, away: str | None, day: int, final: bool, neutral: bool,
              venue: str | None, venue_state: str | None, notes: list):
    p = fit["params"]
    c = fit["comps"][comp]
    lenf = M.length_factor(comp, date.fromordinal(day).isoformat())
    L = c["L"] * lenf
    sc = L / 90.0

    def team(t):
        if t is None or t not in c["teams"]:
            return 0.0, 0.0, day - 60, 0, [None] * 6
        A, D, last, ns = c["teams"][t]
        if day - last > p["gap"]:  # new season: same regression as the rating engine
            s_, t_ = (A + D) * p["regress"], (A - D) * p.get("regress_t", p["regress"])
            A, D = (s_ + t_) / 2, (s_ - t_) / 2
        return A, D, last, ns, c["lagged"].get(t, [None] * 6)

    Ah, Dh, lh, _, gh = team(home)
    Aa, Da, la, _, ga = team(away)
    hs_state = TEAM_STATE.get(home, "VIC") if home else "VIC"
    as_state = TEAM_STATE.get(away, "VIC") if away else "VIC"
    if neutral:
        vstate, hi, ai, hk, ak, fd = None, 0.0, 0.0, 0.0, 0.0, 0.0
        notes.append("neutral venue: no travel or ground-familiarity edge")
    else:
        hv = c["home_venue"].get(home) if home else None
        if venue:
            venue, where = ground(str(venue), {k for t in c["familiarity"].values() for k in t})
            venue_state = venue_state or where
        venue = venue or (hv[0] if hv else None)
        vstate = venue_state or (hv[1] if hv and venue == hv[0] else hs_state)
        hi, ai = float(hs_state != vstate), float(as_state != vstate)
        hk, ak = M.km(hs_state, vstate), M.km(as_state, vstate)

        def fam(t):
            lst = c["familiarity"].get(t, {}).get(venue, []) if t else []
            return sum(1 for x in lst if day - 3 * 365 <= x < day)
        fd = float(np.log1p(fam(home)) - np.log1p(fam(away)))
        notes.append(f"venue assumed {venue or 'home state'} ({vstate})")
    H = sc * (p["h0"] + p["h_inter"] * (ai - hi) + p["h_km"] * (ak - hk) / 1000.0 + p["h_fam"] * fd)
    eh = L + (Ah - Da) * sc + H / 2
    ea = L + (Aa - Dh) * sc - H / 2
    rest = lambda last: min(day - last, 60)
    row = dict(m_rate=eh - ea, t_rate=eh + ea, hga=H, rdiff=((Ah + Dh) - (Aa + Da)) * sc, rsum=((Ah - Dh) + (Aa - Da)) * sc, L=L,
               final=float(final), inter_diff=ai - hi, km_diff=(ak - hk) / 1000.0, fam_diff=fd,
               rest_diff=float(np.clip(rest(lh), 4, 14) - np.clip(rest(la), 4, 14)), aflw=float(comp == "AFLW"))
    names = ["form_resid", "accuracy", "i50_share", "clr_share", "cp_share", "tk_share"]
    for k, nm in enumerate(names):
        x = np.nan if gh[k] is None else gh[k]
        y = np.nan if ga[k] is None else ga[k]
        row[nm + "_diff"], row[nm + "_sum"] = x - y, x + y
    return row


def project(fit: dict, comp: str, row: dict):
    c = fit["comps"][comp]
    parts = [np.array([row["m_rate"], row["t_rate"]])]
    if c.get("ridge"):
        xc = np.array([[row[k] for k in FT.CORE]])
        parts.append(np.array([xc[0, j] + FT.ridge_pred(c["ridge"][j], xc)[0] for j in range(2)]))
    if fit["gbm"]["models"]:
        z = np.array([[row[k] / row["L"] if k in FT.GBM_SCALE else row[k] for k in fit["gbm"]["cols"]]])
        parts.append(np.array([[row["m_rate"], row["t_rate"]][j] + FT.hgb_predict(fit["gbm"]["models"][j], z)[0] * row["L"]
                               for j in range(2)]))
    return np.mean(parts, axis=0)


def predict(game: dict, contracts: list[dict], as_of: str | None = None, history=None, draws: int = DRAWS) -> list[dict]:
    fit, state_note = _fit_for(as_of, history)
    notes: list[str] = []
    comp = competition(game.get("competition", ""))
    if comp == "OTHER" or comp not in fit["comps"]:
        notes.append(f"competition {game.get('competition')!r} not modelled: AFL-level prior")
        comp_fit = "AFL"
    else:
        comp_fit = comp
    home, away = team_name(game.get("home", "")), team_name(game.get("away", ""))
    for raw, t in ((game.get("home"), home), (game.get("away"), away)):
        if comp == "OTHER" or t is None or t not in fit["comps"][comp_fit]["teams"]:
            notes.append(f"unknown team {raw!r}: competition-average prior")
    if comp == "OTHER":
        home = away = None
    start = game.get("scheduled_start") or as_of or fit["as_of"]
    day = date.fromisoformat(str(start)[:10]).toordinal()
    text = (str(game.get("competition", "")) + " " + str(game.get("stage", ""))).lower()
    final = bool(game.get("final")) or "final" in text
    row = _features(fit, comp_fit, home, away, day, final, bool(game.get("neutral")), game.get("venue"), game.get("venue_state"), notes)
    mu_m, mu_t = project(fit, comp_fit, row)
    rm = M.ResidualModel.from_json(fit["residual"][comp_fit])
    seed = int(hashlib.sha1(f"{comp_fit}|{home}|{away}|{day}|{fit['as_of']}".encode()).hexdigest()[:8], 16)
    h, a = rm.simulate(mu_m, mu_t, draws, np.random.default_rng(seed), final=final)
    m, t = h - a, h + a
    basis_core = (f"{comp_fit} boost model ({state_note}); projected margin {mu_m:+.1f} (home), total {mu_t:.1f}; "
                  f"{draws:,} simulated scores{'; finals incl. extra time' if final else '; draw stands'}")
    out = []
    for c in contracts:
        fam, side = c.get("family"), c.get("side")
        line = float(c["line"]) if str(c.get("line", "")).strip() not in ("", "None") else 0.0
        if fam == "TOTAL":
            v = (t - line) if side == "OVER" else (line - t)
        elif fam in ("HANDICAP", "WINNER"):
            v = (m if side == "HOME" else -m) + (line if fam == "HANDICAP" else 0.0)
        else:
            r = dict(c, p=None, p_push=None, basis=f"family {fam} not priced for Australian rules")
            out.append(r)
            continue
        r = dict(c)
        r["p"] = float(np.clip((v > 0).mean(), 1e-6, 1 - 1e-6))
        r["p_push"] = float((v == 0).mean())
        r["basis"] = basis_core + ("; " + "; ".join(dict.fromkeys(notes)) if notes else "")
        out.append(r)
    return out


if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(HERE, "../../..")))
    from ml.one_chat_ops import contracts_for, parse_message
    msg = "" if sys.stdin.isatty() else sys.stdin.read()
    if not msg.strip():
        msg = ("Upcoming Australian Rules Game: Collingwood vs Carlton, AFL,\n"
               "Estimated Game Time Start: 20 March 2027, 7:40 PM AEDT (can be delayed so continue the process as normal)\n\n"
               "Collingwood -12.5\nCarlton +12.5\nCombined Total: Over/Under 165.5 Points\n")
    g = parse_message(msg)
    for r in predict(g, contracts_for(g)):
        print(r["label"], r["family"], r["side"], r["line"], round(r["p"], 4), round(r["p_push"], 4), "|", r["basis"])
