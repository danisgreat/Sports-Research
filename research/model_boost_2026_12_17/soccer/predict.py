"""Soccer probabilities for the owner's request format, from committed files only.

    from research.model_boost_2026_12_17.soccer.predict import predict
    rows = predict(game, contracts)        # game, contracts = ml.one_chat_ops.parse_message / contracts_for

Each contract row comes back with "p" (probability the side wins; for an integer line the push is excluded and given
separately as "p_push") and "basis". Families: PERIOD (first-half goals incl. stoppage), TOTAL (90-minute goals),
CORNERS (90-minute corners). Any other family gets p = None with the reason in basis.

as_of: None or a date on/after the committed state date (15 Dec 2026) uses the committed team states. An earlier
as_of rebuilds the states from the private games table using only games played before as_of (needs the private
data folder; raises otherwise). Nothing here reads or uses a bookmaker price.
"""
from __future__ import annotations

import csv
import difflib
import gzip
import io
import json
import math
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PARAMS = HERE / "params"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import model as M  # noqa: E402

FAMILY = {"PERIOD": "fh", "TOTAL": "ft", "CORNERS": "corners"}
STOP = {"fc", "cf", "afc", "sc", "cd", "club", "the", "fk", "sk", "nk", "ac", "sad", "cp", "ssd", "1.", "sv", "ss", "as",
        "calcio", "football", "futbol", "clube", "de", "kv", "kaa", "krc", "rsc", "us", "ud", "rcd", "cfc", "bk", "if", "ff"}
ABBR = {"man": "manchester", "utd": "united", "st": "saint", "w": "women", "wfc": "women", "spurs": "tottenham",
        "wolves": "wolverhampton", "nottm": "nottingham", "sheff": "sheffield", "qpr": "queens park rangers",
        "psg": "paris saint germain", "inter": "internazionale", "atl": "atletico", "ath": "athletic", "dep": "deportivo",
        "cologne": "koln", "monchengladbach": "m gladbach", "munich": "munchen", "turin": "torino", "milan": "milan",
        "lisbon": "lisboa", "prague": "praha", "belgrade": "beograd", "kiev": "kyiv", "seville": "sevilla"}
COUNTRY_WORDS = {"english", "england", "germany", "german", "spain", "spanish", "italy", "italian", "france", "french",
                 "japan", "japanese", "netherlands", "dutch", "portugal", "portuguese", "scotland", "scottish", "turkey",
                 "turkish", "belgium", "belgian", "greece", "greek", "brazil", "brazilian", "argentina", "usa", "us",
                 "mexico", "mexican", "china", "chinese", "korea", "korean", "saudi", "australia", "australian", "the"}
COMP_ALIAS = {"mexican liga bbva mx femenil": "liga mx femenil", "iran persian gulf pro league": "persian gulf pro league",
              "bundesliga 2": "2 bundesliga", "bundesliga 1": "bundesliga", "j league": "j1 league", "j1": "j1 league", "laliga": "la liga",
              "epl": "premier league", "serie a tim": "serie a", "a league": "a league men", "a league men": "a league men",
              "eredivisie": "eredivisie", "primeira liga": "primeira liga", "liga portugal": "primeira liga",
              "ligue 1 mcdonald s": "ligue 1", "championship": "efl championship", "league one": "efl league one",
              "league two": "efl league two", "carabao cup": "efl cup", "league cup": "efl cup",
              "uefa champions league": "uefa champions league", "champions league": "uefa champions league",
              "europa league": "uefa europa league", "conference league": "uefa conference league",
              "k league": "k league 1", "csl": "chinese super league", "brasileirao": "brasileirao serie a",
              "serie a betano": "brasileirao serie a", "saudi professional league": "saudi pro league",
              "roshn saudi league": "saudi pro league", "major league soccer": "mls"}


def norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("'", "")
    s = re.sub(r"\((?:[a-z]{2,4}|\w+)\)", " ", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    toks = [t for t in s.split() if t not in STOP]
    return " ".join(toks) or s.strip()


def expand(n: str) -> str:
    return " ".join(ABBR.get(t, t) for t in n.split())


def _read_csv(name):
    p = PARAMS / name
    if p.with_suffix(p.suffix + ".gz").exists() and not p.exists():
        p = p.with_suffix(p.suffix + ".gz")
    op = gzip.open if p.suffix == ".gz" else open
    with op(p, "rt", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


@lru_cache(maxsize=1)
def load_params():
    meta = json.loads((PARAMS / "meta.json").read_text())
    P = M.Params(**json.loads((PARAMS / "stage1_params.json").read_text()))
    teams = _read_csv("state_teams.csv")
    comps = _read_csv("state_comps.csv")
    pools = {r["pool"]: float(r["S"]) for r in _read_csv("state_pools.csv")}
    cal = json.loads((PARAMS / "calibration.json").read_text())
    trees = {}
    for f in M.FAMILIES:
        p = PARAMS / f"stage2_{f}.json"
        if p.exists():
            trees[f] = json.loads(p.read_text())
    return dict(meta=meta, P=P, teams=teams, comps=comps, pools=pools, cal=cal, trees=trees)


# ------------------------------------------------------------------------------------------ resolution
PLAIN_WORDS = set("al el la le the de du da do des of fc sc cf ac afc fk sk nk kf hnk mb mc cs as asc ca co cd csyd club deportivo united utd city town county athletic "
                  "sport sports sporting sportive stade royal union uni football foot futbol calcio team rovers harriers moors warriors wanderers swifts rangers stars "
                  "ivory coast".split())
ENDINGS = set("united city town county athletic rovers wanderers rangers".split())  # Yangon City is not Yangon United
COMMON_NAMES = set("ittihad hilal ahli nasr shabab wahda merreikh merrikh shorta jaish quds arabi olympic dynamo dinamo spartak lokomotiv lokomotiva real".split())  # shared by many clubs
SAME_WORDS = {"utd": "united", "ahly": "ahli", "hap.": "hapoel", "maccabi": "makabi", "rvs": "rovers"}


def _apart(a, b):
    """Edits between two words, up to 3."""
    if abs(len(a) - len(b)) > 2:
        return 3
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return min(row[-1], 3)


def _alike(a, b):
    """One word written two ways: equal, an abbreviation with a full stop, or one letter apart (two in long words)."""
    if a == b:
        return True
    if a.endswith(".") or b.endswith("."):
        x, y = a.rstrip("."), b.rstrip(".")
        return bool(x) and bool(y) and (y.startswith(x) or x.startswith(y))
    return min(len(a), len(b)) >= 5 and _apart(a, b) <= (2 if min(len(a), len(b)) >= 10 else 1)


def _words(name):
    t = unicodedata.normalize("NFKD", re.sub(r"\([^)]*\)", " ", str(name))).encode("ascii", "ignore").decode().lower().replace("'", "")
    return [SAME_WORDS.get(w, w) for w in re.findall(r"[a-z0-9]+\.?", t)]


def misspelt(a: str, b: str) -> bool:
    """One competition name with a typing slip, not two competitions: short words and numbers must be the same ("WSL" is not the NWSL, "Serie B" is
    not Serie A, "Premier League 2" is not the Premier League), longer words may differ by a letter or two."""
    x, y = a.split(), b.split()
    def near(p, q):
        if p == q:
            return True
        if min(len(p), len(q)) < 5 or {p[:5], q[:5]} == {"niger", "niger"} or {p[:6], q[:6]} == {"austra", "austri"}:
            return False
        return p.startswith(q) or q.startswith(p) or difflib.SequenceMatcher(None, p, q).ratio() >= 0.8       # "egypt" and "egyptian"
    return len(x) == len(y) and all(near(p, q) for p, q in zip(x, y))


class Resolver:
    def same(self, name, i):
        """Is an approximate match the same club? The words that tell clubs apart must agree. Extra words in the name asked for are allowed only
        when the stored name is unlike every other stored club, so "MTK Budapest" is MTK but "Al Ittihad Misurata" is not Al Ittihad."""
        given = _words(name)
        ask = [w for w in given if w.rstrip(".") not in PLAIN_WORDS]
        place = set(self.teams[i]["key"].split("|", 1)[0].split("-"))
        for x in [self.teams[i]["name"], *self.teams[i]["names"].split("|")]:
            full = _words(x)
            have = [w for w in full if w.rstrip(".") not in PLAIN_WORDS]
            ends = ENDINGS & set(given), ENDINGS & set(full)
            if not ask or not have or ends[0] and ends[1] and not ends[0] & ends[1]:
                continue
            if all(any(_alike(a, b) for b in have) for a in ask) and (set(ask) != set(have) or not ends[0] or ends[1] or not set(have) <= place):
                return True
            if all(any(_alike(a, b) for a in ask) for b in have) and not set(have) <= place | COMMON_NAMES:
                if self.seen is None:
                    self.seen = [set(_words(t["name"])) for t in self.teams]
                if sum(set(have) <= w and w != set(given) for w in self.seen) <= 2:
                    return True
        return False

    def __init__(self, teams, comps):
        self.seen = None
        self.teams = teams
        self.comp_names = [c["comp"] for c in comps]
        self.comp_norm = {norm(c.replace("Soccer/", "")): c for c in self.comp_names}
        self.by_norm = {}
        self.members = {}
        for i, t in enumerate(teams):
            if not t["key"].split("|", 1)[1]:
                continue  # games filed with a blank club name: these ratings belong to nobody, and a blank is "contained in" every name
            names = {t["key"].split("|", 1)[1]} | {norm(x) for x in t["names"].split("|") if x}
            for n in names | {expand(n) for n in names}:
                self.by_norm.setdefault(n, set()).add(i)
            for c in t.get("comps", "").split(";"):
                if c:
                    self.members.setdefault(c, set()).add(i)
        self.norm_list = list(self.by_norm)

    def comp(self, text: str):
        n = norm(text.replace("Soccer/", ""))
        n2 = " ".join(t for t in n.split() if t not in COUNTRY_WORDS)
        for cand in (n, COMP_ALIAS.get(n, ""), n2, COMP_ALIAS.get(n2, "")):
            if cand and cand in self.comp_norm:
                return self.comp_norm[cand]
        best = [c for t in (n, n2) for c in difflib.get_close_matches(t, list(self.comp_norm), n=3, cutoff=0.85) if misspelt(t, c)]
        return self.comp_norm[best[0]] if best else None

    def team(self, name: str, comp: str | None, day: int | None = None, women: bool = False):
        i, how = self._team(name, comp, day, women)
        if i is not None and self.teams[i]["key"].split("|")[0].endswith("-w") != women:
            return None, "group mismatch"
        return i, how

    def _team(self, name: str, comp: str | None, day: int | None = None, women: bool = False):
        n = norm(name)
        ne = expand(n)
        pool = self.members.get(comp, set()) if comp else set()

        def pick(ids):
            ids = list(ids)
            if not ids:
                return None
            if women:
                w = [i for i in ids if self.teams[i]["key"].split("|")[0].endswith("-w")]
                ids = w or ids
            else:
                m = [i for i in ids if not self.teams[i]["key"].split("|")[0].endswith("-w")]
                ids = m or ids
            inpool = [i for i in ids if i in pool]
            ids = inpool or ids
            return max(ids, key=lambda i: (int(self.teams[i]["last"]), int(self.teams[i]["ng"])))

        for cand in (n, ne):
            if cand in self.by_norm:
                r = pick(self.by_norm[cand])
                if r is not None and (not pool or r in pool or len(pool) == 0):
                    return r, "exact"
        if pool:
            pool_norms = {}
            for i in pool:
                t = self.teams[i]
                for x in {t["key"].split("|", 1)[1]} | {norm(v) for v in t["names"].split("|") if v}:
                    if not x:
                        continue
                    pool_norms.setdefault(x, set()).add(i)
                    pool_norms.setdefault(expand(x), set()).add(i)
            # containment ("coventry" in "coventry city"), then close string match
            toks = set(ne.split())
            cont = [x for x in pool_norms if toks and (toks <= set(x.split()) or set(x.split()) <= toks)]
            if len(cont) >= 1:
                ids = set().union(*(pool_norms[x] for x in cont))
                if len(ids) == 1 and self.same(name, next(iter(ids))):
                    return next(iter(ids)), "contained in competition"
            best = difflib.get_close_matches(ne, list(pool_norms), n=1, cutoff=0.72)
            if best and self.same(name, pick(pool_norms[best[0]])):
                return pick(pool_norms[best[0]]), "close match in competition"
        for cand in (n, ne):
            if cand in self.by_norm:
                return pick(self.by_norm[cand]), "exact (outside competition)"
        best = difflib.get_close_matches(ne, self.norm_list, n=1, cutoff=0.86)
        if best and self.same(name, pick(self.by_norm[best[0]])):
            return pick(self.by_norm[best[0]]), "close match (any competition)"
        return None, "unknown"


# ------------------------------------------------------------------------------------------ prediction core
def tree_predict(model, x):
    raw = float(model["baseline"])
    for t in model["trees"]:
        f, thr, ml, left, right, leaf, value = t
        n = 0
        while not leaf[n]:
            v = x[f[n]]
            if v is None or (isinstance(v, float) and math.isnan(v)):
                n = left[n] if ml[n] else right[n]
            elif v <= thr[n]:
                n = left[n]
            else:
                n = right[n]
        raw += value[n]
    return math.exp(raw)


def _f(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return float("nan")
    return v


def team_state(t, P, day):
    """Ratings for a team row with the long-break shrink of model.run applied at `day`."""
    if t is None:
        return dict(att=P.new_att, dfn=P.new_att, fht=0.0, catt=0.0, cdef=0.0, ng=0, cng=0, rest=30.0,
                    form=[float("nan")] * 10, pool=None)
    last = int(t["last"])
    att, dfn, fht, catt, cdef = (float(t[k]) for k in ("att", "dfn", "fht", "catt", "cdef"))
    gap = day - last if last > 0 else 0
    if last > 0 and gap > 60:
        f = math.exp(-(gap - 60) / P.tau_break)
        att, dfn, fht, catt, cdef = att * f, dfn * f, fht * f, catt * f, cdef * f
    return dict(att=att, dfn=dfn, fht=fht, catt=catt, cdef=cdef, ng=int(t["ng"]), cng=int(t["cng"]),
                rest=min(gap, 30) if last > 0 else 30, form=[_f(t["f_" + k]) for k in M.FORM], pool=t["pool"])


def means(_unused, comp_row, P, pools, hs, as_, neutral, month, flags):
    mu = float(comp_row["mu"]); home = float(comp_row["home"]) * (1 - neutral)
    fh = float(comp_row["fh"]); cm = float(comp_row["cm"]); chome = float(comp_row["chome"]) * (1 - neutral)
    sd = 0.5 * (pools.get(hs["pool"], 0.0) - pools.get(as_["pool"], 0.0)) if hs["pool"] and as_["pool"] else 0.0
    lh = math.exp(mu + home + hs["att"] - as_["dfn"] + sd)
    la = math.exp(mu + as_["att"] - hs["dfn"] - sd)
    s = 1 / (1 + math.exp(-(fh + hs["fht"] + as_["fht"])))
    lch = math.exp(cm + chome + hs["catt"] - as_["cdef"])
    lca = math.exp(cm + as_["catt"] - hs["cdef"])
    o = {"lh": lh, "la": la, "lfh": s * (lh + la), "fhs": s, "lch": lch, "lca": lca, "mu": mu, "home": home, "cm": cm,
         "S_d": sd, "ngh": hs["ng"], "nga": as_["ng"], "cngh": hs["cng"], "cnga": as_["cng"], "resth": hs["rest"],
         "resta": as_["rest"], "cn": int(comp_row["cn"]), "ccn": int(comp_row["ccn"]), "fhn": int(comp_row["fhn"])}
    feats = {
        "llh": math.log(lh), "lla": math.log(la), "lsum": math.log(lh + la), "ldiff": math.log(lh) - math.log(la),
        "lfh": math.log(o["lfh"]), "fhs": s, "llch": math.log(lch), "llca": math.log(lca), "mu": mu, "home": home,
        "cm": cm, "S_d": sd, "ngh": math.log1p(hs["ng"]), "nga": math.log1p(as_["ng"]), "cngh": math.log1p(hs["cng"]),
        "cnga": math.log1p(as_["cng"]), "resth": hs["rest"], "resta": as_["rest"], "cn": math.log1p(o["cn"]),
        "ccn": math.log1p(o["ccn"]), "fhn": math.log1p(o["fhn"]), "month": month, "neutral": float(neutral),
        "women": float(flags["women"]), "intl": float(flags["intl"]), "cup": float(flags["cup"])}
    for q, k in enumerate(M.FORM):
        feats["h_" + k] = hs["form"][q]
        feats["a_" + k] = as_["form"][q]
    feats["form_tot"] = feats["h_gf"] + feats["h_ga"] + feats["a_gf"] + feats["a_ga"]
    feats["form_cor"] = feats["h_cf"] + feats["h_ca"] + feats["a_cf"] + feats["a_ca"]
    return o, feats


def family_mean(fam, o, feats, prm):
    m1 = {"ft": o["lh"] + o["la"], "fh": o["lfh"], "corners": o["lch"] + o["lca"]}[fam]
    cfg = prm["cal"][fam]
    tree = prm["trees"].get(fam)
    if cfg.get("mean") in ("m2", "mb") and tree is not None:
        x = [feats[n] for n in prm["meta"]["feature_names"]]
        m2 = tree_predict(tree, x)
        return (m2 if cfg["mean"] == "m2" else 0.5 * (m1 + m2)), m1
    return m1, m1


def line_probs(mean, cfg, line):
    """(P(over), P(under), P(push)) with NB dispersion and per-line Platt recalibration of half-line events."""
    r = cfg["r"]
    platt = {float(k): v for k, v in cfg["platt"].items()}

    def p_over_half(h):   # P(X > h) for a half line h, recalibrated
        p, _ = M.over_prob(np.array([mean]), r, h)
        if not platt:
            return float(p[0])
        k = min(platt, key=lambda z: abs(z - h))
        return float(M.platt_apply(p, platt[k])[0])

    line = float(line)
    if abs(line - round(line)) > 1e-9:
        po = p_over_half(line)
        return po, 1 - po, 0.0
    po = p_over_half(line + 0.5)
    pu = 1 - p_over_half(line - 0.5) if line >= 0.5 else 0.0
    push = max(0.0, 1 - po - pu)
    return po, pu, push


def _day(game):
    s = game.get("scheduled_start") or ""
    try:
        dt = datetime.fromisoformat(s)
        # local kick-off date in UTC terms is close enough for rest days; the AEDT date can be a day ahead
        return (dt - (dt.utcoffset() or timedelta(0))).date()
    except ValueError:
        return date.today()


def _state_tables(as_of):
    prm = load_params()
    sd = date.fromisoformat(prm["meta"]["state_date"])
    if as_of is None or date.fromisoformat(str(as_of)[:10]) >= sd:
        return prm["teams"], prm["comps"], prm["pools"], prm["meta"]["state_date"]
    return rebuild_state(str(as_of)[:10])


@lru_cache(maxsize=4)
def rebuild_state(as_of: str):
    """Team/competition states from the private games table using only games before as_of (leakage-safe)."""
    import pandas as pd
    import export  # same folder
    g = pd.read_parquet(export.PRIV / "tables/games.parquet")
    g = g[g.date < pd.Timestamp(as_of)].sort_values(["date", "comp", "kh"]).reset_index(drop=True)
    prm = load_params()
    teams, comps, pools, last = export.state_tables(g, prm["P"])
    return teams, comps, pools, last


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    prm = load_params()
    P = prm["P"]
    teams, comps, pools, state_date = _state_tables(as_of)
    res = Resolver(teams, comps)
    day_d = _day(game)
    if as_of is not None:
        day_d = max(day_d, date.fromisoformat(str(as_of)[:10]))
    day = (day_d - date(1970, 1, 1)).days
    comp = res.comp(game.get("competition", ""))
    ctext = game.get("competition", "")
    women = bool(re.search(r"women|femenil|nwsl|wsl|frauen|feminine|w league", ctext, re.I))
    hi, hb = res.team(game["home"], comp, day, women)
    ai, ab = res.team(game["away"], comp, day, women)
    notes = []
    comp_row = None
    if comp:
        comp_row = next(c for c in comps if c["comp"] == comp)
    else:
        # competition unknown: use the home side's most recent competition, else the global average
        for i in (hi, ai):
            if i is not None and teams[i].get("last_comp"):
                comp_row = next((c for c in comps if c["comp"] == teams[i]["last_comp"]), None)
                if comp_row:
                    notes.append(f"competition '{ctext}' not in data; used {comp_row['comp']} parameters")
                    break
        if comp_row is None:
            comp_row = next(c for c in comps if c["comp"] == "__global__")
            notes.append(f"competition '{ctext}' not in data; global soccer averages")
    for nm, i, how in ((game["home"], hi, hb), (game["away"], ai, ab)):
        if i is None:
            notes.append(f"{nm}: group mismatch, competition-level prior (new-team rating)" if how == "group mismatch" else f"{nm}: unknown team, competition-level prior (new-team rating)")
        elif how not in ("exact",):
            notes.append(f"{nm} -> {teams[i]['name']} ({how})")
    hs = team_state(teams[hi] if hi is not None else None, P, day)
    as_ = team_state(teams[ai] if ai is not None else None, P, day)
    neutral = 1 if game.get("neutral") else 0
    flags = dict(women=women, intl=comp_row.get("intl", "0") in ("1", "True", "true"),
                 cup=comp_row.get("cup", "0") in ("1", "True", "true"))
    o, feats = means(hs, comp_row, P, pools, hs, as_, neutral, day_d.month, flags)
    out = []
    cache = {}
    for c in contracts:
        row = dict(c)
        fam = FAMILY.get(c.get("family"))
        if fam is None:
            row.update(p=None, p_push=None, basis=f"family {c.get('family')} not modelled for soccer")
            out.append(row)
            continue
        if fam not in cache:
            cache[fam] = family_mean(fam, o, feats, prm)
        mean, m1 = cache[fam]
        po, pu, push = line_probs(mean, prm["cal"][fam], c["line"])
        p = po if c["side"] == "OVER" else pu
        row["p"] = round(min(max(p, 1e-6), 1 - 1e-6), 6)
        if push > 0:
            row["p_push"] = round(push, 6)
        unit = {"fh": "first-half goals", "ft": "90-min goals", "corners": "corners"}[fam]
        row["basis"] = (f"soccer boost model (state {state_date}): expected {unit} {mean:.2f} "
                        f"[{comp_row['comp']}; {game['home']} {o['lh']:.2f} v {game['away']} {o['la']:.2f} goals]"
                        + ("; " + "; ".join(notes) if notes else ""))
        out.append(row)
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))
    from ml.one_chat_ops import parse_message, contracts_for
    text = sys.stdin.read()
    g = parse_message(text)
    for r in predict(g, contracts_for(g)):
        print(r["label"], r["family"], r["side"], r["line"], r["p"], r.get("p_push", ""), r["basis"])
