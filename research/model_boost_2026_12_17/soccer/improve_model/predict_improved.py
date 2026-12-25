"""Improved soccer model (improvement round, 18 December 2026): same signature and outputs as ../best/predict_best.py.

    from research.model_boost_2026_12_17.soccer.improve_model.predict_improved import predict
    rows = predict(game, contracts)        # game, contracts = ml.one_chat_ops.parse_message / contracts_for

What changes against predict_best (numbers in REPORT_IMPROVE.md and results/improve_compare.csv):
1. p_model (the score model) gets a walk-forward GLM layer per family on top of the base model's two means: the
   competition's and both teams' time-decayed, shrunk "over/under the model" tendencies, plus (first half, corners)
   the other families' means. Negative-binomial distribution with per-line Platt recalibration, as before.
2. Optional data-agent inputs (../improve_data/features.py), each a frozen logit shift fitted on development years:
   the xG-form-vs-model term when both teams have recent xG form (no request line needed), and the starting-XI
   terms when the request carries a Lineups line. Used only for the families where they are listed in
   USED_FEATURE_GROUPS below; if the module or its state is missing, they are skipped and named in info_missing.
Everything else (price parsing, market blend at the 90-minute line, close, quality, info_used/info_missing, bet field)
is predict_best's own code, run on the improved p_model. bet is never "BET": no soccer rule passed at a takeable price.
"""
from __future__ import annotations

import gzip
import csv
import json
import math
import re
import sys
import threading
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SOC = HERE.parent
for p in (str(HERE), str(SOC), str(SOC / "best")):
    if p not in sys.path:
        sys.path.insert(0, p)
import layer as LY  # noqa: E402
import predict as BASE  # noqa: E402
import predict_best as PB  # noqa: E402
import model as M  # noqa: E402

PARAMS = HERE / "params"
FAM = {"PERIOD": "fh", "TOTAL": "ft", "CORNERS": "corners"}
_LOCK = threading.Lock()


@lru_cache(maxsize=1)
def load_layer():
    meta = json.loads((PARAMS / "layer.json").read_text())
    st = {}
    with gzip.open(PARAMS / "online_state.csv.gz", "rt", newline="") as fh:
        for r in csv.DictReader(fh):
            st.setdefault((r["family"], r["kind"]), {})[r["key"]] = (float(r["sy"]), float(r["sm"]), float(r["sn"]),
                                                                     int(r["last"]))
    return meta, st


def used_groups():
    meta, _ = load_layer()
    return meta.get("feature_groups", {})


# ------------------------------------------------------------------------------------------ data-agent features
@lru_cache(maxsize=1)
def _features_module():
    try:
        d = SOC / "improve_data"
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))
        import features as FT  # noqa: E402
        return FT, FT.load_state()
    except Exception:   # module or its state not present: the layer runs without these inputs
        return None, None


def _lineups(info, home, away):
    """'Man United: A, B, ...; Coventry: C, D, ...' -> {"home": [...], "away": [...]} by team-name matching."""
    vals = info.get("lineups") or []
    out = {}
    parts = [p for v in vals for p in str(v).split(";") if ":" in p]
    for i, p in enumerate(parts):
        team, names = p.split(":", 1)
        names = [n.strip() for n in names.split(",") if n.strip()]
        tn = BASE.norm(team)
        hn, an = BASE.norm(home), BASE.norm(away)
        side = None
        if tn and (tn in hn or hn in tn or set(tn.split()) & set(hn.split())):
            side = "home"
        elif tn and (tn in an or an in tn or set(tn.split()) & set(an.split())):
            side = "away"
        side = side or ("home" if i == 0 else "away")
        out[side] = names
    return out


# ------------------------------------------------------------------------------------------ context (as the base)
def _context(game, as_of):
    """The base model's resolution and pre-game state for one request (same steps as predict.predict)."""
    prm = BASE.load_params()
    P = prm["P"]
    teams, comps, pools, state_date = BASE._state_tables(as_of)
    res = BASE.Resolver(teams, comps)
    day_d = BASE._day(game)
    if as_of is not None:
        day_d = max(day_d, date.fromisoformat(str(as_of)[:10]))
    day = (day_d - date(1970, 1, 1)).days
    comp = res.comp(game.get("competition", ""))
    ctext = game.get("competition", "")
    women = bool(re.search(r"women|femenil|nwsl|wsl|frauen|feminine|w league", ctext, re.I))
    hi, _ = res.team(game["home"], comp, day, women)
    ai, _ = res.team(game["away"], comp, day, women)
    comp_row = next((c for c in comps if c["comp"] == comp), None) if comp else None
    if comp_row is None:
        for i in (hi, ai):
            if i is not None and teams[i].get("last_comp"):
                comp_row = next((c for c in comps if c["comp"] == teams[i]["last_comp"]), None)
                if comp_row:
                    break
        if comp_row is None:
            comp_row = next(c for c in comps if c["comp"] == "__global__")
    hs = BASE.team_state(teams[hi] if hi is not None else None, P, day)
    as_ = BASE.team_state(teams[ai] if ai is not None else None, P, day)
    neutral = 1 if game.get("neutral") else 0
    flags = dict(women=women, intl=comp_row.get("intl", "0") in ("1", "True", "true"),
                 cup=comp_row.get("cup", "0") in ("1", "True", "true"))
    o, feats = BASE.means(hs, comp_row, P, pools, hs, as_, neutral, day_d.month, flags)
    m1 = {"ft": o["lh"] + o["la"], "fh": o["lfh"], "corners": o["lch"] + o["lca"]}
    m2 = {}
    for f in ("ft", "fh", "corners"):
        tree = prm["trees"].get(f)
        m2[f] = BASE.tree_predict(tree, [feats[n] for n in prm["meta"]["feature_names"]]) if tree else m1[f]
    hkey = teams[hi]["key"] if hi is not None else None
    akey = teams[ai]["key"] if ai is not None else None
    return dict(comp=comp_row["comp"], hkey=hkey, akey=akey, day=day, day_d=day_d, m1=m1, m2=m2, o=o, prm=prm,
                known=(comp is not None and hi is not None and ai is not None), state_date=state_date)


@lru_cache(maxsize=4)
def _rebuilt_states(as_of: str):
    """Online states from the private frame using only games before as_of (leakage-safe as_of path)."""
    import pandas as pd
    import improve as IM
    meta, _ = load_layer()
    S = meta["settings"]
    cols = ["gid", "date", "comp", "kh", "ka", "ngh", "nga", "cngh", "cnga"] + \
        [f"{a}_{f}" for a in ("y", "m1", "m2", "mbase") for f in ("ft", "fh", "corners")]
    F = pd.read_parquet(IM.PRIV / "frame.parquet", columns=cols)
    F = F[F.date < pd.Timestamp(as_of)].reset_index(drop=True)
    day = F.date.values.astype("datetime64[D]").astype(np.int64)
    teams = pd.Index(sorted(set(F.kh) | set(F.ka)))
    comps = pd.Index(sorted(F.comp.unique()))
    ents = (teams.get_indexer(F.kh), teams.get_indexer(F.ka), comps.get_indexer(F.comp), len(teams), len(comps))
    st = {}
    for f in ("ft", "fh", "corners"):
        _, s = IM.layer_columns(F, f, S[f], day, ents)
        for kind, names in (("comp", comps), ("team", teams), ("disp", comps)):
            if s.get(kind) is None:
                continue
            d = s[kind]
            st[(f, kind)] = {names[i]: (float(d["sy"][i]), float(d["sm"][i]), float(d["sn"][i]), int(d["last"][i]))
                             for i in np.flatnonzero(d["sn"] > 0)}
    return st


def layer_means(ctx, as_of=None):
    """Improved mean and fitted calibration per family for the request context."""
    meta, st = load_layer()
    fit_key = "2027"
    if as_of is not None and date.fromisoformat(str(as_of)[:10]) <= date.fromisoformat(meta["state_date"]):
        st = _rebuilt_states(str(as_of)[:10])
        fit_key = str(min(2027, max(2016, date.fromisoformat(str(as_of)[:10]).year)))
    out = {}
    for f in ("ft", "fh", "corners"):
        s = meta["settings"][f]
        g = meta["gbar"][f]
        co, cn = LY.offset(st.get((f, "comp")), ctx["comp"], ctx["day"], s["tau_c"], s["k_c"], g)
        toh, tnh = LY.offset(st.get((f, "team")), ctx["hkey"], ctx["day"], s["tau_t"], s["k_t"], g)
        toa, tna = LY.offset(st.get((f, "team")), ctx["akey"], ctx["day"], s["tau_t"], s["k_t"], g)
        offs = dict(co=co, cn=cn, toh=toh, toa=toa, tnh=tnh, tna=tna)
        if s.get("disp"):
            offs["disp"] = LY.offset(st.get((f, "disp")), ctx["comp"], ctx["day"], s["tau_c"], 100.0, g)[0]
        cross = {g2: ctx["m2"][g2] for g2 in ("ft", "fh", "corners")}
        fit = meta["fits"][f][fit_key]
        x = LY.design_row(f, s, ctx["m1"][f], ctx["m2"][f], offs, cross)
        out[f] = dict(mean=LY.glm_mean(fit, x), cfg=dict(r=fit["r"], platt=fit["platt"]), offs=offs, fit=fit_key)
    return out


def _shifts(game, ctx, info):
    """Per-family logit shift from the data-agent feature groups listed in layer.json (frozen coefficients)."""
    groups = used_groups()
    if not groups:
        return {f: 0.0 for f in ("ft", "fh", "corners")}, [], []
    FT, ST = _features_module()
    if FT is None or ST is None:
        return {f: 0.0 for f in ("ft", "fh", "corners")}, [], ["improve_data features"]
    lu = _lineups(info, game["home"], game["away"])
    g = dict(home=ctx["hkey"], away=ctx["akey"], date=str(ctx["day_d"]),
             info={"lineups": lu} if lu else {})
    x = FT.live_features(g, ST)
    import pandas as pd
    shifts, used = {}, set()
    for f in ("ft", "fh", "corners"):
        z = 0.0
        D = pd.DataFrame({k: [x.get(k, np.nan)] for k in FT.FEATURES}).assign(mean=ctx["base_mean"][f])
        des = FT.design(D, f)
        for grp in groups.get(f, []):
            coefs = FT.COEFS.get(f, {}).get(grp, {}).get("coefs")
            if not coefs:
                continue
            X = des[grp]
            add = 0.0
            for k, b in coefs.items():
                v = float(X[k].iloc[0])
                if np.isfinite(v):
                    add += b * v
                    used.add("lineups" if grp.startswith("lineups") and k.startswith("lu_") else "xg form")
            z += add
        shifts[f] = z
    return shifts, sorted(used), []


def _line_probs(mean, cfg, line, shift):
    """(P(over), P(under), P(push)): NB + per-line Platt as the base, then the logit shift on each half-line event."""
    r = cfg["r"]
    platt = {float(k): v for k, v in cfg["platt"].items()}

    def p_over_half(h):
        p, _ = M.over_prob(np.array([mean]), r, h)
        k = min(platt, key=lambda z: abs(z - h))
        q = float(M.platt_apply(p, platt[k])[0])
        if shift:
            q = 1 / (1 + math.exp(-(math.log(q / (1 - q)) + shift)))
        return q

    line = float(line)
    if abs(line - round(line)) > 1e-9:
        po = p_over_half(line)
        return po, 1 - po, 0.0
    po = p_over_half(line + 0.5)
    pu = 1 - p_over_half(line - 0.5) if line >= 0.5 else 0.0
    return po, pu, max(0.0, 1 - po - pu)


def predict_score(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    """The improved score model alone (the analogue of ../predict.py): p, p_push, basis per contract."""
    base = BASE.predict(game, contracts, as_of=as_of)
    ctx = _context(game, as_of)
    ctx["base_mean"] = {}
    for f in ("ft", "fh", "corners"):
        cfg = ctx["prm"]["cal"][f]
        ctx["base_mean"][f] = (ctx["m2"][f] if cfg.get("mean") == "m2" else
                               0.5 * (ctx["m1"][f] + ctx["m2"][f]) if cfg.get("mean") == "mb" else ctx["m1"][f])
    lm = layer_means(ctx, as_of)
    info = PB.info_of(game)
    shifts, fused, fmissing = _shifts(game, ctx, info)
    out = []
    for b in base:
        r = dict(b)
        f = FAM.get(b.get("family"))
        if f is None or b.get("p") is None:
            out.append(r)
            continue
        L = lm[f]
        po, pu, push = _line_probs(L["mean"], L["cfg"], b["line"], shifts[f])
        p = po if b["side"] == "OVER" else pu
        r["p"] = round(min(max(p, 1e-6), 1 - 1e-6), 6)
        r.pop("p_push", None)
        if push > 0:
            r["p_push"] = round(push, 6)
        r["improved_inputs"] = fused
        r["improved_missing"] = fmissing
        r["basis"] = (f"improved layer (fit {L['fit']}): expected {L['mean']:.2f} vs base {ctx['base_mean'][f]:.2f}; "
                      f"competition offset {L['offs']['co']:+.3f}, team offsets {L['offs']['toh']:+.3f}/"
                      f"{L['offs']['toa']:+.3f}" + (f"; logit shift {shifts[f]:+.3f} from {', '.join(fused)}"
                                                    if shifts[f] else "") + " | " + b.get("basis", ""))
        out.append(r)
    return out


class _Shim:
    """Stands in for ../predict.py inside predict_best so that the best model's code runs on the improved p_model."""
    @staticmethod
    def predict(game, contracts, as_of=None):
        return predict_score(game, contracts, as_of=as_of)


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    with _LOCK:
        orig = PB.BASE
        PB.BASE = _Shim
        try:
            rows = PB.predict(game, contracts, as_of=as_of)
        finally:
            PB.BASE = orig
    for r in rows:
        if r.get("basis"):
            r["basis"] = "IMPROVED " + r["basis"].replace("best model:", "model:", 1)
        miss = r.pop("improved_missing", [])
        if miss and isinstance(r.get("info_missing"), list):
            r["info_missing"] = r["info_missing"] + [m for m in miss if m not in r["info_missing"]]
        used = r.pop("improved_inputs", [])
        if used and isinstance(r.get("info_used"), list):
            if "lineups" in used and "lineups" not in r["info_used"]:
                r["info_used"] = r["info_used"] + ["lineups"]
            if "lineups" in used:   # predict_best lists Lineups as "recorded, not used for p"; here it is used
                r["basis"] = re.sub(r"(recorded, not used for p: [^|]*?)\blineups(, )?", r"\1", r["basis"])
                r["basis"] = r["basis"].replace(", |", " |").rstrip(", ") + "; Lineups used (starting-XI logit shift)"
    return rows


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[3]))
    from ml.one_chat_ops import contracts_for, parse_message
    gm = parse_message(sys.stdin.read())
    for r in predict(gm, contracts_for(gm)):
        print(r["label"], r["family"], r["side"], r["line"], r["p"], r.get("p_push", ""), r["p_model"], r["market_p"],
              r["quality"], r["bet"])
