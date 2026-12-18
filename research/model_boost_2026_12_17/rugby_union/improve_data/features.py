"""Rugby union improve_data feature module (18 December 2026). Pure functions, no network.

Interface for the MODEL agent (kept stable; columns may gain values as the data agent finishes, never change meaning):

    import features as F
    GF = F.load_game_features()      # one row per games-table source_ref (history.csv.gz / model.load_games() key),
                                     # columns ["source_ref"] + F.FEATURES; walk-forward (each value uses only data dated
                                     # before the game's own date, except the venue facts, which are known before kick-off)
    X  = F.align(GF, d)              # same columns re-indexed to a games frame d (e.g. model.load_games()) by source_ref
    EG = F.load_extra_games()        # extra result rows in games.csv schema (Pro D2 2020-21..2026-27 and League One
                                     # 2021-22 games missing from games.csv; source Kaggle archangel0x01 v4, MIT)
    ST = F.load_state()              # live state: recent starters (through the newest lineup), referee table, venues
    x  = F.live_features(game, ST)   # dict of F.FEATURES for one request: game = {"home", "away", "date" (YYYY-MM-DD),
                                     #  "competition", "info": {"venue": ..., "referee": ..., "lineups": {"home": [...],
                                     #  "away": [...]}}}; unknown values are NaN
    F.apply_margin(pm, X), F.apply_total(pt, X)   # dev-fitted adjustments (COEFS); NaN features count as 0
    F.COEFS                          # coefficients fitted on development years only (eval_features.py); {} until written

FEATURES (h = games-table home side, a = away):
- venue_country : country of the ground (World Rugby match API venue.country; ESPN venue address as fallback)
- neutral_wr    : 1 if the venue country is neither team's country, 0 if it is one side's, NaN if unknown. Teams'
                  countries: national sides by name; clubs by their league's country (URC/Super Rugby by club).
                  Only set for games World Rugby lists or whose ESPN venue address names a country.
- neutral_old   : the games-table neutral flag (what the score model was trained with)
- neutral_fix   : the flag to use: neutral_wr where known, else the games-table neutral.
- away_is_host  : 1 if the listed away side is the venue country (the games-table orientation is reversed).
- ref_n         : earlier games of the game's referee (World Rugby officials, position "Referee")
- ref_res_m     : referee's shrunk mean margin residual (home margin minus walk-forward model margin) in earlier
                  games: sum / (n + K_REF)
- ref_res_t     : same for the total (points) residual
- sel_h, sel_a  : share of the starting XV's places held by the team's regular starters (previous 10 lineups within
                  400 days, at least 5), the best model's index, on the refreshed lineups (Kaggle v4 to 18 Oct 2026 +
                  ESPN match rosters for later games and for games the Kaggle table lacks)
- dsel          : sel_h - sel_a
- lu_src        : 1 Kaggle, 2 ESPN roster (refresh), 3 World Rugby team list (internationals), NaN none
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union/improve_data"
PARAMS = HERE / "params"
K_REF = 20.0
FEATURES = ["venue_country", "neutral_old", "neutral_wr", "neutral_fix", "away_is_host", "ref_n", "ref_res_m", "ref_res_t",
            "sel_h", "sel_a", "dsel", "lu_src"]
NUMERIC = [f for f in FEATURES if f != "venue_country"]


def _load_coefs():
    p = PARAMS / "coefs.json"
    return json.loads(p.read_text()) if p.exists() else {}


COEFS = _load_coefs()


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", s).split())


def load_game_features() -> pd.DataFrame:
    p = PRIV / "tables/game_features.parquet"
    if p.exists():
        return pd.read_parquet(p)
    return pd.DataFrame(columns=["source_ref"] + FEATURES)


def align(GF: pd.DataFrame, d: pd.DataFrame) -> pd.DataFrame:
    X = GF.drop_duplicates("source_ref").set_index("source_ref").reindex(d.source_ref.to_numpy())
    X = X.reindex(columns=FEATURES)
    X.index = d.index
    return X


def load_extra_games() -> pd.DataFrame:
    p = PRIV / "tables/extra_games.csv"
    return pd.read_csv(p, low_memory=False) if p.exists() else pd.DataFrame()


# ------------------------------------------------------------------------------------------------- live state / request
CEQ = {"northern ireland": "ireland", "russian federation": "russia", "hong kong china": "hong kong",
       "korea": "south korea", "republic of korea": "south korea", "moldova republic of": "moldova",
       "trinidad tobago": "trinidad and tobago", "cote d ivoire": "ivory coast", "usa": "united states",
       "united states of america": "united states", "czechia": "czech republic", "uae": "united arab emirates",
       "chinese taipei": "taiwan", "great britain": "england"}


def country_norm(s):
    if not isinstance(s, str) or not s.strip():
        return None
    n = norm(s)
    return CEQ.get(n, n) or None


def load_state() -> dict:
    """Committed live state (params/): recent starters (team, date, source_ref, player_id, player_name, jn), team
    countries (team, country), venues (venue_norm, country), referees (ref_id, ref_name, n, res_m, res_t)."""
    st = {}
    for k, f in (("starters", "recent_starters_refreshed.csv.gz"), ("teams", "team_countries.csv"),
                 ("venues", "venues.csv"), ("referees", "referees_state.csv")):
        p = PARAMS / f
        st[k] = pd.read_csv(p, dtype=str, keep_default_na=False) if p.exists() else pd.DataFrame()
    if len(st["referees"]):
        for c in ("n", "res_m", "res_t"):
            st["referees"][c] = pd.to_numeric(st["referees"][c])
    return st


def _match_name(name, names):
    """Exact normalised name, else the best token overlap (Jaccard >= 0.5)."""
    n = norm(name)
    pool = {norm(x): x for x in names}
    if n in pool:
        return pool[n]
    t = set(n.split()) - {"rugby", "rc", "club", "fc", "the", "de", "xv"}
    best, bs = None, 0.0
    for k, v in pool.items():
        u = set(k.split()) - {"rugby", "rc", "club", "fc", "the", "de", "xv"}
        if not t or not u:
            continue
        j = len(t & u) / len(t | u)
        if j > bs:
            best, bs = v, j
    return best if bs >= 0.5 else None


def _player_key(name):
    toks = norm(name).split()
    return (" ".join(toks), (toks[-1] + " " + toks[0][0]) if len(toks) >= 2 else " ".join(toks))


def selection_share(team, players, starters, day, window=10, min_prev=5, max_days=400):
    """Share of the listed starters' places held by the team's regulars (its last `window` lineups before `day`).
    players: list of names, starters first (the first 15 are used). Returns (share or NaN, n_lineups, n_matched)."""
    if not len(starters) or not players:
        return np.nan, 0, 0
    tname = _match_name(team, starters.team.unique())
    if tname is None:
        return np.nan, 0, 0
    s = starters[starters.team.eq(tname)].copy()
    s["dday"] = pd.to_datetime(s.date).map(lambda t: t.toordinal())
    s = s[(s.dday < day) & (day - s.dday <= max_days)]
    games = s.groupby(["source_ref", "dday"]).player_name.apply(list).reset_index().sort_values("dday").tail(window)
    if len(games) < min_prev:
        return np.nan, len(games), 0
    full, short = {}, {}
    for names in games.player_name:
        for nm in set(names):
            a, b = _player_key(nm)
            full[a] = full.get(a, 0) + 1
            short[b] = short.get(b, 0) + 1
    vals, matched = [], 0
    for nm in players[:15]:
        a, b = _player_key(nm)
        c = full.get(a, short.get(b, 0))
        matched += c > 0
        vals.append(c / len(games))
    return (float(np.mean(vals)) if len(vals) >= 13 else np.nan), len(games), matched


def _first(v):
    if isinstance(v, (list, tuple)):
        return v[0] if v else None
    return v


def _lineups(v, game):
    """{"home": [...], "away": [...]} from a dict (home/away or HOME/AWAY keys) or from raw request values
    ('Leinster: a, b, ...; Munster: c, d, ...', one line per team also works)."""
    if isinstance(v, dict):
        return {k.lower(): list(x) for k, x in v.items() if k.lower() in ("home", "away")}
    out = {}
    for line in (v if isinstance(v, (list, tuple)) else [v] if isinstance(v, str) else []):
        for part in str(line).split(";"):
            if ":" not in part:
                continue
            team, names = part.split(":", 1)
            hit = _match_name(team, [game.get("home", ""), game.get("away", "")])
            if hit is None:
                continue
            side = "home" if norm(hit) == norm(game.get("home", "")) else "away"
            out[side] = [n.strip() for n in names.split(",") if n.strip() and n.strip() not in ("...", "\u2026")]
    return out


def live_features(game: dict, st: dict | None = None) -> dict:
    """game: {"home", "away", "date", "neutral" (optional), "info": {...}}; info values may be strings, lists of strings
    (parse_message's game["info"]: lower-case key -> list of values) or, for lineups, {"home": [...], "away": [...]}."""
    st = load_state() if st is None else st
    info = {str(k).lower(): v for k, v in (game.get("info") or {}).items()}
    out = {f: np.nan for f in FEATURES}
    out["venue_country"] = None
    out["neutral_old"] = 1.0 if game.get("neutral") else 0.0
    day = pd.Timestamp(str(game.get("date"))[:10]).toordinal()
    # venue / neutral
    venue = _first(info.get("venue")) or game.get("venue")
    ch = ca = None
    if len(st["teams"]):
        tm = dict(zip(st["teams"].team.map(norm), st["teams"].country))
        h = _match_name(game.get("home", ""), st["teams"].team)
        a = _match_name(game.get("away", ""), st["teams"].team)
        ch, ca = (tm.get(norm(h)) if h else None), (tm.get(norm(a)) if a else None)
    if isinstance(venue, str) and venue.strip():
        vc = None
        if len(st["venues"]):
            vm = dict(zip(st["venues"].venue_norm, st["venues"].country))   # ground names, then city names
            raw = re.sub(r"\(.*?\)", " ", venue)
            parts = [norm(raw)] + [norm(x) for x in raw.split(",")]
            # a named town after the comma decides first (ground names repeat across countries), then the ground
            vc = next((vm[x] for x in parts[2:] + parts[:2] if x in vm), None)
            if vc is None:     # longest known venue name contained in the text (at least two words)
                hits = [k for k in vm if " " in k and len(k) >= 9 and re.search(r"\b" + re.escape(k) + r"\b", parts[0])]
                vc = vm[max(hits, key=len)] if hits else None
        out["venue_country"] = vc
        if "neutral" in venue.lower():
            out["neutral_wr"], out["away_is_host"] = 1.0, 0.0
        elif vc:
            if ch == vc:
                out["neutral_wr"], out["away_is_host"] = 0.0, 0.0
            elif ca == vc:
                out["neutral_wr"], out["away_is_host"] = 0.0, (1.0 if ch else np.nan)
            elif ch and ca:
                out["neutral_wr"], out["away_is_host"] = 1.0, 0.0
    old = 1.0 if game.get("neutral") else 0.0
    out["neutral_fix"] = out["neutral_wr"] if np.isfinite(out["neutral_wr"]) else old
    # referee
    ref = _first(info.get("referee")) or _first(info.get("umpire"))
    R = st.get("referees")
    if isinstance(ref, str) and ref.strip() and R is not None and len(R):
        rn = norm(ref)
        hit = R[R.ref_name.map(norm).eq(rn)]
        if hit.empty:
            last = rn.split()[-1] if rn else ""
            hit = R[R.ref_name.map(lambda x: norm(x).split()[-1] if norm(x) else "").eq(last)]
            hit = hit if len(hit) == 1 else hit.iloc[0:0]
        if len(hit):
            r = hit.sort_values("n").iloc[-1]
            out["ref_n"] = float(r.n)
            out["ref_res_m"] = float(r.res_m)
            out["ref_res_t"] = float(r.res_t)
    # lineups
    lu = _lineups(info.get("lineups") or info.get("lineup"), game)
    for side, col in (("home", "sel_h"), ("away", "sel_a")):
        pl = lu.get(side)
        if pl:
            out[col] = selection_share(game.get(side, ""), list(pl), st["starters"], day)[0]
    out["dsel"] = out["sel_h"] - out["sel_a"]
    if lu:
        out["lu_src"] = 3.0
    return out


def _c(key, name, default=0.0):
    return float((COEFS.get(key) or {}).get(name, default))


def apply_margin(pm, X, use=("lineup",)):
    """Margin projection + terms. lineup: the best model's frozen C4 on the refreshed index (default);
    neutral: N1 and referee: R2 are dev-fitted but did NOT help on the test years (COEFS["recommended"]), so they are
    off unless asked for. NaN features count as 0; the lineup term applies only where dsel is known."""
    X = pd.DataFrame(X) if not isinstance(X, pd.DataFrame) else X
    adj = np.zeros(len(X))
    if "neutral" in use:
        dn = (pd.to_numeric(X.get("neutral_fix"), errors="coerce") - pd.to_numeric(X.get("neutral_old", 0), errors="coerce")).fillna(0)
        adj += _c("N1_margin", "dn") * dn.to_numpy() + _c("N1_margin", "host") * pd.to_numeric(X.get("away_is_host"), errors="coerce").fillna(0).to_numpy()
    if "lineup" in use and "C4" in COEFS:
        ds = pd.to_numeric(X.get("dsel"), errors="coerce")
        adj += np.where(ds.notna(), COEFS["C4"]["c"] + COEFS["C4"]["b"] * ds.fillna(0), 0.0)
    if "referee" in use:
        adj += _c("R2_margin", "c") * pd.to_numeric(X.get("ref_res_m"), errors="coerce").fillna(0).to_numpy()
    return np.asarray(pm, float) + adj


def apply_total(pt, X):
    """Total + R1 referee term (dev-fitted; not better on the test years, see COEFS["recommended"])."""
    X = pd.DataFrame(X) if not isinstance(X, pd.DataFrame) else X
    return np.asarray(pt, float) + _c("R1_total", "c") * pd.to_numeric(X.get("ref_res_t"), errors="coerce").fillna(0).to_numpy()
